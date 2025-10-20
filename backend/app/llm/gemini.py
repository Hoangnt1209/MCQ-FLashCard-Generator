"""Gemini LLM integration"""

import asyncio
import logging
from typing import Optional

from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import AppSettings

logger = logging.getLogger(__name__)


async def chat_with_gemini(
    settings: AppSettings,
    model: str,
    messages: list[BaseMessage],
    api_key_override: Optional[str] = None,
) -> str:
    """
    Chat with Gemini model.

    Args:
        settings: Application settings
        model: Model name
        messages: List of messages
        api_key_override: Optional API key override

    Returns:
        Response string
    """
    api_key = api_key_override or settings.gemini_api_key
    if not api_key:
        raise ValueError("Gemini API key is required")

    # Extract model name from full model path
    normalized_model = model.split("/")[-1].strip()

    chat = ChatGoogleGenerativeAI(
        model=normalized_model, google_api_key=api_key
    )

    try:
        response = await asyncio.to_thread(chat.invoke, messages)
    except Exception as exc:
        logger.error("Failed to generate Gemini response: %s", exc)
        raise

    if isinstance(response, BaseMessage):
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content

    if isinstance(response, str) and response.strip():
        return response

    raise ValueError("Gemini response was empty")
