"""Agent built on LangChain 1.x (`langchain.agents.create_agent`, which runs on LangGraph).

Same tools, router, evidence tracking, citation validation and number verifier as the other modes;
only the agent loop is the framework's. The tool-call cap and duplicate-call reuse are enforced inside the tool
wrappers, and the graph's recursion limit is a second hard stop.
"""
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.agents.agent import (BUSINESS_TOOLS, MEMORY_TURNS, SYSTEM, AgentResult, _execute, _hint_skus,
                                       _missing_evidence, _plan, classify, finalize)
from app.services.llm.adapter import LLM


class SearchArgs(BaseModel):
    query: str = Field(description="What to look for in the business documents")


def _build_tools(db: Session, result: AgentResult, route: str) -> list[StructuredTool]:
    cap, seen = get_settings().max_tool_calls, {}

    def make(name: str, description: str, schema: type[BaseModel]) -> StructuredTool:
        def run(**kwargs) -> str:
            key = f"{name}:{sorted(kwargs.items())}"
            if key in seen:
                return f"Duplicate call; same result as before: {seen[key]}"
            if len(result.tool_runs) >= cap:
                return "Tool limit reached. Answer now using the evidence gathered."
            tool_run = _execute(db, name, kwargs, result)
            result.tool_runs.append(tool_run)
            seen[key] = str(tool_run.result)
            return seen[key]
        return StructuredTool.from_function(func=run, name=name, description=description, args_schema=schema, handle_tool_error=True)

    tools = []
    if route in ("docs", "both"):
        tools.append(make("search_knowledge_base", "Search uploaded business documents (policies, terms). Returns excerpts labelled [C<id>].", SearchArgs))
    if route in ("data", "both"):
        tools += [make(n, desc, model) for n, (_, model, desc) in BUSINESS_TOOLS.items()]
    return tools


def run_langchain_agent(db: Session, llm: LLM, question: str, history: list[tuple[str, str]] | None = None) -> AgentResult:
    s = get_settings()
    if s.llm_provider != "openai_compatible":
        raise RuntimeError("LangChain mode is wired to the OpenAI-compatible endpoint (Ollama by default)")
    route = classify(question)
    result = AgentResult(answer="", route=route, plan=_plan(route))
    skus = _hint_skus(db, question)
    note = f"\nProduct SKUs mentioned or matched: {', '.join(skus)}" if skus else ""
    chat = ChatOpenAI(model=s.llm_model, base_url=s.llm_base_url, api_key=s.llm_api_key or "not-needed", temperature=0, timeout=180, max_retries=0)
    agent = create_agent(chat, _build_tools(db, result, route), system_prompt=SYSTEM)

    messages = []
    for past_q, past_a in (history or [])[-MEMORY_TURNS:]:
        messages += [HumanMessage(past_q[:1000]), AIMessage(past_a[:1500])]
    messages.append(HumanMessage(question + note))
    config = {"recursion_limit": 2 * s.max_tool_calls + 4}
    nudged: set[str] = set()
    try:
        while True:
            out = agent.invoke({"messages": messages}, config=config)
            final = out["messages"][-1]
            result.answer = (final.content if isinstance(final.content, str) else str(final.content)).strip()
            missing = _missing_evidence(route, result, skus, nudged)  # same bounded completeness check as the custom loop
            if not missing or len(result.tool_runs) >= s.max_tool_calls:
                break
            nudged.add(missing[0])
            messages = [*out["messages"], HumanMessage(missing[1])]
    except GraphRecursionError:
        result.error = "Agent stopped at the step limit without a final answer"
        return result
    except Exception as exc:  # connection refused / timeout from the model server
        result.error = f"Language model unavailable: {exc}"
        return result
    result.agents.append({"agent": "LangChain agent (create_agent / LangGraph)", "tools_offered": [t.name for t in _build_tools(db, AgentResult('', route), route)], "findings": ""})
    return finalize(llm, result, [{"role": "user", "content": question}], question, SYSTEM)
