from __future__ import annotations

import random
from typing import Dict, List, Tuple

from .corpus import LoadedCorpus
from .phonetics import extract_syllable_parts


class HybridPipeline:
    """Single unified candidate generator: Markov (60%) + phonotactic (25%) + root-blend (15%)."""

    def __init__(
        self,
        corpus: LoadedCorpus,
        clean_suffixes: List[str],
        markov_order: int = 2,
        temperature: float = 1.0,
    ) -> None:
        self.corpus = corpus
        self.order = max(2, min(3, markov_order))
        self.temperature = max(0.3, min(2.5, temperature))
        self.clean_suffixes = clean_suffixes or ["a", "i", "o", "is", "en", "el", "on"]
        self._transitions: Dict[str, List[Tuple[str, float]]] = {}
        self._build_markov()
        self._onsets, self._nuclei, self._codas = extract_syllable_parts(corpus.words)
        self._roots = [w for w in corpus.words if 4 <= len(w) <= 8]

    def _build_markov(self) -> None:
        counts: Dict[str, Dict[str, float]] = {}
        pad = "^" * self.order
        for word in self.corpus.words:
            weight = self.corpus.weights.get(word, 1.0)
            padded = pad + word + "$"
            for i in range(len(padded) - self.order):
                ctx = padded[i : i + self.order]
                nxt = padded[i + self.order]
                bucket = counts.setdefault(ctx, {})
                bucket[nxt] = bucket.get(nxt, 0.0) + weight

        inv_temp = 1.0 / self.temperature
        for ctx, nxt_map in counts.items():
            items: List[Tuple[str, float]] = []
            for ch, w in nxt_map.items():
                items.append((ch, w ** inv_temp))
            self._transitions[ctx] = items

    def _weighted_choice(self, rng: random.Random, items: List[Tuple[str, float]]) -> str:
        total = sum(w for _, w in items)
        pick = rng.random() * total
        acc = 0.0
        for ch, w in items:
            acc += w
            if pick <= acc:
                return ch
        return items[-1][0]

    def sample_markov(self, rng: random.Random, max_len: int) -> str:
        ctx = "^" * self.order
        out: List[str] = []
        for _ in range(max_len + 4):
            items = self._transitions.get(ctx)
            if not items:
                break
            ch = self._weighted_choice(rng, items)
            if ch == "$":
                break
            out.append(ch)
            ctx = (ctx + ch)[-self.order :]
            if len(out) >= max_len:
                break
        return "".join(out)

    def sample_phonotactic(self, rng: random.Random) -> str:
        # 2–3 syllable clean D2C word patterns.
        pattern = rng.choice(["CV-CVC", "CV-CV", "CVC-CV", "CV-CV-C", "V-CV-C"])
        out: List[str] = []
        for slot in pattern.split("-"):
            for ch in slot:
                if ch == "C":
                    out.append(rng.choice(self._onsets if not out else self._codas))
                else:
                    out.append(rng.choice(self._nuclei))
        return "".join(out)

    def sample_blend(self, rng: random.Random) -> str:
        if not self._roots:
            return self.sample_phonotactic(rng)
        root = rng.choice(self._roots)
        cut = rng.randint(3, min(5, len(root) - 1))
        stem = root[:cut].rstrip("q")
        suffix = rng.choice(self.clean_suffixes)
        return stem + suffix

    def sample_one(self, rng: random.Random, max_len: int) -> Tuple[str, str]:
        r = rng.random()
        if r < 0.60:
            return (self.sample_markov(rng, max_len), "markov")
        if r < 0.85:
            return (self.sample_phonotactic(rng), "phonotactic")
        return (self.sample_blend(rng), "blend")
