"""Chat endpoints"""

from fastapi import APIRouter, Depends, Header
from sqlmodel import Session

from app.db import get_session
from app.schemas.chat import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_agent import run_assistant_chat

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/assistant", response_model=AssistantChatResponse)
async def chat_assistant(
    payload: AssistantChatRequest,
    session: Session = Depends(get_session),
    x_gemini_api_key: str | None = Header(
        default=None, alias="X-Gemini-Api-Key"),
) -> AssistantChatResponse:
    """
    Chat with the assistant.

    Supports RAG search and optional flashcard generation.
    """
    return await run_assistant_chat(
        session=session,
        message=payload.message,
        history=[entry.model_dump() for entry in payload.history],
        llm_provider=payload.llm_provider,
        llm_model=payload.llm_model,
        tool_mode=payload.tool,
        api_key_override=x_gemini_api_key,
    )
