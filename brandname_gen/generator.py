from __future__ import annotations

import random
import secrets
from typing import List, Set

from .corpus import LoadedCorpus, load_corpus, load_novelty_words
from .filters import DEFAULT_BLOCKLIST_PATH, NameFilter, load_blocklists, load_csv_brands
from .models import Candidate, CheckResult, GeneratorConfig
from .mood_taxonomy import resolve_mood
from .phonetics import clean_bigrams, count_syllables, levenshtein, sound_profile
from .pipeline import HybridPipeline
from .scorer import NameScorer


class BrandNameGenerator:
    """Facade class for deterministic hybrid brand-name generation & shortlist checks."""

    def __init__(self, config: GeneratorConfig = GeneratorConfig()) -> None:
        self.config = config
        self.corpus: LoadedCorpus = load_corpus(corpus_path=config.corpus_path, lang=config.lang)
        self.corpus_set: Set[str] = set(self.corpus.words) | load_novelty_words()
        self.mood_vector, self.mood_tokens = resolve_mood(config.mood)
        self.blocklists = load_blocklists(config.blocklist_path or DEFAULT_BLOCKLIST_PATH)
        self.competitors, self.comp_soundex = load_csv_brands(config.exclude_csvs)
        self.pipeline = HybridPipeline(
            corpus=self.corpus,
            clean_suffixes=self.blocklists.clean_suffixes,
            markov_order=config.markov_order,
            temperature=config.temperature,
            markov_weight=config.markov_weight,
            phonotactic_weight=config.phonotactic_weight,
            root_suffix_weight=config.root_suffix_weight,
            target_sharpness=self.mood_vector.sharpness,
        )
        self.filter = NameFilter(
            corpus_words=self.corpus_set,
            blocklists=self.blocklists,
            min_len=config.min_len,
            max_len=config.max_len,
            strict_novelty=config.strict_novelty,
            competitor_brands=self.competitors,
            competitor_soundex=self.comp_soundex,
        )
        self.scorer = NameScorer(
            bigrams=clean_bigrams(self.corpus.words),
            mood=config.mood,
            competitor_brands=self.competitors,
        )

    def generate(self) -> List[Candidate]:
        rng = random.Random(self.config.seed) if self.config.seed is not None else secrets.SystemRandom()
        target_pool = max(self.config.count * 12, 150)
        seen: Set[str] = set()
        pool: List[Candidate] = []

        for _ in range(self.config.max_attempts):
            raw, step = self.pipeline.sample_one(rng, self.config.max_len)
            w = raw.strip().lower()
            if not w or w in seen:
                continue
            seen.add(w)
            if self.filter.check(w, check_corpus=True):
                continue
            sb = self.scorer.score(w, in_corpus=(w in self.corpus_set))
            prof, _, _ = sound_profile(w)
            pool.append(
                Candidate(
                    name=w.capitalize(),
                    score=sb,
                    source_step=step,
                    syllables=count_syllables(w),
                    sound_profile=prof,
                    corpus_source=self.corpus.source_name,
                )
            )
            if len(pool) >= target_pool:
                break

        pool.sort(key=lambda c: (-c.score.total, c.name))
        # Diversity filter: avoid near-duplicate siblings (e.g. Baler/Barin, Paran/Para).
        selected: List[Candidate] = []
        for cand in pool:
            cw = cand.name.lower()
            too_close = any(
                levenshtein(cw, prev.name.lower()) <= 2 or cw[:3] == prev.name.lower()[:3]
                for prev in selected
            )
            if not too_close:
                selected.append(cand)
            if len(selected) >= self.config.count:
                break
        # Backfill only if strict diversity left fewer than requested.
        if len(selected) < self.config.count:
            picked = {c.name for c in selected}
            for cand in pool:
                if cand.name not in picked:
                    selected.append(cand)
                if len(selected) >= self.config.count:
                    break
        return selected

    def check_name(self, name: str) -> CheckResult:
        cleaned = name.strip()
        w = cleaned.lower()
        reasons = self.filter.check(w, check_corpus=False)
        sb = self.scorer.score(w, in_corpus=(w in self.corpus_set))
        prof, _, _ = sound_profile(w)
        return CheckResult(
            name=cleaned,
            passed=(len(reasons) == 0),
            reasons=reasons,
            score=sb,
            syllables=count_syllables(w),
            sound_profile=prof,
        )
