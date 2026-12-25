from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import asdict
from typing import List, Optional

from brandname_gen import BrandNameGenerator, GeneratorConfig


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="brandname-gen",
        description="Unified phonotactic + Markov brand-name generator and shortlist checker.",
    )
    p.add_argument(
        "--lang",
        default="en",
        help="Single or comma-mixed language codes (e.g. en, fr, de, hi, zh, ja/jp, or en,jp,de); always Latin output",
    )
    p.add_argument(
        "--mood",
        default="neutral",
        help="Single or comma-blended mood (clinical|sharp|precise|bold, calm|warm|soft|organic|gentle|botanical, neutral|editorial; e.g. clinical,calm)",
    )
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--min-len", type=int, default=4)
    p.add_argument("--max-len", type=int, default=9)
    p.add_argument("--order", type=int, default=2, choices=(2, 3), help="Markov n-gram order")
    p.add_argument("--temperature", type=float, default=0.69)
    p.add_argument("--markov-weight", type=float, default=0.60)
    p.add_argument("--phonotactic-weight", type=float, default=0.20)
    p.add_argument("--root-suffix-weight", type=float, default=0.20)
    p.add_argument("--seed", type=int, default=None, help="Optional seed (default: OS random every run)")
    p.add_argument("--corpus", default=None, help="Optional custom plain-text wordlist")
    p.add_argument("--exclude-csv", action="append", default=[], help="discovery.csv path or glob (repeatable)")
    p.add_argument("--allow-corpus-words", action="store_true", help="Allow dictionary words verbatim")
    p.add_argument("--check-name", default=None, help="Score & collision-check a human candidate instead of generating")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="Emit JSON output")
    out.add_argument("--csv", action="store_true", help="Emit CSV output")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    config = GeneratorConfig(
        lang=args.lang,
        mood=args.mood,
        count=args.count,
        min_len=args.min_len,
        max_len=args.max_len,
        markov_order=args.order,
        temperature=args.temperature,
        markov_weight=args.markov_weight,
        phonotactic_weight=args.phonotactic_weight,
        root_suffix_weight=args.root_suffix_weight,
        seed=args.seed,
        strict_novelty=not args.allow_corpus_words,
        exclude_csvs=args.exclude_csv,
        corpus_path=args.corpus,
    )
    gen = BrandNameGenerator(config)

    if args.check_name is not None:
        res = gen.check_name(args.check_name)
        if args.json:
            print(json.dumps(asdict(res), indent=2))
        else:
            status = "PASS" if res.passed else f"REJECT ({', '.join(res.reasons)})"
            print(
                f"{res.name}: {status} | score={res.score.total} "
                f"| syl={res.syllables} | profile={res.sound_profile}"
            )
        return 0

    candidates = gen.generate()
    if args.json:
        print(json.dumps([asdict(c) for c in candidates], indent=2))
    elif args.csv:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["name", "score", "step", "syllables", "profile", "source"])
        for c in candidates:
            writer.writerow([c.name, c.score.total, c.source_step, c.syllables, c.sound_profile, c.corpus_source])
        sys.stdout.write(buf.getvalue())
    else:
        print(f"Source: {gen.corpus.source_name} | Mood: {args.mood} | Temp: {args.temperature} | Seed: {args.seed or 'random'}")
        print(f"{'NAME':<12} {'SCORE':>6}  {'STEP':<12} {'SYL':>3}  {'PROFILE':<8}")
        for c in candidates:
            print(f"{c.name:<12} {c.score.total:>6.1f}  {c.source_step:<12} {c.syllables:>3}  {c.sound_profile:<8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
