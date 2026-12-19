# 既存の Zabbix にニルヴァーナ(サイバービュー)を足す

Zabbix でトラフィックやログを見ている環境に、ニルヴァーナ単体版(`cyber-view-standalone/`)を足して、
同じデータを `/cyber-view` の画面で見る。ニルヴァーナは Zabbix の API を読むだけで、Zabbix の設定は変えない。

この使い方を **Zabbix アドオンモード** と呼ぶ。対して、gNMI・SNMP をヴァルハラ(Prometheus)に貯め、syslog・TRAP・
フローを直接受ける使い方を **ネイティブモード** と呼ぶ。起動するとき(`start-nirvana-cli.bat`)に選べ、画面の
SYSTEM STATUS の板の上に `MODE ZABBIX ADD-ON` / `MODE NATIVE` と出る。

| | ネイティブモード(既定 8091) | Zabbix アドオンモード(既定 8093) |
|---|---|---|
| 値の集め方 | gNMI・SNMP → ヴァルハラ、syslog・TRAP・フローを直接受ける | 既存の Zabbix を API で読むだけ |
| リンク断に気づく経路 | SYSLOG・TRAP・POLL・STATE(数秒) | Zabbix の問題・POLL(Zabbix の取得間隔、約 1 分) |
| 機器側の設定 | gNMI・SNMP・`logging host` など | 不要(Zabbix に登録してあればよい) |
| 向いている場面 | 新しく監視を組む、すぐに気づきたい | すでに Zabbix で監視していて、画面だけ足したい |

![Zabbix だけで動かしたニルヴァーナ。CR2─CR3 を落とすと SYSLOG・POLL の 2 経路で LINK DOWN](images/nirvana-zabbix-addon-link-down.jpg)

## Zabbix から読むもの

| Zabbix | 画面 |
|---|---|
| `Interface …: Bits received / Bits sent`(「Network interfaces by SNMP」系テンプレート) | リンクの流量・使用率 |
| `Interface …: Operational status`、管理者 shutdown で自動検出が無効にしたアイテム | LINK DOWN の検知経路「POLL」 |
| 未解決の問題(problem.get) | 警報(Zabbix: …) |
| ホストの到達性 | 応答なし |
| **ログ型アイテム**(エージェントの `log[]`・`logrt[]`・`eventlog[]`、ログ型の trapper) | ログ一覧・装置の上のログ・LINK DOWN の「SYSLOG」・error 以上の警報・フラップ |
| **SNMP トラップのアイテム**(`snmptrap[...]`・`snmptrap.fallback`) | 同上 |

ログは 2 か所から読む:

- **機器のホストに付いたアイテム**(SNMP トラップ、機器に送った trapper のログ等)→ そのホストの装置のログ。
- **`log_hosts` に書いたホスト**(syslog サーバーにエージェントを入れて、ファイルを `log[]` で読んでいる等)→
  行頭の「時刻 送信元」を外し、送信元・行の中の IP・装置名で装置を決める。設定に無い装置の行は捨てる。

Zabbix は syslog を直接受けないので、ネットワーク機器の syslog は「rsyslog 等で受けてファイルに書き、
そのサーバーのエージェントが `log[]` で読む」形が多い。この形を `log_hosts` で読む。

## 手順

1. **Zabbix で API トークンを作る**(ユーザー → API トークン)。権限は対象のホストグループを読めるだけで足りる。
2. **ニルヴァーナを置いて、インストーラーで下書きを作る**

   ```bash
   cd nirvana-lab/cyber-view-standalone
   ZABBIX_TOKEN=xxxx ./install.sh --zabbix http://<Zabbix>/api_jsonrpc.php --zabbix-group Network
   ```

   - 「Interface …: Bits received」のアイテムがあるホスト(= ネットワーク機器)を装置にする。種類(cisco / nexus /
     juniper …)はテンプレート名から推定する。
   - IF の IP は Zabbix に無いので、SNMP v1/v2c のホストには ipAddrTable を問い合わせて補い、同じ /30・/31 の
     2 台をつながりとして推定する。community は ホストの SNMP インタフェース → ホストのマクロ → グローバル
     マクロ の順に引く。秘密のマクロは API で読めないので `--snmp-community` で渡す。問い合わせたくなければ
     `--no-snmp-probe`(つながりは手で書く)。SNMPv3 のホストは問い合わせない。
   - ログ型アイテムを持つ機器以外のホスト(syslog サーバー等)は `sources.zabbix.log_hosts` に入る。
   - トークンは `config.yaml` に書かれない(`${ZABBIX_TOKEN}` のまま)。チャットやリポジトリに貼らない。
