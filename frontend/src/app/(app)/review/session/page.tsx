"use client";

import { useCallback } from "react";
import { SessionPlayer } from "@/components/player";
import { api } from "@/lib/api";
import type { SessionData } from "@/lib/types";

export default function ReviewSessionPage() {
  const start = useCallback(() => api.post<SessionData>("/review/sessions"), []);
  return <SessionPlayer start={start} exitHref="/review" />;
}
