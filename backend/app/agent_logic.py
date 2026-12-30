"""Plans which tools a question needs, and holds the tools themselves: retrieval, SQL and calculator.

The plan comes from explicit rules, so a wrong answer can be traced to the rule behind it. Only the
standard library is used, so the evaluation can run this file without installing the app.
"""

from __future__ import annotations

import ast
import operator
import re
import statistics
from collections.abc import Iterable, Sequence
from contextlib import closing
from dataclasses import dataclass, field, replace
from pathlib import Path

from data.business_dataset import YEARS, open_dataset

DOCS_PATH = Path(__file__).resolve().parents[1] / "resource" / "knowledge"
MAX_EVIDENCE_CHARS = 4000

# Words that do not narrow down what a question is about, including the ones that mean this app itself.
STOP_WORDS = set("""
    about all and any app application are ask can could describe did does explain for from give had has have hello
    help hey how into its know like many more most much now our out please project say should show some summarize summary
    system tell than thank thanks that the their them then there these they this use used uses using was were what
    when where which who why will with work works would you your
""".split())

# The columns of the dataset and the words people use for them. All lists below are matched as whole words.
METRICS = {
    "revenue": r"revenues?|turnover|sales(?! (?:channel|region|team))|margins?",
    "cost": r"costs?|expenses?|spend|spent|spending",
    "profit": r"profit\w*|earnings|margins?",
    "customers": r"customers?|clients?",
    "conversion_rate": r"conversions?|convert\w*",
}
DIMENSIONS = {
    "year": r"years?|yearly|annual(?:ly)?|over time|histor(?:y|ical|ically)",
    "quarter": r"quarters?|quarterly",
    "region": r"regions?|regional",
    "product": r"products?",
    "channel": r"channels?",
}
VALUES = {
    "quarter": {
        1: r"q1|(?:1st|first) (?:quarter|half)|h1",
        2: r"q2|(?:2nd|second) quarter|(?:1st|first) half|h1",
        3: r"q3|(?:3rd|third) quarter|(?:2nd|second) half|h2",
        4: r"q4|(?:4th|fourth|last) quarter|(?:2nd|second) half|h2",
    },
    "region": {"North": r"north(?:ern)?", "South": r"south(?:ern)?"},
    "product": {"Core Platform": r"core platform", "Analytics Suite": r"analytics suite"},
    "channel": {"Enterprise": r"enterprise", "Self-serve": r"self[- ]?serv(?:e|ice)"},
}
PERIODS = ("year", "quarter")
YEAR = r"(?:19|20)\d\d"

AGGREGATES = {
    "AVG": rf"averages?|avg|mean(?= (?:{'|'.join(METRICS.values())}))",
    "MEDIAN": r"medians?",
    "SUM": r"totals?|sum|overall",
}
AGGREGATE_NAMES = {"AVG": "avg", "MEDIAN": "median", "SUM": "total"}
# Every row counts its customers and its conversion rate anew, so adding rows up gives a meaningless number.
NEVER_ADDED_UP = {"customers", "conversion_rate"}

RANKING = {
    "DESC": r"highest|most|best|top|largest|biggest|greatest|strongest|max(?:imum)?",
    "ASC": r"lowest|least|worst|bottom|smallest|fewest|weakest|min(?:imum)?",
}
GROWTH = (
    r"gr[eo]w\w*|increas\w+|decreas\w+|chang\w+|ris(?:e|es|en|ing)|rose|f[ae]ll(?:s|en|ing)?|"
    r"drop(?:s|ped|ping)?|declin\w+|(?:go|goes|going|gone|went) (?:up|down)|trends?|yoy|percent(?:age)?(?! of)"
)
DIFFERENCE = r"differences?|gap|delta"
SHARE = r"shares?|portion|proportion|fraction|breakdown|split|contribut\w+|percent(?:age)? of|% of"
COMPARISON = r"compar\w+|versus|vs|against|than|relative to"
# With one of these, the years next to the named one matter as well.
OPEN_ENDED = (
    r"since|before|after|until|up to|onwards?|previous|prior|last year|"
    rf"from {YEAR}(?! ?(?:to|until|through|and|vs|-|–))"
)