3. **`config.yaml` を見直す**(つながりの過不足、装置の種類)。
4. **起動する**

   ```bash
   ZABBIX_TOKEN=xxxx .venv/bin/python server.py -c config.yaml --port 8090
   ```

   常に動かすなら `./install.sh --service`(systemd)。画面は `http://<このホスト>:8090/`。

## 設定画面(`start-nirvana.bat`)で起動している場合

設定画面は「開始」のたびに `~/.nirvana-gnmi/nirvana.yaml` を書き直すので、手で足した Zabbix の設定は消える。
代わりに `~/.nirvana-gnmi/nirvana.env`(Windows は `C:\Users\<ユーザー名>\.nirvana-gnmi\nirvana.env`)に書く:

```
ZABBIX_TOKEN=<Zabbix で作った API トークン>
# ZABBIX_URL=http://127.0.0.1:8080/api_jsonrpc.php   ← 既定(WSL の docker の Zabbix)。違う場所なら書く
```

「開始」を押し直すと `sources.zabbix` が入る。設定画面の装置名(SW1 等)は Zabbix のホスト名と違うので、
装置は**管理 IP**(Zabbix のホストの SNMP インタフェースの IP)で結び付ける。流量はヴァルハラ(Prometheus)が
優先で、Zabbix からは問題(警報)・IF の状態・ログが足される。

WSL に Zabbix を立てる例(docker compose、PostgreSQL)は、Ubuntu の版に左右されない。Ubuntu 26.04 では
Zabbix 公式の Ubuntu 24.04 用パッケージが依存(libmysqlclient21 等)で入らなかった。

### 起動するときにモードを選ぶ(`start-nirvana-cli.bat`)

`cyber-view-standalone\start-nirvana-cli.bat` をダブルクリックすると、番号でモードを聞く(Enter だけなら 3)。
中身は `start_nirvana.py`(`python3 start_nirvana.py --mode native|zabbix|both` でも可)。

```
起動するモードを選んでください:
  1. ネイティブモード(gNMI・SNMP → ヴァルハラ、syslog・フローを直接受ける)
  2. Zabbix アドオンモード(既存の Zabbix を読むだけ)
  3. 両方を並べる(8091 ネイティブ / 8093 Zabbix アドオン)
番号 [3]:
```

やること:

1. 選んだモードに要るものだけを WSL で起動する。Zabbix アドオンは WSL の Zabbix(`~/zabbix/compose.yaml` があれば
   `docker compose up -d`。docker が止まっていれば `sudo -n service docker start` を試す)。ネイティブは gnmic・
   Prometheus(・snmp_exporter・Loki・Grafana)を前回の設定のまま起動し直す(`gnmi-quickstart.sh restart`。
   パスワードは聞かない。前回 up で書いた `~/nirvana-gnmi` の設定を使う)
2. `~/.nirvana-gnmi/nirvana.yaml`(設定画面が書いたもの)から、`nirvana-native.yaml`(Zabbix を外したもの、
   `mode: native`)/ `nirvana-zabbix.yaml`(Zabbix だけ、syslog・フローの受け口も外す、`mode: zabbix`)を作る
3. `nirvana.env` の秘密を環境変数にして起動し、ブラウザで開く。SNMP の community は `nirvana.env` の
   `NIRVANA_SNMP_COMMUNITY`、無ければ WSL の `~/nirvana-gnmi/snmp-auth.yml` から取る
4. その画面で Ctrl+C を押すと止める(WSL の道具と Zabbix は動いたまま)

Zabbix アドオンモードを選んだのに `nirvana.env` に `ZABBIX_TOKEN` が無い(nirvana.yaml に Zabbix が無い)ときは、
その旨を出して起動しない。ログは `~/.nirvana-gnmi/nirvana.log`(ネイティブ)と `nirvana-zabbix.log`。設定
(見るポート等)を変えるときは、今まで通り設定画面で「開始」してから、このバッチで起動し直す。オプション:
`--no-zabbix-server` / `--no-tools` / `--no-browser`。

