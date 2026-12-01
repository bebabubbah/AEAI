"use client";

import clsx from "clsx";
import { ArrowLeft, Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Ar } from "@/components/arabic";
import { Logo } from "@/components/logo";
import { Alert, Button, ProgressBar, Select } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { EXPLANATION_LANGUAGES, NATIVE_LANGUAGES } from "@/lib/i18n";
import type { Me } from "@/lib/types";

type Answers = {
  native_language: string;
  explanation_language: string;
  prior_arabic: string;
  self_reported_level: string;
  motivation: string;
  script_preference: string;
  daily_goal_minutes: number;
};

function Choice({ selected, onClick, title, desc, children }: { selected: boolean; onClick: () => void; title: string; desc?: string; children?: React.ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={selected}
      className={clsx("flex w-full items-center gap-4 rounded-2xl bg-white p-4 text-start ring-1 transition",
        selected ? "ring-2 ring-emerald-600 shadow-soft" : "ring-ink-200 hover:ring-ink-300")}>
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-ink-900">{title}</p>
        {desc && <p className="mt-0.5 text-sm text-ink-600">{desc}</p>}
        {children}
      </div>
      <span className={clsx("grid size-6 shrink-0 place-items-center rounded-full ring-1", selected ? "bg-emerald-700 text-white ring-emerald-700" : "ring-ink-300")}>
        {selected && <Check className="size-3.5" />}
      </span>
    </button>
  );
}

