import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/punchline-first/scripts/score_document.py"


class CompareTest(unittest.TestCase):
    def compare(self, old, new, *args):
        with TemporaryDirectory() as folder:
            before, after = (Path(folder) / name for name in ("old", "new"))
            for path, rows in [(before, old), (after, new)]:
                path.write_text(json.dumps({"pass": False, "rows": rows}), encoding="utf-8")
            files = {p: p.read_bytes() for p in Path(folder).iterdir()}
            result = subprocess.run([sys.executable, "-S", SCRIPT, after, "--compare", before, *args],
                                    text=True, capture_output=True, timeout=10)
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertEqual(files, {p: p.read_bytes() for p in Path(folder).iterdir()})
            return result

    def test_a_passing_draft_can_lose_a_reader_even_after_reordering(self):
        a = dict(persona="private writer", recall=0.65, conviction=4.5)
        b = dict(persona="private designer", recall=0.55, conviction=2)
        result = self.compare([a, b], [dict(b, conviction=5, recall=0.95),
                                       dict(a, conviction=3.5, recall=0.8)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("REVISE -> PASS", result.stdout)
        self.assertIn("Reader 2 (was 1)", result.stdout)
        self.assertIn("Check the objection", result.stdout)
        self.assertIn("conviction -1", result.stdout)

    def test_thresholds_and_unchanged_scores(self):
        a = dict(persona="private", recall=0.8, conviction=4)
        result = self.compare([a], [a], "--pass-conviction", "4.1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("REVISE -> REVISE", result.stdout)
        self.assertIn("No individual declines", result.stdout)
        result = self.compare([a], [dict(a, recall=0.7999999999)])
        self.assertIn("Check the takeaway", result.stdout)

    def test_unmatched_or_ambiguous_roles_stop_without_output(self):
        a = dict(persona="private", recall=0.8, conviction=4)
        for old in [[dict(a, persona="other")], [a, dict(a, persona=" private ")],
                    [dict(a, persona=" ")], [dict(a, conviction=True)]]:
            result = self.compare(old, [a])
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
