from __future__ import annotations

import os
import tempfile
import unittest

from brandname_gen.filters import NameFilter, load_blocklists, load_csv_brands


class TestFilters(unittest.TestCase):
    def setUp(self) -> None:
        self.bl = load_blocklists()

    def test_rejects_slop_stems(self) -> None:
        nf = NameFilter(corpus_words=set(), blocklists=self.bl)
        for bad in ("CoreDose", "PureLab", "VitaSkin", "LumiGlow"):
            reasons = nf.check(bad)
            self.assertTrue(any(r.startswith("slop_stem:") for r in reasons), f"{bad}: {reasons}")

    def test_rejects_csv_collisions(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as tf:
            tf.write("brand,url\nMinimalist,https://beminimalist.co\nDeconstruct,https://thedeconstruct.in\n")
            path = tf.name
        try:
            brands, sx = load_csv_brands([path])
            nf = NameFilter(
                corpus_words=set(),
                blocklists=self.bl,
                competitor_brands=brands,
                competitor_soundex=sx,
            )
            self.assertIn("competitor_exact", nf.check("Minimalist"))
            self.assertTrue(any(r.startswith("competitor_") for r in nf.check("Minimalists")))
            self.assertEqual(nf.check("Kestrel"), [])
        finally:
            os.remove(path)

    def test_rejects_bad_length_and_clusters(self) -> None:
        nf = NameFilter(corpus_words={"apple"}, blocklists=self.bl, min_len=4, max_len=9)
        self.assertIn("too_short(<4)", nf.check("ab"))
        self.assertIn("too_long(>9)", nf.check("abcdefghij"))
        self.assertIn("illegal_cluster", nf.check("bstrkp"))
        self.assertIn("in_corpus", nf.check("apple"))


if __name__ == "__main__":
    unittest.main()
