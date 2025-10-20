import { apiClient } from "./client";
import type { Citation, FlashcardPreview, ToolCall } from "../types";

export interface AssistantChatHistoryEntry {
  role: "user" | "assistant";
  content: string;
}

export interface AssistantChatRequest {
  message: string;
  history: AssistantChatHistoryEntry[];
  llm_provider?: "ollama" | "gemini";
  llm_model?: string;
  tool?: "auto" | "rag_search" | "flashcard_designer" | "none";
}

export interface AssistantChatResponse {
  answer: string;
  citations: Citation[];
  usedTools: ToolCall[];
  flashcards: FlashcardPreview[];
}

const mapCitation = (data: any): Citation => ({
  fileId: data.file_id,
  fileName: data.file_name,
  chunkId: data.chunk_id,
  page: data.page ?? undefined,
  score: data.score ?? undefined,
});

const mapToolCall = (data: any): ToolCall => {
  const name = typeof data?.name === "string" ? data.name : "unknown";
  const rawArguments = data?.arguments;
  if (rawArguments === null || rawArguments === undefined) {
    return { name };
  }
  if (typeof rawArguments === "object") {
    return { name, arguments: rawArguments as Record<string, unknown> };
  }
  return { name, arguments: { value: String(rawArguments) } };
};

const mapFlashcard = (data: any): FlashcardPreview => ({
  front: typeof data?.front === "string" ? data.front : "",
  back: typeof data?.back === "string" ? data.back : "",
  tags: Array.isArray(data?.tags) ? data.tags.map((tag: any) => String(tag)) : [],
});

export const sendAssistantChat = async (payload: AssistantChatRequest): Promise<AssistantChatResponse> => {
  const requestBody: Record<string, unknown> = {
    message: payload.message,
    history: payload.history,
  };

  if (payload.llm_provider) {
    requestBody.llm_provider = payload.llm_provider;
  }
  if (typeof payload.llm_model === "string" && payload.llm_model.trim().length > 0) {
    requestBody.llm_model = payload.llm_model.trim();
  }
  if (payload.tool) {
    requestBody.tool = payload.tool;
  }

  const response = await apiClient.post("/chat/assistant", requestBody);

  return {
    answer: response.data.answer,
    citations: Array.isArray(response.data.citations) ? response.data.citations.map(mapCitation) : [],
    usedTools: Array.isArray(response.data.used_tools) ? response.data.used_tools.map(mapToolCall) : [],
    flashcards: Array.isArray(response.data.flashcards)
      ? response.data.flashcards
          .map(mapFlashcard)
          .filter((card: FlashcardPreview) => card.front && card.back)
      : [],
  };
};
