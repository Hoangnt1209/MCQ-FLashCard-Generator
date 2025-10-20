"""High-level RAG querying utilities."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional, Sequence

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from sqlmodel import Session, select

from app.models.entities import Chunk, SourceFile
from app.rag.index import get_vector_store

logger = logging.getLogger(__name__)

try:  # Pydantic v2 helper
    from pydantic import ConfigDict
except ImportError:  # pragma: no cover - fallback for environments without pydantic
    ConfigDict = dict  # type: ignore[assignment]


def _allow_extra_attributes_on_chat_model() -> None:
    """Ensure BaseChatModel permits ad-hoc attributes for test doubles."""
    try:
        BaseChatModel.__config__.extra = "allow"  # type: ignore[attr-defined]
        return
    except AttributeError:
        config = getattr(BaseChatModel, "model_config", None)

    if config is None:
        BaseChatModel.model_config = ConfigDict(extra="allow")  # type: ignore[attr-defined]
    elif isinstance(config, dict):
        config["extra"] = "allow"
    else:
        try:
            config.extra = "allow"  # type: ignore[attr-defined]
        except AttributeError:
            BaseChatModel.model_config = ConfigDict(extra="allow")  # type: ignore[attr-defined]


_allow_extra_attributes_on_chat_model()


@dataclass(slots=True)
class RAGResult:
    """Single chunk returned from the vector store."""

    chunk_id: str
    source_id: str
    source_name: str
    page_or_loc: str | None
    text: str
    score: float = 0.0


@dataclass(slots=True)
class Citation:
    """Lightweight citation payload used by the assistant flow and tests."""

    file_id: str
    file_name: str
    chunk_id: str
    page_or_loc: str | None
    score: float


def _resolve_source_name(session: Session | None, source_id: str, fallback: str) -> str:
    """Resolve a human-friendly source name using the database when possible."""
    if not source_id:
        return fallback
    if session is None:
        return fallback

    source = session.get(SourceFile, source_id)
    return source.original_filename if source else fallback


def _format_context(results: Sequence[RAGResult]) -> str:
    """Format retrieved chunks into a prompt friendly context block."""
    parts = []
    for idx, result in enumerate(results, start=1):
        ref = result.source_name or result.source_id or "Source"
        if result.page_or_loc:
            ref += f" (p.{result.page_or_loc})"
        snippet = result.text.strip()
        parts.append(f"{idx}. [{ref}] {snippet}")
    return "\n\n".join(parts)


def _invoke_llm(
    llm: BaseChatModel,
    query: str,
    context: str,
) -> str:
    """Invoke the supplied chat model and normalise the response into text."""
    prompt = (
        "You are a helpful assistant. Use the provided context to answer the user.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}"
    )

    try:
        response = llm.invoke(prompt)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("LLM invocation failed: %s", exc)
        return ""

    if isinstance(response, AIMessage):
        return response.content
    if hasattr(response, "content"):
        return getattr(response, "content")
    if isinstance(response, str):
        return response
    if isinstance(response, dict):
        return str(response.get("content") or response)
    return str(response)


def run_rag(
    query: str,
    *,
    top_k: int = 5,
    source_ids: Optional[Sequence[str]] = None,
    deck_id: Optional[str] = None,
    session: Session | None = None,
    only_sources: bool = False,
    llm: BaseChatModel | None = None,
    embeddings: Embeddings | None = None,
):
    """
    Execute a RAG lookup.

    When ``only_sources`` is False (the default) this returns a list of
    :class:`RAGResult` instances. When ``only_sources`` is True the function
    instead returns a ``(answer, citations)`` tuple, mirroring the expectations
    in ``tests/test_rag.py``.
    """
    if not query.strip():
        return [] if not only_sources else ("", [])

    resolved_sources = list(source_ids) if source_ids else []

    if not resolved_sources and deck_id and session is not None:
        from app.models.entities import Deck

        deck = session.get(Deck, deck_id)
        if deck and deck.source_ids:
            resolved_sources = list(deck.source_ids)

    store = get_vector_store(embeddings)

    where_filter = None
    if resolved_sources:
        where_filter = {"source_id": {"$in": resolved_sources}}

    try:
        results = store.similarity_search_with_score(
            query, k=top_k, filter=where_filter
        )
    except Exception as exc:
        logger.error("Vector store search failed: %s", exc)
        return [] if not only_sources else ("", [])

    rag_results: list[RAGResult] = []
    for item in results:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            logger.warning("Vector store returned unexpected item: %r", item)
            continue

        doc, score = item

        # Some vector stores return (score, document) pairs.
        if isinstance(doc, (int, float)) and hasattr(score, "metadata"):
            doc, score = score, doc

        if not hasattr(doc, "metadata") or not hasattr(doc, "page_content"):
            logger.warning(
                "Skipped result without document metadata: %r (score=%r)", doc, score
            )
            continue

        metadata = dict(getattr(doc, "metadata", {}) or {})
        source_id = metadata.get("source_id", "")
        source_name = metadata.get("source_name", "") or metadata.get("file_name", "")
        source_name = _resolve_source_name(session, source_id, source_name)

        rag_results.append(
            RAGResult(
                chunk_id=metadata.get("chunk_id", ""),
                source_id=source_id,
                source_name=source_name,
                page_or_loc=metadata.get("page_or_loc"),
                text=doc.page_content,
                score=float(score),
            )
        )

    if not only_sources:
        return rag_results

    citations = [
        Citation(
            file_id=result.source_id,
            file_name=result.source_name,
            chunk_id=result.chunk_id,
            page_or_loc=result.page_or_loc,
            score=result.score,
        )
        for result in rag_results
    ]

    context = _format_context(rag_results)
    answer = ""
    if llm is not None and context:
        answer = _invoke_llm(llm, query, context)
    elif rag_results:
        # Fallback to returning concatenated snippets if no LLM is provided.
        answer = "\n\n".join(result.text for result in rag_results)

    return answer, citations


def get_chunk_by_id(session: Session, chunk_id: str) -> Chunk | None:
    """Get a specific chunk by ID."""
    return session.get(Chunk, chunk_id)


def get_chunks_for_source(session: Session, source_id: str) -> list[Chunk]:
    """Get all chunks for a source file."""
    statement = select(Chunk).where(Chunk.source_id == source_id)
    return list(session.exec(statement).all())
