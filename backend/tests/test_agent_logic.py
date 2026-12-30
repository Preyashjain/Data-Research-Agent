"""More ways of asking than the evaluation has, each with the evidence it should lead to."""

import sqlite3
import time

import pytest

from agent_logic import gather_evidence, plan_question
from data.business_dataset import open_dataset
from evaluation.evaluate import key_finding

BY_YEAR = [[2023, 463000], [2024, 579000], [2025, 701000]]
BY_REGION = [["North", 941000], ["South", 802000]]
ARCHITECTURE = {"retrieval": "data_platform_architecture.md"}

AVERAGE_2025 = "What was the average revenue in 2025?"
SUM = "Calculate the percentage change from 120000 to 180000."


def findings(question, *earlier_questions):
    evidence = gather_evidence(question, earlier_questions)
    return {item["tool"]: key_finding(item["result"]) for item in evidence}


@pytest.mark.parametrize("question, expected", [
    # A change needs two periods, also when the question names only one, or none.
    ("How did revenue grow in 2024?", {"sql": BY_YEAR[:2], "calculator": [25.05]}),
    ("What is the revenue trend?", {"sql": BY_YEAR, "calculator": [25.05, 21.07, 51.4]}),
    ("How much has revenue grown since 2024?", {"sql": BY_YEAR, "calculator": [25.05, 21.07, 51.4]}),
    ("Did profit drop in the 2024 data?", {"sql": [[2023, 177000], [2024, 234000]], "calculator": [32.2]}),
    ("Did sales go up in the South in 2025?", {"sql": [[2024, "South", 269000], [2025, "South", 325000]], "calculator": [20.82]}),
    ("What is the difference in revenue between the North and the South?", {"sql": BY_REGION, "calculator": [-14.77]}),
    # Which rows and columns
    ("Compare revenue", {"sql": BY_YEAR}),
    ("What was the revenue between 2023 and 2025?", {"sql": BY_YEAR}),
    ("What was the 2025 revenue compared to the previous year?", {"sql": BY_YEAR}),
    ("What was the revenue in 1999?", {"sql": []}),
    ("What was the average cost?", {"sql": [[85750]]}),
    ("Which channel converts best?", {"sql": [["Self-serve", 0.165], ["Enterprise", 0.1517]]}),
    ("How was 2025?", {"sql": [[2025, 701000, 398000, 303000, 2527.5, 0.195]]}),
    ("What was the average revenue by region in 2025?", {"sql": [[2025, "North", 188000], [2025, "South", 162500]]}),
    ("Is the enterprise channel more profitable than self-serve?", {"sql": [["Enterprise", 384000], ["Self-serve", 330000]]}),
    ("What percentage of revenue came from the North?", {"sql": BY_REGION}),
    # A quarter belongs to a year, and "highest" needs something to rank.
    ("What was Q1 revenue?", {"sql": [[2023, 1, 120000], [2024, 1, 148000], [2025, 1, 181000]]}),
    ("What was the highest revenue in 2024?", {"sql": [[2024, 2, 162000], [2024, 1, 148000], [2024, 4, 142000], [2024, 3, 127000]]}),
    # Every row is a quarter, so "average quarterly" is the plain average. "Average annual" starts from yearly totals.
    ("What was the average quarterly revenue in 2025?", {"sql": [[2025, 175250]]}),
    ("What is the average annual revenue?", {"sql": BY_YEAR}),
    # Adding up the customers of every quarter, or conversion rates, gives a meaningless number.
    ("How many customers did we have in 2025?", {"sql": [[2025, 2527.5]]}),
    ("What was the total conversion rate in 2025?", {"sql": [[2025, 0.195]]}),
    # Arithmetic on numbers in the question
    ("What is the average of 10, 20 and 30?", {"calculator": [20]}),
    ("What is 15% of 2,000?", {"calculator": [300]}),
    ("What is the difference between 1,500 and 1,200?", {"calculator": [300]}),
    ("What percentage increase is 100k to 150k?", {"calculator": [50]}),
    ("Calculate the percentage change from 2000 to 2050.", {"calculator": [2.5]}),
    ("Revenue went from 120000 in 2024 to 180000 in 2025. What percentage is that?", {"calculator": [50]}),
    ("What is 100 increased by 20%?", {"retrieval": None}),
    # Arithmetic written with signs, worked out in the usual order
    ("What is 2+2?", {"calculator": [4]}),
    ("What is 3 - 10?", {"calculator": [-7]}),
    ("What is 7 − 2?", {"calculator": [5]}),
    ("What is 5 × 3?", {"calculator": [15]}),
    ("What is 5 x 3?", {"calculator": [15]}),
    ("What is 10 ÷ 4?", {"calculator": [2.5]}),
    ("What is 10/3?", {"calculator": [3.3333]}),
    ("What is 2+3*4?", {"calculator": [14]}),
    ("What is (2 + 3) * 4?", {"calculator": [20]}),
    ("What is -5 + 1,000.5?", {"calculator": [995.5]}),
    ("Quick question. 2+2?", {"calculator": [4]}),
    ("Okay, 12 / 4", {"calculator": [3]}),
    ("What was the revenue 2023-2025?", {"sql": BY_YEAR}),  # a range of years, not a subtraction
    # Requests to change the data
    ("Delete all rows from the table", {"sql": "refused"}),
    ("update revenue_metrics set revenue = 0", {"sql": "refused"}),
    ("Can you insert a new row for 2026?", {"sql": "refused"}),
    # Questions about the system
    ("How does the router pick a tool?", ARCHITECTURE),
    ("How did the architecture change?", ARCHITECTURE),
    ("Hello!", ARCHITECTURE),
    ("What can I ask you?", ARCHITECTURE),
])
def test_question(question, expected):
    assert findings(question) == expected


