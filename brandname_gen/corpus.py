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

try:
    import pykakasi as _pykakasi  # type: ignore
    _kakasi = _pykakasi.kakasi()
except ImportError:
    _kakasi = None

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

# Zero-dep Tamil (\u0B80-\u0BFF) -> Latin transliteration map for South Indian cadence.
_TA_VOWELS = {
    "அ": "a", "ஆ": "aa", "இ": "i", "ஈ": "ee", "உ": "u", "ஊ": "oo",
    "எ": "e", "ஏ": "ee", "ஐ": "ai", "ஒ": "o", "ஓ": "oo", "ஔ": "au",
}
_TA_MATRAS = {
    "ா": "a", "ி": "i", "ீ": "i", "ு": "u", "ூ": "u",
    "ெ": "e", "ே": "e", "ை": "ai", "ொ": "o", "ோ": "o", "ௌ": "au",
    "்": "",
}
_TA_CONSONANTS = {
    "க": "k", "ங": "ng", "ச": "s", "ஞ": "nj", "ட": "t", "ண": "n",
    "த": "t", "ந": "n", "ப": "p", "ம": "m", "ய": "y", "ர": "r",
    "ல": "l", "வ": "v", "ழ": "zh", "ள": "l", "ற": "r", "ன": "n",
    "ஜ": "j", "ஷ": "sh", "ஸ": "s", "ஹ": "h", "ஶ": "sh",
}
_TA_PULLI = "்"


