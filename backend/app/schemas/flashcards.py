"""Pydantic schemas for flashcard endpoints"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# Source Link Schema
class SourceLinkCreate(BaseModel):
    """Source link for RAG grounding"""

    chunk_id: str
    source_id: str
    page_or_loc: Optional[str] = None
    evidence: str = Field(..., description="Short snippet from chunk")


class SourceLinkResponse(BaseModel):
    """Source link response"""

    id: str
    chunk_id: str
    source_id: str
    page_or_loc: Optional[str] = None
    evidence: str
    created_at: datetime


# Flashcard Schemas
class FlashcardCreate(BaseModel):
    """Create flashcard request"""

    deck_id: str
    type: Literal["qa", "cloze", "mcq"] = "qa"
    front: str = Field(..., min_length=1, alias="question")
    back: str = Field(..., min_length=1, alias="answer")
    distractors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    difficulty: Optional[int] = Field(default=None, ge=1, le=5)
    source_links: list[SourceLinkCreate] = Field(
        default_factory=list,
        description="RAG source links (required for rag-created cards)",
    )
    created_via: Literal["rag", "manual"] = "manual"
    notes: Optional[str] = None

    model_config = ConfigDict(populate_by_name=True)


class FlashcardUpdate(BaseModel):
    """Update flashcard request"""

    front: Optional[str] = Field(default=None, alias="question")
    back: Optional[str] = Field(default=None, alias="answer")
    distractors: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    difficulty: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = None

    model_config = ConfigDict(populate_by_name=True)


class FlashcardResponse(BaseModel):
    """Flashcard response"""

    id: str
    deck_id: str
    type: Literal["qa", "cloze", "mcq"]
    front: str
    back: str
    distractors: list[str]
    tags: list[str]
    difficulty: Optional[int]
    created_via: Literal["rag", "manual"]
    notes: Optional[str]

    # Spaced repetition data
    ease_factor: float
    interval: int
    repetitions: int
    next_review: Optional[datetime]
    last_reviewed: Optional[datetime]
    leitner_box: int

    # Source links
    source_links: list[SourceLinkResponse]

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FlashcardListResponse(BaseModel):
    """Paginated flashcard list"""

    items: list[FlashcardResponse]
    page: int
    page_size: int
    total: int


# Deck Schemas
class DeckCreate(BaseModel):
    """Create deck request"""

    name: str = Field(..., min_length=1)
    description: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)


class DeckUpdate(BaseModel):
    """Update deck request"""

    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    source_ids: Optional[list[str]] = None


class DeckResponse(BaseModel):
    """Deck response"""

    id: str
    name: str
    description: Optional[str]
    tags: list[str]
    source_ids: list[str]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Flashcard Generation Schemas
class FlashcardGenerationRequest(BaseModel):
    """Generate flashcards from RAG"""

    deck_id: str
    file_ids: Optional[list[str]] = Field(
        default=None,
        description="Source files to use (uses deck's source_ids if omitted)",
    )
    prompt: Optional[str] = Field(
        default=None, description="Additional instructions for generation"
    )
    count: int = Field(default=5, ge=1, le=20)


class FlashcardGenerationResponse(BaseModel):
    """Response from flashcard generation"""

    created: int
    cards: list[FlashcardResponse]


# Study Session Schemas
class StudySessionCreate(BaseModel):
    """Create study session request"""

    deck_id: Optional[str] = None
    algorithm: Literal["leitner", "sm2", "custom"] = "sm2"
    target_count: int = Field(default=20, ge=1, le=100)
    new_ratio: float = Field(default=0.3, ge=0, le=1)
    learning_ratio: float = Field(default=0.4, ge=0, le=1)
    review_ratio: float = Field(default=0.3, ge=0, le=1)


class StudySessionResponse(BaseModel):
    """Study session response"""

    session_id: str = Field(..., alias="id")
    card_ids: list[str]
    algorithm: Literal["leitner", "sm2", "custom"]
    started_at: datetime

    model_config = ConfigDict(populate_by_name=True)


class StudyRecordCreate(BaseModel):
    """Record a card review"""

    flashcard_id: str
    rating: int = Field(..., ge=0, le=5, description="Quality rating (0-5)")
    response_time_ms: Optional[int] = None


class StudyRecordResponse(BaseModel):
    """Study record response"""

    id: str
    session_id: str
    flashcard_id: str
    rating: int
    response_time_ms: Optional[int]
    reviewed_at: datetime

    model_config = ConfigDict(from_attributes=True)
