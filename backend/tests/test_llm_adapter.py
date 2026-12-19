import json

from app.services.llm.adapter import ToolCall, _to_anthropic, _to_openai

HISTORY = [
    {"role": "user", "content": "stock?"},
    {"role": "assistant", "content": "", "tool_calls": [ToolCall("c1", "get_product_inventory", {"sku": "WID-100"})]},
    {"role": "tool", "tool_call_id": "c1", "content": "{'current_quantity': 30}"},
]


def test_openai_translation_is_json_serializable():
    out = _to_openai(HISTORY)
    json.dumps(out)
    assert out[1]["tool_calls"][0]["function"]["arguments"] == '{"sku": "WID-100"}'
    assert out[2]["tool_call_id"] == "c1"


def test_anthropic_translation_groups_tool_results():
    out = _to_anthropic(HISTORY)
    assert out[1]["content"][0]["type"] == "tool_use"
    assert out[2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "{'current_quantity': 30}"}]}
