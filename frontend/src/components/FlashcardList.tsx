import type { Flashcard } from "../types";
import { Button } from "./Button";

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

interface Props {
  cards: Flashcard[];
  onEdit: (card: Flashcard) => void;
  onDelete: (card: Flashcard) => void;
  highlight?: string;
}

export const FlashcardList = ({ cards, onEdit, onDelete, highlight }: Props) => {
  if (!cards.length) {
    return <p className="text-sm text-slate-500 dark:text-midnight-200">No flashcards yet. Add some to this deck.</p>;
  }

  const highlightRegex = highlight ? new RegExp(`(${escapeRegExp(highlight)})`, "ig") : null;

  const highlightText = (text: string) => {
    if (!highlightRegex) return text;
    const segments = text.split(highlightRegex);
    return segments.map((segment, index) =>
      index % 2 === 1 ? (
        <mark key={`${segment}-${index}`} className="rounded bg-yellow-200 px-1">
          {segment}
        </mark>
      ) : (
        <span key={`${segment}-${index}`}>{segment}</span>
      ),
    );
  };

  return (
    <ul className="space-y-3">
      {cards.map((card) => (
        <li
          key={card.id}
          className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm transition-colors dark:border-midnight-700 dark:bg-midnight-900/65 dark:text-midnight-100"
        >
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 space-y-2">
              <p className="text-sm font-semibold text-slate-800 dark:text-midnight-50">{highlightText(card.front)}</p>
              <p className="text-sm text-slate-600 dark:text-midnight-100">{highlightText(card.back)}</p>
              {card.tags.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {card.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] text-brand-700 dark:bg-brand-400/20 dark:text-brand-100"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </div>
            <div className="flex flex-col gap-2">
              <Button variant="secondary" onClick={() => onEdit(card)}>
                Edit
              </Button>
              <Button variant="outline" onClick={() => onDelete(card)}>
                Delete
              </Button>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
};
