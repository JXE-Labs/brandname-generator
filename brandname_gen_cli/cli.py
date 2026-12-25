from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import asdict
from typing import List, Optional

from brandname_gen import BrandNameGenerator, GeneratorConfig
from brandname_gen.mood_taxonomy import MOOD_TAXONOMY, resolve_mood


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="brandname-gen",
        description="Unified phonotactic + Markov brand-name generator and shortlist checker.",
    )
    p.add_argument(
        "--lang",
        default="en",
        help="Single or comma-mixed language codes (e.g. en, fr, de, hi, ta, zh, ja/jp, or en,jp,de); always Latin output",
    )
    p.add_argument(
        "--mood",
        default="neutral",
        help="One or more comma/+ separated canonical mood/emotion names (e.g. trust,calm,restrained,authoritative) or raw pad=P,A,D. Use --list-moods to view all.",
    )
    p.add_argument("--list-moods", action="store_true", help="Print standardized mood taxonomy (PAD + sharpness) and exit")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--min-len", type=int, default=4)
    p.add_argument("--max-len", type=int, default=11)
    p.add_argument("--order", type=int, default=2, choices=(2, 3, 4, 5), help="Markov n-gram order (2-5; 4-5 best on longer max-len)")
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
    if args.list_moods:
        if args.json:
            payload = {k: asdict(v) for k, v in sorted(MOOD_TAXONOMY.items())}
            print(json.dumps(payload, indent=2))
        else:
            print(f"{'MOOD':<15} {'P':>6} {'A':>6} {'D':>6} {'SHARP':>7}")
            for name, v in sorted(MOOD_TAXONOMY.items()):
                print(f"{name:<15} {v.pleasure:>6.2f} {v.arousal:>6.2f} {v.dominance:>6.2f} {v.sharpness:>7.2f}")
        return 0

    try:
        vec, mood_tokens = resolve_mood(args.mood)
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
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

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
        print(f"Source:   {gen.corpus.source_name}")
        print(
            f"Mood:     {'+'.join(mood_tokens)}  "
            f"(P={vec.pleasure:+.2f}, A={vec.arousal:+.2f}, D={vec.dominance:+.2f}, sharp={vec.sharpness:+.2f})"
        )
        print(
            f"Pipeline: {gen.pipeline.ratio_label}  |  Len: {args.min_len}-{args.max_len}  "
            f"|  Temp: {args.temperature}  |  Seed: {args.seed or 'random'}"
        )
        print()
        print(f"{'NAME':<12} {'SCORE':>6}  {'SYL':>3}  {'NEAREST ROOT':<20}")
        print("-" * 46)
        for c in candidates:
            print(f"{c.name:<12} {c.score.total:>6.1f}  {c.syllables:>3}  {c.nearest_root:<20}")
        print()
        print("Legend: SCORE 0-100 overall fit | SYL syllables | NEAREST ROOT closest corpus word + lang")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
