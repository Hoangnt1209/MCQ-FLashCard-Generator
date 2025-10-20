"""Pydantic schemas for RAG endpoints"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RAGSearchRequest(BaseModel):
    """Request for RAG search (rag.search tool)"""

    query: str = Field(..., description="Search query or topic")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of results")
    filters: Optional[dict] = Field(
        default=None,
        description="Optional filters (desk_id, source_ids)",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "What is attention mechanism?",
                "top_k": 5,
                "filters": {"source_ids": ["abc123"]},
            }
        }
    )


class ChunkResult(BaseModel):
    """Single chunk result from RAG search"""

    chunk_id: str
    source_id: str
    source_name: str
    page_or_loc: Optional[str] = None
    text: str
    score: Optional[float] = None


class RAGSearchResponse(BaseModel):
    """Response from RAG search"""

    chunks: list[ChunkResult] = Field(
        default_factory=list,
        description="Retrieved chunks with metadata",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "chunks": [
                    {
                        "chunk_id": "abc123",
                        "source_id": "file456",
                        "source_name": "transformers.pdf",
                        "page_or_loc": "45",
                        "text": "Attention mechanisms allow...",
                        "score": 0.92,
                    }
                ]
            }
        }
    )


class IndexFilesRequest(BaseModel):
    """Request to index files"""

    file_ids: list[str] = Field(default_factory=list)
    embedding_model: Optional[str] = Field(
        default=None,
        description="Optional embedding model override to use during indexing",
    )


class IndexFilesResponse(BaseModel):
    """Response from indexing files"""

    indexed: int
    files_indexed: int
    skipped: list[str] = Field(default_factory=list)
