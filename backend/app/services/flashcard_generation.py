"""Flashcard generation service with RAG grounding"""

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from sqlmodel import Session, select

from app.core.config import get_settings
from app.llm.gemini import chat_with_gemini
from app.llm.ollama import chat_with_ollama
from app.models.entities import Deck, Flashcard, SourceFile, SourceLink
from app.rag.query import run_rag

logger = logging.getLogger(__name__)

# System prompt for flashcard generation
FLASHCARD_GENERATION_PROMPT = """You are a flashcard generation assistant. Your task is to create a short, descriptive deck title and high-quality flashcards from the provided evidence.

Rules:
1. Each flashcard must be ATOMIC (one idea per card)
2. Cards must be GROUNDED in the provided evidence
3. Cards must be CLEAR and unambiguous
4. Prefer QA (question-answer) or cloze deletion formats
5. Each card must be answerable solely from the evidence
6. Do NOT fabricate information not in the evidence

Card Types:
- "qa": Question and answer format
- "cloze": Fill-in-the-blank format (use {{c1::text}} for cloze deletion)
- "mcq": Multiple choice with distractors

Return a JSON array of flashcard objects with this structure:
{
  "deck_name": "Short title (max 8 words, no trailing 'Flashcards')",
  "flashcards": [
    {
      "type": "qa|cloze|mcq",
      "question": "The question or prompt",
      "answer": "The answer",
      "distractors": ["wrong1", "wrong2", "wrong3"],  // Only for MCQ
      "tags": ["topic", "difficulty"],
      "difficulty": 1-5 or null for auto
    }
  ]
}

Only return the JSON object, nothing else."""


def _normalise_generated_deck_name(name: Optional[str]) -> Optional[str]:
    """Clean and trim LLM-generated deck titles before applying them."""
    if not name:
        return None
    cleaned = re.sub(r"\s+", " ", name).strip()
    if not cleaned:
        return None
    cleaned = re.sub(r"\s+flashcards$", "", cleaned, flags=re.IGNORECASE).strip()
    if not cleaned:
        return None
    return cleaned[:120]


def list_available_file_ids(session: Session) -> list[str]:
    """List all available source file IDs"""
    statement = select(SourceFile.id)
    result = session.exec(statement)
    if hasattr(result, "scalars"):
        return list(result.scalars().all())
    return [row[0] if isinstance(row, tuple) else row for row in result.all()]


def list_indexed_file_ids(session: Session) -> list[str]:
    """List all indexed source file IDs"""
    statement = select(SourceFile.id).where(SourceFile.indexed == True)  # noqa: E712
    result = session.exec(statement)
    if hasattr(result, "scalars"):
        return list(result.scalars().all())
    return [row[0] if isinstance(row, tuple) else row for row in result.all()]


def gather_context_from_index(
    session: Session,
    query: str,
    file_ids: Optional[list[str]] = None,
    top_k: int = 10,
) -> list[dict]:
    """
    Gather context from RAG index.

    Returns:
        List of chunk dictionaries
    """
    rag_results = run_rag(
        query,
        top_k=top_k,
        source_ids=file_ids,
        session=session,
    )

    chunks = [
        {
            "chunk_id": r.chunk_id,
            "source_id": r.source_id,
            "source_name": r.source_name,
            "page_or_loc": r.page_or_loc,
            "text": r.text,
        }
        for r in rag_results
    ]

    if chunks:
        return chunks

    if file_ids:
        fallback = gather_context_for_files(session, file_ids)
        return fallback[:top_k]

    return []


def gather_context_for_files(
    session: Session, file_ids: list[str]
) -> list[dict]:
    """
    Gather context from specific files.

    Returns:
        List of chunk dictionaries
    """
    from app.rag.index import get_indexed_chunks

    result = []
    for file_id in file_ids:
        chunks = get_indexed_chunks(session, file_id)
        source_file = session.get(SourceFile, file_id)
        source_name = source_file.original_filename if source_file else file_id

        for chunk in chunks:
            result.append(
                {
                    "chunk_id": chunk.id,
                    "source_id": chunk.source_id,
                    "source_name": source_name,
                    "page_or_loc": chunk.page_or_loc,
                    "text": chunk.text,
                }
            )

    return result


