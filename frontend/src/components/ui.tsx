"use client";

import { cn as clsx } from "@/lib/cn";
import { AlertTriangle, CheckCircle2, Info, Loader2, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { forwardRef } from "react";
import { useT } from "@/lib/i18n";

export { clsx as cx };

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "saffron";
type ButtonSize = "sm" | "md" | "lg";

const buttonBase =
  "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-all duration-150 " +
  "disabled:opacity-50 disabled:cursor-not-allowed active:scale-[0.98] select-none whitespace-nowrap";
const buttonVariants: Record<ButtonVariant, string> = {
  primary: "bg-emerald-700 text-ivory-50 hover:bg-emerald-800 shadow-[0_1px_0_rgb(255_255_255/0.12)_inset,0_2px_6px_-2px_rgb(12_52_39/0.5)]",
  secondary: "bg-white text-ink-900 ring-1 ring-ink-200 hover:ring-ink-300 hover:bg-ivory-50 shadow-soft",
  ghost: "text-ink-700 hover:bg-ink-100/70",
  danger: "bg-coral-600 text-white hover:bg-coral-700",
  saffron: "bg-saffron-500 text-ink-950 hover:bg-saffron-300",
};
const buttonSizes: Record<ButtonSize, string> = {
  sm: "h-9 px-4 text-sm",
  md: "h-11 px-5 text-[0.95rem]",
  lg: "h-13 px-7 text-base",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: React.ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading, icon, className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      className={clsx(buttonBase, buttonVariants[variant], buttonSizes[size], className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
});

export function ButtonLink({
  href, variant = "primary", size = "md", className, children, icon,
}: { href: string; variant?: ButtonVariant; size?: ButtonSize; className?: string; children: React.ReactNode; icon?: React.ReactNode }) {
  return (
    <Link href={href} className={clsx(buttonBase, buttonVariants[variant], buttonSizes[size], className)}>
      {icon}
      {children}
    </Link>
  );
}

export function Card({ className, children, as: As = "div", ...rest }: React.HTMLAttributes<HTMLElement> & { as?: React.ElementType }) {
  return (
    <As className={clsx("rounded-3xl bg-white ring-1 ring-ink-200/70 shadow-soft", className)} {...rest}>
      {children}
    </As>
  );
}

export function Field({ label, error, hint, children, htmlFor }: { label: string; error?: string; hint?: string; children: React.ReactNode; htmlFor?: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-sm font-medium text-ink-800">{label}</label>
      {children}
      {error ? <p className="text-sm text-coral-600" role="alert">{error}</p> : hint ? <p className="text-sm text-ink-500">{hint}</p> : null}
    </div>
  );
}

const inputBase =
  "w-full rounded-2xl bg-white px-4 py-3 text-ink-900 ring-1 ring-ink-200 placeholder:text-ink-400 " +
  "focus:outline-none focus:ring-2 focus:ring-emerald-500 transition-shadow aria-[invalid=true]:ring-coral-500";

export const Input = forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={clsx(inputBase, "h-12", className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...rest }, ref) {
  return <textarea ref={ref} className={clsx(inputBase, "min-h-28 resize-y", className)} {...rest} />;
});

export const Select = forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, children, ...rest }, ref) {
  return <select ref={ref} className={clsx(inputBase, "h-12 appearance-none bg-[url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2216%22 height=%2216%22 fill=%22none%22 stroke=%22%23535c57%22 stroke-width=%222%22><path d=%22M4 6l4 4 4-4%22/></svg>')] bg-[length:16px] bg-[right_1rem_center] bg-no-repeat pe-10", className)} {...rest}>{children}</select>;
});

type Tone = "emerald" | "saffron" | "coral" | "ink" | "sky";
const tones: Record<Tone, string> = {
  emerald: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  saffron: "bg-saffron-50 text-saffron-700 ring-saffron-100",
  coral: "bg-coral-50 text-coral-700 ring-coral-100",
  ink: "bg-ink-100 text-ink-700 ring-ink-200",
  sky: "bg-sky-50 text-sky-700 ring-sky-100",
};

