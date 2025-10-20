"""Assistant agent service for chat orchestration"""

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

import httpx
from langchain_core.messages import HumanMessage
from sqlmodel import Session, select

from app.core.config import get_settings
from app.llm.factory import resolve_provider_and_model
from app.llm.gemini import chat_with_gemini
from app.llm.ollama import chat_with_ollama, convert_history_to_messages
from app.models.entities import Deck, SourceFile
from app.rag.index import index_source_file
from app.rag.query import run_rag
from app.services.flashcard_generation import (
    create_flashcards_from_suggestions,
    generate_flashcard_suggestions,
    list_available_file_ids,
    list_indexed_file_ids,
)

logger = logging.getLogger(__name__)

try:  # pragma: no cover - optional dependency
    from ollama._types import ResponseError as OllamaResponseError
except Exception:  # noqa: BLE001
    OllamaResponseError = None

ASSISTANT_SYSTEM_PROMPT = """You are StudyBuddy, a friendly assistant that helps users chat about their material and craft flashcards.

Core guidelines:
- Respond conversationally and helpfully even when the provided evidence is sparse; extract whatever signal is present and explain any gaps briefly.
- When RAG context is supplied, ground your answer in that material. Mention limitations instead of declining when the context is short.
- You may ask clarifying questions only if absolutely necessary to proceed.
- When the user asks for flashcards, you may create them or guide the user through the process, highlighting key takeaways.
- Keep answers concise, well structured, and student-friendly."""


def get_primary_chat_llm() -> tuple[str, str]:
    """
    Resolve the default provider/model pair used for assistant chat.

    Exposed primarily for tests that monkey-patch the assistant pipeline.
    """
    settings = get_settings()
    return resolve_provider_and_model(None, None, settings, None)


def _build_tools(*_, **__) -> list[object]:
    """
    Placeholder tool factory.

    Tests patch this helper, so we provide a minimal default implementation.
    """
    return []


def create_tool_calling_agent(*_, **__) -> object:
    """
    Placeholder factory for a structured LangChain agent.

    Real wiring is supplied by dependency injection or patched in tests.
    """
    raise NotImplementedError("Tool-calling agent is not configured.")


class AgentExecutor:  # pragma: no cover - replaced by tests or concrete wiring
    """Placeholder executor to satisfy test-time monkey patching."""

    def __init__(self, *_, **__):
        raise NotImplementedError("Agent execution is not configured.")


def _resolve_file_identifiers(
    session: Session, identifiers: list[str]
) -> list[str]:
    """
    Resolve file identifiers (IDs or names) to file IDs.

    Args:
        session: Database session
        identifiers: List of file IDs or filenames

    Returns:
        List of resolved file IDs
    """
    resolved = []

    for identifier in identifiers:
        # Try as direct ID first
        file = session.get(SourceFile, identifier)
        if file:
            resolved.append(file.id)
            continue

        # Try as filename
        statement = select(SourceFile).where(
            SourceFile.original_filename == identifier
        )
        file = session.exec(statement).first()
        if file:
            resolved.append(file.id)

    return resolved


def _extract_flashcard_count(message: str | None, default: int) -> int:
    """Heuristically extract the requested flashcard count from the user message."""
    if not message:
        return default

    lowered = message.lower()
    match = re.search(r"(\d+)\s*(?:flashcards?|cards?)", lowered)
    if not match:
        match = re.search(r"\b(\d{1,2})\b", lowered)
    if not match:
        return default

    try:
        value = int(match.group(1))
    except (TypeError, ValueError):
        return default

    return max(1, min(value, 25))


def _derive_deck_name(message: str | None) -> str:
    """Generate a user-friendly deck name for assistant-created flashcards."""
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    base = "Assistant Flashcards"
    if message:
        cleaned = re.sub(r"[^a-z0-9\s]", "", message.lower()).strip()
        if cleaned:
            words = cleaned.split()
            if words:
                base = " ".join(word.capitalize() for word in words[:6])
                if not base.lower().startswith("assistant"):
                    base = f"{base} Flashcards"
    return f"{base} ({timestamp})"


def _build_chat_response(payload: dict) -> dict:
    """Normalise assistant responses to match the schema when available."""
    try:
        from app.schemas.chat import AssistantChatResponse

        return AssistantChatResponse(**payload)
    except ImportError:  # pragma: no cover - defensive
        return payload


