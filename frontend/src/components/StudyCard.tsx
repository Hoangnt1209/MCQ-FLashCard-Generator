import { useEffect, useState } from "react";
import { Button } from "./Button";

export interface StudyCardContent {
  id: string;
  front: string;
  back: string;
  tags: string[];
}

interface Props {
  card: StudyCardContent;
  onKnow: () => void;
  onDontKnow: () => void;
  progress: { current: number; total: number };
}

export const StudyCard = ({ card, onKnow, onDontKnow, progress }: Props) => {
  const [flipped, setFlipped] = useState(false);

  useEffect(() => {
    setFlipped(false);
  }, [card.id]);

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="w-full max-w-2xl rounded-xl border border-brand-200 bg-white p-8 text-center shadow-lg transition-colors dark:border-midnight-600 dark:bg-midnight-900/70 dark:text-midnight-50">
        <p className="text-sm font-medium text-brand-700 dark:text-midnight-100">
          Card {progress.current} of {progress.total}
        </p>
        <div className="mt-4 min-h-[160px] text-lg text-slate-800 dark:text-midnight-50">
          {flipped ? card.back : card.front}
        </div>
        {card.tags.length > 0 && (
          <div className="mt-4 flex justify-center gap-2">
            {card.tags.map((tag) => (
              <span
                key={tag}
                className="rounded-full bg-brand-50 px-3 py-1 text-xs text-brand-700 transition-colors dark:border dark:border-brand-300/40 dark:bg-midnight-800/60 dark:text-midnight-50"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="flex gap-3">
        <Button variant="outline" onClick={() => setFlipped((prev) => !prev)}>
          {flipped ? "Show Question" : "Show Answer"}
        </Button>
        <Button variant="secondary" onClick={onDontKnow}>
          Don&apos;t Know
        </Button>
        <Button onClick={onKnow}>Know It</Button>
      </div>
    </div>
  );
};
