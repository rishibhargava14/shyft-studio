"use client";
import Link from "next/link";
import { LangToggle } from "@/lib/i18n";

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  loading?: boolean;
  block?: boolean;
};

export function Button({ variant = "primary", loading, block, className = "", children, disabled, ...rest }: BtnProps) {
  const styles = {
    primary: "bg-brand text-white hover:bg-brand-dark disabled:bg-stone-300",
    secondary: "bg-white text-stone-900 border border-stone-300 hover:bg-stone-50 disabled:text-stone-400",
    ghost: "text-stone-700 hover:bg-stone-100",
    danger: "bg-white text-red-700 border border-red-200 hover:bg-red-50",
  }[variant];
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`tap inline-flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-base font-semibold transition ${styles} ${block ? "w-full" : ""} ${className}`}
    >
      {loading && <Spinner small />}
      {children}
    </button>
  );
}

export function Chip({ selected, children, className = "", ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement> & { selected?: boolean }) {
  return (
    <button
      {...rest}
      aria-pressed={selected}
      className={`tap rounded-2xl border px-4 py-3 text-left text-base transition ${selected ? "border-brand bg-brand/5 font-semibold text-brand-dark ring-2 ring-brand/30" : "border-stone-300 bg-white hover:border-stone-400"} ${className}`}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "", ...rest }: React.HTMLAttributes<HTMLDivElement> & { "data-testid"?: string }) {
  return (
    <div {...rest} className={`rounded-2xl border border-stone-200 bg-white p-4 shadow-sm ${className}`}>
      {children}
    </div>
  );
}

export function Spinner({ small }: { small?: boolean }) {
  return (
    <span
      role="status"
      aria-label="Loading"
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${small ? "h-4 w-4" : "h-8 w-8 text-brand"}`}
    />
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex min-h-[40vh] flex-col items-center justify-center gap-3 text-stone-500">
      <Spinner />
      <p>{label}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 text-red-800">
      <p>{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="mt-2 font-semibold underline">
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body?: string; action?: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-stone-300 p-6 text-center text-stone-600">
      <p className="font-semibold text-stone-800">{title}</p>
      {body && <p className="mt-1 text-sm">{body}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function TopBar({ back, title, right }: { back?: string; title?: string; right?: React.ReactNode }) {
  return (
    <header className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-stone-200 bg-paper/95 px-4 py-2 backdrop-blur">
      <div className="flex min-w-0 items-center gap-2">
        {back && (
          <Link href={back} className="tap -ml-2 flex items-center px-2 text-xl" aria-label="Back">
            ←
          </Link>
        )}
        <span className="truncate font-semibold">{title ?? "Dukaan Sites"}</span>
      </div>
      <div className="flex items-center gap-2">
        {right}
        <LangToggle />
      </div>
    </header>
  );
}

export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title?: string; children: React.ReactNode }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40" onClick={onClose} role="dialog" aria-modal="true" aria-label={title}>
      <div
        className="max-h-[85dvh] w-full max-w-lg overflow-y-auto rounded-t-3xl bg-white p-5 pb-8 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-stone-300" />
        {title && <h2 className="mb-3 text-lg font-bold">{title}</h2>}
        {children}
      </div>
    </div>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-stone-700">{label}</span>
      {children}
    </label>
  );
}

export const inputCls =
  "tap w-full rounded-xl border border-stone-300 bg-white px-4 py-3 text-base outline-none focus:border-brand focus:ring-2 focus:ring-brand/20";
