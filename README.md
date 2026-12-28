# Network Lab Emulator

マルチベンダー対応のネットワーク機器CLIエミュレーター。  
ブラウザ上で、実機に近いCLI操作・ルーティングプロトコルのシミュレーション・観測/監視の検証ができます。

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-green)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

<p align="center">
  <a href="docs/videos/cyber-view-demo-music.mp4"><img src="docs/videos/nirvana-hero.gif" alt="ニルヴァーナ / Nirvana — 3D network monitoring view" width="100%"></a><br>
  <b>ニルヴァーナ(<code>/cyber-view</code>)</b> — ネットワークを 3D で見る監視画面 / a 3D network monitoring view<br>
  <sub>通常運用 → リンク障害と迂回 → フラップ → 経路の変化(情)。クリックで音楽つきの動画 / normal → link failure and reroute → flapping → route change info. Click for the full video with music.</sub>
</p>

**ニルヴァーナ(Cyber View)**は、既存の監視(Prometheus・Grafana Loki・SNMP / TRAP・NetFlow / sFlow・MRTG・Cacti・Zabbix・LibreNMS)の値を読み、ネットワークのトラフィックと障害を **3D** で見せ、変化を「情」「注」「警」で知らせる監視画面です。実機の監視にも使える単体版(`cyber-view-standalone/`)があります。
紹介: [docs/nirvana-introduction.md](docs/nirvana-introduction.md) / [PowerPoint](docs/slides/nirvana-introduction-v2.pptx)

<sub>キーワード: ネットワーク可視化 · ネットワーク監視 · トラフィック可視化 · 3D · SNMP · NetFlow · sFlow · Prometheus · Grafana · Loki · MRTG · Cacti · Zabbix · LibreNMS · OSPF · ダークネット · network traffic visualization · network monitoring · 3D network view · NIRVANA-style</sub>

