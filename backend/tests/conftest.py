import os

os.environ["DEFAULT_MODEL"] = "fake"  # before the app reads backend/.env, so that the tests never call a real LLM

import pytest
from langchain_core.messages import AIMessage

from ai.agent import data_research_agent as agent_module


class RecordingModel:
    """Stands in for the LLM and keeps what it was sent."""

    async def ainvoke(self, messages):
        self.messages = messages
        return AIMessage(content="The answer.")


@pytest.fixture
def llm(monkeypatch):
    model = RecordingModel()
    monkeypatch.setattr(agent_module, "get_model", lambda name: model)
    return model
