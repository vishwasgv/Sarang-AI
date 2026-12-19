from app.database.seed import seed
from app.services.agents.multi import run_multi_agent
from app.services.ingestion.service import ingest_bytes
from app.services.llm.adapter import LLMReply, ToolCall
from app.services.retrieval.service import retrieve
from tests.conftest import SAMPLES
from tests.fakes import ScriptedLLM


def test_combined_question_uses_separate_agents_with_separate_tools(pg):
    seed(pg)
    ingest_bytes(pg, "inventory_policy.md", (SAMPLES / "inventory_policy.md").read_bytes())
    cid = retrieve(pg, "minimum stock level reorder", top_k=1)[0].chunk_id
    llm = ScriptedLLM(
        LLMReply("", [ToolCall("1", "search_knowledge_base", {"query": "minimum stock and reorder"})]),  # doc analyst
        LLMReply(f"Minimum 40, target 120 [C{cid}]."),
        LLMReply("", [ToolCall("2", "get_product_inventory", {"sku": "CAB-300"})]),  # data analyst
        LLMReply("CAB-300 has 25 units."),
        LLMReply(f"CAB-300 has 25 units, below the minimum of 40 [C{cid}]. Reorder 120 - 25 = 95 units."),  # writer
    )
    r = run_multi_agent(pg, llm, "According to the policy document, does CAB-300 need reordering and for how many units?")
    assert [a["agent"] for a in r.agents] == ["Document analyst", "Data analyst", "Writer"]
    assert llm.calls[0]["tools"][0]["name"] == "search_knowledge_base" and len(llm.calls[0]["tools"]) == 1
    assert "search_knowledge_base" not in [t["name"] for t in llm.calls[2]["tools"]]
    assert llm.calls[4]["tools"] is None
    assert "95" in r.answer and r.citations and r.verification["all_verified"]


def test_data_only_question_skips_document_analyst(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("", [ToolCall("1", "get_product_inventory", {"sku": "WID-100"})]), LLMReply("30 units."), LLMReply("WID-100 has 30 units."))
    r = run_multi_agent(pg, llm, "How many units of WID-100 are in stock?")
    assert [a["agent"] for a in r.agents] == ["Data analyst", "Writer"]


def test_worker_must_call_a_tool(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("It is 30."), LLMReply("", [ToolCall("1", "get_product_inventory", {"sku": "WID-100"})]), LLMReply("30."), LLMReply("30 units."))
    r = run_multi_agent(pg, llm, "How many units of WID-100 are in stock?")
    assert [t.name for t in r.tool_runs] == ["get_product_inventory"]
