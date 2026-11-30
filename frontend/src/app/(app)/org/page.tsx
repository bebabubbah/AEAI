"use client";

import { useState } from "react";
import { Card, EmptyState, ErrorState, PageHeader, Select, Spinner } from "@/components/ui";
import { useApi } from "@/lib/hooks";

interface Org { id: number; name: string; role: string }
interface Report { organization: { name: string }; members: { display_name: string; email: string; role: string; total_xp: number; lessons_completed: number; current_streak: number; last_active: string | null }[] }

export default function OrgPage() {
  const orgs = useApi<Org[]>("/org/mine");
  const teachable = (orgs.data ?? []).filter((o) => o.role !== "student");
  const [sel, setSel] = useState<number | null>(null);
  const id = sel ?? teachable[0]?.id ?? null;
  const report = useApi<Report>(id ? `/org/${id}/report` : null);
  if (orgs.loading) return <Spinner />;
  if (!teachable.length) return <EmptyState title="No teaching access">You&apos;re not a teacher or admin in any organisation.</EmptyState>;
  return (
    <div>
      <PageHeader eyebrow="Institution" title="Student progress" actions={teachable.length > 1 ? <Select value={id ?? ""} onChange={(e) => setSel(Number(e.target.value))}>{teachable.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select> : undefined} />
      {report.error ? <ErrorState message={report.error.message} /> : !report.data ? <Spinner /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-ivory-100 text-start text-ink-600"><tr>{["Learner", "Role", "XP", "Lessons", "Streak", "Last active"].map((h) => <th key={h} className="px-4 py-3 text-start font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-ink-100">
              {report.data.members.map((m) => (
                <tr key={m.email}><td className="px-4 py-3"><p className="font-medium">{m.display_name}</p><p className="text-xs text-ink-500">{m.email}</p></td><td className="px-4 py-3">{m.role}</td><td className="px-4 py-3 tabular-nums">{m.total_xp}</td><td className="px-4 py-3 tabular-nums">{m.lessons_completed}</td><td className="px-4 py-3 tabular-nums">{m.current_streak}</td><td className="px-4 py-3">{m.last_active ?? "–"}</td></tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
