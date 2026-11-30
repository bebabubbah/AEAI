"use client";

import { useState } from "react";
import { useMutation } from "@/components/admin";
import { Badge, Card, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type U = { id: string; email: string; display_name: string | null; role: string; is_active: boolean; plan: string; created_at: string; last_login_at: string | null; total_xp: number; lessons_completed: number; onboarded: boolean };

export default function UsersAdmin() {
  const [q, setQ] = useState("");
  const { data, loading, reload } = useApi<{ items: U[]; total: number }>(`/admin/users?limit=100${q ? `&q=${encodeURIComponent(q)}` : ""}`);
  const m = useMutation();
  const update = (id: string, body: Record<string, unknown>) => m.run(async () => { await api.patch(`/admin/users/${id}`, body); reload(); });
  return (
    <div>
      <PageHeader eyebrow="People" title="Users">{data ? `${data.total} accounts` : ""}</PageHeader>
      <Input className="mb-4 max-w-sm" placeholder="Search by email" value={q} onChange={(e) => setQ(e.target.value)} />
      <m.Messages />
      {loading && !data ? <Spinner /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-ivory-100"><tr>{["User", "Role", "Plan", "XP", "Lessons", "Joined", "Last login", ""].map((h) => <th key={h} className="px-4 py-3 text-start font-medium text-ink-600">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-ink-100">
              {data?.items.map((u) => (
                <tr key={u.id} className={u.is_active ? "" : "opacity-50"}>
                  <td className="px-4 py-2.5"><p className="font-medium">{u.display_name}</p><p className="text-xs text-ink-500">{u.email}</p></td>
                  <td className="px-4 py-2.5"><Select className="!h-9 text-sm" value={u.role} onChange={(e) => update(u.id, { role: e.target.value })}>{["student", "content_editor", "language_reviewer", "admin"].map((r) => <option key={r}>{r}</option>)}</Select></td>
                  <td className="px-4 py-2.5"><Badge>{u.plan}</Badge></td>
                  <td className="px-4 py-2.5 tabular-nums">{u.total_xp}</td>
                  <td className="px-4 py-2.5 tabular-nums">{u.lessons_completed}</td>
                  <td className="px-4 py-2.5">{new Date(u.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-2.5">{u.last_login_at ? new Date(u.last_login_at).toLocaleDateString() : "–"}</td>
                  <td className="px-4 py-2.5"><button className="text-xs font-medium text-ink-600 hover:text-coral-600" onClick={() => update(u.id, { is_active: !u.is_active })}>{u.is_active ? "Deactivate" : "Reactivate"}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
