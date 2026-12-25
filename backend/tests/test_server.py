"""Runs the backend the way Vercel does: from server.py, with /api in front of every path."""

import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]


def test_vercel_can_load_the_app():
    # In its own process, because pytest has already put app/ on the import path
    result = subprocess.run([sys.executable, "-c", "from server import app"], cwd=BACKEND, capture_output=True, text=True)

    assert result.returncode == 0, result.stderr


def test_the_deployed_backend_answers_under_api(llm):
    from server import app

    response = TestClient(app).post("/api/chat/stream", json={"message": "What was the average revenue in 2025?"})

    assert "The answer." in response.text


def test_the_deployed_api_docs_find_their_description():
    from server import app

    client = TestClient(app)

    assert "'/api/openapi.json'" in client.get("/api/docs").text
    assert "/chat/stream" in client.get("/api/openapi.json").json()["paths"]
