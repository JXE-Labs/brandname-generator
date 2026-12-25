from __future__ import annotations

import math
import random
from typing import Dict, List, Set, Tuple

from .corpus import LoadedCorpus
from .phonetics import SHARP_CHARS, SHARP_VOWELS, SOFT_CHARS, SOFT_VOWELS, VOWELS, extract_syllable_parts


class HybridPipeline:
    """Single 3-stage pipeline run on EVERY candidate (no coin-flip switching).

    1. Phonotactic skeleton  -> constrains legal C/V syllable rhythm (`phonotactic_weight`).
    2. Markov fill           -> fills each slot via weighted n-gram transitions (`markov_weight`).
    3. Root-suffix closure   -> steers tail toward clean brand endings (`root_suffix_weight`).
    """

    def __init__(
        self,
        corpus: LoadedCorpus,
        clean_suffixes: List[str],
        markov_order: int = 2,
        temperature: float = 0.69,
        markov_weight: float = 0.60,
        phonotactic_weight: float = 0.20,
        root_suffix_weight: float = 0.20,
        target_sharpness: float = 0.0,
    ) -> None:
        self.corpus = corpus
        self.order = max(2, min(3, markov_order))
        self.temperature = max(0.3, min(2.5, temperature))
        self.target_sharpness = max(-1.0, min(1.0, target_sharpness))
        self.clean_suffixes = sorted(set(clean_suffixes or ["a", "i", "o", "is", "en", "el", "on"]))

        mw = max(0.0, markov_weight)
        pw = max(0.0, phonotactic_weight)
        rw = max(0.0, root_suffix_weight)
        total = mw + pw + rw
        if total <= 0.0:
            mw, pw, rw, total = 0.60, 0.20, 0.20, 1.0
        self.w_markov = mw / total
        self.w_phonotactic = pw / total
        self.w_root_suffix = rw / total
        self.ratio_label = (
            f"unified({round(self.w_markov * 100)}/"
            f"{round(self.w_phonotactic * 100)}/"
            f"{round(self.w_root_suffix * 100)})"
        )

        self._transitions: Dict[str, Dict[str, float]] = {}
        self._build_markov()
        self._onsets, self._nuclei, self._codas = extract_syllable_parts(corpus.words)
        self._onset_chars: Set[str] = {c for s in self._onsets for c in s}
        self._coda_chars: Set[str] = {c for s in self._codas for c in s}
        self._vowel_chars: Set[str] = {c for s in self._nuclei for c in s} | set("aeiou")
        # Real short stems for suffix-closure overlap scoring.
        self._stem_prefixes: Set[str] = {w[:3] for w in corpus.words if len(w) >= 4}
        self._suffix_tails: Set[str] = {s[-1] for s in self.clean_suffixes}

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
            norm_total = sum(nxt_map.values()) or 1.0
            self._transitions[ctx] = {
                ch: (w / norm_total) ** inv_temp for ch, w in nxt_map.items()
            }

    def _weighted_choice(self, rng: random.Random, weights: Dict[str, float]) -> str:
        total = sum(weights.values())
        if total <= 0.0:
            return rng.choice(list(weights.keys()))
        pick = rng.random() * total
        acc = 0.0
        for ch, w in weights.items():
            acc += w
            if pick <= acc:
                return ch
        return next(reversed(weights))

    def _slot_multiplier(self, ch: str, expected: str, is_start: bool) -> float:
        """Apply phonotactic pull without blocking Markov diversity."""
        is_vowel = ch in VOWELS
        matches_slot = (expected == "V" and is_vowel) or (expected == "C" and not is_vowel)
        if matches_slot:
            base = 1.0 + 4.0 * self.w_phonotactic
            if expected == "C":
                allowed = self._onset_chars if is_start else self._coda_chars
                if ch in allowed:
                    base *= 1.0 + 1.5 * self.w_phonotactic
            elif ch in self._vowel_chars:
                base *= 1.0 + 1.0 * self.w_phonotactic
            return base
        return max(0.05, 1.0 - 0.9 * self.w_phonotactic)

    def _apply_root_suffix(self, word: str, rng: random.Random, max_len: int) -> str:
        """Stage 3: pull tail toward clean brand endings proportional to root_suffix_weight."""
        if not word or self.w_root_suffix <= 0.0:
            return word
        # Already ends in a clean suffix -> keep intact.
        if any(word.endswith(s) for s in self.clean_suffixes if len(s) >= 2):
            return word
        # Probability of snapping tail scales directly with root_suffix_weight.
        if rng.random() > min(0.95, self.w_root_suffix * 1.4):
            return word
        # Preserve a recognizable stem prefix (>= 3 chars) before attaching a suffix.
        candidates = [s for s in self.clean_suffixes if 4 <= len(word) - 1 + len(s) <= max_len]
        if not candidates:
            return word
        suffix = rng.choice(candidates)
        # Trim trailing vowel/clunky tail for smooth join.
        stem_len = max(3, min(len(word), max_len - len(suffix)))
        stem = word[:stem_len]
        if stem[-1] in VOWELS and suffix[0] in VOWELS and len(stem) > 3:
            stem = stem[:-1]
        elif stem[-1] == suffix[0] and len(stem) > 3:
            stem = stem[:-1]
        # Prefer stems that echo real corpus beginnings.
        if stem[:3] not in self._stem_prefixes and len(word) >= 4:
            alt = word[:3]
            if alt in self._stem_prefixes:
                stem = alt
        return (stem + suffix)[:max_len]

    def sample_one(self, rng: random.Random, max_len: int) -> Tuple[str, str]:
        # Stage 1: choose phonotactic syllable skeleton.
        template = rng.choice(["CVCVC", "CVCV", "CVCCV", "CVCVCV", "VCVC", "CVCVCC"])
        target_len = min(max_len, max(4, len(template)))

        # Stage 2: fill skeleton via weighted Markov + phonotactic score at EVERY character.
        # Exponent scales Markov sharpness: high markov_weight hugs corpus cadence tightly.
        markov_exp = 0.25 + 1.75 * self.w_markov
        ctx = "^" * self.order
        out: List[str] = []

        for idx in range(target_len):
            expected = template[idx] if idx < len(template) else ("V" if idx % 2 else "C")
            trans = self._transitions.get(ctx, {})
            scores: Dict[str, float] = {}
            for ch, p in trans.items():
                if ch == "$":
                    if idx >= 4:
                        tail_boost = 1.0 + (2.0 * self.w_root_suffix if out and out[-1] in self._suffix_tails else 0.0)
                        scores[ch] = (p ** markov_exp) * tail_boost
                    continue
                m_score = math.pow(max(p, 1e-6), markov_exp)
                p_mult = self._slot_multiplier(ch, expected, is_start=(idx == 0))
                s_mult = 1.0
                if idx >= target_len - 2 and ch in self._suffix_tails:
                    s_mult = 1.0 + 1.5 * self.w_root_suffix
                # Steer character choice directly toward the target PAD sharpness vector.
                mood_mult = 1.0
                if self.target_sharpness > 0.05:
                    if ch in SHARP_CHARS or ch in SHARP_VOWELS:
                        mood_mult = 1.0 + 1.4 * self.target_sharpness
                    elif ch in SOFT_CHARS or ch in SOFT_VOWELS:
                        mood_mult = max(0.35, 1.0 - 0.55 * self.target_sharpness)
                elif self.target_sharpness < -0.05:
                    soft_pull = abs(self.target_sharpness)
                    if ch in SOFT_CHARS or ch in SOFT_VOWELS:
                        mood_mult = 1.0 + 1.4 * soft_pull
                    elif ch in SHARP_CHARS or ch in SHARP_VOWELS:
                        mood_mult = max(0.35, 1.0 - 0.55 * soft_pull)
                scores[ch] = m_score * p_mult * s_mult * mood_mult

            if not scores:
                pool = self._nuclei if expected == "V" else (self._onsets if idx == 0 else self._codas)
                ch = rng.choice(pool)
                out.append(ch)
                ctx = (ctx + ch)[-self.order :]
                continue

            chosen = self._weighted_choice(rng, scores)
            if chosen == "$":
                break
            out.append(chosen)
            ctx = (ctx + chosen)[-self.order :]

        word = "".join(out)
        # Stage 3: root-suffix closure on the generated word.
        word = self._apply_root_suffix(word, rng, max_len=max_len)
        return (word, self.ratio_label)