> 🇬🇧 **English version: [at the bottom of this page](#english)**
>
> 📊 **[実装進捗ダッシュボード](./IMPLEMENTATION_PROGRESS.md)**  
> ✅ Priority 1 の進捗をまとめて確認できます。

---

## 概要

このプロジェクトは、ネットワーク機器のCLI・設定・プロトコル動作をブラウザ上で再現するためのエミュレーション基盤です。

- Cisco / Nexus / Catalyst / ASA / Arista / Juniper / Yamaha RTX / APRESIA / FortiGate / F5 BIG-IP / AWS ALB / Si-R / SR-S / BAS(擬似FLET'S) を含むマルチベンダー対応
- CLIベースの操作と設定流し込み（一部機種はaws-cli/tmsh/setコマンド等、実機の構文そのまま）
- OSPF / BGP(Route Reflector・RTBH・Confederation・Graceful Restart/LLGR・RPKI等含む) / RIP / VRRP(unicast-peer含む) / HSRP / STP / LACP / VLAN / IPv6ルーティング / IPsec / PPPoE / v6プラス(MAP-E) などの実習・検証用途向け挙動
- F5 BIG-IP / AWS ALBは実ヘルスチェック + 実TCP/HTTPトラフィック分散（round-robin / least-connections / パーシステンス / SNAT）まで実装
- topology editor による接続構成の作成
- SNMP / Syslog / Prometheus / Grafana / Loki / Alertmanager 連携を含む運用監視の検証
- Strix(AIペンテストエージェント)・ZGrab2・k6などセキュリティ/負荷試験ツールとの連携
- 実機連携用のツール群（netmiko / Ansible / ncclient / pygnmi 等）
- **モックニルヴァーナ(`/cyber-view`)**: ネットワークを 3D で見る監視画面(NIRVANA改 風)。実機の監視環境向けのスタンドアロン版あり → [下の節](#モックニルヴァーナ--cyber-viewcyber-view)

---

## コンセプト: Network Infrastructure Digital Twin + AI Observability

このプロジェクトは、一般的な「Digital Twin」（物理設備をセンサーデータで仮想空間に再現する）のネットワーク版と捉えられます。

| Digital Twinの要素 | このリポジトリでの実装 |
|---|---|
| 物理資産を仮想空間に再現 | Catalyst / Cisco / SR-S / ASA / Nexus / Arista / Juniper / Yamaha RTX / APRESIA / FortiGate / BigIP / AWS ALB / Si-R / BAS をコア製品としてプロトコルエンジンでエミュレート |
| 仮想モデルからリアルなテレメトリを出力 | 仮想SNMPエージェント（MIB-II）、実UDPでのsyslog / SNMP trap送信（`engine/syslog_sender.py`） |
| 監視・観測レイヤー | [SNMPモニタリングダッシュボード](./docs/snmp-dashboard.md)、[Syslog AIモニター](./docs/syslog-ai-monitor.md)（Ollamaによる要約 + ルール評価） |
| 実世界との橋渡し（ツール群） | netmiko/paramikoによる実機連携、`route_injector`（経路負荷試験）、`bigip_qkview_collector`（実機ログ採取）等 |

「AIがインフラを仮想化している」のではなく、仮想化されたネットワークインフラをAIが観測・要約している、という構図です。  
詳細は [`docs/feature-inventory.md`](./docs/feature-inventory.md) を参照してください。

---

## 対応機種

| 機種 | コマンド体系 | 主な実装機能 |
|------|------------|------------|
| **Cisco Catalyst** | IOS-XE 17.x準拠 | OSPF / BGP / HSRP / STP / EtherChannel / ZTP(AUTOINSTALL) / 802.1X / RESTCONF / NETCONF / gNMI |
| **Cisco Nexus** | NX-OS 10.2準拠 | OSPF / BGP / vPC / VRRP / LACP / TACACS+・AAA / VXLAN EVPN / NX-API(`feature nxapi`) |
| **Cisco ASA** | ASA 9.x準拠 | ファイアウォール / NAT / ACL / IPsec / PPPoE WAN / threat-detection scanning-threat |
| **Arista** | EOS準拠 | 共有Ciscoツリーに相乗り、netmiko/Ansible(eAPI JSON)対応 |
| **Juniper** | Junos準拠(set/delete/commit) | 2段階candidate/active config、NETCONF/SSH実リスナー |
| **Yamaha RTX(RTX1300)** | RTX準拠 | ルーティング実反映、PPPoEクライアント、v6プラス(MAP-E)、NAT/PPPoE設定反映 |
| **APRESIA** | ApresiaLight準拠 | VLAN / STP(`show spanning-tree` はAPRESIA形式で実際の状態を表示) / LACP / loopdetect |
| **FortiGate** | FortiOS準拠(config/edit/set/next/end) | PPPoE WAN、IPsec(IKE/IPsec) |
| **F5 BIG-IP** | TMOS / tmsh準拠 | LTM(Pool/Virtual/Monitor) ✨ **実TCPヘルスチェック + 実トラフィック分散**(round-robin/least-connections)、パーシステンス(source-addr)、SNAT(automap/snatpool)、net vlan/net self(モックSelf IP) |
| **AWS ALB** | aws-cli(elbv2)準拠 | **実HTTPヘルスチェック + 実L7トラフィック分散**(path/host-basedルーティング)、cookieスティッキーセッション |
| **富士通 SR-S** | SR-Sシリーズ準拠 | VLAN / LACP / STP |
| **富士通 Si-R** | Si-R Gシリーズ準拠 | RIP / OSPF / VRRP / BGP / IPsec |
| **BAS(擬似FLET'S網)** | 独自(収容局モデル) | PPPoE/v6プラス(MAP-E)ルールサーバー役 |
| **Generic Router / Switch** | 汎用CLI準拠 | 軽量なラボ構成、接続検証 |
| **NetAttest / WLC** | NetAttest EPS風 / Catalyst 9800準拠 | 実RADIUS、802.1X、Wi-Fi認証 |
| **PC / Host** | ホストコマンド互換 | IP設定・デフォルトゲートウェイ確認、実`http.server`(PC同士なら`curl`/`wget`で本当に取得)、`nmcli`サプリカント |

BGPはRoute Reflector(cluster-id/route-reflector-client)・RTBH・Confederation・
Hostname Capability・Graceful Restart/LLGR・RPKIにも対応。IPv6アドレッシング/
スタティックルーティング/ping・tracerouteも実装済み（詳細は`docs/ipv6-routing.md`）。

---

## 主要機能

- CLIエミュレーション
  - 実機に近い対話型CLIインターフェース
  - `configure`, `interface`, `router ospf`, `show ip route` などのコマンド処理
- トポロジ編集
  - ブラウザ上のドラッグ&ドロップで装置とリンクを配置
  - 接続の編集・削除・VLAN管理
- プロトコルエミュレーション
  - RIP / OSPF / BGP / VRRP / HSRP / STP / LACP
- 監視・運用検証
  - SNMP trap を受信して metrics 化
  - Prometheus + Alertmanager によるアラート検証
- 実機連携
  - netmiko / paramiko を使った実機設定投入
  - route_injector / qkview / UCS 収集ツール

### APIで操作する

CLIのほかに、次のAPIで装置を読み書きできます。

| API | 対象機種 | 有効にする設定 | できること |
|---|---|---|---|
| REST API | 全機種 | 不要 | 装置の作成(`POST /api/device`)、CLI実行(`POST /api/cli`)、リンク(`POST /api/link`)、config取り込み(`POST /api/device/{id}/import`) |
| RESTCONF | `catalyst` / `cisco` | `ip http secure-server` + `restconf` | `ietf-interfaces` のGET、`PUT .../interface={名前}` で有効・無効、description、IPv4アドレスを変更(`show running-config` に反映)。詳細: [docs/restconf-catalyst.md](docs/restconf-catalyst.md) |
| NETCONF | `catalyst` / `cisco`、Juniper | `netconf-yang`(Juniperは `set system services netconf ssh` → `commit`) | SSH TCP 830(`netconf-yang ssh port <番号>` で変更可)。ncclientで get-config / edit-config。詳細: [docs/netconf-catalyst.md](docs/netconf-catalyst.md) |
| gNMI | `catalyst` / `cisco` | `gnxi` → `gnxi server` | gRPC TCP 50052(TLSは9339)。Capabilities / Get / Set / Subscribe。詳細: [docs/gnmi-telemetry.md](docs/gnmi-telemetry.md) |
| NX-API | `nexus` | `feature nxapi` | `POST /ins/{装置ID}`。ins_api(cli_show / cli_show_ascii / cli_show_array / cli_conf)と JSON-RPC 2.0(cli / cli_ascii / cli_array) |

### 実機のconfigを取り込む

`POST /api/device/{id}/import` に `{"config": "...", "type": "catalyst", "reset": true}` を送ると、実機の
`show running-config` をそのまま装置に入れられます。

- config に書かれたポートが無ければ作ります(例: `Gi1/0/48`、スタックの `Gi3/0/12`、`Te1/1/8`、`Loopback100`)
- `shutdown` が無いインターフェースは up になります
- Si-R / SR-S は専用の読み方、それ以外はIOS形式として読みます
- 上限は 512KB・10,000行です

### 配線チェック(LLDP / CDP)

ラボ版のニルヴァーナの ROUTER LINKS で、両側の装置の近隣テーブル(LLDP / CDP)を突き合わせます。
片側からしか見えない組と、両側が名乗るポートが食い違う組は黄色の線と札、近隣テーブルから消えた組は赤の点線で表示します。
`POST /api/topology/neighbors/simulate` で近隣テーブルを書き換えて試せます。実機からの取り込みはまだ設計案です
([docs/real-device-ingest.md](docs/real-device-ingest.md) の4章)。

| 正常 | 片側だけ | ポートの食い違い | 消えた |
|---|---|---|---|
| ![](docs/images/neighbor-check/1-normal.jpg) | ![](docs/images/neighbor-check/2-one-side.jpg) | ![](docs/images/neighbor-check/3-port-mismatch.jpg) | ![](docs/images/neighbor-check/4-gone.jpg) |

### ルートインジェクター

エミュレータ(または実機)に外から経路を流し込む道具です。エミュレータの Catalyst が RIP / BGP / OSPF の経路を受け取り、
ネイバーが張れることを確かめています。

- **RIP / BGP**: `tools/route_injector_cli.py rip ...` / `bgp ...`。Tkinter も scapy も不要。BGPは受けた側の
  `show ip bgp neighbors` に、こちらが名乗ったルーターIDが出ます。詳細: [docs/route-injector-cli.md](docs/route-injector-cli.md)
- **OSPF**: Windows の GUI(`tools/route_injector/network_route_injector.py`)から。scapy・Npcap・管理者権限が必要です。
  詳細: [docs/ospf-route-injection-howto.md](docs/ospf-route-injection-howto.md)

### containerlab の VyOS を操作する

WSL2 の containerlab で動かす本物の VyOS に、ニルバーナの画面 `/vyos` と AI(MCP)から show を送り、設定を「変更案 → 承認 → 入れる → 元に戻す」の順で変えられます。ラボは `iac/vyos-lab/`。詳細と WSL2 での手順: [docs/vyos-containerlab.md](docs/vyos-containerlab.md)

### 既知の制限

- RESTCONF は `catalyst` / `cisco` だけで、変えられるのはインターフェースの有効・無効、description、IPv4アドレスだけです
- NX-API の `feature nxapi` は保存されないので、アプリを再起動すると入れ直しが必要です
- 直結サブネット内の、どの装置も持たないIPへの ping が成功します(PC の `curl` / `wget` は No route to host になります)
- PC の `curl` / `wget` が本物の `http.server` に届くのは、装置として登録したPC同士だけです。それ以外の宛先には決まったページを返します
- 実パケットで OSPF を話すエージェント(`engine/real_ospf_agent.py`)は scapy が要りますが、`requirements.txt` には入っていません

---

## モックニルヴァーナ / Cyber View(`/cyber-view`)

> 🇯🇵 日本語 / 🇬🇧 English below

![ネットワーク全体(IP アドレス空間)](docs/images/cyber-view-v3-ok_24.png)

### 日本語

NICT の NIRVANA改 を参考に作った、ネットワークを 3D で見る画面です。アプリ内では「ニルヴァーナ」と呼んでいます。

**紹介資料**: [docs/nirvana-introduction.md](docs/nirvana-introduction.md)(PowerPoint 版: [docs/slides/nirvana-introduction-v2.pptx](docs/slides/nirvana-introduction-v2.pptx))。取り込めるデータ、ヴァルハラとの連携、「情」「注」「警」の出し方、4つの経路の見え方、流量と粒の動き、スキンをまとめています。
名前・ロゴは独自のもので、実在の製品のマークは使っていません。Prometheus は画面の上では「ヴァルハラ / VALHALLA」と表示します。

使い方は2通りあります。

- **ラボ版**: `python app.py` を起動して `http://localhost:8000/cyber-view` を開くと、エミュレータ内の装置がそのまま映ります。
- **スタンドアロン版(実機向け)**: `cyber-view-standalone/` を使います。既存の Prometheus(snmp_exporter)・Loki・Zabbix・LibreNMS と、SNMP の直接取得から読み込みます。
  実機の Catalyst を登録する手順は [docs/real-catalyst-registration.md](docs/real-catalyst-registration.md) にあります。

| 画面 | できること |
|---|---|
| NETWORK | IP アドレス空間を /0 → /8 → /16 → /24 → 装置(/32)とクリックで掘り下げる。通信は三角形の粒、警報は六角形の「警」と検知元ごとの花びら(IDS / FW / SYSLOG / NET / VALHALLA / RULES) |
| ROUTER LINKS | リンクごとの流量・使用率・LINK DOWN。断の検知経路(STATE / SYSLOG / TRAP / POLL)をチップで表示。SNMP が応答しない装置は「NO RESPONSE 消失」 |
| OSPF | 隣接の状態と Dead タイマーの残り、エリア、宛先までの最短経路ツリー、SPF の再計算 |
| DARKNET | NICTER のエッセンス。使われていない帯(ダークネット)に届いた通信を、送信元からの放物線の矢で表示(TCP 青 / UDP 黄 / ICMP 赤)。スキャン・DDoS の跳ね返り・設定ミス・リフレクション攻撃の準備に分類し、日ごとの観測統計(1 IP あたりのパケット数)も出す |
| ATT&CK | NIRVANA改 の Organizations View 風。組織を青い輪、攻撃の進行度(ATT&CK の14段階)を中央の橙の円柱で。戦術 × 手法の表と時系列。複数拠点(ネクサス)なら拠点ごとの輪が並ぶ |
| RESPONSE | 警報から遮断・隔離。本物の CLI を装置に入れる(line vty の access-class / Null0 / 隣の装置の shutdown)、解除、自動対処、警報の前後の通信記録(pcap) |
| WAN | 回線チェック。フレッツ網の PPPoE / IPoE(MAP-E)/ IPsec の状態と、経路ごとの遅延・ロスの推移(夜間の PPPoE 混雑を再現、実機版は本物の ping) |
| EDGE | エッジ監視。CDN(Akamai / Cloudflare / CloudFront / Fastly)の向こうの公開サイトへ本物の HTTP(S) でつなぎ、応答時間の内訳・拠点・キャッシュ・証明書を見る。オリジンと比べてどちら側の問題かも出す([docs/edge-watch.md](docs/edge-watch.md)) |
| L2 LOOP | スイッチの輪(STP で止まっていない)を1秒で検知。赤く脈打つ輪・嵐の粒・使用率 約90%・MAC フラップ・「警」+ LOOP の花びら。止め方は実機と同じ storm-control / BPDU guard / errdisable recovery / APRESIA loopdetect、RESPONSE の「ループ遮断」。止まると「情 LOOP CLEARED」と止めた理由 |
| WORLD | 地球儀。自社から AWS / Google Cloud の各リージョンへの流量(公開 IP 帯で判定)、Cloudflare Radar の世界の HTTP 流量・L7 攻撃の弧・異常、IIJ IHR の日本の AS の遅延・障害、MAWI(日米回線の本物の pcap)の再生。取れないときは理由を表示、`NETLAB_WORLD_SAMPLE=1` で見本 |
| WORLD(都市) | 都市 → 都市の本物の経路と遅延(RIPE Atlas の traceroute。例 ニューヨーク→ロンドン→…→モスクワ 119 ms)、攻撃元の都市(自分に来たダークネット・ログイン失敗・フローの送信元、SANS ISC DShield の報告件数)、Cloudflare Radar の L3(DDoS)攻撃の国。IP → 都市は DB-IP City Lite(都市単位の精度はおおむね5〜8割)。他人どうしの都市間の流量は公開されていないので出さない |
| AI ログ解析 | **AI** ボタン。syslog とニルヴァーナの検知を AI(Claude・OpenAI 互換・Ollama)に読ませ、要約・所見・対処の CLI を提案。パスワード等と IP を伏せてから送る。危険なコマンドは実行不可、実行は人が確認して押す(ラボ版)。AI が無ければルールで解析 |
| SYSTEM STATUS | ネットワーク / トラフィック / セキュリティ / syslog の4観点で 正常・注意・異常 |
| 情 / 注 | 経路の追加・削除・変更、CPU の急上昇・回復は「情」。CPU の高負荷が続く・フラップは「注」(しきい値は設定で変更可) |
| BOARD / EXPLORE / ALERTS | Grafana 相当の機能。ダッシュボード、PromQL / LogQL の問い合わせ、アラートルールと webhook。Grafana の JSON もそのまま取り込める |
| ヴァルハラ連携 | Prometheus の履歴から過去を 3D で再生、使用率の予測、Prometheus の警報を花びらで表示。ニルヴァーナの判定も `/metrics` で Prometheus に渡す |
| 読み上げ | **声** ボタン。リンク断・復旧・SNMP の応答なし・BGP の断と復旧を日本語で読み上げる(ブラウザに入っている声を使うので追加のソフトは不要。同じ内容は 1 分に 1 回、重なったら「リンクダウンが 3 件あります」とまとめる) |
| 見た目 | 背景は 標準 / 金魚鉢 / 富士山、BGM は ジャズ / レゲエ / アンビエント、DEMO(自動シナリオ+音楽)。**FX** ボタンでサイバー演出(六角グリッド・データの雨・警報中の火の粉・光の尾・走査線・グリッチ)。通信が多いときは同じ結果を「×N」にまとめ、プレートどうし・メニューと重ねない |

#### 2 つのモード: ネイティブモードとアドオンモード(Zabbix・LibreNMS)

> 📘 ボタン操作の手順は [操作マニュアル](docs/nirvana-manual.md) にまとめています。

スタンドアロン版は、値の集め方で 2 つのモードがあります。アドオンモードは既存の Zabbix と LibreNMS のどちらか、または両方を読みます。起動するときに選べます(両方を並べることもできます)。

| | ネイティブモード | Zabbix アドオンモード |
|---|---|---|
| 値の集め方 | 自分で集める: gNMI(gnmic)・SNMP → ヴァルハラ(Prometheus)、syslog・TRAP・フローを直接受ける | 既存の Zabbix を API で読むだけ(読み取り権限のトークンで足りる。Zabbix には書かない) |
| リンク断に気づく経路 | SYSLOG・TRAP・POLL・STATE(数秒) | Zabbix の問題・POLL(Zabbix の取得間隔、約 1 分) |
| 向いている場面 | 新しく監視を組む、すぐに気づきたい | すでに Zabbix で監視していて、画面だけ足したい |
| 機器側の設定 | gNMI・SNMP・`logging host` など | 不要(Zabbix に登録してあればよい) |
| 画面の表示 | 板の上に `MODE NATIVE`、札は「数値 VALHALLA / ログ SYSLOG」 | `MODE ZABBIX ADD-ON`、札は「数値 ZABBIX / ログ ZABBIX」 |
| 既定のポート | 8091 | 8093 |

Zabbix アドオンモードで Zabbix から読むもの:

| Zabbix から読むもの | ニルヴァーナでの見え方 |
|---|---|
| `Interface …: Bits received / Bits sent` | リンクの太さ・流れる粒・使用率(SOURCE: ZABBIX) |
| `Interface …: Operational status`・ホストの到達性 | LINK DOWN(経路の札 POLL)・NO RESPONSE |
| 未解決の問題(problem) | 「警」とネットワーク観点の「注意」。確認していない警報があるあいだは EMERGENCY の帯 |
| ログ型アイテム・SNMP トラップのアイテム | syslog 観点・ログのプレート、AI ログ解析の材料 |

- **操作パネル(いちばん簡単)**: `cyber-view-standalone\start-nirvana.bat` で開く画面です。タブは「はじめる / つなぎ先 / 稼働状況 / 自動起動」。
  - **はじめる**: モードを選んで「開始」。アドオンモードは装置の IP を空のままにすると、Zabbix・LibreNMS に登録済みの装置とつながりを取り込みます(「取り込める装置を確かめる」で事前に確認)。2 回目からは「前回の設定で起動」。
  - **つなぎ先**: Zabbix・LibreNMS・AI の URL やトークンを保存し、「つながるか試す」で確認。検証用の Zabbix・LibreNMS をボタン 1 つで立てることもできます(docker を使用。docker が無い・空きが足りないときは、そのためのボタンが出ます。構成は `iac/zabbix-lab/`・`iac/librenms-lab/`)。
  - **稼働状況**: 項目ごとの起動・停止・ログ。**自動起動**: Windows にサインインしたら自動で起動。
  - 右上の「**更新**」で新しい版に、「**点検**」で WSL・docker・各サービス・Zabbix/LibreNMS・装置からの値・Ollama・ディスクの空きをまとめて確かめ、× には対処のボタンが付きます。WSL が止まった・ニルヴァーナが止まったときは画面上の帯で知らせます。
  - 失敗したときは「**AI(ローカル)に次の手を聞く**」で、この PC の Ollama が次の手と近道のボタンを出します(クラウドには送りません。何も自動では実行しません)。「AI(ローカル)の準備」でモデルの取得もボタンだけでできます。
- **起動とモードの選び方(バッチ)**: `cyber-view-standalone\start-nirvana-cli.bat` をダブルクリックし、`1` ネイティブ / `2` Zabbix アドオン / `3` 両方 を番号で選びます(`python start_nirvana.py --mode native|zabbix|both` でも可)。選んだモードに要るものだけを起動します(Zabbix アドオンは WSL の Zabbix の docker、ネイティブは gnmic・Prometheus など)。
- **準備(Zabbix アドオンモード)**: 設定画面(`start-nirvana.bat`)を使っている場合は、`~/.nirvana-gnmi/nirvana.env` に `ZABBIX_TOKEN=...` を 1 行書いて「開始」を押します。装置は管理 IP で Zabbix のホストと結び付きます(名前が違っても可)。設定画面を使わない場合は、`ZABBIX_TOKEN=... ./install.sh --zabbix http://<Zabbix>/api_jsonrpc.php` で、Zabbix のホストから装置・IF・つながりの下書きを作れます(IF の IP は SNMP で補う)。
- **実機での確認**: Catalyst 3650 を Zabbix 7.0 に `Cisco IOS by SNMP` で登録し、Zabbix アドオンモードでリンクの流量と、Gi1/0/24 の shutdown を Zabbix の問題として検知できることを確かめました(ネイティブモードは syslog で、Zabbix アドオンモードは Zabbix の問題で気づく)。
- **LibreNMS**: 読み取り専用の API トークンで、装置の状態・ポートの流量と状態・CPU・警報・イベントログを読みます。Zabbix と同時に使え、片方が止まっても画面は動き続けます(本物の LibreNMS 26.11 + Zabbix 7.0 で確認)。
- 詳しい手順・確認の記録: [docs/nirvana-zabbix-addon.md](docs/nirvana-zabbix-addon.md)、[docs/nirvana-librenms-addon.md](docs/nirvana-librenms-addon.md)

保存されるもの: 設定ファイル(`config.yaml`)と BOARD で作ったもの(`nirvana_board.json`)だけです。
SNMP で取った値・情・警報・ログはメモリだけに置き、長く残す履歴は Prometheus / Loki / Zabbix / LibreNMS 側に任せます。

### English

A 3D network view inspired by NICT's NIRVANA-Kai, called "Nirvana" in this app. The name and logo are original, and no
real product marks are used. On screen, Prometheus is labelled "VALHALLA".

Introduction (Japanese): [docs/nirvana-introduction.md](docs/nirvana-introduction.md), PowerPoint: [English](docs/slides/nirvana-introduction-v2.en.pptx) / [Japanese](docs/slides/nirvana-introduction-v2.pptx).

Feature overview in English (one page with screenshots): [docs/nirvana-overview-en/index.html](docs/nirvana-overview-en/index.html).

There are two ways to use it:

- **Lab edition**: run `python app.py` and open `http://localhost:8000/cyber-view`. The devices inside the emulator appear as they are.
- **Standalone edition (for real devices)**: use `cyber-view-standalone/`. It reads from your existing Prometheus (snmp_exporter),
  Loki, Zabbix and LibreNMS, and can also poll devices directly over SNMP.
  How to register a real Catalyst: [docs/real-catalyst-registration.md](docs/real-catalyst-registration.md).

| View | What it does |
|---|---|
| NETWORK | Drill down the IP address space /0 → /8 → /16 → /24 → host (/32) by clicking. Traffic flows as triangle particles. Alerts appear as a hexagon "警" with one petal per detection source (IDS / FW / SYSLOG / NET / VALHALLA / RULES) |
| ROUTER LINKS | Per-link traffic, utilization and LINK DOWN. Chips show which evidence saw the outage (STATE / SYSLOG / TRAP / POLL). Devices that stop answering SNMP show "NO RESPONSE" |
| OSPF | Adjacency state with the remaining Dead timer, areas, the shortest-path tree to a destination, and SPF recalculations |
| DARKNET | The essence of NICTER: traffic reaching an unused address block (darknet) flies in as parabolic arrows from its sources (TCP blue / UDP yellow / ICMP red), classified as scan, DDoS backscatter, misconfiguration or reflection-attack preparation, with daily statistics (packets per IP) |
| ATT&CK | NIRVANA-Kai-style Organizations View: organizations as blue rings, attack progress through the 14 ATT&CK tactics as a central orange cylinder, a tactic × technique matrix and a timeline. With several sites (nexus), one ring per site |
| RESPONSE | Block or quarantine from an alert by pushing real CLI to devices (line vty access-class / Null0 / shut the neighbour's port), undo, automatic rules, and a capture (pcap) around the alert |
| WAN | Line check: PPPoE / IPoE (MAP-E) / IPsec state over FLET'S and per-path latency and loss history (evening PPPoE congestion is reproduced in the lab; the standalone edition uses real pings) |
| EDGE | Edge (CDN) check: real HTTP(S) requests to public sites behind Akamai / Cloudflare / CloudFront / Fastly, showing the timing breakdown, edge location, cache result and certificate. Compares with the origin to tell which side is at fault ([docs/edge-watch.md](docs/edge-watch.md), Japanese) |
| L2 LOOP | Detects a switch ring not blocked by STP within a second: a pulsing red ring, storm particles, ~90% utilization, MAC flaps, and a "警" with a LOOP petal. Stopped the way real gear does it (storm-control, BPDU guard, errdisable recovery, APRESIA loopdetect) or by the RESPONSE "loop cut"; then "LOOP CLEARED" with the reason |
| WORLD | A globe: traffic from your site to each AWS / Google Cloud region (matched against the published IP ranges), Cloudflare Radar's top HTTP countries, L7 attack arcs and anomalies, IIJ IHR delay/outage events for Japanese ASes, and replay of MAWI (real trans-Pacific pcap). Shows why a source is unavailable; `NETLAB_WORLD_SAMPLE=1` fills in samples |
| WORLD (cities) | Real city-to-city paths and latency (RIPE Atlas traceroutes, e.g. New York → London → … → Moscow, 119 ms), attack-source cities (darknet, failed logins and flows reaching your site; SANS ISC DShield report counts), and Cloudflare Radar L3 (DDoS) countries. IP → city via DB-IP City Lite (roughly 50–80% city accuracy). Third-party city-to-city traffic volume is not published anywhere, so it is not shown |
| AI log analysis | The **AI** button sends syslog and Nirvana's own detections to an AI (Claude, OpenAI-compatible, Ollama) for a summary, findings and proposed CLI fixes. Secrets and IPs are masked before sending; dangerous commands are never executable and a human confirms every fix (lab). Falls back to rules without an AI |
| SYSTEM STATUS | Normal / warning / critical for four areas: network, traffic, security and syslog |
| 情 (info) / 注 (notice) | Route add/delete/change and CPU jump/recovery appear as "info". Sustained high CPU and flapping appear as "notice". Thresholds are configurable |
| BOARD / EXPLORE / ALERTS | Grafana-like features: dashboards, PromQL / LogQL queries, alert rules with webhooks. Grafana dashboard JSON can be imported as is |
| VALHALLA integration | Replay past states in 3D from Prometheus history, forecast utilization, and show Prometheus alerts as petals. Nirvana's own judgements are exported to Prometheus at `/metrics` |
| Voice | The **声** (voice) button reads out link down / recovery, SNMP no-response and BGP down / up in Japanese, using the browser's built-in voices (no extra software). The same event is read at most once a minute; bursts are summarized ("3 link downs") |
| Look and feel | Backgrounds: standard / goldfish bowl / Mt. Fuji. BGM: jazz / reggae / ambient. DEMO mode (scripted scenario with music). The **FX** button adds cyber effects (hex grid, data rain, embers during alerts, light trails, scanlines, glitches). Under heavy traffic, repeated results collapse into "×N" and plates never overlap each other or the menu |

#### Two modes: native mode and add-on mode (Zabbix / LibreNMS)

> 📘 Step-by-step button operation is in the [operation manual](docs/nirvana-manual.md) (Japanese).

The standalone edition has two modes, depending on how it collects data. Add-on mode reads an existing Zabbix, LibreNMS, or both. You choose one when starting it (or run both side by side).

| | Native mode | Zabbix add-on mode |
|---|---|---|
| How data is collected | Collects it itself: gNMI (gnmic) and SNMP into VALHALLA (Prometheus); receives syslog, traps and flows directly | Only reads your existing Zabbix through its API (a read-only token is enough; nothing is written to Zabbix) |
| How a link outage is noticed | SYSLOG, TRAP, POLL, STATE (seconds) | Zabbix problems and POLL (Zabbix's polling interval, about a minute) |
| Best for | Building new monitoring, noticing quickly | You already monitor with Zabbix and only want to add the view |
| Device configuration | gNMI, SNMP, `logging host`, etc. | None (devices just need to be in Zabbix) |
| On screen | `MODE NATIVE` above the status board; tags "METRICS VALHALLA / LOGS SYSLOG" | `MODE ZABBIX ADD-ON`; tags "METRICS ZABBIX / LOGS ZABBIX" |
| Default port | 8091 | 8093 |

What Zabbix add-on mode reads:

| Read from Zabbix | Shown in Nirvana as |
|---|---|
| `Interface …: Bits received / Bits sent` | link width, flowing particles, utilization (SOURCE: ZABBIX) |
| `Interface …: Operational status`, host availability | LINK DOWN (evidence chip POLL), NO RESPONSE |
| Open problems | "警" alerts and a network "warning"; EMERGENCY bands while alerts are unacknowledged |
| Log items and SNMP trap items | the syslog area, log plates, input for AI log analysis |

- **Control panel (easiest)**: opened by `cyber-view-standalone\start-nirvana.bat`, with tabs "Start / Connections / Status / Autostart".
  - **Start**: choose the mode and press Start. In add-on mode, leave the device IPs empty to import the devices and links already registered in Zabbix / LibreNMS ("Check importable devices" previews them). Afterwards, "Start with the last settings".
  - **Connections**: save URLs and tokens for Zabbix, LibreNMS and AI, and test them with "Test the connection". A test Zabbix or LibreNMS can be stood up with one button (uses docker; if docker is missing or disk space is short, a button for that appears; see `iac/zabbix-lab/` and `iac/librenms-lab/`).
  - **Status**: start / stop each component and read its log. **Autostart**: start when you sign in to Windows.
  - **Update** (top right) moves to the latest version. **Check-up** checks WSL, docker, each service, Zabbix / LibreNMS, values from devices, Ollama and free disk space, with a fix-it button next to each ✕. A band at the top warns when WSL or Nirvana has stopped.
  - When something fails, **Ask the local AI for the next step** has this PC's Ollama suggest the next step and a shortcut button (nothing is sent to the cloud and nothing runs automatically). **Prepare the local AI** downloads the model with buttons only.
- **Starting and choosing the mode (batch file)**: double-click `cyber-view-standalone\start-nirvana-cli.bat` and enter `1` native / `2` Zabbix add-on / `3` both (or `python start_nirvana.py --mode native|zabbix|both`). Only what the chosen mode needs is started (Zabbix's docker in WSL for the add-on mode; gnmic, Prometheus etc. for native mode).
- **Preparing Zabbix add-on mode**: with the setup screen (`start-nirvana.bat`), add one line `ZABBIX_TOKEN=...` to `~/.nirvana-gnmi/nirvana.env` and press Start. Devices are matched to Zabbix hosts by management IP, so the names may differ. Without the setup screen, `ZABBIX_TOKEN=... ./install.sh --zabbix http://<Zabbix>/api_jsonrpc.php` drafts devices, interfaces and links from Zabbix hosts (interface IPs are filled in over SNMP).
- **Tested on real hardware**: a Catalyst 3650 registered in Zabbix 7.0 with `Cisco IOS by SNMP`; in Zabbix add-on mode the view showed link traffic and caught a Gi1/0/24 shutdown as a Zabbix problem (native mode noticed it through syslog).
- **LibreNMS**: with a read-only API token it reads device status, port traffic and status, CPU, alerts and the event log. It can be used together with Zabbix, and the view keeps working if one of them stops (tested with real LibreNMS 26.11 and Zabbix 7.0).
- Details (Japanese): [docs/nirvana-zabbix-addon.md](docs/nirvana-zabbix-addon.md), [docs/nirvana-librenms-addon.md](docs/nirvana-librenms-addon.md)

What is saved: only the config file (`config.yaml`) and what you build in BOARD (`nirvana_board.json`). SNMP values, info
events, alerts and logs stay in memory; long-term history is left to Prometheus / Loki / Zabbix / LibreNMS.

### 動画 / Videos

**解説動画 / Explainer**(約 2 分 35 秒、動いている画面に字幕・ナレーション(VOICEVOX:No.7)・BGM / about 2.5 min, the live screen with Japanese captions, narration and music: link down, OSPF reroute, flap, L2 loop, MAC flap, storm-control): [docs/nirvana-explainer-video.md](docs/nirvana-explainer-video.md)

**実装機能の紹介 / What is implemented**(約 5 分 30 秒、日本語。SNMP・gNMI・TRAP・syslog・OSPF・BGP・Zabbix・LibreNMS・Cloudflare Radar などを、簡単な説明と確かめた相手つきで / about 5.5 min, in Japanese): [docs/videos/nirvana-features.mp4](docs/videos/nirvana-features.mp4)、[説明 / notes](docs/nirvana-features-video.md)

English version: [docs/videos/nirvana-features-en.mp4](docs/videos/nirvana-features-en.mp4) (about 4 min 40 s, English captions and narration)

**インターネットの遅延を測る / Measuring internet latency**(日本語 約 1 分 45 秒): [docs/videos/internet-latency.mp4](docs/videos/internet-latency.mp4) ・ 説明 [docs/internet-latency.md](docs/internet-latency.md)

English version: [docs/videos/internet-latency-en.mp4](docs/videos/internet-latency-en.mp4) (about 1 min 30 s) ・ [docs/internet-latency.en.md](docs/internet-latency.en.md)

English version: [docs/videos/nirvana-explainer-en.mp4](docs/videos/nirvana-explainer-en.mp4) (2 min 40 s, English captions and narration)

[![ニルヴァーナの解説動画 / Nirvana explainer](docs/images/nirvana-explainer-poster.jpg)](docs/videos/nirvana-explainer.mp4)

[![ニルヴァーナ DEMO / Nirvana DEMO](docs/videos/nirvana-hero.gif)](docs/videos/cyber-view-demo-music.mp4)

| DEMO(自動シナリオ / scripted scenario) | 流れのアニメと MAC フラップ / flow animation and a MAC flap |
|---|---|
| [![DEMO](docs/videos/cyber-view-demo.gif)](docs/videos/cyber-view-demo.mp4) | [![flow](docs/videos/cyber-view-flow-macflap.gif)](docs/videos/cyber-view-flow-macflap.mp4) |

| Catalyst の L2 ループ検知 / Catalyst L2 loop detection |
|---|
| [![L2 loop](docs/videos/cyber-view-l2-loop-catalyst.gif)](docs/videos/cyber-view-l2-loop-catalyst.mp4) |

- [Catalyst の L2 ループ検知(80秒・字幕つき / 80 s with captions)](docs/videos/cyber-view-l2-loop-catalyst.mp4): 輪ができる → 嵐 → storm-control で err-disable → errdisable recovery で再ループ・再停止 → RESPONSE のループ遮断 / ring forms → storm → storm-control err-disable → recovery, re-loop, re-stop → RESPONSE loop cut
- [DEMO(音楽つき / with music, 1分40秒)](docs/videos/cyber-view-demo-music.mp4)
- GIF をクリックすると mp4 が開きます / Click a GIF to open the mp4.

### 画像 / Screenshots

| | |
|---|---|
| ROUTER LINKS(正常 / normal)<br>![](docs/images/cyber-view-v3-ok_links.png) | LINK DOWN と4つの検知経路 / LINK DOWN with four evidence sources<br>![](docs/images/cyber-view-v4-linkdown-4sources.png) |
| OSPF(隣接と最短経路 / adjacencies and SPF tree)<br>![](docs/images/cyber-view-ospf-normal.png) | OSPF の Dead タイマーのカウントダウン / Dead timer countdown<br>![](docs/images/cyber-view-ospf-deadcount.png) |
| ポートスキャンの検知 / port scan detected<br>![](docs/images/cyber-view-v6-portscan.png) | SSH 総当たりとログインのブロック / SSH brute force and login block<br>![](docs/images/cyber-view-v7-ssh-brute.png) |
| DARKNET(NICTER のエッセンス / NICTER essence)<br>![](docs/images/cyber-view-darknet.png) | ポートスキャンの検知(ライブネット)/ port scan on the live network<br>![](docs/images/cyber-view-v6-portscan-host.png) |
| ATT&CK(拠点ごとの輪と進行度 / per-site rings and progress)<br>![](docs/images/cyber-view-attack.png) | RESPONSE(警報から遮断 / block from an alert)<br>![](docs/images/cyber-view-response.png) |
| WAN(フレッツ網の回線チェック / FLET'S line check)<br>![](docs/images/cyber-view-wan.png) | CPU の「情」/ CPU info<br>![](docs/images/cyber-view-cpu-info.png) |
| 経路の変化「情」/ route change info<br>![](docs/images/cyber-view-v8-route-info.png) | ダークネット観測 / darknet<br>![](docs/images/cyber-view-darknet.png) |
| フラップの警告 / flap notice<br>![](docs/images/cyber-view-v8-flap.png) | SNMP 応答なし / no SNMP response<br>![](docs/images/cyber-view-v5-no-response.png) |
| ヴァルハラから再生 / replay from VALHALLA<br>![](docs/images/cyber-view-valhalla-replay.png) | 使用率の予測 / utilization forecast<br>![](docs/images/cyber-view-valhalla-forecast.png) |
| BOARD(Grafana 相当 / Grafana-like)<br>![](docs/images/nirvana-board.png) | Grafana JSON の取り込み / Grafana JSON import<br>![](docs/images/nirvana-board-grafana-import.png) |
| EXPLORE<br>![](docs/images/nirvana-explore.png) | ALERTS<br>![](docs/images/nirvana-alerts.png) |
| 背景: 金魚鉢 / goldfish bowl<br>![](docs/images/cyber-view-bg-goldfish-ospf.png) | 背景: 富士山 / Mt. Fuji<br>![](docs/images/cyber-view-bg-fuji-ospf.png) |
| スタンドアロン版 + Prometheus / Loki<br>![](docs/images/standalone-prom-loki-fault.png) | スタンドアロン版 + Zabbix<br>![](docs/images/standalone-zabbix-fault.png) |
| スマホ / phone<br>![](docs/images/cyber-view-ospf-phone.png) | 装置ごとの表示 / host view<br>![](docs/images/cyber-view-host.png) |
| AI ログ解析 / AI log analysis<br>![](docs/images/cyber-view-ai-panel.jpg) | MRTG・Cacti で動く単体版 / standalone on MRTG + Cacti<br>![](docs/images/standalone-mrtg-cacti-links.jpg) |
| WORLD 都市 → 都市の経路 / city-to-city paths<br>![](docs/images/cyber-view-world-city-europe.jpg) | 攻撃元の都市 / attack-source cities<br>![](docs/images/cyber-view-world-city-asia.jpg) |
| WORLD(クラウド宛て・Radar・IHR)/ WORLD globe<br>![](docs/images/cyber-view-world.jpg) | MAWI の再生(NETWORK)/ MAWI replay<br>![](docs/images/cyber-view-world-net-mawi.jpg) |
| L2 ループ発生 / L2 loop in progress<br>![](docs/images/l2-loop-links.jpg) | storm-control が2秒で止めた / stopped by storm-control in 2 s<br>![](docs/images/l2-loop-storm-control.jpg) |
| L2 ループの警報(NETWORK)/ loop alert<br>![](docs/images/l2-loop-network.jpg) | RESPONSE のループ遮断 / RESPONSE loop cut<br>![](docs/images/l2-loop-response-cut.jpg) |
| FX(サイバー演出、警報中)/ FX during alerts<br>![](docs/images/cyber-view-fx.jpg) | 通信が多いとき(直した後)/ heavy traffic (after the fix)<br>![](docs/images/cyber-view-busy-after.jpg) |

### 残タスク / Remaining work

ニルヴァーナ / Nirvana

| | 日本語 | English |
|---|---|---|
| ☐ | 遮断・隔離はラボの装置(Cisco 系)だけ。実機向け(スタンドアロン版)からは装置へコマンドを入れない | Block/quarantine works on lab (Cisco-type) devices only; the standalone edition does not push commands to real devices |
| ☐ | OSPF ビューの DR/BDR がルータ単位で、DR 側だけコストが小さく出る(エンジン側の既存の挙動) | OSPF view: DR/BDR is per router and the DR side shows a smaller cost (existing engine behaviour) |
| ☐ | スタンドアロン版には ping の粒・ポートスキャン検知・DEMO が無い(ラボ専用) | The standalone edition lacks ping particles, port-scan detection and DEMO (lab only) |
| ☐ | BOARD に無いもの: 利用者・権限の管理、プラグイン、PDF レポート、Slack/Teams/メールの専用通知(webhook で代用) | Not in BOARD: user and permission management, plugins, PDF reports, native Slack/Teams/mail (use webhooks) |
| ☐ | 内部データソースの PromQL で `or` / `and` / `offset` / `histogram_quantile` が未対応(ヴァルハラ=Prometheus 経由なら使える) | Internal data source PromQL lacks `or` / `and` / `offset` / `histogram_quantile` (available via VALHALLA = Prometheus) |
| ☐ | ATT&CK の対応はこのエミュレータが検知できる事象だけ(エンドポイントのエージェントは無い) | ATT&CK mapping covers only what this emulator can detect (no endpoint agents) |
| ☐ | ヤマハ RTX の CPU の MIB は未確認(設定で OID を指定する)。sFlow は実機の agent では未確認(エミュレータの装置が出す sFlow と sfcapd で確認) | Yamaha RTX CPU MIB unconfirmed (set the OID in config); sFlow not yet tested with a hardware agent (checked with the emulator's own exporter and sfcapd) |
| ☐ | CPU の「情」「注」のしきい値(80% / +20)は仮の値。実機で調整が必要 | CPU info/notice thresholds (80% / +20) are provisional and need tuning on real devices |
| ☐ | README の動画は GIF。再生プレーヤーにするには github.com の編集画面で mp4 をドラッグ&ドロップする | README videos are GIFs; for an inline player, drag and drop the mp4 in the github.com editor |
| ☐ | STP のテストが GitHub の CI でだけ時々失敗する(調査用の出力を仕込み済み) | An STP test fails intermittently only on GitHub CI (diagnostics are in place) |
| ☐ | AI ログ解析: 本物の Claude / Groq / Ollama の答えの質は未確認(この作業環境から届かない。公式 SDK の送信内容は手元の代役で確認)。インストーラーの systemd 登録・--docker は未確認 | AI log analysis: answer quality from real Claude / Groq / Ollama not yet checked (unreachable here; the official SDK's requests were checked against a local stand-in). Installer systemd and --docker paths not yet run |
| ☐ | WORLD の都市: 本物の RIPE Atlas・DB-IP・DShield・Radar L3 はこの作業環境では遮断され未確認(見本と、本物のダークネット・SSH ログイン失敗で表示確認) | WORLD cities: real RIPE Atlas, DB-IP, DShield and Radar L3 are blocked here and not yet verified live (checked with samples plus real darknet packets and SSH login failures) |
| ☐ | WORLD: 本物の Cloudflare Radar(要トークン)・IIJ IHR・MAWI・Google Cloud の IP 帯は、この作業環境では通信がブロックされ未確認(形は公開スキーマで確認、見本で表示確認) | WORLD: real Cloudflare Radar (token needed), IIJ IHR, MAWI and Google Cloud ranges are blocked here and not yet verified live (formats checked against public schemas, display checked with samples) |
| ☐ | L2 ループ: 並列リンクと EtherChannel を区別しない(1本と数える)、VLAN ごとのループ・loopguard・UDLD は未対応。APRESIA の loopdetect の文言は D-Link 系に合わせた(実機の版で違う可能性) | L2 loop: parallel links are not told apart from EtherChannel (counted once); per-VLAN loops, loopguard and UDLD are not modelled; APRESIA loopdetect wording follows the D-Link style (may differ by model/OS) |
| ☐ | 本家 NIRVANA改 ほど「警」で埋まらない(同じ組み合わせの警報は一定時間まとめる) | Fewer "警" than the original NIRVANA-Kai, because repeated alerts are grouped for a cooldown |

エミュレータ全体 / Emulator

| | 日本語 | English |
|---|---|---|
| ☐ | Si-R の `show spanning-tree` の表示のずれ(動作は正しい) | Si-R `show spanning-tree` display is slightly off (behaviour is correct) |
| ☐ | SR-S に Si-R 形式の `lan 0 ip address` を打つとエラーなのに running-config に残る | On SR-S, Si-R-style `lan 0 ip address` errors yet remains in running-config |
| ☐ | 直結サブネット内の誰も持たない IP への ping が成功する(仕様にするか判断待ち) | Ping to an unowned IP in a connected subnet succeeds (awaiting a decision) |
| ☐ | Si-R の SCP サーバー機能(実機のコマンド確認待ち) | Si-R SCP server (waiting to confirm the real command syntax) |

作業の記録は [docs/progress-log.md](docs/progress-log.md) / Progress log: [docs/progress-log.md](docs/progress-log.md)

### 詳しい資料 / Documents

| 内容 / Topic | 資料 / Document |
|---|---|
| 3D 画面の作り / 3D view | [docs/cyber-view-3d.md](docs/cyber-view-3d.md) |
| 2D の流れ表示・侵害検知・再現 / 2D flow, detection, replay | [docs/traffic-flow-visualization.md](docs/traffic-flow-visualization.md) |
| スタンドアロン版 / standalone edition | [cyber-view-standalone/README.md](cyber-view-standalone/README.md)、[docs/cyber-view-standalone.md](docs/cyber-view-standalone.md) |
| 実機の Catalyst を登録 / registering a real Catalyst | [docs/real-catalyst-registration.md](docs/real-catalyst-registration.md) |
| ヴァルハラ連携 / VALHALLA integration | [docs/valhalla-nirvana.md](docs/valhalla-nirvana.md) |
| BOARD / EXPLORE / ALERTS | [docs/nirvana-board.md](docs/nirvana-board.md) |
| 経路と CPU の情・注 / route and CPU info | [docs/snmp-route-cpu-info.md](docs/snmp-route-cpu-info.md) |
| ダークネット観測 / darknet observation | [docs/darknet-nicter.md](docs/darknet-nicter.md) |
| 遮断・ATT&CK・複数拠点・回線チェック・フロー / response, ATT&CK, nexus, WAN, flows | [docs/nirvana-response-attack-nexus-wan-flow.md](docs/nirvana-response-attack-nexus-wan-flow.md) |
| ニルヴァーナで見る監視スタックの IaC(docker compose)/ Nirvana monitoring stack IaC | [docs/nirvana-monitoring-iac.md](docs/nirvana-monitoring-iac.md)(`iac/nirvana-monitoring/`) |
| L2 ループの検知と止め方 / L2 loop detection and stopping | [docs/l2-loop-detection.md](docs/l2-loop-detection.md) |
| WORLD(クラウド・Radar・IHR・MAWI)/ WORLD globe | [docs/world-view.md](docs/world-view.md) |
| Zenn 向けまとめ(できること・できないこと・面白いこと)/ Article draft for Zenn | [docs/zenn/articles/mock-nirvana.md](docs/zenn/articles/mock-nirvana.md) |
| SNMPv3(USM・DES/AES・SHA-2・view)/ SNMPv3 | [docs/snmpv3.md](docs/snmpv3.md) |
| 既存の監視に足す(MRTG・Cacti・インストーラー・AI ログ解析)/ Add-on for existing monitoring | [docs/nirvana-addon-monitoring-ai.md](docs/nirvana-addon-monitoring-ai.md) |
| ネイティブモードと Zabbix アドオンモード(実機 3650 での確認)/ Native mode and Zabbix add-on mode | [docs/nirvana-zabbix-addon.md](docs/nirvana-zabbix-addon.md) |
| このプロジェクトの立ち位置(NIRVANA改のリイマジン)/ What this is: a re-imagining of NIRVANA-Kai | [docs/reimagining-nirvana.md](docs/reimagining-nirvana.md) |
| FX・通信が多いときの表示 / FX and heavy-traffic display | [docs/cyber-view-3d.md](docs/cyber-view-3d.md)(末尾 / at the end) |
| 機種 × プロトコルの試験 / vendor × protocol tests | [docs/vendor-protocol-matrix-cyber-view.md](docs/vendor-protocol-matrix-cyber-view.md)、[docs/verification/README.md](docs/verification/README.md) |
| 作業記録 / progress log | [docs/progress-log.md](docs/progress-log.md) |

---

## 起動方法

### 1. Python依存を入れる

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. アプリ起動

```bash
python -m uvicorn app:app --host 0.0.0.0 --port 8000
```

ブラウザで以下にアクセスします。

```text
http://localhost:8000
```

既定のログインは `admin` / `admin` です。インターネットに公開する環境（Render など）では、次の環境変数を必ず設定してください。

| 環境変数 | 内容 |
|---|---|
| `NETLAB_AUTH_PASS` | ログインのパスワード（`NETLAB_AUTH_USER` でユーザー名も変えられる） |
| `NETLAB_SECRET` | ログイン後のトークンに署名する秘密の文字列（長いランダムな値。例 `python -c "import secrets;print(secrets.token_hex(32))"`） |

`NETLAB_SECRET` を設定しない場合は、パスワードから導出した値か、初回起動時に作る `.netlab_secret` ファイルの値を使います（以前の版はソースに書かれた固定値を使っていたため、誰でもトークンを作れました）。`NETLAB_AUTH_DISABLE=1` はログインを無くす設定なので、自動テスト以外では使わないでください。

### 3. ランチャーで装置選択

- 起動時のランチャーで装置を選択
- 接続を追加して、CLIターミナルを起動
- トポロジ編集から、装置間リンクを作成

---

## 代表的な利用例

### CLIを使った検証

```bash
show ip route
show ip ospf neighbor
show run
```

### トポロジでラボ作成

- スイッチ・ルータ・PCを組み合わせてネットワーク設計を検証
- VLAN / LACP / STP / OSPF の動作確認
- マルチベンダー混在構成の構築

### ブラウザだけで試す(ミニ EVE-NG)

サーバーを立てずに、ルータ・スイッチ・PC を置いて線でつなぎ、Cisco IOS 風のコマンドで ping まで試せる軽量版です。
`tools/mini-eve-ng/index.html` を開くだけで動きます。詳しくは [tools/mini-eve-ng/README.md](./tools/mini-eve-ng/README.md)。

### 実機連携

```bash
python tools/eveng_deploy.py export --api http://127.0.0.1:8099 --out ./out --platform c3650
```

実機 Catalyst 3650 などへの設定展開・検証が可能です。

---

## ドキュメント一覧

`docs/`配下には機能ごとに実機ライブ検証のトランスクリプト付きドキュメントが
多数あります（2026年時点で90件超）。全件は`docs/`ディレクトリを参照してください。
ここでは代表的なものをカテゴリ別に挙げます。

**無線LAN**
- [docs/wlan-handbook/](./docs/wlan-handbook/README.md) — 無線LAN導入ハンドブック(Cisco Catalyst 9800 / Meraki、Juniper Mist、HPE Aruba。要件からサーベイ、ポート、認証と AD 連携、発注、切り替え、受け入れ試験まで、図つき)

**全体像・進捗**
- [README.md](./README.md)
- [IMPLEMENTATION_PROGRESS.md](./IMPLEMENTATION_PROGRESS.md)
- [docs/feature-inventory.md](./docs/feature-inventory.md)
- [docs/implementation-roadmap.md](./docs/implementation-roadmap.md)
- [docs/implementation-status.md](./docs/implementation-status.md)
- [docs/multivendor_multiprotocol_test_report.md](./docs/multivendor_multiprotocol_test_report.md)

**新規デバイスタイプ・プロトコル**
- [docs/pppoe-ipsec-mesh-status.md](./docs/pppoe-ipsec-mesh-status.md)（Arista/Juniper/Yamaha/BAS/FortiGate/ASAのPPPoE+IPsec対応状況マトリクス）
- [docs/ipoe-ipsec-verified.md](./docs/ipoe-ipsec-verified.md) / [docs/ipsec-cisco-cisco-verified.md](./docs/ipsec-cisco-cisco-verified.md)
- [docs/ipv6-routing.md](./docs/ipv6-routing.md)（IPv6アドレッシング/スタティックルート/ping・traceroute）
- [docs/bgp-community.md](./docs/bgp-community.md)（Route Reflector/RTBH/Confederation/Graceful Restart/LLGR/RPKI含む）
- [docs/vrrp-hsrp.md](./docs/vrrp-hsrp.md)（VRRP unicast-peer含む）

**ロードバランサー(F5 BIG-IP / AWS ALB)**
- [docs/bigip-load-balancing.md](./docs/bigip-load-balancing.md)（実ヘルスチェック・実トラフィック分散・SNAT・パーシステンス・モックSelf IP）
- [docs/aws-alb-load-balancer.md](./docs/aws-alb-load-balancer.md)（実HTTPヘルスチェック・path/host-basedルーティング・cookieスティッキー）
- [docs/load-balancer-testing-quickstart.md](./docs/load-balancer-testing-quickstart.md)（`tools/virtual_client.py`を使った再現クイックスタート）
- [docs/k6-load-testing.md](./docs/k6-load-testing.md)（k6によるQPS/レイテンシ負荷試験）
- [docs/bigip-ltm-usage.md](./docs/bigip-ltm-usage.md) / [docs/bigip-qkview.md](./docs/bigip-qkview.md)

**監視・観測**
- [docs/snmp-dashboard.md](./docs/snmp-dashboard.md)
- [docs/syslog-ai-monitor.md](./docs/syslog-ai-monitor.md)
- [docs/syslog-anomaly-detection.md](./docs/syslog-anomaly-detection.md)
- [docs/anomaly-autoencoder.md](./docs/anomaly-autoencoder.md)（NumPy/torch両実装）
- [docs/gnmi-telemetry.md](./docs/gnmi-telemetry.md)

**セキュリティ・AI連携**
- [docs/strix-pentest-integration.md](./docs/strix-pentest-integration.md)（AIペンテストエージェントのGitHub Actions/操作パネル連携）
- [docs/zgrab2-scan-detection.md](./docs/zgrab2-scan-detection.md)
- [docs/asa-threat-detection-scanning.md](./docs/asa-threat-detection-scanning.md)
- [docs/llm-ansible-playbook-generation.md](./docs/llm-ansible-playbook-generation.md)（LLM→Ansible Playbook生成）
- [docs/ai-driven-command-lab.md](./docs/ai-driven-command-lab.md)（設計メモ: containerlab のラボで AI にコマンドを打たせる。MCP サーバと安全の仕組み、containerlab の使い方）
- [iac/ai-command-lab/](./iac/ai-command-lab/README.md)（そのラボのひな形: Makefile、Cisco IOL / IOL-L2 / FRR / VyOS / SR Linux のトポロジ 6 つ、WSL2 で IOL・VyOS のイメージを作る手順、gNMI の試し方）
- [docs/unusual-verifications-gnmi-cps-automap.md](./docs/unusual-verifications-gnmi-cps-automap.md)（gNMI over BIG-IP / CPS試験 / automap SNATの実バグ発見）

**API・config取り込み・経路注入**
- [docs/restconf-catalyst.md](./docs/restconf-catalyst.md) / [docs/netconf-catalyst.md](./docs/netconf-catalyst.md) / [docs/netconf-restconf-service-acl.md](./docs/netconf-restconf-service-acl.md)
- [docs/real-device-ingest.md](./docs/real-device-ingest.md)(実機からの読み取り専用の取り込みの設計案、LLDP/CDP の配線チェック)
- [docs/cdp-topology-consistency.md](./docs/cdp-topology-consistency.md)
- [docs/route-injector-cli.md](./docs/route-injector-cli.md) / [docs/route_injector_catalyst_rip.md](./docs/route_injector_catalyst_rip.md) / [docs/ospf-route-injection-howto.md](./docs/ospf-route-injection-howto.md)
- [docs/verification/README.md](./docs/verification/README.md)(Catalyst / Si-R / SR-S の RIP・OSPF・BGP・STP の試験手順)

**実機連携**
- [docs/netmiko-testing-guide.md](./docs/netmiko-testing-guide.md)
- [docs/pyats-integration.md](./docs/pyats-integration.md)
- [examples/c3650/README.md](./examples/c3650/README.md)
- [tools/monitoring_stack/README.md](./tools/monitoring_stack/README.md)

---

## 実装進捗

詳細は [IMPLEMENTATION_PROGRESS.md](./IMPLEMENTATION_PROGRESS.md) を参照。  
現時点では、BGP Community や Big-IP LTM テストツールなどの機能追加が続いています。

---

## 例: Catalyst 3650 実機連携

`examples/c3650/README.md` には、3台の Catalyst 3650 を使った STP / OSPF 検証ガイドがあります。

```bash
python tools/eveng_deploy.py deploy --inventory ./c3650_out/inventory.json
python tools/eveng_deploy.py verify --inventory ./c3650_out/inventory.json \
    --checks examples/c3650/checks.stp-ospf.json
```

---

## 監視スタックのサンプル

`tools/monitoring_stack/README.md` には、SNMP trap → Prometheus → Alertmanager のパイプライン検証手順が含まれています。

```bash
# 例: SNMP trap受信器起動
python tools/snmp_trap_receiver.py --trap-port 1162 --metrics-port 9162
```

---

## 主要ディレクトリ

```text
.
├── app.py
├── engine/
├── docs/
├── examples/
├── tools/
├── tests/
├── static/
├── requirements.txt
├── README.md
├── IMPLEMENTATION_PROGRESS.md
└── ...
```

---

## 使い分けの目安

- 「CLIを使ってルーティングを勉強したい」→ ブラウザのエミュレータでラボ作成
- 「実機と同じ設定を試したい」→ netmiko / RESTCONF / export deploy フロー
- 「監視とアラートを確認したい」→ Prometheus + Alertmanager のサンプル
- 「サーバーなしで、ブラウザだけでさっと試したい」→ `tools/mini-eve-ng/index.html`(ミニ EVE-NG)
- 「機能追加の進捗を見たい」→ `IMPLEMENTATION_PROGRESS.md`

---

## ライセンス

MIT License

---

## まとめ

Network Lab Emulator は、ネットワーク学習・検証・運用演習・デモ環境の構築を簡単にするための、CLIベースのマルチベンダー ネットワークエミュレータです。

実験環境の構築、プロトコル挙動の理解、運用監視の検証、実機との連携まで、1つのリポジトリで扱えるようにしています。


---

<a id="english"></a>

# Network Lab Emulator (English)

A multi-vendor network device CLI emulator. In the browser you can use a CLI close to real equipment, simulate routing
protocols, and try out monitoring and observability. It is not just a "show text generator": several protocols run as real
sockets and real packets (OSPF over raw IP protocol 89, BGP over TCP 179, RIPv2 over UDP 520, SNMP over UDP 161,
NETCONF / SSH-CLI / Telnet-CLI, gNMI over gRPC), so real clients (ncclient, gnmic / pygnmi, snmpwalk, ssh / telnet) can
connect to emulated devices.

Public deployment: https://network-lab-emulator.onrender.com/

## Overview

- Multi-vendor: Cisco / Nexus / Catalyst / ASA / Arista / Juniper / Yamaha RTX / APRESIA / FortiGate / F5 BIG-IP / AWS ALB / Si-R / SR-S / BAS (pseudo FLET'S)
- CLI operation and config loading (some devices use their real syntax as is: aws-cli, tmsh, Junos `set` commands)
- Behaviour for training and testing: OSPF / BGP (Route Reflector, RTBH, Confederation, Graceful Restart / LLGR, RPKI) / RIP /
  VRRP (incl. unicast-peer) / HSRP / STP / LACP / VLAN / IPv6 routing / IPsec / PPPoE / v6plus (MAP-E)
- F5 BIG-IP and AWS ALB do real health checks and real TCP / HTTP load balancing (round-robin, least-connections, persistence, SNAT)
- Topology editor to build connections
- Monitoring with SNMP / syslog / Prometheus / Grafana / Loki / Alertmanager
- Security and load testing tools: Strix (AI pentest agent), ZGrab2, k6
- Tools for real devices: netmiko / Ansible / ncclient / pygnmi
- **Mock Nirvana (`/cyber-view`)**: a 3D network monitoring view in the style of NIRVANA-Kai, with a standalone edition for
  real monitoring environments → [see the section above](#モックニルヴァーナ--cyber-viewcyber-view) (written in Japanese and English)

## Concept: Network Infrastructure Digital Twin + AI Observability

This project can be seen as the network version of a "digital twin" (reproducing physical equipment in a virtual space from sensor data).

| Digital twin element | Implementation here |
|---|---|
| Reproduce physical assets virtually | Catalyst / Cisco / SR-S / ASA / Nexus / Arista / Juniper / Yamaha RTX / APRESIA / FortiGate / BIG-IP / AWS ALB / Si-R / BAS emulated with protocol engines |
| Real telemetry from the virtual model | Virtual SNMP agent (MIB-II, IF-MIB, OSPF-MIB, IP-FORWARD-MIB, CISCO-PROCESS-MIB), real UDP syslog / SNMP traps (`engine/syslog_sender.py`) |
| Monitoring and observability layer | [SNMP dashboard](./docs/snmp-dashboard.md), [Syslog AI monitor](./docs/syslog-ai-monitor.md), Nirvana (`/cyber-view`) |
| Bridge to the real world (tools) | netmiko / paramiko for real devices, `route_injector` (route load tests), `bigip_qkview_collector` (log collection), etc. |

It is not "AI virtualizing the infrastructure" but "AI observing and summarizing a virtualized network infrastructure".
See [`docs/feature-inventory.md`](./docs/feature-inventory.md) for details.

## Supported devices

| Device | CLI style | Main features |
|---|---|---|
| **Cisco Catalyst** | IOS-XE 17.x | OSPF / BGP / HSRP / STP / EtherChannel / ZTP (AUTOINSTALL) / 802.1X / RESTCONF / NETCONF / gNMI |
| **Cisco Nexus** | NX-OS 10.2 | OSPF / BGP / vPC / VRRP / LACP / TACACS+ and AAA / VXLAN EVPN / NX-API (`feature nxapi`) |
| **Cisco ASA** | ASA 9.x | firewall / NAT / ACL / IPsec / PPPoE WAN / threat-detection scanning-threat |
| **Arista** | EOS | shares the Cisco-style tree; netmiko / Ansible (eAPI JSON) |
| **Juniper** | Junos (set / delete / commit) | two-stage candidate / active config, real NETCONF / SSH listeners |
| **Yamaha RTX (RTX1300)** | RTX | real routing, PPPoE client, v6plus (MAP-E), NAT / PPPoE config |
| **APRESIA** | ApresiaLight | VLAN / STP (`show spanning-tree` shows the live state in APRESIA format) / LACP / loopdetect |
| **FortiGate** | FortiOS (config / edit / set / next / end) | PPPoE WAN, IPsec (IKE / IPsec) |
| **F5 BIG-IP** | TMOS / tmsh | LTM (pool / virtual / monitor) with **real TCP health checks and real traffic distribution**, persistence (source-addr), SNAT (automap / snatpool), net vlan / net self |
| **AWS ALB** | aws-cli (elbv2) | **real HTTP health checks and real L7 distribution** (path / host-based rules), cookie stickiness |
| **Fujitsu SR-S** | SR-S series | VLAN / LACP / STP |
| **Fujitsu Si-R** | Si-R G series | RIP / OSPF / VRRP / BGP / IPsec |
| **BAS (pseudo FLET'S)** | original (access concentrator model) | PPPoE / v6plus (MAP-E) rule server |
| **NetAttest / WLC** | NetAttest EPS style / Catalyst 9800 | real RADIUS, 802.1X, Wi-Fi authentication |
| **PC / Host** | host commands | IP settings, default gateway, real `http.server` (PC-to-PC `curl` / `wget` really fetch from it), `nmcli` supplicant |

BGP also supports Route Reflector (cluster-id / route-reflector-client), RTBH, Confederation, Hostname Capability,
Graceful Restart / LLGR and RPKI. IPv6 addressing, static routing and ping / traceroute are implemented (`docs/ipv6-routing.md`).

## Main features

- CLI emulation: an interactive CLI close to real devices (`configure`, `interface`, `router ospf`, `show ip route`, …)
- Topology editing: place devices and links by drag and drop; edit and delete connections; manage VLANs
- Protocol emulation: RIP / OSPF / BGP / VRRP / HSRP / STP / LACP
- Monitoring: SNMP traps to metrics, alerting with Prometheus + Alertmanager, Nirvana 3D view
- Real devices: config deployment with netmiko / paramiko; route_injector / qkview / UCS collection tools
- APIs besides the CLI:
  - REST API on every device: create devices, run CLI, link, import a config
  - RESTCONF on `catalyst` / `cisco` (`ip http secure-server` + `restconf`): `ietf-interfaces` GET, and PUT for enabled,
    description and IPv4 address
  - NETCONF on `catalyst` / `cisco` (`netconf-yang`) and Juniper (`set system services netconf ssh` + `commit`): SSH TCP 830
  - gNMI on `catalyst` / `cisco` (`gnxi` then `gnxi server`): TCP 50052, TLS 9339
  - NX-API on `nexus` (`feature nxapi`): `POST /ins/{device id}`, ins_api and JSON-RPC 2.0
- Config import: `POST /api/device/{id}/import` with `{"config", "type", "reset"}` loads a real `show running-config`.
  Ports named in the config are created (stack and 10G ports included), interfaces without `shutdown` come up.
  Si-R / SR-S have their own parser, everything else is read as IOS style. Limits: 512 KB and 10,000 lines
- Wiring check (LLDP / CDP): ROUTER LINKS in the lab Nirvana compares both sides' neighbor tables. One-sided pairs and port
  mismatches are drawn yellow, pairs gone from the tables as a red dotted line. Reading real devices is still a design
  ([docs/real-device-ingest.md](docs/real-device-ingest.md), chapter 4)
- Route injector: `tools/route_injector_cli.py` sends RIP and BGP without Tkinter or scapy; OSPF comes from the Windows GUI
  (`tools/route_injector/network_route_injector.py`, needs scapy, Npcap and admin rights). The emulated Catalyst receives all
  three and forms neighbors ([docs/route-injector-cli.md](docs/route-injector-cli.md))

### Known limitations

- RESTCONF is `catalyst` / `cisco` only and changes only interface enabled, description and IPv4 address
- NX-API's `feature nxapi` is not saved, so it has to be entered again after the app restarts
- Ping to an IP that no device owns in a connected subnet succeeds (PC `curl` / `wget` answer No route to host)
- PC `curl` / `wget` reach a real `http.server` only between PCs registered as devices; other targets get a fixed page
- The real-packet OSPF agent (`engine/real_ospf_agent.py`) needs scapy, which is not in `requirements.txt`

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app:app --host 0.0.0.0 --port 8000
# open http://localhost:8000          (login admin / admin by default; NETLAB_AUTH_DISABLE=1 skips login)
# open http://localhost:8000/cyber-view for Nirvana
```

On a public deployment (Render etc.), set `NETLAB_AUTH_PASS` (and optionally `NETLAB_AUTH_USER`) and a long random `NETLAB_SECRET`, which signs the session tokens.

In the launcher, choose devices, add connections and open CLI terminals; create links between devices in the topology editor.

## Typical uses

- **Learn routing with a CLI**: build a lab in the browser emulator (`show ip route`, `show ip ospf neighbor`, `show run`)
- **Build labs from a topology**: combine switches, routers and PCs; check VLAN / LACP / STP / OSPF; mix vendors
- **Try the same config as real devices**: netmiko / RESTCONF / export-deploy flow, e.g.
  `python tools/eveng_deploy.py export --api http://127.0.0.1:8099 --out ./out --platform c3650`
- **Check monitoring and alerts**: Prometheus + Alertmanager samples (`tools/monitoring_stack/README.md`), the Cisco traffic
  monitoring IaC with Grafana (`iac/cisco-traffic-monitoring/`) or with Nirvana (`iac/nirvana-monitoring/`: snmp_exporter +
  VALHALLA + Loki + Nirvana, with the emulator's devices exporting real sFlow / NetFlow)
- **Practise without a server**: `tools/mini-eve-ng/index.html` is a browser-only mini lab (routers, switches, PCs, IOS-style CLI, ping) ([README](tools/mini-eve-ng/README.md), Japanese)
- **Watch real devices in 3D**: `cyber-view-standalone/` ([README](cyber-view-standalone/README.md#english))

## Documents

`docs/` has one document per feature area, each with a live verification transcript (more than 90 documents).
Representative ones are listed in the Japanese section above ("ドキュメント一覧"). Nirvana-related documents are listed in the
Nirvana section (日本語 / English).

## Running the tests

```bash
pytest tests/ -q -p no:cacheprovider      # full regression suite (~15 min)
ruff check .
```

## License

MIT License

## Summary

Network Lab Emulator is a CLI-based multi-vendor network emulator that makes network learning, testing, operations
training and demo environments easy to build — from building a lab and understanding protocol behaviour to verifying
monitoring and working with real devices, all in one repository.
