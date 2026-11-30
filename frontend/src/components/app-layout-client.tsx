"use client";

import { usePathname } from "next/navigation";
import { AppShell, RequireAuth } from "@/components/shell";

export function AppLayoutClient({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  // Lesson players and onboarding are focused, full-screen experiences.
  const focused = pathname.startsWith("/onboarding") || /^\/learn\/\d+\/practice/.test(pathname) || pathname.startsWith("/review/session");
  return (
    <RequireAuth allowUnonboarded={pathname.startsWith("/onboarding")}>
      {focused ? <div className="min-h-dvh">{children}</div> : <AppShell>{children}</AppShell>}
    </RequireAuth>
  );
}
