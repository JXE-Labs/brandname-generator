from __future__ import annotations

import re
from typing import Dict, List, Set, Tuple

VOWELS = set("aeiouy")
SHARP_CHARS = set("ktpcxszo") - {"o"}  # voiceless stops/fricatives + sharp consonants
SHARP_VOWELS = set("ie")
SOFT_CHARS = set("mnlrvw")
SOFT_VOWELS = set("oua")
DESCENDERS = set("jgqyp")
CLEAN_ENDINGS = set("aoienrsxlt")
ILLEGAL_CLUSTERS = re.compile(r"[^aeiouy]{4,}|(.)\1\1|q(?!u)|(?:bb|dd|gg|hh|jj|kk|qq|vv|ww|xx)$")

try:
    import pronouncing as _pronouncing  # type: ignore
except ImportError:
    _pronouncing = None


def has_pronouncing() -> bool:
    return _pronouncing is not None


def cv_pattern(word: str) -> str:
    return "".join("V" if ch in VOWELS else "C" for ch in word.lower())


def count_syllables(word: str) -> int:
    w = word.lower()
    if _pronouncing is not None:
        phones = _pronouncing.phones_for_word(w)
        if phones:
            return max(1, _pronouncing.syllable_count(phones[0]))
    groups = re.findall(r"[aeiouy]+", w)
    count = len(groups)
    if w.endswith("e") and count > 1 and not w.endswith(("le", "ye")):
        count -= 1
    return max(1, count)


def soundex(word: str) -> str:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return ""
    table: Dict[str, str] = {}
    for chars, code in (
        ("bfpv", "1"),
        ("cgjkqsxz", "2"),
        ("dt", "3"),
        ("l", "4"),
        ("mn", "5"),
        ("r", "6"),
    ):
        for ch in chars:
            table[ch] = code
    out = [w[0].upper()]
    prev = table.get(w[0], "")
    for ch in w[1:]:
        code = table.get(ch, "")
        if code and code != prev:
            out.append(code)
        prev = code
        if len(out) == 4:
            break
    return "".join(out).ljust(4, "0")


def sound_profile(word: str) -> Tuple[str, float, float]:
    """Return (label, sharp_ratio, soft_ratio) using bouba/kiki sound symbolism."""
    w = word.lower()
    if not w:
        return ("balanced", 0.5, 0.5)
    sharp = sum(1 for ch in w if ch in SHARP_CHARS or ch in SHARP_VOWELS)
    soft = sum(1 for ch in w if ch in SOFT_CHARS or ch in SOFT_VOWELS)
    total = max(1, sharp + soft)
    sr, fr = sharp / total, soft / total
    if sr - fr >= 0.22:
        return ("sharp", sr, fr)
    if fr - sr >= 0.22:
        return ("soft", sr, fr)
    return ("balanced", sr, fr)


LEGAL_INITIAL_DIGRAPHS = {
    "bl", "br", "ch", "cl", "cr", "dr", "fl", "fr", "gl", "gr",
    "ph", "pl", "pr", "sc", "sh", "sk", "sl", "sm", "sn", "sp",
    "st", "sw", "th", "tr", "tw", "wh", "wr",
}
LEGAL_FINAL_DIGRAPHS = {
    "ch", "ck", "ct", "ft", "ld", "lf", "lk", "ll", "lm", "ln",
    "lp", "lt", "mp", "nd", "ng", "nk", "nt", "pt", "rb", "rd",
    "rf", "rk", "rl", "rm", "rn", "rp", "rs", "rt", "sh", "sk",
    "sp", "ss", "st", "th", "xt",
}


def extract_syllable_parts(words: List[str]) -> Tuple[List[str], List[str], List[str]]:
    """Derive clean, speakable onsets, nuclei, and codas from loaded dictionary words."""
    onset_counts: Dict[str, int] = {}
    nucleus_counts: Dict[str, int] = {}
    coda_counts: Dict[str, int] = {}

    for w in words[:25000]:
        if len(w) < 3 or not w.isalpha():
            continue
        m_on = re.match(r"^([^aeiouy]{1,2})", w)
        if m_on:
            on = m_on.group(1)
            if (len(on) == 1 and on not in "qx") or on in LEGAL_INITIAL_DIGRAPHS:
                onset_counts[on] = onset_counts.get(on, 0) + 1
        for nuc in re.findall(r"[aeiou]{1,2}", w):
            if nuc in {"a", "e", "i", "o", "u", "ai", "ea", "ie", "oa", "io"}:
                nucleus_counts[nuc] = nucleus_counts.get(nuc, 0) + 1
        m_co = re.search(r"([^aeiouy]{1,2})$", w)
        if m_co:
            co = m_co.group(1)
            if (len(co) == 1 and co not in "qjvwh") or co in LEGAL_FINAL_DIGRAPHS:
                coda_counts[co] = coda_counts.get(co, 0) + 1

    onsets = [k for k, v in sorted(onset_counts.items(), key=lambda kv: -kv[1]) if v >= 3][:36]
    nuclei = [k for k, v in sorted(nucleus_counts.items(), key=lambda kv: -kv[1]) if v >= 3][:8]
    codas = [k for k, v in sorted(coda_counts.items(), key=lambda kv: -kv[1]) if v >= 3][:22]

    if not onsets:
        onsets = list("bcdfklmnprstv")
    if not nuclei:
        nuclei = ["a", "e", "i", "o", "u"]
    if not codas:
        codas = ["l", "n", "r", "s", "t", "m", "d", "k"]
    return onsets, nuclei, codas


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            cur.append(min(cur[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1]


def legal_orthography(word: str) -> bool:
    return bool(word) and word.isalpha() and ILLEGAL_CLUSTERS.search(word.lower()) is None


def clean_bigrams(words: List[str]) -> Set[str]:
    out: Set[str] = set()
    for w in words[:20000]:
        for i in range(len(w) - 1):
            out.add(w[i : i + 2])
    return out
