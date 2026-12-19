"""Train and evaluate the learned router:  python -m app.ml.train_router

Writes app/ml/router.pt and app/ml/router_metrics.json. The held-out set is never used for training or model selection.
"""
import json
import random
from pathlib import Path

import torch
from torch import nn

from app.ml import data
from app.ml.router_model import WEIGHTS, build, embed_tensor
from app.services.agents.agent import classify_rules as rule_classify


def accuracy(preds: list[str], gold: list[str]) -> float:
    return sum(p == g for p, g in zip(preds, gold)) / len(gold)


def main(seed: int = 0, epochs: int = 120, save: bool = True) -> dict:
    random.seed(seed); torch.manual_seed(seed)
    rows = data.synthetic()
    random.shuffle(rows)
    cut = int(len(rows) * 0.85)
    train, val = rows[:cut], rows[cut:]
    x_tr, y_tr = embed_tensor([q for q, _ in train]), torch.tensor([data.LABELS.index(l) for _, l in train])
    x_va, y_va = embed_tensor([q for q, _ in val]), torch.tensor([data.LABELS.index(l) for _, l in val])

    model, loss_fn = build(), nn.CrossEntropyLoss()
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-2)
    best, best_state = -1.0, None
    for _ in range(epochs):
        model.train()
        for i in torch.randperm(len(x_tr)).split(64):
            opt.zero_grad(); loss_fn(model(x_tr[i]), y_tr[i]).backward(); opt.step()
        model.eval()
        with torch.no_grad():
            acc = (model(x_va).argmax(1) == y_va).float().mean().item()
        if acc > best:
            best, best_state = acc, {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state); model.eval()
    if save:
        torch.save(model.state_dict(), WEIGHTS)

    held = data.held_out()
    qs, gold = [q for q, _ in held], [l for _, l in held]
    with torch.no_grad():
        learned = [data.LABELS[i] for i in model(embed_tensor(qs)).argmax(1).tolist()]
    rules = [rule_classify(q) for q in qs]
    split = len(data.HELD_OUT_PARAPHRASES)
    metrics = {
        "train_examples": len(train), "validation_examples": len(val), "validation_accuracy": round(best, 4),
        "held_out_total": len(held),
        "held_out_paraphrases": {"n": split, "learned": round(accuracy(learned[:split], gold[:split]), 4), "rules": round(accuracy(rules[:split], gold[:split]), 4)},
        "held_out_eval_cases": {"n": len(held) - split, "learned": round(accuracy(learned[split:], gold[split:]), 4), "rules": round(accuracy(rules[split:], gold[split:]), 4)},
        "learned_errors": [(q, g, p) for q, g, p in zip(qs, gold, learned) if g != p],
        "rule_errors": [(q, g, p) for q, g, p in zip(qs, gold, rules) if g != p],
        "torch": torch.__version__, "seed": seed,
    }
    if save:
        Path(__file__).with_name("router_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def multi_seed(seeds=range(5)) -> dict:
    """Retrain from scratch per seed (weights not saved) to show run-to-run variation on the held-out sets."""
    import statistics as st
    runs = [main(seed=s, save=False) for s in seeds]
    def stat(path):
        v = [r[path[0]][path[1]] for r in runs]
        return {"mean": round(st.mean(v), 4), "std": round(st.pstdev(v), 4), "min": min(v), "max": max(v)}
    return {"seeds": list(seeds),
            "paraphrases_learned": stat(("held_out_paraphrases", "learned")), "paraphrases_rules": runs[0]["held_out_paraphrases"]["rules"],
            "eval_cases_learned": stat(("held_out_eval_cases", "learned")), "eval_cases_rules": runs[0]["held_out_eval_cases"]["rules"]}


if __name__ == "__main__":
    import sys
    if "--seeds" in sys.argv:
        ms = multi_seed()
        Path(__file__).with_name("router_multiseed.json").write_text(json.dumps(ms, indent=2), encoding="utf-8")
        print(json.dumps(ms, indent=2)); raise SystemExit
    m = main()
    print({k: v for k, v in m.items() if not k.endswith("errors")})
    for name in ("learned_errors", "rule_errors"):
        print(name); [print("  ", e) for e in m[name]]
