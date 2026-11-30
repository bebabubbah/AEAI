"use client";

import clsx from "clsx";
import type { AnalysisIssue, AnalysisToken } from "@/lib/types";
import { MixedText } from "./markdown";

const STYLE: Record<AnalysisToken["status"], [string, string]> = {
  ok: ["bg-emerald-50 text-emerald-900 ring-emerald-200", "Known word"],
  clitic: ["bg-emerald-50 text-emerald-900 ring-emerald-200", "Known word with prefix"],
  spelling_variant: ["bg-sky-50 text-sky-700 ring-sky-100", "Accepted spelling variant"],
  msa: ["bg-saffron-50 text-saffron-700 ring-saffron-100", "Formal Arabic (MSA)"],
  misspelled: ["bg-coral-50 text-coral-700 ring-coral-100", "Probable spelling mistake"],
  unverified: ["bg-ink-100 text-ink-600 ring-ink-200 border-dashed", "Can't verify"],
};

export function Corrections({ tokens, items }: { tokens: AnalysisToken[]; items: AnalysisIssue[] }) {
  return (
    <div>
      <div dir="auto" className="flex flex-wrap gap-2">
        {tokens.map((t, i) => {
          const [cls, label] = STYLE[t.status] ?? STYLE.unverified;
          return (
            <span key={i} title={label} className={clsx("rounded-xl px-3 py-1 text-xl ring-1", cls)}>
              <bdi dir="auto" lang={/[؀-ۿ]/.test(t.text) ? "ar" : undefined} className={/[؀-ۿ]/.test(t.text) ? "font-arabic" : ""}>{t.text}</bdi>
              {t.entry && <span className="ms-2 text-xs opacity-80">{t.entry.meaning}</span>}
            </span>
          );
        })}
      </div>
      <div className="mt-3 flex flex-wrap gap-3 text-xs text-ink-500">
        {(["ok", "spelling_variant", "msa", "misspelled", "unverified"] as const).map((k) => (
          <span key={k} className="inline-flex items-center gap-1.5"><span className={clsx("size-2.5 rounded-full ring-1", STYLE[k][0])} />{STYLE[k][1]}</span>
        ))}
      </div>
      {items.length > 0 && (
        <ul className="mt-4 space-y-2">
          {items.map((it, i) => (
            <li key={i} className={clsx("rounded-xl px-3 py-2 text-sm", it.severity === "error" ? "bg-coral-50 text-coral-700" : it.severity === "suggestion" ? "bg-saffron-50 text-saffron-700" : it.severity === "info" ? "bg-sky-50 text-sky-700" : "bg-ink-100 text-ink-700")}>
              <MixedText>{it.message}</MixedText>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
