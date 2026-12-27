# 無線LAN導入ハンドブックのスライド版 / Slide edition of the Wireless LAN Deployment Handbook

`docs/wlan-handbook/` のハンドブックを、横向き 16:9 のパワポにします。PDF に書き出しても横向きのままです。

- 日本語: `docs/slides/wlan-handbook.pptx`(原稿は `docs/wlan-handbook/*.md`)
- 英語: `docs/slides/wlan-handbook.en.pptx`(原稿はこのフォルダの `en/*.md`)
- 図は `docs/wlan-handbook/images/*.svg` を、スライドの図形と文字に描き直しています(画像の貼り付けではないので、パワポで直せます)。英語の図の文字は `svg-text.en.json`。
- 章の順番は README.md の目次の順です。章を足したら、目次と英語の原稿(`en/`)、図の英語(`svg-text.en.json`)を足して作り直します。

```bash
npm i pptxgenjs
node tools/decks/wlan_handbook_deck.js ja docs/slides/wlan-handbook.pptx
node tools/decks/wlan_handbook_deck.js en docs/slides/wlan-handbook.en.pptx
```

This turns the handbook in `docs/wlan-handbook/` into landscape 16:9 PowerPoint decks (Japanese and English). The English source is in `en/`, and the English figure labels are in `svg-text.en.json`. Figures are redrawn as native shapes from the SVG files, so they stay editable.
