"use client";

import clsx from "clsx";
import { Delete, Keyboard, Space } from "lucide-react";
import { useState } from "react";

const ROWS = [
  ["ض", "ص", "ث", "ق", "ف", "غ", "ع", "ه", "خ", "ح", "ج", "د"],
  ["ش", "س", "ي", "ب", "ل", "ا", "ت", "ن", "م", "ك", "ط"],
  ["ء", "ؤ", "ر", "ى", "ة", "و", "ز", "ظ", "ذ"],
  ["أ", "إ", "آ", "ئ", "چ", "گ", "ڤ", "؟", "،"],
];

/** On-screen Arabic keyboard for learners without an Arabic layout installed. */
export function ArabicKeyboard({ onKey, onBackspace, className }: { onKey: (ch: string) => void; onBackspace: () => void; className?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={className}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium text-ink-600 ring-1 ring-ink-200 hover:bg-ink-100">
        <Keyboard className="size-3.5" /> {open ? "Hide" : "Show"} Arabic keyboard
      </button>
      {open && (
        <div className="mt-3 select-none space-y-1.5 rounded-2xl bg-ink-100/70 p-2.5 animate-rise" dir="rtl" lang="ar">
          {ROWS.map((row, i) => (
            <div key={i} className="flex justify-center gap-1">
              {row.map((ch) => (
                <button key={ch} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => onKey(ch)}
                  className="h-10 min-w-0 flex-1 max-w-11 rounded-lg bg-white font-arabic text-lg text-ink-900 shadow-[0_1px_0_var(--color-ink-300)] active:translate-y-px active:shadow-none">
                  {ch}
                </button>
              ))}
            </div>
          ))}
          <div className="flex justify-center gap-1">
            <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => onKey(" ")} className={clsx("h-10 flex-[4] rounded-lg bg-white shadow-[0_1px_0_var(--color-ink-300)]")} aria-label="Space">
              <Space className="mx-auto size-4 text-ink-500" />
            </button>
            <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={onBackspace} className="h-10 flex-1 rounded-lg bg-white shadow-[0_1px_0_var(--color-ink-300)]" aria-label="Delete">
              <Delete className="mx-auto size-4 text-ink-500" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

/** Insert text at the caret of an input/textarea and return the new value. */
export function insertAtCaret(el: HTMLInputElement | HTMLTextAreaElement | null, value: string, insert: string): [string, number] {
  if (!el) return [value + insert, value.length + insert.length];
  const start = el.selectionStart ?? value.length;
  const end = el.selectionEnd ?? value.length;
  return [value.slice(0, start) + insert + value.slice(end), start + insert.length];
}

export function deleteAtCaret(el: HTMLInputElement | HTMLTextAreaElement | null, value: string): [string, number] {
  if (!el) return [value.slice(0, -1), Math.max(0, value.length - 1)];
  const start = el.selectionStart ?? value.length;
  const end = el.selectionEnd ?? value.length;
  if (start !== end) return [value.slice(0, start) + value.slice(end), start];
  if (start === 0) return [value, 0];
  const chars = Array.from(value.slice(0, start));
  chars.pop();
  const before = chars.join("");
  return [before + value.slice(end), before.length];
}
