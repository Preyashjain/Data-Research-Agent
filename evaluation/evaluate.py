"""Checks which tools the agent picks for each test case, and what those tools find.

No LLM is called. The results show whether the LLM is given the right facts, not how well it writes about them.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "app"))

from agent_logic import buggy_route_user_question, gather_evidence  # noqa: E402


def load_cases() -> list[dict]:
    return json.loads((ROOT / "evaluation" / "test_cases.json").read_text(encoding="utf-8"))


def key_finding(result: dict) -> list | str | None:
    """The part of a tool's result that decides whether it is right."""
    if "refused" in result:
        return "refused"
    if "documents" in result:
        return result["documents"][0]["source"] if result["documents"] else None
    if "rows" in result:
        return [list(row.values()) for row in result["rows"]]
    return [list(item.values())[-1] for item in result["results"]]


def run_evaluation() -> dict:
    results = []
    for case in load_cases():
        started = time.perf_counter()
        evidence = gather_evidence(case["question"], case.get("earlier_questions", []))
        milliseconds = (time.perf_counter() - started) * 1000
        found = {item["tool"]: key_finding(item["result"]) for item in evidence}
        results.append({
            **case,
            "found": found,
            "right_tools": found.keys() == case["expected"].keys(),
            "right_evidence": found == case["expected"],
            "first_router_right_tools": [buggy_route_user_question(case["question"])] == list(case["expected"]),
            "milliseconds": round(milliseconds, 2),
        })

    def score(outcomes: list[bool]) -> str:
        return f"{sum(outcomes)}/{len(outcomes)} ({sum(outcomes) / len(outcomes):.0%})"

    return {
        "right_tools": score([result["right_tools"] for result in results]),
        "right_evidence": score([result["right_evidence"] for result in results]),
        "right_evidence_by_tool": {
            tool: score([
                result["found"].get(tool, "not used") == result["expected"][tool]
                for result in results if tool in result["expected"]
            ])
            for tool in ("retrieval", "sql", "calculator")
        },
        "first_router_right_tools": score([result["first_router_right_tools"] for result in results]),
        "average_milliseconds": round(sum(result["milliseconds"] for result in results) / len(results), 2),
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_evaluation(), indent=2))
