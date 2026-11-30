"use client";

import clsx from "clsx";
import { CheckCircle2, CircleAlert, Eye, RotateCcw, XCircle } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Exercise, GradeResult, Option } from "@/lib/types";
import { Ar, Phrase, useScript } from "./arabic";
import { ArabicKeyboard, deleteAtCaret, insertAtCaret } from "./arabic-keyboard";
import { AudioPlayer } from "./audio";
import { MixedText } from "./markdown";
import { Badge, Textarea } from "./ui";

/** A response object in the exact shape the grading API expects, or null while incomplete. */
export type Response = Record<string, unknown> | null;

interface RendererProps {
  exercise: Exercise;
  onChange: (r: Response) => void;
  disabled: boolean;
  result: GradeResult | null;
}

const ARABIC = /[؀-ۿ]/;
const isArabic = (s: string) => ARABIC.test(s);

/* ------------------------------------------------------------------ choice */

function OptionLabel({ o }: { o: Option }) {
  const script = useScript();
  if (!isArabic(o.text)) return <span className="text-[1.02rem]">{o.text}</span>;
  if (script === "latin" && o.latn) return <span className="text-lg font-medium">{o.latn}</span>;
  return (
    <span className="flex flex-col">
      <Ar className="text-2xl leading-[1.6]">{o.text}</Ar>
      {script === "both" && o.latn && <span className="translit text-sm">{o.latn}</span>}
    </span>
  );
}

function ChoiceExercise({ exercise, onChange, disabled, result }: RendererProps) {
  const [sel, setSel] = useState<string | null>(null);
  const correctIds = new Set(result?.expected.filter((e) => e.script === "id").map((e) => e.text) ?? []);
  const opts = exercise.payload.options ?? [];
  return (
    <div className="space-y-5">
      {exercise.type === "listening" && <ListeningPrompt exercise={exercise} />}
      {exercise.payload.question && <p className="text-xl leading-relaxed text-ink-900"><MixedText>{exercise.payload.question}</MixedText></p>}
      <div className="grid gap-3 sm:grid-cols-2" role="radiogroup">
        {opts.map((o, i) => {
          const chosen = sel === o.id;
          const showCorrect = result && correctIds.has(o.id);
          const showWrong = result && chosen && !correctIds.has(o.id);
          return (
            <button key={o.id} type="button" role="radio" aria-checked={chosen} disabled={disabled}
              onClick={() => { setSel(o.id); onChange({ option_id: o.id }); }}
              className={clsx("flex items-center gap-3 rounded-2xl bg-white p-4 text-start ring-1 transition",
                showCorrect ? "ring-2 ring-emerald-600 bg-emerald-50" : showWrong ? "ring-2 ring-coral-500 bg-coral-50 animate-shake" :
                chosen ? "ring-2 ring-emerald-600 shadow-soft" : "ring-ink-200 hover:ring-ink-300 disabled:hover:ring-ink-200")}>
              <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-ink-100 text-xs font-semibold text-ink-600">{i + 1}</span>
              <OptionLabel o={o} />
            </button>
          );
        })}
      </div>
    </div>
  );
}