export function Badge({ tone = "ink", children, className, icon, title }: { tone?: Tone; children: React.ReactNode; className?: string; icon?: React.ReactNode; title?: string }) {
  return (
    <span title={title} className={clsx("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1", tones[tone], className)}>
      {icon}
      {children}
    </span>
  );
}

export function ReviewBadge({ verified, compact }: { verified: boolean; compact?: boolean }) {
  const t = useT();
  if (verified) return null;
  return (
    <span title={t("review.unverified_long")} className="inline-flex">
      <Badge tone="saffron" icon={<ShieldAlert className="size-3" aria-hidden />}>
        {compact ? "Draft" : t("review.unverified")}
      </Badge>
    </span>
  );
}

export function ProgressBar({ value, max = 100, className, tone = "emerald", label }: { value: number; max?: number; className?: string; tone?: "emerald" | "saffron"; label?: string }) {
  const pct = Math.max(0, Math.min(100, max ? (value / max) * 100 : 0));
  return (
    <div className={clsx("h-2.5 w-full overflow-hidden rounded-full bg-ink-100", className)} role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
      <div className={clsx("h-full rounded-full transition-[width] duration-500 ease-out", tone === "emerald" ? "bg-emerald-500" : "bg-saffron-500")} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function ProgressRing({ value, max, size = 120, stroke = 10, children, label }: { value: number; max: number; size?: number; stroke?: number; children?: React.ReactNode; label?: string }) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, max ? value / max : 0));
  return (
    <div className="relative inline-grid place-items-center" style={{ width: size, height: size }} role="img" aria-label={label}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--color-ink-100)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={pct >= 1 ? "var(--color-saffron-500)" : "var(--color-emerald-500)"} strokeWidth={stroke} strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - pct)} className="transition-[stroke-dashoffset] duration-700 ease-out" />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">{children}</div>
    </div>
  );
}

export function Spinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-16 text-ink-500" role="status">
      <Loader2 className="size-5 animate-spin text-emerald-600" aria-hidden />
      <span className="text-sm">{label}</span>
    </div>
  );
}

export function Alert({ tone = "info", title, children, className }: { tone?: "info" | "success" | "warning" | "error"; title?: string; children?: React.ReactNode; className?: string }) {
  const map = {
    info: ["bg-sky-50 ring-sky-100 text-sky-700", Info],
    success: ["bg-emerald-50 ring-emerald-200 text-emerald-800", CheckCircle2],
    warning: ["bg-saffron-50 ring-saffron-100 text-saffron-700", ShieldAlert],
    error: ["bg-coral-50 ring-coral-100 text-coral-700", AlertTriangle],
  } as const;
  const [cls, Icon] = map[tone];
  return (
    <div className={clsx("flex gap-3 rounded-2xl px-4 py-3 ring-1", cls, className)} role={tone === "error" ? "alert" : "status"}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="text-sm leading-relaxed">
        {title && <p className="font-semibold">{title}</p>}
        {children}
      </div>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="mx-auto max-w-md py-16 text-center">
      <AlertTriangle className="mx-auto size-8 text-coral-500" aria-hidden />
      <p className="mt-3 text-ink-700">{message}</p>
      {onRetry && <Button variant="secondary" className="mt-5" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function EmptyState({ icon, title, children, action }: { icon?: React.ReactNode; title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-md py-12 text-center">
      {icon && <div className="mx-auto mb-4 grid size-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-700">{icon}</div>}
      <h3 className="text-xl">{title}</h3>
      {children && <div className="mt-2 text-ink-600">{children}</div>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export function PageHeader({ eyebrow, title, children, actions }: { eyebrow?: string; title: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="animate-rise">
        {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
        <h1 className="text-3xl sm:text-4xl">{title}</h1>
        {children && <div className="mt-2 max-w-2xl text-ink-600">{children}</div>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </div>
  );
}

export function Segmented<T extends string>({ value, onChange, options, label }: { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-full bg-ink-100 p-1">
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} onClick={() => onChange(o.value)}
          className={clsx("rounded-full px-3.5 py-1.5 text-sm font-medium transition", value === o.value ? "bg-white text-ink-950 shadow-soft" : "text-ink-600 hover:text-ink-900")}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
