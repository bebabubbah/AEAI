"use client";

import { useState } from "react";
import { ReviewActions, StatusBadge, useMutation } from "@/components/admin";
import { Ar } from "@/components/arabic";
import { Button, Card, Field, Input, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type V = { id: number; arabic: string; transliteration: string; transliteration_variants: string[]; arabic_variants: string[]; translations: Record<string, string>; part_of_speech: string | null; msa_equivalent: string | null; usage_notes: Record<string, string>; tags: string[]; sense_key: string; status: string };
const empty = { arabic: "", sense_key: "", transliteration: "", transliteration_variants: "", arabic_variants: "", en: "", part_of_speech: "", msa_equivalent: "", note: "", tags: "" };

function toForm(v: V) {
  return { arabic: v.arabic, sense_key: v.sense_key, transliteration: v.transliteration, transliteration_variants: v.transliteration_variants.join(", "),
    arabic_variants: v.arabic_variants.join("، "), en: v.translations.en ?? "", part_of_speech: v.part_of_speech ?? "", msa_equivalent: v.msa_equivalent ?? "",
    note: v.usage_notes.en ?? "", tags: v.tags.join(", ") };
}
const split = (s: string) => s.split(/[,،]/).map((x) => x.trim()).filter(Boolean);

export default function LexiconAdmin() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const qs = new URLSearchParams({ limit: "300" }); if (q) qs.set("q", q); if (status) qs.set("status_filter", status);
  const { data, loading, reload } = useApi<{ items: V[]; total: number }>(`/admin/content/vocabulary?${qs}`);
  const [editing, setEditing] = useState<V | null>(null);
  const [f, setF] = useState(empty);
  const m = useMutation();
  const save = async () => {
    const body = { arabic: f.arabic, sense_key: f.sense_key, transliteration: f.transliteration, transliteration_variants: split(f.transliteration_variants),
      arabic_variants: split(f.arabic_variants), translations: { en: f.en }, part_of_speech: f.part_of_speech || null, msa_equivalent: f.msa_equivalent || null,
      usage_notes: f.note ? { en: f.note } : {}, tags: split(f.tags) };
    const ok = await m.run(() => editing ? api.patch(`/admin/content/vocabulary/${editing.id}`, body) : api.post("/admin/content/vocabulary", body), "Saved");
    if (ok) { setEditing(null); setF(empty); reload(); }
  };
  const set = (k: keyof typeof empty) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Lexicon" title="Vocabulary & spellings">The lexicon powers lessons, transliteration, the writing analyser and the tutor. Record every common spelling as a variant.</PageHeader>
      <Card className="space-y-4 p-6">
        <h2 className="text-lg">{editing ? `Edit “${editing.arabic}”` : "Add an entry"}</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Arabic"><Input dir="rtl" lang="ar" value={f.arabic} onChange={set("arabic")} /></Field>
          <Field label="Transliteration (Al Ramsa scheme)"><Input value={f.transliteration} onChange={set("transliteration")} /></Field>
          <Field label="English meaning"><Input value={f.en} onChange={set("en")} /></Field>
          <Field label="Latin spelling variants" hint="comma-separated, e.g. sh7alak, shhalak"><Input value={f.transliteration_variants} onChange={set("transliteration_variants")} /></Field>
          <Field label="Arabic spelling variants"><Input dir="rtl" value={f.arabic_variants} onChange={set("arabic_variants")} /></Field>
          <Field label="MSA equivalent"><Input dir="rtl" value={f.msa_equivalent} onChange={set("msa_equivalent")} /></Field>
          <Field label="Part of speech"><Input value={f.part_of_speech} onChange={set("part_of_speech")} /></Field>
          <Field label="Tags"><Input value={f.tags} onChange={set("tags")} /></Field>
          <Field label="Sense key" hint="Only to distinguish homographs"><Input value={f.sense_key} onChange={set("sense_key")} /></Field>
        </div>
        <Field label="Usage note"><Input value={f.note} onChange={set("note")} /></Field>
        <m.Messages />
        <div className="flex gap-2"><Button onClick={save} loading={m.busy} disabled={!f.arabic || !f.transliteration || !f.en}>{editing ? "Save changes" : "Add entry"}</Button>{editing && <Button variant="ghost" onClick={() => { setEditing(null); setF(empty); }}>Cancel</Button>}</div>
        {editing && (editing.status === "approved" || editing.status === "published") && <p className="text-xs text-saffron-700">Editing reviewed language returns the entry to “awaiting review”.</p>}
      </Card>
      <div className="flex flex-wrap gap-2">
        <Input className="max-w-sm" placeholder="Search Arabic, Latin or English" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-2xl bg-white px-4 ring-1 ring-ink-200" aria-label="Status filter">
          <option value="">All statuses</option>{["draft", "awaiting_review", "approved", "published", "rejected"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <span className="self-center text-sm text-ink-500">{data?.total ?? 0} entries</span>
      </div>
      {loading && !data ? <Spinner /> : (
        <Card className="divide-y divide-ink-100">
          {data?.items.map((v) => (
            <div key={v.id} className="flex flex-wrap items-center gap-3 px-5 py-3">
              <Ar className="w-40 text-xl">{v.arabic}</Ar>
              <span className="translit w-40 text-sm">{v.transliteration}</span>
              <span className="min-w-40 flex-1 text-sm">{v.translations.en}</span>
              <StatusBadge status={v.status} />
              <ReviewActions entity="vocabulary" id={v.id} status={v.status} onDone={reload} />
              <Button size="sm" variant="ghost" onClick={() => { setEditing(v); setF(toForm(v)); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Edit</Button>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
