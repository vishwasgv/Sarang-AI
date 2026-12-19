from app.database.seed import seed
from app.services.agents.agent import classify, run_agent
from app.services.ingestion.service import ingest_bytes
from app.services.llm.adapter import LLMReply, ToolCall
from app.services.retrieval.service import retrieve
from tests.conftest import SAMPLES
from tests.fakes import ScriptedLLM


def test_routing():
    assert classify("What does the policy say about supplier payment?") == "docs"
    assert classify("How many units of WID-100 are in stock?") == "data"
    assert classify("What is the minimum stock level for a product?") == "docs"
    assert classify("Based on the inventory policy, is WID-100 below minimum stock?") == "both"


def test_data_route_offers_no_kb_tool(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("30 units"))
    run_agent(pg, llm, "How many units of WID-100 are in stock?")
    assert "search_knowledge_base" not in [t["name"] for t in llm.calls[0]["tools"]]


def test_combined_reorder_scenario_is_calculated_not_hardcoded(pg):
    seed(pg)
    ingest_bytes(pg, "inventory_policy.md", (SAMPLES / "inventory_policy.md").read_bytes())
    cid = retrieve(pg, "minimum stock level reorder", top_k=1)[0].chunk_id
    llm = ScriptedLLM(
        LLMReply("", [ToolCall("1", "search_knowledge_base", {"query": "minimum stock level reorder quantity"}),
                      ToolCall("2", "get_product_inventory", {"sku": "WID-100"})]),
        LLMReply(f"Policy minimum is 40 [C{cid}]. Database shows 30 units, so reorder 120 - 30 = 90."),
    )
    r = run_agent(pg, llm, "Based on the inventory policy, is WID-100 below minimum stock and how much to reorder?")
    assert r.route == "both"
    assert [t.name for t in r.tool_runs] == ["search_knowledge_base", "get_product_inventory"]
    assert r.tool_runs[1].result["current_quantity"] == 30
    assert r.citations and r.citations[0].chunk_id == cid


def test_invalid_tool_arguments_report_failure(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("", [ToolCall("1", "get_product_inventory", {"sku": ""})]), LLMReply("Could not look it up."))
    r = run_agent(pg, llm, "stock for WID-100?")
    assert r.tool_runs[0].ok is False and "ERROR" in r.tool_runs[0].result


def test_unknown_sku_reported(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("", [ToolCall("1", "get_product_inventory", {"sku": "ZZZ-1"})]), LLMReply("No such product."))
    assert run_agent(pg, llm, "stock for ZZZ-1?").tool_runs[0].ok is False


def test_tool_call_cap(pg):
    seed(pg)
    loop = LLMReply("", [ToolCall(str(i), "get_product_inventory", {"sku": "WID-100"}) for i in range(10)])
    llm = ScriptedLLM(loop, LLMReply("done"))
    r = run_agent(pg, llm, "stock for WID-100?")
    assert len(r.tool_runs) == 4 and r.answer == "done"


def test_discrepancy_seed(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("", [ToolCall("1", "identify_inventory_discrepancy", {"sku": "PAD-400"})]), LLMReply("30 missing"))
    run = run_agent(pg, llm, "Any discrepancy for PAD-400?").tool_runs[0]
    assert run.result["quantity_discrepancy"] == -30 and run.result["value_discrepancy"] == "-33.00"


def test_smalltalk_gets_no_tools(pg):
    assert classify("Hello, what can you help me with?") == "none"
    llm = ScriptedLLM(LLMReply("I can answer questions about your documents and stock."))
    r = run_agent(pg, llm, "Hello, what can you help me with?")
    assert r.tool_runs == [] and llm.calls[0]["tools"] == []


def test_uncited_answer_gets_one_repair_turn(pg):
    seed(pg)
    ingest_bytes(pg, "inventory_policy.md", (SAMPLES / "inventory_policy.md").read_bytes())
    cid = retrieve(pg, "minimum stock level", top_k=1)[0].chunk_id
    llm = ScriptedLLM(
        LLMReply("", [ToolCall("1", "search_knowledge_base", {"query": "minimum stock level"})]),
        LLMReply("Minimum is 40 units."),
        LLMReply(f"Minimum is 40 units [C{cid}]."),
    )
    r = run_agent(pg, llm, "According to the policy document, what is the minimum stock level?")
    assert r.citations and r.citations[0].chunk_id == cid and len(llm.calls) == 3


def test_history_is_passed_and_bounded(pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("It is WID-100."))
    history = [(f"q{i}", f"a{i}") for i in range(6)]
    run_agent(pg, llm, "Hello again", history)
    sent = llm.calls[0]["messages"]
    assert len(sent) == 7 and sent[0]["content"] == "q3" and sent[-1]["content"].startswith("Hello again")
