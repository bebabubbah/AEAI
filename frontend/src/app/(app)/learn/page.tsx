"use client";

import clsx from "clsx";
import { Check, Crown, Hammer, Lock, Play } from "lucide-react";
import Link from "next/link";
import { Badge, Card, ErrorState, PageHeader, ProgressBar, Spinner } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { CoursePath, PathLesson } from "@/lib/types";

function LessonNode({ lesson, isNext }: { lesson: PathLesson; isNext: boolean }) {
  const locked = !lesson.unlocked;
  const premium = lesson.requires_premium;
  const done = lesson.status === "completed";
  const content = (
    <div className={clsx("flex items-center gap-4 rounded-2xl p-3.5 transition",
      isNext ? "bg-emerald-50 ring-2 ring-emerald-600" : "ring-1 ring-ink-200/70",
      !locked && !premium && "hover:bg-ivory-50 hover:ring-ink-300", (locked || premium) && "opacity-70")}>
      <span className={clsx("grid size-11 shrink-0 place-items-center rounded-full",
        done ? "bg-emerald-600 text-white" : isNext ? "bg-emerald-700 text-white" : premium ? "bg-saffron-100 text-saffron-700" : locked ? "bg-ink-100 text-ink-400" : "bg-white text-emerald-700 ring-1 ring-emerald-200")}>
        {done ? <Check className="size-5" /> : premium ? <Crown className="size-4" /> : locked ? <Lock className="size-4" /> : <Play className="size-4 translate-x-px" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-ink-900">{lesson.title}</p>
        <p className="truncate text-sm text-ink-500">{lesson.description}</p>
      </div>
      <div className="hidden shrink-0 text-end text-xs text-ink-500 sm:block">
        <p>{lesson.estimated_minutes} min</p>
        {done ? <p className="font-medium text-emerald-700">Best {Math.round(lesson.best_score * 100)}%</p> : <p>+{lesson.xp_reward} XP</p>}
      </div>
    </div>
  );
  if (premium) return <Link href="/plans" title="Part of Al Ramsa Premium">{content}</Link>;
  if (locked) return <div title="Complete the previous lesson to unlock" aria-disabled>{content}</div>;
  return <Link href={`/learn/${lesson.id}`}>{content}</Link>;
}

export default function LearnPage() {
  const { data, error, loading, reload } = useApi<CoursePath>("/courses/emirati-arabic/path");
  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Couldn't load the course."} onRetry={reload} />;

  return (
    <div>
      <PageHeader eyebrow="Your learning path" title={data.course.title}>{data.course.description}</PageHeader>
      {data.preview_unreviewed_content && (
        <div className="mb-8 rounded-2xl bg-saffron-50 px-4 py-3 text-sm text-saffron-700 ring-1 ring-saffron-100">
          <strong>Early-access curriculum.</strong> Lessons marked “awaiting native-speaker review” were drafted by the prototype team and are
          waiting to be checked by Al Ramsa&apos;s native Emirati teachers. Expressions may be refined as reviews come in.
        </div>
      )}
      <div className="space-y-10">
        {data.levels.map((level) => (
          <section key={level.id} aria-labelledby={`level-${level.id}`}>
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 id={`level-${level.id}`} className="text-2xl">{level.title}</h2>
                  {level.cefr_inspired && <Badge title="An informal comparison; not an official CEFR certification">≈ {level.cefr_inspired}</Badge>}
                </div>
                <p className="mt-1 text-ink-600">{level.description}</p>
              </div>
              {!level.in_development && (
                <div className="w-44">
                  <p className="mb-1 text-end text-xs text-ink-500">{level.completed_count}/{level.lesson_count} lessons</p>
                  <ProgressBar value={level.completed_count} max={level.lesson_count} label={`${level.title} progress`} />
                </div>
              )}
            </div>
            {level.in_development ? (
              <Card className="p-6">
                <p className="flex items-center gap-2 font-semibold text-ink-800"><Hammer className="size-4 text-saffron-600" /> Lessons in development</p>
                <p className="mt-1 text-sm text-ink-600">By the end of this level you&apos;ll be able to:</p>
                <ul className="mt-3 grid gap-1.5 text-sm text-ink-700 sm:grid-cols-2">
                  {level.outcomes.map((o) => <li key={o} className="flex gap-2"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-emerald-500" />{o}</li>)}
                </ul>
              </Card>
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {level.units.map((unit) => (
                  <Card key={unit.id} className="p-5">
                    <h3 className="text-lg">{unit.title}</h3>
                    <p className="mb-4 text-sm text-ink-500">{unit.description}</p>
                    <div className="space-y-2.5">
                      {unit.lessons.map((l) => <LessonNode key={l.id} lesson={l} isNext={l.id === data.next_lesson_id} />)}
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
