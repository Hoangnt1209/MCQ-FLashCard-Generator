import { useEffect, useMemo, useRef, useState, type UIEventHandler } from "react";
import type { FormEvent } from "react";
import { v4 as uuid } from "uuid";
import clsx from "clsx";
import {
  getModels,
  normalizeModelOptions,
  type ModelOptions,
} from "../api/models";
import { Button } from "../components/Button";
import { ChatMessage } from "../components/ChatMessage";
import { sendAssistantChat } from "../api/chat";
import type {
  ChatMessage as ChatMessageType,
  FlashcardPreview,
  ToolCall,
} from "../types";
import toast from "react-hot-toast";

type LlmProviderOption = "ollama" | "gemini";
type ToolModeOption = "auto" | "rag_search" | "flashcard_designer" | "none";

interface ConversationSettings {
  provider: LlmProviderOption;
  model: string;
  embeddingModel: string;
  tool: ToolModeOption;
}

interface Conversation {
  id: string;
  title: string;
  messages: ChatMessageType[];
  createdAt: number;
  updatedAt: number;
  settings: ConversationSettings;
}

interface MessageFormState {
  message: string;
}

const initialFormState: MessageFormState = { message: "" };
const STORAGE_KEY = "chat.conversations";
const MAX_TITLE_LENGTH = 60;
const DEFAULT_PROVIDER: LlmProviderOption = "ollama";
const DEFAULT_TOOL_MODE: ToolModeOption = "auto";

const createDefaultSettings = (): ConversationSettings => ({
  provider: DEFAULT_PROVIDER,
  model: "",
  embeddingModel: "",
  tool: DEFAULT_TOOL_MODE,
});

const isValidProvider = (value: unknown): value is LlmProviderOption =>
  value === "ollama" || value === "gemini";

const isValidToolMode = (value: unknown): value is ToolModeOption =>
  value === "auto" ||
  value === "rag_search" ||
  value === "flashcard_designer" ||
  value === "none";

type ModelOptionState = ModelOptions;

const PROVIDER_OPTIONS: readonly LlmProviderOption[] = ["ollama", "gemini"];

const PROVIDER_LABELS: Record<LlmProviderOption, string> = {
  ollama: "Ollama (local)",
  gemini: "Gemini (Google)",
};

const STORAGE_MODELS_KEY = "chat.modelOptions";



const TOOL_MODE_OPTIONS: {
  value: ToolModeOption;
  label: string;
  description: string;
  shortLabel: string;
}[] = [
  {
    value: "auto",
    label: "Auto detect",
    description: "Let the assistant pick when tools are helpful.",
    shortLabel: "Auto",
  },
  {
    value: "rag_search",
    label: "Document search",
    description: "Always gather grounded context from your indexed files first.",
    shortLabel: "Docs",
  },
  {
    value: "flashcard_designer",
    label: "Flashcards",
    description: "Jump straight to creating study cards from your sources.",
    shortLabel: "Cards",
  },
  {
    value: "none",
    label: "Conversation only",
    description: "Answer directly without invoking any tools.",
    shortLabel: "Chat",
  },
];

const TOOL_MODE_SUMMARY: Record<ToolModeOption, string> = TOOL_MODE_OPTIONS.reduce(
  (accumulator, option) => {
    accumulator[option.value] = option.shortLabel;
    return accumulator;
  },
  {} as Record<ToolModeOption, string>
);

const truncateLabel = (value: string, limit = 22): string => {
  const trimmed = value.trim();
  if (trimmed.length <= limit) {
    return trimmed;
  }
  if (limit <= 3) {
    return trimmed.slice(0, limit);
  }
  return `${trimmed.slice(0, limit - 3)}...`;
};

const createEmptyConversation = (): Conversation => ({
  id: uuid(),
  title: "New chat",
  messages: [],
  createdAt: Date.now(),
  updatedAt: Date.now(),
  settings: createDefaultSettings(),
});

const normalizeToolCall = (input: any): ToolCall | null => {
  if (!input || typeof input !== "object") return null;
  const name = typeof input.name === "string" ? input.name : "unknown";
  const argumentsValue = (input as { arguments?: unknown }).arguments;
  if (argumentsValue === null || argumentsValue === undefined) {
    return { name };
  }
  if (typeof argumentsValue === "object") {
    return { name, arguments: argumentsValue as Record<string, unknown> };
  }
  return { name, arguments: { value: String(argumentsValue) } };
};