def _looks_like_flashcard_request(text: str | None) -> bool:
    """Detect whether a message is asking for flashcards."""
    if not text:
        return False
    lowered = text.lower()
    keyphrases = (
        "flashcard",
        "flash card",
        "study card",
        "anki card",
    )
    if any(phrase in lowered for phrase in keyphrases):
        return True
    if "card" in lowered or "cards" in lowered:
        verbs = ("create", "make", "generate", "design", "build", "prepare", "craft")
        if any(verb in lowered for verb in verbs):
            return True
    return False


def _should_invoke_flashcard_tool(
    message: str | None,
    history: list[dict[str, str]],
    tool_mode: str,
) -> bool:
    """Determine if the flashcard tool should run automatically."""
    if tool_mode == "flashcard_designer":
        return True

    if tool_mode != "auto":
        return False

    candidates: list[str] = []
    if message:
        candidates.append(message)

    # Also consider recent user messages from history for context like follow-ups.
    for entry in reversed(history):
        if entry.get("role") != "user":
            continue
        content = entry.get("content", "")
        if content:
            candidates.append(content)
        if len(candidates) >= 3:
            break

    return any(_looks_like_flashcard_request(text) for text in candidates)


async def _handle_flashcard_tool(
    session: Session,
    message: str | None,
    settings,
) -> dict:
    """Handle the flashcard designer tool mode end-to-end."""
    available_file_ids = list_available_file_ids(session)
    if not available_file_ids:
        return _build_chat_response(
            {
                "answer": "I couldn't find any uploaded documents yet. Add some sources before creating flashcards.",
                "citations": [],
                "used_tools": [],
                "flashcards": [],
            }
        )

    indexed_file_ids = set(list_indexed_file_ids(session))
    missing_file_ids = [file_id for file_id in available_file_ids if file_id not in indexed_file_ids]

    if missing_file_ids:
        upload_dir = settings.get_upload_dir()
        for file_id in missing_file_ids:
            source = session.get(SourceFile, file_id)
            if not source:
                continue
            file_path = upload_dir / source.stored_filename
            if not file_path.exists():
                logger.warning("Skipping flashcard indexing for %s, file missing on disk", source.stored_filename)
                continue
            try:
                index_source_file(session, file_id, file_path)
            except Exception as exc:  # pragma: no cover - defensive logging
                logger.error("Failed to index %s for flashcard generation: %s", source.stored_filename, exc)

    indexed_file_ids = list_indexed_file_ids(session)
    if not indexed_file_ids:
        return _build_chat_response(
            {
                "answer": "I couldn't access the contents of your uploads. Please make sure your files are available and try again.",
                "citations": [],
                "used_tools": [],
                "flashcards": [],
            }
        )

    count = _extract_flashcard_count(message, settings.default_flashcard_count)
    deck_name = _derive_deck_name(message)

    deck = Deck(
        id=uuid.uuid4().hex,
        name=deck_name,
        description=(message or "Assistant-generated flashcards"),
        tags=[],
        source_ids=indexed_file_ids,
    )
    session.add(deck)
    session.commit()
    session.refresh(deck)

    try:
        deck_title, suggestions = await generate_flashcard_suggestions(
            session=session,
            deck_id=deck.id,
            file_ids=indexed_file_ids,
            prompt=message or None,
            count=count,
        )
    except Exception as exc:  # pragma: no cover - log failure for visibility
        logger.error("Flashcard suggestion generation failed: %s", exc)
        session.delete(deck)
        session.commit()
        return _build_chat_response(
            {
                "answer": "I wasn't able to generate flashcards right now. Please try again in a moment.",
                "citations": [],
                "used_tools": [],
                "flashcards": [],
            }
        )

    if deck_title:
        deck.name = deck_title
        deck.updated_at = datetime.now(timezone.utc)
        session.add(deck)

    if not suggestions:
        session.delete(deck)
        session.commit()
        return _build_chat_response(
            {
                "answer": "I couldn't find enough information in your uploads to create useful flashcards.",
                "citations": [],
                "used_tools": [],
                "flashcards": [],
            }
        )

    created_cards = create_flashcards_from_suggestions(
        session=session,
        deck_id=deck.id,
        suggestions=suggestions,
        created_via="rag",
    )

    previews = [
        {"front": card.question, "back": card.answer, "tags": list(card.tags or [])}
        for card in created_cards
    ]

    answer_text = (
        f"Created {len(created_cards)} flashcards in a new deck named '{deck.name}'. "
        "You can review them from the Decks tab."
    )

    response_payload = {
        "answer": answer_text,
        "citations": [],
        "used_tools": [
            {
                "name": "flashcard_generator",
                "arguments": {"deckId": deck.id, "count": len(created_cards)},
            }
        ],
        "flashcards": previews,
    }

    return _build_chat_response(response_payload)


