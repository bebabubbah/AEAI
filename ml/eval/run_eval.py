"""Evaluate the AEAI language engine (and optionally a local LLM) on eval/benchmark.jsonl.

Baseline metrics are deterministic. With --llm, each teacher question is also sent to the
configured local model with AEAI's grounded prompt, and we report how often its output passes
lexicon validation and contains the expected Emirati form.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import _bootstrap  # noqa: F401

from app.language import arabic as ar
from app.language.lexicon import get_lexicon
from app.core.db import session_factory
from app.services.writing import analyze_text

BENCH = Path(__file__).with_name("benchmark.jsonl")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="Also evaluate the local LLM via Ollama")
    ap.add_argument("--model", default="qwen3.5:2b-q4_K_M")
    args = ap.parse_args()
    items = [json.loads(l) for l in BENCH.read_text(encoding="utf-8").splitlines() if l.strip()]
    with session_factory()() as db:
        lex = get_lexicon(db, include_unreviewed=True)
        by_task: dict[str, list[bool]] = {}
        failures = []
        for it in items:
            t = it["task"]
            if t == "latn_to_ar":
                got = lex.latin_to_arabic(it["input"]).output
                ok = ar.loose_normalize(got) == ar.loose_normalize(it["expected"])
            elif t == "ar_to_latn":
                got = lex.arabic_to_latin(it["input"]).output
                ok = got == it["expected"]
            elif t == "classify":
                toks = analyze_text(it["input"], lex).tokens
                got = toks[0]["status"] if toks else "none"
                ok = got == it["expected"]
            elif t == "teacher":
                hits = lex.search(it["input"].replace("How do I say", "").strip(" ?"), "en", limit=1)
                got = hits[0].arabic if hits else ""
                ok = got in it.get("expected_any", [it["expected"]])
            else:
                continue
            by_task.setdefault(t, []).append(ok)
            if not ok:
                failures.append((it["id"], it["input"], it["expected"], got))
        print("AEAI baseline (engine: aeai-baseline)")
        for t, r in by_task.items():
            print(f"  {t:12s} {sum(r)}/{len(r)}  ({100 * sum(r) / len(r):.0f}%)")
        for f in failures:
            print("  FAIL", f)

        if args.llm:
            from app.ai import prompts
            from app.ai.providers.base import ChatMessage
            from app.ai.providers.ollama import OllamaProvider
            from app.ai.validation import validate_generated

            p = OllamaProvider("http://localhost:11434", args.model, 120)
            if not p.is_available():
                print("LLM not available; skipping.")
                return
            accepted = contains = 0
            qa = [i for i in items if i["task"] == "teacher"]
            for it in qa:
                hits = lex.search(it["input"].replace("How do I say", "").strip(" ?"), "en", limit=3)
                msgs = [ChatMessage("system", prompts.system_prompt("teacher", "beginner", "en", "both")),
                        ChatMessage("system", prompts.grounding_context(hits, [], "en")), ChatMessage("user", it["input"])]
                out = p.generate(msgs, max_tokens=200).text
                rep = validate_generated(out, lex)
                accepted += rep.accepted
                contains += ar.loose_normalize(it["expected"]) in ar.loose_normalize(out)
                print(f"  [{it['id']}] accepted={rep.accepted} unverified={rep.unverified[:5]}\n    {out[:200]!r}")
            print(f"LLM {args.model}: validation pass {accepted}/{len(qa)}, contains expected form {contains}/{len(qa)}")


if __name__ == "__main__":
    main()
