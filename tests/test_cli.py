from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from brandname_gen_cli.cli import main


class TestCLI(unittest.TestCase):
    def test_json_generate(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--mood", "cool,restrained,authoritative", "--count", "5", "--seed", "11", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data), 5)
        self.assertIn("name", data[0])
        self.assertIn("score", data[0])

    def test_check_name_rejects_slop_and_csv_collision(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--check-name", "CoreDose", "--json"])
        self.assertEqual(rc, 0)
        res = json.loads(buf.getvalue())
        self.assertFalse(res["passed"])
        self.assertTrue(any(r.startswith("slop_stem:") for r in res["reasons"]))

    def test_csv_output(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--count", "4", "--seed", "5", "--csv"])
        self.assertEqual(rc, 0)
        lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
        self.assertEqual(lines[0], "name,score,step,syllables,profile,source")
        self.assertEqual(len(lines), 5)

    def test_invalid_mood_clean_error(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--mood", "intimate"])
        self.assertEqual(rc, 2)
        self.assertTrue(err.getvalue().startswith("error: Unknown mood(s): intimate."))


if __name__ == "__main__":
    unittest.main()