設定画面(版 15)でも同じことができる: 「モード」を選んで「開始」、2 回目からは「前回の設定で起動」(パスワード不要)。
ZABBIX_TOKEN は設定画面の「鍵・トークン」から保存できる。稼働状況の一覧で Zabbix・ニルヴァーナを項目ごとに起動・停止でき、
「Windows にサインインしたら自動で起動」を入れると、PC の再起動後も何もしなくてよい(`docs/nirvana-gnmi-via-gnmic.md` の版 15)。

![Zabbix アドオンモードの表示(SYSTEM STATUS の板の上の MODE)](images/nirvana-mode-badge-zabbix.png)

## 装置の IP を入れずに取り込む(設定画面 版 19)

Zabbix(または LibreNMS)に装置が登録済みなら、ニルヴァーナ側で装置を書く必要はありません。コマンドも要りません。

1. 「鍵・トークン」に `ZABBIX_TOKEN`(Zabbix が別の PC なら `ZABBIX_URL` も)を入れて「保存」。LibreNMS も使うなら `LIBRENMS_URL`・`LIBRENMS_TOKEN` も。
2. 「**取り込める装置を確かめる**」を押すと、取り込む装置(名前・管理 IP・種類・IF の数・IP のある IF の数)とリンクを表示します。起動はしません。
3. モードで「アドオン」を選び、**装置の IP は空のまま**「開始」。表示した内容で 8093 が起動します。

何をもとに作るか:

| 項目 | Zabbix | LibreNMS |
|---|---|---|
| 装置 | 「Interface …: Bits received」のアイテムがあるホスト(サーバー等は除く)。種類はテンプレート名から | 有効な装置。種類は os(iosxe・nxos・junos 等)と機種名から |
| IF | 「Interface …」のアイテム名 | ポート(ifName) |
| IF の IP | SNMP で装置の ipAddrTable を読む(community は Zabbix のホストの設定・マクロ、または「ログイン情報」の community) | `resources/ip/addresses` |
| リンク | 同じ /30・/31 の IP が向かい合う 2 台(同じ IP どうしは重複として外す) | 同じく /30・/31 と、LLDP/CDP(`resources/links`) |

両方に同じ装置があれば、管理 IP(無ければホスト名)で 1 台にまとめ、IF と IP を足し合わせます。「開始」のたびに作り直すので、Zabbix・LibreNMS に装置を足したら「開始」を押し直せば反映されます。装置の IP を入れた場合は、これまでどおり入れた IP の装置だけを見ます。

![取り込める装置を確かめる](images/nirvana-setup-addon-preview.png)

本物の Zabbix 7.0 + LibreNMS 26.11.0(両方にエミュレータの CR1/CR2 を登録)で確認(2026-12-05): 「取り込める装置を確かめる」→ 装置 2 台・リンク 1 本(CR1 Gi0/0/0 ⇄ CR2 Gi0/0/0)。IP を空のまま「開始」→ 8093 が `addons: [zabbix, librenms]` で起動し、そのリンクに Zabbix の流量(約 4.4〜4.8 Mbps)が出た。途中で見つけて直したこと: エミュレータの初期設定では両方の Gi0/0/1 が同じ 10.0.0.1 で、/30 の推定が存在しないリンクを作っていた(同じ IP どうしは外すようにした。実際のネットワークでも重複 IP をリンクと見なさない)。

## Zabbix から取り込んでいるもの・まだのもの(一覧)

紹介資料 `docs/slides/nirvana-introduction-v2.pptx` の 19 枚目に一覧をまとめた。取り込みを足したら、そのページの上の表に
行を足し、下の「まだのもの」から消していく。

