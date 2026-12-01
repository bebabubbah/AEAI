"use client";

import { Crown } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AchievementIcon } from "@/components/achievement-icon";
import { Alert, Badge, Button, ButtonLink, Card, Field, Input, PageHeader, Select, Textarea } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import { EXPLANATION_LANGUAGES, LOCALES, NATIVE_LANGUAGES } from "@/lib/i18n";
import type { AchievementT, Me } from "@/lib/types";

function useSaver() {
  const [state, setState] = useState<{ busy: boolean; ok: string | null; error: string | null }>({ busy: false, ok: null, error: null });
  const run = async (fn: () => Promise<unknown>, okMsg = "Saved.") => {
    setState({ busy: true, ok: null, error: null });
    try { await fn(); setState({ busy: false, ok: okMsg, error: null }); }
    catch (e) { setState({ busy: false, ok: null, error: e instanceof ApiError ? e.message : "Couldn't save." }); }
  };
  return { ...state, run };
}

export default function ProfilePage() {
  const { me, setMe, logout } = useAuth();
  const router = useRouter();
  const achievements = useApi<AchievementT[]>("/progress/achievements");
  const [profile, setProfile] = useState({ display_name: me?.profile.display_name ?? "", bio: me?.profile.bio ?? "", timezone: me?.profile.timezone ?? "UTC" });
  const [prefs, setPrefs] = useState({ ...me!.preferences });
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const p1 = useSaver(), p2 = useSaver(), p3 = useSaver();
  if (!me) return null;

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Account" title="Profile & preferences"
        actions={<Button variant="secondary" onClick={async () => { await logout(); router.replace("/login"); }}>Sign out</Button>} />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <h2 className="mb-4 text-xl">Profile</h2>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); p1.run(async () => setMe(await api.patch<Me>("/me/profile", { display_name: profile.display_name, bio: profile.bio || null, timezone: profile.timezone }))); }}>
            <Field label="Name" htmlFor="dn"><Input id="dn" value={profile.display_name} maxLength={80} onChange={(e) => setProfile({ ...profile, display_name: e.target.value })} /></Field>
            <Field label="About you" htmlFor="bio"><Textarea id="bio" maxLength={500} value={profile.bio} onChange={(e) => setProfile({ ...profile, bio: e.target.value })} /></Field>
            <Field label="Time zone" htmlFor="tz" hint="Used for streaks and daily goals.">
              <Select id="tz" value={profile.timezone} onChange={(e) => setProfile({ ...profile, timezone: e.target.value })}>
                {Array.from(new Set([profile.timezone, ...(Intl.supportedValuesOf?.("timeZone") ?? ["UTC", "Asia/Dubai"])])).map((tz) => <option key={tz}>{tz}</option>)}
              </Select>
            </Field>
            {p1.error && <Alert tone="error">{p1.error}</Alert>}{p1.ok && <Alert tone="success">{p1.ok}</Alert>}
            <Button type="submit" loading={p1.busy}>Save profile</Button>
          </form>
        </Card>

        <Card className="p-6">
          <h2 className="mb-4 text-xl">Learning preferences</h2>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); p2.run(async () => setMe(await api.patch<Me>("/me/preferences", {
            native_language: prefs.native_language, interface_language: prefs.interface_language, explanation_language: prefs.explanation_language,
            script_preference: prefs.script_preference, daily_goal_minutes: prefs.daily_goal_minutes }))); }}>
            <Field label="Show Arabic as" htmlFor="sp">
              <Select id="sp" value={prefs.script_preference} onChange={(e) => setPrefs({ ...prefs, script_preference: e.target.value as Me["preferences"]["script_preference"] })}>
                <option value="both">Arabic script + Latin transliteration</option><option value="arabic">Arabic script only</option><option value="latin">Latin transliteration only</option>
              </Select>
            </Field>
            <Field label="Daily goal" htmlFor="dg">
              <Select id="dg" value={prefs.daily_goal_minutes} onChange={(e) => setPrefs({ ...prefs, daily_goal_minutes: Number(e.target.value) })}>
                {[5, 10, 15, 20, 30].map((m) => <option key={m} value={m}>{m} minutes a day ({m * 4} XP)</option>)}
              </Select>
            </Field>
            <Field label="Explanation language" htmlFor="el">
              <Select id="el" value={prefs.explanation_language} onChange={(e) => setPrefs({ ...prefs, explanation_language: e.target.value })}>
                {EXPLANATION_LANGUAGES.map(([c, n, on]) => <option key={c} value={c} disabled={!on}>{n}</option>)}
              </Select>
            </Field>
            <Field label="Interface language" htmlFor="il">
              <Select id="il" value={prefs.interface_language} onChange={(e) => setPrefs({ ...prefs, interface_language: e.target.value })}>
                {Object.entries(LOCALES).map(([c, l]) => <option key={c} value={c}>{l.name}</option>)}
              </Select>
            </Field>
            <Field label="Native language" htmlFor="nl">
              <Select id="nl" value={prefs.native_language ?? ""} onChange={(e) => setPrefs({ ...prefs, native_language: e.target.value })}>
                {NATIVE_LANGUAGES.map(([c, n]) => <option key={c} value={c === "other" ? "und" : c}>{n}</option>)}
              </Select>
            </Field>
            {p2.error && <Alert tone="error">{p2.error}</Alert>}{p2.ok && <Alert tone="success">{p2.ok}</Alert>}
            <div className="flex flex-wrap gap-2"><Button type="submit" loading={p2.busy}>Save preferences</Button><ButtonLink href="/onboarding/placement" variant="secondary">Retake placement</ButtonLink></div>
          </form>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <h2 className="mb-1 text-xl">Plan</h2>
          <div className="mb-4 flex items-center gap-2"><Badge tone={me.plan === "free" ? "ink" : "saffron"} icon={me.plan !== "free" ? <Crown className="size-3" /> : undefined}>{me.plan}</Badge>
            {me.subscription?.is_development && <Badge tone="coral">Development mode, no payment taken</Badge>}</div>
          <ButtonLink href="/plans" variant="secondary">View plans</ButtonLink>
        </Card>
        <Card className="p-6">
          <h2 className="mb-4 text-xl">Change password</h2>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); p3.run(async () => { await api.post("/auth/change-password", pw); setPw({ current_password: "", new_password: "" }); }, "Password changed. Other devices were signed out."); }}>
            <Input type="password" autoComplete="current-password" placeholder="Current password" aria-label="Current password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} />
            <Input type="password" autoComplete="new-password" placeholder="New password (10+ characters)" aria-label="New password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
            {p3.error && <Alert tone="error">{p3.error}</Alert>}{p3.ok && <Alert tone="success">{p3.ok}</Alert>}
            <Button type="submit" loading={p3.busy} disabled={!pw.current_password || !pw.new_password}>Update password</Button>
          </form>
        </Card>
      </div>

      <Card className="p-6" id="achievements">
        <h2 className="mb-4 text-xl">Achievements</h2>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {achievements.data?.map((a) => (
            <li key={a.code} className={`flex items-center gap-3 rounded-2xl p-3 ring-1 ${a.earned ? "bg-saffron-50/60 ring-saffron-100" : "ring-ink-200/70"}`}>
              <AchievementIcon icon={a.icon} earned={a.earned} />
              <div><p className={`font-semibold ${a.earned ? "text-ink-900" : "text-ink-500"}`}>{a.title}</p><p className="text-xs text-ink-500">{a.earned && a.earned_at ? `Earned ${new Date(a.earned_at).toLocaleDateString()}` : a.description}</p></div>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="p-6">
        <h2 className="text-xl">Delete account</h2>
        <p className="mt-1 text-sm text-ink-600">Permanently deletes your account, progress and tutor conversations.</p>
        <Button variant="danger" className="mt-4" onClick={async () => {
          if (!window.confirm("Delete your Al Ramsa account permanently? This can't be undone.")) return;
          try { await api.del("/me"); await logout().catch(() => {}); router.replace("/"); } catch (e) { alert(e instanceof ApiError ? e.message : "Couldn't delete."); }
        }}>Delete my account</Button>
      </Card>
    </div>
  );
}
