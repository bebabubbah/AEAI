"use client";

import { useState } from "react";
import { ReviewActions, StatusBadge, useMutation } from "@/components/admin";
import { Alert, Button, Card, Field, Input, PageHeader, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type Asset = { id: number; original_filename: string; mime_type: string; size_bytes: number; speaker_label: string | null; speaker_is_native_emirati: boolean; license: string; transcript_arabic: string | null; status: string; created_at: string };

export default function AudioAdmin() {
  const { data, reload } = useApi<Asset[]>("/admin/audio");
  const [file, setFile] = useState<File | null>(null);
  const [f, setF] = useState({ license: "", speaker_label: "", native: true, transcript: "", source: "", attach_to: "", attach_id: "", consent: false });
  const m = useMutation();
  const upload = async () => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file); fd.append("license", f.license); fd.append("consent_confirmed", String(f.consent));
    if (f.speaker_label) fd.append("speaker_label", f.speaker_label);
    fd.append("speaker_is_native_emirati", String(f.native));
    if (f.transcript) fd.append("transcript_arabic", f.transcript);
    if (f.source) fd.append("source_notes", f.source);
    if (f.attach_to && f.attach_id) { fd.append("attach_to", f.attach_to); fd.append("attach_id", f.attach_id); }
    if (await m.run(() => api.upload("/admin/audio", fd), "Uploaded")) { setFile(null); reload(); }
  };
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Audio" title="Native-speaker recordings">Recordings must be made with the speaker&apos;s informed consent and with rights for Al Ramsa to use them. Use a pseudonymous speaker label, not a real name.</PageHeader>
      <Card className="space-y-4 p-6">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Audio file (MP3, WAV, OGG, WebM, M4A · max 10 MB)"><input type="file" accept="audio/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm" /></Field>
          <Field label="Licence / usage rights"><Input value={f.license} onChange={(e) => setF({ ...f, license: e.target.value })} placeholder="e.g. Al Ramsa recording agreement v1" /></Field>
          <Field label="Speaker label"><Input value={f.speaker_label} onChange={(e) => setF({ ...f, speaker_label: e.target.value })} placeholder="e.g. Speaker 03 (Abu Dhabi, F)" /></Field>
          <Field label="Arabic transcript"><Input dir="rtl" value={f.transcript} onChange={(e) => setF({ ...f, transcript: e.target.value })} /></Field>
          <Field label="Attach to"><Select value={f.attach_to} onChange={(e) => setF({ ...f, attach_to: e.target.value })}><option value="">Nothing (yet)</option><option value="vocabulary">Vocabulary entry</option><option value="examples">Example sentence</option><option value="exercises">Exercise</option></Select></Field>
          <Field label="Item id"><Input value={f.attach_id} onChange={(e) => setF({ ...f, attach_id: e.target.value.replace(/\D/g, "") })} /></Field>
        </div>
        <Field label="Source notes"><Input value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} /></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.native} onChange={(e) => setF({ ...f, native: e.target.checked })} className="accent-emerald-700" /> Speaker is a native Emirati Arabic speaker</label>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={f.consent} onChange={(e) => setF({ ...f, consent: e.target.checked })} className="mt-0.5 accent-emerald-700" /> I confirm the speaker gave informed consent and Al Ramsa has the right to use this recording under the licence above.</label>
        <m.Messages />
        <Button onClick={upload} loading={m.busy} disabled={!file || !f.license || !f.consent}>Upload recording</Button>
      </Card>
      <Card className="divide-y divide-ink-100">
        {!data?.length && <Alert tone="info" className="m-4">No recordings yet. Until recordings exist, learners see a clearly labelled synthetic preview voice (from their own device) where available.</Alert>}
        {data?.map((a) => (
          <div key={a.id} className="flex flex-wrap items-center gap-3 px-5 py-3">
            <audio controls preload="none" src={`/api/media/audio/${a.id}`} className="h-9" />
            <div className="min-w-48 flex-1 text-sm"><p className="font-medium">{a.original_filename} <span className="text-ink-400">#{a.id}</span></p><p className="text-xs text-ink-500">{a.speaker_label ?? "Unlabelled"} · {a.license} · {(a.size_bytes / 1024).toFixed(0)} KB</p></div>
            <StatusBadge status={a.status} />
            <ReviewActions entity="audio" id={a.id} status={a.status} onDone={reload} path={`/admin/audio/${a.id}/review`} />
            <Button size="sm" variant="ghost" onClick={() => m.run(async () => { if (confirm("Delete recording?")) { await api.del(`/admin/audio/${a.id}`); reload(); } })}>Delete</Button>
          </div>
        ))}
      </Card>
    </div>
  );
}
