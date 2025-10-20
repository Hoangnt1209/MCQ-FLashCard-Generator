"""Vector store helpers implemented with a lightweight local backend."""

from __future__ import annotations

import contextlib
import logging
import os
import shutil
import uuid
from pathlib import Path
from typing import Sequence

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings
from sqlmodel import Session, select

from app.core.config import get_settings
from app.models.entities import Chunk, SourceFile
from app.rag.loaders import load_document
from app.rag.qdrant_store import QdrantVectorStore
from app.rag.splitters import extract_page_from_metadata, iter_text_chunks

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "flashcard_docs"
_vector_store: QdrantVectorStore | None = None
_vector_store_embeddings: Embeddings | None = None
_embedding_model_override: str | None = None


def _is_google_embedding_model(model_name: str | None) -> bool:
    """Treat only models prefixed with ``models/`` as Gemini embeddings."""
    if not model_name:
        return False
    normalized = model_name.strip().lower()
    if not normalized.startswith("models/"):
        return False
    normalized = normalized.split("models/", 1)[1]
    return "embedding" in normalized or "embed" in normalized


def _build_default_embeddings() -> Embeddings:
    """Construct the embedding function selected in settings or by override."""
    settings = get_settings()

    model_name = (
        _embedding_model_override
        or settings.ollama_embed_model
        or settings.embedding_model
    )
    if not model_name:
        raise ValueError("No embedding model configured.")

    if _is_google_embedding_model(model_name):
        api_key = settings.gemini_api_key or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            logger.warning(
                "Gemini embedding model %r selected but no API key configured; "
                "falling back to Ollama embeddings.",
                model_name,
            )
        else:
            os.environ.setdefault("GOOGLE_API_KEY", api_key)
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings
            except ImportError as exc:
                logger.warning(
                    "Failed to import GoogleGenerativeAIEmbeddings (%s); "
                    "falling back to Ollama embeddings.",
                    exc,
                )
            else:
                return GoogleGenerativeAIEmbeddings(
                    model=model_name,
                    google_api_key=api_key,
                )

    if settings.ollama_base_url:
        current_host = os.environ.get("OLLAMA_HOST")
        if current_host != settings.ollama_base_url:
            os.environ["OLLAMA_HOST"] = settings.ollama_base_url

    return OllamaEmbeddings(model=model_name)


def set_embedding_model_override(model_name: str | None) -> bool:
    """
    Configure an explicit embedding model to use for future indexing.

    Returns ``True`` when the override changes.
    """
    global _embedding_model_override
    normalized = (model_name or "").strip() or None
    if normalized == _embedding_model_override:
        return False
    _embedding_model_override = normalized
    return True


def _create_vector_store(
    embeddings: Embeddings | None,
    *,
    persist: bool,
) -> QdrantVectorStore:
    """Instantiate the Qdrant-backed vector store."""
    settings = get_settings()
    embed_fn = embeddings or _build_default_embeddings()

    collection_name = settings.qdrant_collection or _COLLECTION_NAME
    raw_url = (settings.qdrant_url or "").strip()
    url: str | None = None
    api_key: str | None = None
    location_hint: str | None = None

    if raw_url:
        if "://" in raw_url:
            url = raw_url
            api_key = settings.qdrant_api_key or None
        else:
            location_hint = raw_url

    if persist:
        store = QdrantVectorStore(
            embedding_function=embed_fn,
            collection_name=collection_name,
            url=url,
            api_key=api_key,
            location=settings.resolve_qdrant_location(override=location_hint),
            prefer_grpc=settings.qdrant_prefer_grpc,
        )
    else:
        store = QdrantVectorStore(
            embedding_function=embed_fn,
            collection_name=collection_name,
            location=":memory:",
        )
    return store


def _persist_store(store: QdrantVectorStore) -> None:
    """Qdrant persists changes automatically; method kept for compatibility."""
    with contextlib.suppress(Exception):
        store.persist()


def get_vector_store(embeddings: Embeddings | None = None) -> QdrantVectorStore:
    """Return the shared vector store instance, creating it on demand."""
    global _vector_store, _vector_store_embeddings

    if embeddings is not None:
        if _vector_store is None or embeddings is not _vector_store_embeddings:
            _vector_store = _create_vector_store(embeddings, persist=False)
            _vector_store_embeddings = embeddings
        return _vector_store

    if _vector_store is None:
        default_embeddings = _build_default_embeddings()
        _vector_store = _create_vector_store(default_embeddings, persist=True)
        _vector_store_embeddings = default_embeddings

    return _vector_store


def reset_index(embeddings: Embeddings | None = None) -> None:
    """Replace the vector store instance, optionally using a provided embedding function."""
    global _vector_store, _vector_store_embeddings

    if _vector_store is not None:
        with contextlib.suppress(Exception):
            _vector_store.delete_collection()
        _vector_store = None
        _vector_store_embeddings = None

    if embeddings is None:
        settings = get_settings()
        raw_url = (settings.qdrant_url or "").strip()
        location_hint = raw_url if raw_url and "://" not in raw_url else None
        location = settings.resolve_qdrant_location(create=False, override=location_hint)
        if location and location != ":memory:":
            path = Path(location)
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)

    persist = embeddings is None
    _vector_store = _create_vector_store(embeddings, persist=persist)
    _vector_store_embeddings = embeddings or getattr(
        _vector_store, "_embedding_function", None
    )


