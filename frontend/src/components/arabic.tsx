"use client";

import clsx from "clsx";
import { useMaybeAuth } from "@/lib/auth";
import type { ScriptPreference } from "@/lib/types";

/** Arabic-script text with correct direction, language tag and typography. */
export function Ar({ children, className, as: As = "span" }: { children: React.ReactNode; className?: string; as?: React.ElementType }) {
  return (
    <As lang="ar" dir="rtl" className={clsx("font-arabic", className)}>
      {children}
    </As>
  );
}

export function useScript(): ScriptPreference {
  const auth = useMaybeAuth();
  return auth?.me?.preferences.script_preference ?? "both";
}

const sizes = {
  sm: ["text-lg", "text-sm"],
  md: ["text-2xl", "text-[0.95rem]"],
  lg: ["text-4xl sm:text-5xl", "text-lg"],
  xl: ["text-5xl sm:text-6xl", "text-xl"],
} as const;

/**
 * A phrase shown according to the learner's script preference:
 * Arabic script, Latin transliteration, or both. The translation is optional.
 */
export function Phrase({
  arabic, transliteration, translation, size = "md", script: scriptOverride, align = "start", className,
}: {
  arabic: string;
  transliteration?: string | null;
  translation?: string | null;
  size?: keyof typeof sizes;
  script?: ScriptPreference;
  align?: "start" | "center";
  className?: string;
}) {
  const pref = useScript();
  const script = scriptOverride ?? pref;
  const [arSize, trSize] = sizes[size];
  const showAr = script !== "latin" || !transliteration;
  const showTr = script !== "arabic" && !!transliteration;
  return (
    <div className={clsx("flex flex-col gap-0.5", align === "center" ? "items-center text-center" : "items-start", className)}>
      {showAr && <Ar className={clsx(arSize, "text-ink-950 leading-[1.6]")}>{arabic}</Ar>}
      {showTr && (
        <span className={clsx(showAr ? "translit" : "font-medium text-ink-950", showAr ? trSize : arSize.replace(/text-(\w+)/g, (m) => m))}>
          {transliteration}
        </span>
      )}
      {translation && <span className={clsx("text-ink-600", trSize)}>{translation}</span>}
    </div>
  );
}