async def generate_flashcard_suggestions(
    session: Session,
    deck_id: str,
    file_ids: Optional[list[str]] = None,
    prompt: Optional[str] = None,
    count: int = 5,
) -> Tuple[Optional[str], list[dict]]:
    """
    Generate flashcard suggestions using RAG and LLM.

    Args:
        session: Database session
        deck_id: Target deck ID
        file_ids: Optional list of file IDs to use
        prompt: Optional custom prompt
        count: Number of flashcards to generate

    Returns:
        Tuple of (deck_name, list of generated flashcard dictionaries)

    Raises:
        ValueError: If no RAG context is available
    """
    settings = get_settings()

    # Get deck
    deck = session.get(Deck, deck_id)
    if not deck:
        raise ValueError(f"Deck {deck_id} not found")

    # Determine which files to use
    target_file_ids = file_ids or deck.source_ids or []

    if not target_file_ids:
        # Use all indexed files
        target_file_ids = list_indexed_file_ids(session)

    if not target_file_ids:
        raise ValueError(
            "No indexed files available. Please upload and index files first."
        )

    # Gather RAG context
    query = prompt or f"Generate flashcards for {deck.name}"
    chunks = gather_context_from_index(
        session, query, file_ids=target_file_ids, top_k=min(count * 3, 20)
    )

    if not chunks:
        raise ValueError(
            "No relevant content found in indexed files. "
            "Please ensure files are properly indexed."
        )

    # Build evidence string
    evidence_parts = []
    for i, chunk in enumerate(chunks[:15], 1):  # Limit to avoid token overflow
        source_ref = f"{chunk['source_name']}"
        if chunk.get("page_or_loc"):
            source_ref += f" p.{chunk['page_or_loc']}"
        evidence_parts.append(f"{i}. [{source_ref}]: {chunk['text'][:500]}")

    evidence = "\n\n".join(evidence_parts)

    # Build user message
    user_prompt = f"""Topic: {deck.name}
    
Custom Instructions: {prompt or "None"}

Evidence:
{evidence}

Generate {count} flashcards based on this evidence. Return a JSON object with a \"deck_name\" string and a \"flashcards\" array that follows the specified schema."""

    messages = [
        SystemMessage(content=FLASHCARD_GENERATION_PROMPT),
        HumanMessage(content=user_prompt),
    ]

    # Call LLM
    provider = settings.primary_llm_provider
    if provider == "ollama":
        model = settings.ollama_default_model
        if not model:
            raise ValueError(
                "No Ollama model configured. Set OLLAMA_LLM or switch primary provider."
            )
        response = await chat_with_ollama(settings, model, messages)
    else:
        model = settings.gemini_default_model
        if not model:
            raise ValueError(
                "No Gemini model configured. Set GEMINI_LLM or switch primary provider."
            )
        response = await chat_with_gemini(settings, model, messages)

    # Parse response
    try:
        # Extract JSON from response (handle markdown code blocks)
        response_clean = response.strip()
        if response_clean.startswith("```"):
            # Remove markdown code block
            lines = response_clean.split("\n")
            response_clean = "\n".join(
                line for line in lines if not line.startswith("```")
            )

        payload = json.loads(response_clean)

        deck_title: Optional[str] = None
        flashcard_items: list[dict]

        if isinstance(payload, dict):
            deck_title = _normalise_generated_deck_name(
                payload.get("deck_name")
                or payload.get("title")
                or payload.get("name")
            )
            flashcard_items = payload.get("flashcards") or payload.get("cards") or []
        elif isinstance(payload, list):
            flashcard_items = payload
        else:
            raise ValueError("Response is not a JSON object or list")

        if not isinstance(flashcard_items, list):
            raise ValueError("Flashcards payload is not a list")

        # Add chunk references to each card
        for card in flashcard_items:
            # Attach chunks for source linking
            card["_chunks"] = chunks[:count]

        return deck_title, flashcard_items

    except (json.JSONDecodeError, ValueError) as exc:
        logger.error("Failed to parse LLM response: %s", exc)
        logger.debug("LLM response: %s", response)
        raise ValueError(
            "Failed to generate flashcards. LLM did not return valid JSON."
        ) from exc


def create_flashcards_from_suggestions(
    session: Session,
    deck_id: str,
    suggestions: list[dict],
    created_via: str = "rag",
) -> list[Flashcard]:
    """
    Create flashcard database records from suggestions.

    Args:
        session: Database session
        deck_id: Target deck ID
        suggestions: List of flashcard suggestion dictionaries
        created_via: Source of creation ("rag" or "manual")

    Returns:
        List of created Flashcard objects
    """
    deck = session.get(Deck, deck_id)
    if not deck:
        raise ValueError(f"Deck {deck_id} not found")

    created_cards = []

    for suggestion in suggestions:
        card_id = uuid.uuid4().hex

        # Create flashcard
        card = Flashcard(
            id=card_id,
            deck_id=deck_id,
            type=suggestion.get("type", "qa"),
            question=suggestion.get("question", suggestion.get("front", "")),
            answer=suggestion.get("answer", suggestion.get("back", "")),
            distractors=suggestion.get("distractors", []),
            tags=suggestion.get("tags", []),
            difficulty=suggestion.get("difficulty"),
            created_via=created_via,
            notes=suggestion.get("notes"),
        )

        session.add(card)

        # Create source links from chunks
        chunks = suggestion.get("_chunks", [])
        for chunk in chunks[:3]:  # Link to top 3 chunks
            link_id = uuid.uuid4().hex
            evidence = chunk["text"][:200]  # First 200 chars as evidence

            source_link = SourceLink(
                id=link_id,
                flashcard_id=card_id,
                chunk_id=chunk["chunk_id"],
                source_id=chunk["source_id"],
                page_or_loc=chunk.get("page_or_loc"),
                evidence=evidence,
            )
            session.add(source_link)

        created_cards.append(card)

    session.commit()

    # Refresh to load relationships
    for card in created_cards:
        session.refresh(card)

    return created_cards
