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

    def test_review_identifies_the_reader_by_position_without_printing_names(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "saved.json"
            body = json.dumps({
                "pass": True,
                "mean_recall": 1,
                "rows": [
                    {"persona": "private name", "recall": 0.99, "conviction": 3.5},
                    {"persona": "private name", "recall": 0.54999999, "conviction": 4.7},
                ],
            })
            source.write_text(body, encoding="utf-8")
            command = [sys.executable, "-S", SCRIPT, source, "--review"]
            result = subprocess.run(command, text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("Lowest recall: reader 2", result.stdout)
            self.assertIn("Lowest conviction: reader 1", result.stdout)
            self.assertIn("Below target: min_recall 0.54999999 < 0.55", result.stdout)
            self.assertIn("VERDICT: REVISE", result.stdout)
            relaxed = subprocess.run(command + ["--pass-min-recall", "0.54"],
                                     text=True, capture_output=True, timeout=15)
            self.assertEqual(relaxed.returncode, 0, relaxed.stderr)
            self.assertIn("VERDICT: PASS", relaxed.stdout)
            self.assertNotIn("private", result.stdout + relaxed.stdout)
            self.assertEqual(source.read_text(encoding="utf-8"), body)
            self.assertEqual(list(Path(folder).iterdir()), [source])

    def test_review_rejects_malformed_scores_before_loading_dependencies(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "private.json"
            for rows in ([], [None], [{}], [{"recall": True, "conviction": 4}],
                         [{"recall": 0.85, "conviction": float("nan")}],
                         [{"recall": -2, "conviction": 2}], [{"recall": 0.5, "conviction": 7}]):
                with self.subTest(rows=rows):
                    body = json.dumps({"rows": rows})
                    source.write_text(body, encoding="utf-8")
                    result = subprocess.run([sys.executable, "-S", SCRIPT, source, "--review"],
                                            text=True, capture_output=True, timeout=15)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("rows", result.stderr)
                    self.assertNotIn("private", result.stderr)
                    self.assertEqual(source.read_text(encoding="utf-8"), body)

    def test_file_errors_keep_paths_out_of_diagnostics(self):
        with TemporaryDirectory() as folder:
            for path in [Path(folder), Path(folder) / "private.json"]:
                result = subprocess.run([sys.executable, "-S", SCRIPT, path, "--check"],
                                        text=True, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(folder, result.stderr)
                self.assertIn("input", result.stderr)

    def test_duplicate_fields_cannot_hide_a_reaction_or_change_the_verdict(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "private.json"
            output = source.with_suffix(".scores.json")
            output.write_text("previous", encoding="utf-8")
            for mode, body in (
                ("--check", '{"punchline":"ask","readers":[{"persona":"a","takeaway":"b",'
                            '"reaction":"private objection","reaction":"agree"}]}'),
                ("--review", '{"rows":[{"recall":0.1,"recall":1,"conviction":5}]}'),
            ):
                with self.subTest(mode=mode):
                    source.write_text(body, encoding="utf-8")
                    result = subprocess.run([sys.executable, "-S", SCRIPT, source, mode],
                                            text=True, capture_output=True, timeout=15)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("duplicate", result.stderr.lower())
                    self.assertNotIn("private", result.stdout + result.stderr)
                    self.assertNotIn("VERDICT", result.stdout)
                    self.assertEqual(source.read_text(encoding="utf-8"), body)
                    self.assertEqual(output.read_text(encoding="utf-8"), "previous")

    def test_revise_only_names_the_missed_thresholds(self):
        result = scorer.summarize([
            {"recall": 0.54999999, "conviction": 3.8},
            {"recall": 1.0, "conviction": 3.8},
        ])
        self.assertEqual(scorer.missed(result), [("min_recall", 0.54999999, 0.55)])
        self.assertEqual(scorer.missed(result, conviction=4.0, minimum=0.54), [("mean_conviction", 3.8, 4.0)])
        self.assertEqual(scorer.missed(result, minimum=0.54), [])

    def test_review_shortens_long_decimals_without_rounding_a_miss_to_a_pass(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "saved.json"
            source.write_text(json.dumps({"rows": [
                {"recall": 0.54999999, "conviction": 2.1871944798820957},
            ]}), encoding="utf-8")
            result = subprocess.run([sys.executable, "-S", SCRIPT, source, "--review"],
                                    text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("Below target: mean_conviction 2.18719 < 3.8", result.stdout)
            self.assertIn("min 0.54999999", result.stdout)
            self.assertNotIn("2.1871944798820957", result.stdout)
            self.assertIn("Below target: min_recall 0.54999999 < 0.55", result.stdout)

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
