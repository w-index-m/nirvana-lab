---
name: live-verify
description: このリポジトリのネットワーク機器エミュレータを本当に起動して、新しい機能や直したバグを本物のツール(curl・snmpwalk・nmap・paramiko・gnmic など)で確かめる手順。機能を足した・直したあと、ドキュメントを書く前、「実際に動くか試して」「ライブで確認して」「ラボで検証して」と言われたときは必ずこのスキルを使う。コードを読んだだけで「動くはず」と書かない。
---

# ライブ検証

このリポジトリでは、テストが通っても本物のツールで当てると別のバグが見つかることが何度もありました(重複した経路、機種ごとの癖、ログが外に送られていない等)。docs/ の記録も「実際に打ったコマンドと出力」で書く決まりです。

## 1. 起動

```bash
rm -f saved_config.json   # 前回の装置を持ち込まない(gitignore 対象の実行時ファイル)
NETLAB_AUTH_DISABLE=1 nohup python3.11 -m uvicorn app:app --host 0.0.0.0 --port 8000 > <scratchpad>/emu.log 2>&1 &
```

`curl -sf localhost:8000/api/health` が返るまで待つ(待つときは until ループか Monitor を使う)。本物のプロトコルの口(SSH 22・SNMP 161・OSPF など)は root でないと開けない。

## 2. API の形(間違えやすい)

- 装置を作る: `POST /api/device` に `{"id": ..., "type": ..., "hostname": ...}`。`device_id`/`device_type` で送ると黙って無視され、最初の CLI で既定の cisco 型が作られる。
- つなぐ: `POST /api/link` に `{"a", "b", "iface_a", "iface_b"}`。
- コマンド: `POST /api/cli` に `{"device_id": ..., "command": ...}`。出力は `output`。

出力が「既定の機種っぽい」ときは、機能が壊れていると決める前に送ったキーを確かめる。

## 3. 確かめ方

- 画面の値や API の値だけでなく、本物のクライアントで当てる(snmpwalk/snmpget、nmap、paramiko での SSH、gnmic、curl)。足りない道具は `apt-get install -y` で入れてよい。
- 成功だけでなく、失敗する条件(違うパスワード、つながっていない、設定が無い)も試し、うその成功を出していないことを見る。
- 送信元を変えたいときは `ip addr add <IP>/32 dev lo` で足し、終わったら `ip addr del` で外す。
- gRPC など平文の通信で 203.0.113.0/24 を使うとプロキシ経由になって失敗する(no_proxy に入っていない)。10.x の IP を使う。

## 4. 後片付けと記録

- 止める: `pkill -f "uvicorn app:app"`。足した lo の IP も外す。全体テストと同時に動かさない(ポートの取り合い)。
- docs/ の該当ファイルに、打ったコマンドと出力の抜粋・見つけたバグ・確かめていないことを書く。画面はスクリーンショット(Playwright、`/opt/pw-browsers/chromium`)を docs/images/ に置く。
- CLAUDE.md の末尾の「追加(vNN)」に、何を足して何を直したかを1段落で追記する。
