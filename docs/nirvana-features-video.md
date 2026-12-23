# ニルヴァーナの実装機能の紹介動画

[![ニルヴァーナの実装機能](images/nirvana-features-poster.jpg)](videos/nirvana-features.mp4)

動画(約 5 分 30 秒・字幕・ナレーション・BGM): [videos/nirvana-features.mp4](videos/nirvana-features.mp4)

ナレーション: VOICEVOX:No.7(アナウンス)

**English version** (about 4 min 40 s, English captions and narration): [videos/nirvana-features-en.mp4](videos/nirvana-features-en.mp4). Voice: Kokoro (AI). The screens themselves are in Japanese.

「Prometheus から Grafana に渡すデータを、ゼロから作った画面に渡したら」という始まりから、どんな機能を作り、何で確かめたかを、プロトコルの簡単な説明つきで紹介します。
画面の動き(リンク断・ループなど)を見せる動画は、別の [解説動画](nirvana-explainer-video.md) です。

## 章と、何で確かめたか

動画では、章ごとに右上の札で確かめた相手を示します。

| # | 章 | 確かめた相手 | 元の記録 |
|---|---|---|---|
| 01 | はじまり(Prometheus → Grafana の代わりに NIRVANA) | — | |
| 02 | 装置の様子を知る 3 つの方法 | — | |
| 03 | SNMP ポーリング | 実機 WS-C3650 | [nirvana-gnmi-via-gnmic.md](nirvana-gnmi-via-gnmic.md) |
| 04 | gNMI | 実機 WS-C3650 | 同上 |
| 05 | SNMP TRAP と syslog | TRAP は仮想ルーター(syslog は実機でも確認) | [nirvana-monitoring-iac.md](nirvana-monitoring-iac.md) |
| 06 | リンクが切れた瞬間(解説動画の切り抜き) | 仮想ルーター | [nirvana-explainer-video.md](nirvana-explainer-video.md) |
| 07 | OSPF | 実機 WS-C3650(1 台を VRF で 2 つに分けた) | [nirvana-gnmi-via-gnmic.md](nirvana-gnmi-via-gnmic.md) |
| 08 | BGP | 仮想ルーター + 本物の Prometheus、GoBGP | [valhalla-active-monitoring.md](valhalla-active-monitoring.md)、[external-tools-pyats-gobgp-gnmic-batfish.md](external-tools-pyats-gobgp-gnmic-batfish.md) |
| 09 | syslog をローカル LLM で要約 | 実機のログ + Ollama(qwen2.5:7b) | [nirvana-gnmi-via-gnmic.md](nirvana-gnmi-via-gnmic.md) |
| 10 | Zabbix | 実機 + Zabbix 7.0 | [nirvana-zabbix-addon.md](nirvana-zabbix-addon.md) |
| 11 | LibreNMS | 仮想ルーター + 本物の LibreNMS 26.11 | [nirvana-librenms-addon.md](nirvana-librenms-addon.md) |
| 12 | WORLD(Cloudflare Radar・RIPE Atlas・DShield・IIJ) | 本物の公開データ | [world-view.md](world-view.md) |
| 13 | 配線チェック(LLDP / CDP) | 仮想ルーター(実機からの取り込みは設計案まで) | [cdp-topology-consistency.md](cdp-topology-consistency.md) |
| 14 | VyOS の操作 | 本物の VyOS 1.3(コンテナ)。画像は練習用の応答での表示 | [vyos-containerlab.md](vyos-containerlab.md) |
| 15 | まとめの表 | — | |

## 作り直し方

台本は `tools/video/features/script_ja.json`(`s` が字幕、`r` が VOICEVOX に渡す読み)です。読み上げの長さから場面の時刻を決めるので、文を直して流すだけで画面も合います。

1. VOICEVOX ENGINE を起動: `docker run -d --network host voicevox/voicevox_engine:cpu-latest`(Docker Hub が混んでいれば `mirror.gcr.io/voicevox/...`)
2. `python tools/video/features/build.py <作業フォルダ> docs/videos/nirvana-features.mp4`(声を作る約 6 分 + 録画約 6 分。声は作業フォルダに残り、変えた文だけ作り直す)
3. 録画せずに場面だけ見るとき: `build.py ... --audio-only` のあと `node tools/video/features/record.js <作業フォルダ> <リポジトリ> --shots`

英語版は台本 `script_en.json` と Kokoro の声で、`build.py <作業フォルダ> docs/videos/nirvana-features-en.mp4 --lang en --kokoro-dir <モデルのフォルダ>`(モデルは [nirvana-explainer-video.md](nirvana-explainer-video.md) の「英語版の作り方」と同じ)。
日本語版の章や文を変えたら、`script_en.json` も同じ所を直します。

聞き取りやすさは、BGM を重ねた完成版を Whisper small で文字に起こして確かめました。最初の版では「値(ね)」が「根」「音」などに聞き取られたので「データ」に言い換え、VyOS の読みも直しています。Zabbix や LibreNMS などの固有名詞は、音声認識では別のつづりになります。抑揚の自然さは、この方法では分かりません。

配布や公開の前に、VOICEVOX と No.7 の利用規約をご確認ください。
