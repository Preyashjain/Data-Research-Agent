"""Runs the real LangGraph agent and looks at what it hands the LLM."""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from ai.agent.data_research_agent import data_research_agent
from evaluation.evaluate import key_finding, load_cases


def ask(question, *earlier_questions):
    messages = [HumanMessage(question)]
    for earlier_question in reversed(earlier_questions):
        messages[:0] = [HumanMessage(earlier_question), AIMessage(f"Answer to: {earlier_question}")]
    return asyncio.run(data_research_agent.ainvoke({"messages": messages}))


@pytest.mark.parametrize("case", load_cases(), ids=lambda case: case["id"])
def test_the_llm_is_given_the_right_evidence(llm, case):
    ask(case["question"], *case.get("earlier_questions", []))

    lines = llm.messages[-1].content.split("Evidence:\n")[1].splitlines()
    found = {item["tool"]: key_finding(item["result"]) for item in map(json.loads, lines)}
    assert found == case["expected"]


def test_the_llm_sees_the_earlier_turns(llm):
    ask("Why is that?", "What was the average revenue in 2025?")

    assert [message.content for message in llm.messages[1:3]] == [
        "What was the average revenue in 2025?",
        "Answer to: What was the average revenue in 2025?",
    ]


def test_the_answer_is_added_to_the_conversation(llm):
    result = ask("What was the average revenue in 2025?")

    assert result["messages"][-1].content == "The answer."
