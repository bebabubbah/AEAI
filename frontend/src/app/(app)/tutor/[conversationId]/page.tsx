"use client";

import clsx from "clsx";
import { ArrowLeft, Bot, Cpu, Lightbulb, SendHorizonal, SkipForward } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Ar, Phrase } from "@/components/arabic";
import { ArabicKeyboard, deleteAtCaret, insertAtCaret } from "@/components/arabic-keyboard";
import { AudioPlayer } from "@/components/audio";
import { Corrections } from "@/components/corrections";
import { ExerciseRenderer, Feedback, type Response } from "@/components/exercises";
import { Markdown, MixedText } from "@/components/markdown";
import { Alert, Badge, Button, Card, ErrorState, ReviewBadge, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import type { Conversation, Exercise, TutorBlock, TutorMessageT } from "@/lib/types";

function InlineExercise({ exercise, onSubmit, answered }: { exercise: Exercise; onSubmit: (r: Response) => void; answered: boolean }) {
  const [resp, setResp] = useState<Response>(null);
  return (
    <div className="rounded-2xl bg-white p-4 ring-1 ring-ink-200/70">
      <p className="mb-3 font-medium"><MixedText>{exercise.instruction}</MixedText></p>
      <ExerciseRenderer exercise={exercise} onChange={setResp} disabled={answered} result={null} />
      {!answered && <Button className="mt-4" size="sm" disabled={!resp} onClick={() => onSubmit(resp)}>Check answer</Button>}
    </div>
  );
}

function Block({ b, onAnswer, answered, onScenario }: { b: TutorBlock; onAnswer: (r: Response) => void; answered: boolean; onScenario: (id: number) => void }) {
  switch (b.type) {
    case "text": return <p className="leading-relaxed"><MixedText>{b.text}</MixedText></p>;
    case "notice":
      return <Alert tone={b.level === "unverified" ? "warning" : "info"} title={b.level === "culture" ? "Cultural note" : undefined}>{b.text}</Alert>;
    case "arabic":
      return (
        <div className="rounded-2xl bg-emerald-50/70 p-4 ring-1 ring-emerald-100">
          {b.label && <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-emerald-800">{b.label}</p>}
          <div className="flex items-start justify-between gap-3">
            <Phrase arabic={b.arabic} transliteration={b.transliteration} translation={b.translation} />
            <AudioPlayer audio={null} text={b.arabic} compact />
          </div>
          {b.verified === false && <div className="mt-2"><ReviewBadge verified={false} compact /></div>}
        </div>
      );
    case "lexicon":
      return (
        <div className="grid gap-2 sm:grid-cols-2">
          {b.entries.map((e) => (
            <div key={`${e.kind}${e.id}`} className="rounded-2xl bg-white p-3 ring-1 ring-ink-200/70">
              <Phrase arabic={e.arabic} transliteration={e.transliteration} translation={e.meaning} size="sm" />
            </div>
          ))}
        </div>
      );
    case "grammar":
      return <div className="rounded-2xl bg-white p-4 ring-1 ring-ink-200/70"><p className="font-semibold">{b.title}</p><Markdown>{b.markdown}</Markdown></div>;
    case "corrections":
      return <div className="rounded-2xl bg-white p-4 ring-1 ring-ink-200/70"><Corrections tokens={b.tokens} items={b.items} /></div>;
    case "scenario":
      return (
        <div className="rounded-2xl bg-ink-950 p-5 text-ivory-50">
          <p className="text-xs font-semibold uppercase tracking-wider text-saffron-300">Scene</p>
          <p className="mt-1 font-display text-xl">{b.title}</p>
          <p className="mt-2 text-sm text-ivory-200/90">{b.setting}</p>
          <p className="mt-2 text-sm"><span className="text-ivory-200/70">The tutor plays:</span> {b.role}</p>
          <p className="text-sm"><span className="text-ivory-200/70">Your goal:</span> {b.goal}</p>
          {!b.verified && <p className="mt-3 text-xs text-saffron-300">Dialogue awaiting native-speaker review.</p>}
        </div>
      );
    case "scenario_suggestions":
      return <div className="flex flex-wrap gap-2">{b.items.map((s) => <Button key={s.id} size="sm" variant="secondary" onClick={() => onScenario(s.id)}>{s.title}</Button>)}</div>;
    case "weaknesses":
      return <div className="flex flex-wrap gap-2">{b.items.map((w) => <Badge key={w.skill} tone="coral">{w.label} · {w.errors} misses</Badge>)}</div>;
    case "exercise":
      return <div><p className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-500">Question {b.index} of {b.total}</p><InlineExercise exercise={b.exercise} onSubmit={onAnswer} answered={answered} /></div>;
    case "grade":
      return <Feedback result={b.result} exercise={{ id: b.exercise_id, type: "", instruction: "", payload: {}, hint_count: 0, skill_tags: [], difficulty: 1, points: 0, audio: null, review: { status: "", verified: true } }} />;
    case "llm":
      return (
        <div className="rounded-2xl border border-dashed border-sky-600/30 bg-sky-50/60 p-4">
          <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-sky-700"><Cpu className="size-3.5" /> Extra explanation from a local language model ({b.model}). Not Al Ramsa-verified.</p>
          <p className="whitespace-pre-line text-sm leading-relaxed text-ink-800"><MixedText>{b.text}</MixedText></p>
          {b.unverified_arabic.length > 0 && <p className="mt-2 text-xs text-saffron-700">Unverified Arabic in this explanation: <bdi lang="ar" className="font-arabic">{b.unverified_arabic.join("، ")}</bdi></p>}
        </div>
      );
  }
}

export default function ConversationPage() {
  const { conversationId } = useParams<{ conversationId: string }>();
  const { data, error, loading, reload, setData } = useApi<Conversation>(`/tutor/conversations/${conversationId}`);
  const { me } = useAuth();
  const router = useRouter();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [usage, setUsage] = useState<{ used_today: number; daily_limit: number } | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [data?.messages?.length]);

  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Conversation not found."} onRetry={reload} />;
  const messages = data.messages ?? [];
  const isScene = data.mode === "roleplay" || data.mode === "conversation";
  const isCoach = data.mode === "revision_coach";
  const lastTutor = [...messages].reverse().find((m) => m.role === "tutor");
  const pendingExercise = isCoach && !data.completed && lastTutor?.data.blocks?.some((b) => b.type === "exercise");

  const send = async (body: { text?: string; response?: Response; action?: "hint" | "skip" }) => {
    setSending(true);
    setErr(null);
    try {
      const r = await api.post<{ user_message: TutorMessageT; tutor_message: TutorMessageT; conversation: Conversation; usage: { used_today: number; daily_limit: number } }>(
        `/tutor/conversations/${conversationId}/messages`, { text: body.text ?? "", response: body.response ?? null, action: body.action ?? null });
      setData((d) => d && { ...d, ...r.conversation, messages: [...(d.messages ?? []), r.user_message, r.tutor_message] });
      setUsage(r.usage);
      setText("");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Couldn't send.");
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  };

  const startScenario = async (id: number) => {
    const c = await api.post<Conversation>("/tutor/conversations", { mode: "conversation", scenario_id: id });
    router.push(`/tutor/${c.id}`);
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col">
      <div className="mb-4 flex items-center gap-3">
        <Link href="/tutor" aria-label="Back to tutor" className="grid size-10 place-items-center rounded-full hover:bg-ink-100"><ArrowLeft className="size-5" /></Link>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-2xl">{data.title}</h1>
          <p className="text-xs text-ink-500">Al Ramsa Tutor{data.completed ? " · completed" : ""}{usage ? ` · ${usage.used_today}/${usage.daily_limit} messages today` : ""}</p>
        </div>
      </div>

      <div className="space-y-5 pb-4" aria-live="polite">
        {messages.map((m, idx) => m.role === "user" ? (
          <div key={m.id} className="flex justify-end">
            <div dir="auto" className="max-w-[85%] rounded-3xl rounded-ee-md bg-emerald-700 px-5 py-3 text-lg text-ivory-50">
              {/[؀-ۿ]/.test(m.content) ? <Ar>{m.content}</Ar> : m.content}
            </div>
          </div>
        ) : (
          <div key={m.id} className="flex items-start gap-3">
            <span className="mt-1 grid size-9 shrink-0 place-items-center rounded-full bg-ink-950 text-saffron-300"><Bot className="size-4" /></span>
            <Card className="min-w-0 flex-1 space-y-3 rounded-ss-md p-4 sm:p-5">
              {(m.data.blocks ?? [{ type: "text", text: m.content } as TutorBlock]).map((b, i) => (
                <Block key={i} b={b} onScenario={startScenario}
                  answered={idx !== messages.length - 1 || !!data.completed}
                  onAnswer={(r) => send({ response: r })} />
              ))}
              {m.data.provider && <p className="text-[0.7rem] text-ink-400">{m.data.provider === "aeai-baseline" ? "Al Ramsa curriculum-grounded tutor" : m.data.provider}</p>}
            </Card>
          </div>
        ))}
        {sending && <div className="ms-12 flex gap-1.5 py-2" aria-label="Tutor is replying">{[0, 1, 2].map((i) => <span key={i} className="size-2 animate-bounce rounded-full bg-ink-300" style={{ animationDelay: `${i * 120}ms` }} />)}</div>}
        <div ref={endRef} />
      </div>

      {err && <Alert tone="error" className="mb-3">{err}</Alert>}

      {!pendingExercise && !(isCoach && data.completed) && (
        <div className="sticky bottom-20 rounded-3xl bg-white p-3 shadow-lift ring-1 ring-ink-200/70 lg:bottom-4">
          <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) send({ text }); }} className="flex items-end gap-2">
            <textarea ref={inputRef} dir="auto" rows={1} value={text} onChange={(e) => setText(e.target.value)} disabled={sending}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (text.trim()) send({ text }); } }}
              placeholder={data.mode === "teacher" ? "Ask a question, e.g. How do I say thank you?" : me?.preferences.script_preference === "latin" ? "Write in Latin letters or Arabic…" : "اكتب هنا… or write in Latin letters"}
              className="max-h-40 min-h-12 flex-1 resize-none rounded-2xl bg-ivory-50 px-4 py-3 text-lg focus:outline-none focus:ring-2 focus:ring-emerald-500" aria-label="Message" />
            <Button type="submit" disabled={!text.trim()} loading={sending} aria-label="Send" className="size-12 !px-0"><SendHorizonal className="size-5" /></Button>
          </form>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1">
            <ArabicKeyboard
              onKey={(ch) => { const [v, p] = insertAtCaret(inputRef.current, text, ch); setText(v); requestAnimationFrame(() => inputRef.current?.setSelectionRange(p, p)); }}
              onBackspace={() => { const [v, p] = deleteAtCaret(inputRef.current, text); setText(v); requestAnimationFrame(() => inputRef.current?.setSelectionRange(p, p)); }}
            />
            {isScene && !data.completed && (
              <div className="flex gap-1">
                <button type="button" onClick={() => send({ action: "hint" })} disabled={sending} className={clsx("inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-medium text-ink-600 ring-1 ring-ink-200 hover:bg-ink-100")}><Lightbulb className="size-3.5" /> Hint</button>
                <button type="button" onClick={() => send({ action: "skip" })} disabled={sending} className="inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-medium text-ink-600 ring-1 ring-ink-200 hover:bg-ink-100"><SkipForward className="size-3.5" /> Show answer</button>
              </div>
            )}
          </div>
        </div>
      )}
      {isCoach && pendingExercise && (
        <button onClick={() => send({ action: "hint" })} disabled={sending} className="mx-auto mb-4 inline-flex items-center gap-1 text-sm text-ink-600 hover:text-ink-900"><Lightbulb className="size-4" /> I need a hint</button>
      )}
    </div>
  );
}
