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
        # Index corpus words by 2-char prefix for fast nearest-root lookups.
        self._prefix_index = {}
        for cw in self.corpus.words:
            if len(cw) >= 3:
                self._prefix_index.setdefault(cw[:2], []).append(cw)

    def _find_nearest_root(self, word: str) -> str:
        """Return closest real corpus word(s) sharing the stem + language tag."""
        w = word.lower()
        pool = self._prefix_index.get(w[:2], [])
        if not pool:
            return "-"
        ranked = sorted(
            (levenshtein(w, cw), -len(cw if w.startswith(cw[:3]) else ""), cw)
            for cw in pool[:250]
            if cw != w
        )
        if not ranked:
            return "-"
        best_cw = ranked[0][2]
        tag = self.corpus.word_langs.get(best_cw, self.corpus.lang)
        return f"{best_cw} ({tag})"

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
        # When unseeded (true random mode), shuffle within the high-scoring band for fresh variety.
        if self.config.seed is None and len(pool) > self.config.count:
            band = pool[: max(self.config.count * 4, 40)]
            rng.shuffle(band)
            pool = band + pool[len(band) :]
            # Keep soft quality preference while preserving shuffled order.
            pool = pool[: max(self.config.count * 4, 40)] + sorted(
                pool[max(self.config.count * 4, 40) :], key=lambda c: (-c.score.total, c.name)
            )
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
        # Attach nearest real root word only for final top-K (fast).
        result = [
            Candidate(
                name=c.name,
                score=c.score,
                source_step=c.source_step,
                syllables=c.syllables,
                sound_profile=c.sound_profile,
                corpus_source=c.corpus_source,
                nearest_root=self._find_nearest_root(c.name),
            )
            for c in selected
        ]
        result.sort(key=lambda c: (-c.score.total, c.name))
        return result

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
