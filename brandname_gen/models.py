from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class GeneratorConfig:
    lang: str = "en"  # "en" | "fr" | "de" | "hi" | "zh" | any wordfreq code
    mood: str = "neutral"  # "clinical" | "calm" | "warm" | "neutral"
    count: int = 20
    min_len: int = 4
    max_len: int = 11
    markov_order: int = 2
    temperature: float = 0.69
    markov_weight: float = 0.60
    phonotactic_weight: float = 0.20
    root_suffix_weight: float = 0.20
    seed: Optional[int] = None
    strict_novelty: bool = True
    exclude_csvs: List[str] = field(default_factory=list)
    corpus_path: Optional[str] = None
    blocklist_path: Optional[str] = None
    max_attempts: int = 4000


@dataclass(frozen=True)
class ScoreBreakdown:
    pronounceability: float
    rhythm: float
    novelty: float
    visual_balance: float
    sound_mood: float
    total: float


@dataclass(frozen=True)
class Candidate:
    name: str
    score: ScoreBreakdown
    source_step: str  # e.g. "unified(60/20/20)" or "human"
    syllables: int
    sound_profile: str  # internal/JSON: "sharp" | "soft" | "balanced"
    corpus_source: str
    nearest_root: str = ""  # closest real source word(s) + lang tag


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    reasons: List[str]
    score: ScoreBreakdown
    syllables: int
    sound_profile: str
