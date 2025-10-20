"""RAG endpoints"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.db import get_session
from app.rag.query import run_rag
from app.schemas.rag import (
    ChunkResult,
    IndexFilesRequest,
    IndexFilesResponse,
    RAGSearchRequest,
    RAGSearchResponse,
)

router = APIRouter(prefix="/rag", tags=["RAG"])
logger = logging.getLogger(__name__)


@router.post("/search", response_model=RAGSearchResponse)
async def rag_search(
    request: RAGSearchRequest,
    session: Session = Depends(get_session),
) -> RAGSearchResponse:
    """
    Search indexed documents using RAG.

    This implements the rag.search tool from user_request.md.
    """
    filters = request.filters or {}
    source_ids = filters.get("source_ids")
    deck_id = filters.get("desk_id") or filters.get("deck_id")

    try:
        results = run_rag(
            request.query,
            top_k=request.top_k,
            source_ids=source_ids,
            deck_id=deck_id,
            session=session,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    chunks = [
        ChunkResult(
            chunk_id=r.chunk_id,
            source_id=r.source_id,
            source_name=r.source_name,
            page_or_loc=r.page_or_loc,
            text=r.text,
            score=r.score,
        )
        for r in results
    ]

    return RAGSearchResponse(chunks=chunks)


@router.post("/index", response_model=IndexFilesResponse)
async def index_files(
    request: IndexFilesRequest,
    session: Session = Depends(get_session),
) -> IndexFilesResponse:
    """Index files into the RAG vector store"""
    from app.core.config import get_settings
    from app.models.entities import SourceFile
    from app.rag.index import (
        index_source_file,
        reset_index,
        set_embedding_model_override,
    )

    settings = get_settings()
    upload_dir = settings.get_upload_dir()

    total_chunks = 0
    files_indexed = 0
    skipped = []

    embedding_override = (request.embedding_model or "").strip() or None
    if set_embedding_model_override(embedding_override):
        reset_index()

    for file_id in request.file_ids:
        source_file = session.get(SourceFile, file_id)
        if not source_file:
            skipped.append(file_id)
            continue

        file_path = upload_dir / source_file.stored_filename
        if not file_path.exists():
            skipped.append(file_id)
            continue

        try:
            chunk_count = index_source_file(session, file_id, file_path)
            total_chunks += chunk_count
            files_indexed += 1
        except Exception as exc:  # noqa: PERF203 - simple loop control
            session.rollback()
            skipped.append(file_id)
            logger.warning("Indexing %s failed: %s", file_id, exc)
            continue

    return IndexFilesResponse(
        indexed=total_chunks,
        files_indexed=files_indexed,
        skipped=skipped,
    )
