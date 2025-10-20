import clsx from "clsx";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage as ChatMessageType } from "../types";
import { CitationList } from "./CitationList";

interface Props {
  message: ChatMessageType;
}

const TOOL_LABELS: Record<string, { label: string; emoji: string }> = {
  rag_search: { label: "Doc Search", emoji: "🔎" },
  flashcard_designer: { label: "Flashcard Designer", emoji: "🗂️" },
};

const formatToolLabel = (name: string): { label: string; emoji: string } => {
  const entry = TOOL_LABELS[name];
  if (entry) return entry;
  const friendly = name
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase())
    .trim();
  return { label: friendly || "Tool", emoji: "🛠️" };
};

export const ChatMessage = ({ message }: Props) => {
  const isAssistant = message.role === "assistant";
  const toolBadges = isAssistant ? message.usedTools ?? [] : [];
  const flashcards = isAssistant ? message.flashcards ?? [] : [];
  const hasFlashcards = flashcards.length > 0;

  return (
    <div
      className={clsx(
        "flex w-full gap-3",
        isAssistant ? "justify-start" : "justify-end"
      )}
    >
      <div
        className={clsx(
          "max-w-3xl rounded-2xl px-4 py-3 shadow-sm",
          isAssistant &&
            !hasFlashcards &&
            "border border-slate-200 bg-white text-slate-800 dark:border-midnight-700 dark:bg-midnight-900/80 dark:text-midnight-50",
          isAssistant &&
            hasFlashcards &&
            "border-2 border-green-300 bg-green-50 text-slate-800 dark:border-green-500/60 dark:bg-green-900/30 dark:text-green-100",
          !isAssistant && "bg-brand-600 text-white dark:bg-brand-500"
        )}
      >
        {isAssistant && toolBadges.length > 0 && (
          <div className="mb-2 flex flex-wrap gap-2 text-xs">
            {toolBadges.map((tool, index) => {
              const { label, emoji } = formatToolLabel(
                tool.name ?? `Tool ${index + 1}`
              );
              return (
                <span
                  key={`${message.id}-tool-${index}`}
                  className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-1 font-medium text-slate-600 dark:bg-midnight-800/60 dark:text-midnight-100"
                >
                  <span>{emoji}</span>
                  {label}
                </span>
              );
            })}
          </div>
        )}

        <div className="prose prose-sm max-w-none dark:prose-invert">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {message.content}
          </ReactMarkdown>
        </div>

        {isAssistant && message.citations && message.citations.length > 0 && (
          <CitationList citations={message.citations} />
        )}

        {isAssistant && flashcards.length > 0 && (
          <div className="mt-4 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-midnight-200">
              Flashcards
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              {flashcards.map((card, index) => (
                <div
                  key={`${message.id}-flashcard-${index}`}
                  className="rounded-xl border border-slate-200 bg-white/80 p-3 shadow-inner dark:border-midnight-700 dark:bg-midnight-900/60"
                >
                  <p className="text-xs font-medium uppercase text-slate-500 dark:text-midnight-200">
                    Front
                  </p>
                  <p className="text-sm font-semibold text-slate-800 dark:text-midnight-50">
                    {card.front}
                  </p>
                  <p className="mt-2 text-xs font-medium uppercase text-slate-500 dark:text-midnight-200">
                    Back
                  </p>
                  <p className="text-sm text-slate-700 dark:text-midnight-100">{card.back}</p>
                  {card.tags && card.tags.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {card.tags.map((tag, tagIndex) => (
                        <span
                          key={`${message.id}-flashcard-${index}-tag-${tagIndex}`}
                          className="rounded-full bg-brand-50 px-2 py-1 text-xs text-brand-700 dark:bg-brand-400/20 dark:text-brand-50"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