DOC_WORDS = r"architectures?|deploy\w*|playbooks?|docs?|documents?|documentation|documented|workflows?"
CONTINUES = r"^(?:and|also|but|or|same|what about|how about)"
WRITE_REQUEST = (
    r"insert into|delete from|(?:drop|alter|truncate|create) (?:table|database|column|index|view)|"
    r"update (?:\w+ set|(?:the )?(?:table|rows?|records?|database))|"
    r"(?:delete|remove|erase|wipe|destroy|insert)\b[^.?!]*\b(?:tables?|rows?|records?|data|dataset|database)"
)

DIGITS = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
NUMBER = re.compile(rf"(?<![\w.])(-?{DIGITS}) ?(k|thousand|m|million|bn|billion)?\b")
SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}
# "The top 3" and "2 quarters" count things. They are not numbers to calculate with.
COUNTS = r"(?:top|bottom|best|worst|first|last|past|next) \d+|\d+ (?:years?|quarters?|months?|regions?|products?|channels?)"
# "Increased by 20%" and "50 out of 200" have a percentage in them, but not a change from one number to another.
NOT_A_CHANGE = r"by \d[\d,.]*|\d+ (?:out )?of"
# Arithmetic written with signs, such as "2+2" or "(3 + 4) × 2": numbers joined by + - * / and grouped with brackets.
# A match starts only where a run of signs, brackets, spaces or digits starts: trying again from inside a run that
# failed would take time that grows with the square of its length.
SIGNS = str.maketrans("−×÷", "-*/")
ARITHMETIC = re.compile(rf"(?<![-+(\s\d])(?<!\d[.,])[-+(\s]*{DIGITS}(?:[\s)]*[-+*/][-+(\s]*{DIGITS})+[\s)]*")
ARITHMETIC_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


@dataclass
class Query:
    """What a question asks of the dataset."""

    metrics: list[str]
    aggregate: str | None
    groups: dict[str, list]  # each dimension with the values to keep, where an empty list keeps them all
    rank: str | None
    change: str | None  # "growth" or "difference"


@dataclass
class Plan:
    """The tools a question needs, in order, and what they need to know."""

    tools: list[str]
    question: str
    query: Query | None = None
    operation: str | None = None
    numbers: list[float] = field(default_factory=list)
    expression: str | None = None  # arithmetic written with signs, which the calculator works out as it is


def _has(words: str, text: str) -> bool:
    return re.search(rf"\b(?:{words})\b", text) is not None


def _first(options: dict[str, str], text: str) -> str | None:
    return next((name for name, words in options.items() if _has(words, text)), None)


def _percent_change(start: float, end: float) -> float | str:
    return round((end - start) / abs(start) * 100, 2) if start else "undefined, because it starts at zero"


OPERATIONS = {
    "percent_of": (r"(?<=\d) ?(?:percent|%) of", lambda numbers: round(numbers[0] / 100 * numbers[1], 4)),
    "percent_change": (GROWTH, lambda numbers: _percent_change(numbers[0], numbers[-1])),
    "difference": (rf"{DIFFERENCE}|minus|subtract", lambda numbers: round(abs(numbers[0] - numbers[-1]), 4)),
    "average": (AGGREGATES["AVG"], lambda numbers: round(statistics.fmean(numbers), 4)),
    "median": (AGGREGATES["MEDIAN"], lambda numbers: round(statistics.median(numbers), 4)),
    "sum": (r"sum|total|add|plus", lambda numbers: round(sum(numbers), 4)),
}


# --- Planning -----------------------------------------------------------------------------------------------------


def _read_query(text: str) -> Query:
    """Find the parts of a data question. What it does not mention stays empty."""
    metrics = {name: re.search(rf"\b(?:{words})\b", text) for name, words in METRICS.items()}
    groups: dict[str, list] = {name: [] for name, words in DIMENSIONS.items() if _has(words, text)}
    aggregate = _first(AGGREGATES, text)
    if aggregate in ("AVG", "MEDIAN"):
        if _has(r"quarterly|(?:per|a) quarter", text):
            groups.pop("quarter", None)  # every row is a quarter already
        if _has(r"annual|yearly|(?:per|a) year", text):
            aggregate = None  # an average of yearly totals, not of quarters
    for dimension, values in VALUES.items():
        named = [value for value, words in values.items() if _has(words, text)]
        if named:
            groups[dimension] = named

    years = sorted({int(year) for year in re.findall(rf"\b{YEAR}\b", text)})
    if years and _has(OPEN_ENDED, text):
        groups["year"] = []
    elif years and _has(rf"{YEAR} ?(?:to|-|–) ?{YEAR}|between {YEAR} and {YEAR}", text):
        groups["year"] = list(range(years[0], years[-1] + 1))
    elif years:
        groups["year"] = years

    return Query(
        metrics=sorted((name for name in metrics if metrics[name]), key=lambda name: metrics[name].start()),
        aggregate=aggregate,
        groups=groups,
        rank=_first(RANKING, text),
        change="difference" if _has(DIFFERENCE, text) else "growth" if _has(GROWTH, text) else None,
    )