| 取り込んでいる | 使う API | 見え方 |
|---|---|---|
| IF の流量 | item.get(Bits received / sent) | リンクの太さ・粒・使用率 |
| IF の状態・shutdown した IF | item.get(Operational status、自動検出で無効化された IF は down) | LINK DOWN(POLL) |
| IF の速度 | item.get(Interface …: Speed) | 使用率の分母(両端の小さい方。設定に speed を書いたらそちらが優先) |
| CPU・メモリ | item.get(`#1: CPU utilization`・`…: Memory utilization`、複数なら一番高いもの) | 装置の詳細の CPU / MEM、ROUTER LINKS の CPU(SNMP の直接取得が無いとき) |
| ホストの到達性 | host.get(SNMP の available) | NO RESPONSE |
| 未解決の問題と解決 | problem.get(致命的・重度→high、軽度→medium、警告→warning。情報・未分類は出さない) | 出たら「警」、消えたら「情」INFO RESOLVED。ネットワーク観点は解決するまで数える |
| 問題の判断(Zabbix + AI 判断) | 上の問題をまとめる | 同じ原因のまとまり・根本・優先度(P1/P2/P3/解決済み)・根拠・時系列 |
| 判断の書き戻し(任意) | event.acknowledge(action 4 = コメント) | 根本の問題に `[Nirvana] P2 …` のコメント |
| ログ型アイテム・SNMP トラップのアイテム | item.get + history.get | syslog 観点・ログのプレート・AI ログ解析 |
| ホスト・IF・つながり | host.get・item.get(+ SNMP で IF の IP) | インストーラーの下書き、管理 IP での結び付け |

まだのもの: 履歴(再生・予測はヴァルハラだけ。Zabbix の history / trends は使っていない)、温度・ファン・電源のアイテム、
マップ・サービス(SLA)・メンテナンス期間、問題の確認(ACK)の状態の表示。

## Zabbix + AI 判断(問題をまとめ、根本と優先度を付ける)

Zabbix を使う人が毎日見ている「問題」の一覧に、判断を足す。まとめ方と優先度はルールで決め(毎回同じ結果になる)、
AI は説明を足すだけにした(`cvs/zabbix_judge.py`)。

1. **まとめる**: 同じ装置、またはリンクでつながった装置で、2 分以内に続けて出た問題を 1 つのまとまりにする
2. **根本を選ぶ**: 装置に届かない > 再起動 > 温度・電源 > リンク断 > CPU > メモリ > 速度 > エラー > その他。
   同じ種類が複数の装置で出たら「同じ『再起動』が CR1 でも 1 件」と書き、片方をもう片方の症状とは言わない
3. **優先度**: P1(重度以上か装置に届かない、未解決)/ P2(軽度以上、未解決)/ P3 / 解決済み
4. **根拠**: まとめに使った問題を、時刻・重大度・eventid ごとそのまま並べる
5. **説明**: AI(Claude・OpenAI 互換・Ollama)があれば、まとまりを `%ZABBIX-…-PROBLEM` / `RESOLVED` の行にして AI ログ解析に渡す。
   無ければ「未解決のまとまり 2 件。先に見るのは P2 の CR2『リンク断』…」のように、まとめた結果をそのまま説明にする
6. **書き戻し(任意、既定は無効)**: 設定に `sources.zabbix.write_back: true` を書き、画面で「Zabbix にコメントを書く」を
   押したときだけ、未解決のまとまりの根本の問題に `event.acknowledge`(action 4)でコメントを付ける。トークンの
   ユーザーに、その問題への書き込み(確認)の権限が要る(無ければ画面に理由を出す)

画面: **AI** ボタンのパネルの上に「Zabbix の問題の判断」(Zabbix を読んでいるときだけ出る)。API は
`GET /api/zabbix/judge?minutes=` と `POST /api/zabbix/judge {minutes, use_ai, write_back, incident}`。

![Zabbix の問題の判断(本物の Zabbix 7.0)](images/nirvana-zabbix-ai-judge.png)

### 本物の Zabbix 7.0 での確認(2026-11-29)

この作業環境で、Zabbix 7.0.32(docker、`mirror.gcr.io`)にエミュレータの Cisco 2 台(CR1─CR2)を
`Cisco IOS by SNMP` で登録し、Zabbix アドオンモードのニルヴァーナ(`write_back: true`)で確かめた。

- 実際のアイテム名: `#1: CPU utilization`(CR1 12%・CR2 2%)、`Interface Gi0/0/0(WAN to CR2 (osaka)): Speed`(1000000000)。
  説明に括弧が入れ子でも IF 名は取れた。エミュレータはメモリの MIB を持たないので Memory utilization は出なかった
  (実機の 3650 では出る見込み、未確認)
