"""Pydantic schemas for chat endpoints"""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatHistoryEntry(BaseModel):
    """Single chat history entry"""

    role: Literal["user", "assistant"]
    content: str


class AssistantChatRequest(BaseModel):
    """Request for assistant chat"""

    message: str = Field(..., min_length=1)
    history: list[ChatHistoryEntry] = Field(default_factory=list)
    llm_provider: Optional[Literal["ollama", "gemini"]] = None
    llm_model: Optional[str] = None
    tool: Optional[Literal["auto", "rag_search", "flashcard_designer", "none", "off"]] = None


class Citation(BaseModel):
    """Citation from RAG search"""

    file_id: str = Field(..., alias="fileId")
    file_name: str = Field(..., alias="fileName")
    chunk_id: str = Field(..., alias="chunkId")
    page: Optional[int] = None
    score: Optional[float] = None

    model_config = ConfigDict(populate_by_name=True)


class ToolCall(BaseModel):
    """Tool call information"""

    name: str
    arguments: Optional[dict] = None


class FlashcardPreview(BaseModel):
    """Preview of flashcard in chat"""

    front: str
    back: str
    tags: list[str] = Field(default_factory=list)


class AssistantChatResponse(BaseModel):
    """Response from assistant chat"""

    answer: str
    citations: list[Citation] = Field(default_factory=list)
    used_tools: list[ToolCall] = Field(default_factory=list)
    flashcards: list[FlashcardPreview] = Field(default_factory=list)

