#!/usr/bin/env python3
"""Compare reader takeaways with a document's main point and score reactions."""

import argparse
import json
import math
import os
from pathlib import Path
from statistics import fmean
import sys
from tempfile import NamedTemporaryFile


ANCHORS = Path(__file__).resolve().parents[1] / "anchors"
MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
DEFAULT_CONVICTION = 3.8
DEFAULT_RECALL = 0.70
DEFAULT_MIN_RECALL = 0.55


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("punchline"), str) or not data["punchline"].strip():
        raise ValueError("punchline must be a non-empty string")
    if not isinstance(data.get("readers"), list) or not data["readers"]:
        raise ValueError("readers must be a non-empty list")
    for index, reader in enumerate(data["readers"]):
        if not isinstance(reader, dict):
            raise ValueError(f"readers[{index}] must be an object")
        for field in ("persona", "takeaway", "reaction"):
            if not isinstance(reader.get(field), str) or not reader[field].strip():
                raise ValueError(f"readers[{index}].{field} must be a non-empty string")


def missed(result, *, conviction=DEFAULT_CONVICTION, recall=DEFAULT_RECALL, minimum=DEFAULT_MIN_RECALL):
    limits = {"mean_conviction": conviction, "mean_recall": recall, "min_recall": minimum}
    return [
        (key, result[key], limit)
        for key, limit in limits.items()
        if not math.isfinite(result[key]) or result[key] < limit
    ]


def summarize(rows, conviction=DEFAULT_CONVICTION, recall=DEFAULT_RECALL, minimum=DEFAULT_MIN_RECALL):
    mean_recall = fmean(row["recall"] for row in rows)
    min_recall = min(row["recall"] for row in rows)
    mean_conviction = fmean(row["conviction"] for row in rows)
    result = {
        "rows": rows,
        "mean_recall": mean_recall,
        "min_recall": min_recall,
        "mean_conviction": mean_conviction,
    }
    result["pass"] = not missed(result, conviction=conviction, recall=recall, minimum=minimum)
    return result


def score(data, anchors, model):
    import numpy as np

    texts = [data["punchline"]]
    for reader in data["readers"]:
        texts.extend([reader["takeaway"], reader["reaction"]])
    groups = [anchors[str(level)] for level in range(1, 6)]
    texts.extend(text for group in groups for text in group)
    unique = list(dict.fromkeys(texts))
    vectors = {}
    for text, raw in zip(unique, model.embed(unique, batch_size=32), strict=True):
        vector = np.asarray(raw, dtype=np.float64)
        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("the embedding model returned an invalid vector")
        vectors[text] = vector / norm

    levels = [np.array([vectors[text] for text in group]) for group in groups]
    rows = []
    for reader in data["readers"]:
        recall = float(vectors[data["punchline"]] @ vectors[reader["takeaway"]])
        reaction = vectors[reader["reaction"]]
        similarities = [float(np.mean(level @ reaction)) for level in levels]
        weights = np.power(np.clip(similarities, 0.01, None), 10)
        pmf = weights / weights.sum()
        rows.append({
            "persona": reader["persona"],
            "recall": recall,
            "conviction": float(pmf @ np.arange(1, 6)),
            "pmf": pmf.tolist(),
        })
    return rows


def save_scores(path, result):
    content = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as temp:
        try:
            temp.write(content)
            temp.close()
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="write scores here instead of replacing the adjacent .scores.json")
    mode.add_argument("--check", action="store_true", help="validate the input without downloading a model or writing files")
    parser.add_argument("--lang", default="ja", choices=["ja", "en"])
    parser.add_argument("--anchors", default="approval", choices=["approval", "understanding"])
    parser.add_argument("--pass-conviction", type=float, default=DEFAULT_CONVICTION)
    parser.add_argument("--pass-recall", type=float, default=DEFAULT_RECALL)
    parser.add_argument("--pass-min-recall", type=float, default=DEFAULT_MIN_RECALL)
    args = parser.parse_args()

    output = args.output or args.input.with_suffix(".scores.json")
    if not args.check and (output.resolve() == args.input.resolve() or output.is_symlink()):
        parser.error("output must be a separate file, not the input or a symbolic link")
    if not 1 <= args.pass_conviction <= 5:
        parser.error("--pass-conviction must be between 1 and 5")
    if not -1 <= args.pass_recall <= 1 or not -1 <= args.pass_min_recall <= 1:
        parser.error("recall thresholds must be between -1 and 1")
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        validate(data)
        if args.check:
            print(f"Input valid. Readers: {len(data['readers'])}. No scores written.")
            return 0
        path = ANCHORS / f"{args.anchors}_{args.lang}.json"
        anchors = json.loads(path.read_text(encoding="utf-8"))
        from fastembed import TextEmbedding

        rows = score(data, anchors, TextEmbedding(model_name=MODEL, threads=2))
        thresholds = dict(conviction=args.pass_conviction, recall=args.pass_recall, minimum=args.pass_min_recall)
        result = summarize(rows, **thresholds)
        save_scores(output, result)
    except ImportError:
        parser.error("install fastembed and numpy to score reactions")
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))

    for row in rows:
        print(f"{row['persona']}: recall {row['recall']:.6g} / conviction {row['conviction']:.6g}")
    print(f"mean recall {result['mean_recall']:.6g} (min {result['min_recall']:.6g}) / "
          f"mean conviction {result['mean_conviction']:.6g}")
    for key, value, limit in missed(result, **thresholds):
        print(f"Below target: {key} {value} < {limit}")
    print("VERDICT:", "PASS" if result["pass"] else "REVISE")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
