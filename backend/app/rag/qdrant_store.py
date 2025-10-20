"""Wrapper around the LangChain Qdrant vector store with lightweight helpers."""

from __future__ import annotations

import contextlib
import uuid
from typing import Any, Iterable, Sequence

from langchain_qdrant import QdrantVectorStore as LCQdrantVectorStore
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels


class QdrantVectorStore:
    """Thin convenience wrapper to keep the vector store API stable."""

    def __init__(
        self,
        *,
        embedding_function: Embeddings,
        collection_name: str,
        url: str | None = None,
        api_key: str | None = None,
        location: str | None = None,
        prefer_grpc: bool = False,
    ) -> None:
        client_kwargs: dict[str, Any] = {"prefer_grpc": prefer_grpc}

        if url:
            client_kwargs["url"] = url
            if api_key:
                client_kwargs["api_key"] = api_key
        elif location:
            if location == ":memory:":
                client_kwargs["location"] = ":memory:"
            else:
                # Newer qdrant_client expects persistent storage paths via `path`
                client_kwargs["path"] = location
        else:
            client_kwargs["location"] = ":memory:"

        self._collection_name = collection_name
        self._embedding_function = embedding_function
        self._client = QdrantClient(**client_kwargs)
        self._ensure_collection()
        self._store = LCQdrantVectorStore(
            self._client,
            collection_name,
            embedding=embedding_function,
            distance=qmodels.Distance.COSINE,
        )

    # Basic CRUD ---------------------------------------------------------

    def add_documents(self, documents: Sequence[Document]) -> None:
        """Add documents to the collection."""
        docs = [doc for doc in documents if getattr(doc, "page_content", "")]
        if not docs:
            return
        point_ids = []
        for doc in docs:
            metadata = getattr(doc, "metadata", {}) or {}
            raw_id = self._extract_identifier(metadata)
            point_ids.append(self._format_point_id(raw_id))
        self._store.add_documents(docs, ids=point_ids)

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        filter: Any | None = None,
    ):
        """Run a similarity search returning document-score tuples."""
        qdrant_filter = self._convert_filter(filter)
        return self._store.similarity_search_with_score(
            query,
            k=k,
            filter=qdrant_filter,
        )

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        filter: Any | None = None,
    ) -> list[Document]:
        """Run a similarity search returning documents only."""
        qdrant_filter = self._convert_filter(filter)
        return self._store.similarity_search(query, k=k, filter=qdrant_filter)

    def delete(self, ids: Iterable[str] | None = None) -> None:
        """Delete specific points by their identifiers."""
        if not ids:
            return
        points = [
            self._format_point_id(identifier)
            for identifier in ids
            if identifier
        ]
        if not points:
            return

        selector = qmodels.PointIdsList(points=points)
        with contextlib.suppress(Exception):
            self._client.delete(
                collection_name=self._collection_name,
                points_selector=selector,
                wait=True,
            )

    def delete_collection(self) -> None:
        """Drop the entire collection."""
        with contextlib.suppress(Exception):
            self._client.delete_collection(self._collection_name)

    def persist(self) -> None:
        """Compatibility shim for legacy simple store."""
        return None

    # Internal helpers ---------------------------------------------------

    def _ensure_collection(self) -> None:
        """Ensure the target collection exists with a compatible vector size."""
        try:
            self._client.get_collection(collection_name=self._collection_name)
            return  # Collection exists, we are done
        except Exception:
            # Collection does not exist or there is an issue, create it
            pass

        vector_size = self._resolve_vector_size()
        if not vector_size:
            vector_size = 1536

        params = qmodels.VectorParams(
            size=vector_size,
            distance=qmodels.Distance.COSINE,
            on_disk=True,
        )

        # HNSW config optimized for low memory usage
        hnsw_config = qmodels.HnswConfigDiff(
            m=8,  # Reduced from default 16 - connections per node
            ef_construct=100,  # Construction parameter
        )

        self._client.create_collection(
            collection_name=self._collection_name,
            vectors_config=params,
            hnsw_config=hnsw_config,
        )

    def _extract_identifier(self, metadata: dict[str, Any]) -> str:
        """Extract a stable identifier from metadata or generate one."""
        identifier = metadata.get("chunk_id") or metadata.get(
            "id") or metadata.get("uuid")
        if identifier:
            return str(identifier)
        return uuid.uuid4().hex

    def _format_point_id(self, identifier: str) -> str:
        """Produce a Qdrant-compatible point ID, hashing when needed."""
        try:
            uuid.UUID(str(identifier))
        except (ValueError, AttributeError, TypeError):
            return uuid.uuid5(uuid.NAMESPACE_URL, str(identifier)).hex
        return str(identifier)

    def _resolve_vector_size(self) -> int | None:
        """Attempt to determine the embedding dimension from the embedder."""
        probe = "dimension probe"
        vector: Any | None = None

        try:
            vector = self._embedding_function.embed_query(probe)
        except Exception:
            with contextlib.suppress(Exception):
                batch = self._embedding_function.embed_documents([probe])
                if batch:
                    vector = batch[0]

        if vector is None:
            return None

        if hasattr(vector, "__len__"):
            try:
                return len(vector)
            except TypeError:
                return None

        return None

    def _convert_filter(self, user_filter: Any) -> qmodels.Filter | None:
        """Translate legacy filter dicts into Qdrant filter objects."""
        if user_filter is None:
            return None

        if isinstance(user_filter, qmodels.Filter):
            return user_filter

        if not isinstance(user_filter, dict):
            return None

        must_conditions: list[qmodels.FieldCondition] = []

        for key, value in user_filter.items():
            if value is None:
                continue

            if isinstance(value, dict) and "$in" in value:
                match_values = list(value.get("$in") or [])
                if not match_values:
                    continue
                must_conditions.append(
                    qmodels.FieldCondition(
                        key=key,
                        match=qmodels.MatchAny(
                            any=list(map(str, match_values))),
                    )
                )
                continue

            if isinstance(value, (list, tuple, set)):
                cast_values = [str(item) for item in value if item is not None]
                if not cast_values:
                    continue
                must_conditions.append(
                    qmodels.FieldCondition(
                        key=key,
                        match=qmodels.MatchAny(any=cast_values),
                    )
                )
                continue

            must_conditions.append(
                qmodels.FieldCondition(
                    key=key,
                    match=qmodels.MatchValue(value=str(value)),
                )
            )

        if not must_conditions:
            return None

        return qmodels.Filter(must=must_conditions)


__all__ = ["QdrantVectorStore"]
