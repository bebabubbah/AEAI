/**
 * Interface strings. The interface language is independent of the language being
 * learned (always Emirati Arabic) and of the explanation language (served by the API).
 *
 * To add a language: add a catalog below with the same keys and register it in
 * LOCALES with its text direction. Missing keys fall back to English.
 */

import { useMaybeAuth } from "./auth";

const en = {
  "nav.home": "Home",
  "nav.learn": "Learn",
  "nav.practice": "Practice",
  "nav.tutor": "Tutor",
  "nav.profile": "Profile",
  "nav.admin": "Admin",
  "nav.signout": "Sign out",
  "nav.review": "Review",
  "common.continue": "Continue",
  "common.check": "Check",
  "common.next": "Next",
  "common.save": "Save changes",
  "common.saved": "Saved",
  "common.cancel": "Cancel",
  "common.loading": "Loading…",
  "common.retry": "Try again",
  "common.hint": "Hint",
  "common.skip": "Skip",
  "common.back": "Back",
  "review.unverified": "Awaiting native-speaker review",
  "review.unverified_long":
    "This content was drafted by the prototype team and hasn't been verified by Al Ramsa's native Emirati teachers yet.",
  "script.arabic": "Arabic script",
  "script.latin": "Latin letters",
  "script.both": "Both",
  "verdict.correct": "Correct!",
  "verdict.accepted_variant": "Correct, alternative answer",
  "verdict.spelling_variant": "Correct, different spelling",
  "verdict.partial": "Almost",
  "verdict.incorrect": "Not quite",
} as const;

export type MessageKey = keyof typeof en;
type Catalog = Partial<Record<MessageKey, string>>;

export const LOCALES: Record<string, { name: string; dir: "ltr" | "rtl"; messages: Catalog }> = {
  en: { name: "English", dir: "ltr", messages: en },
};

export function translate(locale: string, key: MessageKey): string {
  return LOCALES[locale]?.messages[key] ?? en[key];
}

export function useT() {
  const locale = useMaybeAuth()?.me?.preferences.interface_language ?? "en";
  return (key: MessageKey) => translate(locale, key);
}

export const NATIVE_LANGUAGES: [string, string][] = [
  ["en", "English"], ["ar", "Arabic (another dialect or MSA)"], ["hi", "Hindi"], ["ur", "Urdu"], ["bn", "Bengali"],
  ["ml", "Malayalam"], ["ta", "Tamil"], ["tl", "Tagalog / Filipino"], ["fr", "French"], ["es", "Spanish"],
  ["de", "German"], ["ru", "Russian"], ["zh", "Chinese"], ["ja", "Japanese"], ["ko", "Korean"], ["tr", "Turkish"],
  ["fa", "Persian"], ["pt", "Portuguese"], ["it", "Italian"], ["id", "Indonesian"], ["sw", "Swahili"], ["other", "Other"],
];

export const EXPLANATION_LANGUAGES: [string, string, boolean][] = [
  ["en", "English", true],
  ["ar", "Arabic (coming later)", false],
  ["fr", "French (coming later)", false],
  ["hi", "Hindi (coming later)", false],
];
