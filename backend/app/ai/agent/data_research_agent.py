"""The agent as a LangGraph graph: plan the question, run the tools it needs, then let the LLM answer."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, MessagesState, StateGraph

from agent_logic import Plan, plan_question, run_tool
from ai.llm import get_model
from core.config import settings

TOOLS = ("retrieval", "sql", "calculator")
EARLIER_MESSAGES = 10  # how much of the conversation the LLM sees; the plan looks at all of it

SYSTEM_PROMPT = """You are the Data Research Agent. You answer questions about a small business dataset and about \
how this system works. For each question, tools have already looked up the evidence that comes with it.

- Answer from the evidence and the earlier conversation only. If they do not hold the answer, say what is missing.
- Say whether a fact comes from retrieval, SQL or the calculator. For retrieval, name the document.
- The SQL query shows exactly what was measured. If that is not quite what was asked, say so.
- The tools can only read data. Never claim that something was changed.
- Keep it short, and write numbers so that they are easy to read."""


class ResearchState(MessagesState):
    plan: Plan
    evidence: list[dict]


async def router(state: ResearchState) -> dict:
    questions = [str(message.content) for message in state["messages"] if isinstance(message, HumanMessage)]
    return {"plan": plan_question(questions[-1], questions[:-1]), "evidence": []}


def tool_node(tool: str):
    async def run(state: ResearchState) -> dict:
        result = run_tool(tool, state["plan"], state["evidence"])
        return {"evidence": [*state["evidence"], {"tool": tool, "result": result}]}

    return run


def next_step(state: ResearchState) -> str:
    """The next tool of the plan, or the answer once all of them have run."""
    remaining = state["plan"].tools[len(state["evidence"]):]
    return remaining[0] if remaining else "finalize"


async def finalize(state: ResearchState) -> dict:
    *earlier, question = state["messages"]
    evidence = "\n".join(json.dumps(item) for item in state["evidence"])
    response = await get_model(settings.DEFAULT_MODEL).ainvoke([
        SystemMessage(SYSTEM_PROMPT),
        *earlier[-EARLIER_MESSAGES:],
        HumanMessage(f"Question: {question.content}\n\nEvidence:\n{evidence}"),
    ])
    return {"messages": [response]}


graph = StateGraph(ResearchState)
graph.add_node("router", router)
graph.add_node("finalize", finalize)
graph.set_entry_point("router")
graph.add_conditional_edges("router", next_step, [*TOOLS, "finalize"])
for name in TOOLS:
    graph.add_node(name, tool_node(name))
    graph.add_conditional_edges(name, next_step, [*TOOLS, "finalize"])
graph.add_edge("finalize", END)

data_research_agent = graph.compile(name="data-research-agent")
