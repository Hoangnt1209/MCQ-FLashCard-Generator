"""Flashcard endpoints"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, func, select

from app.db import get_session
from app.models.entities import Deck, Flashcard, SourceLink, StudySession, StudyRecord
from app.schemas.flashcards import (
    DeckCreate,
    DeckResponse,
    DeckUpdate,
    FlashcardCreate,
    FlashcardGenerationRequest,
    FlashcardGenerationResponse,
    FlashcardListResponse,
    FlashcardResponse,
    FlashcardUpdate,
    SourceLinkResponse,
    StudyRecordCreate,
    StudyRecordResponse,
    StudySessionCreate,
    StudySessionResponse,
)
from app.services.flashcard_generation import (
    create_flashcards_from_suggestions,
    generate_flashcard_suggestions,
)

router = APIRouter(tags=["Flashcards"])


# Deck endpoints
@router.post("/flashcards/decks", response_model=DeckResponse)
async def create_deck(
    payload: DeckCreate,
    session: Session = Depends(get_session),
) -> DeckResponse:
    """Create a new deck"""
    deck = Deck(
        id=uuid.uuid4().hex,
        name=payload.name,
        description=payload.description,
        tags=payload.tags,
        source_ids=payload.source_ids,
    )
    session.add(deck)
    session.commit()
    session.refresh(deck)
    return DeckResponse.model_validate(deck)


@router.get("/flashcards/decks", response_model=list[DeckResponse])
async def list_decks(
    session: Session = Depends(get_session),
) -> list[DeckResponse]:
    """List all decks"""
    decks = session.exec(select(Deck)).all()
    return [DeckResponse.model_validate(deck) for deck in decks]


@router.get("/flashcards/decks/{deck_id}", response_model=DeckResponse)
async def get_deck(
    deck_id: str,
    session: Session = Depends(get_session),
) -> DeckResponse:
    """Get a specific deck"""
    deck = session.get(Deck, deck_id)
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")
    return DeckResponse.model_validate(deck)


@router.patch("/flashcards/decks/{deck_id}", response_model=DeckResponse)
async def update_deck(
    deck_id: str,
    payload: DeckUpdate,
    session: Session = Depends(get_session),
) -> DeckResponse:
    """Update a deck"""
    deck = session.get(Deck, deck_id)
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    if payload.name is not None:
        deck.name = payload.name
    if payload.description is not None:
        deck.description = payload.description
    if payload.tags is not None:
        deck.tags = payload.tags
    if payload.source_ids is not None:
        deck.source_ids = payload.source_ids

    deck.updated_at = datetime.now(timezone.utc)
    session.add(deck)
    session.commit()
    session.refresh(deck)
    return DeckResponse.model_validate(deck)


@router.delete("/flashcards/decks/{deck_id}", status_code=204)
async def delete_deck(
    deck_id: str,
    session: Session = Depends(get_session),
) -> None:
    """Delete a deck and all its flashcards"""
    deck = session.get(Deck, deck_id)
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    # Delete all flashcards in deck (cascade should handle source links)
    statement = select(Flashcard).where(Flashcard.deck_id == deck_id)
    flashcards = session.exec(statement).all()
    for card in flashcards:
        session.delete(card)

    session.delete(deck)
    session.commit()


# Flashcard endpoints
@router.post("/flashcards", response_model=FlashcardResponse)
async def create_flashcard(
    payload: FlashcardCreate,
    session: Session = Depends(get_session),
) -> FlashcardResponse:
    """Create a new flashcard"""
    # Verify deck exists
    deck = session.get(Deck, payload.deck_id)
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    # Create flashcard
    card_id = uuid.uuid4().hex
    card = Flashcard(
        id=card_id,
        deck_id=payload.deck_id,
        type=payload.type,
        question=payload.front,
        answer=payload.back,
        distractors=payload.distractors,
        tags=payload.tags,
        difficulty=payload.difficulty,
        created_via=payload.created_via,
        notes=payload.notes,
    )
    session.add(card)

    # Create source links
    for link_data in payload.source_links:
        link = SourceLink(
            id=uuid.uuid4().hex,
            flashcard_id=card_id,
            chunk_id=link_data.chunk_id,
            source_id=link_data.source_id,
            page_or_loc=link_data.page_or_loc,
            evidence=link_data.evidence,
        )
        session.add(link)

    session.commit()
    session.refresh(card)

    # Load source links
    statement = select(SourceLink).where(SourceLink.flashcard_id == card_id)
    source_links = session.exec(statement).all()

    return _build_flashcard_response(card, source_links)


@router.get("/flashcards", response_model=FlashcardListResponse)
async def list_flashcards(
    deck_id: str = Query(...),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
) -> FlashcardListResponse:
    """List flashcards in a deck with pagination"""
    # Get total count
    count_statement = (
        select(func.count(Flashcard.id))
        .where(Flashcard.deck_id == deck_id)
    )
    total = session.exec(count_statement).one()

    # Get paginated flashcards
    offset = (page - 1) * page_size
    statement = (
        select(Flashcard)
        .where(Flashcard.deck_id == deck_id)
        .offset(offset)
        .limit(page_size)
    )
    flashcards = session.exec(statement).all()

    # Build responses
    items = []
    for card in flashcards:
        statement = select(SourceLink).where(
            SourceLink.flashcard_id == card.id)
        source_links = session.exec(statement).all()
        items.append(_build_flashcard_response(card, source_links))

    return FlashcardListResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/flashcards/{card_id}", response_model=FlashcardResponse)
async def get_flashcard(
    card_id: str,
    session: Session = Depends(get_session),
) -> FlashcardResponse:
    """Get a specific flashcard"""
    card = session.get(Flashcard, card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")

    statement = select(SourceLink).where(SourceLink.flashcard_id == card_id)
    source_links = session.exec(statement).all()

    return _build_flashcard_response(card, source_links)


@router.patch("/flashcards/{card_id}", response_model=FlashcardResponse)
async def update_flashcard(
    card_id: str,
    payload: FlashcardUpdate,
    session: Session = Depends(get_session),
) -> FlashcardResponse:
    """Update a flashcard"""
    card = session.get(Flashcard, card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")

    if payload.front is not None:
        card.question = payload.front
    if payload.back is not None:
        card.answer = payload.back
    if payload.distractors is not None:
        card.distractors = payload.distractors
    if payload.tags is not None:
        card.tags = payload.tags
    if payload.difficulty is not None:
        card.difficulty = payload.difficulty
    if payload.notes is not None:
        card.notes = payload.notes

    card.updated_at = datetime.now(timezone.utc)
    session.add(card)
    session.commit()
    session.refresh(card)

    statement = select(SourceLink).where(SourceLink.flashcard_id == card_id)
    source_links = session.exec(statement).all()

    return _build_flashcard_response(card, source_links)


@router.delete("/flashcards/{card_id}", status_code=204)
async def delete_flashcard(
    card_id: str,
    session: Session = Depends(get_session),
) -> None:
    """Delete a flashcard"""
    card = session.get(Flashcard, card_id)
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")

    # Delete source links
    statement = select(SourceLink).where(SourceLink.flashcard_id == card_id)
    links = session.exec(statement).all()
    for link in links:
        session.delete(link)

    session.delete(card)
    session.commit()


# Flashcard generation endpoint
@router.post("/flashcards/generate", response_model=FlashcardGenerationResponse)
async def generate_flashcards(
    payload: FlashcardGenerationRequest,
    session: Session = Depends(get_session),
) -> FlashcardGenerationResponse:
    """Generate flashcards using RAG and LLM"""
    try:
        # Generate suggestions (and optional deck title)
        _, suggestions = await generate_flashcard_suggestions(
            session,
            payload.deck_id,
            file_ids=payload.file_ids,
            prompt=payload.prompt,
            count=payload.count,
        )

        # Create flashcards from suggestions
        cards = create_flashcards_from_suggestions(
            session, payload.deck_id, suggestions, created_via="rag"
        )

        # Build responses
        responses = []
        for card in cards:
            statement = select(SourceLink).where(
                SourceLink.flashcard_id == card.id
            )
            source_links = session.exec(statement).all()
            responses.append(_build_flashcard_response(card, source_links))

        return FlashcardGenerationResponse(
            created=len(responses),
            cards=responses,
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# Study session endpoints
@router.post("/flashcards/study/sessions", response_model=StudySessionResponse)
async def create_study_session(
    payload: StudySessionCreate,
    session: Session = Depends(get_session),
) -> StudySessionResponse:
    """Create a study session with spaced repetition"""
    # Create session
    session_id = uuid.uuid4().hex
    study_session = StudySession(
        id=session_id,
        deck_id=payload.deck_id,
        algorithm=payload.algorithm,
        target_count=payload.target_count,
        new_ratio=payload.new_ratio,
        learning_ratio=payload.learning_ratio,
        review_ratio=payload.review_ratio,
    )
    session.add(study_session)

    # Select cards based on spaced repetition algorithm
    # TODO: Implement proper card selection based on algorithm
    # For now, just get cards from deck
    statement = select(Flashcard)
    if payload.deck_id:
        statement = statement.where(Flashcard.deck_id == payload.deck_id)
    statement = statement.limit(payload.target_count)

    flashcards = session.exec(statement).all()
    card_ids = [card.id for card in flashcards]

    session.commit()
    session.refresh(study_session)

    return StudySessionResponse(
        session_id=study_session.id,
        card_ids=card_ids,
        algorithm=study_session.algorithm,
        started_at=study_session.started_at,
    )


@router.post("/flashcards/study/record", response_model=StudyRecordResponse)
async def record_study(
    session_id: str = Query(...),
    payload: StudyRecordCreate = ...,
    session: Session = Depends(get_session),
) -> StudyRecordResponse:
    """Record a card review and update spaced repetition data"""
    # Verify session exists
    study_session = session.get(StudySession, session_id)
    if not study_session:
        raise HTTPException(status_code=404, detail="Study session not found")

    # Verify card exists
    card = session.get(Flashcard, payload.flashcard_id)
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")

    # Create study record
    record = StudyRecord(
        id=uuid.uuid4().hex,
        session_id=session_id,
        flashcard_id=payload.flashcard_id,
        rating=payload.rating,
        response_time_ms=payload.response_time_ms,
    )
    session.add(record)

    # Update card spaced repetition data (SM2 algorithm)
    _update_card_sm2(card, payload.rating)
    session.add(card)

    session.commit()
    session.refresh(record)

    return StudyRecordResponse.model_validate(record)


def _build_flashcard_response(
    card: Flashcard, source_links: list[SourceLink]
) -> FlashcardResponse:
    """Build flashcard response with source links"""
    return FlashcardResponse(
        id=card.id,
        deck_id=card.deck_id,
        type=card.type,
        front=card.question,
        back=card.answer,
        distractors=card.distractors,
        tags=card.tags,
        difficulty=card.difficulty,
        created_via=card.created_via,
        notes=card.notes,
        ease_factor=card.ease_factor,
        interval=card.interval,
        repetitions=card.repetitions,
        next_review=card.next_review,
        last_reviewed=card.last_reviewed,
        leitner_box=card.leitner_box,
        source_links=[
            SourceLinkResponse.model_validate(link, from_attributes=True)
            for link in source_links
        ],
        created_at=card.created_at,
        updated_at=card.updated_at,
    )


def _update_card_sm2(card: Flashcard, rating: int) -> None:
    """
    Update flashcard using SM2 spaced repetition algorithm.

    Rating scale:
    0-2: Fail (reset)
    3-5: Pass (increase interval)
    """
    now = datetime.now(timezone.utc)
    card.last_reviewed = now

    if rating < 3:
        # Failed - reset
        card.repetitions = 0
        card.interval = 0
        card.leitner_box = max(0, card.leitner_box - 1)
    else:
        # Passed
        card.repetitions += 1
        card.ease_factor = max(
            1.3, card.ease_factor +
            (0.1 - (5 - rating) * (0.08 + (5 - rating) * 0.02))
        )

        if card.repetitions == 1:
            card.interval = 1
        elif card.repetitions == 2:
            card.interval = 6
        else:
            card.interval = int(card.interval * card.ease_factor)

        card.leitner_box = min(5, card.leitner_box + 1)

    # Calculate next review date
    from datetime import timedelta

    card.next_review = now + timedelta(days=card.interval)
