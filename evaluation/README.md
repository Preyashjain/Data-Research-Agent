# Evaluation

Checks that the agent picks the right tools for a question and that those tools find the right facts.

## Test cases

[test_cases.json](test_cases.json) has 19 hand-written questions. `expected` lists the tools each one needs and the evidence they should return:

- `sql`: the exact rows, or `"refused"` for a request to change data
- `calculator`: the result of each calculation
- `retrieval`: the document that should come first, or `null` if none fits

`earlier_questions` makes a case a follow-up. The numbers were checked against the table with separate SQL queries.

## How to run

From the repo root, with nothing installed but Python:

```bash
python3 -m evaluation.evaluate
```

The report has the score for the right tools and for the right evidence, both per tool and per case, and the time without the LLM. `first_router_right_tools` is the score of the project's first router on the same cases.

## What it does not show

No LLM is called, so the wording of the final answer is not checked. The cases were written together with the rules, so a full score means that these questions keep working, not that every question will.
