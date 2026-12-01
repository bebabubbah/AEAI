import { ArrowRight, BookOpenCheck, Languages, MessagesSquare, PenLine, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { LandingNav } from "@/components/landing-nav";
import { PrototypeBar } from "@/components/prototype-notice";
import { Logo } from "@/components/logo";

const pillars = [
  {
    icon: BookOpenCheck,
    title: "A real path, not a word list",
    body: "Structured levels from your first greeting to natural conversation, each lesson built around what you'll actually be able to do.",
  },
  {
    icon: MessagesSquare,
    title: "A tutor that teaches",
    body: "Practise roleplays at a café, in a taxi or in a majlis. Get corrections that explain why, grounded in the app's own curriculum.",
  },
  {
    icon: Languages,
    title: "Arabic script, Latin, or both",
    body: "Read and write شحالك or shḥālak or sh7alak. Al Ramsa knows the difference between a spelling variant and a mistake.",
  },
];

const audiences = ["Living in the UAE", "International students", "Emirati friends & family", "Arabic speakers from elsewhere", "Travellers", "Language lovers"];

export default function Landing() {
  return (
    <div className="min-h-dvh overflow-x-clip">
      <PrototypeBar />
      <LandingNav />

      <section className="relative">
        <div className="pattern-arch absolute inset-0 -z-10 [mask-image:radial-gradient(ellipse_at_top,black,transparent_70%)]" />
        <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-12 sm:px-8 lg:grid-cols-[1.15fr_1fr] lg:pt-20">
          <div className="animate-rise">
            <p className="eyebrow">Learn Emirati, feel at home · الرمسة</p>
            <h1 className="mt-4 text-[2.7rem] leading-[1.04] sm:text-6xl">
              Speak the Arabic you <em className="font-display italic text-emerald-700">actually hear</em> in the Emirates.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-600">
              Al Ramsa takes you from your very first word to confident conversation in Emirati Arabic, with lessons,
              practice and an AI tutor built around the dialect itself, not textbook Arabic.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link href="/register" className="inline-flex h-13 items-center gap-2 rounded-full bg-emerald-700 px-7 font-semibold text-ivory-50 shadow-lift transition hover:bg-emerald-800">
                Start learning free <ArrowRight className="size-4" />
              </Link>
              <Link href="/login" className="inline-flex h-13 items-center rounded-full bg-white px-7 font-semibold text-ink-900 ring-1 ring-ink-200 transition hover:bg-ivory-50">
                I already have an account
              </Link>
            </div>
            <p className="mt-5 text-sm text-ink-500">No Arabic needed to start. No credit card.</p>
          </div>

          <div className="relative animate-pop [animation-delay:120ms]">
            <div className="absolute -inset-6 -z-10 rounded-[2.5rem] bg-emerald-800/[0.06] blur-2xl" />
            <div className="rounded-[2rem] bg-emerald-900 p-7 text-ivory-50 shadow-lift sm:p-9">
              <div className="flex items-center justify-between text-xs text-emerald-200">
                <span className="font-semibold uppercase tracking-[0.16em]">Lesson 2 · How are you?</span>
                <span className="rounded-full bg-white/10 px-2.5 py-1">Beginner</span>
              </div>
              <p lang="ar" dir="rtl" className="mt-10 text-end text-6xl leading-[1.5] sm:text-7xl">شحالك؟</p>
              <div className="mt-4 flex items-baseline justify-between gap-4">
                <p className="font-display text-2xl italic text-emerald-100">shḥālak?</p>
                <p className="text-sm text-emerald-200">How are you? (to a man)</p>
              </div>
              <div className="mt-8 grid grid-cols-3 gap-2 text-center text-xs">
                {[["Arabic", "شحالج؟"], ["Latin", "shḥālich?"], ["Arabizi", "sh7alich?"]].map(([k, v]) => (
                  <div key={k} className="rounded-2xl bg-white/[0.07] px-2 py-3 ring-1 ring-white/10">
                    <p className="text-emerald-300">{k}</p>
                    <p className={k === "Arabic" ? "mt-1 font-arabic text-lg" : "mt-1 font-medium"} lang={k === "Arabic" ? "ar" : undefined}>{v}</p>
                  </div>
                ))}
              </div>
              <p className="mt-4 text-center text-xs text-emerald-200/80">All accepted. Talking to a woman? The ending changes to ‑ich.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-ink-200/70 bg-white/60">
        <div className="mx-auto grid max-w-6xl gap-8 px-5 py-16 sm:px-8 md:grid-cols-3">
          {pillars.map(({ icon: Icon, title, body }) => (
            <div key={title}>
              <div className="grid size-12 place-items-center rounded-2xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-100"><Icon className="size-5" /></div>
              <h2 className="mt-5 text-xl">{title}</h2>
              <p className="mt-2 leading-relaxed text-ink-600">{body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
        <div className="grid gap-12 lg:grid-cols-2">
          <div>
            <p className="eyebrow">Honest by design</p>
            <h2 className="mt-3 text-3xl sm:text-4xl">Language you can trust, and we tell you when it&apos;s still being checked.</h2>
            <p className="mt-4 leading-relaxed text-ink-600">
              Emirati Arabic varies between speakers, regions and generations, and it has no single standard spelling.
              Every word and sentence in Al Ramsa carries a review status. Content still awaiting native-speaker
              review is clearly marked, and the tutor will say “I don&apos;t know that yet” rather than invent Arabic.
            </p>
          </div>
          <ul className="grid gap-3 sm:grid-cols-2">
            {[
              [ShieldCheck, "Native-speaker review workflow", "Draft → review → approved → published."],
              [PenLine, "Spelling variants ≠ mistakes", "ة or ه, 7 or ḥ: we accept real-world spellings."],
              [Sparkles, "Works without paid AI", "The app's own curriculum-grounded tutor runs anywhere."],
              [MessagesSquare, "Dialect vs MSA, explained", "Know when you're speaking Emirati and when it's formal Arabic."],
            ].map(([Icon, t, d]) => {
              const I = Icon as typeof ShieldCheck;
              return (
                <li key={t as string} className="rounded-3xl bg-white p-5 ring-1 ring-ink-200/70">
                  <I className="size-5 text-emerald-700" />
                  <p className="mt-3 font-semibold text-ink-900">{t as string}</p>
                  <p className="mt-1 text-sm text-ink-600">{d as string}</p>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 pb-24 sm:px-8">
        <div className="overflow-hidden rounded-[2rem] bg-ink-950 px-7 py-14 text-center text-ivory-50 sm:px-14">
          <p className="eyebrow !text-saffron-300">For learners everywhere</p>
          <h2 className="mx-auto mt-3 max-w-2xl text-3xl !text-ivory-50 sm:text-4xl">Whoever you are, wherever you are, هلا والله.</h2>
          <div className="mx-auto mt-7 flex max-w-2xl flex-wrap justify-center gap-2">
            {audiences.map((a) => <span key={a} className="rounded-full bg-white/[0.08] px-3.5 py-1.5 text-sm ring-1 ring-white/10">{a}</span>)}
          </div>
          <Link href="/register" className="mt-10 inline-flex h-13 items-center gap-2 rounded-full bg-saffron-500 px-7 font-semibold text-ink-950 transition hover:bg-saffron-300">
            Create your free account <ArrowRight className="size-4" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-ink-200/70">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-10 text-sm text-ink-500 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <Logo />
          <p>A prototype concept prepared for Al Ramsa Institute (معهد الرمسة). Not an official Al Ramsa product. Lesson content is a draft awaiting review by native Emirati teachers.</p>
        </div>
      </footer>
    </div>
  );
}
