import clsx from "clsx";

/**
 * Al Ramsa mark: an arch, the doorway shape found throughout Emirati architecture,
 * framing a single nuqta (the dot that distinguishes Arabic letters). The arch
 * suggests an open door into a language; the dot is the first detail you learn.
 */
export function LogoMark({ className, title = "Al Ramsa" }: { className?: string; title?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={clsx("shrink-0", className)} role="img" aria-label={title}>
      <rect width="40" height="40" rx="11" fill="var(--color-emerald-800)" />
      <path d="M11.5 31V19.5a8.5 8.5 0 0 1 17 0V31" fill="none" stroke="var(--color-ivory-100)" strokeWidth="3.2" strokeLinecap="round" />
      <circle cx="20" cy="23.5" r="2.6" fill="var(--color-saffron-500)" />
    </svg>
  );
}

export function Logo({ className, tone = "dark" }: { className?: string; tone?: "dark" | "light" }) {
  return (
    <span className={clsx("inline-flex items-center gap-2.5", className)}>
      <LogoMark className="size-8" />
      <span className={clsx("font-display text-[1.35rem] font-semibold tracking-[0.06em]", tone === "dark" ? "text-ink-950" : "text-ivory-50")}>
        Al Ramsa
      </span>
    </span>
  );
}
