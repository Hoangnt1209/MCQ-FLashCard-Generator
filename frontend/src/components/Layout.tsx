import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import clsx from "clsx";
import { useTheme } from "../context/ThemeContext";

const navItems = [
  { to: "/upload", label: "Upload & Sources" },
  { to: "/chat", label: "Assistant" },
  { to: "/decks", label: "Decks" },
  { to: "/study", label: "Study" },
];

const NavList = ({
  className,
  onNavigate,
}: {
  className?: string;
  onNavigate?: () => void;
}) => (
  <nav className={clsx("space-y-1", className)}>
    {navItems.map((item) => (
      <NavLink
        key={item.to}
        to={item.to}
        onClick={onNavigate}
        className={({ isActive }) =>
          clsx(
            "block rounded-lg px-3 py-2 text-sm font-medium transition",
            isActive
              ? "bg-brand-50/80 text-brand-700 shadow-inner dark:bg-brand-500/20 dark:text-brand-100"
              : "text-slate-600 hover:bg-white/70 hover:text-slate-900 dark:text-midnight-200 dark:hover:bg-midnight-800/60 dark:hover:text-midnight-50",
          )
        }
      >
        {item.label}
      </NavLink>
    ))}
  </nav>
);

export const Layout = () => {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const { isDark, toggleTheme } = useTheme();

  const openMobileNav = () => setMobileNavOpen(true);
  const closeMobileNav = () => setMobileNavOpen(false);

  return (
    <div className="relative flex min-h-screen w-full bg-gradient-to-br from-slate-50 via-white to-slate-200 text-slate-700 transition-colors duration-300 dark:from-midnight-950 dark:via-midnight-900 dark:to-midnight-950 dark:text-midnight-100">
      <aside className="hidden w-64 flex-shrink-0 flex-col border-r border-white/60 bg-white/80 backdrop-blur transition-colors duration-300 dark:border-midnight-800 dark:bg-midnight-900/75 lg:flex">
        <div className="p-6">
          <Link to="/chat" className="text-xl font-bold text-brand-700 transition-colors hover:text-brand-500 dark:text-brand-100 dark:hover:text-brand-200">
            AI Flashcards
          </Link>
          <p className="mt-1 text-sm text-slate-500 dark:text-midnight-200">Generate, review, and study smarter.</p>
        </div>
        <NavList className="px-4" onNavigate={closeMobileNav} />
        <div className="mt-auto px-4 py-6">
          <button
            type="button"
            onClick={toggleTheme}
            className="w-full rounded-lg border border-slate-200 bg-white/70 px-3 py-2 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-white focus:outline-none focus:ring-2 focus:ring-brand-300 dark:border-midnight-700 dark:bg-midnight-800/70 dark:text-midnight-50 dark:hover:bg-midnight-800"
            aria-pressed={isDark}
          >
            {isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-white/60 bg-white/80 px-5 py-4 backdrop-blur dark:border-midnight-800 dark:bg-midnight-900/80 lg:hidden">
          <Link
            to="/chat"
            className="text-lg font-semibold text-brand-700 transition-colors hover:text-brand-500 dark:text-brand-100 dark:hover:text-brand-200"
          >
            AI Flashcards
          </Link>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-700 dark:bg-midnight-800 dark:text-midnight-100 dark:hover:bg-midnight-700"
              aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
              aria-pressed={isDark}
            >
              {isDark ? "Light" : "Dark"}
            </button>
            <button
              type="button"
              onClick={openMobileNav}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-700 dark:bg-midnight-800 dark:text-midnight-100 dark:hover:bg-midnight-700"
              aria-label="Open navigation"
            >
              Menu
            </button>
          </div>
        </header>

        <main className="flex flex-1 min-h-0 flex-col overflow-hidden p-4 lg:p-8 lg:pt-6">
          <div className="flex flex-1 min-h-0">
            <Outlet />
          </div>
        </main>
      </div>

      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true">
          <button
            type="button"
            className="absolute inset-0 bg-midnight-950/60 backdrop-blur-sm"
            onClick={closeMobileNav}
            aria-label="Close navigation overlay"
          />
          <div className="ml-auto flex h-full w-72 max-w-[80%] flex-col border-l border-white/60 bg-white/95 p-6 shadow-xl backdrop-blur dark:border-midnight-800 dark:bg-midnight-900/95">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-600 dark:text-midnight-100">Navigation</h2>
              <button
                type="button"
                onClick={closeMobileNav}
                className="rounded-full border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-700 dark:text-midnight-200 dark:hover:bg-midnight-800"
              >
                Close
              </button>
            </div>
            <NavList className="space-y-2" onNavigate={closeMobileNav} />
            <button
              type="button"
              onClick={() => {
                toggleTheme();
                closeMobileNav();
              }}
              className="mt-auto rounded-lg border border-slate-200 bg-white/80 px-3 py-2 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200 dark:border-midnight-700 dark:bg-midnight-800 dark:text-midnight-100 dark:hover:bg-midnight-700"
              aria-pressed={isDark}
            >
              {isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
            </button>
          </div>
        </div>
      )}

      <Toaster
        position="top-right"
        toastOptions={{
          className:
            "border border-slate-200 bg-white/95 text-slate-800 shadow-md dark:border-midnight-700 dark:bg-midnight-900/90 dark:text-midnight-50",
        }}
      />
    </div>
  );
};
