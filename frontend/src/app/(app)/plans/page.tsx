"use client";

import clsx from "clsx";
import { Check, Crown } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, Card, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import type { Me } from "@/lib/types";

interface Plans { current_plan: string; development_mode: boolean; payment_provider_configured: boolean; notice: string; plans: { id: string; name: string; features: string[]; tutor_messages_per_day: number }[] }

export default function PlansPage() {
  const { data, error, loading, reload } = useApi<Plans>("/billing/plans");
  const { setMe } = useAuth();
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Couldn't load plans."} onRetry={reload} />;

  const choose = async (plan: string) => {
    setBusy(plan); setErr(null); setMsg(null);
    try {
      const r = await api.post<{ message: string; me: Me }>("/billing/dev/checkout", { plan });
      setMe(r.me); setMsg(r.message); reload();
    } catch (e) { setErr(e instanceof ApiError ? e.message : "Couldn't change plan."); }
    finally { setBusy(null); }
  };

  return (
    <div>
      <PageHeader eyebrow="Plans" title="Learn your way" />
      <Alert tone="warning" title={data.development_mode ? "Development mode" : "Payments coming soon"} className="mb-6">{data.notice}</Alert>
      {msg && <Alert tone="success" className="mb-6">{msg}</Alert>}
      {err && <Alert tone="error" className="mb-6">{err}</Alert>}
      <div className="grid gap-5 md:grid-cols-3">
        {data.plans.map((p) => {
          const current = data.current_plan === p.id;
          return (
            <Card key={p.id} className={clsx("flex flex-col p-6", p.id === "premium" && "ring-2 ring-emerald-600")}>
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-2xl">{p.id !== "free" && <Crown className="size-5 text-saffron-500" />}{p.name}</h2>
                {current && <Badge tone="emerald">Current</Badge>}
              </div>
              <p className="mt-1 text-sm text-ink-500">{p.tutor_messages_per_day} tutor messages / day</p>
              <ul className="mt-5 flex-1 space-y-2 text-sm">
                {p.features.map((f) => <li key={f} className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-600" />{f}</li>)}
              </ul>
              {p.id === "institutional" ? (
                <p className="mt-6 text-sm text-ink-600">For schools, universities and employers. Organisation accounts are set up by Al Ramsa.</p>
              ) : data.development_mode ? (
                <Button className="mt-6" variant={current ? "secondary" : "primary"} disabled={current} loading={busy === p.id} onClick={() => choose(p.id)}>
                  {current ? "Your plan" : `Switch to ${p.name} (dev mode)`}
                </Button>
              ) : <Button className="mt-6" disabled>Coming soon</Button>}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
