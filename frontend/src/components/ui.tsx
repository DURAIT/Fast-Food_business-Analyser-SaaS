import type { ReactNode } from "react";

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  action,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        {eyebrow && <p className="text-xs font-semibold uppercase tracking-[0.16em] text-stone-500">{eyebrow}</p>}
        <h1 className="break-words font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-stone-600">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Banner({ children, tone = "warn" }: { children: ReactNode; tone?: "warn" | "info" }) {
  const styles =
    tone === "info" ? "border-teal-200 bg-teal-50 text-teal-950" : "border-amber-200 bg-amber-50 text-amber-950";
  return <div className={`mb-4 rounded-2xl border px-4 py-3 text-sm leading-relaxed ${styles}`}>{children}</div>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`min-w-0 rounded-2xl border border-line bg-card p-4 shadow-card ${className}`}>{children}</section>;
}

export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-stone-600">{label}</span>
      {children}
    </label>
  );
}

export const inputClass =
  "w-full rounded-xl border border-line bg-white px-3 py-2.5 text-base text-ink outline-none ring-saffron/30 focus:border-saffron focus:ring-2";

export function Button({
  children,
  tone = "primary",
  type = "button",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { tone?: "primary" | "quiet" | "leaf" | "ink" }) {
  const tones = {
    primary: "bg-saffron text-white hover:bg-orange-600",
    quiet: "border border-line bg-white text-ink hover:bg-orange-50",
    leaf: "bg-leaf text-white hover:bg-teal-800",
    ink: "bg-ink text-white hover:bg-stone-800",
  };
  return (
    <button
      type={type}
      className={`inline-flex min-h-11 touch-manipulation items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition disabled:opacity-50 ${tones[tone]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">{children}</p>;
}

export function Spinner() {
  return <p className="py-10 text-center text-sm text-stone-500">Opening the books…</p>;
}

export function Kpi({
  label,
  value,
  hint,
  tone = "neutral",
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "neutral" | "good" | "bad" | "warn";
}) {
  const tones = {
    neutral: "bg-card",
    good: "bg-emerald-50",
    bad: "bg-red-50",
    warn: "bg-amber-50",
  };
  return (
    <div className={`rounded-2xl border border-line p-4 shadow-card ${tones[tone]}`}>
      <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">{label}</p>
      <p className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink sm:text-3xl">{value}</p>
      {hint && <p className="mt-1 text-xs text-stone-500">{hint}</p>}
    </div>
  );
}
