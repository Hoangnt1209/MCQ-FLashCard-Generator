import { Link } from "react-router-dom";
import type { Deck } from "../types";
import { formatDateTime } from "../utils/format";
import { Button } from "./Button";

interface Props {
  decks: Deck[];
  onCreate: () => void;
  onDelete: (deck: Deck) => void;
}

export const DeckList = ({ decks, onCreate, onDelete }: Props) => (
  <div className="space-y-4">
    <div className="flex items-center justify-between gap-3">
      <h2 className="text-lg font-semibold text-slate-800 dark:text-midnight-50">Decks</h2>
      <Button onClick={onCreate}>New Deck</Button>
    </div>
    {decks.length === 0 ? (
      <p className="rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500 dark:border-midnight-700 dark:bg-midnight-900/60 dark:text-midnight-200">
        No decks yet. Create one to start organizing flashcards.
      </p>
    ) : (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {decks.map((deck) => (
          <div
            key={deck.id}
            className="flex flex-col rounded-lg border border-slate-200 bg-white p-4 shadow-sm transition-colors dark:border-midnight-700 dark:bg-midnight-900/70 dark:text-midnight-100"
          >
            <h3 className="text-base font-semibold text-slate-800 dark:text-midnight-50">{deck.name}</h3>
            <p className="mt-1 text-xs text-slate-500 dark:text-midnight-200">Updated {formatDateTime(deck.updatedAt)}</p>
            <div className="mt-4 flex flex-1 flex-col gap-2">
              <Link
                to={`/decks/${deck.id}`}
                className="inline-flex items-center justify-center rounded-md border border-brand-100 bg-brand-50 px-3 py-2 text-sm font-medium text-brand-700 transition hover:bg-brand-100 dark:border-brand-200/30 dark:bg-midnight-800/60 dark:text-midnight-50 dark:hover:bg-midnight-800"
              >
                Manage cards
              </Link>
              <Link
                to={`/study?deckId=${deck.id}`}
                className="inline-flex items-center justify-center rounded-md border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:border-midnight-700 dark:bg-midnight-900/40 dark:text-midnight-50 dark:hover:bg-midnight-800"
              >
                Study deck
              </Link>
              <Button variant="outline" onClick={() => onDelete(deck)}>
                Delete
              </Button>
            </div>
          </div>
        ))}
      </div>
    )}
  </div>
);
