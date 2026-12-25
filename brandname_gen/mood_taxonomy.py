from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class MoodVector:
    """Standardized PAD (Mehrabian & Russell, 1994) coordinates in [-1.0, +1.0]."""

    pleasure: float
    arousal: float
    dominance: float
    sharpness: float  # [-1.0 soft/bouba .. +1.0 sharp/kiki]


# Public, commercial-safe standardized vocabulary:
# 1) Plutchik (1980) 8 primary emotions
# 2) Ou et al. (2004) / Sanzo Wada 10 moods
# 3) Ou et al. (2004) / Sanzo Wada 9 emotions
MOOD_TAXONOMY: Dict[str, MoodVector] = {
    # Plutchik (1980) — 8 primary emotions
    "joy": MoodVector(0.80, 0.50, 0.35, -0.15),
    "trust": MoodVector(0.65, -0.10, 0.30, -0.35),
    "fear": MoodVector(-0.65, 0.60, -0.60, 0.55),
    "surprise": MoodVector(0.25, 0.85, -0.15, 0.45),
    "sadness": MoodVector(-0.65, -0.45, -0.50, -0.55),
    "disgust": MoodVector(-0.70, 0.15, 0.10, 0.65),
    "anger": MoodVector(-0.55, 0.75, 0.55, 0.85),
    "anticipation": MoodVector(0.35, 0.45, 0.25, 0.25),
    # Ou et al. (2004) / Sanzo Wada — 10 moods
    "airy": MoodVector(0.45, -0.15, -0.10, -0.45),
    "cool": MoodVector(0.15, -0.25, 0.15, 0.50),
    "grounded": MoodVector(0.30, -0.35, 0.45, -0.15),
    "hard": MoodVector(-0.10, 0.35, 0.65, 0.85),
    "heavy": MoodVector(-0.20, -0.10, 0.50, 0.20),
    "high-contrast": MoodVector(0.05, 0.55, 0.50, 0.75),
    "neutral": MoodVector(0.00, 0.00, 0.00, 0.00),
    "soft": MoodVector(0.45, -0.45, -0.20, -0.80),
    "tonal": MoodVector(0.25, -0.30, 0.05, -0.25),
    "warm": MoodVector(0.55, 0.10, 0.15, -0.60),
    # Ou et al. (2004) / Sanzo Wada — 9 emotions
    "active": MoodVector(0.35, 0.70, 0.40, 0.55),
    "authoritative": MoodVector(0.10, 0.25, 0.85, 0.65),
    "balanced": MoodVector(0.20, -0.10, 0.15, 0.00),
    "calm": MoodVector(0.50, -0.60, 0.10, -0.75),
    "energetic": MoodVector(0.55, 0.85, 0.35, 0.50),
    "gentle": MoodVector(0.55, -0.50, -0.15, -0.85),
    "inviting": MoodVector(0.70, 0.15, 0.10, -0.45),
    "passive": MoodVector(0.05, -0.65, -0.35, -0.50),
    "restrained": MoodVector(0.05, -0.40, 0.35, 0.25),
}


def resolve_mood(raw: str) -> Tuple[MoodVector, List[str]]:
    """Parse canonical mood names (comma/+ separated) or raw 'pad=P,A,D' into one MoodVector."""
    s = (raw or "neutral").strip().lower()
    if s.startswith("pad="):
        parts = [float(x.strip()) for x in s[4:].split(",")]
        if len(parts) != 3:
            raise ValueError(f"Expected pad=P,A,D (3 floats), got: {raw}")
        p, a, d = (max(-1.0, min(1.0, v)) for v in parts)
        # Derive phonetic sharpness from Arousal + Dominance (+ slight negative Pleasure for crispness).
        sharp = max(-1.0, min(1.0, 0.50 * a + 0.55 * d - 0.20 * p))
        return MoodVector(p, a, d, round(sharp, 3)), [f"pad={p:.2f},{a:.2f},{d:.2f}"]

    tokens = [t.strip() for t in s.replace("+", ",").split(",") if t.strip()]
    if not tokens:
        tokens = ["neutral"]

    unknown = [t for t in tokens if t not in MOOD_TAXONOMY]
    if unknown:
        valid = ", ".join(sorted(MOOD_TAXONOMY))
        raise ValueError(
            f"Unknown mood(s): {', '.join(unknown)}. "
            f"Use canonical names ({valid}) or raw 'pad=P,A,D'."
        )

    vecs = [MOOD_TAXONOMY[t] for t in tokens]
    n = float(len(vecs))
    avg = MoodVector(
        pleasure=round(sum(v.pleasure for v in vecs) / n, 3),
        arousal=round(sum(v.arousal for v in vecs) / n, 3),
        dominance=round(sum(v.dominance for v in vecs) / n, 3),
        sharpness=round(sum(v.sharpness for v in vecs) / n, 3),
    )
    return avg, tokens
