"use client";

import clsx from "clsx";
import {
  BookOpen, ClipboardCheck, FileAudio, FolderTree, Gauge, History, Home, LogOut, MessagesSquare,
  PenLine, Shield, Sparkles, User, Users, Building2, Library,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import { useT } from "@/lib/i18n";
import { Logo } from "./logo";
import { PrototypeNote } from "./prototype-notice";
import { Spinner } from "./ui";

export function RequireAuth({ children, allowUnonboarded = false, staffOnly = false }: { children: React.ReactNode; allowUnonboarded?: boolean; staffOnly?: boolean }) {
  const { me, loading, signedOut } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  const needsLogin = !loading && !me;
  const needsOnboarding = !loading && me && !me.preferences.onboarding_completed && !allowUnonboarded && !me.is_staff;
  const forbidden = !loading && me && staffOnly && !me.is_staff;

  useEffect(() => {
    if (needsLogin) router.replace(signedOut ? "/login" : `/login?next=${encodeURIComponent(pathname)}`);
    else if (needsOnboarding) router.replace("/onboarding");
    else if (forbidden) router.replace("/dashboard");
  }, [needsLogin, needsOnboarding, forbidden, router, pathname, signedOut]);

  if (loading || needsLogin || needsOnboarding || forbidden) return <Spinner />;
  return <>{children}</>;
}

const learnerNav = [
  { href: "/dashboard", key: "nav.home", icon: Home },
  { href: "/learn", key: "nav.learn", icon: BookOpen },
  { href: "/practice", key: "nav.practice", icon: PenLine },
  { href: "/tutor", key: "nav.tutor", icon: MessagesSquare },
  { href: "/profile", key: "nav.profile", icon: User },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const t = useT();
  const { me, logout } = useAuth();
  const router = useRouter();
  const active = (href: string) => pathname === href || pathname.startsWith(href + "/");

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[17rem_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col border-e border-ink-200/70 bg-ivory-50/80 px-5 py-6 backdrop-blur lg:flex">
        <Link href="/dashboard" className="mb-10 px-2"><Logo /></Link>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
          {learnerNav.map(({ href, key, icon: Icon }) => (
            <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}
              className={clsx("flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-[0.95rem] font-medium transition",
                active(href) ? "bg-emerald-700 text-ivory-50 shadow-soft" : "text-ink-700 hover:bg-ink-100")}>
              <Icon className="size-[1.15rem]" aria-hidden /> {t(key)}
            </Link>
          ))}
          {me?.is_staff && (
            <Link href="/admin" className="mt-4 flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-[0.95rem] font-medium text-ink-700 ring-1 ring-ink-200 hover:bg-ink-100">
              <Shield className="size-[1.15rem]" aria-hidden /> {t("nav.admin")}
            </Link>
          )}
        </nav>
        <div className="rounded-2xl bg-white p-3 ring-1 ring-ink-200/70">
          <p className="truncate text-sm font-semibold text-ink-900">{me?.profile.display_name}</p>
          <p className="truncate text-xs text-ink-500">{me?.email}</p>
          <PrototypeNote className="mt-2 text-[0.7rem] leading-snug text-ink-400" />
          <button onClick={async () => { await logout(); router.replace("/login"); }}
            className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-ink-600 hover:text-coral-600">
            <LogOut className="size-3.5" /> {t("nav.signout")}
          </button>
        </div>
      </aside>

      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-ink-200/70 bg-ivory-100/90 px-4 py-3 backdrop-blur lg:hidden">
        <Link href="/dashboard"><Logo /></Link>
        {me?.is_staff && <Link href="/admin" className="rounded-full px-3 py-1.5 text-sm font-medium text-ink-700 ring-1 ring-ink-200">{t("nav.admin")}</Link>}
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 pb-28 pt-6 sm:px-6 lg:px-10 lg:pb-16 lg:pt-10">{children}</main>

      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-ink-200/70 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden" aria-label="Main">
        {learnerNav.map(({ href, key, icon: Icon }) => (
          <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}
            className={clsx("flex flex-col items-center gap-0.5 py-2.5 text-[0.7rem] font-medium", active(href) ? "text-emerald-700" : "text-ink-500")}>
            <Icon className="size-5" aria-hidden /> {t(key)}
          </Link>
        ))}
      </nav>
    </div>
  );
}

const adminNav = [
  { href: "/admin", label: "Overview", icon: Gauge, exact: true },
  { href: "/admin/content", label: "Curriculum", icon: FolderTree },
  { href: "/admin/vocabulary", label: "Lexicon", icon: Library },
  { href: "/admin/review", label: "Language review", icon: ClipboardCheck },
  { href: "/admin/audio", label: "Audio", icon: FileAudio },
  { href: "/admin/scenarios", label: "Tutor scenarios", icon: Sparkles },
  { href: "/admin/users", label: "Users", icon: Users, adminOnly: true },
  { href: "/admin/organizations", label: "Organisations", icon: Building2, adminOnly: true },
  { href: "/admin/audit", label: "Audit log", icon: History },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { me } = useAuth();
  return (
    <div className="min-h-dvh bg-ivory-50 lg:grid lg:grid-cols-[16rem_1fr]">
      <aside className="border-e border-ink-200/70 bg-ink-950 px-4 py-6 text-ivory-100 lg:sticky lg:top-0 lg:h-dvh">
        <div className="mb-8 flex items-center justify-between px-2">
          <Link href="/admin"><Logo tone="light" /></Link>
          <span className="rounded-full bg-white/10 px-2 py-0.5 text-[0.65rem] font-semibold uppercase tracking-wider">Studio</span>
        </div>
        <nav className="flex gap-1 overflow-x-auto lg:flex-col" aria-label="Admin">
          {adminNav.filter((n) => !n.adminOnly || me?.role === "admin").map(({ href, label, icon: Icon, exact }) => {
            const on = exact ? pathname === href : pathname.startsWith(href);
            return (
              <Link key={href} href={href} aria-current={on ? "page" : undefined}
                className={clsx("flex shrink-0 items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition", on ? "bg-emerald-700 text-white" : "text-ivory-200/80 hover:bg-white/10")}>
                <Icon className="size-4" aria-hidden /> {label}
              </Link>
            );
          })}
        </nav>
        <Link href="/dashboard" className="mt-8 hidden px-3 text-xs text-ivory-200/70 hover:text-white lg:block">← Back to learning</Link>
      </aside>
      <main className="min-w-0 px-4 py-6 sm:px-8 lg:py-10">{children}</main>
    </div>
  );
}
