import { useCallback, useRef, useState } from "react";
import clsx from "clsx";

interface Props {
  onFilesSelected: (files: FileList | null) => void;
  uploading?: boolean;
}

export const Uploader = ({ onFilesSelected, uploading = false }: Props) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = useCallback(
    (files: FileList | null) => {
      if (files?.length) {
        onFilesSelected(files);
      }
    },
    [onFilesSelected],
  );

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsDragging(false);
        handleFiles(event.dataTransfer.files);
      }}
      className={clsx(
        "flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-white p-6 text-center transition hover:border-brand-400 hover:bg-brand-50 dark:border-midnight-600 dark:bg-midnight-900/60 dark:text-midnight-100 dark:hover:border-brand-300 dark:hover:bg-midnight-900/40",
        isDragging && "border-brand-500 bg-brand-50 dark:border-brand-300 dark:bg-midnight-900/30",
      )}
      role="presentation"
      onClick={() => inputRef.current?.click()}
    >
      <svg className="mb-3 h-10 w-10 text-brand-500" viewBox="0 0 24 24" fill="none" stroke="currentColor">
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth={1.5}
          d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M16 12l-4-4-4 4M12 8v9"
        />
      </svg>
      <p className="text-sm font-medium text-slate-700 dark:text-midnight-50">
        {uploading ? "Uploading..." : "Drag & drop files here or click to browse"}
      </p>
      <p className="mt-1 text-xs text-slate-500 dark:text-midnight-200">Supported: PDF, TXT, Markdown, DOCX (max 30MB)</p>
      <input
        ref={inputRef}
        type="file"
        multiple
        className="hidden"
        onChange={(event) => handleFiles(event.target.files)}
        disabled={uploading}
      />
    </div>
  );
};
