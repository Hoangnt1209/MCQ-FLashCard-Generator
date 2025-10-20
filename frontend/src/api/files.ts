import { apiClient } from "./client";
import type { FileUploadResponse, SourceFile } from "../types";

const mapSourceFile = (data: any): SourceFile => ({
  id: data.id,
  originalFilename: data.original_filename,
  storedFilename: data.stored_filename,
  size: data.size,
  indexed: data.indexed,
  chunkCount: typeof data.chunk_count === "number" ? data.chunk_count : undefined,
  createdAt: data.created_at,
  updatedAt: data.updated_at,
});

export const listFiles = async (): Promise<SourceFile[]> => {
  const response = await apiClient.get("/files");
  return response.data.map(mapSourceFile);
};

export const deleteFile = async (fileId: string): Promise<void> => {
  await apiClient.delete(`/files/${fileId}`);
};

export const uploadFile = async (file: File): Promise<FileUploadResponse> => {
  const formData = new FormData();
  formData.append("file", file);
  const response = await apiClient.post("/files/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const indexFiles = async (
  fileIds: string[],
  embeddingModel?: string,
): Promise<{ indexed: number; skipped: string[] }> => {
  const payload: Record<string, unknown> = { file_ids: fileIds };
  const trimmed = embeddingModel?.trim();
  if (trimmed) {
    payload.embedding_model = trimmed;
  }
  const response = await apiClient.post("/rag/index", payload);
  return response.data;
};
