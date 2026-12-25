# Data Research Agent Architecture

The Data Research Agent is a LangGraph workflow for analytical questions. It combines retrieval, SQL-based analysis, and lightweight computation.

## Architecture Overview

- User question enters the LangGraph router.
- The router plans which tools the question needs: retrieval, SQL analysis, calculator logic, or several of them in turn.
- A follow-up question takes what it leaves out from the questions before it.
- Retrieval searches the curated knowledge base for architecture and deployment context.
- SQL queries use a safe SQLite business dataset for revenue and performance metrics.
- Calculator functions compute growth, percentage change, averages, and deltas, from SQL results or from numbers in the question.
- The final node synthesizes the evidence and returns a concise answer with source references.

## Deployment Architecture

The application is designed for a simple deployment model:

1. Backend: FastAPI service.
2. Frontend: Next.js application.
3. Data layer: SQLite for a small business dataset and metadata.
4. Retrieval layer: markdown knowledge documents.
5. Evaluation: automated suite that checks whether each test question leads to the right tools and the right evidence.

## Data Model

The analytical dataset is a small sample dataset with one row per quarter, from Q1 2023 to Q4 2025. It contains revenue, cost, profit, customer counts, and conversion rate, by region (North, South), product (Core Platform, Analytics Suite), and channel (Enterprise, Self-serve). The table name is revenue_metrics. This allows year-over-year analysis and comparison across regions.

## Reliability Principles

- Restrict SQL to read-only operations.
- Validate tool inputs before execution.
- Return source references and error context to the user.
- Keep the graph explicit and state-driven.
