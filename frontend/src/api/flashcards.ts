import { apiClient } from "./client";
import type {
  Deck,
  Flashcard,
  FlashcardGenerationRequest,
  FlashcardGenerationResponse,
  FlashcardPage,
} from "../types";

const mapDeck = (data: any): Deck => ({
  id: data.id,
  name: data.name,
  description: data.description,
  tags: data.tags ?? [],
  sourceIds: data.source_ids ?? [],
  createdAt: data.created_at,
  updatedAt: data.updated_at,
});

const mapSourceLink = (data: any) => ({
  id: data.id,
  chunkId: data.chunk_id,
  sourceId: data.source_id,
  pageOrLoc: data.page_or_loc,
  evidence: data.evidence,
  createdAt: data.created_at,
});

const mapFlashcard = (data: any): Flashcard => ({
  id: data.id,
  deckId: data.deck_id,
  type: data.type ?? "qa",
  front: data.front,
  back: data.back,
  distractors: data.distractors ?? [],
  tags: data.tags ?? [],
  difficulty: data.difficulty,
  createdVia: data.created_via ?? "manual",
  notes: data.notes,
  easeFactor: data.ease_factor ?? 2.5,
  interval: data.interval ?? 0,
  repetitions: data.repetitions ?? 0,
  nextReview: data.next_review,
  lastReviewed: data.last_reviewed,
  leitnerBox: data.leitner_box ?? 0,
  sourceLinks: (data.source_links ?? []).map(mapSourceLink),
  createdAt: data.created_at,
  updatedAt: data.updated_at,
});

export const listDecks = async (): Promise<Deck[]> => {
  const response = await apiClient.get("/flashcards/decks");
  return response.data.map(mapDeck);
};

export const createDeck = async (name: string): Promise<Deck> => {
  const response = await apiClient.post("/flashcards/decks", { name });
  return mapDeck(response.data);
};

export const deleteDeck = async (deckId: string): Promise<void> => {
  await apiClient.delete(`/flashcards/decks/${deckId}`);
};

export const createFlashcard = async (payload: {
  deckId: string;
  front: string;
  back: string;
  tags?: string[];
}) => {
  const response = await apiClient.post("/flashcards", {
    deck_id: payload.deckId,
    front: payload.front,
    back: payload.back,
    tags: payload.tags ?? [],
  });
  return mapFlashcard(response.data);
};

export const updateFlashcard = async (
  cardId: string,
  payload: { front?: string; back?: string; tags?: string[] }
): Promise<Flashcard> => {
  const response = await apiClient.patch(`/flashcards/${cardId}`, {
    front: payload.front,
    back: payload.back,
    tags: payload.tags,
  });
  return mapFlashcard(response.data);
};

export const deleteFlashcard = async (cardId: string): Promise<void> => {
  await apiClient.delete(`/flashcards/${cardId}`);
};

export const listFlashcards = async (
  deckId: string,
  page: number,
  pageSize: number
): Promise<FlashcardPage> => {
  const response = await apiClient.get("/flashcards", {
    params: {
      deck_id: deckId,
      page,
      page_size: pageSize,
    },
  });
  return {
    items: response.data.items.map(mapFlashcard),
    page: response.data.page,
    pageSize: response.data.page_size,
    total: response.data.total,
  };
};

export const generateFlashcards = async (
  payload: FlashcardGenerationRequest
): Promise<FlashcardGenerationResponse> => {
  const response = await apiClient.post("/flashcards/generate", {
    deck_id: payload.deckId,
    file_ids: payload.fileIds,
    prompt: payload.prompt,
    count: payload.count,
  });
  return {
    created: response.data.created,
    cards: response.data.cards.map(mapFlashcard),
  };
};
