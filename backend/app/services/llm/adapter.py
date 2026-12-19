"""Provider-neutral chat adapter with tool calling.

Backends:
  openai_compatible: any /v1/chat/completions server (Ollama, Groq, Gemini's compat endpoint, ...)
  anthropic:         Claude via the official anthropic SDK
"""
import json
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.core.config import get_settings


class LLMUnavailable(Exception):
    """The model endpoint could not be reached or returned an error."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMReply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLM(Protocol):
    def chat(self, system: str, messages: list[dict], tools: list[dict] | None = None) -> LLMReply: ...


class OpenAICompatibleLLM:
    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = 600.0):
        self.base_url, self.model, self.api_key, self.timeout = base_url.rstrip("/"), model, api_key, timeout

    def chat(self, system, messages, tools=None) -> LLMReply:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *_to_openai(messages)],
            "temperature": 0,
        }
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            resp = httpx.post(f"{self.base_url}/chat/completions", json=body, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            msg = resp.json()["choices"][0]["message"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise LLMUnavailable(f"LLM request failed: {exc}") from exc
        calls = []
        for c in msg.get("tool_calls") or []:
            args = c["function"].get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args or "{}")
                except json.JSONDecodeError:
                    args = {"_invalid_json": args}
            calls.append(ToolCall(c.get("id", c["function"]["name"]), c["function"]["name"], args))
        return LLMReply(msg.get("content") or "", calls)


def _to_openai(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            out.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                for c in m["tool_calls"]]})
        else:
            out.append({k: v for k, v in m.items() if k != "tool_calls"})
    return out


class AnthropicLLM:
    def __init__(self, model: str, api_key: str = ""):
        import anthropic

        self._anthropic = anthropic
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key or None)

    def chat(self, system, messages, tools=None) -> LLMReply:
        kwargs = {}
        if tools:
            kwargs["tools"] = [
                {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools
            ]
        try:
            resp = self.client.messages.create(
                model=self.model, max_tokens=4096, system=system, messages=_to_anthropic(messages), **kwargs
            )
        except self._anthropic.APIError as exc:
            raise LLMUnavailable(f"Claude request failed: {exc}") from exc
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in resp.content if b.type == "tool_use"]
        return LLMReply(text, calls)


def _to_anthropic(messages: list[dict]) -> list[dict]:
    """Translate neutral messages (user/assistant/tool) into Anthropic content blocks."""
    out: list[dict] = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            blocks = ([{"type": "text", "text": m["content"]}] if m.get("content") else []) + [
                {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in m["tool_calls"]
            ]
            out.append({"role": "assistant", "content": blocks})
        elif m["role"] == "tool":
            block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def get_llm() -> LLM:
    s = get_settings()
    if s.llm_provider == "anthropic":
        return AnthropicLLM(s.llm_model, s.anthropic_api_key)
    return OpenAICompatibleLLM(s.llm_base_url, s.llm_model, s.llm_api_key)