def _ensure_document(item: Document | dict) -> Document:
    """Normalise heterogeneous inputs into LangChain ``Document`` instances."""
    if isinstance(item, Document):
        return item

    text = str(item.get("text", ""))
    metadata = dict(item.get("metadata", {}) or {})
    return Document(page_content=text, metadata=metadata)


def index_documents(
    documents: Sequence[Document | dict],
    embeddings: Embeddings | None = None,
) -> int:
    """Index pre-chunked documents."""
    normalised = [_ensure_document(doc)
                  for doc in documents if doc is not None]
    if not normalised:
        return 0

    store = get_vector_store(embeddings)
    store.add_documents(normalised)
    _persist_store(store)
    return len(normalised)


def index_source_file(
    session: Session,
    file_id: str,
    file_path: Path,
) -> int:
    """Load, chunk, and index a source file."""
    settings = get_settings()
    raw_doc = load_document(file_path, page_metadata={"file_id": file_id})
    if not raw_doc["text"].strip():
        logger.warning("Document %s has no text content", file_path.name)
        return 0

    source_file = session.get(SourceFile, file_id)
    if not source_file:
        raise ValueError(f"Source file {file_id} not found in database")

    base_metadata = dict(raw_doc.get("metadata", {}) or {})
    base_metadata.setdefault("file_id", file_id)
    base_metadata.setdefault("file_name", source_file.original_filename)

    chunks = list(
        iter_text_chunks(
            raw_doc["text"],
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
    )
    if not chunks:
        logger.warning("No chunks created for %s", file_path.name)
        source_file.indexed = False
        source_file.chunk_count = 0
        session.add(source_file)
        session.commit()
        return 0

    store = get_vector_store()

    existing_chunks = session.exec(
        select(Chunk).where(Chunk.source_id == file_id)
    ).all()
    if existing_chunks:
        existing_ids = [chunk.id for chunk in existing_chunks]
        if existing_ids:
            with contextlib.suppress(Exception):
                store.delete(ids=existing_ids)
                _persist_store(store)
        for chunk in existing_chunks:
            session.delete(chunk)
        session.flush()

    total_chunks = len(chunks)

    BATCH_SIZE = 32
    batch_documents: list[Document] = []
    batch_models: list[Chunk] = []

    for idx, chunk_text in enumerate(chunks):
        chunk_id = uuid.uuid4().hex
        metadata = dict(base_metadata)
        metadata["chunk_index"] = idx
        metadata["total_chunks"] = total_chunks
        metadata["chunk_id"] = chunk_id
        metadata["source_id"] = file_id
        metadata.setdefault("source_name", source_file.original_filename)

        page_or_loc = extract_page_from_metadata(metadata)

        batch_documents.append(
            Document(
                page_content=chunk_text,
                metadata={
                    "chunk_id": chunk_id,
                    "source_id": file_id,
                    "source_name": metadata.get(
                        "source_name", source_file.original_filename
                    ),
                    "file_id": file_id,
                    "file_name": source_file.original_filename,
                    "page_or_loc": page_or_loc or "",
                    "total_chunks": total_chunks,
                    "chunk_index": idx,
                },
            )
        )

        model = Chunk(
            id=chunk_id,
            source_id=file_id,
            text=chunk_text,
            page_or_loc=page_or_loc,
            metadata_=metadata,
        )
        batch_models.append(model)

        if len(batch_documents) >= BATCH_SIZE:
            store.add_documents(batch_documents)
            batch_documents.clear()

            session.bulk_save_objects(batch_models)
            session.flush()
            batch_models.clear()

    if batch_documents:
        store.add_documents(batch_documents)
        batch_documents.clear()

    if batch_models:
        session.bulk_save_objects(batch_models)
        session.flush()
        batch_models.clear()

    _persist_store(store)

    source_file.indexed = True
    source_file.chunk_count = total_chunks
    session.add(source_file)
    session.commit()

    del chunks

    logger.info("Indexed %d chunks from %s", total_chunks,
                source_file.original_filename)
    return total_chunks


def get_indexed_chunks(session: Session, source_id: str) -> list[Chunk]:
    """Return all stored chunks for a source file."""
    statement = select(Chunk).where(Chunk.source_id == source_id)
    return list(session.exec(statement).all())


def delete_file_from_index(session: Session, file_id: str) -> None:
    """Remove all vector-store entries and metadata tied to a file."""
    store = get_vector_store()

    chunks = get_indexed_chunks(session, file_id)
    chunk_ids = [chunk.id for chunk in chunks]

    if chunk_ids:
        with contextlib.suppress(Exception):
            store.delete(ids=chunk_ids)
            _persist_store(store)

        for chunk in chunks:
            session.delete(chunk)

    source_file = session.get(SourceFile, file_id)
    if source_file:
        source_file.indexed = False
        source_file.chunk_count = 0
        session.add(source_file)

    session.commit()
    logger.info("Deleted %d chunks for file %s", len(chunk_ids), file_id)
