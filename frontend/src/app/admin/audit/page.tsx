"use client";

import { useState } from "react";
import { Card, PageHeader, Select, Spinner } from "@/components/ui";
import { useApi } from "@/lib/hooks";

type Entry = { id: number; actor: string | null; action: string; entity_type: string; entity_id: string | null; changes: Record<string, unknown>; at: string };

export default function AuditLog() {
  const [type, setType] = useState("");
  const { data, loading } = useApi<Entry[]>(`/admin/audit?limit=200${type ? `&entity_type=${type}` : ""}`);
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div>
      <PageHeader eyebrow="Accountability" title="Audit log">Every content change, review decision, upload and role change is recorded.</PageHeader>
      <Select className="mb-4 max-w-xs" value={type} onChange={(e) => setType(e.target.value)} aria-label="Filter">
        <option value="">All entities</option>
        {["lessons", "vocabulary_items", "example_sentences", "exercises", "grammar_topics", "roleplay_scenarios", "audio_assets", "users", "organizations"].map((t) => <option key={t}>{t}</option>)}
      </Select>
      {loading && !data ? <Spinner /> : (
        <Card className="divide-y divide-ink-100">
          {!data?.length && <p className="p-6 text-sm text-ink-500">No entries yet.</p>}
          {data?.map((e) => (
            <div key={e.id} className="px-5 py-3 text-sm">
              <button className="flex w-full flex-wrap items-center gap-3 text-start" onClick={() => setOpen(open === e.id ? null : e.id)}>
                <span className="w-40 text-xs text-ink-500">{new Date(e.at).toLocaleString()}</span>
                <span className="font-mono text-xs">{e.action}</span>
                <span>{e.entity_type} #{e.entity_id}</span>
                <span className="ms-auto text-ink-500">{e.actor ?? "system"}</span>
              </button>
              {open === e.id && <pre dir="auto" className="mt-2 max-h-80 overflow-auto rounded-xl bg-ink-950 p-3 text-xs text-ivory-100">{JSON.stringify(e.changes, null, 2)}</pre>}
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