const normalizeFlashcard = (input: any): FlashcardPreview | null => {
  if (!input || typeof input !== "object") return null;
  const front = typeof input.front === "string" ? input.front : "";
  const back = typeof input.back === "string" ? input.back : "";
  if (!front || !back) return null;
  const tags = Array.isArray(input.tags)
    ? input.tags.map((tag: any) => String(tag))
    : [];
  return { front, back, tags };
};

const sanitizeConversation = (input: any): Conversation => {
  const rawMessages = Array.isArray(input?.messages) ? input.messages : [];
  const messages: ChatMessageType[] = rawMessages
    .map((message: any) => ({
      id: typeof message?.id === "string" ? message.id : uuid(),
      role: message?.role === "assistant" ? "assistant" : "user",
      content: typeof message?.content === "string" ? message.content : "",
      citations: Array.isArray(message?.citations)
        ? message.citations
        : undefined,
      usedTools: Array.isArray(message?.usedTools)
        ? (message.usedTools
            .map(normalizeToolCall)
            .filter(Boolean) as ToolCall[])
        : undefined,
      flashcards: Array.isArray(message?.flashcards)
        ? (message.flashcards
            .map(normalizeFlashcard)
            .filter(Boolean) as FlashcardPreview[])
        : undefined,
      createdAt:
        typeof message?.createdAt === "number" ? message.createdAt : Date.now(),
    }))
    .filter((message: ChatMessageType) => typeof message.content === "string");

  const mostRecent = messages.length
    ? messages[messages.length - 1].createdAt
    : Date.now();

  const rawSettings = (input && typeof input === "object" && "settings" in input ? (input as any).settings : null) ?? {};
  const providerCandidate = (rawSettings as { provider?: unknown }).provider;
  const modelCandidate = (rawSettings as { model?: unknown }).model;
  const embeddingCandidate =
    (rawSettings as { embeddingModel?: unknown }).embeddingModel ??
    (rawSettings as { embedding_model?: unknown }).embedding_model;
  const toolCandidate = (rawSettings as { tool?: unknown }).tool;

  const settings: ConversationSettings = {
    provider: isValidProvider(providerCandidate) ? providerCandidate : DEFAULT_PROVIDER,
    model: typeof modelCandidate === "string" ? modelCandidate.trim() : "",
    embeddingModel:
      typeof embeddingCandidate === "string" ? embeddingCandidate.trim() : "",
    tool: isValidToolMode(toolCandidate) ? toolCandidate : DEFAULT_TOOL_MODE,
  };

  return {
    id: typeof input?.id === "string" ? input.id : uuid(),
    title:
      typeof input?.title === "string" && input.title.trim().length > 0
        ? input.title
        : "New chat",
    messages,
    createdAt:
      typeof input?.createdAt === "number" ? input.createdAt : mostRecent,
    updatedAt: Math.max(
      typeof input?.updatedAt === "number" ? input.updatedAt : mostRecent,
      mostRecent
    ),
    settings,
  };
};

const loadInitialConversations = (): Conversation[] => {
  if (typeof window === "undefined") {
    return [createEmptyConversation()];
  }
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (!stored) {
      return [createEmptyConversation()];
    }
    const parsed = JSON.parse(stored);
    if (!Array.isArray(parsed) || parsed.length === 0) {
      return [createEmptyConversation()];
    }
    const conversations = parsed
      .map(sanitizeConversation)
      .sort((a: Conversation, b: Conversation) => b.updatedAt - a.updatedAt);
    return conversations.length ? conversations : [createEmptyConversation()];
  } catch {
    return [createEmptyConversation()];
  }
};

const deriveTitle = (content: string) => {
  const normalized = content.replace(/\s+/g, " ").trim();
  if (!normalized) return "New chat";
  if (normalized.length <= MAX_TITLE_LENGTH) return normalized;
  return `${normalized.slice(0, MAX_TITLE_LENGTH - 1)}…`;
};

const getPreview = (conversation: Conversation) => {
  if (conversation.messages.length === 0) return "No messages yet.";
  const last = conversation.messages[conversation.messages.length - 1];
  const cleaned = last.content.replace(/\s+/g, " ").trim();
  if (cleaned.length <= 80) return cleaned;
  return `${cleaned.slice(0, 79)}…`;
};

