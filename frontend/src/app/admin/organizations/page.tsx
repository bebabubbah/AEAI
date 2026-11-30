"use client";

import { useState } from "react";
import { useMutation } from "@/components/admin";
import { Button, Card, Field, Input, PageHeader, Select } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type Org = { id: number; name: string; slug: string; seat_limit: number; members: number };

function AddMember({ org, onDone }: { org: Org; onDone: () => void }) {
  const [email, setEmail] = useState(""); const [role, setRole] = useState("student");
  const m = useMutation();
  return (
    <div className="mt-2">
      <form className="flex flex-wrap gap-2" onSubmit={async (e) => { e.preventDefault(); if (await m.run(() => api.post(`/admin/organizations/${org.id}/members`, { email, role }), "Member added")) { setEmail(""); onDone(); } }}>
        <Input className="!h-9 max-w-64 text-sm" type="email" placeholder="member@email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <Select className="!h-9 max-w-40 text-sm" value={role} onChange={(e) => setRole(e.target.value)}><option value="student">student</option><option value="teacher">teacher</option><option value="org_admin">org admin</option></Select>
        <Button size="sm" variant="secondary" loading={m.busy} disabled={!email}>Add member</Button>
      </form>
      <div className="mt-2"><m.Messages /></div>
    </div>
  );
}

export default function OrgsAdmin() {
  const { data, reload } = useApi<Org[]>("/admin/organizations");
  const [f, setF] = useState({ name: "", slug: "", seat_limit: "50" });
  const m = useMutation();
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Institutional" title="Organisations">Members of an organisation get institutional access. Teachers see their members&apos; progress at <code>/org</code>.</PageHeader>
      <Card className="p-6">
        <form className="grid gap-3 sm:grid-cols-[1fr_1fr_8rem_auto] sm:items-end" onSubmit={async (e) => { e.preventDefault(); if (await m.run(() => api.post("/admin/organizations", { ...f, seat_limit: Number(f.seat_limit) }), "Created")) { setF({ name: "", slug: "", seat_limit: "50" }); reload(); } }}>
          <Field label="Name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value, slug: e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") })} /></Field>
          <Field label="Slug"><Input value={f.slug} onChange={(e) => setF({ ...f, slug: e.target.value })} /></Field>
          <Field label="Seats"><Input type="number" value={f.seat_limit} onChange={(e) => setF({ ...f, seat_limit: e.target.value })} /></Field>
          <Button loading={m.busy} disabled={!f.name || !f.slug}>Create</Button>
        </form>
        <div className="mt-3"><m.Messages /></div>
      </Card>
      {data?.map((o) => (
        <Card key={o.id} className="p-5">
          <p className="font-semibold">{o.name} <span className="font-mono text-xs text-ink-400">{o.slug}</span></p>
          <p className="text-sm text-ink-500">{o.members} / {o.seat_limit} seats</p>
          <AddMember org={o} onDone={reload} />
        </Card>
      ))}
    </div>
  );
}
