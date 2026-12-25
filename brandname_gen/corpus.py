from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional

WORD_RE = re.compile(r"^[a-z]+$")
SYSTEM_DICT_PATHS = ("/usr/share/dict/words", "/usr/share/dict/american-english")

try:
    import wordfreq as _wordfreq  # type: ignore
except ImportError:
    _wordfreq = None

try:
    from pypinyin import lazy_pinyin as _lazy_pinyin  # type: ignore
except ImportError:
    _lazy_pinyin = None

# Zero-dep Devanagari -> Latin romanization map for Hindi/Indian brand cadence.
_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
}
_DEV_MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h",
}
_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "ळ": "l", "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
}
_VIRAMA = "्"


def _devanagari_to_latin(text: str) -> str:
    out: List[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
        elif ch in _DEV_CONSONANTS:
            out.append(_DEV_CONSONANTS[ch])
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == _VIRAMA:
                i += 1
            elif nxt not in _DEV_MATRAS and nxt != "":
                out.append("a")
        elif ch in _DEV_MATRAS:
            out.append(_DEV_MATRAS[ch])
        i += 1
    return "".join(out)


def to_latin(raw: str, lang: str = "en") -> str:
    """Fold or transliterate any word into lowercase ASCII Latin letters only."""
    s = raw.strip()
    if not s:
        return ""
    if lang == "hi" or any("\u0900" <= ch <= "\u097f" for ch in s):
        s = _devanagari_to_latin(s)
    elif lang == "zh" or any("\u4e00" <= ch <= "\u9fff" for ch in s):
        if _lazy_pinyin is None:
            return ""
        s = "".join(_lazy_pinyin(s))
    s = s.replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return s.lower()


@dataclass(frozen=True)
class LoadedCorpus:
    words: List[str]
    weights: Dict[str, float]
    source_name: str
    lang: str


def _clean_word(raw: str, lang: str) -> Optional[str]:
    w = to_latin(raw, lang=lang)
    if 3 <= len(w) <= 12 and WORD_RE.match(w):
        return w
    return None


def load_corpus(
    corpus_path: Optional[str] = None,
    lang: str = "en",
    max_words: int = 25000,
) -> LoadedCorpus:
    """Load Latin-normalized word corpus: custom file → wordfreq (lang) → system dict."""
    lang = (lang or "en").strip().lower()
    if corpus_path:
        words: List[str] = []
        seen = set()
        with open(corpus_path, encoding="utf-8") as f:
            for line in f:
                w = _clean_word(line, lang=lang)
                if w and w not in seen:
                    seen.add(w)
                    words.append(w)
        if not words:
            raise ValueError(f"Corpus file has no valid Latin/romanizable words: {corpus_path}")
        weights = {w: 1.0 for w in words}
        return LoadedCorpus(
            words=words,
            weights=weights,
            source_name=f"file:{os.path.basename(corpus_path)}",
            lang=lang,
        )

    if _wordfreq is not None:
        if lang == "zh" and _lazy_pinyin is None:
            raise RuntimeError(
                "Chinese romanization requires `pypinyin`. "
                "Install it (`pip install pypinyin`) or pass a pinyin wordlist via --corpus."
            )
        raw_words = _wordfreq.top_n_list(lang, max_words * 3)
        words = []
        weights: Dict[str, float] = {}
        for idx, rw in enumerate(raw_words):
            w = _clean_word(rw, lang=lang)
            if w and w not in weights:
                if lang == "zh":
                    # top_n_list("zh") is already frequency-sorted; skip jieba tokenizer dep.
                    zipf = max(2.2, 5.5 - (idx / max(1, max_words * 3)) * 3.3)
                else:
                    zipf = float(_wordfreq.zipf_frequency(rw, lang))
                if zipf >= 2.2:
                    words.append(w)
                    weights[w] = max(0.5, zipf - 1.2)
            if len(words) >= max_words:
                break
        if words:
            return LoadedCorpus(words=words, weights=weights, source_name=f"wordfreq:{lang}", lang=lang)

    if lang == "en":
        for path in SYSTEM_DICT_PATHS:
            if os.path.exists(path):
                words = []
                seen = set()
                with open(path, encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        raw = line.strip()
                        if not raw or not raw.islower():
                            continue
                        w = _clean_word(raw, lang="en")
                        if w and w not in seen:
                            seen.add(w)
                            words.append(w)
                if words:
                    preferred = [w for w in words if 4 <= len(w) <= 8] or words
                    if len(preferred) > max_words:
                        step = len(preferred) / max_words
                        selected = [preferred[int(i * step)] for i in range(max_words)]
                    else:
                        selected = preferred
                    weights = {w: 1.0 for w in selected}
                    return LoadedCorpus(
                        words=selected,
                        weights=weights,
                        source_name=f"system:{path}",
                        lang="en",
                    )

    raise RuntimeError(
        f"No dictionary source available for lang='{lang}'. "
        "Install `wordfreq` (and `pypinyin` for zh) or pass --corpus path/to/words.txt."
    )
