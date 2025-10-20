import type { Citation } from "../types";

interface Props {
  citations: Citation[];
}

export const CitationList = ({ citations }: Props) => {
  if (!citations.length) {
    return null;
  }
  return (
    <div className="mt-3 flex flex-wrap gap-2 text-xs">
      {citations.map((citation) => (
        <span
          key={citation.chunkId}
          className="inline-flex items-center rounded-full bg-slate-200 px-3 py-1 text-slate-700 dark:bg-midnight-800/70 dark:text-midnight-100"
        >
          <span className="font-medium text-slate-800 dark:text-midnight-50">{citation.fileName}</span>
          {citation.page !== undefined && <span className="ml-1 text-slate-500 dark:text-midnight-200">p.{citation.page}</span>}
          {citation.score !== undefined && (
            <span className="ml-2 rounded-full bg-white px-2 py-0.5 text-[10px] text-slate-500 dark:bg-midnight-900/70 dark:text-midnight-200">
              score {citation.score.toFixed(2)}
            </span>
          )}
        </span>
      ))}
    </div>
  );
};
