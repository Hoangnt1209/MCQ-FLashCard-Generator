import { type ButtonHTMLAttributes, type PropsWithChildren } from "react";
import clsx from "clsx";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "danger";
  loading?: boolean;
}

export const Button = ({
  variant = "primary",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: PropsWithChildren<ButtonProps>) => {
  const base =
    "inline-flex items-center justify-center rounded-md px-3 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-white dark:focus:ring-offset-midnight-950";
  const variants = {
    primary:
      "bg-brand-600 text-white hover:bg-brand-700 focus:ring-brand-500 dark:bg-brand-500 dark:hover:bg-brand-600",
    secondary:
      "bg-slate-200 text-slate-900 hover:bg-slate-300 focus:ring-slate-400 dark:bg-midnight-700 dark:text-midnight-50 dark:hover:bg-midnight-600 dark:focus:ring-midnight-500",
    outline:
      "border border-slate-300 text-slate-700 hover:bg-slate-100 focus:ring-brand-500 dark:border-midnight-600 dark:text-midnight-100 dark:hover:bg-midnight-800/60 dark:focus:ring-brand-400",
    danger:
      "bg-red-600 text-white hover:bg-red-700 focus:ring-red-500 dark:bg-red-500 dark:hover:bg-red-600",
  };

  return (
    <button
      className={clsx(base, variants[variant], className, (loading || disabled) && "opacity-60 cursor-not-allowed")}
      disabled={disabled || loading}
      {...props}
    >
      {loading && (
        <svg className="mr-2 h-4 w-4 animate-spin" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
          <path className="opacity-75" d="M4 12a8 8 0 018-8" fill="currentColor" />
        </svg>
      )}
      {children}
    </button>
  );
};
