import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Uploader } from "../components/Uploader";
import { formatBytes, formatDateTime } from "../utils/format";
import { deleteFile, indexFiles, listFiles, uploadFile } from "../api/files";
import { getModels } from "../api/models";

const EMBEDDING_STORAGE_KEY = "upload.embeddingModel";

export const UploadPage = () => {
  const [embeddingModels, setEmbeddingModels] = useState<string[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [selectedEmbedding, setSelectedEmbedding] = useState(() => {
    if (typeof window === "undefined") {
      return "";
    }
    try {
      return (window.localStorage.getItem(EMBEDDING_STORAGE_KEY) ?? "").trim();
    } catch {
      return "";
    }
  });

  const queryClient = useQueryClient();
  const filesQuery = useQuery({
    queryKey: ["files"],
    queryFn: listFiles,
  });

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => uploadFile(file),
    onSuccess: (data) => {
      toast.success(`Uploaded ${data.filename}`);
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
    onError: (error: any) => {
      toast.error(error.message ?? "Upload failed");
    },
  });

  const indexMutation = useMutation({
    mutationFn: ({ fileIds, embeddingModel }: { fileIds: string[]; embeddingModel?: string }) =>
      indexFiles(fileIds, embeddingModel),
    onSuccess: (data) => {
      toast.success(`Indexed ${data.indexed} chunks`);
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
    onError: (error: any) => {
      toast.error(error.message ?? "Indexing failed");
    },
  });

  useEffect(() => {
    let isMounted = true;
    setIsLoadingModels(true);
    (async () => {
      try {
        const options = await getModels(import.meta.env.VITE_GEMINI_API_KEY);
        if (!isMounted) {
          return;
        }
        const combined = new Set<string>();
        const append = (values?: string[]) => {
          values?.forEach((value) => {
            const trimmed = value.trim();
            if (trimmed) {
              combined.add(trimmed);
            }
          });
        };
        append(options.ollama?.embedding);
        append(options.gemini?.embedding);
        setEmbeddingModels(Array.from(combined));
        setModelsError(null);
      } catch (error) {
        console.error("Failed to load embedding models", error);
        if (isMounted) {
          setModelsError("Unable to load embedding models");
        }
      } finally {
        if (isMounted) {
          setIsLoadingModels(false);
        }
      }
    })();

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const trimmed = selectedEmbedding.trim();
    try {
      if (trimmed) {
        window.localStorage.setItem(EMBEDDING_STORAGE_KEY, trimmed);
      } else {
        window.localStorage.removeItem(EMBEDDING_STORAGE_KEY);
      }
    } catch {
      // Ignore storage failures (e.g., private mode)
    }
  }, [selectedEmbedding]);

  const embeddingOptions = useMemo(() => {
    const seen = new Set<string>();
    const ordered: string[] = [];

    for (const modelName of embeddingModels) {
      const trimmed = modelName.trim();
      if (!trimmed) continue;
      const key = trimmed.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      ordered.push(trimmed);
    }

    const trimmedSelection = selectedEmbedding.trim();
    if (trimmedSelection) {
      const key = trimmedSelection.toLowerCase();
      if (!seen.has(key)) {
        ordered.unshift(trimmedSelection);
      }
    }

    return ordered;
  }, [embeddingModels, selectedEmbedding]);

  const handleIndex = (fileIds: string[]) => {
    const trimmed = selectedEmbedding.trim();
    indexMutation.mutate({
      fileIds,
      embeddingModel: trimmed ? trimmed : undefined,
    });
  };

  const deleteMutation = useMutation({
    mutationFn: (fileId: string) => deleteFile(fileId),
    onSuccess: () => {
      toast.success("Document removed");
      queryClient.invalidateQueries({ queryKey: ["files"] });
    },
    onError: (error: any) => {
      toast.error(error.message ?? "Failed to delete document");
    },
  });

  const handleUpload = async (files: FileList | null) => {
    if (!files?.length) return;
    for (const file of Array.from(files)) {
      await uploadMutation.mutateAsync(file);
    }
  };

  const files = filesQuery.data ?? [];

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <div>
        <h2 className="text-2xl font-semibold text-slate-900 dark:text-midnight-50">Upload & Sources</h2>
        <p className="text-sm text-slate-600 dark:text-midnight-200">
          Add documents and index them for retrieval augmented generation.
        </p>
      </div>
      <Uploader onFilesSelected={handleUpload} uploading={uploadMutation.isPending} />

      <Card
        title="Uploaded Documents"
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex flex-col text-xs font-medium text-slate-500 dark:text-midnight-200">
              <span className="mb-1 uppercase tracking-wide text-[10px] text-slate-400 dark:text-midnight-300">
                Embedding model
              </span>
              <select
                className="min-w-[200px] rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 shadow-inner transition focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200 disabled:cursor-not-allowed disabled:bg-slate-100 dark:border-midnight-600 dark:bg-midnight-950 dark:text-midnight-50 dark:focus:border-brand-300"
                value={selectedEmbedding}
                onChange={(event) => setSelectedEmbedding(event.target.value.trim())}
                disabled={isLoadingModels}
              >
                <option value="">Use backend default</option>
                {embeddingOptions.map((modelName) => (
                  <option key={modelName} value={modelName}>
                    {modelName}
                  </option>
                ))}
              </select>
            </label>
            <Button
              variant="primary"
              onClick={() => handleIndex(files.map((file) => file.id))}
              disabled={!files.length || indexMutation.isPending || deleteMutation.isPending}
              loading={indexMutation.isPending}
            >
              Index All
            </Button>
          </div>
        }
      >
        <div className="text-xs text-slate-500 dark:text-midnight-200">
          {isLoadingModels
            ? "Loading embedding models..."
            : `Embeddings will use: ${selectedEmbedding.trim() || "backend default"}.`}
        </div>
        {modelsError && (
          <p className="text-xs text-amber-600">
            {modelsError}
          </p>
        )}
        {filesQuery.isLoading ? (
          <p>Loading...</p>
        ) : files.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-midnight-200">No files uploaded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="text-xs uppercase text-slate-500 dark:text-midnight-200">
                  <th className="px-3 py-2 font-medium">Filename</th>
                  <th className="px-3 py-2 font-medium">Size</th>
                  <th className="px-3 py-2 font-medium">Indexed</th>
                  <th className="px-3 py-2 font-medium">Chunks</th>
                  <th className="px-3 py-2 font-medium">Uploaded</th>
                  <th className="px-3 py-2 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-midnight-800">
                {files.map((file) => (
                  <tr key={file.id}>
                    <td className="px-3 py-2">{file.originalFilename}</td>
                    <td className="px-3 py-2 text-slate-500 dark:text-midnight-200">{formatBytes(file.size)}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-medium ${
                          file.indexed ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"
                        }`}
                      >
                        {file.indexed ? "Indexed" : "Not indexed"}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-slate-500 dark:text-midnight-200">{file.chunkCount ?? 0}</td>
                    <td className="px-3 py-2 text-slate-500 dark:text-midnight-200">{formatDateTime(file.createdAt)}</td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          onClick={() => handleIndex([file.id])}
                          loading={indexMutation.isPending}
                          disabled={indexMutation.isPending || deleteMutation.isPending}
                        >
                          {file.indexed ? "Reindex" : "Index"}
                        </Button>
                        <Button
                          variant="danger"
                          onClick={() => {
                            if (deleteMutation.isPending) return;
                            if (!window.confirm(`Remove ${file.originalFilename}? This cannot be undone.`)) return;
                            deleteMutation.mutate(file.id);
                          }}
                          loading={deleteMutation.isPending}
                          disabled={indexMutation.isPending || deleteMutation.isPending}
                        >
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