function ListeningPrompt({ exercise }: { exercise: Exercise }) {
  const [reveal, setReveal] = useState(false);
  const text = exercise.payload.audio_text;
  return (
    <div className="flex flex-col items-center gap-3 rounded-3xl bg-emerald-50/60 p-6 ring-1 ring-emerald-100">
      <AudioPlayer audio={exercise.audio} text={text} />
      {!exercise.audio && text && (
        reveal ? <Ar className="text-3xl">{text}</Ar> : (
          <button type="button" onClick={() => setReveal(true)} className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-500 hover:text-ink-800">
            <Eye className="size-3.5" /> No audio on this device? Show the word instead
          </button>
        )
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ text input */

function expectsArabic(ex: Exercise): boolean {
  const p = ex.payload;
  if (ex.type === "arabic_spelling") return true;
  if (ex.type === "transliteration_spelling") return false;
  if (ex.type === "translation") return p.target !== "en";
  return true;
}

function TextExercise({ exercise, onChange, disabled }: RendererProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const p = exercise.payload;
  const arabicTarget = expectsArabic(exercise);
  const script = useScript();
  const update = (v: string) => { setValue(v); onChange(v.trim() ? { text: v } : null); };

  const placeholder = exercise.type === "transliteration_spelling" ? "Type in Latin letters, e.g. shhalak or sh7alak"
    : exercise.type === "arabic_spelling" ? "اكتب بالعربي…"
    : p.target === "en" ? "Type the English meaning"
    : script === "latin" ? "Type in Latin letters (or Arabic script)" : "Type in Arabic script or Latin letters";

  return (
    <div className="space-y-5">
      <TextPrompt exercise={exercise} />
      <Textarea ref={ref} dir="auto" rows={2} value={value} disabled={disabled} placeholder={placeholder}
        onChange={(e) => update(e.target.value)} aria-label="Your answer" spellCheck={false} autoCapitalize="off" autoCorrect="off"
        className="min-h-0 text-xl" onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) e.preventDefault(); }} />
      {arabicTarget && !disabled && exercise.type !== "transliteration_spelling" && (
        <ArabicKeyboard
          onKey={(ch) => { const [v, pos] = insertAtCaret(ref.current, value, ch); update(v); requestAnimationFrame(() => ref.current?.setSelectionRange(pos, pos)); }}
          onBackspace={() => { const [v, pos] = deleteAtCaret(ref.current, value); update(v); requestAnimationFrame(() => ref.current?.setSelectionRange(pos, pos)); }}
        />
      )}
    </div>
  );
}

function TextPrompt({ exercise }: { exercise: Exercise }) {
  const p = exercise.payload;
  switch (exercise.type) {
    case "translation":
      return p.source?.script === "ar" ? (
        <div className="flex items-center gap-4">
          <Phrase arabic={p.source.text} transliteration={p.source.latn} size="lg" />
          <AudioPlayer audio={exercise.audio} text={p.source.text} compact />
        </div>
      ) : <p className="font-display text-3xl text-ink-950">“{p.source?.text}”</p>;
    case "fill_blank":
      return (
        <div className="space-y-2">
          {p.sentence && <Phrase arabic={p.sentence.ar} transliteration={p.sentence.latn} size="lg" />}
          {p.translation && <p className="text-ink-600">{p.translation}</p>}
        </div>
      );
    case "arabic_spelling":
      return <div><p className="text-3xl font-medium text-ink-950">{p.prompt?.latn}</p><p className="mt-1 text-ink-600">“{p.prompt?.en}”</p></div>;
    case "transliteration_spelling":
      return (
        <div className="flex items-center gap-4">
          <div><Ar className="text-5xl leading-[1.6]">{p.prompt?.ar}</Ar><p className="mt-1 text-ink-600">“{p.prompt?.en}”</p></div>
          <AudioPlayer audio={exercise.audio} text={p.prompt?.ar} compact />
        </div>
      );
    case "listening":
      return <><ListeningPrompt exercise={exercise} />{p.question && <p className="text-lg">{p.question}</p>}</>;
    case "conversation_response":
      return <Dialogue exercise={exercise} />;
    default:
      return p.question ? <p className="text-xl"><MixedText>{p.question}</MixedText></p> : null;
  }
}

function Dialogue({ exercise }: { exercise: Exercise }) {
  const p = exercise.payload;
  return (
    <div className="space-y-3">
      {p.context?.map((line, i) => (
        <div key={i} className="flex items-start gap-3">
          <span className="mt-1 grid size-9 shrink-0 place-items-center rounded-full bg-emerald-100 text-xs font-bold text-emerald-800">{line.speaker}</span>
          <div className="rounded-3xl rounded-ss-md bg-white px-5 py-3 ring-1 ring-ink-200/70">
            <Phrase arabic={line.ar} transliteration={line.latn} translation={line.en} />
          </div>
          <AudioPlayer audio={null} text={line.ar} compact className="mt-2" />
        </div>
      ))}
      {p.task && <p className="pt-2 font-medium text-ink-800">{p.task}</p>}
    </div>
  );
}

/* ------------------------------------------------------------------ tiles */

function TileExercise({ exercise, onChange, disabled }: RendererProps) {
  const tiles = useMemo(() => (exercise.payload.tiles ?? []).map((t, i) => ({ t, i })), [exercise]);
  const [picked, setPicked] = useState<number[]>([]);
  const script = useScript();
  useEffect(() => { onChange(picked.length ? { tokens: picked.map((i) => tiles[i].t) } : null); }, [picked, tiles, onChange]);
  const rtl = tiles.some(({ t }) => isArabic(t));
  return (
    <div className="space-y-6">
      {exercise.payload.translation && <p className="font-display text-2xl text-ink-950">“{exercise.payload.translation}”</p>}
      {exercise.type === "sentence_construction" && <p className="text-sm text-ink-500">Not every tile is needed.</p>}
      <div data-testid="tile-answer" dir={rtl ? "rtl" : "ltr"} className="flex min-h-20 flex-wrap items-center gap-2 rounded-2xl border-2 border-dashed border-ink-200 bg-white/60 p-3" aria-label="Your sentence">
        {picked.length === 0 && <span className="px-2 text-sm text-ink-400" dir="ltr">Tap the words below in order</span>}
        {picked.map((i) => (
          <button key={i} type="button" disabled={disabled} onClick={() => setPicked((p) => p.filter((x) => x !== i))}
            className="rounded-xl bg-emerald-700 px-4 py-2 text-ivory-50 shadow-soft animate-pop">
            <Ar className="text-xl">{tiles[i].t}</Ar>
          </button>
        ))}
      </div>
      <div data-testid="tile-bank" dir={rtl ? "rtl" : "ltr"} className="flex flex-wrap justify-center gap-2">
        {tiles.map(({ t, i }) => {
          const used = picked.includes(i);
          return (
            <button key={i} type="button" disabled={disabled || used} onClick={() => setPicked((p) => [...p, i])}
              className={clsx("rounded-xl px-4 py-2 ring-1 transition", used ? "bg-ink-100 text-transparent ring-ink-100" : "bg-white text-ink-900 ring-ink-200 shadow-[0_2px_0_var(--color-ink-200)] hover:ring-ink-300 active:translate-y-px")}>
              <Ar className="text-xl">{t}</Ar>
            </button>
          );
        })}
      </div>
      {script !== "arabic" && !disabled && picked.length > 0 && (
        <button type="button" onClick={() => setPicked([])} className="inline-flex items-center gap-1 text-xs text-ink-500 hover:text-ink-800"><RotateCcw className="size-3" /> Clear</button>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ matching */

function MatchingExercise({ exercise, onChange, disabled, result }: RendererProps) {
  const left = exercise.payload.left ?? [];
  const right = exercise.payload.right ?? [];
  const [pairs, setPairs] = useState<Record<string, string>>({});
  const [active, setActive] = useState<string | null>(null);
  useEffect(() => { onChange(Object.keys(pairs).length === left.length ? { pairs } : null); }, [pairs, left.length, onChange]);
  const wrong = new Set(result?.details.wrong ?? []);
  const colors = ["bg-emerald-100 ring-emerald-400", "bg-saffron-100 ring-saffron-300", "bg-sky-100 ring-sky-600/40", "bg-coral-100 ring-coral-500/40", "bg-ink-200 ring-ink-400"];
  const colorOf = (l: string) => colors[left.findIndex((x) => x.id === l) % colors.length];
  const rightToLeft = Object.fromEntries(Object.entries(pairs).map(([l, r]) => [r, l]));

  const pickRight = (r: string) => {
    if (!active) return;
    setPairs((p) => {
      const next = Object.fromEntries(Object.entries(p).filter(([l, rr]) => l !== active && rr !== r));
      return { ...next, [active]: r };
    });
    setActive(null);
  };

  return (
    <div className="space-y-3">
      <p className="text-sm text-ink-500">Tap an item on the left, then its match on the right.</p>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-2.5" data-testid="match-left">
          {left.map((o) => (
            <button key={o.id} type="button" disabled={disabled} onClick={() => setActive(o.id)}
              className={clsx("flex min-h-16 w-full items-center justify-center rounded-2xl p-3 ring-1 transition",
                pairs[o.id] ? colorOf(o.id) : "bg-white ring-ink-200", active === o.id && "ring-2 ring-emerald-700",
                result && wrong.has(o.id) && "ring-2 ring-coral-500")}>
              <OptionLabel o={o} />
            </button>
          ))}
        </div>
        <div className="space-y-2.5" data-testid="match-right">
          {right.map((o) => {
            const l = rightToLeft[o.id];
            return (
              <button key={o.id} type="button" disabled={disabled || !active} onClick={() => pickRight(o.id)}
                className={clsx("flex min-h-16 w-full items-center justify-center rounded-2xl p-3 text-center ring-1 transition",
                  l ? colorOf(l) : "bg-white ring-ink-200", active && !disabled && "hover:ring-emerald-500")}>
                <OptionLabel o={o} />
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ writing */

function WritingExercise({ exercise, onChange, disabled }: RendererProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const update = (v: string) => { setValue(v); onChange(v.trim() ? { text: v } : null); };
  const words = value.trim() ? value.trim().split(/\s+/).length : 0;
  return (
    <div className="space-y-4">
      <p className="text-xl leading-relaxed text-ink-900">{exercise.payload.task}</p>
      {exercise.payload.suggested_words && (
        <div className="flex flex-wrap gap-2">
          <span className="text-sm text-ink-500">Useful words:</span>
          {exercise.payload.suggested_words.map((w) => (
            <button key={w} type="button" disabled={disabled} onClick={() => update((value ? value + " " : "") + w)} className="rounded-full bg-emerald-50 px-3 py-0.5 ring-1 ring-emerald-100 hover:bg-emerald-100">
              <Ar className="text-lg">{w}</Ar>
            </button>
          ))}
        </div>
      )}
      <Textarea ref={ref} dir="auto" rows={4} value={value} disabled={disabled} onChange={(e) => update(e.target.value)} aria-label="Your writing" className="text-xl" spellCheck={false} />
      <div className="flex items-center justify-between">
        {!disabled ? (
          <ArabicKeyboard
            onKey={(ch) => { const [v, pos] = insertAtCaret(ref.current, value, ch); update(v); requestAnimationFrame(() => ref.current?.setSelectionRange(pos, pos)); }}
            onBackspace={() => { const [v, pos] = deleteAtCaret(ref.current, value); update(v); requestAnimationFrame(() => ref.current?.setSelectionRange(pos, pos)); }}
          />
        ) : <span />}
        <span className="text-xs tabular-nums text-ink-500">{words} word{words === 1 ? "" : "s"}</span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ dispatcher */

export function ExerciseRenderer(props: RendererProps) {
  const { exercise } = props;
  const p = exercise.payload;
  if (exercise.type === "matching") return <MatchingExercise {...props} />;
  if (exercise.type === "word_order" || exercise.type === "sentence_construction") return <TileExercise {...props} />;
  if (exercise.type === "writing") return <WritingExercise {...props} />;
  if (exercise.type === "multiple_choice" || p.answer_format === "choice") return <ChoiceExercise {...props} />;
  return <TextExercise {...props} />;
}

export const TYPE_LABELS: Record<string, string> = {
  multiple_choice: "Choose", translation: "Translate", fill_blank: "Fill the gap", sentence_construction: "Build the sentence",
  word_order: "Word order", matching: "Match", arabic_spelling: "Arabic spelling", transliteration_spelling: "Latin spelling",
  listening: "Listen", writing: "Write", grammar: "Grammar", conversation_response: "Reply",
};

/* ------------------------------------------------------------------ feedback */

export function Feedback({ result, exercise }: { result: GradeResult; exercise: Exercise }) {
  const good = result.passed;
  const tone = good ? "bg-emerald-50 ring-emerald-200" : result.verdict === "partial" ? "bg-saffron-50 ring-saffron-100" : "bg-coral-50 ring-coral-100";
  const Icon = good ? CheckCircle2 : result.verdict === "partial" ? CircleAlert : XCircle;
  const textExpected = result.expected.filter((e) => e.script !== "id");
  const optionById = Object.fromEntries((exercise.payload.options ?? []).map((o) => [o.id, o]));
  const expectedOptions = result.expected.filter((e) => e.script === "id" && optionById[e.text]).map((e) => optionById[e.text]);
  return (
    <div className={clsx("rounded-3xl p-5 ring-1 animate-rise", tone)} role="status" aria-live="polite">
      <div className="flex items-start gap-3">
        <Icon className={clsx("mt-0.5 size-6 shrink-0", good ? "text-emerald-600" : result.verdict === "partial" ? "text-saffron-600" : "text-coral-600")} />
        <div className="min-w-0 flex-1 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-lg font-semibold text-ink-950"><MixedText>{result.message}</MixedText></p>
            {result.verdict === "spelling_variant" && <Badge tone="emerald">Spelling variant</Badge>}
            {result.verdict === "accepted_variant" && <Badge tone="emerald">Alternative answer</Badge>}
            {typeof result.xp === "number" && result.xp > 0 && <Badge tone="saffron">+{result.xp} XP</Badge>}
          </div>
          {result.notes.map((n) => <p key={n} className="text-sm text-ink-700"><MixedText>{n}</MixedText></p>)}
          {result.diff.length > 0 && !good && (
            <div dir="auto" className="flex flex-wrap gap-1.5" aria-label="Word by word">
              {result.diff.map((d, i) => (
                <span key={i} className={clsx("rounded-lg px-2 py-0.5 text-lg",
                  d.status === "ok" ? "bg-emerald-100 text-emerald-900" : d.status === "missing" ? "border border-dashed border-coral-500 text-coral-700" :
                  d.status === "extra" ? "bg-ink-200 text-ink-600 line-through" : "bg-coral-100 text-coral-700")}
                  title={d.status === "missing" ? "Missing" : d.expected ? `Expected: ${d.expected}` : d.status}>
                  <bdi lang={isArabic(d.token) ? "ar" : undefined}>{d.token}</bdi>
                  {d.expected && <span className="ms-1 text-sm text-ink-600">→ <bdi>{d.expected}</bdi></span>}
                </span>
              ))}
            </div>
          )}
          {result.details.criteria && (
            <ul className="space-y-1 text-sm">
              {result.details.criteria.map((c) => (
                <li key={c.id} className="flex items-center gap-2">
                  {c.met ? <CheckCircle2 className="size-4 text-emerald-600" /> : <XCircle className={clsx("size-4", c.required ? "text-coral-500" : "text-ink-300")} />}
                  <span className={c.met ? "text-ink-800" : "text-ink-600"}>{c.description}{!c.required && " (bonus)"}</span>
                </li>
              ))}
            </ul>
          )}
          {result.details.analysis?.issues && result.details.analysis.issues.filter((i) => i.severity !== "info").length > 0 && (
            <ul className="space-y-1 text-sm text-ink-700">
              {result.details.analysis.issues.filter((i) => i.severity !== "info").map((i, k) => <li key={k}>• <MixedText>{i.message}</MixedText></li>)}
            </ul>
          )}
          {(!good || result.verdict !== "correct") && (textExpected.length > 0 || expectedOptions.length > 0) && (
            <div className="rounded-2xl bg-white/80 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-ink-500">{good ? "Model answer" : "Correct answer"}</p>
              {textExpected.slice(0, 2).map((e) => (
                <p key={e.text} className="mt-1">{e.script === "ar" ? <Ar className="text-2xl">{e.text}</Ar> : <span className={e.script === "latn" ? "translit text-lg" : "text-lg"}>{e.text}</span>}</p>
              ))}
              {expectedOptions.map((o) => <div key={o.id} className="mt-1"><OptionLabel o={o} /></div>)}
            </div>
          )}
          {result.explanation && <p className="text-sm text-ink-600"><MixedText>{result.explanation}</MixedText></p>}
        </div>
      </div>
    </div>
  );
}
