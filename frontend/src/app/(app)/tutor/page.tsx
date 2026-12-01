"use client";

import clsx from "clsx";
import { BookMarked, Crown, GraduationCap, MessageCircle, PenLine, Repeat, Theater, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Alert, Badge, Button, Card, ErrorState, PageHeader, ReviewBadge, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { Conversation } from "@/lib/types";

interface Status {
  engine: string; engine_description: string; llm_enrichment: boolean;
  modes: { mode: string; title: string; description: string; premium: boolean }[];
  usage: { used_today: number; daily_limit: number; plan: string };
  provider?: { name: string; model: string | null; available: boolean; note: string | null };
}
interface Scenario { id: number; slug: string; mode: string; title: string; setting: string; goal: string; level: string; steps: number; verified: boolean }

const ICONS: Record<string, typeof Theater> = { conversation: MessageCircle, teacher: GraduationCap, writing_examiner: PenLine, roleplay: Theater, revision_coach: Repeat };

function TutorHome() {
  const params = useSearchParams();
  const router = useRouter();
  const status = useApi<Status>("/tutor/status");
  const scenarios = useApi<Scenario[]>("/tutor/scenarios");
  const convs = useApi<Conversation[]>("/tutor/conversations");
  const [mode, setMode] = useState(params.get("mode") ?? "roleplay");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (status.loading) return <Spinner />;
  if (status.error || !status.data) return <ErrorState message={status.error?.message ?? "Couldn't load the tutor."} onRetry={status.reload} />;
  const s = status.data;
  const plan = s.usage.plan;

  const start = async (m: string, scenarioId?: number) => {
    setBusy(scenarioId ? `s${scenarioId}` : m);
    setError(null);
    try {
      const c = await api.post<Conversation>("/tutor/conversations", { mode: m, scenario_id: scenarioId ?? null });
      router.push(`/tutor/${c.id}`);
    } catch (e) {
      setError(e instanceof ApiError ? (e.status === 402 ? `${e.message} ` : e.message) : "Couldn't start.");
      setBusy(null);
    }
  };

  const visibleScenarios = (scenarios.data ?? []).filter((x) => x.mode === (mode === "conversation" ? "conversation" : "roleplay"));

  return (
    <div>
      <PageHeader eyebrow="Al Ramsa Tutor" title="Your Emirati Arabic teacher">
        {s.engine_description}{s.llm_enrichment && " A local language model adds extra explanations, checked against the Al Ramsa lexicon."}
      </PageHeader>
      <div className="mb-6 flex flex-wrap items-center gap-3 text-sm text-ink-600">
        <Badge tone="emerald">{s.usage.used_today} / {s.usage.daily_limit} messages today</Badge>
        {s.provider && <Badge tone="ink">Provider: {s.provider.name}{s.provider.model ? ` · ${s.provider.model}` : ""} · {s.provider.available ? "online" : "offline"}</Badge>}
      </div>
      {error && <Alert tone="error" className="mb-6">{error} {error.includes("Premium") && <Link href="/plans" className="font-semibold underline">See plans</Link>}</Alert>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {s.modes.map((m) => {
          const Icon = ICONS[m.mode] ?? MessageCircle;
          return (
            <button key={m.mode} onClick={() => setMode(m.mode)} aria-pressed={mode === m.mode}
              className={clsx("rounded-3xl bg-white p-5 text-start ring-1 transition", mode === m.mode ? "ring-2 ring-emerald-600 shadow-soft" : "ring-ink-200/70 hover:ring-ink-300")}>
              <div className="flex items-center justify-between">
                <Icon className="size-5 text-emerald-700" />
                {m.premium && plan === "free" && <Crown className="size-4 text-saffron-600" aria-label="Premium" />}
              </div>
              <p className="mt-3 font-semibold text-ink-900">{m.title}</p>
              <p className="mt-1 text-sm text-ink-600">{m.description}</p>
            </button>
          );
        })}
      </div>

      <div className="mt-8">
        {mode === "roleplay" || mode === "conversation" ? (
          <>
            <h2 className="mb-4 text-xl">{mode === "roleplay" ? "Choose a scene" : "Choose a conversation topic"}</h2>
            {scenarios.loading ? <Spinner /> : (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {visibleScenarios.map((sc) => (
                  <Card key={sc.id} className="flex flex-col p-5">
                    <div className="flex items-center gap-2"><Badge tone="emerald">{sc.level.replace("_", " ")}</Badge><Badge>{sc.steps} turns</Badge><ReviewBadge verified={sc.verified} compact /></div>
                    <h3 className="mt-3 text-lg">{sc.title}</h3>
                    <p className="mt-1 flex-1 text-sm text-ink-600">{sc.setting}</p>
                    <p className="mt-3 text-sm text-ink-800"><span className="font-medium">Goal:</span> {sc.goal}</p>
                    <Button className="mt-4" onClick={() => start(mode, sc.id)} loading={busy === `s${sc.id}`}>Start</Button>
                  </Card>
                ))}
              </div>
            )}
          </>
        ) : (
          <Card className="flex flex-col items-start gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-ink-700">{s.modes.find((m) => m.mode === mode)?.description}</p>
            <Button onClick={() => start(mode)} loading={busy === mode}>Start session</Button>
          </Card>
        )}
      </div>

      <section className="mt-12">
        <h2 className="mb-4 flex items-center gap-2 text-xl"><BookMarked className="size-5" /> Recent sessions</h2>
        {convs.data?.length ? (
          <Card className="divide-y divide-ink-100">
            {convs.data.map((c) => (
              <div key={c.id} className="flex items-center gap-3 px-5 py-3.5">
                <Link href={`/tutor/${c.id}`} className="min-w-0 flex-1">
                  <p className="truncate font-medium text-ink-900">{c.title}</p>
                  <p className="text-xs text-ink-500">{s.modes.find((m) => m.mode === c.mode)?.title} · {new Date(c.updated_at).toLocaleString()}</p>
                </Link>
                {c.completed && <Badge tone="emerald">Completed</Badge>}
                <button aria-label="Delete conversation" onClick={async () => { await api.del(`/tutor/conversations/${c.id}`); convs.reload(); }} className="rounded-full p-2 text-ink-400 hover:bg-ink-100 hover:text-coral-600"><Trash2 className="size-4" /></button>
              </div>
            ))}
          </Card>
        ) : <p className="text-sm text-ink-500">No sessions yet.</p>}
      </section>
    </div>
  );
}

export default function TutorPage() {
  return <Suspense fallback={<Spinner />}><TutorHome /></Suspense>;
}
