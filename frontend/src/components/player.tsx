"use client";

import { Flame, Lightbulb, RotateCcw, Star, Trophy, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { CompletionResult, Exercise, GradeResult, SessionData } from "@/lib/types";
import { AchievementIcon } from "./achievement-icon";
import { ExerciseRenderer, Feedback, TYPE_LABELS, type Response } from "./exercises";
import { MixedText } from "./markdown";
import { Alert, Badge, Button, ButtonLink, ErrorState, ProgressBar, ReviewBadge, Spinner } from "./ui";

interface QueueItem { exercise: Exercise; retry: boolean }

/**
 * Runs one session (lesson or review). Wrong answers are queued again at the end so the
 * learner leaves having produced every answer correctly at least once; the score and XP
 * use first attempts only.
 */
export function SessionPlayer({ start, exitHref }: { start: () => Promise<SessionData>; exitHref: string }) {
  const { refresh } = useAuth();
  const [session, setSession] = useState<SessionData | null>(null);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [pos, setPos] = useState(0);
  const [response, setResponse] = useState<Response>(null);
  const [result, setResult] = useState<GradeResult | null>(null);
  const [hints, setHints] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fatal, setFatal] = useState<ApiError | null>(null);
  const [done, setDone] = useState<CompletionResult | null>(null);
  const [answeredFirst, setAnsweredFirst] = useState(0);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    start()
      .then((s) => { setSession(s); setQueue(s.exercises.map((exercise) => ({ exercise, retry: false }))); })
      .catch((e) => setFatal(e instanceof ApiError ? e : new ApiError(0, "Couldn't start the session.")));
  }, [start]);

  const current = queue[pos];
  const onChange = useCallback((r: Response) => setResponse(r), []);

  const finish = useCallback(async () => {
    if (!session) return;
    setBusy(true);
    try {
      const r = await api.post<CompletionResult>(`/sessions/${session.session_id}/complete`);
      setDone(r);
      refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save your results.");
    } finally {
      setBusy(false);
    }
  }, [session, refresh]);

  const check = useCallback(async () => {
    if (!session || !current || !response) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.post<GradeResult>(`/sessions/${session.session_id}/attempts`, {
        exercise_id: current.exercise.id, response, hints_used: hints.length,
      });
      setResult(r);
      if (!current.retry) setAnsweredFirst((n) => n + 1);
      if (!r.passed) setQueue((q) => [...q, { exercise: current.exercise, retry: true }]);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't check your answer.");
    } finally {
      setBusy(false);
    }
  }, [session, current, response, hints.length]);

  const next = useCallback(() => {
    if (pos + 1 >= queue.length) {
      finish();
      return;
    }
    setPos((p) => p + 1);
    setResponse(null);
    setResult(null);
    setHints([]);
  }, [pos, queue.length, finish]);

  const hint = async () => {
    if (!current) return;
    try {
      const r = await api.get<{ hint: string }>(`/exercises/${current.exercise.id}/hints/${hints.length}`);
      setHints((h) => [...h, r.hint]);
    } catch {
      /* no more hints */
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Enter" || e.shiftKey || busy) return;
      const target = e.target as HTMLElement;
      if (target.tagName === "TEXTAREA" && (current?.exercise.type === "writing")) return;
      if (result) { e.preventDefault(); next(); } else if (response) { e.preventDefault(); check(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [result, response, busy, next, check, current]);

  if (fatal) {
    return (
      <div className="mx-auto max-w-lg px-5 py-20">
        <ErrorState message={fatal.message} />
        <div className="text-center"><ButtonLink href={fatal.status === 402 ? "/plans" : exitHref} variant="secondary">{fatal.status === 402 ? "See plans" : "Go back"}</ButtonLink></div>
      </div>
    );
  }
  if (!session) return <Spinner label="Preparing your session…" />;
  if (done) return <Results result={done} exitHref={exitHref} />;
  if (!current) return <Spinner />;

  const total = session.exercises.length;
  const ex = current.exercise;
  const hintCount = ex.hint_count;

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col px-4 sm:px-6">
      <div className="sticky top-0 z-10 flex items-center gap-4 bg-ivory-100/95 py-4 backdrop-blur">
        <Link href={exitHref} aria-label="Exit session" className="grid size-10 place-items-center rounded-full text-ink-500 hover:bg-ink-100"><X className="size-5" /></Link>
        <ProgressBar value={answeredFirst} max={total} label="Session progress" />
        <span className="shrink-0 text-sm tabular-nums text-ink-500">{Math.min(answeredFirst + (result ? 0 : 1), total)}/{total}</span>
      </div>

      <div key={pos} className="flex-1 py-6 animate-rise">
        <div className="mb-5 flex flex-wrap items-center gap-2">
          <Badge tone="emerald">{TYPE_LABELS[ex.type] ?? ex.type}</Badge>
          {current.retry && <Badge tone="saffron" icon={<RotateCcw className="size-3" />}>Try again</Badge>}
          <ReviewBadge verified={ex.review.verified} compact />
        </div>
        <h1 className="mb-6 text-2xl sm:text-[1.7rem]"><MixedText>{ex.instruction}</MixedText></h1>
        <ExerciseRenderer key={`${pos}-${ex.id}`} exercise={ex} onChange={onChange} disabled={!!result || busy} result={result} />
        {hints.length > 0 && (
          <div className="mt-5 space-y-2">
            {hints.map((h, i) => <Alert key={i} tone="info"><MixedText>{h}</MixedText></Alert>)}
          </div>
        )}
        {error && <Alert tone="error" className="mt-5">{error}</Alert>}
      </div>

      <div className="sticky bottom-0 -mx-4 border-t border-ink-200/70 bg-ivory-100/95 px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-4 backdrop-blur sm:-mx-6 sm:px-6">
        {result && <div className="mb-4"><Feedback result={result} exercise={ex} /></div>}
        <div className="flex items-center justify-between gap-3">
          {!result && hints.length < hintCount ? (
            <Button variant="ghost" onClick={hint} icon={<Lightbulb className="size-4" />}>Hint{hints.length ? ` (${hintCount - hints.length} left)` : ""}</Button>
          ) : <span />}
          {result ? (
            <Button size="lg" onClick={next} loading={busy} autoFocus>{pos + 1 >= queue.length ? "Finish" : "Continue"}</Button>
          ) : (
            <Button size="lg" onClick={check} disabled={!response} loading={busy}>Check</Button>
          )}
        </div>
      </div>
    </div>
  );
}

function Results({ result, exitHref }: { result: CompletionResult; exitHref: string }) {
  const pct = Math.round(result.score * 100);
  return (
    <div className="mx-auto max-w-2xl px-5 py-12 animate-rise">
      <div className="text-center">
        <div className="mx-auto grid size-20 place-items-center rounded-3xl bg-saffron-500 text-ink-950 shadow-lift animate-pop"><Trophy className="size-9" /></div>
        <p className="eyebrow mt-6">{result.kind === "review" ? "Review complete" : "Lesson complete"}</p>
        <h1 className="mt-2 text-4xl">{pct >= 90 ? "ممتاز! Excellent work" : pct >= 60 ? "زين! Nicely done" : "Good effort. Keep going"}</h1>
        {result.lesson_title && <p className="mt-2 text-ink-600">{result.lesson_title}</p>}
      </div>
      <div className="mt-10 grid grid-cols-3 gap-3 text-center">
        {[
          [Star, `${result.xp_earned}`, "XP earned"],
          [Trophy, `${pct}%`, "First-try score"],
          [Flame, `${result.stats.streak}`, "Day streak"],
        ].map(([Icon, v, l]) => {
          const I = Icon as typeof Star;
          return (
            <div key={l as string} className="rounded-3xl bg-white p-5 ring-1 ring-ink-200/70">
              <I className="mx-auto size-5 text-emerald-700" />
              <p className="mt-2 font-display text-3xl font-semibold tabular-nums">{v as string}</p>
              <p className="text-xs text-ink-500">{l as string}</p>
            </div>
          );
        })}
      </div>
      {result.new_achievements.length > 0 && (
        <div className="mt-8 space-y-2">
          {result.new_achievements.map((a) => (
            <div key={a.code} className="flex items-center gap-3 rounded-2xl bg-saffron-50 p-4 ring-1 ring-saffron-100 animate-pop">
              <AchievementIcon icon={a.icon} earned />
              <div><p className="font-semibold">Achievement unlocked: {a.title}</p><p className="text-sm text-ink-600">{a.description}</p></div>
            </div>
          ))}
        </div>
      )}
      {result.mistakes.length > 0 && (
        <div className="mt-10">
          <h2 className="text-xl">Review your corrections</h2>
          <p className="mt-1 text-sm text-ink-600">These will come back in your review queue so they stick.</p>
          <div className="mt-4 space-y-4">
            {result.mistakes.map((m, i) => m.exercise && (
              <div key={i}>
                <p className="mb-2 text-sm font-medium text-ink-700"><MixedText>{m.exercise.instruction}</MixedText></p>
                <Feedback result={m.feedback} exercise={m.exercise} />
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="mt-10 flex flex-wrap justify-center gap-3">
        <ButtonLink href="/dashboard" size="lg">Continue</ButtonLink>
        <ButtonLink href={exitHref} variant="secondary" size="lg">Back</ButtonLink>
      </div>
    </div>
  );
}
