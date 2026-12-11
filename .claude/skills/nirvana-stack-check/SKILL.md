---
name: nirvana-stack-check
description: iac/nirvana-monitoring(ヴァルハラ=Prometheus・snmp_exporter・blackbox_exporter・Loki・ニルヴァーナ単体版の docker compose)をこのサンドボックスで本当に起動し、deploy.sh check で確かめる手順。監視スタック・ヴァルハラ・単体版ニルヴァーナ(cyber-view-standalone)・snmp.yml・警報のルールを変えたとき、「スタックで確かめて」「deploy.sh を流して」と言われたときは必ずこのスキルを使う。
---

# 監視スタックの確認(iac/nirvana-monitoring)

## 1. docker を動かす

systemd が無いので、デーモンは手で起動する:

```bash
nohup dockerd > <scratchpad>/dockerd.log 2>&1 &
```

`docker info` が返るまで待つ。イメージは Docker Hub が 429 を返すことがあるので、`mirror.gcr.io/<イメージ>` から取って元の名前に付け直す:

```bash
docker pull -q mirror.gcr.io/prom/prometheus:v2.54.1 && docker tag mirror.gcr.io/prom/prometheus:v2.54.1 prom/prometheus:v2.54.1
```

(compose が使う blackbox-exporter・snmp-exporter・loki・python も同じ)

ニルヴァーナのイメージのビルドで pip がプロキシの証明書で失敗する場合は、`/root/.ccr/ca-bundle.crt` を `cyber-view-standalone/extra-ca/` にコピーする。この証明書はコミットしない(.gitignore 対象)。

## 2. 起動と確認

1. エミュレータを先に起動する(live-verify スキルの「起動」と同じ。`NETLAB_AUTH_DISABLE=1`、root)。
2. `cd iac/nirvana-monitoring && ./deploy.sh up` — ラボの装置を作り、全コンテナを起動して、ready を待つ。
3. `./deploy.sh check` — SNMP・ACL・フロー・BGP の断と復旧・TRAP/SYSLOG/POLL・Loki・能動監視(ping/DNS/TLS/HTTP)を実際に試す。全部 OK を期待する。
4. 単体版のコード(`cyber-view-standalone/cvs/`)を変えたら、イメージに入っているので作り直す: `docker compose up -d --build nirvana`。
5. 値を直接見るときはヴァルハラ(`http://127.0.0.1:9091/api/v1/query`)とニルヴァーナ(`http://127.0.0.1:8090/api/traffic/health`・`/api/traffic/alerts`・`/api/active`)を使う。

NG が出たら、その項目を実際の値で確かめてから直す。待ち時間が足りないだけのこともある(例: BGP は張り直しに数十秒かかる)。

## 3. 後片付け

```bash
./deploy.sh down            # コンテナを止め、ラボ用の DNS/HTTP サーバーも止める
pkill -f "uvicorn app:app"  # エミュレータ
```

全体テストを流す前に必ず止める(ポートの取り合いで偽の失敗が出る)。結果は docs/ の該当ファイル(例: `docs/valhalla-active-monitoring.md`)に check の出力ごと残す。
