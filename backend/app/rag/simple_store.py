"""Lightweight vector store implemented with in-memory structures."""

from __future__ import annotations

import json
import math
import os
import threading
import uuid
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


def _json_default(obj: Any) -> str:
    """Fallback JSON serialiser that stringifies unknown objects."""
    return str(obj)


def _cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two vectors."""
    if not vec_a or not vec_b:
        return 0.0

    if len(vec_a) != len(vec_b):
        # When dimensions do not match, bail out gracefully.
        return 0.0

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0

    for a, b in zip(vec_a, vec_b):
        dot += a * b
        norm_a += a * a
        norm_b += b * b

    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0

    return dot / math.sqrt(norm_a * norm_b)


@dataclass(slots=True)
class _VectorEntry:
    """Persisted vector entry."""

    id: str
    vector: list[float]
    metadata: dict[str, Any]
    text: str

    @classmethod
    def from_document(cls, doc: Document, vector: Sequence[float]) -> "_VectorEntry":
        metadata = dict(doc.metadata or {})
        entry_id = metadata.get("chunk_id") or metadata.get("id")
        if not entry_id:
            entry_id = uuid.uuid4().hex
            metadata["chunk_id"] = entry_id
        return cls(id=str(entry_id), vector=list(vector), metadata=metadata, text=doc.page_content)


class SimpleVectorStore:
    """A minimal persisted vector store backed by JSON files."""

    def __init__(self, embedding_function: Embeddings, persist_directory: str | None = None) -> None:
        self._embedding_function = embedding_function
        self._persist_directory = Path(persist_directory) if persist_directory else None
        self._persist_path = (
            (self._persist_directory / "vector_store.jsonl") if self._persist_directory else None
        )
        self._lock = threading.RLock()
        self._in_memory = self._persist_path is None

        if self._persist_directory:
            self._persist_directory.mkdir(parents=True, exist_ok=True)

        if self._in_memory:
            self._entries: dict[str, _VectorEntry] = {}
        else:
            self._index: dict[str, int] = {}
            self._source_map: dict[str, set[str]] = {}
            self._id_to_source: dict[str, str] = {}
            self._rebuild_index()

    # Internal helpers --------------------------------------------------

    def _rebuild_index(self) -> None:
        """Scan the JSONL file to reconstruct the lookup indices."""
        self._index.clear()
        self._source_map.clear()
        self._id_to_source.clear()

        if not self._persist_path or not self._persist_path.exists():
            return

        try:
            with self._persist_path.open("rb") as handle:
                while True:
                    offset = handle.tell()
                    line = handle.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        payload = json.loads(line.decode("utf-8"))
                    except json.JSONDecodeError:
                        continue
                    entry_id = str(payload.get("id") or "")
                    if not entry_id:
                        continue
                    if payload.get("deleted"):
                        self._index.pop(entry_id, None)
                        self._remove_from_source_map(entry_id)
                        continue
                    metadata = dict(payload.get("metadata") or {})
                    source_id = metadata.get("source_id")
                    if source_id is not None:
                        source_id = str(source_id)
                    self._index[entry_id] = offset
                    self._id_to_source[entry_id] = source_id or ""
                    if source_id:
                        self._source_map.setdefault(source_id, set()).add(entry_id)
        except OSError:
            return

    def _read_entry(self, entry_id: str) -> _VectorEntry | None:
        """Read a specific entry from disk using the index offset."""
        if self._in_memory:
            return self._entries.get(entry_id)

        offset = self._index.get(entry_id)
        if offset is None or not self._persist_path:
            return None

        try:
            with self._persist_path.open("rb") as handle:
                handle.seek(offset)
                line = handle.readline()
        except OSError:
            return None

        try:
            payload = json.loads(line.decode("utf-8"))
        except (json.JSONDecodeError, AttributeError):
            return None

        if payload.get("deleted"):
            return None

        return _VectorEntry(
            id=str(payload["id"]),
            vector=list(payload.get("vector") or []),
            metadata=dict(payload.get("metadata") or {}),
            text=str(payload.get("text") or ""),
        )

    def _remove_from_source_map(self, entry_id: str) -> None:
        """Remove an entry from the cached source map if present."""
        source_id = self._id_to_source.pop(entry_id, None)
        if not source_id:
            return
        bucket = self._source_map.get(source_id)
        if bucket is not None:
            bucket.discard(entry_id)
            if not bucket:
                self._source_map.pop(source_id, None)

    def _write_payload(self, payload: dict[str, Any]) -> int:
        """Append a JSON payload to the store file and return its offset."""
        if not self._persist_path:
            raise RuntimeError("Persistent storage path is undefined.")

        data = json.dumps(payload, ensure_ascii=False, default=_json_default).encode("utf-8") + b"\n"
        with self._persist_path.open("ab") as handle:
            offset = handle.tell()
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        return offset

    def add_documents(self, documents: Sequence[Document]) -> None:
        """Embed and store documents."""
        docs = [doc for doc in documents if doc.page_content]
        if not docs:
            return

        texts = [doc.page_content for doc in docs]
        vectors = self._embedding_function.embed_documents(texts)
        if len(vectors) != len(docs):
            raise ValueError("Embedding function returned mismatched vector count.")

        with self._lock:
            for doc, vector in zip(docs, vectors):
                entry = _VectorEntry.from_document(doc, vector)
                if self._in_memory:
                    self._entries[entry.id] = entry
                    continue

                previous = self._read_entry(entry.id)
                if previous:
                    old_source = previous.metadata.get("source_id")
                    if old_source is not None:
                        bucket = self._source_map.get(str(old_source))
                        if bucket is not None:
                            bucket.discard(entry.id)

                payload = asdict(entry)
                offset = self._write_payload(payload)
                self._index[entry.id] = offset
                source_id = entry.metadata.get("source_id")
                if source_id is not None:
                    source_str = str(source_id)
                    self._source_map.setdefault(source_str, set()).add(entry.id)
                    self._id_to_source[entry.id] = source_str
                else:
                    self._id_to_source[entry.id] = ""

    def delete(self, ids: Iterable[str]) -> None:
        """Remove entries by identifier."""
        id_set = {str(item) for item in ids}
        if not id_set:
            return

        with self._lock:
            for entry_id in id_set:
                if self._in_memory:
                    self._entries.pop(entry_id, None)
                    continue

                if entry_id not in self._index:
                    continue

                payload = {"id": entry_id, "deleted": True}
                self._write_payload(payload)
                self._index.pop(entry_id, None)
                self._remove_from_source_map(entry_id)

    def delete_collection(self) -> None:
        """Remove all entries and delete persisted state."""
        with self._lock:
            if self._in_memory:
                self._entries.clear()
                return

            self._index.clear()
            self._source_map.clear()
            self._id_to_source.clear()
            if self._persist_path and self._persist_path.exists():
                try:
                    self._persist_path.unlink()
                except OSError:
                    pass
                return
            # ensure empty file exists on next writes
            if self._persist_path:
                self._persist_path.touch()

    def persist(self) -> None:
        """Flush the current state to disk."""
        # For the persistent store we append entries immediately;
        # in-memory stores have nothing further to flush.
        return

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[Document, float]]:
        """Return the top-k documents ranked by cosine similarity."""
        if not query.strip():
            return []

        query_vector = self._embedding_function.embed_query(query)
        if not query_vector:
            return []

        allowed_ids: set[str] | None = None
        if filter:
            source_filter = filter.get("source_id")
            if isinstance(source_filter, dict):
                include = source_filter.get("$in")
                if isinstance(include, (list, tuple, set)):
                    allowed_ids = {str(item) for item in include}

        scored: list[tuple[Document, float]] = []

        with self._lock:
            if self._in_memory:
                iterable = iter(self._entries.values())
            else:
                if allowed_ids is None:
                    ids_iter = list(self._index.keys())
                else:
                    if not allowed_ids:
                        return []
                    ids_iter = []
                    for source_id in allowed_ids:
                        ids_iter.extend(self._source_map.get(str(source_id), set()))
                    if not ids_iter:
                        return []
                iterable = (self._read_entry(entry_id) for entry_id in ids_iter)

            for entry in iterable:
                if entry is None:
                    continue
                source_value = entry.metadata.get("source_id")
                if allowed_ids is not None and str(source_value) not in allowed_ids:
                    continue

                score = _cosine_similarity(query_vector, entry.vector)
                doc = Document(page_content=entry.text, metadata=dict(entry.metadata))
                scored.append((doc, score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[: max(1, k)]

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        filter: dict[str, Any] | None = None,
    ) -> list[Document]:
        """Compatibility wrapper returning documents without scores."""
        return [doc for doc, _ in self.similarity_search_with_score(query, k=k, filter=filter)]

    # Compatibility helpers -------------------------------------------------

    @property
    def _embedding_function(self) -> Embeddings:
        return self.__embedding_function

    @_embedding_function.setter
    def _embedding_function(self, value: Embeddings) -> None:
        self.__embedding_function = value

    def _load(self) -> None:
        """Load persisted entries from disk."""
        if not self._persist_path:
            return

        try:
            with self._persist_path.open(encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return

        entries = payload.get("entries") or []
        loaded: dict[str, _VectorEntry] = {}
        for raw in entries:
            try:
                entry = _VectorEntry(
                    id=str(raw["id"]),
                    vector=list(raw["vector"]),
                    metadata=dict(raw.get("metadata") or {}),
                    text=str(raw.get("text") or ""),
                )
            except Exception:
                continue
            loaded[entry.id] = entry

        self._entries = loaded


__all__ = ["SimpleVectorStore"]
