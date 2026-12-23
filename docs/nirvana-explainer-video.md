# ニルヴァーナの解説動画(動いている画面を背景に)

[![ニルヴァーナの解説動画](images/nirvana-explainer-poster.jpg)](videos/nirvana-explainer.mp4)

動画(約 2 分 35 秒・字幕つき・ナレーションと BGM つき): [videos/nirvana-explainer.mp4](videos/nirvana-explainer.mp4)

ナレーション: VOICEVOX:No.7(アナウンス)

**English version** (2 min 40 s, English captions and narration): [videos/nirvana-explainer-en.mp4](videos/nirvana-explainer-en.mp4)

エミュレータで本当に動かしている `/cyber-view` を録画し、その上に字幕を重ねました。映っている障害・ループ・遮断は、
録画中に本物の CLI(`shutdown`・`storm-control` など)を装置に入れて起こしたものです。作り物のアニメーションではありません。

## 流れ

| # | 場面 | 映っているもの |
|---|---|---|
| — | タイトル | 起動演出の上に「NIRVANA ネットワークの『いま』を 3D で見る監視画面」 |
| 01 | NETWORK | IP アドレス空間のパネル、装置の柱、三角形の粒 |
| 02 | ROUTER LINKS | 4 台のルータ(OSPF)のリンクごとの流量・使用率 |
| 03 | LINK DOWN | R3 ⇄ R4 を `shutdown` → LINK DOWN と気づいた経路のチップ(STATE / SYSLOG …)、「警」 |
| 04 | OSPF | 隣接(FULL / DOWN)と宛先までの最短経路ツリー。R2 経由に迂回 |
| 05 | RECOVERY | `no shutdown` → 「情」LINK UP |
| 06 | FLAP | R1 ⇄ R2 を 3 回 up / down → 「注」(if_flap) |
| 07 | L2 LOOP | STP の無い Catalyst 3 台を一列に → 輪を閉じる → 「L2 LOOP 発生中」、輪が赤く脈打ち、流量 1.8 Gbps・使用率 91%、RESPONSE の遮断候補 |
| 08 | MAC FLAP | `%SW_MATM-4-MACFLAP_NOTIF` のログ「注」、CPU 99% の「注」 |
| 09 | STOP | ACC-SW3 Gi1/0/2 に `storm-control broadcast level 5` + `storm-control action shutdown` → ERR-DISABLED、「LOOP CLEARED … を storm-control で遮断」 |
| — | 締め | 「気づく・場所がわかる・戻ったことまで分かる」、ラボ版と単体版 |

## 作り方(撮り直すとき)

撮影スクリプトは `tools/video/nirvana_explainer.js`(Playwright)。字幕は画面に重ねた HTML なので、文言はスクリプトの `cap(...)` を直すだけです。

1. エミュレータを起動(`saved_config.json` は消しておく。前回の装置が画面に混ざるため): `NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --port 8000`
2. `node tools/video/nirvana_explainer.js <出力フォルダ>` → `*.webm` と `marks.txt`(字幕を出した時刻)
3. BGM を作る: `python tools/video/make_bgm.py bgm.wav 155.5`(numpy だけで合成するオリジナルの曲。100 BPM・A マイナーで、リンク断とループの場面は緊張感のある和音・速い刻み・歪んだベース、復旧と解消は明るいチャイム)
4. ナレーションを作って BGM と重ねる: VOICEVOX ENGINE を起動し(`docker run -d --network host voicevox/voicevox_engine:cpu-latest`、Docker Hub が混んでいれば `mirror.gcr.io/voicevox/voicevox_engine:cpu-latest`)、
   `python tools/video/make_narration.py bgm.wav mix.wav`。台本は `SCRIPT`(読み始める秒・文・その場面で使える秒)。場面に収まらなければ少し速く読ませる。読み上げの間は BGM を約 -9 dB に下げる
5. 動画と音声をまとめ、クレジットを右下に入れる:
   `ffmpeg -i <webm> -i mix.wav -vf "fps=20,drawtext=fontfile=/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf:text='VOICEVOX\:No.7':fontsize=15:fontcolor=white@0.75:x=w-tw-14:y=h-th-10:box=1:boxcolor=black@0.35:boxborderw=4" -c:v libx264 -preset slower -crf 30 -pix_fmt yuv420p -c:a aac -b:a 128k -shortest -movflags +faststart nirvana-explainer.mp4`(約 18 MB)

