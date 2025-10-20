import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { createFlashcard, generateFlashcards, listDecks, listFlashcards, updateFlashcard, deleteFlashcard } from "../api/flashcards";
import { listFiles } from "../api/files";
import { FlashcardList } from "../components/FlashcardList";
import { Button } from "../components/Button";
import type { Flashcard, FlashcardPage } from "../types";
import { Card } from "../components/Card";

export const DeckPage = () => {
  const { deckId } = useParams<{ deckId: string }>();
  const page = 1;
  const pageSize = 100;
  const [searchTerm, setSearchTerm] = useState("");
  const [newCard, setNewCard] = useState({ front: "", back: "", tags: "" });
  const [generationForm, setGenerationForm] = useState({
    count: 5,
    prompt: "",
    fileIds: [] as string[],
  });

  const queryClient = useQueryClient();

  const decksQuery = useQuery({
    queryKey: ["decks"],
    queryFn: listDecks,
  });

  const deck = useMemo(
    () => decksQuery.data?.find((d) => d.id === deckId),
    [decksQuery.data, deckId],
  );

  const cardsQuery = useQuery<FlashcardPage>({ 
    queryKey: ["flashcards", deckId, page, pageSize],
    queryFn: () => listFlashcards(deckId!, page, pageSize),
    enabled: !!deckId,
  });

  const filesQuery = useQuery({
    queryKey: ["files"],
    queryFn: () => listFiles(),
  });

  const indexedFiles = useMemo(
    () => filesQuery.data?.filter((file) => file.indexed) ?? [],
    [filesQuery.data],
  );

  const createMutation = useMutation({
    mutationFn: () =>
      createFlashcard({
        deckId: deckId!,
        front: newCard.front,
        back: newCard.back,
        tags: newCard.tags.split(",").map((tag) => tag.trim()),
      }),
    onSuccess: () => {
      toast.success("Flashcard created");
      setNewCard({ front: "", back: "", tags: "" });
      queryClient.invalidateQueries({ queryKey: ["flashcards", deckId] });
    },
    onError: () => {
      toast.error("Failed to create flashcard");
    },
  });

  const updateMutation = useMutation({
    mutationFn: (variables: { card: Flashcard; front: string; back: string }) =>
      updateFlashcard(variables.card.id, { front: variables.front, back: variables.back }),
    onSuccess: () => {
      toast.success("Flashcard updated");
      queryClient.invalidateQueries({ queryKey: ["flashcards", deckId] });
    },
    onError: () => {
      toast.error("Failed to update flashcard");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (cardId: string) => deleteFlashcard(cardId),
    onSuccess: () => {
      toast.success("Flashcard deleted");
      queryClient.invalidateQueries({ queryKey: ["flashcards", deckId] });
    },
    onError: () => {
      toast.error("Failed to delete flashcard");
    },
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      generateFlashcards({
        deckId: deckId!,
        fileIds: generationForm.fileIds,
        prompt: generationForm.prompt,
        count: generationForm.count,
      }),
    onSuccess: (data) => {
      toast.success(`Generated ${data.created} flashcards`);
      queryClient.invalidateQueries({ queryKey: ["flashcards", deckId] });
    },
    onError: () => {
      toast.error("Failed to generate flashcards");
    },
  });

  if (!deckId) {
    return (
      <div className="mx-auto max-w-4xl text-slate-700 dark:text-midnight-100">
        <p className="text-slate-600 dark:text-midnight-200">
          Select a deck from{" "}
          <Link to="/decks" className="text-brand-600 underline dark:text-brand-200">
            Decks
          </Link>
          .
        </p>
      </div>
    );
  }

  if (decksQuery.isLoading || !deck) {
    return <p className="text-sm text-slate-500 dark:text-midnight-200">Loading deck...</p>;
  }

  const filteredCards = (cardsQuery.data?.items ?? []).filter(
    (card) =>
      card.front.toLowerCase().includes(searchTerm.toLowerCase()) ||
      card.back.toLowerCase().includes(searchTerm.toLowerCase()),
  );

  const handleCreateCard = (event: FormEvent) => {
    event.preventDefault();
    if (!newCard.front.trim() || !newCard.back.trim()) {
      toast.error("Front and back are required");
      return;
    }
    createMutation.mutate();
  };

  const handleEdit = (card: Flashcard) => {
    const front = window.prompt("Front", card.front);
    if (front === null) return;
    const back = window.prompt("Back", card.back);
    if (back === null) return;
    updateMutation.mutate({ card, front, back });
  };

  const handleDelete = (card: Flashcard) => {
    if (window.confirm("Delete this flashcard?")) {
      deleteMutation.mutate(card.id);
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

  return (
    <div className="mx-auto grid max-w-5xl gap-6 text-slate-700 dark:text-midnight-100 lg:min-h-[calc(100vh-8rem)] lg:grid-rows-[auto_minmax(0,40vh)_minmax(0,1fr)]">
      <div className="flex flex-col gap-2">
        <h2 className="text-2xl font-semibold text-slate-900 dark:text-midnight-50">{deck.name}</h2>
        <p className="text-sm text-slate-600 dark:text-midnight-200">Manage flashcards in this deck and generate new ones from your sources.</p>
      </div>

      <div className="flex h-full min-h-0 flex-col gap-4 overflow-hidden md:flex-row">
        <Card
          title="Add Flashcard"
          className="flex min-h-0 flex-1 flex-col overflow-hidden"
          bodyClassName="flex flex-1 flex-col overflow-hidden"
        >
          <form className="space-y-3 overflow-y-auto pr-1" onSubmit={handleCreateCard}>
            <div>
              <label className="block text-xs font-medium text-slate-500 dark:text-midnight-200">Front</label>
              <textarea
                value={newCard.front}
                onChange={(event) => setNewCard((prev) => ({ ...prev, front: event.target.value }))}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
                rows={2}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 dark:text-midnight-200">Back</label>
              <textarea
                value={newCard.back}
                onChange={(event) => setNewCard((prev) => ({ ...prev, back: event.target.value }))}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
                rows={2}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 dark:text-midnight-200">Tags (comma separated)</label>
              <input
                value={newCard.tags}
                onChange={(event) => setNewCard((prev) => ({ ...prev, tags: event.target.value }))}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
                placeholder="concept, chapter"
              />
            </div>
            <Button type="submit" loading={createMutation.isPending}>
              Add Flashcard
            </Button>
          </form>
        </Card>

        <Card
          title="Generate Flashcards"
          className="flex min-h-0 flex-1 flex-col overflow-hidden"
          bodyClassName="flex flex-1 flex-col overflow-hidden text-sm"
        >
          <div className="space-y-3 overflow-y-auto pr-1 text-sm">
            <label className="block">
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">Number of cards</span>
              <input
                type="number"
                min={1}
                max={50}
                value={generationForm.count}
                onChange={(event) => setGenerationForm((prev) => ({ ...prev, count: Number(event.target.value) }))}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">Optional instructions</span>
              <textarea
                rows={3}
                value={generationForm.prompt}
                onChange={(event) => setGenerationForm((prev) => ({ ...prev, prompt: event.target.value }))}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
                placeholder="e.g. focus on key definitions or processes"
              />
            </label>
            <div>
              <span className="text-xs font-medium text-slate-500 dark:text-midnight-200">Limit to sources</span>
              <div className="mt-2 max-h-32 space-y-2 overflow-y-auto rounded border border-slate-200 p-2 transition-colors dark:border-midnight-700 dark:bg-midnight-900/40">
                {indexedFiles.map((file) => (
                  <label key={file.id} className="flex items-center gap-2 text-xs text-slate-600 dark:text-midnight-200">
                    <input
                      type="checkbox"
                      checked={generationForm.fileIds.includes(file.id)}
                      onChange={() => toggleFileId(file.id)}
                      className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 dark:border-midnight-600 dark:bg-midnight-950 dark:focus:ring-brand-300"
                    />
                    {file.originalFilename}
                  </label>
                )) || <p className="text-xs text-slate-400 dark:text-midnight-300">No files indexed yet.</p>}
              </div>
            </div>
            <Button onClick={() => generateMutation.mutate()} loading={generateMutation.isPending}>
              Generate Flashcards
            </Button>
          </div>
        </Card>
      </div>

      <Card
        title={`Flashcards (${cardsQuery.data?.total ?? 0})`}
        actions={
          <div className="w-full sm:w-auto">
            <input
              type="search"
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
              placeholder="Search cards..."
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm transition-colors focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:placeholder-midnight-300 dark:focus:border-brand-300"
            />
          </div>
        }
        className="flex h-full min-h-0 flex-col"
        bodyClassName="flex h-full flex-1 flex-col overflow-hidden"
      >
        <div className="h-[30vh] overflow-y-auto space-y-3 pr-2">
          {cardsQuery.isLoading ? (
            <p className="text-sm text-slate-500 dark:text-midnight-200">Loading flashcards...</p>
          ) : (
            <FlashcardList cards={filteredCards} onEdit={handleEdit} onDelete={handleDelete} highlight={searchTerm} />
          )}
        </div>
      </Card>
    </div>
  );
};


