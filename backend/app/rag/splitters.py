"""Text splitting utilities for RAG."""

from __future__ import annotations

from typing import Iterator, Sequence

from langchain_core.documents import Document


def iter_text_chunks(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> Iterator[str]:
    """
    Yield overlapping text chunks without materialising the full list.

    Args:
        text: Text to split
        chunk_size: Target size of each chunk in characters
        chunk_overlap: Number of characters to overlap between chunks

    Returns:
        Iterator over text chunks.
    """
    if not text or chunk_size <= 0:
        return

    # Guard against overlaps that stall progress.
    effective_overlap = max(0, min(chunk_overlap, chunk_size - 1))

    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_size

        # Try to break on a natural boundary when possible.
        if end < text_len:
            for delimiter in (". ", "! ", "? ", "\n\n", "\n"):
                last_delim = text.rfind(delimiter, start, end)
                if last_delim != -1:
                    end = last_delim + len(delimiter)
                    break

        chunk = text[start:end].strip()
        if chunk:
            yield chunk

        # Advance the window, respecting the requested overlap.
        start = end - effective_overlap
        if start <= end - chunk_size:
            # Fallback if overlap >= chunk_size or text is exhausted.
            start = end

    return


def _to_document(item: Document | dict) -> Document:
    """Normalise heterogeneous inputs into LangChain ``Document`` objects."""
    if isinstance(item, Document):
        return item

    text = item.get("text", "")
    metadata = dict(item.get("metadata", {}) or {})
    return Document(page_content=text, metadata=metadata)


def split_documents(
    docs: Sequence[Document | dict],
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[Document]:
    """
    Split documents into chunked ``Document`` instances.

    Args:
        docs: Documents (LangChain ``Document`` or ``dict`` with ``text`` / ``metadata``)
        chunk_size: Target chunk size
        chunk_overlap: Overlap between chunks

    Returns:
        Chunked ``Document`` instances ready for indexing.
    """
    result: list[Document] = []

    for raw_doc in docs:
        doc = _to_document(raw_doc)
        chunks = list(
            iter_text_chunks(
                doc.page_content, chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
        )

        if not chunks:
            continue

        base_metadata = dict(doc.metadata)

        for idx, chunk_text in enumerate(chunks):
            chunk_metadata = base_metadata.copy()
            chunk_metadata["chunk_index"] = idx
            chunk_metadata["total_chunks"] = len(chunks)
            result.append(Document(page_content=chunk_text, metadata=chunk_metadata))

    return result


def extract_page_from_metadata(metadata: dict) -> str | None:
    """Extract page number or logical location from metadata."""
    for key in ("page", "page_number", "loc", "location"):
        if key in metadata:
            value = metadata[key]
            if value is not None:
                return str(value)

    if "chunk_index" in metadata:
        return f"chunk_{metadata['chunk_index']}"

    return None


def split_text_into_chunks(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[str]:
    """
    Split text into overlapping chunks (materialised list wrapper).

    This helper exists for backwards compatibility with call sites that need
    random access to the chunk collection.
    """
    return list(iter_text_chunks(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap))
