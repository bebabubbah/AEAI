"use client";

import { ArrowLeft, ChevronDown, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { I18nField, JsonField, ReviewActions, StatusBadge, useMutation } from "@/components/admin";
import { Ar } from "@/components/arabic";
import { Button, Card, ErrorState, Field, Input, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type Row = Record<string, unknown> & { id: number; status: string };
interface Answer { kind: string; text: string; script: string; feedback: Record<string, string> }
type ExerciseRow = Row & { type: string; key: string | null; instruction: Record<string, string>; payload: Record<string, unknown>; grading: Record<string, unknown>; hints: Record<string, string[]>; explanation: Record<string, string>; skill_tags: string[]; answers: Answer[]; position: number };

const TYPES = ["multiple_choice", "translation", "fill_blank", "sentence_construction", "word_order", "matching", "arabic_spelling", "transliteration_spelling", "listening", "writing", "grammar", "conversation_response"];

function LessonMeta({ lesson, reload }: { lesson: Row; reload: () => void }) {
  const [f, setF] = useState({ ...lesson });
  const m = useMutation();
  const objectives = ((f.objectives as Record<string, string[]>)?.en ?? []).join("\n");
  const save = () => m.run(async () => {
    await api.patch(`/admin/content/lessons/${lesson.id}`, {
      title: f.title, description: f.description, notes: f.notes, objectives: f.objectives,
      difficulty: Number(f.difficulty), estimated_minutes: Number(f.estimated_minutes), xp_reward: Number(f.xp_reward), is_free: !!f.is_free,
    });
    reload();
  }, "Saved");
  return (
    <Card className="space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-xl">Lesson details</h2><StatusBadge status={lesson.status} /></div>
      <I18nField label="Title" value={f.title as Record<string, string>} onChange={(v) => setF({ ...f, title: v })} />
      <I18nField label="Description" value={f.description as Record<string, string>} onChange={(v) => setF({ ...f, description: v })} />
      <Field label="Learning objectives (one per line)"><Textarea value={objectives} onChange={(e) => setF({ ...f, objectives: { en: e.target.value.split("\n").filter(Boolean) } })} /></Field>
      <I18nField label="Lesson notes (Markdown)" multiline value={f.notes as Record<string, string>} onChange={(v) => setF({ ...f, notes: v })} />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field label="Difficulty (1–5)"><Input type="number" min={1} max={5} value={String(f.difficulty)} onChange={(e) => setF({ ...f, difficulty: e.target.value })} /></Field>
        <Field label="Minutes"><Input type="number" value={String(f.estimated_minutes)} onChange={(e) => setF({ ...f, estimated_minutes: e.target.value })} /></Field>
        <Field label="XP reward"><Input type="number" value={String(f.xp_reward)} onChange={(e) => setF({ ...f, xp_reward: e.target.value })} /></Field>
        <label className="flex items-center gap-2 pt-7 text-sm"><input type="checkbox" checked={!!f.is_free} onChange={(e) => setF({ ...f, is_free: e.target.checked })} className="accent-emerald-700" /> Free lesson</label>
      </div>
      <m.Messages />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button onClick={save} loading={m.busy}>Save lesson</Button>
        <ReviewActions entity="lessons" id={lesson.id} status={lesson.status} onDone={reload} cascade />
      </div>
    </Card>
  );
}

function VocabSection({ lesson, reload }: { lesson: Row; reload: () => void }) {
  const ids = (lesson.vocabulary_ids as number[]) ?? [];
  const all = useApi<{ items: Row[] }>("/admin/content/vocabulary?limit=500");
  const [add, setAdd] = useState("");
  const m = useMutation();
  const byId = Object.fromEntries((all.data?.items ?? []).map((v) => [v.id, v]));
  const setIds = (next: number[]) => m.run(async () => { await api.patch(`/admin/content/lessons/${lesson.id}`, { vocabulary_ids: next }); reload(); });
  return (
    <Card className="p-6">
      <div className="mb-3 flex items-center justify-between"><h2 className="text-xl">Vocabulary ({ids.length})</h2><Link href="/admin/vocabulary" className="text-sm text-emerald-700 hover:underline">Open lexicon</Link></div>
      <ul className="divide-y divide-ink-100">
        {ids.map((id) => { const v = byId[id]; return (
          <li key={id} className="flex items-center gap-3 py-2">
            <Ar className="text-xl">{String(v?.arabic ?? id)}</Ar><span className="translit text-sm">{String(v?.transliteration ?? "")}</span>
            <span className="flex-1 text-sm text-ink-600">{(v?.translations as Record<string, string>)?.en}</span>
            {v && <StatusBadge status={v.status} />}
            <button aria-label="Remove" onClick={() => setIds(ids.filter((x) => x !== id))} className="p-1 text-ink-400 hover:text-coral-600"><Trash2 className="size-4" /></button>
          </li>
        ); })}
      </ul>
      <div className="mt-3 flex gap-2">
        <Select value={add} onChange={(e) => setAdd(e.target.value)} aria-label="Add vocabulary">
          <option value="">Add a lexicon entry…</option>
          {(all.data?.items ?? []).filter((v) => !ids.includes(v.id)).map((v) => <option key={v.id} value={v.id}>{String(v.arabic)} · {String(v.transliteration)} · {(v.translations as Record<string, string>).en}</option>)}
        </Select>
        <Button variant="secondary" disabled={!add} loading={m.busy} onClick={() => { setIds([...ids, Number(add)]); setAdd(""); }}>Add</Button>
      </div>
      {m.error && <p className="mt-2 text-sm text-coral-600">{m.error}</p>}
    </Card>
  );
}

function ExamplesSection({ lessonId }: { lessonId: number }) {
  const { data, reload } = useApi<{ items: Row[] }>(`/admin/content/examples?parent_id=${lessonId}`);
  const [draft, setDraft] = useState({ arabic: "", transliteration: "", en: "", speaker: "" });
  const m = useMutation();
  return (
    <Card className="p-6">
      <h2 className="mb-3 text-xl">Example sentences</h2>
      <ul className="divide-y divide-ink-100">
        {data?.items.map((e) => (
          <li key={e.id} className="flex flex-wrap items-center gap-3 py-3">
            {e.speaker ? <span className="text-xs font-bold text-ink-500">{String(e.speaker)}</span> : null}
            <Ar className="text-xl">{String(e.arabic)}</Ar>
            <span className="translit text-sm">{String(e.transliteration)}</span>
            <span className="flex-1 text-sm text-ink-600">{(e.translations as Record<string, string>).en}</span>
            <StatusBadge status={e.status} />
            <ReviewActions entity="examples" id={e.id} status={e.status} onDone={reload} />
            <button aria-label="Delete" onClick={() => m.run(async () => { await api.del(`/admin/content/examples/${e.id}`); reload(); })} className="p-1 text-ink-400 hover:text-coral-600"><Trash2 className="size-4" /></button>
          </li>
        ))}
      </ul>
      <form className="mt-4 grid gap-2 sm:grid-cols-[1fr_1fr_1fr_5rem_auto]" onSubmit={async (ev) => { ev.preventDefault();
        if (await m.run(() => api.post("/admin/content/examples", { lesson_id: lessonId, arabic: draft.arabic, transliteration: draft.transliteration, translations: { en: draft.en }, speaker: draft.speaker || null, position: (data?.items.length ?? 0) }))) { setDraft({ arabic: "", transliteration: "", en: "", speaker: "" }); reload(); } }}>
        <Input dir="rtl" lang="ar" placeholder="العربية" value={draft.arabic} onChange={(e) => setDraft({ ...draft, arabic: e.target.value })} />
        <Input placeholder="Transliteration" value={draft.transliteration} onChange={(e) => setDraft({ ...draft, transliteration: e.target.value })} />
        <Input placeholder="English" value={draft.en} onChange={(e) => setDraft({ ...draft, en: e.target.value })} />
        <Input placeholder="A/B" value={draft.speaker} maxLength={8} onChange={(e) => setDraft({ ...draft, speaker: e.target.value })} />
        <Button type="submit" variant="secondary" loading={m.busy} disabled={!draft.arabic || !draft.transliteration || !draft.en} icon={<Plus className="size-4" />}>Add</Button>
      </form>
      {m.error && <p className="mt-2 text-sm text-coral-600">{m.error}</p>}
    </Card>
  );
}

function AnswersEditor({ answers, onChange }: { answers: Answer[]; onChange: (a: Answer[]) => void }) {
  const set = (i: number, patch: Partial<Answer>) => onChange(answers.map((a, k) => (k === i ? { ...a, ...patch } : a)));
  return (
    <Field label="Answer key" hint="canonical = model answer · accepted = also correct · spelling_variant = accepted spelling · known_error = common mistake with feedback. Use script 'id' for option ids.">
      <div className="space-y-2">
        {answers.map((a, i) => (
          <div key={i} className="grid gap-2 sm:grid-cols-[10rem_1fr_6rem_1fr_auto]">
            <Select value={a.kind} onChange={(e) => set(i, { kind: e.target.value })} className="!h-10 text-sm">{["canonical", "accepted", "spelling_variant", "known_error"].map((k) => <option key={k}>{k}</option>)}</Select>
            <Input dir="auto" value={a.text} onChange={(e) => set(i, { text: e.target.value })} className="!h-10" placeholder="Answer" />
            <Select value={a.script} onChange={(e) => set(i, { script: e.target.value })} className="!h-10 text-sm">{["ar", "latn", "en", "id"].map((k) => <option key={k}>{k}</option>)}</Select>
            <Input value={a.feedback?.en ?? ""} onChange={(e) => set(i, { feedback: { en: e.target.value } })} className="!h-10 text-sm" placeholder="Feedback (optional)" />
            <button type="button" aria-label="Remove answer" onClick={() => onChange(answers.filter((_, k) => k !== i))} className="p-2 text-ink-400 hover:text-coral-600"><Trash2 className="size-4" /></button>
          </div>
        ))}
        <Button type="button" size="sm" variant="ghost" icon={<Plus className="size-4" />} onClick={() => onChange([...answers, { kind: "accepted", text: "", script: "ar", feedback: {} }])}>Add answer</Button>
      </div>
    </Field>
  );
}

function ExerciseEditor({ ex, lessonId, onDone, isNew }: { ex: ExerciseRow; lessonId: number; onDone: () => void; isNew?: boolean }) {
  const [f, setF] = useState<ExerciseRow>(ex);
  const [test, setTest] = useState("");
  const [testResult, setTestResult] = useState<string | null>(null);
  const m = useMutation();
  const body = () => ({
    lesson_id: lessonId, type: f.type, instruction: f.instruction, payload: f.payload, grading: f.grading, hints: f.hints,
    explanation: f.explanation, skill_tags: f.skill_tags, position: f.position, answers: f.answers.filter((a) => a.text.trim()),
  });
  const save = () => m.run(async () => { if (isNew) await api.post("/admin/content/exercises", body()); else await api.patch(`/admin/content/exercises/${ex.id}`, body()); onDone(); }, "Saved");
  const runTest = async () => {
    let resp: unknown;
    try { resp = JSON.parse(test); } catch { resp = { text: test }; }
    try { const r = await api.post<{ verdict: string; message: string }>(`/admin/content/exercises/${ex.id}/test`, resp); setTestResult(`${r.verdict}: ${r.message}`); }
    catch (e) { setTestResult(String((e as Error).message)); }
  };
  return (
    <div className="space-y-4 rounded-2xl bg-ivory-50 p-4 ring-1 ring-ink-200/70">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Type"><Select value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })}>{TYPES.map((t) => <option key={t}>{t}</option>)}</Select></Field>
        <Field label="Skill tags (comma-separated)"><Input value={f.skill_tags.join(", ")} onChange={(e) => setF({ ...f, skill_tags: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })} /></Field>
      </div>
      <I18nField label="Instruction" value={f.instruction} onChange={(v) => setF({ ...f, instruction: v })} />
      <JsonField label="Payload (shown to learners, never include answers)" value={f.payload} onChange={(v) => setF({ ...f, payload: v as Record<string, unknown> })} rows={8} />
      <JsonField label="Grading config (private: matching pairs, writing rubric)" value={f.grading} onChange={(v) => setF({ ...f, grading: v as Record<string, unknown> })} rows={4} />
      <AnswersEditor answers={f.answers} onChange={(answers) => setF({ ...f, answers })} />
      <Field label="Hints (one per line, shown progressively)"><Textarea rows={2} value={(f.hints.en ?? []).join("\n")} onChange={(e) => setF({ ...f, hints: { en: e.target.value.split("\n").filter(Boolean) } })} /></Field>
      <I18nField label="Explanation" multiline value={f.explanation} onChange={(v) => setF({ ...f, explanation: v })} />
      <m.Messages />
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={save} loading={m.busy}>{isNew ? "Create exercise" : "Save exercise"}</Button>
        {!isNew && <ReviewActions entity="exercises" id={ex.id} status={ex.status} onDone={onDone} />}
        {!isNew && <Button variant="ghost" size="sm" onClick={() => m.run(async () => { if (confirm("Delete this exercise?")) { await api.del(`/admin/content/exercises/${ex.id}`); onDone(); } })}>Delete</Button>}
      </div>
      {!isNew && (
        <div className="flex flex-wrap items-center gap-2 border-t border-ink-200/70 pt-3">
          <Input dir="auto" className="!h-10 max-w-md text-sm" placeholder='Test a response: text, or JSON like {"option_id":"a"}' value={test} onChange={(e) => setTest(e.target.value)} />
          <Button size="sm" variant="secondary" onClick={runTest} disabled={!test}>Test grading</Button>
          {testResult && <span className="text-sm text-ink-700">{testResult}</span>}
        </div>
      )}
    </div>
  );
}

function ExercisesSection({ lessonId }: { lessonId: number }) {
  const { data, reload } = useApi<{ items: ExerciseRow[] }>(`/admin/content/exercises?parent_id=${lessonId}`);
  const [open, setOpen] = useState<number | "new" | null>(null);
  const blank: ExerciseRow = { id: 0, status: "draft", type: "translation", key: null, instruction: { en: "" }, payload: {}, grading: {}, hints: {}, explanation: {}, skill_tags: [], answers: [{ kind: "canonical", text: "", script: "ar", feedback: {} }], position: data?.items.length ?? 0 };
  return (
    <Card className="p-6">
      <div className="mb-3 flex items-center justify-between"><h2 className="text-xl">Exercises ({data?.items.length ?? 0})</h2><Button size="sm" variant="secondary" icon={<Plus className="size-4" />} onClick={() => setOpen("new")}>New exercise</Button></div>
      {open === "new" && <ExerciseEditor ex={blank} lessonId={lessonId} isNew onDone={() => { setOpen(null); reload(); }} />}
      <ul className="mt-2 divide-y divide-ink-100">
        {data?.items.map((ex) => (
          <li key={ex.id} className="py-2">
            <button className="flex w-full items-center gap-3 text-start" onClick={() => setOpen(open === ex.id ? null : ex.id)} aria-expanded={open === ex.id}>
              <span className="w-8 text-xs tabular-nums text-ink-400">{ex.position + 1}</span>
              <span className="w-44 shrink-0 font-mono text-xs text-ink-600">{ex.type}</span>
              <span className="flex-1 truncate text-sm">{ex.instruction.en}{ex.payload.generated ? " (generated)" : ""}</span>
              <StatusBadge status={ex.status} />
              <ChevronDown className={`size-4 transition ${open === ex.id ? "rotate-180" : ""}`} />
            </button>
            {open === ex.id && <div className="mt-3"><ExerciseEditor ex={ex} lessonId={lessonId} onDone={reload} /></div>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export default function LessonEditor() {
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload } = useApi<Row>(`/admin/content/lessons/${id}`);
  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Not found"} onRetry={reload} />;
  return (
    <div className="space-y-6">
      <Link href="/admin/content" className="inline-flex items-center gap-1.5 text-sm text-ink-600 hover:text-ink-900"><ArrowLeft className="size-4" /> Curriculum</Link>
      <PageHeader eyebrow={`Lesson · ${String(data.slug)}`} title={(data.title as Record<string, string>).en} actions={<Link href={`/learn/${data.id}`} className="text-sm font-medium text-emerald-700 hover:underline">Preview as learner →</Link>} />
      <LessonMeta key={String(data.updated_at)} lesson={data} reload={reload} />
      <VocabSection lesson={data} reload={reload} />
      <ExamplesSection lessonId={data.id} />
      <ExercisesSection lessonId={data.id} />
    </div>
  );
}
