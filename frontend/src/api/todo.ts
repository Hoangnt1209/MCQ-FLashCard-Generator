import { apiClient } from "./client";
import type { TodoItem } from "../types";

const mapTodo = (data: any): TodoItem => ({
  id: data.id,
  title: data.title,
  notes: data.notes ?? null,
  createdAt: data.created_at,
});

export const createTodo = async (title: string, notes?: string): Promise<TodoItem> => {
  const response = await apiClient.post("/todo", { title, notes });
  return mapTodo(response.data);
};

export const listTodos = async (): Promise<TodoItem[]> => {
  const response = await apiClient.get("/todo");
  return response.data.map(mapTodo);
};

export const deleteTodo = async (todoId: string): Promise<void> => {
  await apiClient.delete(`/todo/${todoId}`);
};
