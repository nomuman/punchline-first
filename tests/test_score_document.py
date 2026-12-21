import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/punchline-first/scripts/score_document.py"
SPEC = importlib.util.spec_from_file_location("scorer", SCRIPT)
scorer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scorer)


class ScoreTest(unittest.TestCase):
    def test_rounding_never_changes_the_verdict(self):
        for conviction, recall in ((3.796, 0.7), (3.8, 0.6996)):
            with self.subTest(conviction=conviction, recall=recall):
                result = scorer.summarize([{"recall": recall, "conviction": conviction}])
                self.assertFalse(result["pass"])
                self.assertEqual(result["mean_recall"], recall)
                self.assertEqual(result["mean_conviction"], conviction)

    def test_thresholds_include_equal_values_and_check_the_weakest_readers(self):
        first = {"recall": 0.55, "conviction": 3.8}
        second = {"recall": 0.85, "conviction": 3.8}
        self.assertTrue(scorer.summarize([first, second])["pass"])
        first["recall"] = 0.5499
        second["recall"] = 0.99
        self.assertFalse(scorer.summarize([first, second])["pass"])

    def test_invalid_inputs_stop_before_loading_a_model_or_changing_output(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "input.json"
            output = source.with_suffix(".scores.json")
            output.write_text("previous", encoding="utf-8")
            for document, field in (
                ({}, "punchline"),
                ({"punchline": "approve", "readers": []}, "readers"),
                ({"punchline": "approve", "readers": [None]}, "readers[0]"),
                ({"punchline": "approve", "readers": [
                    {"persona": "reviewer", "reaction": "  ", "takeaway": "approve"}
                ]}, "reaction"),
            ):
                with self.subTest(document=document):
                    source.write_text(json.dumps(document), encoding="utf-8")
                    result = subprocess.run([sys.executable, "-S", SCRIPT, source],
                                            text=True, capture_output=True, timeout=15)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(field, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(output.read_text(encoding="utf-8"), "previous")

    def test_check_reads_only_the_input_with_no_dependencies(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "input.json"
            source.write_text(json.dumps({
                "punchline": "private material",
                "readers": [{"persona": "private label", "takeaway": "ok", "reaction": "agree"}],
            }), encoding="utf-8")
            result = subprocess.run([sys.executable, "-S", SCRIPT, source, "--check"],
                                    text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Readers: 1", result.stdout)
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertEqual(list(Path(folder).iterdir()), [source])

    def test_revise_only_names_the_missed_thresholds(self):
        result = scorer.summarize([
            {"recall": 0.54999999, "conviction": 3.8},
            {"recall": 1.0, "conviction": 3.8},
        ])
        self.assertEqual(scorer.missed(result, 3.8, 0.7, 0.55), [("min_recall", 0.54999999, 0.55)])
        self.assertEqual(scorer.missed(result, 4.0, 0.7, 0.54), [("mean_conviction", 3.8, 4.0)])
        self.assertEqual(scorer.missed(result, 3.8, 0.7, 0.54), [])

    def test_invalid_output_or_threshold_preserves_input(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "input.json"
            source.write_text("{}", encoding="utf-8")
            for option, value, hint in (("--output", source, "output"),
                                        ("--pass-recall", "NaN", "recall"),
                                        ("--pass-conviction", "6", "conviction")):
                result = subprocess.run([sys.executable, "-S", SCRIPT, source, option, value],
                                        text=True, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 2)
                self.assertIn(hint, result.stderr)
                self.assertEqual(source.read_text(encoding="utf-8"), "{}")

    def test_stored_scores_can_reproduce_their_own_verdict(self):
        for name in ("good", "bad"):
            path = SCRIPT.parents[3] / "examples" / f"reactions-{name}.scores.json"
            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(result, scorer.summarize(result["rows"]))
            for row in result["rows"]:
                self.assertAlmostEqual(sum(row["pmf"]), 1)
