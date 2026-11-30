"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Badge, Button, Field, Input, Textarea } from "./ui";

export const STATUS_TONE: Record<string, "ink" | "saffron" | "emerald" | "coral" | "sky"> = {
  draft: "ink", awaiting_review: "saffron", approved: "sky", published: "emerald", rejected: "coral",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={STATUS_TONE[status] ?? "ink"}>{status.replace("_", " ")}</Badge>;
}

const ACTIONS: Record<string, { action: string; label: string; reviewer: boolean; variant: "primary" | "secondary" | "danger" }[]> = {
  draft: [{ action: "submit", label: "Submit for review", reviewer: false, variant: "primary" }],
  rejected: [{ action: "submit", label: "Resubmit", reviewer: false, variant: "primary" }],
  awaiting_review: [
    { action: "approve", label: "Approve", reviewer: true, variant: "primary" },
    { action: "reject", label: "Reject", reviewer: true, variant: "danger" },
  ],
  approved: [
    { action: "publish", label: "Publish", reviewer: true, variant: "primary" },
    { action: "reject", label: "Reject", reviewer: true, variant: "danger" },
  ],
  published: [{ action: "unpublish", label: "Unpublish", reviewer: true, variant: "secondary" }],
};

/** Workflow buttons for one item. Reviewer-only actions are hidden from content editors. */
export function ReviewActions({ entity, id, status, onDone, cascade, path }: {
  entity: string; id: number; status: string; onDone: () => void; cascade?: boolean; path?: string;
}) {
  const { me } = useAuth();
  const isReviewer = me?.role === "language_reviewer" || me?.role === "admin";
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const actions = (ACTIONS[status] ?? []).filter((a) => !a.reviewer || isReviewer);
  if (!actions.length) return <span className="text-xs text-ink-500">{status === "awaiting_review" ? "Waiting for a language reviewer" : ""}</span>;
  const run = async (action: string) => {
    setBusy(action); setError(null);
    try {
      await api.post(path ?? `/admin/review/${entity}/${id}`, { action, comment: comment || null, cascade: !!cascade });
      setComment(""); onDone();
    } catch (e) { setError(e instanceof ApiError ? e.message : "Failed"); }
    finally { setBusy(null); }
  };
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {isReviewer && (status === "awaiting_review" || status === "approved") && (
          <Input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Reviewer comment (required to reject)" className="!h-9 max-w-72 text-sm" aria-label="Review comment" />
        )}
        {actions.map((a) => <Button key={a.action} size="sm" variant={a.variant} loading={busy === a.action} onClick={() => run(a.action)}>{a.label}{cascade ? " (with contents)" : ""}</Button>)}
      </div>
      {error && <p className="text-xs text-coral-600">{error}</p>}
    </div>
  );
}

/** Edit a JSON value with validation. */
export function JsonField({ label, value, onChange, hint, rows = 6 }: { label: string; value: unknown; onChange: (v: unknown) => void; hint?: string; rows?: number }) {
  const [text, setText] = useState(() => JSON.stringify(value ?? null, null, 2));
  const [err, setErr] = useState<string | null>(null);
  return (
    <Field label={label} error={err ?? undefined} hint={hint}>
      <Textarea rows={rows} dir="auto" value={text} className="font-mono text-sm"
        onChange={(e) => { setText(e.target.value); try { onChange(JSON.parse(e.target.value)); setErr(null); } catch { setErr("Invalid JSON"); } }} />
    </Field>
  );
}

/** An {"en": "..."} translations map edited as one field per supported language. */
export function I18nField({ label, value, onChange, multiline }: { label: string; value: Record<string, string> | undefined; onChange: (v: Record<string, string>) => void; multiline?: boolean }) {
  const v = value ?? {};
  const Comp = multiline ? Textarea : Input;
  return (
    <Field label={`${label} (English)`}>
      <Comp value={v.en ?? ""} onChange={(e: React.ChangeEvent<HTMLInputElement & HTMLTextAreaElement>) => onChange({ ...v, en: e.target.value })} />
    </Field>
  );
}

export function useMutation() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const run = async <T,>(fn: () => Promise<T>, okMsg?: string): Promise<T | undefined> => {
    setBusy(true); setError(null); setOk(null);
    try { const r = await fn(); if (okMsg) setOk(okMsg); return r; }
    catch (e) {
      if (e instanceof ApiError) {
        const fields = Object.entries(e.fields).map(([k, m]) => `${k}: ${m}`);
        setError(fields.length ? fields.join(" · ") : e.message);
      } else setError("Failed");
    } finally { setBusy(false); }
  };
  const Messages = () => <>{error && <Alert tone="error">{error}</Alert>}{ok && <Alert tone="success">{ok}</Alert>}</>;
  return { busy, error, ok, run, Messages };
}
