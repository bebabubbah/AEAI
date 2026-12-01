"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Alert, Button, Field, Input } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ display_name: "", email: "", password: "", accept_terms: false });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const local: Record<string, string> = {};
    if (!form.display_name.trim()) local.display_name = "Tell us what to call you.";
    if (form.password.length < 10) local.password = "Use at least 10 characters.";
    if (!form.accept_terms) local.accept_terms = "Please accept the terms to continue.";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    setError(null);
    try {
      await register(form);
      router.replace("/onboarding");
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fields);
        setError(Object.keys(err.fields).length ? null : err.message);
      } else setError("Couldn't create your account.");
      setBusy(false);
    }
  };

  return (
    <div className="animate-rise">
      <h1 className="text-3xl">Create your account</h1>
      <p className="mt-2 mb-8 text-ink-600">Free to start. Your progress is saved automatically.</p>
      <form onSubmit={submit} className="space-y-5" noValidate>
        {error && <Alert tone="error">{error}</Alert>}
        <Field label="Your name" htmlFor="name" error={errors.display_name}>
          <Input id="name" autoComplete="name" value={form.display_name} onChange={set("display_name")} aria-invalid={!!errors.display_name} maxLength={80} />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email}>
          <Input id="email" type="email" autoComplete="email" value={form.email} onChange={set("email")} aria-invalid={!!errors.email} />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password} hint="At least 10 characters. A short phrase works well.">
          <Input id="password" type="password" autoComplete="new-password" value={form.password} onChange={set("password")} aria-invalid={!!errors.password} />
        </Field>
        <label className="flex items-start gap-3 text-sm text-ink-700">
          <input type="checkbox" checked={form.accept_terms} onChange={set("accept_terms")} className="mt-0.5 size-4 accent-emerald-700" />
          <span>I agree to the Al Ramsa terms of use and privacy policy.</span>
        </label>
        {errors.accept_terms && <p className="text-sm text-coral-600">{errors.accept_terms}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy}>Create account</Button>
      </form>
      <p className="mt-8 text-center text-sm text-ink-600">
        Already learning? <Link href="/login" className="font-semibold text-emerald-700 hover:underline">Sign in</Link>
      </p>
    </div>
  );
}