- デモの自動シナリオ(`/api/demo/start`)は 4 台のラボを組むのにだけ使い、組めたら止めます。デモの障害は ping の合間にしか進まず起きる時刻がぶれ、字幕とずれたためです。通信・障害・復旧・フラップはスクリプトが CLI で入れます。
- ROUTER LINKS の更新は 10 秒ごとにしています(既定の 1 分だとループの流量が出るまで遅い)。
- ループの場面の前にデモのルータを消して画面を開き直します(消しても画面の装置一覧の更新が遅く、輪が隠れるため)。

## 英語版の作り方

同じ撮影スクリプトを `en` で流し、字幕の時刻(`marks.txt`)に BGM とナレーションを合わせます。

1. `node tools/video/nirvana_explainer.js <出力フォルダ> en`
2. `python tools/video/make_bgm.py bgm-en.wav <動画の秒数> <marks.txt>`
3. `pip install kokoro-onnx` と、[kokoro-onnx の Releases](https://github.com/thewh1teagle/kokoro-onnx/releases) の `kokoro-v1.0.onnx`・`voices-v1.0.bin`(Apache 2.0)を用意し、
   `python tools/video/make_narration.py bgm-en.wav mix-en.wav --lang en --marks <marks.txt> --kokoro-dir <フォルダ>`(声は `af_heart`、アメリカ英語)
4. ffmpeg で動画とまとめる(上の 5 と同じ。表記は「AI voice: Kokoro」)。最後に `loudnorm=I=-16:TP=-1.5` で音量をそろえる

台本は製品紹介でよく使う型(困りごと → 製品の一言 → 実演 → 試し方の案内)です。画面そのものの日本語(状態ボードなど)は残ります。

## 聞き取りやすさの確かめ方

人の耳の代わりに、BGM を重ねた後の音声を Whisper small(sherpa-onnx、モデルは GitHub Releases)で文字に起こし、台本と比べました。
英語・日本語とも 12 文が台本どおりに読み取れました。違いは、英語の Zabbix の綴り(Xabix)、日本語の一文字だけの「情」(「上」)と「3 と」(「さんと」)、「赤く」(「革」)など、同じ音か近い音の語だけです。
抑揚の自然さや好みは、この方法では分かりません。

## 撮影中に見つけて直したこと

**消した装置の err-disable が残り、同じ ID で作り直すと storm-control でループが止まらない**(`engine/l2_loop.py`)。
`DELETE /api/device/<id>` は各エンジンから装置を消していましたが、L2 ループの記録(err-disable のポート・LBD・発生中のループ)は残っていました。
同じ ID でスイッチを作り直して輪にすると、ポートは実際には動いているのに「err-disable 済み」とみなされ、`storm-control action shutdown` を入れても遮断されず、ループが「発生中」のまま続きました。
`LoopEngine.forget_device()` を足し、装置の削除で呼ぶようにしました。テストは `tests/test_l2_loop.py` の `test_deleted_device_does_not_leave_err_disable_behind`(直す前のコードでは落ちることを確認)。

## 気をつけること

- 画面の BGM・効果音・読み上げ(声ボタン)はブラウザの Web Audio / 音声合成で、録画には入りません。動画の音は後から重ねた BGM とナレーションです。
- ナレーションは VOICEVOX の No.7(アナウンス)。VOICEVOX の音声を使うときはクレジット(「VOICEVOX:No.7」)が要るので、動画の右下とこの文書に入れています。配布や公開の前に、VOICEVOX と No.7 の利用規約をご確認ください。
- 台本は、読み間違えやすい語をカタカナで書いています(オーエスピーエフ、エルツーループ、マックフラップなど)。VOICEVOX が付けた読み仮名で、「情」が「じょう」と読まれることなども確かめました。
- WORLD(地球儀)は外しました。この環境では外部のデータが取れず、見本データも画面に出なかったためです。
