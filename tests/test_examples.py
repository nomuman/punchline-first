"""Validate examples and anchors: schema, coverage, value ranges."""
import glob
import json
import os
from pathlib import Path
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestAnchors(unittest.TestCase):
    def test_anchor_files(self):
        for path in glob.glob(os.path.join(ROOT, "skills/punchline-first/anchors/*.json")):
            with open(path, encoding="utf-8") as f:
                anchors = json.load(f)
            self.assertEqual(sorted(anchors.keys()), ["1", "2", "3", "4", "5"], path)
            for lvl, texts in anchors.items():
                self.assertEqual(len(texts), 6, f"{path} level {lvl}")
                self.assertTrue(all(isinstance(t, str) and t for t in texts))


class TestExamples(unittest.TestCase):
    def test_reader_page_has_its_own_font(self):
        import base64
        page = (Path(ROOT) / "examples/readers.html").read_text(encoding="utf-8")
        self.assertIn("font-src data:;", page)
        self.assertIn('font-family:"LINE Seed JP"', page)
        data = page.split("data:font/woff2;base64,", 1)[1].split(")", 1)[0]
        self.assertEqual(base64.b64decode(data, validate=True)[:4], b"wOF2")
        self.assertIn("© LY Corporation", page)

    def test_reader_comparison_matches_the_supplied_examples(self):
        folder = Path(ROOT) / "examples"
        markup = (folder / "readers.html").read_text(encoding="utf-8")
        payload = markup.split('id="readers">', 1)[1].split("</script>", 1)[0]
        comparison = json.loads(payload)
        self.assertEqual(len(comparison), 4)
        for version in ("good", "bad"):
            base = folder / f"reactions-{version}"
            readers = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))["readers"]
            scores = json.loads(base.with_suffix(".scores.json").read_text(encoding="utf-8"))["rows"]
            for item, reader, row in zip(comparison, readers, scores, strict=True):
                self.assertEqual(reader["persona"], item["persona"])
                for field in ("takeaway", "reaction"):
                    self.assertEqual(item[version][field], reader[field])
                for field in ("recall", "conviction"):
                    self.assertAlmostEqual(item[version][field], row[field], places=3)

    def test_reaction_files(self):
        for path in glob.glob(os.path.join(ROOT, "examples/reactions-*.json")):
            if path.endswith(".scores.json"):
                continue
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertTrue(data["punchline"], path)
            self.assertGreaterEqual(len(data["readers"]), 3, path)
            for r in data["readers"]:
                self.assertTrue(r["persona"] and r["takeaway"] and r["reaction"], path)

    def test_scores_match_verdicts(self):
        examples = os.path.join(ROOT, "examples")
        with open(os.path.join(examples, "reactions-bad.scores.json"), encoding="utf-8") as f:
            bad = json.load(f)
        with open(os.path.join(examples, "reactions-good.scores.json"), encoding="utf-8") as f:
            good = json.load(f)
        self.assertFalse(bad["pass"])
        self.assertTrue(good["pass"])
        self.assertGreater(good["mean_conviction"], bad["mean_conviction"])
        self.assertGreater(good["mean_recall"], bad["mean_recall"])


if __name__ == "__main__":
    unittest.main()
