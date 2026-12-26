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


class DuplicateField(ValueError):
    pass


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise DuplicateField
    return fields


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


def saved_rows(data):
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected non-empty rows in a saved .scores.json file")
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"rows[{index}] must be an object")
        for key, low, high in (("recall", -1, 1), ("conviction", 1, 5)):
            value = row.get(key)
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError(f"rows[{index}].{key} must be between {low} and {high}")
    return rows


def by_role(rows):
    roles = {}
    for number, row in enumerate(rows, 1):
        role = row.get("persona")
        if not isinstance(role, str) or not role.strip() or role.strip() in roles:
            raise ValueError("comparison needs one unique, non-empty persona per row")
        roles[role.strip()] = (number, row)
    return roles


def comparison(previous, current):
    old, new = by_role(previous["rows"]), by_role(current["rows"])
    if old.keys() != new.keys():
        raise ValueError("comparison needs the same set of personas in both files")

    verdicts = ["PASS" if scores["pass"] else "REVISE" for scores in (previous, current)]
    print("Previous -> current:", " -> ".join(verdicts))
    print("Check that both runs used the same question, roles, model and anchors.")
    declines = 0
    for role, (number, row) in new.items():
        was, prior = old[role]
        recall = row["recall"] - prior["recall"]
        conviction = row["conviction"] - prior["conviction"]
        print(f"Reader {number} (was {was}): recall {recall:+.6g} / conviction {conviction:+.6g}")
        if recall < 0:
            print("  Check the takeaway. Did the reader miss the decision?")
        if conviction < 0:
            print("  Check the reaction. What changed between drafts?")
        if recall < 0 or conviction < 0:
            declines += 1
    print(f"Readers with a decline: {declines}" if declines else "No individual declines.")


def display_score(value, *limits):
    short = format(value, ".6g")
    return short if all((float(short) < limit) == (value < limit) for limit in limits) else str(value)


def joint_check(rows, thresholds):
    """Ask if the two means describe the same readers. Leave the verdict unchanged."""
    both = 0
    recall_only, conviction_only = [], []
    for number, row in enumerate(rows, 1):
        recalled = row["recall"] >= thresholds["recall"]
        convinced = row["conviction"] >= thresholds["conviction"]
        if recalled and convinced:
            both += 1
        elif recalled:
            recall_only.append(str(number))
        elif convinced:
            conviction_only.append(str(number))
    print(f"Same reader meets both mean targets: {both}/{len(rows)}.")
    if recall_only:
        print(f"Recall only: {', '.join(recall_only)}. What shaped their response?")
    if conviction_only:
        print(f"Conviction only: {', '.join(conviction_only)}. How did they restate the main point?")


def report(result, thresholds):
    rows = result["rows"]
    for number, row in enumerate(rows, 1):
        recall = display_score(row["recall"], thresholds["minimum"], thresholds["recall"])
        conviction = display_score(row["conviction"], thresholds["conviction"])
        print(f"Reader {number}: recall {recall} / conviction {conviction}")
    mean = display_score(result["mean_recall"], thresholds["recall"])
    minimum = display_score(result["min_recall"], thresholds["minimum"])
    conviction = display_score(result["mean_conviction"], thresholds["conviction"])
    print(f"mean recall {mean} (min {minimum}) / mean conviction {conviction}")
    for key, field in (("recall", "takeaway"), ("conviction", "reaction")):
        lowest = min(row[key] for row in rows)
        numbers = [str(i) for i, row in enumerate(rows, 1) if row[key] == lowest]
        label = "reader" if len(numbers) == 1 else "readers"
        print(f"Lowest {key}: {label} {', '.join(numbers)}. Check the {field} in the input.")
    joint_check(rows, thresholds)
    for key, value, limit in missed(result, **thresholds):
        print(f"Below target: {key} {display_score(value, limit)} < {limit}")
    print("VERDICT:", "PASS" if result["pass"] else "REVISE")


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
    parser.add_argument("input", type=Path, help="reaction JSON or, with --review or --compare, a saved .scores.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="write scores here instead of replacing the adjacent .scores.json")
    mode.add_argument("--check", action="store_true", help="validate the input without downloading a model or writing files")
    mode.add_argument("--compare", type=Path, metavar="BEFORE", help="compare current scores with earlier saved scores by role, offline")
    mode.add_argument("--review", action="store_true", help="recompute the verdict from saved rows offline, without writing files")
    parser.add_argument("--lang", default="ja", choices=["ja", "en"])
    parser.add_argument("--anchors", default="approval", choices=["approval", "understanding"])
    parser.add_argument("--pass-conviction", type=float, default=DEFAULT_CONVICTION)
    parser.add_argument("--pass-recall", type=float, default=DEFAULT_RECALL)
    parser.add_argument("--pass-min-recall", type=float, default=DEFAULT_MIN_RECALL)
    args = parser.parse_args()

    if not 1 <= args.pass_conviction <= 5:
        parser.error("--pass-conviction must be between 1 and 5")
    if not -1 <= args.pass_recall <= 1 or not -1 <= args.pass_min_recall <= 1:
        parser.error("recall thresholds must be between -1 and 1")
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        if args.compare:
            previous = json.loads(args.compare.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except DuplicateField:
        parser.error("duplicate JSON field. Keep one value per field in each object")
    except json.JSONDecodeError as error:
        parser.error(f"invalid input JSON at line {error.lineno}, column {error.colno}")
    except (OSError, UnicodeError):
        parser.error("cannot read input. Check that it is a readable UTF-8 file")

    except (RecursionError, ValueError):
        parser.error("check JSON number sizes and nesting")

    thresholds = dict(conviction=args.pass_conviction, recall=args.pass_recall, minimum=args.pass_min_recall)
    try:
        if args.review or args.compare:
            rows = saved_rows(data)
        else:
            validate(data)
            if args.check:
                print(f"Input valid. Readers: {len(data['readers'])}. No scores written.")
                return 0
            output = args.output or args.input.with_suffix(".scores.json")
            if output.is_symlink() or output.resolve() == args.input.resolve():
                parser.error("choose a separate output file without symbolic links")
            if output.is_dir() or not output.parent.is_dir():
                parser.error("choose an output file in an existing directory")
            path = ANCHORS / f"{args.anchors}_{args.lang}.json"
            anchors = json.loads(path.read_text(encoding="utf-8"))
            from fastembed import TextEmbedding

            rows = score(data, anchors, TextEmbedding(model_name=MODEL, threads=2))
        result = summarize(rows, **thresholds)
        if args.compare:
            comparison(summarize(saved_rows(previous), **thresholds), result)
    except ImportError:
        parser.error("install the packages listed in requirements.txt to score reactions")
    except ValueError as error:
        parser.error(str(error))
    except (OSError, RuntimeError):
        parser.error("cannot score the input. Check the anchor files and local model cache")

    if args.review or args.compare:
        print("Recomputed from saved rows using the current thresholds. No scores written.")
    else:
        try:
            save_scores(output, result)
        except OSError:
            parser.error("cannot save output. Check directory permissions and free space")
    report(result, thresholds)

    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
