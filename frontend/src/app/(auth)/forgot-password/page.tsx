"use client";

import Link from "next/link";
import { useState } from "react";
import { Alert, Button, Field, Input } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useApi } from "@/lib/hooks";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const meta = useApi<{ password_reset_email: boolean }>("/meta");
  const emailDisabled = meta.data?.password_reset_email === false;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post<{ message: string }>("/auth/forgot-password", { email });
      setSent(r.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="animate-rise">
      <h1 className="text-3xl">Reset your password</h1>
      <p className="mt-2 mb-8 text-ink-600">Enter your account email and we&apos;ll send you a secure link.</p>
      {emailDisabled ? (
        <Alert tone="warning" title="Email reset isn't available in this preview">
          Password-reset emails aren&apos;t switched on yet. Please contact the prototype team and we&apos;ll reset your password for you.
        </Alert>
      ) : sent ? (
        <Alert tone="success" title="Check your email">{sent}</Alert>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          {error && <Alert tone="error">{error}</Alert>}
          <Field label="Email" htmlFor="email">
            <Input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Button type="submit" size="lg" className="w-full" loading={busy}>Send reset link</Button>
        </form>
      )}
      <p className="mt-8 text-center text-sm"><Link href="/login" className="font-semibold text-emerald-700 hover:underline">Back to sign in</Link></p>
    </div>
  );
}
