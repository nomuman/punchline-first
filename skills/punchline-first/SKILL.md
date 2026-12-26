---
name: punchline-first
description: "Draft or revise proposals, reports, specifications and slide outlines around the decision a reader needs to make. Compare reader takeaways and reactions with that decision using an optional local scoring script."
---

# Punchline-first writing

## 1. Identify the decision

Write one sentence naming the reader, the decision or finding, and the strongest reason. For example, “Approve a four-week trial of option B because it tests the retention hypothesis at half the estimated development effort of A.”

Use the user's brief when it already answers these questions. If two plausible interpretations would lead to different recommendations, resolve that difference before drafting. For an exploratory request, give the user an outline of what is known and what needs a decision.

## 2. Establish the evidence

Record the main conclusion, the two to four facts that support it, their sources and what remains uncertain. Label estimates and hypothetical examples. Leave an unsupported number out. If a missing fact could reverse the recommendation, identify it next to the recommendation.

For a request to review the outline first, pause after the bullets. Otherwise use them to draft the document.

## 3. Draft from the reader's question

Put the decision or finding in the title or opening sentence. Explain why it matters to this reader, the likely cost or consequence, and what happens next. Keep material risks, dependencies and competing explanations visible. Move supporting tables, detailed calculations and background into a labelled supplement.

| Document | Example opening |
|---|---|
| Decision | B案の先行開発をご承認ください。A案の半分の工数で、継続率への影響を確かめられる見込みです。 |
| Report | 先週の試験で、登録後に確認メールが届かない事例を再現しました。 |
| Status | 納品日の確定には、金曜日までに部品の代替案を選ぶ必要があります。 |

See [the worked example](assets/example.md) for a draft outline.

## 4. Review the argument

- Can the author explain each claim and show where the supporting number came from?
- Does the body answer the question in the opening sentence? If another decision appears near the end, decide whether it needs its own document.
- If several comments point to the same missing decision or comparison, fix the outline before editing sentences.
- Check the most consequential counterargument. Tell the reader which facts would change the recommendation.

## 5. Check what readers took away

When a reader test is useful, choose three to five roles in the audience. Give each reader only the main text. Ask “What are you being asked to decide or understand?” and “How would you respond, and why?” Keep the intended answer hidden until responses are recorded. Label simulated reactions and separate them from feedback from real people.

Use role labels in place of personal names. Save the intended sentence in `punchline` and each response in `readers` with `persona`, `takeaway` and `reaction` strings. For scoring, run uv from this skill’s directory. Building Pillow requires a C compiler and Python, JPEG and zlib development headers.

```sh
uv run --no-project --python 3.11 --with-requirements requirements.txt \
  --config-settings-package pillow:jpeg2000=disable \
  python scripts/score_document.py reactions.json --lang ja --output result.scores.json
```

To revisit scores offline, run `python scripts/score_document.py result.scores.json --review` with the thresholds you used before. Read the original responses at the listed positions. Console numbers start at 1. Keep real names out of the labels saved in score files.

Use `--check` without `--output` for a local input check. It skips scoring and leaves existing files untouched. Each `Below target` line in a scored run identifies one missed threshold.

Choose `--lang en` for English. The default `--anchors approval` compares reactions to approval examples. Use `--anchors understanding` for explanations. The first run downloads an embedding model. If it is unavailable, report what you could check from the responses and leave the scores unreported.

The default PASS requires mean conviction of at least 3.8, mean recall of at least 0.70 and every reader's recall of at least 0.55. Scores are compared before rounding. Check whether the same readers reached both mean targets. For high conviction alone, ask how they restate the main point. For high recall alone, ask what shaped their response. A saved score alone cannot distinguish understanding from approval. This diagnostic leaves the verdict unchanged. Exit code 1 means REVISE. Exit code 2 indicates an input or setup problem.

Read the weakest response. If readers missed the decision, move it forward. If they understood and disagreed, investigate the objection. Similar phrasing can hide disagreement. Stop after three rounds or earlier if the evidence runs out. Record unresolved concerns even if the scores pass.

For a second draft, run `python scripts/score_document.py new.scores.json --compare old.scores.json`. Match each role once. Keep the decision, readers, language, model, anchors and thresholds fixed. Read the original reaction for each decline, even after a PASS. When recall rises but conviction falls, check what changed in the response before rewriting. Treat small changes as leads, without inferring an effect on real readers.

## Slides and visuals

Use the audience's reading context, the subject and any supplied brand guidelines to choose type, colours and layout. Each chart should make the claim in the title easy to check.

1. Reconcile totals, labels, date ranges and units with the source. Keep qualifications next to the number they affect.
2. Let the title state the finding, the chart show the evidence and the caption identify the source and scope.
3. Reuse group names across the deck so that readers can trace an action back to the finding that prompted it. Use a timeline when the sequence matters.
4. Review the slide at presentation size. Remove decorative icons, labels and repeated cards that compete with the evidence.

For optical alignment examples see [design-urawaza](https://github.com/nomuman/design-urawaza). Slide review also draws on [@fujikururi, スライドの「AIっぽさ」図解](https://x.com/fujikururi/status/2124647602448982268).
