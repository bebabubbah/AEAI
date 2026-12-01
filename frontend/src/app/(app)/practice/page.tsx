"use client";

import { ArrowRight, Library, PenLine, Repeat, Theater } from "lucide-react";
import Link from "next/link";
import { Card, PageHeader } from "@/components/ui";

const items = [
  { href: "/practice/writing", icon: PenLine, title: "Writing lab", body: "Write in Arabic script or Latin letters. Get word-by-word checks and convert between scripts." },
  { href: "/review", icon: Repeat, title: "Spaced review", body: "Revisit the exercises you found hardest, at the right time." },
  { href: "/practice/vocabulary", icon: Library, title: "Vocabulary", body: "Browse and search every word and phrase you can learn in Al Ramsa." },
  { href: "/tutor", icon: Theater, title: "Roleplay with the tutor", body: "Practise real conversations: cafés, taxis, the souq, a majlis." },
];

export default function PracticePage() {
  return (
    <div>
      <PageHeader eyebrow="Practice" title="Sharpen your skills">Practice outside lessons. Everything you do here counts towards your weak spots and review.</PageHeader>
      <div className="grid gap-4 sm:grid-cols-2">
        {items.map(({ href, icon: Icon, title, body }) => (
          <Link key={href} href={href} className="group">
            <Card className="h-full p-6 transition group-hover:shadow-lift">
              <div className="grid size-12 place-items-center rounded-2xl bg-emerald-50 text-emerald-700"><Icon className="size-5" /></div>
              <h2 className="mt-5 flex items-center gap-2 text-xl">{title} <ArrowRight className="size-4 text-ink-400 transition group-hover:translate-x-1" /></h2>
              <p className="mt-1 text-ink-600">{body}</p>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
