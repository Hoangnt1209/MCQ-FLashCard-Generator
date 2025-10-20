"""Database models for the flashcard system"""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, Relationship, SQLModel


class CardTypeEnum(str, Enum):
    """Flashcard type enumeration"""

    QA = "qa"
    CLOZE = "cloze"
    MCQ = "mcq"


class CreatedViaEnum(str, Enum):
    """Source of card creation"""

    RAG = "rag"
    MANUAL = "manual"


class AlgorithmEnum(str, Enum):
    """Spaced repetition algorithm"""

    LEITNER = "leitner"
    SM2 = "sm2"
    CUSTOM = "custom"


class SourceFile(SQLModel, table=True):
    """Uploaded source file metadata"""

    __tablename__ = "source_files"

    id: str = Field(primary_key=True)
    original_filename: str
    stored_filename: str
    size: int
    indexed: bool = Field(default=False)
    chunk_count: int = Field(default=0)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    chunks: List["Chunk"] = Relationship(back_populates="source_file")


class Chunk(SQLModel, table=True):
    """Text chunk from a source file with vector embedding"""

    __tablename__ = "chunks"

    id: str = Field(primary_key=True)
    source_id: str = Field(foreign_key="source_files.id")
    text: str
    page_or_loc: Optional[str] = None  # Page number or location identifier
    metadata_: dict = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    source_file: "SourceFile" = Relationship(back_populates="chunks")
    source_links: List["SourceLink"] = Relationship(back_populates="chunk")


class Deck(SQLModel, table=True):
    """Flashcard deck (called 'desk' in user requirements)"""

    __tablename__ = "decks"

    id: str = Field(primary_key=True)
    name: str
    description: Optional[str] = None
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    source_ids: list[str] = Field(
        default_factory=list, sa_column=Column(JSON)
    )  # Track which sources this desk is based on
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    flashcards: List["Flashcard"] = Relationship(
        back_populates="deck",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Flashcard(SQLModel, table=True):
    """Individual flashcard with RAG grounding"""

    __tablename__ = "flashcards"

    id: str = Field(primary_key=True)
    deck_id: str = Field(foreign_key="decks.id")

    # Card content
    type: CardTypeEnum = Field(default=CardTypeEnum.QA)
    question: str = Field(alias="front")
    answer: str = Field(alias="back")
    distractors: list[str] = Field(
        default_factory=list, sa_column=Column(JSON)
    )

    # Metadata
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    difficulty: Optional[int] = None  # 1-5, or None for auto
    created_via: CreatedViaEnum = Field(default=CreatedViaEnum.RAG)
    notes: Optional[str] = None

    # Spaced Repetition Data (SM2 algorithm)
    ease_factor: float = Field(default=2.5)
    interval: int = Field(default=0)
    repetitions: int = Field(default=0)
    next_review: Optional[datetime] = None
    last_reviewed: Optional[datetime] = None

    # Leitner system data
    leitner_box: int = Field(default=0)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    deck: Deck = Relationship(back_populates="flashcards")
    source_links: List["SourceLink"] = Relationship(
        back_populates="flashcard",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    study_records: List["StudyRecord"] = Relationship(
        back_populates="flashcard")


class SourceLink(SQLModel, table=True):
    """Links flashcards to the RAG chunks that ground them"""

    __tablename__ = "source_links"

    id: str = Field(primary_key=True)
    flashcard_id: str = Field(foreign_key="flashcards.id")
    chunk_id: str = Field(foreign_key="chunks.id")

    # Copied for quick access (denormalized)
    source_id: str
    page_or_loc: Optional[str] = None
    evidence: str  # Short snippet or hash of the evidence

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    flashcard: "Flashcard" = Relationship(back_populates="source_links")
    chunk: "Chunk" = Relationship(back_populates="source_links")


class StudySession(SQLModel, table=True):
    """Study session with spaced repetition configuration"""

    __tablename__ = "study_sessions"

    id: str = Field(primary_key=True)
    deck_id: Optional[str] = Field(default=None, foreign_key="decks.id")
    algorithm: AlgorithmEnum = Field(default=AlgorithmEnum.SM2)

    # Session configuration
    target_count: int = Field(default=20)
    new_ratio: float = Field(default=0.3)  # Ratio of new cards
    learning_ratio: float = Field(default=0.4)  # Ratio of cards being learned
    review_ratio: float = Field(default=0.3)  # Ratio of cards for review

    started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

    # Relationships
    study_records: List["StudyRecord"] = Relationship(back_populates="session")


class StudyRecord(SQLModel, table=True):
    """Individual card review within a study session"""

    __tablename__ = "study_records"

    id: str = Field(primary_key=True)
    session_id: str = Field(foreign_key="study_sessions.id")
    flashcard_id: str = Field(foreign_key="flashcards.id")

    rating: int  # 0-5 quality rating (SM2: 0-5, where 3+ is pass)
    response_time_ms: Optional[int] = None
    reviewed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    # Relationships
    session: "StudySession" = Relationship(back_populates="study_records")
    flashcard: "Flashcard" = Relationship(back_populates="study_records")
