export interface SourceFile {
  id: string;
  originalFilename: string;
  storedFilename: string;
  size: number;
  indexed: boolean;
  chunkCount?: number;
  createdAt: string;
  updatedAt: string;
}

export interface FileUploadResponse {
  fileId: string;
  filename: string;
  size: number;
  contentType?: string;
}

export interface Citation {
  fileId: string;
  fileName: string;
  chunkId: string;
  page?: number;
  score?: number;
}

export interface ToolCall {
  name: string;
  arguments?: Record<string, unknown> | { value: string };
}

export interface FlashcardPreview {
  front: string;
  back: string;
  tags: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  usedTools?: ToolCall[];
  flashcards?: FlashcardPreview[];
  createdAt: number;
}

export interface Deck {
  id: string;
  name: string;
  description?: string;
  tags: string[];
  sourceIds: string[];
  createdAt: string;
  updatedAt: string;
}

export interface SourceLink {
  id: string;
  chunkId: string;
  sourceId: string;
  pageOrLoc?: string;
  evidence: string;
  createdAt: string;
}

export interface Flashcard {
  id: string;
  deckId: string;
  type: "qa" | "cloze" | "mcq";
  front: string;
  back: string;
  distractors: string[];
  tags: string[];
  difficulty?: number;
  createdVia: "rag" | "manual";
  notes?: string;

  // Spaced repetition fields
  easeFactor: number;
  interval: number;
  repetitions: number;
  nextReview?: string;
  lastReviewed?: string;
  leitnerBox: number;

  // Source links for RAG grounding
  sourceLinks: SourceLink[];

  createdAt: string;
  updatedAt: string;
}

export interface FlashcardPage {
  items: Flashcard[];
  page: number;
  pageSize: number;
  total: number;
}

export interface FlashcardGenerationRequest {
  deckId: string;
  fileIds?: string[];
  prompt?: string;
  count: number;
}

export interface FlashcardGenerationResponse {
  created: number;
  cards: Flashcard[];
}

export interface TodoItem {
  id: string;
  title: string;
  notes?: string | null;
  createdAt: string;
}