async def _run_assistant_chat_async(
    request: object | None = None,
    *,
    session: Session | None = None,
    message: str | None = None,
    history: list[dict] | None = None,
    llm_provider: Optional[str] = None,
    llm_model: Optional[str] = None,
    tool_mode: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> dict:
    """
    Run assistant chat with optional RAG.

    Args:
        request: Optional AssistantChatRequest payload
        session: Database session (auto-created when omitted)
        message: User message (overridden by request when provided)
        history: Chat history (overridden by request when provided)
        llm_provider: Optional LLM provider
        llm_model: Optional LLM model
        tool_mode: Tool mode (auto, rag_search, flashcard_designer, none)
        api_key_override: Optional API key override

    Returns:
        AssistantChatResponse payload.
    """
    if request is not None:
        try:
            from app.schemas.chat import AssistantChatRequest
        except ImportError:  # pragma: no cover - defensive
            AssistantChatRequest = None  # type: ignore[assignment]
        if AssistantChatRequest is None or not isinstance(request, AssistantChatRequest):
            raise TypeError("request must be an AssistantChatRequest instance")
        message = request.message
        history = [entry.model_dump() for entry in request.history]
        llm_provider = llm_provider or request.llm_provider
        llm_model = llm_model or request.llm_model
        tool_mode = tool_mode or request.tool

    history = history or []

    # Attempt to execute tool-calling agent pipeline first.
    used_tools: list[dict] = []
    agent_payload = None

    try:
        tools = _build_tools()
        agent = create_tool_calling_agent(tools=tools)
        executor = AgentExecutor(agent=agent, tools=tools)
        agent_payload = executor.invoke({"input": message, "history": history})
    except NotImplementedError:
        agent_payload = None
    except Exception as exc:  # pragma: no cover - diagnostic logging
        logger.debug("Agent pipeline unavailable: %s", exc)
        agent_payload = None

    if agent_payload:
        flashcards = []
        answer_text = agent_payload.get("output")

        for action, observation in agent_payload.get(
            "intermediate_steps", []
        ):
            tool_name = getattr(action, "tool", None)
            if tool_name:
                tool_entry = {"name": tool_name}
                tool_args = getattr(action, "tool_input", None)
                if isinstance(tool_args, dict):
                    tool_entry["arguments"] = tool_args
                used_tools.append(tool_entry)

            if isinstance(observation, str):
                try:
                    data = json.loads(observation)
                except json.JSONDecodeError:
                    continue
                answer_text = data.get("message") or answer_text
                flashcards = data.get("flashcards") or flashcards

        response_payload = {
            "answer": answer_text or "Done.",
            "citations": [],
            "used_tools": used_tools,
            "flashcards": flashcards,
        }

        try:
            from app.schemas.chat import AssistantChatResponse
        except ImportError:  # pragma: no cover - defensive
            return response_payload

        return AssistantChatResponse(**response_payload)

    if session is None:
        from app.db import session_scope

        with session_scope() as scoped_session:
            return await _run_assistant_chat_async(
                None,
                session=scoped_session,
                message=message,
                history=history,
                llm_provider=llm_provider,
                llm_model=llm_model,
                tool_mode=tool_mode,
                api_key_override=api_key_override,
            )

    if not message:
        raise ValueError("message cannot be empty")

    settings = get_settings()
    used_tools = []

    # Resolve provider and model
    provider, model = resolve_provider_and_model(
        llm_provider, llm_model, settings, api_key_override
    )

    # Determine if we should use RAG or other tools
    normalised_tool_mode = (tool_mode or "auto").lower()

    if _should_invoke_flashcard_tool(message, history, normalised_tool_mode):
        return await _handle_flashcard_tool(session, message, settings)

    def _looks_like_knowledge_query(text: str) -> bool:
        lowered = text.lower()
        if "?" in lowered:
            return True
        keywords = (
            "who ",
            "what ",
            "where ",
            "when ",
            "why ",
            "how ",
            "explain",
            "describe",
            "summarise",
            "summarize",
            "tell me",
            "give me",
            "list ",
            "provide",
            "show me",
            "what does",
        )
        return any(keyword in lowered for keyword in keywords)

    use_rag = False
    if normalised_tool_mode == "rag_search":
        use_rag = True
    elif normalised_tool_mode == "auto" and message and _looks_like_knowledge_query(message):
        use_rag = True

    citations = []
    used_tools = []

    # Run RAG if enabled
    relevant_rag_results = []
    if use_rag:
        rag_results = run_rag(message, top_k=5, session=session)

        # Filter out low-confidence matches so casual chat doesn't get hijacked.
        MIN_RAG_SCORE = 0.25
        relevant_rag_results = [
            result
            for result in rag_results
            if isinstance(result.score, (int, float)) and result.score >= MIN_RAG_SCORE
        ]

        if not relevant_rag_results and rag_results:
            # Fallback: use the top results when the user explicitly opted into RAG
            # or auto-mode deemed it appropriate (e.g. question detected).
            relevant_rag_results = rag_results[:3]

        if relevant_rag_results:
            used_tools.append({"name": "rag_search"})

            # Add citations
            for result in relevant_rag_results:
                page_value = result.page_or_loc
                try:
                    page_number = int(str(page_value)) if page_value is not None else None
                except (TypeError, ValueError):
                    page_number = None

                citations.append(
                    {
                        "fileId": result.source_id,
                        "fileName": result.source_name,
                        "chunkId": result.chunk_id,
                        "page": page_number,
                        "score": result.score,
                    }
                )

            # Build context from RAG results
            context_parts = []
            for i, result in enumerate(relevant_rag_results, 1):
                source_ref = f"{result.source_name}"
                if result.page_or_loc:
                    source_ref += f" p.{result.page_or_loc}"
                context_parts.append(
                    f"{i}. [{source_ref}]: {result.text[:300]}")

            context = "\n\n".join(context_parts)

            # Add context to message
            message = f"""Context from uploaded documents:
{context}

User question: {message}

Please answer using the context. If details are missing, share the best insights you can and briefly mention the gap rather than refusing. Avoid requesting additional excerpts unless nothing in the context helps."""

    # Convert history to messages
    messages = convert_history_to_messages(history, system_prompt=ASSISTANT_SYSTEM_PROMPT)
    messages.append(HumanMessage(content=message))

    # Call LLM
    answer = ""
    if provider == "ollama":
        try:
            answer = await chat_with_ollama(settings, model, messages)
        except Exception as exc:
            should_fallback = isinstance(exc, httpx.ConnectError)
            if not should_fallback:
                if OllamaResponseError and isinstance(exc, OllamaResponseError):
                    should_fallback = True
                else:
                    message = str(exc).lower()
                    for phrase in (
                        "connection refused",
                        "failed to establish a new connection",
                        "endpoint",
                        "offline",
                        "timeout",
                        "timed out",
                        "connection aborted",
                        "connection error",
                    ):
                        if phrase in message:
                            should_fallback = True
                            break

            if not should_fallback:
                raise

            logger.warning(
                "Ollama request failed (%s); attempting Gemini fallback.",
                exc,
            )
            try:
                _, gemini_model = resolve_provider_and_model(
                    "gemini", None, settings, api_key_override
                )
                answer = await chat_with_gemini(
                    settings, gemini_model, messages, api_key_override
                )
            except (ValueError, httpx.ConnectError, Exception) as fallback_exc:
                logger.error("Gemini fallback failed: %s", fallback_exc)
                raise ValueError(
                    "Ollama is unavailable, and the fallback to Gemini also failed."
                ) from fallback_exc
    else:
        answer = await chat_with_gemini(settings, model, messages, api_key_override)

    response_payload = {
        "answer": answer,
        "citations": citations,
        "used_tools": used_tools,
        "flashcards": [],  # TODO: Implement flashcard extraction from response
    }

    try:
        from app.schemas.chat import AssistantChatResponse
    except ImportError:  # pragma: no cover - defensive
        return response_payload

    return AssistantChatResponse(**response_payload)


def run_assistant_chat(
    request: object | None = None,
    **kwargs,
):
    """
    Public entrypoint for assistant chat.

    Returns a coroutine when invoked inside a running event loop, otherwise
    executes synchronously and returns the response object.
    """
    import asyncio

    coro = _run_assistant_chat_async(request, **kwargs)

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    else:
        return coro
