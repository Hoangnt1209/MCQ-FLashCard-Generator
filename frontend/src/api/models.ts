import { apiClient } from "./client";

export type ModelProviderKey = "ollama" | "gemini";

export interface ModelBuckets {
  chat: string[];
  embedding: string[];
}

export type ModelOptions = Record<ModelProviderKey, ModelBuckets>;

type ProviderEntry = {
  provider?: unknown;
  models?: unknown;
};

type ModelsEndpointResponse =
  | {
      providers?: ProviderEntry[];
    }
  | Record<string, unknown>;

const PROVIDER_KEYS: readonly ModelProviderKey[] = ["ollama", "gemini"];

const EMPTY_BUCKETS = (): ModelBuckets => ({ chat: [], embedding: [] });

const normalizeModelName = (input: unknown, provider?: ModelProviderKey): string | null => {
  if (typeof input === "string") {
    const trimmed = input.trim();
    return trimmed.length > 0 ? trimmed : null;
  }

  if (input && typeof input === "object") {
    const record = input as Record<string, unknown>;
    const candidateKeys =
      provider === "ollama"
        ? (["model", "name", "id", "displayName"] as const)
        : (["id", "model", "name", "displayName"] as const);

    for (const key of candidateKeys) {
      const value = record[key];
      if (typeof value === "string") {
        const trimmed = value.trim();
        if (trimmed.length > 0) {
          return trimmed;
        }
      }
    }
  }

  return null;
};

const sanitizeStringArray = (value: unknown): string[] => {
  if (!Array.isArray(value)) {
    return [];
  }
  const seen = new Set<string>();
  const result: string[] = [];
  for (const entry of value) {
    if (typeof entry !== "string") continue;
    const trimmed = entry.trim();
    if (!trimmed) continue;
    const key = trimmed.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(trimmed);
  }
  return result;
};

const isModelBuckets = (value: unknown): value is ModelBuckets =>
  value !== null &&
  typeof value === "object" &&
  Array.isArray((value as { chat?: unknown }).chat) &&
  Array.isArray((value as { embedding?: unknown }).embedding);

const inferModelCategory = (entry: unknown, name: string): keyof ModelBuckets => {
  const lowerName = name.toLowerCase();

  const hintFromName =
    lowerName.includes("embed") ||
    lowerName.includes("embedding") ||
    lowerName.includes("textembedding");

  if (entry && typeof entry === "object") {
    const record = entry as Record<string, unknown>;
    const typeCandidate = record.type ?? record.category ?? record.kind ?? record.model_type;
    if (typeof typeCandidate === "string") {
      const lowered = typeCandidate.toLowerCase();
      if (lowered.includes("embed")) {
        return "embedding";
      }
      if (lowered.includes("chat") || lowered.includes("generate")) {
        return "chat";
      }
    }

    const methodsCandidate =
      record.supportedGenerationMethods ??
      record.supported_generation_methods ??
      record.supported_methods;
    if (Array.isArray(methodsCandidate)) {
      for (const method of methodsCandidate) {
        if (typeof method !== "string") continue;
        const lowered = method.toLowerCase();
        if (lowered.includes("embed")) {
          return "embedding";
        }
      }
      for (const method of methodsCandidate) {
        if (typeof method !== "string") continue;
        const lowered = method.toLowerCase();
        if (
          lowered.includes("generate") ||
          lowered.includes("chat") ||
          lowered.includes("predict")
        ) {
          return "chat";
        }
      }
    }
  }

  return hintFromName ? "embedding" : "chat";
};

const mergeBuckets = (target: ModelBuckets, source: ModelBuckets): ModelBuckets => {
  const pushUnique = (list: string[], value: string) => {
    const key = value.toLowerCase();
    if (list.some((entry) => entry.toLowerCase() === key)) {
      return;
    }
    list.push(value);
  };

  for (const name of source.chat) {
    pushUnique(target.chat, name);
  }
  for (const name of source.embedding) {
    pushUnique(target.embedding, name);
  }
  return target;
};

const collectModelNames = (rawModels: unknown, provider?: ModelProviderKey): ModelBuckets => {
  if (isModelBuckets(rawModels)) {
    return {
      chat: sanitizeStringArray(rawModels.chat),
      embedding: sanitizeStringArray(rawModels.embedding),
    };
  }

  if (!Array.isArray(rawModels)) {
    const single = normalizeModelName(rawModels, provider);
    if (!single) {
      return EMPTY_BUCKETS();
    }
    const category = inferModelCategory(rawModels, single);
    const bucket = EMPTY_BUCKETS();
    bucket[category].push(single);
    return bucket;
  }

  const seen = {
    chat: new Set<string>(),
    embedding: new Set<string>(),
  };
  const buckets = EMPTY_BUCKETS();

  for (const entry of rawModels) {
    const normalized = normalizeModelName(entry, provider);
    if (!normalized) continue;
    const category = inferModelCategory(entry, normalized);
    const key = normalized.toLowerCase();
    if (seen[category].has(key)) continue;
    seen[category].add(key);
    buckets[category].push(normalized);
  }

  return buckets;
};

export const normalizeModelOptions = (raw: unknown): ModelOptions => {
  const fallback: ModelOptions = {
    ollama: EMPTY_BUCKETS(),
    gemini: EMPTY_BUCKETS(),
  };

  if (!raw || typeof raw !== "object") {
    return fallback;
  }

  const payload = raw as ModelsEndpointResponse;

  if (Array.isArray(payload.providers)) {
    for (const entry of payload.providers) {
      const provider = entry?.provider;
      if (provider === "ollama" || provider === "gemini") {
        const key = provider as ModelProviderKey;
        const buckets = collectModelNames(entry?.models, key);
        fallback[key] = mergeBuckets(EMPTY_BUCKETS(), buckets);
      }
    }
    return fallback;
  }

  const record = raw as Record<string, unknown>;
  for (const provider of PROVIDER_KEYS) {
    const candidate = record[provider];
    if (candidate === undefined) continue;

    if (isModelBuckets(candidate)) {
      fallback[provider] = {
        chat: sanitizeStringArray(candidate.chat),
        embedding: sanitizeStringArray(candidate.embedding),
      };
      continue;
    }

    if (Array.isArray(candidate) && candidate.every((value) => typeof value === "string")) {
      fallback[provider] = {
        chat: sanitizeStringArray(candidate),
        embedding: [],
      };
      continue;
    }

    const buckets = collectModelNames(candidate, provider);
    fallback[provider] = mergeBuckets(EMPTY_BUCKETS(), buckets);
  }

  return fallback;
};

export const getModels = async (geminiApiKey?: string): Promise<ModelOptions> => {
  const headers: Record<string, string> = {};
  if (geminiApiKey) {
    headers["X-Gemini-Api-Key"] = geminiApiKey;
  }
  const response = await apiClient.get<ModelsEndpointResponse>("/models", { headers });
  return normalizeModelOptions(response.data);
};