- 起動直後、Zabbix は 2 台とも「has been restarted (uptime < 10m)」(警告)を出した → **P3 再起動**(2 台で同じ再起動、と表示)
- 05:13:14 に CR2 Gi0/0/0 を shutdown → 05:13:52 に Zabbix の問題「Interface Gi0/0/0(WAN to CR1 (tokyo)): Link down」(軽度)
  → **P2 リンク断** として、再起動とは別のまとまりで一番上に出た
- 「Zabbix にコメントを書く」→ Zabbix の問題 62 と 24 にコメントが付いた(`problem.get` の `acknowledges` で確認):
  `[Nirvana] P2 CR2: リンク断(Cisco IOS: Interface Gi0/0/0(WAN to CR1 (tokyo)): Link down)。関連 1 件(eventid 62)…`
- 05:15:37 に no shutdown → 05:16:52 に問題が消え、「情」INFO RESOLVED と、まとまりが「解決済み(181 秒)」に変わった。
  SYSTEM STATUS のネットワーク観点も、残りの問題(再起動 2 件)だけを数えた
- 設定画面の「Zabbix につながるか試す」: `つながりました: Zabbix 7.0.32・見えるホスト 3 台(CR2, Zabbix server, CR1)…`。
  違うトークンでは「ZABBIX_TOKEN が違うか期限切れです」と出る

確認中に直したこと:

- 最初はまとめる時間を 5 分にしていたため、05:10 の「再起動」と 05:13 の「リンク断」(手で shutdown したもの)が
  1 つのまとまりになり、リンク断が再起動の症状と書かれた → 2 分にした
- 2 台が同じ「再起動」を出したとき、片方をもう片方の症状と書いていた → 同じ種類は「同じ○○が N 件」と書く
- AI が無いとき、ログ用のルールの「問題は見つかりませんでした」が説明になり、Zabbix へのコメントにも入った →
  まとめた結果を説明にする
- 解決した時刻は、ニルヴァーナが問題の消えたことに気づいた時刻(Zabbix の取得間隔ぶん遅れることがある)

## 本物の Zabbix 7.0 での確認(2026-11-26)

構成(すべてこのサンドボックス内):

- Zabbix 7.0.32(server・web・PostgreSQL 16・agent2、docker、host network。Docker Hub が 429 で断ったので
  `mirror.gcr.io` から取得)
- 監視対象: エミュレータの Cisco 3 台 CR1─CR2─CR3(`iac/cisco-traffic-monitoring/lab/provision_cisco_lab.sh` +
  CR3)。Zabbix に「既存の環境」として API で登録: テンプレート `Cisco IOS by SNMP`、community はホストのマクロ
  `{$SNMP_COMMUNITY}`、ホストグループ Network
- syslog: ルータ → `logging host 127.0.0.1 transport udp port 5514` → 小さな受信口(rsyslog の代わり)が
  `/var/log/netlab/network.log` に「時刻 送信元 本文」で書く → ホスト `syslog-srv` のエージェント2 が
  `log[/var/log/netlab/network.log]`(アクティブ、5 秒)で読む
- CR2 には機器のホストのログ型アイテム(trapper `netlab.log`)も作り、zabbix_sender と同じ通信で 1 行送った

インストーラー(Zabbix だけ、トークンは環境変数):

```
Zabbix     : http://127.0.0.1:8080/api_jsonrpc.php (ネットワーク機器 3 台)
装置       : 3 台 CR1(zabbix), CR2(zabbix), CR3(zabbix)
注: Zabbix: IF の流量アイテム(Interface …: Bits received)が無いホスト 2 台は装置に入れていません
注: Zabbix: ログのアイテムがあるホスト syslog-srv を sources.zabbix.log_hosts に入れました(行の中の IP・装置名で装置を決める)
書きました: zbx-config.yaml(装置 3 台・つながり 2 本・取り込み口 zabbix)
```

作られた `config.yaml` には、IF の IP(SNMP で補ったもの、/30 と /24)と、つながり
`cr1 Gi0/0/0 ─ cr2 Gi0/0/0`・`cr2 Gi0/0/2 ─ cr3 Gi0/0/0`、`log_hosts: [syslog-srv]` が入った
(手で書いたものは無い)。

起動して ping を流した状態:

```
CR1 Gi0/0/0 CR2 Gi0/0/0 720024 560024 ok zabbix
{'metrics': 'zabbix', 'logs': 'zabbix'}
```

CR2 の Gi0/0/2(CR3 向け)を shutdown(13:35:15):

