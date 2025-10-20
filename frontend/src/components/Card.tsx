import type { PropsWithChildren, ReactNode } from "react";
import clsx from "clsx";

interface CardProps {
  title?: ReactNode;
  actions?: ReactNode;
  className?: string;
  bodyClassName?: string;
}

export const Card = ({ title, actions, className, bodyClassName, children }: PropsWithChildren<CardProps>) => (
  <div
    className={clsx(
      "rounded-lg border border-slate-200 bg-white p-4 shadow-sm transition-colors dark:border-midnight-700 dark:bg-midnight-900/70 dark:text-midnight-50",
      className,
    )}
  >
    {(title || actions) && (
      <div className="mb-3 flex items-center justify-between gap-2 border-b border-slate-100 pb-2 dark:border-midnight-700">
        {title && <h3 className="text-base font-semibold text-slate-800 dark:text-midnight-50">{title}</h3>}
        {actions}
      </div>
    )}
    <div
      className={clsx(
        bodyClassName ? "text-sm text-slate-700 dark:text-midnight-100" : "space-y-3 text-sm text-slate-700 dark:text-midnight-100",
        bodyClassName,
      )}
    >
      {children}
    </div>
  </div>
);
