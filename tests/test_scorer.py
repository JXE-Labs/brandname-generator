from __future__ import annotations

import unittest

from brandname_gen.scorer import NameScorer


class TestScorer(unittest.TestCase):
    def test_bounds_and_mood_alignment(self) -> None:
        bg = {"ki", "it", "te", "es", "mo", "ol", "la", "an", "na", "ar"}
        sharp_scorer = NameScorer(bigrams=bg, mood="cool,restrained,authoritative")
        soft_scorer = NameScorer(bigrams=bg, mood="calm,gentle")
        pad_scorer = NameScorer(bigrams=bg, mood="pad=0.3,0.4,0.7")

        for word in ("Kites", "Molana", "Tekis", "Numor"):
            s = sharp_scorer.score(word)
            self.assertGreaterEqual(s.total, 0.0)
            self.assertLessEqual(s.total, 100.0)

        self.assertGreater(
            sharp_scorer.score("Kitek").sound_mood,
            sharp_scorer.score("Molun").sound_mood,
        )
        self.assertGreater(
            soft_scorer.score("Molun").sound_mood,
            soft_scorer.score("Kitek").sound_mood,
        )
        self.assertGreater(
            pad_scorer.score("Kitek").sound_mood,
            pad_scorer.score("Molun").sound_mood,
        )


if __name__ == "__main__":
    unittest.main()
