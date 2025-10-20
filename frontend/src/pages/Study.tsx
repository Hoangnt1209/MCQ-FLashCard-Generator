import { useEffect, useState } from "react";
import type { ChangeEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { listDecks, listFlashcards } from "../api/flashcards";
import { Button } from "../components/Button";
import { StudyCard } from "../components/StudyCard";
import type { StudyCardContent } from "../components/StudyCard";

const shuffle = <T,>(items: T[]) => {
  const array = [...items];
  for (let i = array.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [array[i], array[j]] = [array[j], array[i]];
  }
  return array;
};

const STUDY_PAGE_SIZE = 100;

export const StudyPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedDeckId = searchParams.get("deckId") ?? undefined;
  const decksQuery = useQuery({ queryKey: ["decks"], queryFn: listDecks });
  const [allCards, setAllCards] = useState<StudyCardContent[]>([]);
  const [queue, setQueue] = useState<StudyCardContent[]>([]);
  const [current, setCurrent] = useState<StudyCardContent | null>(null);
  const [position, setPosition] = useState(1);
  const [total, setTotal] = useState(0);
  const [sessionComplete, setSessionComplete] = useState(false);
  const [phase, setPhase] = useState<"study" | "review">("study");
  const [difficultIds, setDifficultIds] = useState<string[]>([]);

  const loadCards = async (deckId: string) => {
    try {
      let page = 1;
      const collected: StudyCardContent[] = [];
      while (true) {
        const response = await listFlashcards(deckId, page, STUDY_PAGE_SIZE);
        const items = response.items.map<StudyCardContent>((card) => ({
          id: card.id,
          front: card.front,
          back: card.back,
          tags: Array.isArray(card.tags) ? card.tags : [],
        }));
        collected.push(...items);
        if (items.length < STUDY_PAGE_SIZE) {
          break;
        }
        page += 1;
      }

      if (collected.length === 0) {
        toast("No flashcards in this deck yet.", { icon: "!" });
        setAllCards([]);
        setQueue([]);
        setCurrent(null);
        setPosition(0);
        setTotal(0);
        setSessionComplete(false);
        setPhase("study");
        setDifficultIds([]);
        return;
      }

      const shuffled = shuffle(collected);
      const [first, ...rest] = shuffled;
      setAllCards(collected);
      setQueue(rest);
      setCurrent(first ?? null);
      setTotal(collected.length);
      setPosition(first ? 1 : 0);
      setSessionComplete(!first);
      setPhase("study");
      setDifficultIds([]);
    } catch (error: any) {
      toast.error(error?.message ?? "Failed to load flashcards for study.");
      setAllCards([]);
      setQueue([]);
      setCurrent(null);
      setPosition(0);
      setTotal(0);
      setSessionComplete(false);
      setPhase("study");
      setDifficultIds([]);
    }
  };

  useEffect(() => {
    if (selectedDeckId) {
      loadCards(selectedDeckId);
    } else {
      setAllCards([]);
      setQueue([]);
      setCurrent(null);
      setPosition(0);
      setTotal(0);
      setSessionComplete(false);
      setPhase("study");
      setDifficultIds([]);
    }
  }, [selectedDeckId]);

  const decks = decksQuery.data ?? [];
  const reviewCards = difficultIds
    .map((id) => allCards.find((card) => card.id === id))
    .filter((card): card is StudyCardContent => Boolean(card));
  const hasDifficultCards = reviewCards.length > 0;
  const masteredCount = Math.max(total - reviewCards.length, 0);
  const roundLabel = phase === "review" ? "Review round" : "Study session";
  const studiedLabel = phase === "review" ? "Cards in review" : "Cards studied";

  const handleDeckChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const value = event.target.value;
    setSearchParams(value ? { deckId: value } : {});
  };

  const handleAnswer = (isKnown: boolean) => {
    if (!current) return;

    const nextQueue = [...queue];

    if (!isKnown) {
      setDifficultIds((prev) => (prev.includes(current.id) ? prev : [...prev, current.id]));
    } else if (phase === "review") {
      setDifficultIds((prev) => prev.filter((id) => id !== current.id));
    }

    const nextCard = nextQueue.shift() ?? null;
    setQueue(nextQueue);
    setCurrent(nextCard);

    if (!nextCard) {
      setSessionComplete(true);
      setPosition(total > 0 ? total : 0);
    } else {
      setSessionComplete(false);
      setPosition((prev) => prev + 1);
    }
  };

  const startReview = () => {
    if (!hasDifficultCards) {
      toast("You're all caught up! No cards to review.", { icon: "!" });
      return;
    }
    const reviewSet = shuffle(reviewCards);
    const [first, ...rest] = reviewSet;
    setQueue(rest);
    setCurrent(first ?? null);
    setTotal(reviewSet.length);
    setPosition(first ? 1 : 0);
    setSessionComplete(!first);
    setPhase("review");
  };

  const handleRestart = () => {
    if (selectedDeckId) {
      loadCards(selectedDeckId);
    }
  };

  const displayTotal = total || 1;
  const displayCurrent =
    total > 0 ? (((Math.max(position, 1) - 1) % total) + 1) : 0;
  const progress = { current: displayCurrent, total: displayTotal };

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 text-slate-700 dark:text-midnight-100">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold text-slate-900 dark:text-midnight-50">Study</h2>
          <p className="text-sm text-slate-600 dark:text-midnight-200">
            Flip through flashcards and track what you know.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded border border-slate-200 bg-white px-3 py-2 transition-colors dark:border-midnight-600 dark:bg-midnight-900/60">
          <select
            value={selectedDeckId ?? ""}
            onChange={handleDeckChange}
            className="rounded-md border border-slate-300 px-3 py-2 text-sm transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:focus:border-brand-300"
          >
            <option value="">Select a deck</option>
            {decks.map((deck) => (
              <option key={deck.id} value={deck.id}>
                {deck.name}
              </option>
            ))}
          </select>
          <Button variant="outline" onClick={() => selectedDeckId && loadCards(selectedDeckId)}>
            Restart
          </Button>
        </div>
      </div>

      {selectedDeckId ? (
        sessionComplete ? (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-6 text-emerald-700 transition-colors dark:border-emerald-400/40 dark:bg-emerald-500/15 dark:text-emerald-100">
            <h3 className="text-lg font-semibold text-emerald-800 dark:text-emerald-100">
              {phase === "review" ? "Review round complete" : "Session complete"}
            </h3>
            <p className="mt-2 text-sm text-emerald-800 dark:text-emerald-100">
              {phase === "review"
                ? hasDifficultCards
                  ? "Some cards still need attention. Keep practicing the tricky ones below."
                  : "Fantastic! You cleared every card in your review set."
                : hasDifficultCards
                ? "Great work! You finished the deck. Here are the cards that were challenging this round."
                : "Great work! You mastered every card in this deck."}
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-3 text-sm text-emerald-900 dark:text-emerald-100">
              <div className="rounded-md bg-emerald-100 px-3 py-2 text-center shadow-sm dark:bg-emerald-500/20">
                <p className="text-xs font-semibold uppercase text-emerald-600 dark:text-emerald-200">{roundLabel}</p>
                <p className="mt-1 text-xl font-bold text-emerald-900 dark:text-emerald-100">{total}</p>
                <p className="text-xs text-emerald-700 dark:text-emerald-200">{studiedLabel}</p>
              </div>
              <div className="rounded-md bg-emerald-100 px-3 py-2 text-center shadow-sm dark:bg-emerald-500/20">
                <p className="text-xs font-semibold uppercase text-emerald-600 dark:text-emerald-200">Mastered</p>
                <p className="mt-1 text-xl font-bold text-emerald-900 dark:text-emerald-100">{masteredCount}</p>
              </div>
              <div className="rounded-md bg-emerald-100 px-3 py-2 text-center shadow-sm dark:bg-emerald-500/20">
                <p className="text-xs font-semibold uppercase text-emerald-600 dark:text-emerald-200">Needs review</p>
                <p className="mt-1 text-xl font-bold text-emerald-900 dark:text-emerald-100">{reviewCards.length}</p>
              </div>
            </div>
            {hasDifficultCards && (
              <div className="mt-4 rounded-lg border border-emerald-300 bg-white p-4 text-left text-sm text-emerald-900 transition-colors dark:border-emerald-400/30 dark:bg-midnight-900/70 dark:text-emerald-100">
                <p className="font-medium">
                  Cards to review ({reviewCards.length}):
                </p>
                <ul className="mt-3 space-y-2">
                  {reviewCards.slice(0, 8).map((card) => (
                    <li key={card.id} className="rounded-md border border-emerald-200 bg-emerald-50 p-2 transition-colors dark:border-emerald-400/30 dark:bg-emerald-500/15">
                      <p className="font-semibold text-emerald-800 dark:text-emerald-100">Q: {card.front}</p>
                      <p className="mt-1 text-emerald-700 dark:text-emerald-200">A: {card.back}</p>
                    </li>
                  ))}
                  {reviewCards.length > 8 && (
                    <li className="text-xs text-emerald-600 dark:text-emerald-200">
                      + {reviewCards.length - 8} more cards awaiting review.
                    </li>
                  )}
                </ul>
              </div>
            )}
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              {hasDifficultCards && (
                <Button onClick={startReview}>Review missed cards</Button>
              )}
              <Button variant="outline" onClick={handleRestart}>
                Restart deck
              </Button>
            </div>
          </div>
        ) : current ? (
          <StudyCard
            card={current}
            progress={progress}
            onKnow={() => handleAnswer(true)}
            onDontKnow={() => handleAnswer(false)}
          />
        ) : (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-slate-600 transition-colors dark:border-midnight-600 dark:bg-midnight-900/60 dark:text-midnight-200">
            <h3 className="text-lg font-semibold text-slate-800 dark:text-midnight-50">No cards ready to study</h3>
            <p className="mt-2 text-sm">
              Add flashcards to this deck or restart the session to begin studying.
            </p>
          </div>
        )
      ) : (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500 transition-colors dark:border-midnight-700 dark:bg-midnight-900/60 dark:text-midnight-200">
          Choose a deck to begin studying.
        </div>
      )}
    </div>
  );
};
