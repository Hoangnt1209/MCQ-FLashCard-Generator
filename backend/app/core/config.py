"""Application configuration using Pydantic settings"""

import os
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

try:  # pragma: no cover - optional dependency
    from dotenv import load_dotenv
except Exception:  # noqa: BLE001
    load_dotenv = None  # type: ignore[assignment]

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

if load_dotenv is not None:  # pragma: no cover - side-effect on import
    env_candidates = [
        PROJECT_ROOT / ".env",
        PROJECT_ROOT / "backend" / ".env",
    ]
    for candidate in env_candidates:
        if candidate.exists():
            load_dotenv(dotenv_path=candidate, override=False)


class AppSettings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = Field(
        default="sqlite:///./data/flashcards.db",
        description="Database connection URL",
        validation_alias=AliasChoices("DATABASE_URL"),
    )

    # LLM Providers
    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434",
        description="Base URL for the Ollama API server",
    )
    ollama_keep_alive: str | None = Field(
        default="24h",
        description="How long Ollama keeps models in memory after the last request",
        validation_alias=AliasChoices("OLLAMA_KEEP_ALIVE"),
    )
    gemini_api_key: str | None = Field(
        default=None,
        description="API key for the Gemini API",
        validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    gemini_require_generate_content: bool = Field(
        default=True,
        description="Filter Gemini models for 'generateContent'",
    )
    primary_llm_provider: Literal["ollama", "gemini"] = Field(
        default="ollama",
        description="Default provider to use when none is specified",
        validation_alias=AliasChoices("PRIMARY_LLM_PROVIDER"),
    )
    ollama_default_model: str | None = Field(
        default=None,
        description="Default Ollama model when clients omit one",
        validation_alias=AliasChoices("OLLAMA_LLM"),
    )
    gemini_default_model: str | None = Field(
        default=None,
        description="Default Gemini model when clients omit one",
        validation_alias=AliasChoices("GEMINI_LLM"),
    )

    # File Storage
    upload_dir: Path = Field(
        default="data/uploads",
        description="Directory where uploaded source files are stored",
        validation_alias=AliasChoices("UPLOAD_DIR"),
    )
    index_dir: Path = Field(
        default="data/index",
        description="Directory used for persisted vector indices",
        validation_alias=AliasChoices("INDEX_DIR"),
    )
    max_file_size_mb: int = Field(
        default=30,
        description="Maximum upload size in megabytes",
        validation_alias=AliasChoices("MAX_FILE_SIZE_MB"),
    )

    # RAG Configuration
    chunk_size: int = Field(
        default=800,
        description="Characters per chunk when indexing",
        validation_alias=AliasChoices("CHUNK_SIZE"),
    )
    chunk_overlap: int = Field(
        default=120,
        description="Number of characters to overlap between adjacent chunks",
        validation_alias=AliasChoices("CHUNK_OVERLAP"),
    )
    embedding_model: str = Field(
        default="nomic-embed-text",
        description="Ollama embedding model to use for RAG",
        validation_alias=AliasChoices("EMBEDDING_MODEL"),
    )

    # Flashcard Generation
    default_flashcard_count: int = Field(
        default=5,
        description="Default number of flashcards to generate",
    )

    # API Server
    port: int = Field(
        default=8000,
        description="Port for the FastAPI server",
        validation_alias=AliasChoices("PORT"),
    )
    frontend_port: int = Field(
        default=5173,
        description="Port for the frontend development server",
        validation_alias=AliasChoices("FRONTEND_PORT"),
    )

    # RAG Search
    top_k: int = Field(
        default=5,
        description="Number of top chunks to retrieve in RAG search",
        validation_alias=AliasChoices("TOP_K"),
    )

    # Embedding Model Override
    ollama_embed_model: str | None = Field(
        default=None,
        description="Override Ollama embedding model",
        validation_alias=AliasChoices("OLLAMA_EMBED_MODEL"),
    )

    # Qdrant Vector Store
    qdrant_url: str | None = Field(
        default=None,
        description="Base URL for a managed Qdrant instance",
        validation_alias=AliasChoices("QDRANT_URL"),
    )
    qdrant_api_key: str | None = Field(
        default=None,
        description="API key for the Qdrant service",
        validation_alias=AliasChoices("QDRANT_API_KEY"),
    )
    qdrant_collection: str = Field(
        default="flashcard_docs",
        description="Collection name used by the Qdrant vector store",
        validation_alias=AliasChoices("QDRANT_COLLECTION"),
    )
    qdrant_location: str | None = Field(
        default=None,
        description="Local filesystem path or ':memory:' for embedded Qdrant",
        validation_alias=AliasChoices("QDRANT_LOCATION"),
    )
    qdrant_prefer_grpc: bool = Field(
        default=False,
        description="Prefer gRPC transport for Qdrant when available",
        validation_alias=AliasChoices("QDRANT_PREFER_GRPC"),
    )

    @model_validator(mode="after")
    def _coerce_paths(self) -> "AppSettings":
        """Ensure directory settings are always Path objects."""
        if not isinstance(self.upload_dir, Path):
            self.upload_dir = Path(self.upload_dir)
        if not isinstance(self.index_dir, Path):
            self.index_dir = Path(self.index_dir)
        return self

    def model_post_init(self, __context: object) -> None:
        """Propagate environment variables required by third-party clients."""
        if self.ollama_base_url:
            current_host = os.environ.get("OLLAMA_HOST")
            if current_host != self.ollama_base_url:
                os.environ["OLLAMA_HOST"] = self.ollama_base_url

        if self.database_url.startswith("sqlite"):
            # Normalise relative SQLite paths so the app works regardless of CWD.
            try:
                from sqlalchemy.engine.url import make_url
            except ImportError:  # pragma: no cover - safety for minimal installs
                return

            url = make_url(self.database_url)
            database_path = url.database
            if not database_path or database_path == ":memory:":
                return

            db_path = Path(database_path)
            if not db_path.is_absolute():
                db_path = (PROJECT_ROOT / db_path).resolve()
            else:
                db_path = db_path.resolve()

            db_path.parent.mkdir(parents=True, exist_ok=True)
            self.database_url = url.set(database=str(db_path)).render_as_string(
                hide_password=False
            )

    def get_upload_dir(self) -> Path:
        """Get upload directory as Path, creating if needed"""
        directory = self.upload_dir
        if not directory.is_absolute():
            directory = (PROJECT_ROOT / directory).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def get_index_dir(self) -> Path:
        """Get index directory as Path, creating if needed"""
        directory = self.index_dir
        if not directory.is_absolute():
            directory = (PROJECT_ROOT / directory).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def resolve_qdrant_location(
        self,
        create: bool = True,
        override: str | None = None,
    ) -> str | None:
        """Resolve an embedded Qdrant location, optionally creating directories."""
        url_value = (self.qdrant_url or "").strip()
        raw_location = (override or "").strip()

        if not raw_location:
            if url_value and "://" not in url_value:
                raw_location = url_value
            elif self.qdrant_location:
                raw_location = str(self.qdrant_location).strip()

        if not raw_location:
            if url_value and "://" in url_value:
                return None
        elif raw_location == ":memory:":
            return ":memory:"

        if raw_location:
            location_path = Path(raw_location)
            if not location_path.is_absolute():
                location_path = (PROJECT_ROOT / location_path).resolve()
            if create:
                location_path.mkdir(parents=True, exist_ok=True)
            return str(location_path)

        base_dir = self.index_dir
        if not base_dir.is_absolute():
            base_dir = (PROJECT_ROOT / base_dir).resolve()
        if create:
            base_dir.mkdir(parents=True, exist_ok=True)

        location_path = (base_dir / "qdrant").resolve()
        if create:
            location_path.mkdir(parents=True, exist_ok=True)
        return str(location_path)


def get_settings() -> AppSettings:
    """Get settings instance"""
    return AppSettings()
