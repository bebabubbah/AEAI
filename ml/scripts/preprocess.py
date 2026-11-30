"""Normalise, deduplicate and split dataset records deterministically (hash-based split)."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import _bootstrap  # noqa: F401

from app.language import arabic as ar
from app.language import latin as la


def norm_key(r: dict) -> str:
    f = ar.loose_normalize if ar.detect_script(r["input"]) == "ar" else la.plain_normalize
    return f"{r['task']}|{f(r['input'])}"


def split_of(key: str, val: float, test: float) -> str:
    h = int(hashlib.sha256(key.encode()).hexdigest(), 16) % 10_000 / 10_000
    return "test" if h < test else "val" if h < test + val else "train"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    ap.add_argument("--val", type=float, default=0.1)
    ap.add_argument("--test", type=float, default=0.1)
    args = ap.parse_args()
    seen: set[str] = set()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    files = {s: (out / f"{s}.jsonl").open("w", encoding="utf-8") for s in ("train", "val", "test")}
    counts: Counter[str] = Counter()
    dropped = 0
    for line in Path(args.input).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        r["input"], r["output"] = r["input"].strip(), r["output"].strip()
        if not r["input"] or not r["output"]:
            dropped += 1
            continue
        k = norm_key(r)
        if k in seen:
            dropped += 1
            continue
        seen.add(k)
        s = split_of(k, args.val, args.test)
        files[s].write(json.dumps(r, ensure_ascii=False) + "\n")
        counts[s] += 1
    for f in files.values():
        f.close()
    print(dict(counts), f"dropped={dropped}")


if __name__ == "__main__":
    main()
