"use client";

import { CalendarClock, CheckCircle2, Repeat } from "lucide-react";
import { ButtonLink, Card, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { MixedText } from "@/components/markdown";
import { useApi } from "@/lib/hooks";
import type { GradeResult } from "@/lib/types";

interface Summary { due: number; total_in_queue: number; mastered: number; next_due_at: string | null }
interface Mistake { exercise_id: number; type: string; instruction: string; your_answer: Record<string, unknown>; feedback: GradeResult; at: string }

function answerText(a: Record<string, unknown>): string {
  if (typeof a.text === "string") return a.text;
  if (Array.isArray(a.tokens)) return (a.tokens as string[]).join(" ");
  if (typeof a.option_id === "string") return `option ${a.option_id}`;
  return "–";
}

export default function ReviewPage() {
  const summary = useApi<Summary>("/review/summary");
  const mistakes = useApi<Mistake[]>("/progress/mistakes?limit=12");
  if (summary.loading) return <Spinner />;
  if (summary.error || !summary.data) return <ErrorState message={summary.error?.message ?? "Couldn't load review."} onRetry={summary.reload} />;
  const s = summary.data;
  return (
    <div>
      <PageHeader eyebrow="Spaced review" title="Review">Items you got wrong come back at growing intervals until they stick.</PageHeader>
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-6"><Repeat className="size-5 text-emerald-700" /><p className="mt-3 font-display text-4xl font-semibold">{s.due}</p><p className="text-sm text-ink-600">due now</p></Card>
        <Card className="p-6"><CalendarClock className="size-5 text-saffron-600" /><p className="mt-3 font-display text-4xl font-semibold">{s.total_in_queue}</p><p className="text-sm text-ink-600">in your queue{s.next_due_at && !s.due ? ` · next ${new Date(s.next_due_at).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" })}` : ""}</p></Card>
        <Card className="p-6"><CheckCircle2 className="size-5 text-sky-700" /><p className="mt-3 font-display text-4xl font-semibold">{s.mastered}</p><p className="text-sm text-ink-600">mastered</p></Card>
      </div>
      <div className="mt-6">
        {s.due > 0 ? <ButtonLink href="/review/session" size="lg">Start review ({Math.min(s.due, 10)})</ButtonLink>
          : <p className="text-ink-600">Nothing is due right now. Complete lessons, and anything you miss will appear here.</p>}
      </div>
      {mistakes.data && mistakes.data.length > 0 && (
        <section className="mt-12">
          <h2 className="mb-4 text-xl">Recent corrections</h2>
          <Card className="divide-y divide-ink-100">
            {mistakes.data.map((m, i) => (
              <div key={i} className="grid gap-2 p-4 sm:grid-cols-[1fr_1fr]">
                <div><p className="text-sm font-medium text-ink-800"><MixedText>{m.instruction}</MixedText></p><p className="text-xs text-ink-500">{new Date(m.at).toLocaleDateString()}</p></div>
                <div className="text-sm">
                  <p><span className="text-ink-500">You: </span><bdi dir="auto" className="text-coral-700">{answerText(m.your_answer)}</bdi></p>
                  {m.feedback.expected?.[0] && m.feedback.expected[0].script !== "id" && <p><span className="text-ink-500">Answer: </span><bdi dir="auto" className="font-medium text-emerald-800">{m.feedback.expected[0].text}</bdi></p>}
                </div>
              </div>
            ))}
          </Card>
        </section>
      )}
    </div>
  );
}
