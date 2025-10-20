"""Document loaders for various file formats"""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def load_text_file(path: Path) -> str:
    """Load plain text file"""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        logger.warning("Failed to read text file %s: %s", path.name, exc)
        return ""


def load_pdf(path: Path) -> str:
    """Load PDF file"""
    try:
        from pypdf import PdfReader
    except ImportError:
        logger.warning("pypdf is unavailable")
        return ""

    try:
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        logger.warning(
            "Failed to extract PDF text from %s: %s", path.name, exc)
        return ""


def load_docx(path: Path) -> str:
    """Load DOCX file"""
    try:
        import docx2txt
    except ImportError:
        logger.warning("docx2txt is unavailable")
        return ""

    try:
        return docx2txt.process(str(path)) or ""
    except Exception as exc:
        logger.warning(
            "Failed to extract DOCX text from %s: %s", path.name, exc)
        return ""


def load_html(path: Path) -> str:
    """Load HTML file (basic text extraction)"""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        # Fallback without bs4
        return load_text_file(path)

    try:
        html = path.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html, "html.parser")
        return soup.get_text(separator="\n", strip=True)
    except Exception as exc:
        logger.warning("Failed to parse HTML from %s: %s", path.name, exc)
        return load_text_file(path)


def load_document(path: Path, page_metadata: Optional[dict] = None) -> dict:
    """
    Load document from file and return with metadata.

    Args:
        path: Path to the document file
        page_metadata: Optional metadata to attach to the document

    Returns:
        Dictionary with 'text' and 'metadata' keys
    """
    suffix = path.suffix.lower()

    # Determine loader based on file extension
    if suffix in {".txt", ".md", ".csv", ".json"}:
        text = load_text_file(path)
    elif suffix == ".pdf":
        text = load_pdf(path)
    elif suffix == ".docx":
        text = load_docx(path)
    elif suffix in {".html", ".htm"}:
        text = load_html(path)
    else:
        logger.warning("Unsupported file type: %s", suffix)
        text = load_text_file(path)  # Try as text anyway

    metadata = page_metadata or {}
    metadata["filename"] = path.name
    metadata["file_type"] = suffix[1:] if suffix else "unknown"

    return {"text": text, "metadata": metadata}
