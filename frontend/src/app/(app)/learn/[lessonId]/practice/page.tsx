"use client";

import { useParams } from "next/navigation";
import { useCallback } from "react";
import { SessionPlayer } from "@/components/player";
import { api } from "@/lib/api";
import type { SessionData } from "@/lib/types";

export default function LessonPracticePage() {
  const { lessonId } = useParams<{ lessonId: string }>();
  const start = useCallback(() => api.post<SessionData>(`/lessons/${lessonId}/sessions`), [lessonId]);
  return <SessionPlayer start={start} exitHref={`/learn/${lessonId}`} />;
}