def _read_calculation(text: str, about_data: bool) -> tuple[str | None, list[float]]:
    """Find an operation and the numbers it applies to. In a question about the data, 2024 is a year."""
    found = NUMBER.findall(re.sub(rf"\b(?:{COUNTS})\b", " ", text))
    about_data = about_data or any(digits in map(str, YEARS) for digits, _ in found)
    numbers = [
        float(digits.replace(",", "")) * SCALE.get(unit, 1)
        for digits, unit in found if not (about_data and re.fullmatch(YEAR, digits))
    ]
    operation = _first({name: words for name, (words, _) in OPERATIONS.items()}, text)
    if operation == "percent_change" and _has(NOT_A_CHANGE, text):
        operation = None
    return operation, numbers


def _read_expression(text: str) -> str | None:
    """Find arithmetic written with signs, such as 2+2 or (3 + 4) × 2. Only when it holds every number of the text:
    a calculation that is only partly written in signs, such as "1/2 of 10" or "10+20%", would come out wrong."""
    text = re.sub(r"(?<=[\d)]) ?x ?(?=[\d(])", "*", text.translate(SIGNS))  # "5 x 3" means times
    match = ARITHMETIC.search(text)
    if not match or re.match(r" ?(?:%|percent)", text[match.end():]):
        return None
    expression = match.group().strip()
    if NUMBER.findall(expression) != NUMBER.findall(text):
        return None
    try:
        _work_out(expression)
    except (SyntaxError, ValueError, RecursionError):  # unmatched brackets, or signs such as ** that are not arithmetic here
        return None
    return expression


def _follow_up(query: Query, before: Query, compares: bool) -> Query:
    """Fill in what a follow-up question leaves out from the question before it."""
    groups = {**before.groups, **query.groups}
    if compares:  # "How does that compare to 2024?" is about both years
        for dimension in before.groups.keys() & query.groups.keys():
            old, new = before.groups[dimension], query.groups[dimension]
            groups[dimension] = sorted({*old, *new}) if old and new else []
    return Query(
        metrics=query.metrics or before.metrics,
        aggregate=query.aggregate or before.aggregate,
        groups=groups,
        rank=query.rank or before.rank,
        change=query.change or (None if query.aggregate or query.rank else before.change),
    )


def plan_question(question: str, earlier_questions: Sequence[str] = ()) -> Plan:
    """Decide which tools a question needs. A follow-up such as "And in 2024?" builds on the questions before it."""
    text = " ".join(question.lower().split())
    before = plan_question(earlier_questions[-1], earlier_questions[:-1]) if earlier_questions else None
    context = before.query if before else None

    if _has(WRITE_REQUEST, text):
        return Plan(["sql"], question)  # without a query there is nothing to run, so the SQL tool refuses

    query = _read_query(text)
    names_docs = _has(DOC_WORDS, text)
    # In a question about the documentation, "product" or "quarter" alone does not ask for data.
    names_data = bool(query.metrics or any(query.groups.values()) or (query.groups and not names_docs))

    # In a question about the data or the documentation, "2023-2025" or "step 1-2" is a range, not a subtraction.
    expression = None if names_data or names_docs else _read_expression(text)
    if expression:
        return Plan(["calculator"], question, context, expression=expression)

    operation, numbers = _read_calculation(text, bool(context or query.metrics or query.groups.keys() - {"year"}))
    if before and before.operation and not names_data and (operation or numbers):
        operation, numbers = operation or before.operation, numbers or before.numbers
    if operation and len(numbers) >= 2:
        return Plan(["calculator"], question, context, operation, numbers)

    compares, shares, open_ended = _has(COMPARISON, text), _has(SHARE, text), _has(OPEN_ENDED, text)
    refines = bool(query.aggregate or query.rank or query.change or compares or shares or open_ended)
    needs_data = names_data or bool(context and refines and not names_docs)
    if not needs_data:
        if names_docs or not before:
            return Plan(["retrieval"], question, context)
        if not _find_sections(text):
            return before  # "Why?" is about the same facts as the question before it
        # "What does the router do?" is not, but "Put that in a table" is, and both match the documentation.
        return replace(before, question=question, tools=["retrieval", *(t for t in before.tools if t != "retrieval")])

    if compares and not query.groups:
        query.groups["year"] = []
    if context and (not query.metrics or _has(CONTINUES, text)):
        if open_ended:  # "since then"
            query.groups.setdefault("year", [])
        query = _follow_up(query, context, compares)
    if shares:  # the other parts are needed to work out a share
        parts = [name for name in query.groups if name not in PERIODS] or list(query.groups)
        query.groups.update({name: [] for name in parts})
    tools = ["retrieval"] * names_docs + ["sql"] + ["calculator"] * bool(query.change)
    return Plan(tools, question, query)


