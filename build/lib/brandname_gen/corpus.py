from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

WORD_RE = re.compile(r"^[a-z]+$")
SYSTEM_DICT_PATHS = ("/usr/share/dict/words", "/usr/share/dict/american-english")

try:
    import wordfreq as _wordfreq  # type: ignore
except ImportError:
    _wordfreq = None


@dataclass(frozen=True)
class LoadedCorpus:
    words: List[str]
    weights: Dict[str, float]
    source_name: str


def _clean_word(raw: str) -> Optional[str]:
    w = raw.strip().lower()
    if 3 <= len(w) <= 12 and WORD_RE.match(w):
        return w
    return None


def load_corpus(corpus_path: Optional[str] = None, max_words: int = 25000) -> LoadedCorpus:
    """Load word corpus: custom file → wordfreq (if installed) → system dictionary."""
    if corpus_path:
        words: List[str] = []
        seen = set()
        with open(corpus_path, encoding="utf-8") as f:
            for line in f:
                w = _clean_word(line)
                if w and w not in seen:
                    seen.add(w)
                    words.append(w)
        if not words:
            raise ValueError(f"Corpus file has no valid alpha words: {corpus_path}")
        weights = {w: 1.0 for w in words}
        return LoadedCorpus(words=words, weights=weights, source_name=f"file:{os.path.basename(corpus_path)}")

    if _wordfreq is not None:
        raw_words = _wordfreq.top_n_list("en", max_words * 2)
        words = []
        weights: Dict[str, float] = {}
        for rw in raw_words:
            w = _clean_word(rw)
            if w and w not in weights:
                zipf = float(_wordfreq.zipf_frequency(w, "en"))
                if zipf >= 2.5:
                    words.append(w)
                    weights[w] = max(0.5, zipf - 1.5)
            if len(words) >= max_words:
                break
        if words:
            return LoadedCorpus(words=words, weights=weights, source_name="wordfreq:en")

    for path in SYSTEM_DICT_PATHS:
        if os.path.exists(path):
            words = []
            seen = set()
            with open(path, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    raw = line.strip()
                    # Skip capitalized proper nouns in /usr/share/dict/words.
                    if not raw or not raw.islower():
                        continue
                    w = _clean_word(raw)
                    if w and w not in seen:
                        seen.add(w)
                        words.append(w)
            if words:
                # Favor common-length words (4–8 chars) and sample evenly across A–Z.
                preferred = [w for w in words if 4 <= len(w) <= 8] or words
                if len(preferred) > max_words:
                    step = len(preferred) / max_words
                    selected = [preferred[int(i * step)] for i in range(max_words)]
                else:
                    selected = preferred
                weights = {w: 1.0 for w in selected}
                return LoadedCorpus(words=selected, weights=weights, source_name=f"system:{path}")

    raise RuntimeError(
        "No dictionary source found. Install optional deps (`pip install '.[nlp]'`) "
        "or pass --corpus path/to/words.txt."
    )