def _tamil_to_latin(text: str) -> str:
    out: List[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in _TA_VOWELS:
            out.append(_TA_VOWELS[ch])
        elif ch in _TA_CONSONANTS:
            out.append(_TA_CONSONANTS[ch])
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == _TA_PULLI:
                i += 1
            elif nxt not in _TA_MATRAS:
                out.append("a")
        elif ch in _TA_MATRAS:
            out.append(_TA_MATRAS[ch])
        i += 1
    return "".join(out)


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


# Zero-dep Kana (Hiragana/Katakana) -> Romaji map for Japanese brand cadence.
_KANA = {
    "あ":"a","い":"i","う":"u","え":"e","お":"o","か":"ka","き":"ki","く":"ku","け":"ke","こ":"ko",
    "さ":"sa","し":"shi","す":"su","せ":"se","そ":"so","た":"ta","ち":"chi","つ":"tsu","て":"te","と":"to",
    "な":"na","に":"ni","ぬ":"nu","ね":"ne","の":"no","は":"ha","ひ":"hi","ふ":"fu","へ":"he","ほ":"ho",
    "ま":"ma","み":"mi","む":"mu","め":"me","も":"mo","や":"ya","ゆ":"yu","よ":"yo",
    "ら":"ra","り":"ri","る":"ru","れ":"re","ろ":"ro","わ":"wa","を":"o","ん":"n",
    "が":"ga","ぎ":"gi","ぐ":"gu","げ":"ge","ご":"go","ざ":"za","じ":"ji","ず":"zu","ぜ":"ze","ぞ":"zo",
    "だ":"da","ぢ":"ji","づ":"zu","で":"de","ど":"do","ば":"ba","び":"bi","ぶ":"bu","べ":"be","ぼ":"bo",
    "ぱ":"pa","ぴ":"pi","ぷ":"pu","ぺ":"pe","ぽ":"po",
    "ゃ":"ya","ゅ":"yu","ょ":"yo","ぁ":"a","ぃ":"i","ぅ":"u","ぇ":"e","ぉ":"o","っ":"","ー":"",
}


def _kana_to_romaji(text: str) -> str:
    out: List[str] = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:  # Katakana -> Hiragana offset
            ch = chr(code - 0x60)
        if ch in _KANA:
            out.append(_KANA[ch])
        else:
            return ""
    return "".join(out)


def to_latin(raw: str, lang: str = "en") -> str:
    """Fold or transliterate any word into lowercase ASCII Latin letters only."""
    s = raw.strip()
    if not s:
        return ""
    if lang == "hi" or any("\u0900" <= ch <= "\u097f" for ch in s):
        s = _devanagari_to_latin(s)
    elif lang == "ta" or any("\u0b80" <= ch <= "\u0bff" for ch in s):
        s = _tamil_to_latin(s)
    elif lang == "ja" or any("\u3040" <= ch <= "\u30ff" for ch in s):
        if _kakasi is not None:
            s = "".join(item.get("hepburn", "") for item in _kakasi.convert(s))
        else:
            s = _kana_to_romaji(s)
        if not s:
            return ""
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
    word_langs: Dict[str, str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.word_langs is None:
            object.__setattr__(self, "word_langs", {w: self.lang for w in self.words})


def _clean_word(raw: str, lang: str) -> Optional[str]:
    w = to_latin(raw, lang=lang)
    if 3 <= len(w) <= 12 and WORD_RE.match(w):
        return w
    return None


def _parse_langs(raw: str) -> List[str]:
    out: List[str] = []
    for part in (raw or "en").split(","):
        code = part.strip().lower()
        if code == "jp":
            code = "ja"
        if code and code not in out:
            out.append(code)
    return out or ["en"]


def _load_single_lang(lang: str, max_words: int) -> LoadedCorpus:
    if _wordfreq is not None:
        if lang == "zh" and _lazy_pinyin is None:
            raise RuntimeError(
                "Chinese romanization requires `pypinyin`. "
                "Install it (`pip install '.[zh]'`) or pass a pinyin wordlist via --corpus."
            )
        raw_words = _wordfreq.top_n_list(lang, max_words * 3)
        words: List[str] = []
        weights: Dict[str, float] = {}
        for idx, rw in enumerate(raw_words):
            w = _clean_word(rw, lang=lang)
            if w and w not in weights:
                if lang in ("zh", "ja", "ta"):
                    # top_n_list is already frequency-sorted; skip heavy tokenizer deps.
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
        "Install `wordfreq` (plus `pypinyin` for zh, `pykakasi` for ja) or pass --corpus path/to/words.txt."
    )


def load_corpus(
    corpus_path: Optional[str] = None,
    lang: str = "en",
    max_words: int = 25000,
) -> LoadedCorpus:
    """Load Latin-normalized word corpus: custom file OR single/mixed languages (e.g. 'en,jp,de')."""
    langs = _parse_langs(lang)
    if corpus_path:
        words: List[str] = []
        seen = set()
        with open(corpus_path, encoding="utf-8") as f:
            for line in f:
                w = _clean_word(line, lang=langs[0])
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
            lang=",".join(langs),
        )

    if len(langs) == 1:
        return _load_single_lang(langs[0], max_words=max_words)

    # Balanced multi-language mix: equal word budget per language, averaged weights on overlap.
    per_lang = max(1000, max_words // len(langs))
    merged_weights: Dict[str, float] = {}
    word_langs: Dict[str, List[str]] = {}
    sources: List[str] = []
    for code in langs:
        sub = _load_single_lang(code, max_words=per_lang)
        sources.append(sub.source_name)
        mean_w = (sum(sub.weights.values()) / max(1, len(sub.weights))) or 1.0
        for w, wt in sub.weights.items():
            norm_wt = wt / mean_w
            merged_weights[w] = merged_weights.get(w, 0.0) + norm_wt
            tags = word_langs.setdefault(w, [])
            if code not in tags:
                tags.append(code)

    merged_words = list(merged_weights.keys())
    return LoadedCorpus(
        words=merged_words,
        weights=merged_weights,
        source_name="+".join(sources),
        lang=",".join(langs),
        word_langs={w: "/".join(t) for w, t in word_langs.items()},
    )


def load_novelty_words(max_words: int = 50000) -> set:
    """Load broad English reference set so common real words never leak in multi-lang mode."""
    out = set()
    if _wordfreq is not None:
        for rw in _wordfreq.top_n_list("en", max_words):
            w = rw.strip().lower()
            if 3 <= len(w) <= 12 and WORD_RE.match(w):
                out.add(w)
        return out
    for path in SYSTEM_DICT_PATHS:
        if os.path.exists(path):
            with open(path, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    raw = line.strip()
                    if raw and raw.islower() and 3 <= len(raw) <= 12 and WORD_RE.match(raw):
                        out.add(raw)
            return out
    return out