@pytest.mark.parametrize("question, earlier_questions, expected", [
    ("How does that compare to 2024?", [AVERAGE_2025], {"sql": [[2024, 144750], [2025, 175250]]}),
    ("How did it change?", [AVERAGE_2025], {"sql": [[2024, 144750], [2025, 175250]], "calculator": [21.07]}),
    ("How much did it grow since then?", ["What was the revenue in 2024?"], {"sql": BY_YEAR, "calculator": [25.05, 21.07, 51.4]}),
    ("And before that?", ["What was the revenue in 2024?"], {"sql": BY_YEAR}),
    ("Which region was best?", [AVERAGE_2025], {"sql": [[2025, "North", 188000], [2025, "South", 162500]]}),
    ("Why is that?", [AVERAGE_2025], {"sql": [[2025, 175250]]}),
    ("And in 2024?", [AVERAGE_2025, "What does the architecture say?"], {"sql": [[2024, 144750]]}),
    ("What does the architecture say?", [AVERAGE_2025], ARCHITECTURE),
    # It is not clear whether this is about the last answer, so the LLM gets both.
    ("How does the router pick a tool?", [AVERAGE_2025], {**ARCHITECTURE, "sql": [[2025, 175250]]}),
    ("What was the total cost in 2023?", [AVERAGE_2025, "Which region was best?"], {"sql": [[2023, 286000]]}),
    ("And from 200 to 250?", [SUM], {"calculator": [25]}),
    ("And what is the difference?", [SUM], {"calculator": [60000]}),
    ("And 5*5?", ["What is 2+2?"], {"calculator": [25]}),
    ("What is 2+2?", [AVERAGE_2025], {"calculator": [4]}),  # arithmetic, even right after a question about the data
])
def test_follow_up(question, earlier_questions, expected):
    assert findings(question, *earlier_questions) == expected


@pytest.mark.parametrize("question", [
    "What is 10+20%?",  # a percentage
    "What is 1/2 of 10?",  # the 10 is outside the arithmetic
    "What is 2 + 3 million?",  # a unit
    "What is 2+2 and 3*3?",  # two calculations
    "Which quarters had 1600-1800 customers?",  # a range, in a question about the data
    "What does step 1-2 of the playbook say?",  # a question about the documentation
])
def test_signs_that_are_not_all_of_the_arithmetic_get_no_calculation(question):
    assert "calculator" not in findings(question)


def test_dividing_by_zero_is_explained():
    [value] = findings("What is 5/0?").get("calculator", [None])

    assert isinstance(value, str) and "zero" in value


@pytest.mark.parametrize("question", ["1" * 4000, "1" * 3999 + "x", "(" * 1999 + "1" + ")" * 1999, "1," * 2000])
def test_a_question_of_the_longest_allowed_length_is_planned_quickly(question):
    started = time.perf_counter()
    plan_question(question)

    assert time.perf_counter() - started < 0.05  # a few milliseconds, unless a pattern backtracks over the whole text


def test_a_year_without_data_is_explained():
    [sql] = gather_evidence("Compare revenue in 2022 and 2023")

    assert sql["result"]["rows"] == [{"year": 2023, "total_revenue": 463000}]
    assert "2023 to 2025" in sql["result"]["note"]


def test_the_dataset_is_read_only():
    with pytest.raises(sqlite3.OperationalError):
        open_dataset().execute("DELETE FROM revenue_metrics")
