from __future__ import annotations

import os
import tempfile
import unittest

from brandname_gen import BrandNameGenerator, GeneratorConfig
from brandname_gen.corpus import to_latin


class TestPipeline(unittest.TestCase):
    def test_determinism_same_seed(self) -> None:
        cfg = GeneratorConfig(mood="cool,restrained,authoritative", count=15, seed=123)
        a = BrandNameGenerator(cfg).generate()
        b = BrandNameGenerator(cfg).generate()
        self.assertEqual([c.name for c in a], [c.name for c in b])
        self.assertEqual([c.score.total for c in a], [c.score.total for c in b])
        self.assertEqual(len(a), 15)

    def test_configurable_weights_label(self) -> None:
        cfg = GeneratorConfig(count=8, seed=7, markov_weight=0.8, phonotactic_weight=0.1, root_suffix_weight=0.1)
        out = BrandNameGenerator(cfg).generate()
        self.assertTrue(len(out) > 0)
        for c in out:
            self.assertEqual(c.source_step, "unified(80/10/10)")

    def test_to_latin_folds_and_transliterates(self) -> None:
        self.assertEqual(to_latin("éclat", "fr"), "eclat")
        self.assertEqual(to_latin("weiß", "de"), "weiss")
        hi = to_latin("कमल", "hi")
        self.assertTrue(hi.isascii() and hi.isalpha())
        self.assertEqual(hi, "kamal")
        ta = to_latin("தமிழ்", "ta")
        self.assertTrue(ta.isascii() and ta.isalpha())
        self.assertEqual(ta, "tamizh")

    def test_different_seed_changes_output(self) -> None:
        a = BrandNameGenerator(GeneratorConfig(count=15, seed=1)).generate()
        b = BrandNameGenerator(GeneratorConfig(count=15, seed=99)).generate()
        self.assertNotEqual([c.name for c in a], [c.name for c in b])

    def test_custom_corpus_override(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as tf:
            tf.write("\n".join(["solis", "verba", "lumen", "forma", "calor", "mollis", "tactus", "clarus"]))
            path = tf.name
        try:
            cfg = GeneratorConfig(corpus_path=path, count=8, seed=7)
            gen = BrandNameGenerator(cfg)
            self.assertTrue(gen.corpus.source_name.startswith("file:"))
            out = gen.generate()
            self.assertGreater(len(out), 0)
            for c in out:
                self.assertTrue(c.source_step.startswith("unified("))
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
