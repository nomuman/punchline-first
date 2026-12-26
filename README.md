# punchline-first

[日本語](README.ja.md) · [Installation](#install) · [Worked example](skills/punchline-first/assets/example.md)

A writing skill for proposals, reports and slide outlines. Start with the decision a reader needs to make. After drafting, compare what readers understood with what you meant.

## What changes in a draft

Two example documents use the same fictional feature proposal. [The background-first version](examples/sample-doc-bad.md) lists three options. [The revised version](examples/sample-doc-good.md) asks the reader to approve option B first, compares the estimated development effort and identifies the retention question a four-week trial could answer.

Download and open the [reader comparison](examples/readers.html) in a browser. Select 財務 (finance). That reader understands the request in the revised draft and still wants a cost estimate. The example is in Japanese and works offline.

The scorer compares an intended point with four simulated responses for each version. It never reads the drafts. The revision also adds evidence, so the example cannot isolate the effect of moving the request to the opening.

| Example | Mean recall | Lowest recall | Mean conviction | Result |
|---|---:|---:|---:|---|
| [Background first](examples/reactions-bad.scores.json) | 0.583 | 0.493 | 2.19 | REVISE |
| [Decision first](examples/reactions-good.scores.json) | 0.839 | 0.801 | 3.93 | PASS |

**Recall** is the cosine similarity between a reader's takeaway and the intended point. **Conviction** estimates where the reaction falls among five sets of example responses. A high score can still conceal a factual error or disagreement. Read the responses and check the sources before relying on the draft.

## Did a passing revision lose a reader?

```sh
python3 skills/punchline-first/scripts/score_document.py examples/compare-after.json --compare examples/compare-before.json
```

Run this offline with Python 3.10+, **new file first**. This separate example uses two simulated readers. The revision passes. The editor moved from row 1 to row 2, gaining 0.15 in recall but losing a full point in conviction. Did a shorter proposal leave out the evidence the editor needed? Try your own two runs and read the reactions behind any drop.

Use the same decision, reader roles, language, model and anchors. The script can verify only that both files have the same unique role labels after trimming. It recomputes both verdicts at today's thresholds. Declines are prompts to investigate. The exit code tracks the new verdict. Role labels stay off the console. Neither file is changed.

## A pass that describes nobody

```sh
python3 skills/punchline-first/scripts/score_document.py examples/split.scores.json --review
```

The fictional pair averages 0.75 in recall and 4 in conviction. The draft passes, yet neither reader reaches both mean targets. Ask the first reader what shaped their response. Ask the second to restate the main point. Scores alone cannot tell you whether the scale measured agreement or understanding.

The `Same reader` count compares each row with the two mean targets. The separate recall floor still applies to the overall verdict. These clues tell you which responses to read again. They cannot establish understanding or agreement.

## Install

```sh
npx skills add nomuman/punchline-first
```

You can also copy [skills/punchline-first](skills/punchline-first) into your agent's skills directory. The [workflow](skills/punchline-first/SKILL.md) covers the decision, evidence, outline, draft and review. Keep any condition that could change the reader's decision in the main text.

## Reproduce the scores

Use Python 3.10+ to review a saved run. Reader numbers follow input order. For `Lowest recall`, compare the takeaway with your intended point. For `Lowest conviction`, read that person's response.

```sh
python3 skills/punchline-first/scripts/score_document.py examples/reactions-good.scores.json --review
```

`--review` recalculates the verdict from the saved rows. Pass the same thresholds to reproduce a custom verdict. Use `--check` for a new input. Both commands work offline and leave existing files untouched.

```sh
python3 skills/punchline-first/scripts/score_document.py examples/reactions-good.json --check
```

To score new responses, run [uv](https://docs.astral.sh/uv/) from the repository root. Building [the patched Pillow source](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) requires a C compiler and Python, JPEG and zlib development headers. The first run downloads the multilingual model. Scoring runs locally.

```sh
uv run --no-project --python 3.11 --with-requirements skills/punchline-first/requirements.txt \
  --config-settings-package pillow:jpeg2000=disable \
  python skills/punchline-first/scripts/score_document.py \
  examples/reactions-good.json --lang ja --output result.scores.json
```

For a `REVISE` verdict, each `Below target` line shows the metric, its unrounded value and the threshold it missed.

Use [the input example](examples/reactions-good.json) for the JSON format. Each reader needs a `persona`, a `takeaway` and a `reaction`. Without `--output` the script replaces the adjacent `*.scores.json` file. The saved JSON includes the reader labels. Use role names if you plan to share it.

| Option | Default | Purpose |
|---|---|---|
| `--lang` | `ja` | Select Japanese or English (`en`) anchors. |
| `--anchors` | `approval` | Use `understanding` for an explanation. |
| `--pass-conviction` | 3.8 | Minimum mean conviction on a 1–5 scale. |
| `--pass-recall` | 0.70 | Minimum mean recall. |
| `--pass-min-recall` | 0.55 | Minimum recall for every reader. |

The scorer compares unrounded values with all three thresholds. Exit codes are `0` for PASS, `1` for REVISE and `2` for invalid input. Run `python3 -m unittest discover -s tests` to check the fixtures, input validation and threshold boundaries without downloading a model.

## Sources and scope

The scoring approach builds on [ssr-lab](https://github.com/nomuman/ssr-lab). The workflow draws on `doc-coauthoring`, `stop-slop`, `humanizer` and `superpowers`. The slide checks draw on `frontend-slides`, `hallmark`, `frontend-design` and the references in the skill. Simulated responses help identify passages to revisit. Use real readers to assess whether the proposal works for its audience.

[MIT License](LICENSE)
