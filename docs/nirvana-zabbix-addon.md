# 既存の Zabbix にニルヴァーナ(サイバービュー)を足す

Zabbix でトラフィックやログを見ている環境に、ニルヴァーナ単体版(`cyber-view-standalone/`)を足して、
同じデータを `/cyber-view` の画面で見る。ニルヴァーナは Zabbix の API を読むだけで、Zabbix の設定は変えない。

この使い方を **Zabbix アドオンモード** と呼ぶ。対して、gNMI・SNMP をヴァルハラ(Prometheus)に貯め、syslog・TRAP・
フローを直接受ける使い方を **ネイティブモード** と呼ぶ。起動するとき(`start-nirvana.bat`)に選べ、画面の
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

## 設定画面(`start-nirvana-gnmi.bat`)で起動している場合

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

### 起動するときにモードを選ぶ(`start-nirvana.bat`)

`cyber-view-standalone\start-nirvana.bat` をダブルクリックすると、番号でモードを聞く(Enter だけなら 3)。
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

## Zabbix から取り込んでいるもの・まだのもの(一覧)

紹介資料 `docs/nirvana-introduction-v2.pptx` の 19 枚目に一覧をまとめた。取り込みを足したら、そのページの上の表に
行を足し、下の「まだのもの」から消していく。

| 取り込んでいる | 使う API | 見え方 |
|---|---|---|
| IF の流量 | item.get(Bits received / sent) | リンクの太さ・粒・使用率 |
| IF の状態・shutdown した IF | item.get(Operational status、自動検出で無効化された IF は down) | LINK DOWN(POLL) |
| ホストの到達性 | host.get(SNMP の available) | NO RESPONSE |
| 未解決の問題 | problem.get(致命的・重度→high、軽度→medium、警告→warning。情報・未分類は出さない) | 「警」・注意 / 異常 |
| ログ型アイテム・SNMP トラップのアイテム | item.get + history.get | syslog 観点・ログのプレート・AI ログ解析 |
| ホスト・IF・つながり | host.get・item.get(+ SNMP で IF の IP) | インストーラーの下書き、管理 IP での結び付け |

まだのもの: 問題の解決(回復。問題は出たときに一度「警」を出すだけで、直近 5 分の集計から外れる)、CPU・メモリ・温度など
(CPU はヴァルハラの SNMP だけ)、IF の速度(使用率は設定の値で計算)、履歴(再生・予測はヴァルハラだけ)、Zabbix への
書き戻し(ACK・コメント。ニルヴァーナは読むだけ)、マップ・サービス・メンテナンス期間。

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
ニルヴァーナと並べて確かめた。紹介資料 `docs/nirvana-introduction-v2.pptx` の 18 枚目。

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