```
13:35:26  CR2 Gi0/0/2 CR3 Gi0/0/0 down  evidence SYSLOG=down POLL=up     ← Zabbix のエージェントが読んだ syslog
13:35:55  CR2 Gi0/0/2 CR3 Gi0/0/0 down  evidence SYSLOG=down POLL=down   ← Zabbix の Operational status
警報: link_down          CR2 Gi0/0/2 ⇄ CR3 Gi0/0/0 が down (検知: SYSLOG)
      syslog_error       %LINK-3-UPDOWN: Interface GigabitEthernet0/0/2, changed state to down
      zabbix_problem     Cisco IOS: Interface Gi0/0/2(WAN to CR3): Link down
ログ: CR2 %OSPF-5-ADJCHG: … from FULL to DOWN …   ← CR2 のホストのログ型アイテム(trapper)
```

no shutdown(13:36:21)→ 13:37:53 に up(SYSLOG は即時、POLL は Zabbix の次の SNMP 取得まで)。

### 確認中に直したこと

- syslog サーバーがファイルに書いた行は、先頭に「時刻 送信元」が付き、中継が重なると二重になる
  (`Nov 26 13:32:36 127.0.0.1 Nov 26 13:32:36 CR3 %LINK-3-UPDOWN: …`)。この頭を外してから取り込み、
  外した送信元も装置の特定に使うようにした。
- このラボでは syslog の送信元が 127.0.0.1(lo 上で送るため)になるので、装置は行の中の装置名(CR3)で決まる。
  実機では送信元 IP で決まる。

## 検証用の Zabbix をボタンで立てる(操作パネル 版 27、2026-12-12)

Zabbix を持っていない人が Zabbix アドオンモードを試せるように、検証用の Zabbix 7.0 を docker で立てる構成を
`iac/zabbix-lab/`(`docker-compose.yml` と `up.sh`)に入れた。操作パネルの「つなぎ先」タブの Zabbix のまとまりから、
LibreNMS の検証用と同じ仕組みで立てられる(手順は操作マニュアル 6 章)。手で動かすときは
`cd iac/zabbix-lab && ./up.sh [装置の IP ...]`(止める `./up.sh down`、消す `./up.sh destroy`)。

| 段階 | すること |
|---|---|
| 1〜2 | PostgreSQL 16 / zabbix-server-pgsql / zabbix-web-nginx-pgsql(7.0 LTS)を host network で起動。画面と API は 8080、DB は 127.0.0.1:5433 |
| 3 | `apiinfo.version` が返るまで待つ(初回は DB の作成で 2〜4 分) |
| 4 | Admin のパスワードを既定の `zabbix` から変える(`.admin_password`)。読み取り専用の利用者 `nirvana-ro`(グループ Network を読むだけ、User role)とトークン(`.nirvana_token`、表示しない) |
| 5 | 装置を「Cisco IOS by SNMP」で登録し、IF の発見(LLD)と SNMP の取得をすぐ実行(`task.create` type 6)。sysName が取れたらホスト名を変える |

- 自分で入れた Zabbix が 8080 で動いていて、検証用を作った形跡(`~/nirvana-zabbix/.nirvana_token`)が無いときは立てない。
  検証用を重ねると、その Zabbix に既定のパスワードでログインして Admin のパスワードを変えてしまうおそれがあるため。
- 稼働状況タブの「Zabbix(WSL の docker)」の行と、アドオンモードの起動時の Zabbix の起動は、`~/zabbix` が無ければ `~/nirvana-zabbix` を使う。
- Docker Hub の取得回数の上限に当たるときは `ZBX_REGISTRY=mirror.gcr.io ./up.sh`(Google の Docker Hub ミラー)。

### サンドボックスでの確認(2026-12-12)

エミュレータ(8001 番)の CR1 / CR2 を相手に、操作パネル(版 27)をブラウザ(Playwright)で操作した。

