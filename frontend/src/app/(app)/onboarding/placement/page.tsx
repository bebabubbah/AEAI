"use client";

import clsx from "clsx";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Ar } from "@/components/arabic";
import { Logo } from "@/components/logo";
import { Alert, ButtonLink, Card, ErrorState, ProgressBar, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";

interface Q { id: string; level: string; question: string; options: { id: string; text: string }[] }
interface Result { placement_level: string; score: number; total: number; note: string }

const ARABIC = /[؀-ۿ]/;

function Text({ children }: { children: string }) {
  return ARABIC.test(children) && !/[a-z]{3}/i.test(children) ? <Ar className="text-xl">{children}</Ar> : <span>{children}</span>;
}

export default function PlacementPage() {
  const { data, error, loading, reload } = useApi<{ questions: Q[] }>("/me/placement");
  const { refresh } = useAuth();
  const router = useRouter();
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Couldn't load the placement test."} onRetry={reload} />;
  const qs = data.questions;
  const q = qs[i];

  const submit = async (final: Record<string, string>) => {
    setBusy(true);
    try {
      const r = await api.post<Result>("/me/placement", { answers: final });
      setResult(r);
      await refresh();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Couldn't submit.");
    } finally {
      setBusy(false);
    }
  };

  const choose = (opt: string) => {
    const next = { ...answers, [q.id]: opt };
    setAnswers(next);
    if (i < qs.length - 1) setI(i + 1);
    else submit(next);
  };

  return (
    <div className="mx-auto flex min-h-dvh max-w-xl flex-col px-5 py-6">
      <div className="flex items-center justify-between">
        <Logo />
        {!result && <button onClick={() => router.replace("/dashboard")} className="text-sm font-medium text-ink-500 hover:text-ink-800">Skip test</button>}
      </div>
      {result ? (
        <div className="flex flex-1 flex-col justify-center py-10 text-center animate-rise">
          <p className="eyebrow">Placement complete</p>
          <h1 className="mt-3 text-4xl">We&apos;ll start you at <span className="text-emerald-700">{result.placement_level.replace("_", " ")}</span></h1>
          <p className="mt-3 text-ink-600">You answered {result.score} of {result.total} correctly. {result.note}</p>
          <ButtonLink href="/dashboard" size="lg" className="mx-auto mt-10">Go to my dashboard</ButtonLink>
        </div>
      ) : (
        <>
          <ProgressBar value={i} max={qs.length} className="mt-6" label="Placement progress" />
          <div key={q.id} className="flex-1 py-10 animate-rise">
            <p className="eyebrow">Quick placement · {i + 1} of {qs.length}</p>
            <h1 className="mt-3 text-2xl leading-snug"><Text>{q.question}</Text></h1>
            <div className="mt-8 grid gap-3">
              {q.options.map((o) => (
                <Card as="button" key={o.id} onClick={() => !busy && choose(o.id)}
                  className={clsx("p-4 text-start transition hover:ring-emerald-400", answers[q.id] === o.id && "ring-2 ring-emerald-600")}>
                  <Text>{o.text}</Text>
                </Card>
              ))}
              <button onClick={() => choose("")} className="mt-2 text-sm text-ink-500 hover:text-ink-800">I don&apos;t know</button>
            </div>
            {err && <Alert tone="error" className="mt-6">{err}</Alert>}
          </div>
        </>
      )}
    </div>
  );
}
