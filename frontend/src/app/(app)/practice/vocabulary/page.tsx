"use client";

import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Phrase } from "@/components/arabic";
import { AudioPlayer } from "@/components/audio";
import { Badge, Card, EmptyState, ErrorState, Input, PageHeader, ReviewBadge, Spinner } from "@/components/ui";
import { cx } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { Vocab } from "@/lib/types";

export default function VocabularyPage() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [tag, setTag] = useState<string | null>(null);
  useEffect(() => { const t = setTimeout(() => setDebounced(q.trim()), 250); return () => clearTimeout(t); }, [q]);
  const params = new URLSearchParams({ limit: "120" });
  if (debounced) params.set("q", debounced);
  if (tag && !debounced) params.set("tag", tag);
  const { data, error, loading, reload } = useApi<{ items: Vocab[]; total: number; tags: string[] }>(`/language/vocabulary?${params}`);

  return (
    <div>
      <PageHeader eyebrow="Lexicon" title="Vocabulary">Search in English, Arabic script or Latin letters, e.g. <em>tomorrow</em>, <span lang="ar" className="font-arabic">وايد</span> or <em>sh7alak</em>.</PageHeader>
      <div className="relative mb-4">
        <Search className="pointer-events-none absolute start-4 top-1/2 size-4 -translate-y-1/2 text-ink-400" />
        <Input dir="auto" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search words and phrases" className="ps-11" aria-label="Search vocabulary" />
      </div>
      {data && !debounced && (
        <div className="mb-6 flex flex-wrap gap-2">
          {[null, ...data.tags].map((t) => (
            <button key={t ?? "all"} onClick={() => setTag(t)} className={cx("rounded-full px-3 py-1 text-sm ring-1", tag === t ? "bg-emerald-700 text-white ring-emerald-700" : "bg-white text-ink-700 ring-ink-200 hover:bg-ink-100")}>{t ?? "All"}</button>
          ))}
        </div>
      )}
      {loading && !data ? <Spinner /> : error ? <ErrorState message={error.message} onRetry={reload} /> : data && data.items.length === 0 ? (
        <EmptyState title="No matches">AEAI doesn&apos;t have that in its lexicon yet.</EmptyState>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data?.items.map((v) => (
            <Card key={v.id} className="flex items-start justify-between gap-3 p-4">
              <div className="min-w-0">
                <Phrase arabic={v.arabic} transliteration={v.transliteration} translation={v.meaning} size="sm" />
                <div className="mt-2 flex flex-wrap gap-1">
                  {v.msa_equivalent && <Badge>MSA <span lang="ar" className="font-arabic">{v.msa_equivalent}</span></Badge>}
                  <ReviewBadge verified={v.review.verified} compact />
                </div>
              </div>
              <AudioPlayer audio={v.audio} text={v.arabic} compact />
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
