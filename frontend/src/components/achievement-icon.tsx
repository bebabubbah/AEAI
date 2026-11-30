import clsx from "clsx";
import { Award, BookOpen, Drama, Flame, Footprints, MessageCircle, PenLine, Repeat, Sparkles, Star } from "lucide-react";

const ICONS: Record<string, typeof Award> = {
  footprints: Footprints, "book-open": BookOpen, sparkles: Sparkles, flame: Flame, star: Star,
  "message-circle": MessageCircle, drama: Drama, "pen-line": PenLine, repeat: Repeat, award: Award,
};

export function AchievementIcon({ icon, earned }: { icon: string; earned?: boolean }) {
  const Icon = ICONS[icon] ?? Award;
  return (
    <span className={clsx("grid size-11 shrink-0 place-items-center rounded-2xl", earned ? "bg-saffron-500 text-ink-950" : "bg-ink-100 text-ink-400")}>
      <Icon className="size-5" aria-hidden />
    </span>
  );
}
