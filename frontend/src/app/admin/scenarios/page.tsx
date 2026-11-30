"use client";

import { useState } from "react";
import { JsonField, ReviewActions, StatusBadge, useMutation } from "@/components/admin";
import { Button, Card, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type S = { id: number; slug: string; mode: string; title: Record<string, string>; level_code: string; steps: unknown[]; status: string; setting: Record<string, string>; tutor_role: Record<string, string>; learner_goal: Record<string, string>; cultural_notes: Record<string, string>; position: number };

function Editor({ s, onDone }: { s: S; onDone: () => void }) {
  const [steps, setSteps] = useState<unknown>(s.steps);
  const m = useMutation();
  return (
    <div className="mt-3 space-y-3">
      <JsonField label="Steps" value={s.steps} onChange={setSteps} rows={16} hint='Each step: {"tutor": {arabic, transliteration, translations}, "expected": [{"patterns": [...], "reply": {...}}], "hint": {"en"}, "model_answer": {...}}' />
      <m.Messages />
      <Button size="sm" loading={m.busy} onClick={() => m.run(async () => { await api.patch(`/admin/content/scenarios/${s.id}`, { steps }); onDone(); }, "Saved")}>Save steps</Button>
    </div>
  );
}

export default function ScenariosAdmin() {
  const { data, loading, reload } = useApi<{ items: S[] }>("/admin/content/scenarios");
  const [open, setOpen] = useState<number | null>(null);
  if (loading && !data) return <Spinner />;
  return (
    <div>
      <PageHeader eyebrow="Tutor" title="Roleplay & conversation scenarios">Scripted, curriculum-grounded dialogues used by the tutor. Patterns are matched against learner replies in both scripts.</PageHeader>
      <Card className="divide-y divide-ink-100">
        {data?.items.map((s) => (
          <div key={s.id} className="px-5 py-3">
            <div className="flex flex-wrap items-center gap-3">
              <button className="flex-1 text-start font-medium hover:underline" onClick={() => setOpen(open === s.id ? null : s.id)}>{s.title.en} <span className="text-xs text-ink-500">{s.mode} · {s.level_code} · {s.steps.length} steps</span></button>
              <StatusBadge status={s.status} />
              <ReviewActions entity="scenarios" id={s.id} status={s.status} onDone={reload} />
            </div>
            {open === s.id && <Editor s={s} onDone={reload} />}
          </div>
        ))}
      </Card>
    </div>
  );
}