export const ChatPage = () => {
  const [form, setForm] = useState(initialFormState);
  const [isSending, setIsSending] = useState(false);
  const initialStateRef = useRef<{
    conversations: Conversation[];
    activeId: string;
  } | null>(null);

  if (initialStateRef.current === null) {
    const conversations = loadInitialConversations();
    initialStateRef.current = {
      conversations,
      activeId: conversations[0]?.id ?? createEmptyConversation().id,
    };
  }

  const [conversations, setConversations] = useState<Conversation[]>(
    initialStateRef.current.conversations
  );
  const [activeConversationId, setActiveConversationId] = useState<string>(
    initialStateRef.current.activeId
  );
  const [modelOptions, setModelOptions] = useState<ModelOptionState>(() =>
    normalizeModelOptions(null)
  );
  const [isConfigOpen, setIsConfigOpen] = useState(false);
  const [isToolConfigOpen, setIsToolConfigOpen] = useState(false);
  const configPanelRef = useRef<HTMLDivElement | null>(null);
  const toolConfigPanelRef = useRef<HTMLDivElement | null>(null);
  const configButtonRef = useRef<HTMLButtonElement | null>(null);
  const toolConfigButtonRef = useRef<HTMLButtonElement | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const [shouldAutoScroll, setShouldAutoScroll] = useState(true);
  const [showHistory, setShowHistory] = useState(() => {
    if (typeof window === "undefined") {
      return true;
    }
    return window.innerWidth >= 1024;
  });

  useEffect(() => {
    let isMounted = true;

    const loadModels = async () => {
      let storedOptions: ModelOptionState | null = null;

      if (typeof window !== "undefined") {
        try {
          const stored = window.localStorage.getItem(STORAGE_MODELS_KEY);
          if (stored) {
            storedOptions = normalizeModelOptions(JSON.parse(stored));
            if (isMounted) {
              setModelOptions(storedOptions);
            }
          }
        } catch (error) {
          console.error("Failed to parse models from storage", error);
        }
      }

      try {
        const apiOptions = await getModels(import.meta.env.VITE_GEMINI_API_KEY);
        if (isMounted) {
          setModelOptions(apiOptions);
        }
      } catch (error) {
        console.error("Failed to fetch models from API", error);
        if (isMounted) {
          setModelOptions(storedOptions ?? normalizeModelOptions(null));
        }
      }
    };

    loadModels();

    return () => {
      isMounted = false;
    };
  }, []);

  const canSend = form.message.trim().length > 0 && !isSending;

  const activeConversation =
    conversations.find(
      (conversation) => conversation.id === activeConversationId
    ) ?? conversations[0];
  const activeMessages = activeConversation?.messages ?? [];
  const activeSettings = activeConversation?.settings ?? createDefaultSettings();
  const hasHistory = conversations.some(
    (conversation) => conversation.messages.length > 0
  );

  const summaryProviderLabel = truncateLabel(
    PROVIDER_LABELS[activeSettings.provider] ?? activeSettings.provider,
    16
  );
  const summaryModelLabel = truncateLabel(
    activeSettings.model.trim() || "Default",
    18
  );
  const toolSummaryLabel = TOOL_MODE_SUMMARY[activeSettings.tool] ?? "Auto";

  const layoutClass = clsx(
    "grid h-full max-h-full min-h-0 flex-1 gap-4 overflow-hidden text-slate-700 dark:text-midnight-100",
    showHistory ? "lg:grid-cols-[280px,minmax(0,1fr)] lg:gap-6" : "lg:grid-cols-1"
  );

  const historyPanelClass = clsx(
    "hidden h-full min-h-0 max-h-full flex-col overflow-hidden rounded-2xl border border-white/60 bg-white/80 p-5 text-slate-700 shadow-md backdrop-blur dark:border-midnight-800 dark:bg-midnight-900/80 dark:text-midnight-100",
    showHistory ? "lg:flex" : "lg:hidden"
  );

  const historyToggleLabel = showHistory ? "Hide history" : "Show history";

  const providerBuckets =
    modelOptions[activeSettings.provider] ?? { chat: [], embedding: [] };
  const currentProviderModels = providerBuckets.chat ?? [];

  const displayModels = useMemo(() => {
    const trimmedSelection = activeSettings.model.trim();
    const normalizedSelection = trimmedSelection.toLowerCase();
    const existsInList = currentProviderModels.some(
      (model) => model.toLowerCase() === normalizedSelection
    );
    if (trimmedSelection && !existsInList) {
      return [trimmedSelection, ...currentProviderModels];
    }
    return currentProviderModels;
  }, [currentProviderModels, activeSettings.model]);

  const uniqueModels = useMemo(() => {
    const seen = new Set<string>();
    const ordered: string[] = [];
    for (const modelName of displayModels) {
      const trimmed = modelName.trim();
      if (!trimmed) continue;
      const key = trimmed.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      ordered.push(trimmed);
    }
    return ordered;
  }, [displayModels]);

  const renderConversationCards = (closeAfterSelect = false) =>
    conversations.map((conversation) => {
      const closeHistoryIfNeeded = () => {
        if (!closeAfterSelect) return;
        if (typeof window !== "undefined" && window.innerWidth < 1024) {
          setShowHistory(false);
        }
      };

      const handleSelect = () => {
        handleSelectConversation(conversation.id);
        closeHistoryIfNeeded();
      };

      return (
        <div
          key={conversation.id}
          role="button"
          tabIndex={0}
          onClick={handleSelect}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              handleSelect();
            }
          }}
          className={clsx(
            "w-full rounded-xl border px-3 py-2 text-left transition hover:shadow-sm dark:border-midnight-700",
            conversation.id === activeConversationId
              ? "border-brand-400 bg-brand-50/80 text-brand-700 dark:border-brand-400/70 dark:bg-brand-500/10 dark:text-brand-100"
              : "border-slate-100 bg-white/80 text-slate-600 hover:border-brand-200 dark:bg-midnight-900/60 dark:text-midnight-200 dark:hover:border-brand-400/60"
          )}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-sm font-medium">
              {conversation.title || "New chat"}
            </p>
            <button
              type="button"
              disabled={isSending}
              onClick={(event) => {
                event.stopPropagation();
                if (isSending) return;
                if (
                  typeof window !== "undefined" &&
                  !window.confirm("Delete this conversation? This cannot be undone.")
                ) {
                  return;
                }
                handleDeleteConversation(conversation.id);
                closeHistoryIfNeeded();
              }}
              className={clsx(
                "rounded-full px-2 py-1 text-xs text-slate-400 transition hover:bg-red-50 hover:text-red-600 dark:text-midnight-300 dark:hover:bg-red-500/10 dark:hover:text-red-300",
                isSending &&
                  "cursor-not-allowed opacity-50 hover:bg-transparent hover:text-slate-400 dark:hover:text-slate-500"
              )}
              aria-label="Delete conversation"
            >
              Delete
            </button>
          </div>
          <p className="mt-1 overflow-hidden text-ellipsis whitespace-nowrap text-xs text-slate-500 dark:text-midnight-200">
            {getPreview(conversation)}
          </p>
        </div>
      );
    });

  const handleProviderChange = (provider: LlmProviderOption) => {
    if (provider === activeSettings.provider) return;
    const buckets = modelOptions[provider] ?? { chat: [], embedding: [] };
    const nextModels = buckets.chat ?? [];

    const normalizedCurrentModel = activeSettings.model.trim().toLowerCase();
    const fallbackModel = nextModels[0] ?? "";
    const carryOverModel =
      normalizedCurrentModel &&
      nextModels.some((model) => model.toLowerCase() === normalizedCurrentModel)
        ? activeSettings.model.trim()
        : fallbackModel;

    updateActiveSettings({
      provider,
      model: carryOverModel,
    });
  };

  const handleModelSelect = (modelName: string) => {
    const trimmed = modelName.trim();
    updateActiveSettings({ model: trimmed });
  };

  const updateActiveSettings = (updates: Partial<ConversationSettings>) => {
    const conversationId = activeConversation?.id;
    if (!conversationId) return;
    const timestamp = Date.now();
    setConversations((prev) =>
      prev.map((conversation) =>
        conversation.id === conversationId
          ? {
              ...conversation,
              settings: {
                ...conversation.settings,
                ...updates,
              },
              updatedAt: timestamp,
            }
          : conversation
      )
    );
  };

  const createAndActivateConversation = () => {
    const fresh = createEmptyConversation();
    setConversations((prev) => [fresh, ...prev]);
    setActiveConversationId(fresh.id);
    return fresh.id;
  };

  useEffect(() => {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
  }, [conversations]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(STORAGE_MODELS_KEY, JSON.stringify(modelOptions));
  }, [modelOptions]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const handleResize = () => {
      if (window.innerWidth < 1024) {
        setShowHistory(false);
      }
    };
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    if (!isConfigOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      const panel = configPanelRef.current;
      const button = configButtonRef.current;
      const target = event.target as Node | null;
      if (!panel || !target) return;
      if (panel.contains(target)) return;
      if (button && button.contains(target)) return;
      setIsConfigOpen(false);
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsConfigOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isConfigOpen]);

  useEffect(() => {
    if (!isToolConfigOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      const panel = toolConfigPanelRef.current;
      const button = toolConfigButtonRef.current;
      const target = event.target as Node | null;
      if (!panel || !target) return;
      if (panel.contains(target)) return;
      if (button && button.contains(target)) return;
      setIsToolConfigOpen(false);
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsToolConfigOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isToolConfigOpen]);

  useEffect(() => {
    if (!isConfigOpen) {
    }
  }, [isConfigOpen]);

  useEffect(() => {
    if (shouldAutoScroll) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [activeMessages, activeConversationId, shouldAutoScroll]);

  useEffect(() => {
    if (
      conversations.length > 0 &&
      !conversations.some(
        (conversation) => conversation.id === activeConversationId
      )
    ) {
      setActiveConversationId(conversations[0].id);
    }
  }, [conversations, activeConversationId]);

  useEffect(() => {
    setShouldAutoScroll(true);
  }, [activeConversationId]);

  useEffect(() => {
    setIsConfigOpen(false);
  }, [activeConversationId]);

  const handleSelectConversation = (conversationId: string) => {
    setActiveConversationId(conversationId);
  };

  const handleNewChat = () => {
    createAndActivateConversation();
  };

  const handleDeleteConversation = (conversationId: string) => {
    if (conversations.length <= 1) {
      const fresh = createEmptyConversation();
      setConversations([fresh]);
      setActiveConversationId(fresh.id);
      return;
    }
    setConversations((prev) => {
      const filtered = prev.filter(
        (conversation) => conversation.id !== conversationId
      );
      if (filtered.length === 0) {
        const fresh = createEmptyConversation();
        setActiveConversationId(fresh.id);
        return [fresh];
      }
      if (conversationId === activeConversationId) {
        setActiveConversationId(filtered[0].id);
      }
      return filtered.sort((a, b) => b.updatedAt - a.updatedAt);
    });
  };

  const handleClearHistory = () => {
    if (
      typeof window !== "undefined" &&
      !window.confirm("Clear chat history? This cannot be undone.")
    ) {
      return;
    }
    const fresh = createEmptyConversation();
    setConversations([fresh]);
    setActiveConversationId(fresh.id);
  };

  const appendMessage = (
    conversationId: string,
    message: ChatMessageType,
    userContentForTitle?: string
  ) => {
    let shouldActivate = false;
    setConversations((prev) => {
      let base = prev;
      if (!prev.some((conversation) => conversation.id === conversationId)) {
        const freshConversation: Conversation = {
          ...createEmptyConversation(),
          id: conversationId,
          createdAt: message.createdAt,
          updatedAt: message.createdAt,
          messages: [],
        };
        base = [freshConversation, ...prev];
        shouldActivate = true;
      }

      const updated = base.map((conversation) => {
        if (conversation.id !== conversationId) return conversation;
        const updatedMessages = [...conversation.messages, message];
        const shouldUpdateTitle =
          message.role === "user" &&
          (conversation.title === "New chat" || !conversation.title);
        const nextTitle = shouldUpdateTitle
          ? deriveTitle(userContentForTitle ?? message.content)
          : conversation.title;
        return {
          ...conversation,
          messages: updatedMessages,
          title: nextTitle,
          updatedAt: Date.now(),
        };
      });
      return updated.sort((a, b) => b.updatedAt - a.updatedAt);
    });
    if (shouldActivate) {
      setActiveConversationId(conversationId);
    }
  };

  const handleMessagesScroll: UIEventHandler<HTMLDivElement> = (event) => {
    const target = event.currentTarget;
    const threshold = 64;
    const distanceFromBottom =
      target.scrollHeight - target.scrollTop - target.clientHeight;
    const atBottom = distanceFromBottom <= threshold;
    setShouldAutoScroll(atBottom);
  };

  const scrollToBottom = () => {
    const container = messagesContainerRef.current;
    if (container) {
      container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
    } else {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    setShouldAutoScroll(true);
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!canSend) return;
    const content = form.message.trim();
    const historyPayload = (activeConversation?.messages ?? []).map(
      (message) => ({
        role: message.role,
        content: message.content,
      })
    );
    let conversationId = activeConversation?.id;
    if (!conversationId) {
      conversationId = createAndActivateConversation();
    }
    const userMessage: ChatMessageType = {
      id: uuid(),
      role: "user",
      content,
      createdAt: Date.now(),
    };
    appendMessage(conversationId, userMessage, content);
    setForm(initialFormState);
    setIsConfigOpen(false);
    setIsSending(true);
    try {
      const response = await sendAssistantChat({
        message: content,
        history: historyPayload,
        llm_provider: activeSettings.provider,
        llm_model: activeSettings.model,
        tool: activeSettings.tool,
      });

      let messageContent = response.answer;
      if (response.flashcards.length > 0 && !response.answer) {
        const count = response.flashcards.length;
        const plural = count > 1 ? "s" : "";
        messageContent = `I've created ${count} flashcard${plural} for you.`;
      }

      const assistantMessage: ChatMessageType = {
        id: uuid(),
        role: "assistant",
        content: messageContent,
        citations: response.citations,
        usedTools: response.usedTools,
        flashcards: response.flashcards,
        createdAt: Date.now(),
      };
      appendMessage(conversationId, assistantMessage);
      if (response.flashcards.length > 0) {
        const count = response.flashcards.length;
        const plural = count > 1 ? "s" : "";
        toast.success(
          `🎉 Successfully created ${count} flashcard${plural}! Check the message above for details.`,
          { duration: 5000 }
        );
      }
    } catch (error: any) {
      toast.error(error?.message ?? "Assistant failed to respond");
      const errorMessage: ChatMessageType = {
        id: uuid(),
        role: "assistant",
        content:
          "I encountered an error while trying to respond. Please try again.",
        createdAt: Date.now(),
      };
      appendMessage(conversationId, errorMessage);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-2rem)] min-h-0 w-full max-w-6xl flex-1 px-2 lg:h-[calc(100vh-4rem)] lg:px-0">
      <div className={layoutClass}>
        <aside className={historyPanelClass}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-700 dark:text-midnight-100">
                Conversations
              </h3>
              <p className="text-xs text-slate-500 dark:text-midnight-200">
                Stored locally on this device
              </p>
            </div>
            <Button
              variant="secondary"
              className="px-2 py-1 text-xs"
              onClick={handleNewChat}
              disabled={isSending}
            >
              New
            </Button>
          </div>
          <div className="mt-4 flex-1 overflow-y-auto pr-1">
            <div className="space-y-2">{renderConversationCards()}</div>
          </div>
          <Button
            variant="outline"
            className="mt-4 w-full text-xs"
            onClick={handleClearHistory}
            disabled={isSending || !hasHistory}
          >
            Clear history
          </Button>
        </aside>

        <div className="flex h-full max-h-full min-h-0 flex-col gap-6 overflow-hidden rounded-2xl border border-white/60 bg-white/90 p-6 shadow-md backdrop-blur dark:border-midnight-800 dark:bg-midnight-900/80">
        <header className="rounded-2xl bg-gradient-to-r from-brand-50 via-white to-white p-5 shadow-sm dark:from-slate-900 dark:via-slate-950 dark:to-slate-900">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <h2 className="text-2xl font-semibold text-slate-900 dark:text-midnight-50">
                Study Assistant
              </h2>
              <p className="mt-1 text-sm text-slate-600 dark:text-midnight-200">
                Chat naturally - I&apos;ll search your documents or craft flashcards only when it helps.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 lg:justify-end">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-600 dark:text-midnight-200">
                <span className="inline-flex items-center gap-1 rounded-full bg-brand-100 px-3 py-1 text-brand-700 shadow-inner dark:bg-brand-500/20 dark:text-brand-100">
                  Doc Search
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-emerald-700 shadow-inner dark:bg-emerald-500/20 dark:text-emerald-200">
                  Flashcards
                </span>
              </div>
              <Button
                variant="outline"
                className="text-xs"
                onClick={() => setShowHistory((prev) => !prev)}
                aria-pressed={showHistory}
              >
                {historyToggleLabel}
              </Button>
              {!showHistory && (
                <Button
                  variant="secondary"
                  className="text-xs"
                  onClick={handleNewChat}
                  disabled={isSending}
                >
                  New Chat
                </Button>
              )}
            </div>
          </div>
          <p className="mt-3 text-xs text-slate-500 dark:text-midnight-200">
            Try prompts like{" "}
            <span className="font-medium text-slate-700 dark:text-midnight-100">
              "Summarize chapter 3 from my uploads"
            </span>{" "}
            or{" "}
            <span className="font-medium text-slate-700 dark:text-midnight-100">
              "Create five flashcards about the endocrine system"
            </span>
            .
          </p>
        </header>

        <div className="flex min-h-0 max-h-full flex-1 flex-col gap-4 overflow-hidden">
          <div className="relative flex-1 overflow-hidden">
            <div
              ref={messagesContainerRef}
              onScroll={handleMessagesScroll}
              className="flex h-full min-h-0 max-h-full flex-col space-y-4 overflow-y-auto rounded-2xl bg-slate-50/90 p-5 shadow-inner dark:bg-midnight-800/60"
            >
              {activeMessages.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 bg-white/70 p-6 text-sm text-slate-500 dark:border-midnight-700 dark:bg-midnight-900/60 dark:text-midnight-200">
                  Start by saying hello or ask for flashcards on a topic.
                </div>
              ) : (
                activeMessages.map((message) => (
                  <ChatMessage key={message.id} message={message} />
                ))
              )}
              <div ref={messagesEndRef} />
            </div>
            {!shouldAutoScroll && (
              <button
                type="button"
                onClick={scrollToBottom}
                className="absolute bottom-4 right-4 inline-flex items-center gap-2 rounded-full bg-brand-600 px-3 py-2 text-xs font-medium text-white shadow-lg hover:bg-brand-700 dark:bg-brand-500 dark:hover:bg-brand-600"
              >
                Jump to latest
              </button>
            )}
          </div>
          <form
            onSubmit={handleSubmit}
            className="flex-shrink-0 rounded-2xl border border-slate-200 bg-white/90 p-4 shadow-sm dark:border-midnight-700 dark:bg-midnight-900/70"
          >
            <textarea
              className="w-full resize-none rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm shadow-inner focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-400"
              rows={3}
              placeholder="Ask for help, insights, or new flashcards..."
              value={form.message}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, message: event.target.value }))
              }
            />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="text-xs text-slate-400 dark:text-midnight-300">
                  Shift + Enter for a new line
                </span>
                <div className="relative flex items-center gap-3">
                  <button
                    ref={configButtonRef}
                    type="button"
                    onClick={() => setIsConfigOpen((prev) => !prev)}
                    className={clsx(
                      "flex min-w-[9rem] items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors",
                      isConfigOpen
                        ? "border-brand-500 bg-brand-50 text-brand-700 dark:border-brand-400 dark:bg-brand-500/20 dark:text-brand-100"
                        : "border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:text-brand-600 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-200 dark:hover:border-brand-500 dark:hover:text-brand-200"
                    )}
                    aria-haspopup="dialog"
                    aria-expanded={isConfigOpen}
                  >
                    <div className="flex flex-col items-start gap-0.5 leading-tight">
                      <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400 dark:text-midnight-300">
                        Model
                      </span>
                      <span className="text-xs font-semibold text-slate-600 dark:text-midnight-100">
                        {summaryProviderLabel} | {summaryModelLabel}
                      </span>
                    </div>
                    <span
                      aria-hidden="true"
                      className="text-xs text-slate-400 dark:text-midnight-300"
                    >
                      {isConfigOpen ? "^" : "v"}
                    </span>
                  </button>
                  <button
                    ref={toolConfigButtonRef}
                    type="button"
                    onClick={() => setIsToolConfigOpen((prev) => !prev)}
                    className={clsx(
                      "flex min-w-[9rem] items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors",
                      isToolConfigOpen
                        ? "border-brand-500 bg-brand-50 text-brand-700 dark:border-brand-400 dark:bg-brand-500/20 dark:text-brand-100"
                        : "border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:text-brand-600 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-200 dark:hover:border-brand-500 dark:hover:text-brand-200"
                    )}
                    aria-haspopup="dialog"
                    aria-expanded={isToolConfigOpen}
                  >
                    <div className="flex flex-col items-start leading-tight">
                      <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400 dark:text-midnight-300">
                        Tool Behavior
                      </span>
                      <span className="text-xs font-semibold text-slate-600 dark:text-midnight-100">
                        {toolSummaryLabel}
                      </span>
                    </div>
                    <span
                      aria-hidden="true"
                      className="text-xs text-slate-400 dark:text-midnight-300"
                    >
                      {isToolConfigOpen ? "^" : "v"}
                    </span>
                  </button>
                                    {isConfigOpen && (
                                      <div
                                        ref={configPanelRef}
                                        className="absolute bottom-[calc(100%+0.75rem)] right-0 z-30 w-96 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-xl dark:border-midnight-700 dark:bg-midnight-900/80"
                                      >
                                        <div className="flex items-center justify-between">
                                          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-midnight-200">
                                            Model settings
                                          </p>
                                          <button
                                            type="button"
                                            onClick={() => setIsConfigOpen(false)}
                                            className="rounded-full px-2 py-1 text-[11px] font-medium text-slate-400 hover:text-slate-600 dark:text-midnight-300 dark:hover:text-slate-300"
                                          >
                                            Close
                                          </button>
                                        </div>
                  
                                        <div className="mt-3 space-y-4">
                                          <section className="space-y-3">
                                            <div>
                                              <label className="text-[11px] font-medium text-slate-500 dark:text-midnight-200">
                                                Provider
                                                <select
                                                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 shadow-inner focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-50 dark:focus:border-brand-400"
                                                  value={activeSettings.provider}
                                                  onChange={(event) =>
                                                    handleProviderChange(event.target.value as LlmProviderOption)
                                                  }
                                                >
                                                  {PROVIDER_OPTIONS.map((provider) => (
                                                    <option key={provider} value={provider}>
                                                      {PROVIDER_LABELS[provider]}
                                                    </option>
                                                  ))}
                                                </select>
                                              </label>
                                            </div>
                  
                                            <div>
                                              <label className="text-[11px] font-medium text-slate-500 dark:text-midnight-200">
                                                Model
                                                <select
                                                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 shadow-inner focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-50 dark:focus:border-brand-400"
                                                  value={activeSettings.model.trim()}
                                                  onChange={(event) => handleModelSelect(event.target.value)}
                                                >
                                                  <option value="">Use backend default</option>
                                                  {uniqueModels.map((modelName) => (
                                                    <option key={modelName} value={modelName}>
                                                      {modelName}
                                                    </option>
                                                  ))}
                                                </select>
                                              </label>
                                              <p className="mt-2 text-[11px] text-slate-400 dark:text-midnight-300">
                                                Saved for {PROVIDER_LABELS[activeSettings.provider]}.
                                              </p>
                                            </div>

                                          </section>
                                        </div>
                                      </div>
                                    )}
                                    {isToolConfigOpen && (
                                      <div
                                        ref={toolConfigPanelRef}
                                        className="absolute bottom-[calc(100%+0.75rem)] right-0 z-30 w-96 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-xl dark:border-midnight-700 dark:bg-midnight-900/80"
                                      >
                                        <div className="flex items-center justify-between">
                                          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-midnight-200">
                                            Tool behavior settings
                                          </p>
                                          <button
                                            type="button"
                                            onClick={() => setIsToolConfigOpen(false)}
                                            className="rounded-full px-2 py-1 text-[11px] font-medium text-slate-400 hover:text-slate-600 dark:text-midnight-300 dark:hover:text-slate-300"
                                          >
                                            Close
                                          </button>
                                        </div>
                  
                                        <div className="mt-3 space-y-4">
                                          <section>
                                            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500 dark:text-midnight-200">
                                              Tool behavior
                                            </p>
                                            <div className="mt-2 grid gap-2 sm:grid-cols-2">
                                              {TOOL_MODE_OPTIONS.map((option) => {
                                                const isActive = activeSettings.tool === option.value;
                                                return (
                                                  <button
                                                    key={option.value}
                                                    type="button"
                                                    onClick={() => updateActiveSettings({ tool: option.value })}
                                                    className={clsx(
                                                      "w-full rounded-lg border px-3 py-2 text-left transition-colors",
                                                      isActive
                                                        ? "border-brand-500 bg-brand-50 text-brand-700 shadow-sm dark:border-brand-400 dark:bg-brand-500/20 dark:text-brand-100"
                                                        : "border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:bg-brand-50/50 dark:border-midnight-600 dark:bg-midnight-900/80 dark:text-midnight-200 dark:hover:border-brand-400 dark:hover:bg-brand-500/10"
                                                    )}
                                                  >
                                                    <span className="block text-sm font-medium">{option.label}</span>
                                                    <span className="block text-[11px] text-slate-500 dark:text-midnight-200">
                                                      {option.description}
                                                    </span>
                                                  </button>
                                                );
                                              })}
                                            </div>
                                          </section>
                                        </div>
                                      </div>
                                    )}
                </div>
              </div>
              <Button type="submit" disabled={!canSend} loading={isSending}>
                Send
              </Button>
            </div>
          </form>
        </div>
      </div>
      </div>
      {showHistory && (
        <div
          className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/60 px-4 py-8 lg:hidden"
          role="dialog"
          aria-modal="true"
        >
        <div className="flex max-h-full w-full max-w-sm flex-col overflow-hidden rounded-2xl border border-white/60 bg-white/95 p-5 text-slate-700 shadow-xl dark:border-midnight-800 dark:bg-midnight-900/95 dark:text-midnight-100">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-700 dark:text-midnight-100">
                  Conversations
                </h3>
                <p className="text-xs text-slate-500 dark:text-midnight-200">
                  Stored locally on this device
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  className="px-2 py-1 text-xs"
                  onClick={() => {
                    handleNewChat();
                    setShowHistory(false);
                  }}
                  disabled={isSending}
                >
                  New
                </Button>
                <Button
                  variant="outline"
                  className="px-2 py-1 text-xs"
                  onClick={() => setShowHistory(false)}
                >
                  Close
                </Button>
              </div>
            </div>
            <div className="mt-4 flex-1 overflow-y-auto">
              <div className="space-y-2">{renderConversationCards(true)}</div>
            </div>
            <Button
              variant="outline"
              className="mt-4 w-full text-xs"
              onClick={handleClearHistory}
              disabled={isSending || !hasHistory}
            >
              Clear history
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};

