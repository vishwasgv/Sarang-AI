"""Reproducible evaluation. Retrieval metrics are fully automatic. Agent metrics need a live LLM.
Answer *quality* is NOT scored here: the content checks are heuristics and need human review."""
import argparse
import json
import re
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.database.seed import seed
from app.database.session import SessionLocal
from app.models.tables import Document
from app.services.agents.agent import run_agent
from app.services.agents.multi import run_multi_agent
from app.services.agents.langchain_agent import run_langchain_agent
from app.services.ingestion.service import DuplicateDocument, ingest_bytes
from app.services.llm.adapter import get_llm
from app.services.retrieval.service import retrieve

ROOT = Path(__file__).resolve().parents[4]
CASES = ROOT / "evaluation" / "datasets" / "cases.json"
SAMPLES = ROOT / "documents" / "sample"
INSUFFICIENT = re.compile(r"insufficient|no information|no relevant|not enough|do(es)? not contain|cannot|can't|no evidence|not found", re.I)


def prepare(db) -> None:
    for f in sorted(SAMPLES.glob("*.md")):
        try:
            ingest_bytes(db, f.name, f.read_bytes())
        except DuplicateDocument:
            pass
    seed(db)


def retrieval_eval(db, cases, k: int) -> dict:
    rows, names = [], {d.id: d.name for d in db.scalars(select(Document))}
    for c in (c for c in cases if c.get("expect_anchor")):
        t = time.perf_counter()
        hits = retrieve(db, c["question"], top_k=k)
        ms = (time.perf_counter() - t) * 1000
        rank = next((i + 1 for i, h in enumerate(hits)
                     if c["expect_anchor"].lower() in h.text.lower() and names.get(h.document_id) == c["expect_doc"]), None)
        rows.append({"id": c["id"], "category": c["category"], "rank": rank, "hit": rank is not None,
                     "reciprocal_rank": 1 / rank if rank else 0.0, "latency_ms": round(ms, 1)})
    n = len(rows)
    return {"k": k, "cases": n, "recall_at_k": sum(r["hit"] for r in rows) / n,
            "mrr": sum(r["reciprocal_rank"] for r in rows) / n,
            "mean_latency_ms": round(statistics.mean(r["latency_ms"] for r in rows), 1), "results": rows}


def agent_eval(db, cases, runner=run_agent) -> dict:
    llm, rows = get_llm(), []
    for c in cases:
        t = time.perf_counter()
        r = runner(db, llm, c["question"])
        total = (time.perf_counter() - t) * 1000
        called = [x.name for x in r.tool_runs]
        expected = c.get("expect_tools", [])
        row = {
            "id": c["id"], "category": c["category"], "route": r.route, "tools_called": called, "expected_tools": expected,
            "tool_selection_correct": set(expected) <= set(called) if expected else not called,
            "unnecessary_tool_calls": len([n for n in called if n not in expected]),
            "tool_success_rate": (sum(x.ok for x in r.tool_runs) / len(called)) if called else None,
            "citations_valid": not r.invalid_labels, "invalid_labels": r.invalid_labels,
            "error": r.error, "latency_ms": round(total),
            "answer_preview": r.answer[:300],
        }
        if "expect_contains" in c:
            row["content_check_heuristic"] = c["expect_contains"].lower() in (r.answer + json.dumps([x.result for x in r.tool_runs], default=str)).lower()
        row["numbers_checked"] = r.verification.get("checked", 0)
        row["unverified_numbers"] = r.verification.get("unverified", [])
        row["has_citation"] = bool(r.citations)
        row["used_kb"] = "search_knowledge_base" in called
        row["expected_tool_error"] = bool(c.get("expect_tool_error"))
        if c.get("expect_tool_error"):
            row["states_missing_heuristic"] = bool(re.search(r"not found|no product|does not exist|doesn.t exist|no (such )?(record|sku)|unknown|couldn.t find|could not find|unable", r.answer, re.I))
        if c["category"] == "insufficient":
            row["states_insufficient_heuristic"] = bool(INSUFFICIENT.search(r.answer))
        rows.append(row)
    ok = [r for r in rows if r["error"] is None]
    runs = [r["tool_success_rate"] for r in rows if r["tool_success_rate"] is not None and not r["expected_tool_error"]]
    kb = [r for r in rows if r["used_kb"] and r["category"] in ("document", "combined")]
    checks = [r["content_check_heuristic"] for r in rows if "content_check_heuristic" in r]
    return {
        "cases": len(rows), "completed_without_error": len(ok),
        "tool_selection_accuracy": sum(r["tool_selection_correct"] for r in rows) / len(rows),
        "unnecessary_tool_call_rate": sum(r["unnecessary_tool_calls"] > 0 for r in rows) / len(rows),
        "tool_execution_success": statistics.mean(runs) if runs else None,
        "tool_success_note": "cases that deliberately request a missing SKU are excluded",
        "answers_with_unverified_numbers_rate": sum(bool(r["unverified_numbers"]) for r in rows) / len(rows),
        "citation_rate_when_kb_used": (sum(r["has_citation"] for r in kb) / len(kb)) if kb else None,
        "content_check_pass_rate_heuristic": (sum(checks) / len(checks)) if checks else None,
        "citation_validity_rate": sum(r["citations_valid"] for r in rows) / len(rows),
        "mean_latency_ms": round(statistics.mean(r["latency_ms"] for r in rows)),
        "note": "content_check_heuristic / states_insufficient_heuristic are string checks, not answer-quality scores; review answers by hand.",
        "results": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["retrieval", "agent", "all"], default="all")
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--agent-mode", choices=["single", "multi", "langchain"], default="single")
    ap.add_argument("--only", default="", help="comma-separated case ids, e.g. C01,C02")
    args = ap.parse_args()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "total_cases": len(cases)}
    with SessionLocal() as db:
        prepare(db)
        if args.mode in ("retrieval", "all"):
            report["retrieval"] = retrieval_eval(db, cases, args.k)
        if args.mode in ("agent", "all"):
            from app.core.config import get_settings
            s = get_settings()
            report["llm"] = {"provider": s.llm_provider, "model": s.llm_model}
            key, fn = {"multi": ("agent_multi", run_multi_agent), "langchain": ("agent_langchain", run_langchain_agent)}.get(args.agent_mode, ("agent", run_agent))
            report[key] = agent_eval(db, cases, fn)
    out = ROOT / "evaluation" / "reports" / f"report_{args.mode}{'' if args.agent_mode == 'single' else '_' + args.agent_mode}_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(out)
    if "retrieval" in report:
        r = report["retrieval"]
        print(f"Retrieval: cases={r['cases']} Recall@{r['k']}={r['recall_at_k']:.3f} MRR={r['mrr']:.3f}")


if __name__ == "__main__":
    main()
