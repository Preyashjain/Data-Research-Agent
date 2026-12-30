import logging
import re

import httpx
from fastapi import APIRouter, status
from fastapi.exceptions import HTTPException
from fastapi.responses import StreamingResponse

from uuid import uuid4
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langchain_core.runnables import RunnableConfig
from openai import APIConnectionError
from api.schema.chatSchema import UserInput, ChatMessage, StreamInput
from asyncio import CancelledError
from ai.agent.agents import get_agent, CompiledStateGraph
from ai.llm import MissingApiKey
from typing import Any
from utils.chat_utils import langchain_to_chat_message, remove_tool_calls, convert_message_content_to_string
from collections.abc import AsyncGenerator
import json

logger = logging.getLogger(__name__)

# How much of an earlier conversation is used, so that a long chat cannot make a request arbitrarily expensive.
MAX_EARLIER_MESSAGES = 40
MAX_EARLIER_MESSAGE_CHARS = 4000


chat_router = APIRouter(prefix="/chat", tags=["chat"],)


def _sse_response_example() -> dict[int, Any]:
    return {
        status.HTTP_200_OK: {
            "description": "Server Sent Event Response",
            "content": {
                "text/event-stream": {
                    "example": "data: {'type': 'token', 'content': 'Hello'}\n\ndata: {'type': 'token', 'content': ' World'}\n\ndata: end\n\n",
                    "schema": {"type": "string"},
                }
            },
        }
    }


@chat_router.post("/invoke")
async def invoke(user_input: UserInput) -> ChatMessage:
    """
    Use user input to invoke a proxy to get the final response.

    If no agent_id is provided, the default proxy will be used.
    Send the earlier messages as history to continue a dialogue. The run_id keyword argument will also be attached to the message for recording feedback.
    """
    agent: CompiledStateGraph = get_agent(user_input.agent_id)
    run_id = uuid4()
    try:
        response = await agent.ainvoke(_agent_input(user_input), RunnableConfig(run_id=run_id))
        output = langchain_to_chat_message(response["messages"][-1])
        output.run_id = str(run_id)
        return output
    except Exception as e:
        logger.error(f"An exception occurred: {e}")
        raise HTTPException(status_code=500, detail="Unexpected error")
    
    
@chat_router.post("/stream", response_class=StreamingResponse, responses=_sse_response_example())
async def stream(user_input: StreamInput) -> StreamingResponse:
    """
    流式传输代理的响应。
    
    """

    return StreamingResponse(
        message_generator(user_input),
        media_type="text/event-stream",
    )


def _agent_input(user_input: UserInput) -> dict[str, Any]:
    """The conversation, with the new question last."""
    earlier = [
        (HumanMessage if message.type == "human" else AIMessage)(message.content[:MAX_EARLIER_MESSAGE_CHARS])
        for message in user_input.history[-MAX_EARLIER_MESSAGES:]
    ]
    return {"messages": [*earlier, HumanMessage(user_input.message)]}


def _error_text(error: Exception) -> str:
    """Say what went wrong in our own words. The provider's text can name keys and accounts, so it stays in the log."""
    if isinstance(error, MissingApiKey):  # before the check for "api key" below, which means a rejected key
        return f"No API key is set for the LLM provider. Set {error.setting} in the backend's settings (on your own computer: backend/.env), then restart the backend."
    status_code = getattr(error, "status_code", None) or 0
    if status_code in (402, 429):
        return "The LLM provider's rate limit or quota has been reached. Wait a minute and try again, or check your plan with the provider."
    if status_code == 404:
        return "The LLM provider does not have the configured model. Check DEFAULT_MODEL in the backend's settings (on your own computer: backend/.env), then restart the backend."
    if status_code == 401 or re.search("api.?key", str(error), re.IGNORECASE):
        return "The LLM provider rejected the API key. Check the key in the backend's settings (on your own computer: backend/.env), then restart the backend."
    if status_code >= 500:
        return "The LLM provider is overloaded or unavailable. Try again in a moment."
    if isinstance(error, (APIConnectionError, httpx.TransportError, ConnectionError)):
        return "The connection to the LLM provider failed. Check the internet connection and the provider address in the backend's settings (on your own computer: backend/.env), then try again."
    return "Something went wrong while answering. The backend log has the details."


async def message_generator(
    user_input: StreamInput
) -> AsyncGenerator[str, None]:
    """
    An asynchronous generator for generating messages, used for the responses of streaming agents.
    """
    agent: CompiledStateGraph = get_agent(user_input.agent_id)
    run_id = uuid4()

    try:
        async for stream_event in agent.astream(
            _agent_input(user_input), RunnableConfig(run_id=run_id), stream_mode=["updates", "messages", "custom"]
        ):
            if not isinstance(stream_event, tuple):
                continue
            stream_mode, event = stream_event
            new_messages = []
            if stream_mode == "updates":
                for updates in event.values():
                    new_messages.extend(updates.get("messages", []))

            if stream_mode == "custom":
                new_messages = [event]

            for message in new_messages:
                try:
                    chat_message = langchain_to_chat_message(message)
                    chat_message.run_id = str(run_id)
                except Exception as e:
                    logger.error(f"Error parsing message: {e}")
                    yield f"data: {json.dumps({'type': 'error', 'content': 'Unexpected error'})}\n\n"
                    continue
                if chat_message.type == "human" and chat_message.content == user_input.message:
                    continue
                yield f"data: {json.dumps({'type': 'message', 'content': chat_message.model_dump()})}\n\n"

            if stream_mode == "messages":
                if not user_input.stream_tokens:
                    continue
                msg, metadata = event
                if "skip_stream" in metadata.get("tags", []):
                    continue

                if not isinstance(msg, AIMessageChunk):
                    continue
                content = remove_tool_calls(msg.content)
                if content:
                    yield f"data: {json.dumps({'type': 'token', 'content': convert_message_content_to_string(content)})}\n\n"
    except GeneratorExit:
        # Handle GeneratorExit gracefully
        logger.info("Stream closed by client")
        return
    except CancelledError:
        # Handle CancelledError gracefully
        logger.info("Stream cancelled")
        return
    except Exception as e:
        logger.error(f"Error in message generator: {e!r}")
        yield f"data: {json.dumps({'type': 'error', 'content': _error_text(e)})}\n\n"
    finally:
        yield f"data: {json.dumps({'type': 'end'})}\n\n"


