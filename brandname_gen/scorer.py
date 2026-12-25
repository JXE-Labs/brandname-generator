from __future__ import annotations

from typing import Set

from .models import ScoreBreakdown
from .phonetics import (
    CLEAN_ENDINGS,
    DESCENDERS,
    VOWELS,
    count_syllables,
    cv_pattern,
    levenshtein,
    sound_profile,
)


class NameScorer:
    """Explainable multi-axis scorer (0–100)."""

    def __init__(self, bigrams: Set[str], mood: str = "neutral", competitor_brands: Set[str] = frozenset()) -> None:  # type: ignore[assignment]
        self.bigrams = bigrams
        self.mood = mood.lower()
        self.competitor_brands = set(competitor_brands)

    def score(self, word: str, in_corpus: bool = False) -> ScoreBreakdown:
        w = word.lower()
        n = max(1, len(w))

        # 1. Pronounceability (0–30)
        cv = cv_pattern(w)
        transitions = sum(1 for i in range(len(cv) - 1) if cv[i] != cv[i + 1])
        cv_ratio = transitions / max(1, len(cv) - 1)
        bg_hits = sum(1 for i in range(n - 1) if w[i : i + 2] in self.bigrams)
        bg_ratio = bg_hits / max(1, n - 1)
        syl = count_syllables(w)
        syl_bonus = 1.0 if syl in (2, 3) else (0.65 if syl == 1 else 0.45)
        pronounce = round((cv_ratio * 10.0 + bg_ratio * 12.0 + syl_bonus * 8.0), 1)
        pronounce = min(30.0, max(0.0, pronounce))

        # 2. Rhythm & memorability (0–20)
        vowel_ratio = sum(1 for ch in w if ch in VOWELS) / n
        if 0.35 <= vowel_ratio <= 0.52:
            v_score = 12.0
        elif 0.28 <= vowel_ratio <= 0.62:
            v_score = 8.0
        else:
            v_score = 3.0
        end_score = 8.0 if w[-1] in CLEAN_ENDINGS else 3.5
        rhythm = round(min(20.0, v_score + end_score), 1)

        # 3. Novelty / distinctiveness (0–20)
        novelty = 6.0 if in_corpus else 16.0
        if self.competitor_brands:
            # Sample distance quickly against length-similar competitors.
            near = [c for c in self.competitor_brands if abs(len(c) - n) <= 2][:60]
            if near:
                min_d = min(levenshtein(w, c) for c in near)
                novelty = min(20.0, max(0.0, 4.0 + min_d * 4.0)) if not in_corpus else min(10.0, min_d * 2.0)
        novelty = round(novelty, 1)

        # 4. Visual wordmark balance (0–15)
        desc = sum(1 for ch in w if ch in DESCENDERS)
        len_bonus = 9.0 if 5 <= n <= 7 else (7.0 if 4 <= n <= 8 else 4.5)
        visual = round(min(15.0, max(0.0, len_bonus + max(0.0, 6.0 - desc * 2.5))), 1)

        # 5. Sound-symbolism mood match (0–15); supports blended moods e.g. "clinical,calm"
        _, sharp_r, soft_r = sound_profile(w)
        moods = [m.strip() for m in self.mood.replace("+", ",").split(",") if m.strip()] or ["neutral"]
        parts = []
        for m in moods:
            if m in ("clinical", "sharp", "bold", "tech", "precise"):
                parts.append(4.0 + sharp_r * 11.0)
            elif m in ("calm", "warm", "soft", "organic", "gentle", "botanical"):
                parts.append(4.0 + soft_r * 11.0)
            else:  # neutral / editorial / balanced
                parts.append(15.0 - abs(sharp_r - soft_r) * 8.0)
        mood_s = round(min(15.0, max(0.0, sum(parts) / len(parts))), 1)

        total = round(min(100.0, pronounce + rhythm + novelty + visual + mood_s), 1)
        return ScoreBreakdown(
            pronounceability=pronounce,
            rhythm=rhythm,
            novelty=novelty,
            visual_balance=visual,
            sound_mood=mood_s,
            total=total,
        )
