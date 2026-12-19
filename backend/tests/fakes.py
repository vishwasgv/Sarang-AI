"""Scripted stand-in for an LLM. Used ONLY in unit tests; it is not a model."""
from app.services.llm.adapter import LLMReply


class ScriptedLLM:
    def __init__(self, *replies: LLMReply):
        self.replies, self.calls = list(replies), []

    def chat(self, system, messages, tools=None):
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        return self.replies.pop(0)
