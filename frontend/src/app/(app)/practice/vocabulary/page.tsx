"use client";

import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Phrase } from "@/components/arabic";
import { AudioPlayer } from "@/components/audio";
import { Badge, Button, Card, EmptyState, ErrorState, Input, PageHeader, ReviewBadge, Spinner } from "@/components/ui";
import { cx } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import type { Vocab } from "@/lib/types";

const PAGE = 120;
const TAG_LABELS: Record<string, string> = {
  "gahwa-lexicon": "Gahwa lexicon",
  "emirati-specific": "Emirati-specific",
};
const label = (t: string) => TAG_LABELS[t] ?? t.replace(/-/g, " ");

interface Page { items: Vocab[]; total: number; tags: string[] }

export default function VocabularyPage() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [tag, setTag] = useState<string | null>(null);
  const [pages, setPages] = useState(1);
  const [state, setState] = useState<{ key: string; items: Vocab[]; total: number; tags: string[]; error: ApiError | null } | null>(null);

  useEffect(() => { const t = setTimeout(() => setDebounced(q.trim()), 250); return () => clearTimeout(t); }, [q]);

  const filterKey = `${debounced}|${tag ?? ""}`;
  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({ limit: String(PAGE * pages) });
    if (debounced) params.set("q", debounced);
    if (tag && !debounced) params.set("tag", tag);
    api.get<Page>(`/language/vocabulary?${params}`)
      .then((r) => { if (!cancelled) setState({ key: `${filterKey}|${pages}`, items: r.items, total: r.total, tags: r.tags, error: null }); })
      .catch((e) => { if (!cancelled) setState((s) => ({ key: `${filterKey}|${pages}`, items: s?.items ?? [], total: s?.total ?? 0, tags: s?.tags ?? [], error: e instanceof ApiError ? e : new ApiError(0, String(e)) })); });
    return () => { cancelled = true; };
  }, [debounced, tag, pages, filterKey]);

  const loading = !state || state.key !== `${filterKey}|${pages}`;
  const changeFilter = (fn: () => void) => { setPages(1); fn(); };

  return (
    <div>
      <PageHeader eyebrow="Lexicon" title="Vocabulary">
        Search in English, Arabic script or Latin letters, e.g. <em>tomorrow</em>, <span lang="ar" className="font-arabic">وايد</span> or <em>sh7alak</em>.
      </PageHeader>
      <div className="relative mb-4">
        <Search className="pointer-events-none absolute start-4 top-1/2 size-4 -translate-y-1/2 text-ink-400" />
        <Input dir="auto" value={q} onChange={(e) => changeFilter(() => setQ(e.target.value))} placeholder="Search words and phrases" className="ps-11" aria-label="Search vocabulary" />
      </div>
      {state && !debounced && (
        <div className="mb-4 flex flex-wrap gap-2">
          {[null, ...state.tags].map((t) => (
            <button key={t ?? "all"} onClick={() => changeFilter(() => setTag(t))} className={cx("rounded-full px-3 py-1 text-sm ring-1", tag === t ? "bg-emerald-700 text-white ring-emerald-700" : "bg-white text-ink-700 ring-ink-200 hover:bg-ink-100")}>{t ? label(t) : "All"}</button>
          ))}
        </div>
      )}
      {state && <p className="mb-4 text-sm text-ink-500">{debounced ? `${state.total} matches` : `Showing ${Math.min(state.items.length, state.total)} of ${state.total} words`}</p>}
      {!state ? <Spinner /> : state.error && !state.items.length ? <ErrorState message={state.error.message} onRetry={() => setPages((p) => p)} /> : state.items.length === 0 && !loading ? (
        <EmptyState title="No matches">Al Ramsa doesn&apos;t have that in its lexicon yet.</EmptyState>
      ) : (
        <>
          <div className={cx("grid gap-3 sm:grid-cols-2 lg:grid-cols-3 transition-opacity", loading && "opacity-60")}>
            {state.items.map((v) => (
              <Card key={v.id} className="flex items-start justify-between gap-3 p-4">
                <div className="min-w-0">
                  <Phrase arabic={v.arabic} transliteration={v.transliteration} translation={v.meaning} size="sm" />
                  <div className="mt-2 flex flex-wrap gap-1">
                    {v.part_of_speech && <Badge>{v.part_of_speech}</Badge>}
                    {v.msa_equivalent && <Badge>MSA <span lang="ar" className="font-arabic">{v.msa_equivalent}</span></Badge>}
                    {v.tags.includes("source:gahwa") && <Badge tone="sky" title="Imported from the Gahwa Emirati Arabic lexicon (CAMeL Lab, NYU Abu Dhabi). Transliteration is approximate.">Gahwa</Badge>}
                    <ReviewBadge verified={v.review.verified} compact />
                  </div>
                </div>
                <AudioPlayer audio={v.audio} text={v.arabic} compact />
              </Card>
            ))}
          </div>
          {!debounced && state.items.length < state.total && (
            <div className="mt-6 text-center">
              <Button variant="secondary" loading={loading} onClick={() => setPages((p) => p + 1)}>Load more</Button>
            </div>
          )}
        </>
      )}
      <p className="mt-10 text-xs leading-relaxed text-ink-500">
        Includes words from <a className="underline" href="https://github.com/CAMeL-Lab/Gahwa" target="_blank" rel="noreferrer">Gahwa</a>, a computational
        lexicon for Emirati Arabic by CAMeL Lab, NYU Abu Dhabi (MIT licence). Their transliterations are generated automatically and
        are approximate. All vocabulary is awaiting review by native Emirati teachers.
      </p>
    </div>
  );
}
