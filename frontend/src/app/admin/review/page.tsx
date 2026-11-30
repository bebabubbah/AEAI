"use client";

import Link from "next/link";
import { useState } from "react";
import { ReviewActions, StatusBadge } from "@/components/admin";
import { Card, ErrorState, PageHeader, Segmented, Spinner } from "@/components/ui";
import { cx } from "@/components/ui";
import { useApi } from "@/lib/hooks";

type Item = { id: number; label: string; status: string; updated_at: string | null };
type Queue = Record<string, Item[]> & { counts: Record<string, number> };
const TABS = ["lessons", "vocabulary", "examples", "exercises", "grammar", "scenarios"] as const;

export default function ReviewQueue() {
  const [status, setStatus] = useState("awaiting_review");
  const [tab, setTab] = useState<(typeof TABS)[number]>("lessons");
  const { data, error, loading, reload } = useApi<Queue>(`/admin/review/queue?status_filter=${status}`);
  return (
    <div>
      <PageHeader eyebrow="Language review" title="Review queue">
        Native-speaker reviewers approve, reject (with a reason) and publish content. Approving a lesson “with contents” also approves its vocabulary, examples and exercises still in the same state.
      </PageHeader>
      <div className="mb-4"><Segmented label="Status" value={status} onChange={setStatus} options={[{ value: "draft", label: "Draft" }, { value: "awaiting_review", label: "Awaiting review" }, { value: "approved", label: "Approved" }, { value: "rejected", label: "Rejected" }, { value: "published", label: "Published" }]} /></div>
      {loading && !data ? <Spinner /> : error || !data ? <ErrorState message={error?.message ?? "Failed"} onRetry={reload} /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-2">
            {TABS.map((t) => <button key={t} onClick={() => setTab(t)} className={cx("rounded-full px-3.5 py-1.5 text-sm font-medium ring-1", tab === t ? "bg-ink-950 text-white ring-ink-950" : "bg-white ring-ink-200")}>{t} ({data.counts[t] ?? 0})</button>)}
          </div>
          <Card className="divide-y divide-ink-100">
            {(data[tab] ?? []).length === 0 && <p className="p-6 text-sm text-ink-500">Nothing here.</p>}
            {(data[tab] ?? []).map((it) => (
              <div key={it.id} className="flex flex-wrap items-center gap-3 px-5 py-3">
                <span dir="auto" className="min-w-60 flex-1 text-sm">{tab === "lessons" ? <Link className="font-medium text-emerald-800 hover:underline" href={`/admin/content/lessons/${it.id}`}>{it.label}</Link> : it.label}</span>
                <StatusBadge status={it.status} />
                <ReviewActions entity={tab} id={it.id} status={it.status} onDone={reload} cascade={tab === "lessons"} />
              </div>
            ))}
          </Card>
        </>
      )}
    </div>
  );
}
