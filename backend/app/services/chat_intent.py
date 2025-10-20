"""Chat intent classification service"""

from typing import Literal

IntentType = Literal["chat", "flashcard_create", "rag_search", "unknown"]


def classify_intent(message: str) -> IntentType:
    """
    Classify user intent from message.

    Args:
        message: User message

    Returns:
        Intent type
    """
    message_lower = message.lower()

    # Flashcard creation keywords
    flashcard_keywords = [
        "create flashcard",
        "make flashcard",
        "generate flashcard",
        "add flashcard",
        "create card",
        "make card",
    ]

    if any(keyword in message_lower for keyword in flashcard_keywords):
        return "flashcard_create"

    # RAG search keywords
    rag_keywords = [
        "search",
        "find",
        "what is",
        "what are",
        "explain",
        "tell me about",
    ]

    if any(keyword in message_lower for keyword in rag_keywords):
        return "rag_search"

    # Default to chat
    return "chat"
