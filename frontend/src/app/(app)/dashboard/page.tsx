"use client";

import { ArrowRight, Award, BookOpen, Flame, MessagesSquare, Repeat, Sparkles, Star, Target, Trophy } from "lucide-react";
import Link from "next/link";
import { Ar } from "@/components/arabic";
import { AchievementIcon } from "@/components/achievement-icon";
import { Badge, ButtonLink, Card, ErrorState, ProgressBar, ProgressRing, ReviewBadge, Spinner } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { AchievementT, PathLesson, Stats } from "@/lib/types";

interface Dashboard {
  display_name: string;
  stats: Stats;
  current_level: { code: string; title: string; completed: number; total: number };
  next_lesson: (PathLesson & { level: string; unit: string }) | null;
  current_unit: { title: string; total: number; completed: number } | null;
  course_completed_lessons: number;
  course_total_lessons: number;
  recent_achievements: AchievementT[];
  weaknesses: { skill: string; label: string; errors: number; successes: number }[];
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? { ar: "صباح الخير", tr: "ṣabāḥ il-khēr", en: "Good morning" } : { ar: "مساء الخير", tr: "masāʾ il-khēr", en: "Good evening" };
}

function WeekChart({ week, goal }: { week: Stats["week"]; goal: number }) {
  const max = Math.max(goal, ...week.map((d) => d.xp), 1);
  return (
    <div className="flex h-36 items-end gap-2" role="img" aria-label={`XP over the last 7 days: ${week.map((d) => `${d.weekday} ${d.xp}`).join(", ")}`}>
      {week.map((d, i) => {
        const h = Math.max(4, (d.xp / max) * 100);
        const today = i === week.length - 1;
        return (
          <div key={d.date} className="flex flex-1 flex-col items-center gap-2">
            <span className="text-[0.7rem] font-medium tabular-nums text-ink-500">{d.xp || ""}</span>
            <div className="flex h-24 w-full items-end">
              <div className={`w-full rounded-lg transition-all duration-700 ${d.xp >= goal ? "bg-emerald-500" : d.xp > 0 ? "bg-emerald-300" : "bg-ink-100"} ${today ? "ring-2 ring-emerald-700 ring-offset-2" : ""}`} style={{ height: `${h}%` }} />
            </div>
            <span className={`text-xs ${today ? "font-semibold text-ink-900" : "text-ink-500"}`}>{d.weekday}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function DashboardPage() {
  const { data, error, loading, reload } = useApi<Dashboard>("/me/dashboard");
  if (loading) return <Spinner />;
  if (error || !data) return <ErrorState message={error?.message ?? "Couldn't load your dashboard."} onRetry={reload} />;
  const { stats } = data;
  const g = greeting();

  return (
    <div className="space-y-6">
      <div className="animate-rise">
        <p className="text-ink-500"><Ar className="text-lg text-emerald-800">{g.ar}</Ar> <span className="translit ms-1">{g.tr}</span></p>
        <h1 className="mt-1 text-3xl sm:text-4xl">{g.en}, {data.display_name.split(" ")[0]}</h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        {data.next_lesson ? (
          <Card className="relative overflow-hidden bg-emerald-900 p-7 text-ivory-50 ring-0 sm:p-8">
            <div className="pattern-arch absolute inset-0 opacity-30 invert" aria-hidden />
            <div className="relative">
              <div className="flex flex-wrap items-center gap-2 text-sm text-emerald-200">
                <span>{data.next_lesson.level}</span><span aria-hidden>·</span><span>{data.next_lesson.unit}</span>
              </div>
              <h2 className="mt-3 text-3xl !text-ivory-50">{data.next_lesson.title}</h2>
              <p className="mt-2 max-w-md text-emerald-100/90">{data.next_lesson.description}</p>
              <div className="mt-6 flex flex-wrap items-center gap-4">
                <ButtonLink href={`/learn/${data.next_lesson.id}`} variant="saffron" size="lg" icon={<BookOpen className="size-4" />}>
                  {data.next_lesson.status === "in_progress" ? "Continue lesson" : "Start lesson"}
                </ButtonLink>
                <span className="text-sm text-emerald-200">{data.next_lesson.estimated_minutes} min · +{data.next_lesson.xp_reward} XP</span>
              </div>
              {data.current_unit && (
                <div className="mt-7 max-w-sm">
                  <div className="mb-1.5 flex justify-between text-xs text-emerald-200"><span>{data.current_unit.title}</span><span>{data.current_unit.completed}/{data.current_unit.total}</span></div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/15"><div className="h-full rounded-full bg-saffron-500" style={{ width: `${(data.current_unit.completed / Math.max(1, data.current_unit.total)) * 100}%` }} /></div>
                </div>
              )}
              {!data.next_lesson.review.verified && <div className="mt-5"><ReviewBadge verified={false} /></div>}
            </div>
          </Card>
        ) : (
          <Card className="p-8">
            <Trophy className="size-8 text-saffron-500" />
            <h2 className="mt-4 text-2xl">You&apos;ve completed every available lesson</h2>
            <p className="mt-2 text-ink-600">More lessons are in development. Keep your skills sharp with review and the tutor.</p>
            <div className="mt-6 flex gap-3"><ButtonLink href="/review">Review</ButtonLink><ButtonLink href="/tutor" variant="secondary">Open tutor</ButtonLink></div>
          </Card>
        )}

        <Card className="flex flex-col items-center justify-center p-7 text-center">
          <p className="eyebrow flex items-center gap-1.5"><Target className="size-3.5" /> Daily goal</p>
          <ProgressRing value={stats.today_xp} max={stats.daily_goal_xp} size={150} stroke={12} label={`${stats.today_xp} of ${stats.daily_goal_xp} XP today`}>
            <div>
              <p className="font-display text-4xl font-semibold tabular-nums text-ink-950">{stats.today_xp}</p>
              <p className="text-xs text-ink-500">of {stats.daily_goal_xp} XP</p>
            </div>
          </ProgressRing>
          <p className="mt-4 text-sm text-ink-600">
            {stats.daily_goal_met ? "Goal reached today. ممتاز!" : `${stats.daily_goal_xp - stats.today_xp} XP to go today`}
          </p>
        </Card>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { icon: Flame, label: "Day streak", value: stats.streak, sub: stats.practised_today ? "Practised today" : stats.streak ? "Practise today to keep it" : "Start one today", tone: "text-saffron-600 bg-saffron-50" },
          { icon: Star, label: "Total XP", value: stats.total_xp, sub: `${stats.week_xp} this week`, tone: "text-emerald-700 bg-emerald-50" },
          { icon: BookOpen, label: "Lessons", value: data.course_completed_lessons, sub: `of ${data.course_total_lessons} available`, tone: "text-sky-700 bg-sky-50" },
          { icon: Target, label: "First-try accuracy", value: stats.exercises_answered ? `${Math.round(stats.first_try_accuracy * 100)}%` : "–", sub: `${stats.exercises_answered} answers`, tone: "text-coral-600 bg-coral-50" },
        ].map(({ icon: Icon, label, value, sub, tone }) => (
          <Card key={label} className="p-5">
            <div className={`grid size-10 place-items-center rounded-xl ${tone}`}><Icon className="size-5" /></div>
            <p className="mt-4 font-display text-3xl font-semibold tabular-nums text-ink-950">{value}</p>
            <p className="text-sm font-medium text-ink-800">{label}</p>
            <p className="text-xs text-ink-500">{sub}</p>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-xl">This week</h2>
            <span className="text-sm text-ink-500">Longest streak: {stats.longest_streak} days</span>
          </div>
          <WeekChart week={stats.week} goal={stats.daily_goal_xp} />
          <div className="mt-6 rounded-2xl bg-ivory-100 p-4">
            <div className="mb-2 flex justify-between text-sm"><span className="font-medium">{data.current_level.title}</span><span className="text-ink-500">{data.current_level.completed}/{data.current_level.total} lessons</span></div>
            <ProgressBar value={data.current_level.completed} max={Math.max(1, data.current_level.total)} label="Level progress" />
          </div>
        </Card>

        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex items-center gap-3">
              <div className="grid size-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><Repeat className="size-5" /></div>
              <div><h2 className="text-lg">Recommended revision</h2><p className="text-sm text-ink-500">{stats.due_reviews ? `${stats.due_reviews} item${stats.due_reviews > 1 ? "s" : ""} due` : "Nothing due right now"}</p></div>
            </div>
            {data.weaknesses.length > 0 && (
              <ul className="mt-4 flex flex-wrap gap-2">
                {data.weaknesses.map((w) => <li key={w.skill}><Badge tone="coral">{w.label}</Badge></li>)}
              </ul>
            )}
            <div className="mt-5 flex flex-wrap gap-2">
              {stats.due_reviews > 0 && <ButtonLink href="/review" size="sm">Start review</ButtonLink>}
              <ButtonLink href="/tutor?mode=revision_coach" size="sm" variant="secondary">Revision coach</ButtonLink>
            </div>
          </Card>

          <Link href="/tutor" className="group block">
            <Card className="flex items-center gap-4 p-6 transition group-hover:shadow-lift">
              <div className="grid size-12 place-items-center rounded-2xl bg-ink-950 text-saffron-300"><MessagesSquare className="size-5" /></div>
              <div className="flex-1"><h2 className="text-lg">Practise with your tutor</h2><p className="text-sm text-ink-500">Roleplays, questions and writing checks</p></div>
              <ArrowRight className="size-5 text-ink-400 transition group-hover:translate-x-1" />
            </Card>
          </Link>
        </div>
      </div>

      <Card className="p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-xl"><Award className="size-5 text-saffron-500" /> Recent achievements</h2>
          <Link href="/profile#achievements" className="text-sm font-medium text-emerald-700 hover:underline">See all</Link>
        </div>
        {data.recent_achievements.length ? (
          <ul className="grid gap-3 sm:grid-cols-3">
            {data.recent_achievements.map((a) => (
              <li key={a.code} className="flex items-center gap-3 rounded-2xl bg-saffron-50/60 p-3 ring-1 ring-saffron-100">
                <AchievementIcon icon={a.icon} earned />
                <div><p className="font-semibold text-ink-900">{a.title}</p><p className="text-xs text-ink-600">{a.description}</p></div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="flex items-center gap-2 text-sm text-ink-500"><Sparkles className="size-4" /> Complete your first lesson to earn your first achievement.</p>
        )}
      </Card>
    </div>
  );
}
