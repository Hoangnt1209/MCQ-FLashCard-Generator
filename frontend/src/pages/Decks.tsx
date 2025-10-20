import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { DeckList } from "../components/DeckList";
import { createDeck, deleteDeck, listDecks, generateFlashcards } from "../api/flashcards";
import { listFiles } from "../api/files";
import { Button } from "../components/Button";
import { Card } from "../components/Card";

export const DecksPage = () => {
  const queryClient = useQueryClient();
  const [generationForm, setGenerationForm] = useState({
    count: 5,
    prompt: "",
    fileIds: [] as string[],
    deckId: "",
  });

  const decksQuery = useQuery({ queryKey: ["decks"], queryFn: listDecks });
  const filesQuery = useQuery({ queryKey: ["files"], queryFn: listFiles });

  const createMutation = useMutation({
    mutationFn: (name: string) => createDeck(name),
    onSuccess: (deck) => {
      toast.success(`Created deck "${deck.name}"`);
      queryClient.invalidateQueries({ queryKey: ["decks"] });
    },
    onError: (error: any) => toast.error(error.message ?? "Failed to create deck"),
  });

  const deleteMutation = useMutation({
    mutationFn: (deckId: string) => deleteDeck(deckId),
    onSuccess: () => {
      toast.success("Deck deleted");
      queryClient.invalidateQueries({ queryKey: ["decks"] });
    },
    onError: (error: any) => toast.error(error.message ?? "Failed to delete deck"),
  });

  const generateMutation = useMutation({
    mutationFn: (params: {
      deckId: string;
      fileIds: string[];
      prompt?: string;
      count: number;
    }) => generateFlashcards(params),
    onSuccess: (result, variables) => {
      toast.success(`Generated ${result.created} flashcards`);
      queryClient.invalidateQueries({ queryKey: ["flashcards", variables.deckId] });
    },
    onError: (error: any) =>
      toast.error(error.message ?? "Failed to generate flashcards"),
  });

  const handleCreate = () => {
    const name = window.prompt("Deck name");
    if (name && name.trim()) {
      createMutation.mutate(name.trim());
    }
  };

  const handleDelete = (deck: { id: string; name: string }) => {
    if (window.confirm(`Delete deck "${deck.name}"? This cannot be undone.`)) {
      deleteMutation.mutate(deck.id);
    }
  };

  const toggleFileId = (fileId: string) => {
    setGenerationForm((prev) => ({
      ...prev,
      fileIds: prev.fileIds.includes(fileId)
        ? prev.fileIds.filter((id) => id !== fileId)
        : [...prev.fileIds, fileId],
    }));
  };

  const handleGenerate = () => {
    if (!generationForm.deckId) {
      toast.error("Please select a deck to generate flashcards for.");
      return;
    }
    if (generationForm.fileIds.length === 0) {
      toast.error("Please select at least one source file.");
      return;
    }
    generateMutation.mutate({
      deckId: generationForm.deckId,
      fileIds: generationForm.fileIds,
      prompt: generationForm.prompt || undefined,
      count: generationForm.count,
    });
  };

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <div>
        <h2 className="text-2xl font-semibold text-slate-900 dark:text-midnight-50">Decks</h2>
        <p className="text-sm text-slate-600 dark:text-midnight-200">
          Organize flashcards into decks and manage them here.
        </p>
      </div>

      <Card
        title="Generate Flashcards"
        bodyClassName="space-y-3 text-sm"
      >
        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-3">
            <label className="block">
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">
                Target Deck
              </span>
              <select
                value={generationForm.deckId}
                onChange={(event) =>
                  setGenerationForm((prev) => ({
                    ...prev,
                    deckId: event.target.value,
                  }))
                }
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:focus:border-brand-300"
              >
                <option value="">Select a deck</option>
                {decksQuery.data?.map((deck) => (
                  <option key={deck.id} value={deck.id}>
                    {deck.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">
                Number of cards
              </span>
              <input
                type="number"
                min={1}
                max={50}
                value={generationForm.count}
                onChange={(event) =>
                  setGenerationForm((prev) => ({
                    ...prev,
                    count: Number(event.target.value),
                  }))
                }
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:focus:border-brand-300"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">
                Optional instructions
              </span>
              <textarea
                rows={3}
                value={generationForm.prompt}
                onChange={(event) =>
                  setGenerationForm((prev) => ({
                    ...prev,
                    prompt: event.target.value,
                  }))
                }
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
                placeholder="e.g. focus on key definitions or processes"
              />
            </label>
          </div>
          <div className="space-y-3">
            <div>
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">
                Limit to sources
              </span>
              <div className="mt-2 max-h-48 space-y-2 overflow-y-auto rounded border border-slate-200 p-2 transition-colors dark:border-midnight-700 dark:bg-midnight-900/40">
                {filesQuery.data?.map((file) => (
                  <label
                    key={file.id}
                    className="flex items-center gap-2 text-xs text-slate-600 dark:text-midnight-100"
                  >
                    <input
                      type="checkbox"
                      checked={generationForm.fileIds.includes(file.id)}
                      onChange={() => toggleFileId(file.id)}
                      className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 dark:border-midnight-600 dark:bg-midnight-950 dark:focus:ring-brand-400"
                    />
                    {file.originalFilename}
                  </label>
                )) || (
                  <p className="text-xs text-slate-400 dark:text-midnight-300">
                    No files indexed yet.
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
        <div className="mt-4">
          <Button
            onClick={handleGenerate}
            loading={generateMutation.isPending}
            disabled={!generationForm.deckId || generationForm.fileIds.length === 0}
          >
            Generate Flashcards
          </Button>
        </div>
      </Card>

      {decksQuery.isLoading ? (
        <p>Loading decks...</p>
      ) : (
        <DeckList
          decks={decksQuery.data ?? []}
          onCreate={handleCreate}
          onDelete={handleDelete}
        />
      )}
    </div>
  );
};
