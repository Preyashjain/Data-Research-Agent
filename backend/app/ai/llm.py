import re
from functools import cache
from typing import TypeAlias


from langchain_community.chat_models import FakeListChatModel, tongyi
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_deepseek import ChatDeepSeek
from langchain_community.chat_models import ChatTongyi




from core.config import settings

OPENAI_NAME = re.compile(r"gpt-|chatgpt-|ft:|o\d")


class FakeToolModel(FakeListChatModel):
    def __init__(self, responses: list[str]):
        super().__init__(responses=responses)

    def bind_tools(self, tools):
        return self


class MissingApiKey(Exception):
    """The provider of the configured model needs an API key, and none is set."""

    def __init__(self, setting: str):
        super().__init__(f"{setting} is not set")
        self.setting = setting


class NoKeyModel:
    """Stands in for a model whose API key is not set: the server starts, and every answer fails with MissingApiKey."""

    def __init__(self, setting: str):
        self.setting = setting

    async def ainvoke(self, messages):
        raise MissingApiKey(self.setting)


ModelT: TypeAlias = (
    ChatOpenAI | ChatOllama | ChatDeepSeek | FakeToolModel | ChatTongyi | NoKeyModel
)



@cache
def get_model(model_name: str | None, /) -> ModelT:
    """Create the chat model for a model name. The name decides the provider.

    Raises ValueError for a name that matches no provider. OpenAI-compatible and DeepSeek models without
    an API key are replaced by a NoKeyModel, so that each answer says which setting is missing.
    """
    name = model_name or settings.DEFAULT_MODEL

    if name == "fake":
        return FakeToolModel(responses=["This is a test response from the fake model."])

    if name == "ollama":
        return ChatOllama(
            model=settings.OLLAMA_MODEL or "llama3.1",
            temperature=0.5,
            base_url=settings.OLLAMA_BASE_URL,
        )

    if name.startswith("deepseek-"):
        if not settings.DEEPSEEK_API_KEY:
            return NoKeyModel("DEEPSEEK_API_KEY")
        return ChatDeepSeek(
            model=name,
            temperature=0.5,
            streaming=True,
            api_key=settings.DEEPSEEK_API_KEY,
        )

    if name.startswith("qwen-"):
        return ChatTongyi(model=name, temperature=0.5, streaming=True, api_key=settings.DASHSCOPE_API_KEY)

    # A custom OPENAI_BASE_URL can serve models under any name.
    if settings.OPENAI_BASE_URL or OPENAI_NAME.match(name):
        if not settings.OPENAI_API_KEY:
            return NoKeyModel("OPENAI_API_KEY")
        # No temperature: OpenAI's reasoning models, such as gpt-6-luna, reject it.
        return ChatOpenAI(
            model=name,
            streaming=True,
            api_key=settings.OPENAI_API_KEY,
            # Always pass an address: the client would take a blank OPENAI_BASE_URL in .env literally.
            base_url=settings.OPENAI_BASE_URL or "https://api.openai.com/v1",
        )

    raise ValueError(
        f"Unknown model {name!r}. Set DEFAULT_MODEL in backend/.env to an OpenAI (gpt-...), "
        "DeepSeek (deepseek-...) or Qwen (qwen-...) model, or to 'ollama' or 'fake'. "
        "For any other name, set OPENAI_BASE_URL to the OpenAI-compatible server that has it."
    )
