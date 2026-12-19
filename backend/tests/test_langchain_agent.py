import pytest
from pydantic import ValidationError

from app.database.seed import seed
from app.services.agents.agent import AgentResult
from app.services.agents.langchain_agent import _build_tools


def _tool(tools, name):
    return next(t for t in tools if t.name == name)


def test_tools_are_routed_and_typed(pg):
    seed(pg)
    both = {t.name for t in _build_tools(pg, AgentResult("", "both"), "both")}
    assert "search_knowledge_base" in both and "get_product_inventory" in both
    assert {t.name for t in _build_tools(pg, AgentResult("", "data"), "data")}.isdisjoint({"search_knowledge_base"})
    assert {t.name for t in _build_tools(pg, AgentResult("", "docs"), "docs")} == {"search_knowledge_base"}


def test_wrappers_record_runs_dedupe_and_cap(pg):
    seed(pg)
    result = AgentResult("", "data")
    tools = _build_tools(pg, result, "data")
    inv = _tool(tools, "get_product_inventory")
    first = inv.invoke({"sku": "WID-100"})
    again = inv.invoke({"sku": "WID-100"})
    assert "30" in first and again.startswith("Duplicate call")
    assert len(result.tool_runs) == 1
    for sku in ("BOL-200", "CAB-300", "PAD-400"):
        inv.invoke({"sku": sku})
    assert len(result.tool_runs) == 4
    assert inv.invoke({"sku": "WID-100x"}).startswith("Tool limit reached")
    assert len(result.tool_runs) == 4


def test_invalid_arguments_are_rejected_not_executed(pg):
    seed(pg)
    result = AgentResult("", "data")
    inv = _tool(_build_tools(pg, result, "data"), "get_product_inventory")
    with pytest.raises(ValidationError):
        inv.invoke({"sku": "x'; DROP TABLE products;--"})
    assert result.tool_runs == []