| 操作 | 結果 |
|---|---|
| 別の Zabbix が 8080 で動いている状態で「検証用の Zabbix を立てる」 | 「この PC のポート 8080 で Zabbix がすでに動いています(検証用ではないもの)」と出て、何も変えずに止まった |
| それを止めて、もう一度押す | 約 4 分で完了。Zabbix 7.0.32、ホスト名は sysName の CR1 / CR2 に変わった。nirvana.env に ZABBIX_URL / ZABBIX_TOKEN が入った |
| 「Zabbix につながるか試す」 | 「見えるホスト 2 台(CR1, CR2)・IF の流量のアイテム 4 個」(読み取り専用のトークンなので Zabbix server 自身は見えない) |
| 「取り込める装置を確かめる」 | CR1 / CR2 と、cr1 Gi0/0/0 ⇄ cr2 Gi0/0/0 のリンク 1 本 |
| 稼働状況タブの Zabbix の行で停止 → 起動 | `~/nirvana-zabbix` のコンテナが止まり、起動で 8080 が戻った |
| 「検証用の Zabbix を消す」 | コンテナとボリュームが消え、nirvana.env の ZABBIX_URL / ZABBIX_TOKEN も外れた |

確かめる中で直したこと: 1 台目の登録(`host.create`)は、Zabbix がテンプレートを展開するので 60 秒を超えることがあり、
待ち時間の上限を 600 秒にした。登録済みかどうかは、テンプレートの中の `{#IP}` などではなく、実際のホストの IP で判定する。

## 気をつけること

- 流量・POLL の速さは Zabbix の取得間隔(Cisco テンプレートは 1 分)で決まる。syslog(log[])は数秒で届く。
- 落ちたリンクの流量は、Zabbix の最後の値が残って見えることがある(リンクは LINK DOWN として表示される)。
- 管理者が shutdown した IF は、Zabbix のテンプレートが次の自動検出で無効にする。復旧後も次の自動検出
  (既定 1 時間)まで無効のままなので、早く戻したいときは Zabbix で検出ルールを「今すぐ実行」する。
- ログのアイテムの一覧は 5 分ごとに引き直す(新しく作ったアイテムが画面に出るまで最大 5 分)。
- Prometheus と併用すると、流量は Prometheus が優先される。ログは Loki・syslog の直接受信と併用できる。

テスト: `tests/test_nirvana_zabbix_addon.py`(偽の Zabbix API。ログの 3 経路・log_hosts の行頭外し・不要な
テキスト型を読まないこと・logs: false・インストーラーの装置/IF の IP/つながり/community の引き方/グループ/
SNMPv3/秘密のマクロ/トークン無し)。

## 実機 3650 での確認(2026-11-28)

自宅の Catalyst 3650(16.12)を、WSL の docker で立てた Zabbix 7.0.32 に登録し、設定画面(版 14)から起動した
ニルヴァーナと並べて確かめた。紹介資料 `docs/slides/nirvana-introduction-v2.pptx` の 18 枚目。

![Zabbix だけを読むニルヴァーナ(8093)](images/nirvana-real-3650-zabbix-8093.jpg)

![Zabbix の Latest data(Gi1/0/23)](images/nirvana-real-3650-zabbix-latest-data.jpg)

手順と結果:

1. Zabbix: `~/zabbix/compose.yaml`(server・web・PostgreSQL 16)を `docker compose up -d`。WSL は Ubuntu 26.04 で、
   Zabbix 公式の Ubuntu 24.04 用 deb は依存(`libmysqlclient21` 等)で入らなかった。
2. 3650 を登録: テンプレート `Cisco IOS by SNMP`(テンプレートグループは `Templates/Network devices`)、SNMP v2、
   community はホストのマクロ `{$SNMP_COMMUNITY}`(Macro 欄は灰色の見本 `{$MACRO}` のままだと
   `cannot be empty` で保存できない)。
3. 最初は SNMP が赤(`cannot retrieve OID ... timed out`)。3650 が止まっていたため。起動後は緑になり、
   アイテムが 23 → 360 に増えた(IF の自動検出)。検出ルールは Dependent item なので、すぐ動かす
   「Execute now」は元の「SNMP walk ...」のアイテムで押す。
4. Latest data で Gi1/0/23 が `Bits received 216 bps / sent 224 bps / up (1) / 1 Gbps / fullDuplex`。
5. ニルヴァーナ: `nirvana.env` に `ZABBIX_TOKEN=` を書いて設定画面で「開始」→ `nirvana.yaml` に `sources.zabbix` が入り、
   `/api/health` の errors に zabbix は出ない。設定画面の装置名(SW1)と Zabbix のホスト名(C3650)は違うが、
   管理 IP で結び付いた。