def buggy_route_user_question(question: str) -> str:
    """The project's first router. It is not used any more; the evaluation compares the plans with it."""
    q = (question or "").lower()
    if any(keyword in q for keyword in ["average", "revenue", "profit", "metric"]):
        return "retrieval"
    if any(keyword in q for keyword in ["architecture", "deployment"]):
        return "retrieval"
    if any(keyword in q for keyword in ["calculate", "percentage", "percent"]):
        return "calculator"
    return "retrieval"


# --- Tools --------------------------------------------------------------------------------------------------------


def run_tool(tool: str, plan: Plan, evidence: list[dict]) -> dict:
    """Run one tool of a plan. The calculator works on the SQL result that is already in the evidence."""
    if tool == "retrieval":
        return retrieve_docs(plan.question)
    if tool == "sql":
        return query_dataset(plan.query)
    if plan.expression:
        return {"results": [{"operation": "arithmetic", "expression": plan.expression, "value": _work_out(plan.expression)}]}
    if plan.operation:
        value = OPERATIONS[plan.operation][1](plan.numbers)
        return {"results": [{"operation": plan.operation, "numbers": plan.numbers, "value": value}]}
    return compare_rows(plan.query, next(item["result"]["rows"] for item in evidence if item["tool"] == "sql"))


def _work_out(expression: str) -> float | str:
    """Work out arithmetic with + - * / and brackets, in the usual order. Raises ValueError for anything else."""

    def value(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return -value(node.operand) if isinstance(node.op, ast.USub) else value(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in ARITHMETIC_OPERATORS:
            return ARITHMETIC_OPERATORS[type(node.op)](value(node.left), value(node.right))
        raise ValueError(f"Not arithmetic: {ast.dump(node)}")

    # Every number as a plain decimal: Python reads neither "1,000" nor a leading zero as in "05"
    plain = re.sub(DIGITS, lambda number: str(float(number.group().replace(",", ""))), expression)
    try:
        return round(value(ast.parse(plain, mode="eval").body), 4)
    except ZeroDivisionError:
        return "undefined, because it divides by zero"


def gather_evidence(question: str, earlier_questions: Sequence[str] = ()) -> list[dict]:
    """Plan a question and run its tools, as the LangGraph agent does."""
    plan, evidence = plan_question(question, earlier_questions), []
    for tool in plan.tools:
        evidence.append({"tool": tool, "result": run_tool(tool, plan, evidence)})
    return evidence


def _compared_dimensions(query: Query) -> Iterable[str]:
    """What a change runs along: time, unless a question asks for the difference between regions, for example."""
    several = [name for name, values in query.groups.items() if len(values) != 1]
    return several if several and query.change == "difference" and not {*several} & {*PERIODS} else PERIODS


def _groups_to_show(query: Query) -> dict[str, list]:
    """The groups of a query, with the ones added that the answer needs."""
    groups = dict(query.groups)
    has_one_period = all(len(groups.get(name, ["any"])) == 1 for name in PERIODS)
    if query.change and has_one_period and _compared_dimensions(query) == PERIODS:
        # A change needs two periods: the named year and the one before it, or every year.
        groups["year"] = [groups["year"][0] - 1, groups["year"][0]] if groups.get("year") else []
    elif query.rank and all(len(values) == 1 for values in groups.values()):
        groups = {"year": [], "quarter": [], **groups}  # otherwise there is only one row to rank
    if "quarter" in groups and not query.aggregate:
        groups.setdefault("year", [])
    return groups


def query_dataset(query: Query | None) -> dict:
    """Run a query on the dataset. The SQL is built from the names above and from years, never from the user's words."""
    if query is None:
        return {"refused": "The dataset is read-only. Nothing was changed."}

    groups = _groups_to_show(query)
    dimensions = [name for name in DIMENSIONS if name in groups]
    measures = {}
    for metric in query.metrics or METRICS:
        aggregate = query.aggregate or "SUM"
        if aggregate == "SUM" and metric in NEVER_ADDED_UP:
            aggregate = "AVG"
        decimals = 4 if metric == "conversion_rate" else 2
        measures[f"{AGGREGATE_NAMES[aggregate]}_{metric}"] = f"ROUND({aggregate}({metric}), {decimals})"

    sql = "SELECT " + ", ".join([*dimensions, *(f"{formula} AS {name}" for name, formula in measures.items())])
    sql += " FROM revenue_metrics"
    filters = [f"{name} IN ({', '.join(map(repr, groups[name]))})" for name in dimensions if groups[name]]
    if filters:
        sql += " WHERE " + " AND ".join(filters)
    if dimensions:
        ranked = query.rank and not query.change
        order = f"{next(iter(measures))} {query.rank}" if ranked else ", ".join(dimensions)
        sql += f" GROUP BY {', '.join(dimensions)} ORDER BY {order}"

    with closing(open_dataset()) as connection:
        rows = [dict(row) for row in connection.execute(sql)]
    result = {"query": sql, "rows": rows}
    if not rows or any(year not in YEARS for year in groups.get("year", [])):
        result["note"] = f"Some of these filters match no data. The dataset covers {YEARS[0]} to {YEARS[-1]}."
    return result


def compare_rows(query: Query, rows: list[dict]) -> dict:
    """Work out the change from each row to the next, and from the first to the last."""
    compared = _compared_dimensions(query)

    def name(row: dict) -> str:
        parts = [(key, row[key]) for key in DIMENSIONS if key in compared and key in row]
        return " ".join(f"Q{value}" if key == "quarter" else str(value) for key, value in parts)

    series: dict[tuple, list[dict]] = {}
    for row in rows:
        group = tuple((key, value) for key, value in row.items() if key in DIMENSIONS and key not in compared)
        series.setdefault(group, []).append(row)

    results = []
    for group, members in series.items():
        pairs = list(zip(members, members[1:]))
        if len(members) > 2:
            pairs.append((members[0], members[-1]))
        for measure in (key for key in members[0] if key not in DIMENSIONS):
            for start, end in pairs:
                results.append({
                    **dict(group),
                    "measure": measure,
                    "from": name(start),
                    "to": name(end),
                    "difference": round(end[measure] - start[measure], 4),
                    "percent_change": _percent_change(start[measure], end[measure]),
                })
    return {"results": results} if results else {"results": [], "note": "There is nothing to compare with."}


def _words(text: str) -> str:
    """Lower-case words with one space before each, so " model" finds "models" but not "remodel"."""
    return " " + re.sub(r"[\W_]+", " ", text.lower())


def _find_sections(text: str) -> list[dict]:
    """Find the documentation sections that share words with a text, best match first."""
    words = {word for word in _words(text).split() if len(word) > 2} - STOP_WORDS
    # The first letters are enough: "deployed" should find "deployment", and "models" should find "model".
    terms = {word.removesuffix("s")[:6] for word in words}

    found = []
    for path in sorted(DOCS_PATH.glob("[!.]*.md")):
        parts = [path.stem, *re.split(r"(?m)^#+ +(.+)$", path.read_text(encoding="utf-8"))]
        for heading, body in zip(parts[::2], parts[1::2]):
            weights = {_words(path.stem): 3, _words(heading): 2, _words(body): 1}
            relevance = sum(weight for term in terms for place, weight in weights.items() if f" {term}" in place)
            if relevance and body.strip():
                found.append({
                    "source": path.name,
                    "section": heading,
                    "relevance": relevance,
                    "text": body.strip()[:MAX_EVIDENCE_CHARS],
                })
    return sorted(found, key=lambda section: section["relevance"], reverse=True)


def retrieve_docs(question: str) -> dict:
    """Return the documentation sections that match a question, whole, because an excerpt can end before the answer."""
    names_nothing = not {word for word in _words(question).split() if len(word) > 2} - STOP_WORDS
    documents, size = [], 0
    for section in _find_sections("architecture deployment" if names_nothing else question):
        size += len(section["text"])
        if size > MAX_EVIDENCE_CHARS:
            break
        documents.append(section)
    return {"documents": documents} if documents else {"documents": [], "note": "No matching documentation found."}
