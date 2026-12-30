# Data Research Agent

A tool-using research agent that answers analytical questions by picking the right tool for the job (retrieval, SQL or a calculator) instead of sending everything through one generic chat response. The agent is a LangGraph `StateGraph`: a router node plans which tools a question needs, the tool nodes gather the evidence, and a final node lets the LLM write the answer from it. Built by extending the open-source ai-chatkit project by pasonk as a base, with the routing logic, tools, and evaluation suite below layered on top.

## What it does

- **Retrieval** answers architecture and documentation questions from a small curated knowledge base
- **SQL** answers questions about a small sample dataset of business metrics (2023 to 2025). The database is read-only
- **Calculator** works out changes and differences between the rows SQL found, and arithmetic on numbers in the question, such as "2+2" or "(3 + 4) × 2"
- **Follow-ups** such as "And in 2024?" take what they leave out from the questions before them

One question can need several tools. "Calculate the percentage increase from 2024 to 2025 revenue" runs SQL for the two totals, then the calculator on them.

```mermaid
flowchart TD
    Question --> Router
    Router --> Retrieval
    Router --> SQL
    Router --> Calculator
    SQL -->|rows| Calculator
    Retrieval --> LLM
    SQL --> LLM
    Calculator --> LLM
    LLM --> Answer
```

## Tech stack

Python · FastAPI · LangGraph · LangChain · SQLite · Next.js · Tailwind CSS

## Running locally

**Backend** (uses `uv` for dependency management)
```bash
cd backend
cp .env.example .env
uv sync
uv run app/run_server.py
```

**Frontend** (in a second terminal; needs Node.js 20.9 or newer; `.env.local` tells the UI where the backend is)
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Then open `http://localhost:3000`.

An LLM API key (see [backend/.env.example](backend/.env.example)) is only needed to run the live chat agent. It uses OpenAI's `gpt-6-luna` (not on the free tier) unless you set `DEFAULT_MODEL`. The planning and the tools in `agent_logic.py` are plain Python with no external calls, so `evaluation/evaluate.py` runs standalone.

## Deploying

[vercel.json](vercel.json) runs both parts as one Vercel project, with the UI at `/` and the backend at `/api`. (Several services in one project is a beta feature of Vercel.) Import the repo in Vercel, add these environment variables, and deploy:

| Variable | Value |
|---|---|
| `OPENAI_API_KEY` | The key for your LLM provider |
| `OPENAI_BASE_URL` | The address of an OpenAI-compatible provider, such as `https://api.groq.com/openai/v1`. Leave it out for OpenAI |
| `DEFAULT_MODEL` | The model name at that provider, such as `openai/gpt-oss-120b` |

After changing a variable, redeploy. The site is public and every question uses your LLM quota, so add a rate limit for the path `/api/chat` in the project's Firewall settings.

## Evaluation

[evaluation/test_cases.json](evaluation/test_cases.json) has 19 questions, each with the evidence the agent should gather: the exact rows and numbers, the right document, or a refusal. Run them from the repo root, without installing anything:

```bash
python3 -m evaluation.evaluate
```

| | Result |
|---|---|
| Right tools | 19/19 |
| Right evidence | 19/19 |

The cases and the rules were written together, so this shows that these questions keep working, not that every question will. No LLM is called: the evaluation checks the facts the LLM is given, not the sentences it writes about them.

The same cases also run through the real LangGraph agent, along with tests for other phrasings and for the API:

```bash
cd backend
uv run pytest
```

## A real bug, and an evaluation that could not see it

The first router matched "average", "revenue" and "metric" too eagerly and sent those questions to retrieval, so *"What was the average revenue in 2025?"* searched the documentation. The second router fixed that, and the evaluation reported 75% tool selection and 92% task success on 12 cases.

But that evaluation only checked which tool ran and whether it returned something. It could not see that:

- *"What was the average revenue in 2025?"* now went to a calculator that had no data to work with
- *"Calculate the percentage increase from 2024 to 2025 revenue"* came back as 0.05%, because the calculator compared the numbers 2024 and 2025. The answer is 21.07%
- *"Compare cost in 2024 and 2025"* returned the average revenue, without a warning

Comparing the evidence itself with the right answers showed that only 6 of the 12 cases were right. The app and the evaluation also had separate copies of the router and the tools, so the evaluation was not testing what users got. Now there is one planner, used by both:

| | Right tools | Right evidence |
|---|---|---|
| First router (kept as `buggy_route_user_question` in [`agent_logic.py`](backend/app/agent_logic.py)) | 4/12 | not measured |
| Second router | 7/12 | 6/12 |
| Planner | 12/12 | 12/12 |

The table uses the original 12 cases, and a case only counts if every tool it needs was used, which is stricter than the 75% above. The other 7 cases cover follow-ups, questions about data that does not exist, and wordings that used to go wrong.

## Design notes

- The plan comes from explicit rules, not a hidden model decision, so a wrong answer can be traced to the rule behind it. It also means one LLM call per question.
- SQL is built from fixed column names and the years in the question, never from the user's own words, and runs on a read-only database. A request to change data is refused.
- The LLM sees the SQL query next to its result, so it can say when the query does not quite match the question.
- The browser keeps the conversation and sends it along with each question. The server stores nothing.

## Limitations

- The planner knows a fixed vocabulary. A question that uses other words for the data gets no SQL result, and the LLM then says what is missing.
- Retrieval is a small curated set of docs, not a vector index at scale.
- The evaluation is a small set of hand-written cases, not a held-out benchmark.

## Attribution

Built by extending the open-source ai-chatkit project by pasonk for the chat infrastructure and app scaffold. The planning logic, tools (retrieval/SQL/calculator), evaluation suite, and the bug fixes documented above are the work done on top of that base.
