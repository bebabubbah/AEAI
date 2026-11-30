"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Alert, Button, Field, Input } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

function ResetForm() {
  const params = useSearchParams();
  const router = useRouter();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!token) return <Alert tone="error">This reset link is incomplete. Request a new one.</Alert>;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== confirm) return setError("The passwords don't match.");
    setBusy(true);
    setError(null);
    try {
      await api.post("/auth/reset-password", { token, password });
      router.replace("/login?reset=1");
    } catch (err) {
      setError(err instanceof ApiError ? (err.fields.password ?? err.message) : "Something went wrong.");
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-5">
      {error && <Alert tone="error">{error}</Alert>}
      <Field label="New password" htmlFor="pw" hint="At least 10 characters.">
        <Input id="pw" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </Field>
      <Field label="Confirm new password" htmlFor="pw2">
        <Input id="pw2" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={busy}>Set new password</Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="animate-rise">
      <h1 className="text-3xl">Choose a new password</h1>
      <p className="mt-2 mb-8 text-ink-600">For security, you&apos;ll be signed out on all devices.</p>
      <Suspense fallback={null}><ResetForm /></Suspense>
      <p className="mt-8 text-center text-sm"><Link href="/forgot-password" className="font-semibold text-emerald-700 hover:underline">Request a new link</Link></p>
    </div>
  );
}
