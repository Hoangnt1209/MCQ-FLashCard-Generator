"""Ollama LLM integration"""

import asyncio
import logging
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_ollama.chat_models import ChatOllama

from app.core.config import AppSettings

logger = logging.getLogger(__name__)


async def chat_with_ollama(
    settings: AppSettings, model: str, messages: list[BaseMessage]
) -> str:
    """
    Chat with Ollama model.

    Args:
        settings: Application settings
        model: Model name
        messages: List of messages

    Returns:
        Response string
    """
    chat_kwargs: dict[str, Any] = {
        "base_url": settings.ollama_base_url,
        "model": model,
    }
    if settings.ollama_keep_alive:
        chat_kwargs["keep_alive"] = settings.ollama_keep_alive

    chat = ChatOllama(**chat_kwargs)

    try:
        response = await asyncio.to_thread(chat.invoke, messages)
    except Exception as exc:
        logger.error("Failed to generate Ollama response: %s", exc)
        raise

    if isinstance(response, BaseMessage):
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content

    if isinstance(response, str) and response.strip():
        return response

    raise ValueError("Ollama response was empty")


def convert_history_to_messages(
    history: list[dict[str, str]], system_prompt: str | None = None
) -> list[BaseMessage]:
    """
    Convert chat history to LangChain messages.

    Args:
        history: List of chat history entries
        system_prompt: Optional system prompt

    Returns:
        List of LangChain messages
    """
    messages: list[BaseMessage] = []

    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))

    for entry in history:
        role = entry.get("role", "user")
        content = entry.get("content", "")

        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))

    return messages
