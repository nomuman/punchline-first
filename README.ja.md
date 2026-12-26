# punchline-first

[English](README.md) · [導入方法](#導入方法) · [構成例](skills/punchline-first/assets/example.md)

「B案を承認してほしい」と書いたつもりでも、読み手には進捗報告に見えることがあります。提案書や報告書の要点がどう伝わったか、読み手の言葉で確かめます。

## 同じ提案を二通りに書く

[背景から始める案](examples/sample-doc-bad.md) は、候補の機能を3つ並べて検討状況を説明します。[判断事項から始める案](examples/sample-doc-good.md) は、冒頭で「B案の先行開発をご承認ください」と依頼します。続けて、工数がA案の半分という見積もりと、4週間で継続率への影響を確かめる計画を示します。

[読み手ごとの比較画面](examples/readers.html)をダウンロードし、ブラウザで開いてください。「財務」では、承認の依頼は伝わっても、費用の見積もりが足りないことが分かります。通信は不要です。

架空の企画に4人分の模擬回答を用意しました。採点には書き手の一文と模擬回答を使います。本文は読みません。2案では情報量も変えているので、書く順番だけの効果は分かりません。

| 例 | 要点の平均類似度 | 最低類似度 | 納得度の平均 | 判定 |
|---|---:|---:|---:|---|
| [背景から始める](examples/reactions-bad.scores.json) | 0.583 | 0.493 | 2.19 | 要修正 |
| [判断事項から始める](examples/reactions-good.scores.json) | 0.839 | 0.801 | 3.93 | 合格 |

**要点の類似度**は、書き手の一文と、読み手が言い直した内容のコサイン類似度です。**納得度**は、反応が5段階のどの例文に近いかを点数にしたものです。同じ表現を使っていても賛否が異なる場合があります。数値と一緒に、各自が何に引っかかったのかを読みます。

## 合格しても、誰か一人を置き去りにしていないか

```sh
python3 skills/punchline-first/scripts/score_document.py examples/compare-after.json --compare examples/compare-before.json
```

Python 3.10以上で、**新版を先に**指定します。ここでは上の4人とは別に、2人の模擬採点を比較します。改稿後は合格。ところが、旧1人目の編集者は新版では2人目に移り、要点の類似度は0.15上がっても納得度は1下がりました。説明を短くしたときに、必要な根拠まで消えたのでしょうか。自分の2稿でも、点が下がった人の反応を読み返してみてください。

両方のファイルで前後の空白を除いた役割名が重複なく一致する場合に、新旧の行番号と増減を表示します。判断事項、読み手、言語、モデル、基準例が同じかは手元で確かめてください。現在の下限値で両方を再判定し、新版の判定を終了コードに反映します。役割名の表示、通信、書き込みはありません。

## 合格したのに、両方の目標に届いた人はゼロ？

```sh
python3 skills/punchline-first/scripts/score_document.py examples/split.scores.json --review
```

架空の2人は平均類似度0.75、平均納得度4で合格です。1人目は要点を捉えていても納得度が足りない。2人目は納得度が高くても、別のことに賛成しているかもしれません。1人目に「何が引っかかりますか」、2人目に「何をする案でしたか」と聞いてみてください。

`Same reader` は2つの平均の目標値を同じ回答で満たす人数です。類似度の最低基準は従来どおり正式な合否に使い、この補助表示は判定を変えません。数字は読み直す手がかりです。

## 導入方法

```sh
npx skills add nomuman/punchline-first
```

[スキルのフォルダ](skills/punchline-first) を利用中のエージェントのスキル置き場へコピーしても使えます。[執筆手順](skills/punchline-first/SKILL.md) に沿って、判断事項、根拠、構成、本文の順に進めます。判断を左右する条件やリスクは本文に残します。

## 採点を試す

保存した点数を見直すには、Python 3.10以上で次のコマンドを実行します。読み手は入力順の番号で表示します。`Lowest recall` なら要点の言い直し、`Lowest conviction` ならその人の反応を読み返してください。

```sh
python3 skills/punchline-first/scripts/score_document.py examples/reactions-good.scores.json --review
```

`--review` は保存済みの各行から判定を計算し直します。自分の下限値を指定していた場合はもう一度指定してください。新しい回答の形式だけを調べるには `--check` を使います。どちらもモデルの取得やファイルの書き込みはありません。

```sh
python3 skills/punchline-first/scripts/score_document.py examples/reactions-good.json --check
```

新しく採点するには、[uv](https://docs.astral.sh/uv/) と、[Pillow の修正版](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)のビルドに使う C コンパイラ、Python・JPEG・zlib の開発用ヘッダーが必要です。リポジトリのルートで実行してください。初回は多言語モデルを取得し、計算は端末内で行います。

```sh
uv run --no-project --python 3.11 --with-requirements skills/punchline-first/requirements.txt \
  --config-settings-package pillow:jpeg2000=disable \
  python skills/punchline-first/scripts/score_document.py \
  examples/reactions-good.json --lang ja --output result.scores.json
```

`REVISE` の場合、`Below target` の行に基準を下回った項目、実測値、下限が並びます。

[入力例](examples/reactions-good.json) の `punchline` に書き手の一文を入れます。`readers` には、役割 `persona`、要点の言い直し `takeaway`、反応 `reaction` を1人ずつ記入します。保存先のJSONに役割名が残るため、公開時は個人名を避けてください。`--output` を省略すると入力と同じ場所の `*.scores.json` を置き換えます。

| 引数 | 初期値 | 意味 |
|---|---|---|
| `--lang` | `ja` | 日本語か英語（`en`）の例文を使います。 |
| `--anchors` | `approval` | 承認を求める資料向けです。説明資料には `understanding` を選べます。 |
| `--pass-conviction` | 3.8 | 納得度の平均の下限。1〜5の範囲で指定します。 |
| `--pass-recall` | 0.70 | 要点の類似度の平均の下限。 |
| `--pass-min-recall` | 0.55 | 全員が満たすべき類似度の下限。 |

3つの基準すべてを丸める前の値で判定します。終了コードは合格が `0`、要修正が `1`、入力不備が `2` です。`python3 -m unittest discover -s tests` でモデルをダウンロードせずに入力と境界値を確認できます。

## 参考と限界

採点方法は [ssr-lab](https://github.com/nomuman/ssr-lab) を参考にしています。執筆とスライドの確認項目に使った資料は [英語版](README.md#sources-and-scope) にまとめました。模擬回答は見直す箇所を探す手掛かりです。重要な資料では、実際の読み手に判断の理由を聞き、根拠の正しさも確認してください。

[MIT ライセンス](LICENSE)
