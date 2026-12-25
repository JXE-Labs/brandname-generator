from __future__ import annotations

import csv
import glob
import json
import os
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Dict, List, Set, Tuple

from .phonetics import VOWELS, legal_orthography, soundex

DEFAULT_BLOCKLIST_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "data", "blocklists.json")
)


@dataclass(frozen=True)
class Blocklists:
    slop_stems: List[str]
    unsafe_substrings: List[str]
    clean_suffixes: List[str]


def load_blocklists(path: str = DEFAULT_BLOCKLIST_PATH) -> Blocklists:
    with open(path, encoding="utf-8") as f:
        data: Dict[str, List[str]] = json.load(f)
    return Blocklists(
        slop_stems=[s.lower() for s in data.get("slop_stems", [])],
        unsafe_substrings=[s.lower() for s in data.get("unsafe_substrings", [])],
        clean_suffixes=[s.lower() for s in data.get("clean_suffixes", [])],
    )


def load_csv_brands(patterns: List[str]) -> Tuple[Set[str], Dict[str, str]]:
    """Load canonical brand names from one or more discovery.csv paths or globs."""
    brands: Set[str] = set()
    soundex_map: Dict[str, str] = {}
    for pattern in patterns:
        matched = glob.glob(pattern) or ([pattern] if os.path.exists(pattern) else [])
        for path in matched:
            with open(path, encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            if not rows:
                continue
            hdr = [h.strip().lower() for h in rows[0]]
            idx = hdr.index("brand") if "brand" in hdr else 0
            for row in rows[1:]:
                if len(row) <= idx:
                    continue
                raw = row[idx].strip().lower()
                compact = "".join(ch for ch in raw if ch.isalpha())
                if len(compact) >= 3:
                    brands.add(compact)
                    sx = soundex(compact)
                    if sx:
                        soundex_map[sx] = raw
    return brands, soundex_map


class NameFilter:
    def __init__(
        self,
        corpus_words: Set[str],
        blocklists: Blocklists,
        min_len: int = 4,
        max_len: int = 9,
        strict_novelty: bool = True,
        competitor_brands: Set[str] = frozenset(),  # type: ignore[assignment]
        competitor_soundex: Dict[str, str] = None,  # type: ignore[assignment]
    ) -> None:
        self.corpus_words = corpus_words
        self.blocklists = blocklists
        self.min_len = min_len
        self.max_len = max_len
        self.strict_novelty = strict_novelty
        self.competitor_brands = set(competitor_brands)
        self.competitor_soundex = competitor_soundex or {}

    def check(self, raw_name: str, check_corpus: bool = True) -> List[str]:
        """Return list of rejection reasons (empty list = pass)."""
        w = raw_name.strip().lower()
        reasons: List[str] = []

        if not w or not w.isalpha():
            return ["non_alpha"]
        if len(w) < self.min_len:
            reasons.append(f"too_short(<{self.min_len})")
        if len(w) > self.max_len:
            reasons.append(f"too_long(>{self.max_len})")
        if not any(ch in VOWELS for ch in w):
            reasons.append("no_vowel")
        if not legal_orthography(w):
            reasons.append("illegal_cluster")

        for sub in self.blocklists.unsafe_substrings:
            if sub in w:
                reasons.append(f"unsafe_substring:{sub}")
                break

        # Flag cliché stems inside compound or exact names.
        for stem in self.blocklists.slop_stems:
            if stem in w:
                reasons.append(f"slop_stem:{stem}")
                break

        if check_corpus and self.strict_novelty and w in self.corpus_words:
            reasons.append("in_corpus")

        # Competitor collision checks: exact, substring, fuzzy, phonetic.
        if self.competitor_brands:
            if w in self.competitor_brands:
                reasons.append("competitor_exact")
            else:
                for comp in self.competitor_brands:
                    if len(comp) >= 4 and (comp in w or w in comp):
                        reasons.append(f"competitor_overlap:{comp}")
                        break
                    if abs(len(comp) - len(w)) <= 2 and SequenceMatcher(None, w, comp).ratio() >= 0.84:
                        reasons.append(f"competitor_fuzzy:{comp}")
                        break
                sx = soundex(w)
                if sx in self.competitor_soundex and not any(
                    r.startswith("competitor_") for r in reasons
                ):
                    if SequenceMatcher(None, w, self.competitor_soundex[sx]).ratio() >= 0.72:
                        reasons.append(f"competitor_phonetic:{self.competitor_soundex[sx]}")

        return reasons
