"use client";

import { ArrowLeft, BookOpen, Crown, Lock, MessageSquareQuote, Target } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Phrase, useScript } from "@/components/arabic";
import { AudioPlayer, RecordCompare } from "@/components/audio";
import { Markdown } from "@/components/markdown";
import { Alert, Badge, ButtonLink, Card, ErrorState, ReviewBadge, Segmented, Spinner } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { Example, GrammarTopic, ScriptPreference, Vocab } from "@/lib/types";

interface LessonDetail {
  id: number; slug: string; title: string; description: string; objectives: string[]; notes: string;
  difficulty: number; estimated_minutes: number; xp_reward: number;
  level: { code: string; title: string }; unit: { slug: string; title: string };
  vocabulary: Vocab[]; examples: Example[]; grammar: GrammarTopic[]; exercise_count: number;
  progress: { status: string; best_score: number; completions: number };
  unlocked: boolean; requires_premium: boolean; review: { status: string; verified: boolean };
}

function VocabCard({ v, script }: { v: Vocab; script: ScriptPreference }) {
  const [open, setOpen] = useState(false);
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <Phrase arabic={v.arabic} transliteration={v.transliteration} translation={v.meaning} script={script} />
        <AudioPlayer audio={v.audio} text={v.arabic} compact />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {v.gender_form === "m" && <Badge tone="sky">to a man</Badge>}
        {v.gender_form === "f" && <Badge tone="coral">to a woman</Badge>}
        {v.register === "casual" && <Badge>casual</Badge>}
        {v.msa_equivalent && <Badge tone="ink">MSA: <span lang="ar" className="font-arabic">{v.msa_equivalent}</span></Badge>}
        <ReviewBadge verified={v.review.verified} compact />
      </div>
      {(v.notes || v.transliteration_variants.length > 0) && (
        <button onClick={() => setOpen((o) => !o)} className="mt-2 text-xs font-medium text-emerald-700 hover:underline" aria-expanded={open}>
          {open ? "Less" : "Notes & spellings"}
        </button>
      )}
      {open && (
        <div className="mt-2 space-y-1.5 text-sm text-ink-600 animate-rise">
          {v.notes && <p>{v.notes}</p>}
          {v.transliteration_variants.length > 0 && <p><span className="font-medium text-ink-800">Also written:</span> {v.transliteration_variants.join(", ")}</p>}
          {v.arabic_variants.length > 0 && <p><span className="font-medium text-ink-800">Arabic variants:</span> <span lang="ar" className="font-arabic text-base">{v.arabic_variants.join("، ")}</span></p>}
          <RecordCompare reference={v.audio} referenceText={v.arabic} />
        </div>
      )}
    </Card>
  );
}

export default function LessonPage() {
  const { lessonId } = useParams<{ lessonId: string }>();
  const { data, error, loading, reload } = useApi<LessonDetail>(`/lessons/${lessonId}`);
  const pref = useScript();
  const [script, setScript] = useState<ScriptPreference | null>(null);
  const shown = script ?? pref;

  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Couldn't load this lesson."} onRetry={reload} />;

  const canStart = data.unlocked && !data.requires_premium;

  return (
    <div className="space-y-8">
      <Link href="/learn" className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-600 hover:text-ink-900"><ArrowLeft className="size-4" /> Learning path</Link>

      <Card className="overflow-hidden">
        <div className="grid gap-6 p-6 sm:p-8 md:grid-cols-[1.3fr_1fr]">
          <div>
            <p className="eyebrow">{data.level.title} · {data.unit.title}</p>
            <h1 className="mt-2 text-4xl">{data.title}</h1>
            <p className="mt-2 text-lg text-ink-600">{data.description}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Badge>{data.estimated_minutes} min</Badge><Badge>{data.exercise_count} exercises</Badge><Badge tone="emerald">+{data.xp_reward} XP</Badge>
              {data.progress.status === "completed" && <Badge tone="emerald">Completed · best {Math.round(data.progress.best_score * 100)}%</Badge>}
              <ReviewBadge verified={data.review.verified} />
            </div>
          </div>
          <div className="rounded-2xl bg-emerald-50/70 p-5 ring-1 ring-emerald-100">
            <p className="flex items-center gap-2 text-sm font-semibold text-emerald-900"><Target className="size-4" /> In this lesson you&apos;ll learn to</p>
            <ul className="mt-3 space-y-2 text-sm text-ink-800">
              {data.objectives.map((o) => <li key={o} className="flex gap-2"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-emerald-600" />{o}</li>)}
            </ul>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-ink-100 bg-ivory-50 px-6 py-4 sm:px-8">
          <Segmented label="Script" value={shown} onChange={setScript} options={[{ value: "both", label: "Both" }, { value: "arabic", label: "عربي" }, { value: "latin", label: "Latin" }]} />
          {canStart ? (
            <ButtonLink href={`/learn/${data.id}/practice`} size="lg" icon={<BookOpen className="size-4" />}>
              {data.progress.status === "completed" ? "Practise again" : "Start exercises"}
            </ButtonLink>
          ) : data.requires_premium ? (
            <ButtonLink href="/plans" variant="saffron" icon={<Crown className="size-4" />}>Unlock with Premium</ButtonLink>
          ) : (
            <span className="inline-flex items-center gap-2 text-sm text-ink-500"><Lock className="size-4" /> Complete the previous lesson first</span>
          )}
        </div>
      </Card>

      {data.notes && (
        <Card className="p-6 sm:p-8">
          <h2 className="mb-2 text-xl">Before you start</h2>
          <Markdown>{data.notes}</Markdown>
        </Card>
      )}

      <section>
        <h2 className="mb-4 text-2xl">Vocabulary</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.vocabulary.map((v) => <VocabCard key={v.id} v={v} script={shown} />)}
        </div>
      </section>

      {data.examples.length > 0 && (
        <section>
          <h2 className="mb-4 flex items-center gap-2 text-2xl"><MessageSquareQuote className="size-5 text-emerald-700" /> In context</h2>
          <Card className="divide-y divide-ink-100">
            {data.examples.map((e) => (
              <div key={e.id} className="flex items-start gap-4 p-5">
                {e.speaker && <span className={`mt-1 grid size-8 shrink-0 place-items-center rounded-full text-xs font-bold ${e.speaker === "A" ? "bg-emerald-100 text-emerald-800" : "bg-saffron-100 text-saffron-700"}`}>{e.speaker}</span>}
                <Phrase arabic={e.arabic} transliteration={e.transliteration} translation={e.translation} script={shown} className="flex-1" />
                <AudioPlayer audio={e.audio} text={e.arabic} compact />
              </div>
            ))}
          </Card>
        </section>
      )}

      {data.grammar.map((g) => (
        <Card key={g.id} className="p-6 sm:p-8">
          <div className="mb-2 flex flex-wrap items-center gap-2"><p className="eyebrow">Grammar & usage</p><ReviewBadge verified={g.review.verified} compact /></div>
          <h2 className="text-2xl">{g.title}</h2>
          <Markdown>{g.explanation}</Markdown>
        </Card>
      ))}

      {!data.review.verified && <Alert tone="warning" title="About this lesson">This lesson was drafted by the prototype team and is awaiting review by native Emirati speakers. Usage varies between speakers and regions.</Alert>}
    </div>
  );
}