export default function OnboardingPage() {
  const { me, setMe } = useAuth();
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [a, setA] = useState<Answers>({
    native_language: me?.preferences.native_language ?? "",
    explanation_language: "en",
    prior_arabic: "",
    self_reported_level: "",
    motivation: "",
    script_preference: "both",
    daily_goal_minutes: 10,
  });
  const set = <K extends keyof Answers>(k: K, v: Answers[K]) => setA((s) => ({ ...s, [k]: v }));

  const steps: { title: string; sub?: string; valid: boolean; body: React.ReactNode }[] = [
    {
      title: "What's your native language?",
      sub: "It helps Al Ramsa anticipate sounds and structures that may be new to you.",
      valid: !!a.native_language,
      body: (
        <Select aria-label="Native language" value={a.native_language} onChange={(e) => set("native_language", e.target.value)}>
          <option value="">Choose a language…</option>
          {NATIVE_LANGUAGES.map(([code, name]) => <option key={code} value={code === "other" ? "und" : code}>{name}</option>)}
        </Select>
      ),
    },
    {
      title: "Which language should explanations use?",
      sub: "Lessons teach Emirati Arabic; this is the language we explain things in. More are on the way.",
      valid: !!a.explanation_language,
      body: (
        <div className="space-y-3">
          {EXPLANATION_LANGUAGES.map(([code, name, enabled]) => (
            <Choice key={code} selected={a.explanation_language === code} onClick={() => enabled && set("explanation_language", code)} title={name} desc={enabled ? undefined : "Not available yet"} />
          ))}
        </div>
      ),
    },
    {
      title: "Have you learned Arabic before?",
      valid: !!a.prior_arabic,
      body: (
        <div className="space-y-3">
          {[
            ["none", "No, this is my first time", "Perfect. We start from the very beginning."],
            ["some_msa", "Some Modern Standard Arabic", "Formal Arabic from school, books or apps."],
            ["other_dialect", "Another spoken dialect", "e.g. Egyptian, Levantine or another Gulf dialect."],
            ["some_emirati", "A little Emirati Arabic", "Picked up from friends, family or work."],
            ["fluent_other", "I'm a fluent Arabic speaker", "I want to learn the Emirati dialect specifically."],
          ].map(([v, t, d]) => <Choice key={v} selected={a.prior_arabic === v} onClick={() => set("prior_arabic", v)} title={t} desc={d} />)}
        </div>
      ),
    },
    {
      title: "How would you describe your Emirati Arabic now?",
      valid: !!a.self_reported_level,
      body: (
        <div className="space-y-3">
          {[
            ["new", "Complete beginner", "I don't know any words yet."],
            ["beginner", "I know a few words", "Greetings, maybe some numbers."],
            ["elementary", "I can manage simple exchanges", "Ordering, introductions, short questions."],
            ["intermediate", "I can hold short conversations", "But I often get stuck."],
            ["upper_intermediate", "I'm fairly comfortable", "I want more natural, nuanced Emirati Arabic."],
          ].map(([v, t, d]) => <Choice key={v} selected={a.self_reported_level === v} onClick={() => set("self_reported_level", v)} title={t} desc={d} />)}
        </div>
      ),
    },
    {
      title: "Why are you learning Emirati Arabic?",
      valid: !!a.motivation,
      body: (
        <div className="grid gap-3 sm:grid-cols-2">
          {[
            ["living_in_uae", "I live in the UAE"], ["work", "For work"], ["study", "For my studies"],
            ["family_friends", "Emirati friends, partner or family"], ["travel", "Travel"], ["culture", "Love of Gulf culture"],
            ["heritage", "Family heritage"], ["other", "Something else"],
          ].map(([v, t]) => <Choice key={v} selected={a.motivation === v} onClick={() => set("motivation", v)} title={t} />)}
        </div>
      ),
    },
    {
      title: "How would you like to see Arabic?",
      sub: "You can change this any time. Many learners start with both.",
      valid: !!a.script_preference,
      body: (
        <div className="space-y-3">
          <Choice selected={a.script_preference === "both"} onClick={() => set("script_preference", "both")} title="Both together" desc="Arabic script with Latin letters underneath.">
            <div className="mt-2"><Ar className="text-2xl">شحالك؟</Ar> <span className="translit ms-2">shḥālak?</span></div>
          </Choice>
          <Choice selected={a.script_preference === "arabic"} onClick={() => set("script_preference", "arabic")} title="Arabic script" desc="Learn to read from day one.">
            <div className="mt-2"><Ar className="text-2xl">شحالك؟</Ar></div>
          </Choice>
          <Choice selected={a.script_preference === "latin"} onClick={() => set("script_preference", "latin")} title="Latin transliteration" desc="Focus on speaking first; add script later.">
            <p className="mt-2 text-xl font-medium">shḥālak?</p>
          </Choice>
        </div>
      ),
    },
    {
      title: "Set a daily goal",
      sub: "Small, consistent practice beats long, occasional sessions.",
      valid: a.daily_goal_minutes > 0,
      body: (
        <div className="grid gap-3 sm:grid-cols-2">
          {[[5, "Casual"], [10, "Regular"], [15, "Serious"], [20, "Intense"], [30, "Immersive"]].map(([m, label]) => (
            <Choice key={m} selected={a.daily_goal_minutes === m} onClick={() => set("daily_goal_minutes", m as number)} title={`${m} minutes a day`} desc={label as string} />
          ))}
        </div>
      ),
    },
  ];

  const current = steps[step];
  const last = step === steps.length - 1;

  const finish = async () => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.post<Me>("/me/onboarding", a);
      setMe(updated);
      const experienced = !["none"].includes(a.prior_arabic) && !["new", "beginner"].includes(a.self_reported_level);
      router.replace(experienced ? "/onboarding/placement" : "/dashboard?welcome=1");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save your answers.");
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-dvh max-w-xl flex-col px-5 py-6">
      <div className="flex items-center justify-between">
        <Logo />
        <span className="text-sm text-ink-500">{step + 1} / {steps.length}</span>
      </div>
      <ProgressBar value={step + 1} max={steps.length} className="mt-6" label="Onboarding progress" />
      <div key={step} className="flex-1 animate-rise py-10">
        <h1 className="text-3xl">{current.title}</h1>
        {current.sub && <p className="mt-2 text-ink-600">{current.sub}</p>}
        <div className="mt-8">{current.body}</div>
        {error && <Alert tone="error" className="mt-6">{error}</Alert>}
      </div>
      <div className="sticky bottom-0 flex items-center justify-between gap-3 bg-ivory-100/90 py-4 backdrop-blur">
        <Button variant="ghost" onClick={() => setStep((s) => s - 1)} disabled={step === 0} icon={<ArrowLeft className="size-4" />}>Back</Button>
        {last ? (
          <Button size="lg" onClick={finish} loading={busy} disabled={!current.valid}>Start learning</Button>
        ) : (
          <Button size="lg" onClick={() => setStep((s) => s + 1)} disabled={!current.valid}>Continue</Button>
        )}
      </div>
    </div>
  );
}
