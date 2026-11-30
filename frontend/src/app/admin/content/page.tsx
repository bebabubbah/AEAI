"use client";

import Link from "next/link";
import { useState } from "react";
import { StatusBadge, useMutation } from "@/components/admin";
import { Badge, Button, Card, ErrorState, Input, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

interface Tree { id: number; slug: string; title: string; levels: { id: number; code: string; title: string; units: { id: number; slug: string; title: string; status: string; lessons: { id: number; slug: string; title: string; status: string; is_free: boolean; exercises: number; vocabulary: number; exercise_status: Record<string, number> }[] }[] }[] }

function NewUnit({ levelId, onDone }: { levelId: number; onDone: () => void }) {
  const [title, setTitle] = useState(""); const [slug, setSlug] = useState("");
  const m = useMutation();
  return (
    <form className="mt-3 flex flex-wrap gap-2" onSubmit={async (e) => { e.preventDefault(); if (await m.run(() => api.post("/admin/content/units", { level_id: levelId, slug, title: { en: title }, position: 99 }))) { setTitle(""); setSlug(""); onDone(); } }}>
      <Input className="!h-9 max-w-52 text-sm" placeholder="New unit title" value={title} onChange={(e) => { setTitle(e.target.value); setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")); }} />
      <Input className="!h-9 max-w-44 text-sm font-mono" placeholder="slug" value={slug} onChange={(e) => setSlug(e.target.value)} />
      <Button size="sm" variant="secondary" loading={m.busy} disabled={!title || !slug}>Add unit</Button>
      {m.error && <p className="w-full text-xs text-coral-600">{m.error}</p>}
    </form>
  );
}

function NewLesson({ unitId, onDone }: { unitId: number; onDone: () => void }) {
  const [title, setTitle] = useState("");
  const m = useMutation();
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return (
    <form className="mt-2 flex gap-2" onSubmit={async (e) => { e.preventDefault(); if (await m.run(() => api.post("/admin/content/lessons", { unit_id: unitId, slug, title: { en: title }, position: 99 }))) { setTitle(""); onDone(); } }}>
      <Input className="!h-9 text-sm" placeholder="New lesson title" value={title} onChange={(e) => setTitle(e.target.value)} />
      <Button size="sm" variant="secondary" loading={m.busy} disabled={!slug}>Add</Button>
      {m.error && <p className="text-xs text-coral-600">{m.error}</p>}
    </form>
  );
}

export default function ContentTree() {
  const { data, error, loading, reload } = useApi<Tree[]>("/admin/tree");
  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Failed"} onRetry={reload} />;
  return (
    <div>
      <PageHeader eyebrow="Curriculum" title="Courses, levels, units & lessons">New content starts as a draft. Language content must be approved by a language reviewer before it is published.</PageHeader>
      {data.map((c) => (
        <div key={c.id} className="space-y-6">
          {c.levels.map((lv) => (
            <Card key={lv.id} className="p-5">
              <h2 className="text-xl">{lv.title} <span className="font-mono text-xs text-ink-400">{lv.code}</span></h2>
              {lv.units.map((u) => (
                <div key={u.id} className="mt-4 rounded-2xl bg-ivory-50 p-4 ring-1 ring-ink-200/70">
                  <p className="font-semibold">{u.title} <span className="font-mono text-xs text-ink-400">{u.slug}</span></p>
                  <ul className="mt-2 divide-y divide-ink-100">
                    {u.lessons.map((l) => (
                      <li key={l.id} className="flex flex-wrap items-center gap-2 py-2">
                        <Link href={`/admin/content/lessons/${l.id}`} className="font-medium text-emerald-800 hover:underline">{l.title}</Link>
                        <StatusBadge status={l.status} />
                        {!l.is_free && <Badge tone="saffron">premium</Badge>}
                        <span className="text-xs text-ink-500">{l.vocabulary} words · {l.exercises} exercises</span>
                      </li>
                    ))}
                  </ul>
                  <NewLesson unitId={u.id} onDone={reload} />
                </div>
              ))}
              <NewUnit levelId={lv.id} onDone={reload} />
            </Card>
          ))}
        </div>
      ))}
    </div>
  );
}
