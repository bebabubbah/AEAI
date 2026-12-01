"use client";

import { Card, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { StatusBadge } from "@/components/admin";
import { useApi } from "@/lib/hooks";

interface Overview {
  users: { total: number; new_7d: number; active_7d: number; by_role: Record<string, number> };
  activity: { attempts_7d: number; lessons_completed_7d: number; tutor_messages_7d: number; daily: { date: string; active_learners: number }[] };
  content: Record<string, Record<string, number>>;
  accuracy_by_type: { type: string; attempts: number; accuracy: number }[];
  hardest_exercises: { id: number; key: string | null; type: string; attempts: number; accuracy: number }[];
}

export default function AdminOverview() {
  const { data, error, loading, reload } = useApi<Overview>("/admin/overview");
  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Failed"} onRetry={reload} />;
  const max = Math.max(1, ...data.activity.daily.map((d) => d.active_learners));
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Al Ramsa Studio" title="Overview" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        {[["Users", data.users.total], ["New (7d)", data.users.new_7d], ["Active (7d)", data.users.active_7d], ["Answers (7d)", data.activity.attempts_7d], ["Lessons done (7d)", data.activity.lessons_completed_7d], ["Tutor msgs (7d)", data.activity.tutor_messages_7d]].map(([l, v]) => (
          <Card key={l as string} className="p-4"><p className="font-display text-3xl font-semibold tabular-nums">{v}</p><p className="text-xs text-ink-500">{l}</p></Card>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <h2 className="mb-4 text-lg">Daily active learners (14 days)</h2>
          <div className="flex h-32 items-end gap-1.5" role="img" aria-label="Daily active learners">
            {data.activity.daily.map((d) => (
              <div key={d.date} className="flex flex-1 flex-col items-center gap-1" title={`${d.date}: ${d.active_learners}`}>
                <div className="w-full rounded bg-emerald-500" style={{ height: `${Math.max(3, (d.active_learners / max) * 100)}%` }} />
                <span className="text-[0.6rem] text-ink-400">{d.date.slice(8)}</span>
              </div>
            ))}
          </div>
        </Card>
        <Card className="p-6">
          <h2 className="mb-4 text-lg">Content by review status</h2>
          <table className="w-full text-sm">
            <tbody className="divide-y divide-ink-100">
              {Object.entries(data.content).map(([k, v]) => (
                <tr key={k}><td className="py-2 font-medium capitalize">{k}</td><td className="py-2"><div className="flex flex-wrap gap-1.5">{Object.entries(v).map(([s, n]) => <span key={s} className="inline-flex items-center gap-1"><StatusBadge status={s} /><span className="tabular-nums text-ink-600">{n}</span></span>)}</div></td></tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <h2 className="mb-3 text-lg">First-try accuracy by exercise type</h2>
          {data.accuracy_by_type.length ? data.accuracy_by_type.map((r) => (
            <div key={r.type} className="mb-2"><div className="flex justify-between text-sm"><span>{r.type}</span><span className="tabular-nums text-ink-500">{Math.round(r.accuracy * 100)}% · {r.attempts}</span></div>
              <div className="h-2 rounded-full bg-ink-100"><div className="h-2 rounded-full bg-emerald-500" style={{ width: `${r.accuracy * 100}%` }} /></div></div>
          )) : <p className="text-sm text-ink-500">No learner activity yet.</p>}
        </Card>
        <Card className="p-6">
          <h2 className="mb-3 text-lg">Hardest exercises (≥3 attempts)</h2>
          {data.hardest_exercises.length ? <ul className="space-y-1 text-sm">{data.hardest_exercises.map((h) => <li key={h.id} className="flex justify-between"><span className="font-mono text-xs">{h.key ?? h.id} · {h.type}</span><span className="tabular-nums">{Math.round(h.accuracy * 100)}%</span></li>)}</ul> : <p className="text-sm text-ink-500">Not enough data yet.</p>}
        </Card>
      </div>
    </div>
  );
}