6. Zabbix だけを読む 2 つ目のニルヴァーナを 8093 で起動(`nirvana.yaml` から sources を zabbix だけにした
   `nirvana-zabbix.yaml`)。SYSTEM STATUS は「トラフィック 取得元 zabbix」、下の札は「数値 ZABBIX / ログ ZABBIX」。

確認中に直したこと:

- SYSTEM STATUS の下のデータ元の表示が小さく読みにくかった → 「数値 / ログ」の札にし、白い太字 14px、枠の色を
  取得元ごとに(ヴァルハラ系 水色・Zabbix 赤・syslog/Loki 緑・MRTG/Cacti 橙)。
- 単体版のログに `GET /api/traffic/loops`・`/api/traffic/redirects`・`/api/response` の 404 が 2〜3 秒ごとに出ていた。
  ラボ版にしか無い窓口を画面が問い合わせ続けていたため(動作には影響なし)。FastAPI の既定の 404(`Not Found`)を
  返した窓口は覚えて二度と問い合わせないようにした。15 秒開いて、各窓口の 404 は最初の 1 回だけになった。

### Gi1/0/24 を shutdown したとき(2026-11-28 23:18 ごろ)

同じ shutdown を、8091(ネイティブ + Zabbix: ヴァルハラ + syslog を直接受信 + Zabbix)と 8093(Zabbix アドオンモード)で見た。

![8091: syslog が異常、Zabbix の問題で注意](images/nirvana-real-3650-shutdown-8091.jpg)

![8093: Zabbix の問題で注意、syslog は 0 件](images/nirvana-real-3650-shutdown-8093.jpg)

![8093 の NETWORK(192.168.0.0/16): 未確認の警報 2 件で EMERGENCY の帯と火の粉](images/nirvana-real-3650-shutdown-8093-emergency.jpg)

8093 の NETWORK 画面では、Zabbix の問題 2 件(未確認の「警」)で、右上と左下の角から斜めの EMERGENCY の帯と
火の粉が出た(FX の演出。件数に応じて増え、下の「警 × 2 ・ ACK」を押すと消える)。

| | 8091 | 8093 |
|---|---|---|
| syslog 観点 | 異常(`SW1: %LINK-3-UPDOWN: Interface G…`、error 以上 1 件) | 正常・0 件(受け口が無く、Zabbix のホストにもログのアイテムが無い) |
| ネットワーク観点 | 注意(Zabbix の問題 2 件「SW1 Cisco IOS: Interface Gi1/…」) | 注意(同じ Zabbix の問題 2 件) |
| データ元の札 | 数値 VALHALLA / ログ SYSLOG+ZABBIX | 数値 ZABBIX / ログ ZABBIX |
| 総合 | 異常 | 注意 |

- どちらも気づけた。8091 は syslog と Zabbix の 2 経路、8093 は Zabbix の問題だけ。
- 8091 では、異常のあいだに AI ログ解析(ollama・qwen2.5:7b)も動かせた。
- 「見るポート」が Gi1/0/1 だけ(`Links:[1]`)だったため、リンクのプレートは NORMAL のままで、ネットワーク観点は
  「異常(リンク断)」ではなく「注意(Zabbix の問題)」になった。プレートの LINK DOWN と経路の札(SYSLOG / POLL)まで
  比べるには、見るポートに Gi1/0/23・Gi1/0/24 を足す。
- 気づくまでの秒数はまだ測っていない。時刻は次で取れる(8093 の Zabbix の問題は Zabbix 側の発生時刻)。

```powershell
(Invoke-RestMethod http://localhost:8093/api/traffic/alerts).alerts | Select-Object @{n='時刻';e={[DateTimeOffset]::FromUnixTimeSeconds([long]$_.t).LocalDateTime}},name,detail
$s=[DateTimeOffset]::Now.AddHours(-1).ToUnixTimeSeconds(); (Invoke-RestMethod "http://localhost:8091/api/traffic/logs?since=$s&limit=50").logs | Select-Object @{n='時刻';e={[DateTimeOffset]::FromUnixTimeSeconds([long]$_.t).LocalDateTime}},msg
```

確認中の注意: 8091 は設定画面のウィンドウから起動しているので、そのウィンドウを閉じると一緒に止まる
(ログはエラー無しで途切れる)。試験中は閉じずに置いておく。
