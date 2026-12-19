---
name: deck-update
description: このリポジトリの PowerPoint 資料(docs/slides/*.pptx)にスライドを足す・直す手順と、描画して崩れを確かめる方法。「パワポに追記して」「スライドを足して」「資料を直して」と言われたとき、ai-driven-dev-behind-the-scenes.pptx・ai-driven-dev-kiro.pptx・nirvana-introduction-v2.pptx を触るときは必ずこのスキルを使う。
---

# 資料の更新

## 1. どの資料をどう作っているか

| 資料 | 作り方 |
|---|---|
| `docs/slides/ai-driven-dev-behind-the-scenes.pptx` | `tools/decks/ai_driven_dev_deck.js` から生成(pptxgenjs)。pptx を直接いじらず、スクリプトを直して作り直す |
| `docs/slides/ai-driven-dev-kiro.pptx` | `tools/decks/ai_driven_dev_kiro_deck.js` から生成 |
| `docs/slides/nirvana-introduction-v2.pptx` | 生成スクリプトは無い。python-pptx で直接編集し、最後に `python3 tools/decks/restyle_introduction_v2.py <pptx>` で見た目を基準にそろえる(何度流しても同じ) |
| `docs/slides/ai-driven-network-lab*.pptx`・`c1111x-zabbix-apphosting*.pptx` | `tools/decks/` の同名のスクリプトから生成 |

見た目の基準は syslog-analyzer の使い方パワポ(`docs/slides/usage-guide.ja.pptx`)。色・マスター(白地・上に琥珀の帯・濃い青緑の見出し)・カード・番号の丸・矢印・書き出し(zip の詰め直し)は `tools/decks/deck_style.js` にまとめてある。新しい資料もここの部品を使い、色は `S.STD` の hex で指定する(テーマ色の参照は使わない)。書き出しは `S.finish()`(大きさがマイナスの図形があれば止まる。上向きの矢印は `S.arrow` の反転で)。

生成は、pptxgenjs の入った node_modules を NODE_PATH に入れて、リポジトリのルートで:

```bash
NODE_PATH=<pptxgenjs のある node_modules> node tools/decks/ai_driven_dev_deck.js docs/slides/ai-driven-dev-behind-the-scenes.pptx
```

python-pptx で直接編集するときは、既存のスライドの図形を `copy.deepcopy` で写して形をそろえ、並び順は `prs.slides._sldIdLst` で入れ替える。表も既存の表を複製して中身を書き換えると見た目がそろう。

## 2. 書き方

- 文は短く、です・ます(依頼に指定があればそれに従う)。1 枚に詰め込みすぎない。
- 確かめられない製品の機能や数字は書かない。分からないものは「未確認」と書くか、外す。外したら報告で言う。
- この開発の実例(テスト件数・実機・見つけたバグ)は、CLAUDE.md や docs/ で確かめてから書く。
- 話す内容は読み上げ用のメモ(notes)に入れる。

## 3. 描画して確かめる(必ず)

```bash
soffice --headless --convert-to pdf <コピーした pptx>   # scratchpad で
pdftoppm -f <N> -l <N> -r 60 -png <pdf> <名前>
```

できた画像を見て、タイトルの折り返し・文字のはみ出し・表と下の文の重なり・空きすぎを直す。直したら描画し直す。足したスライドの番号は `pdftotext` で探せる。

## 4. 仕上げ

- CLAUDE.md の該当する「資料(…)」の行に、何枚目に何を足したかと全体の枚数を追記する。
- コミット・push し、資料ファイルを利用者に送る(SendUserFile)。資料だけの変更なら全体テストは不要。
