"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Logo } from "./logo";

export function LandingNav() {
  const { me } = useAuth();
  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5 sm:px-8">
      <Link href="/" aria-label="Al Ramsa home"><Logo /></Link>
      <nav className="flex items-center gap-2">
        {me ? (
          <Link href="/dashboard" className="rounded-full bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-ivory-50 hover:bg-emerald-800">Go to dashboard</Link>
        ) : (
          <>
            <Link href="/login" className="rounded-full px-4 py-2.5 text-sm font-semibold text-ink-700 hover:bg-ink-100">Sign in</Link>
            <Link href="/register" className="rounded-full bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-ivory-50 hover:bg-emerald-800">Get started</Link>
          </>
        )}
      </nav>
    </header>
  );
}
