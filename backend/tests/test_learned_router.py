import json
from pathlib import Path

import torch

from app.ml import router_model
from app.ml.data import HELD_OUT_PARAPHRASES, LABELS, synthetic

METRICS = Path(router_model.__file__).with_name("router_metrics.json")


def test_weights_load_and_have_expected_shape():
    state = torch.load(router_model.WEIGHTS, map_location="cpu", weights_only=True)
    assert state["0.weight"].shape == (64, 384) and state["3.weight"].shape == (len(LABELS), 64)


def test_obvious_questions_route_correctly():
    assert router_model.classify_learned("Hello there") == "none"
    assert router_model.classify_learned("How many units of WID-100 do we have?") == "data"
    assert router_model.classify_learned("What does the returns policy say about refunds?") == "docs"


def test_recorded_metrics_match_a_fresh_evaluation_of_the_saved_weights():
    qs = [q for q, _ in HELD_OUT_PARAPHRASES]
    gold = [g for _, g in HELD_OUT_PARAPHRASES]
    preds = [router_model.classify_learned(q) for q in qs]
    acc = sum(p == g for p, g in zip(preds, gold)) / len(gold)
    assert abs(acc - json.loads(METRICS.read_text())["held_out_paraphrases"]["learned"]) < 0.001
    assert acc >= 0.85


def test_training_data_is_disjoint_from_held_out_and_generator_terminates():
    train_qs = {q for q, _ in synthetic()}
    assert not train_qs & {q for q, _ in HELD_OUT_PARAPHRASES}


def test_classify_uses_learned_router_when_configured(monkeypatch):
    from app.core.config import get_settings
    from app.services.agents import agent
    monkeypatch.setattr(get_settings(), "router", "learned")
    assert agent.classify("Good evening") == "none"
