import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";

const UploadPage = lazy(() =>
  import("./pages/Upload").then((module) => ({ default: module.UploadPage })),
);
const ChatPage = lazy(() =>
  import("./pages/Chat").then((module) => ({ default: module.ChatPage })),
);
const DecksPage = lazy(() =>
  import("./pages/Decks").then((module) => ({ default: module.DecksPage })),
);
const DeckPage = lazy(() =>
  import("./pages/Deck").then((module) => ({ default: module.DeckPage })),
);
const StudyPage = lazy(() =>
  import("./pages/Study").then((module) => ({ default: module.StudyPage })),
);

const Fallback = () => (
  <div className="flex h-full w-full items-center justify-center p-6 text-sm text-slate-500 dark:text-midnight-200">
    Loading...
  </div>
);

export const App = () => (
  <Suspense fallback={<Fallback />}>
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/chat" replace />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="chat" element={<ChatPage />} />
        <Route path="decks" element={<DecksPage />} />
        <Route path="decks/:deckId" element={<DeckPage />} />
        <Route path="study" element={<StudyPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/chat" replace />} />
    </Routes>
  </Suspense>
);
