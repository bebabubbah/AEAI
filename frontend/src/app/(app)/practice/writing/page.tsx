"use client";

import clsx from "clsx";
import { ArrowLeftRight, SpellCheck } from "lucide-react";
import { useRef, useState } from "react";
import { Ar } from "@/components/arabic";
import { ArabicKeyboard, deleteAtCaret, insertAtCaret } from "@/components/arabic-keyboard";
import { Corrections } from "@/components/corrections";
import { MixedText } from "@/components/markdown";
import { Alert, Badge, Button, Card, PageHeader, Textarea } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { Analysis } from "@/lib/types";

interface Segment { source: string; output: string; method: string; confidence: string; entry_status: string | null; alternatives: string[] }
interface Conversion { direction: string; output: string; fully_from_dictionary: boolean; segments: Segment[]; notice: string | null }

const METHOD_LABEL: Record<string, [string, "emerald" | "sky" | "saffron" | "ink"]> = {
  phrase: ["dictionary phrase", "emerald"], lexicon: ["dictionary", "emerald"], "lexicon+clitic": ["dictionary + prefix", "sky"],
  rule: ["approximate", "saffron"], passthrough: ["unchanged", "ink"],
};

export default function WritingLabPage() {
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [conv, setConv] = useState<Conversion | null>(null);
  const [busy, setBusy] = useState<"check" | "convert" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (kind: "check" | "convert") => {
    if (!text.trim()) return;
    setBusy(kind);
    setError(null);
    try {
      if (kind === "check") setAnalysis(await api.post<Analysis>("/language/analyze", { text }));
      else setConv(await api.post<Conversion>("/language/transliterate", { text, direction: "auto" }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div>
      <PageHeader eyebrow="Writing lab" title="Write Emirati Arabic">
        Type in Arabic script or Latin letters (Arabizi is fine). Al Ramsa checks each word against its lexicon and tells you whether it&apos;s
        correct, an accepted spelling variant, a probable typo, a formal MSA word, or something it can&apos;t verify.
      </PageHeader>
      <Card className="p-5 sm:p-6">
        <Textarea ref={ref} dir="auto" rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. شحالك؟ أنا بخير  ·  or  sh7alak? ana bkhair" className="text-xl" spellCheck={false} aria-label="Your text" />
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <ArabicKeyboard
            onKey={(ch) => { const [v, p] = insertAtCaret(ref.current, text, ch); setText(v); requestAnimationFrame(() => ref.current?.setSelectionRange(p, p)); }}
            onBackspace={() => { const [v, p] = deleteAtCaret(ref.current, text); setText(v); requestAnimationFrame(() => ref.current?.setSelectionRange(p, p)); }}
          />
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => run("convert")} loading={busy === "convert"} disabled={!text.trim()} icon={<ArrowLeftRight className="size-4" />}>Convert script</Button>
            <Button onClick={() => run("check")} loading={busy === "check"} disabled={!text.trim()} icon={<SpellCheck className="size-4" />}>Check writing</Button>
          </div>
        </div>
      </Card>
      {error && <Alert tone="error" className="mt-4">{error}</Alert>}

      {conv && (
        <Card className="mt-6 p-6 animate-rise">
          <p className="eyebrow">{conv.direction === "ar_to_latn" ? "Arabic → Latin" : "Latin → Arabic"}</p>
          <p className={clsx("mt-3", conv.direction === "latn_to_ar" ? "text-end" : "")}>
            {conv.direction === "latn_to_ar" ? <Ar className="text-4xl">{conv.output}</Ar> : <span className="font-display text-3xl italic">{conv.output}</span>}
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {conv.segments.map((s, i) => {
              const [label, tone] = METHOD_LABEL[s.method] ?? [s.method, "ink"];
              return (
                <div key={i} className="rounded-2xl bg-ivory-50 px-3 py-2 ring-1 ring-ink-200/70">
                  <p className="text-sm"><bdi dir="auto">{s.source}</bdi> → <bdi dir="auto" className="font-medium">{s.output}</bdi></p>
                  <Badge tone={tone} className="mt-1">{label}</Badge>
                  {s.alternatives.length > 0 && <p className="mt-1 text-xs text-ink-500">also: <bdi dir="auto">{s.alternatives.join(", ")}</bdi></p>}
                </div>
              );
            })}
          </div>
          {conv.notice && <Alert tone="warning" className="mt-4">{conv.notice}</Alert>}
        </Card>
      )}

      {analysis && (
        <Card className="mt-6 p-6 animate-rise">
          <p className="eyebrow mb-3">Word-by-word check</p>
          {analysis.script === "none" ? <p className="text-ink-600">Type some Arabic or transliterated Arabic first.</p> : (
            <>
              <Corrections tokens={analysis.tokens} items={analysis.issues} />
              {analysis.natural_alternative && (
                <div className="mt-5 rounded-2xl bg-emerald-50 p-4 ring-1 ring-emerald-100">
                  <p className="text-sm font-medium text-emerald-900">A natural way to say something similar:</p>
                  <Ar className="mt-1 block text-2xl">{analysis.natural_alternative.arabic}</Ar>
                  <p className="translit">{analysis.natural_alternative.transliteration}</p>
                  <p className="text-sm text-ink-600"><MixedText>{analysis.natural_alternative.meaning}</MixedText></p>
                </div>
              )}
            </>
          )}
        </Card>
      )}
    </div>
  );
}
