# AI コマンド実行ラボ(containerlab + Cisco IOL / VyOS / SR Linux)のひな形

Windows の WSL2 の中に containerlab で Cisco IOL(IOS on Linux)・FRR・VyOS・Nokia SR Linux を並べ、AI(Claude Code)に MCP サーバ経由で show を打たせるためのひな形です。考え方は設計メモ [docs/ai-driven-command-lab.md](../../docs/ai-driven-command-lab.md) にあります。自分の PC の LLM(Ollama + Qwen)から使う手順は [docs/ollama-local-llm-command-lab.md](../../docs/ollama-local-llm-command-lab.md) です。Windows に WSL2 を入れるところから IOL + FRR の 2 台ラボ(`iol-frr.clab.yml`)までを、記録欄つきで順に進める手順書は [docs/wsl2-containerlab-iol-frr-guide.md](../../docs/wsl2-containerlab-iol-frr-guide.md) です。

> **このリポジトリの作業環境では、containerlab も機器も動かしていません。** IOL のイメージは Cisco の契約が要るためここには無く、VyOS のイメージも ISO から作る必要があり、containerlab も入っていません。確かめたのは「トポロジの書き方」と「機器の一覧を作る部分」だけです(最後の「確かめたこと・まだのこと」)。初めて `make up` するときは、うまく立たない所が出るかもしれません。

## 全体の流れ

```mermaid
flowchart LR
  cml["CML の refplat<br/>(契約で入手)"] -- "IOL のファイルを取り出す" --> vr["vrnetlab<br/>make"]
  vr -- "Docker イメージ<br/>vrnetlab/cisco_iol:…" --> clab["containerlab<br/>make up"]
  clab --> lab["ラボ<br/>r1 ─ r2 ─ r3"]
  clab -- ".netlab/inventory.json" --> mcp["MCP サーバ<br/>(機器の一覧を読む)"]
  mcp -- "SSH(管理網だけ)" --> lab
  cc["Claude Code"] -- "MCP" --> mcp
```

やることは 3 つです。

1. **イメージを用意する**(最初の 1 回だけ)。IOL は下の「IOL のイメージを作る」、VyOS は「VyOS のイメージを作る」。FRR と SR Linux は `make up` のときに自動で pull されます
2. **`make up` でラボを立てる**(人が打つ。sudo が要ります)
3. **AI に機器の一覧を渡す**(`make up` が `.netlab/inventory.json` を書き、MCP サーバはこのファイルだけを読みます)

## ひな形

| ファイル | 中身 | 図 | イメージの手間 |
| --- | --- | --- | --- |
| `frr-triangle.clab.yml` | FRR 3 台の三角形、OSPF | f1 ─ f2 ─ f3 ─ f1 | なし(公開イメージ) |
| `iol-pair.clab.yml` | IOL ルータ 2 台、OSPF | r1 ─ r2 | IOL |
| `iol-frr.clab.yml` | IOL ルータ 1 台 + FRR 1 台、OSPF(手順書の最後に立てる形) | r1 ─ f1 | IOL |
| `iol-switch.clab.yml` | IOL ルータ 2 台 + IOL-L2 スイッチ 1 台、VLAN 10 | r1 ─ sw1 ─ r2 | IOL と IOL-L2 |
| `ailab.clab.yml` | IOL 2 台 + FRR 1 台、OSPF(設計メモの本番の形) | r1 ─ r2 ─ r3 | IOL |
| `vyos-mix.clab.yml` | IOL・VyOS・FRR を混ぜる。r1⇔v1 は OSPF、v1⇔f1 は eBGP。v1 は SNMP も有効 | r1 ─OSPF─ v1 ─BGP─ f1 | IOL と VyOS |
| `srl-gnmi.clab.yml` | SR Linux と FRR の eBGP。SR Linux の状態を gNMI で読む | s1 ─BGP─ f1 | なし(どちらも無料で pull) |
| `monitor.clab.yml` | `srl-gnmi` と同じ 2 台に、監視の部品(Prometheus・Grafana・Loki ほか)を足す | s1 ─BGP─ f1 + 監視 6 個 | なし(すべて無料で pull) |
| `ids.clab.yml` | 攻撃役・Suricata(検知)・サーバー役を FRR 1 台の前後に置く | atk ─ ids ─ r1 ─ srv | なし(すべて無料で pull) |
| `uplink.clab.yml` | ラボの外の実機(手元のルータ・スイッチ)と WSL2 経由でつなぐ。edge(FRR)と実機で eBGP | pc ─ edge ─ WSL2 ─ 実機 | なし(すべて無料で pull) |
| `vios.clab.yml` | Cisco vIOS(VM)2 台 + FRR 1 台、OSPF。コンテナの中で本物の IOS の VM を動かす | v1 ─ v2 ─ f1 ─ v1 | vIOS(CML の qcow2 から作る。KVM が要る) |

どのひな形も、管理網(Ethernet0/0・eth0 がつながる網)の IP を固定しています。ひな形ごとに網を分けているので、2 つ同時に立ててもぶつかりません。

| ひな形 | 管理網 | 機器と管理 IP |
| --- | --- | --- |
| `ailab` | 172.30.30.0/24 | r1 .11 / r2 .12 / r3(FRR).13 |
| `frr-triangle` | 172.30.31.0/24 | f1 .11 / f2 .12 / f3 .13 |
| `iol-pair` | 172.30.32.0/24 | r1 .11 / r2 .12 |
| `iol-switch` | 172.30.33.0/24 | r1 .11 / r2 .12 / sw1 .13 |
| `iol-frr` | 172.30.37.0/24 | r1 .11 / f1(FRR).12 |
| `vyos-mix` | 172.30.34.0/24 | r1 .11 / v1(VyOS).21 / f1(FRR).31 |
| `srl-gnmi` | 172.30.35.0/24 | s1(SR Linux).11 / f1(FRR).31 |
| `monitor` | 172.30.40.0/24 | s1 .11 / f1 .31 / gnmic .101 / prometheus .102 / snmp .103 / loki .104 / alloy .105 / grafana .106 |
| `ids` | 172.30.41.0/24 | r1(FRR).31 / atk .51 / ids .52 / srv .53 |
| `uplinklab` | 172.30.42.0/24 | edge(FRR).31 / pc .51 |
| `vioslab` | 172.30.43.0/24 | v1(vIOS).11 / v2(vIOS).12 / f1(FRR).13 |

機器の最初の設定はフォルダ(`ailab/` など)に入っています。IOL は `*.partial.cfg` で、containerlab が入れる基本の設定(管理 IP・`admin` ユーザ・SSH)の**後ろに足されます**。中身はループバック・配線した IF の IP・OSPF(または VLAN)だけです。

最初は `frr-triangle` で WSL・containerlab・AI の流れを通し、そのあと IOL に進むのがおすすめです。

## make で使う

このフォルダで打ちます。

| やりたいこと | コマンド |
| --- | --- |
| ヘルプ | `make help` |
| 書き方だけ確かめる(機器は立てない、sudo 不要) | `make check` / `make check TOPO=iol-switch.clab.yml` |
| 立てる | `make up`(既定は `ailab.clab.yml`)/ `make up TOPO=frr-triangle.clab.yml` |
| AI がつなぐ機器の一覧 | `make devices` |
| 一覧と管理 IP(containerlab の表) | `make status` |
| 設定を保存(IOL は `write memory` が走る) | `make save` |
| 図をブラウザで見る(:50080) | `make graph` |
| 全部消して立て直す | `make reset` |
| 片付ける | `make down` |
| 手元の IOL / vIOS / FRR / VyOS / SR Linux のイメージ | `make images` |
| VM(vIOS)を動かせるか確かめる(KVM・CPU・メモリ) | `make check-kvm` |
| VyOS のイメージを ISO から作る | `make vyos-image ISO=~/vyos-….iso` |
| SR Linux の BGP の状態を gNMI で読む | `make gnmi`(`srl-gnmi` を立てた後) |
| リンクに遅延・ロスを入れる / 見る / 外す | `make netem KIND=slow NODE=f1 IF=eth1` / `make netem-show` / `make netem-clear NODE=f1 IF=eth1` |
| 外の実機につなぐ口を開ける / 閉じる / 見る | `make uplink-up` / `make uplink-down` / `make uplink-show`(`uplink.clab.yml` を立てた後) |
| 実機と BGP をつなぐ | `make uplink-bgp PEER=<実機の IP> PEER_AS=<実機の AS>` |

自分で作った IOL のイメージ名が既定(`vrnetlab/cisco_iol:17.16.01a` / `vrnetlab/cisco_iol:L2-17.16.01a`)と違うときは、名前を渡します。`down` のときも同じ名前を渡してください(containerlab は片付けのときもトポロジを読み直します)。

```bash
make up   IOL_IMAGE=vrnetlab/cisco_iol:17.18.02 IOL_L2_IMAGE=vrnetlab/cisco_iol:L2-17.18.02
make down IOL_IMAGE=vrnetlab/cisco_iol:17.18.02 IOL_L2_IMAGE=vrnetlab/cisco_iol:L2-17.18.02
```

`make devices` の表示はこんな形です(`make up` の最後にも出ます)。

```text
機器 | 種類 | 管理 IP | 入り方
r1 | cisco_iol(ルータ) | 172.30.30.11 | ssh admin@172.30.30.11(パスワード admin)
r2 | cisco_iol(ルータ) | 172.30.30.12 | ssh admin@172.30.30.12(パスワード admin)
r3 | frr(ルータ) | 172.30.30.13 | ssh admin@172.30.30.13(vtysh が開く)
```

動いていない機器、管理網の外の IP、別のラボの機器は一覧に入れず、理由を出します。MCP サーバが使うときは `python3 netlab_inventory.py --topology ailab.clab.yml --json` で同じ内容を JSON で受け取れます。

sudo を打つのは人だけです。AI が使う MCP サーバには sudo も Docker も渡しません(MCP サーバは `.netlab/inventory.json` を読むだけです)。

## IOL のイメージを作る(WSL2)

IOL は CML(Cisco Modeling Labs)に入っている IOS のプログラムです。それを vrnetlab という道具で Docker イメージにします。2026-12 時点の vrnetlab の説明(`cisco/iol/README.md`)に合わせています。

### 1. 先に知っておくこと(ライセンス)

- **IOL は CML の契約(Personal など)で手に入れたものを使います。** ネットに置いてあるファイルは使いません。
- IOL は検証用です。実機には入りません。作ったイメージを人に配ったり、公開のレジストリに上げたりもしません。

### 2. CML から IOL のファイルを取り出す

CML の refplat(リファレンスプラットフォームの ISO)の中にあります。CML の版によって形が違います。

| CML の版 | L3(ルータ)のファイル | L2(スイッチ)のファイル | vrnetlab に置くときの名前 | できるイメージのタグ |
| --- | --- | --- | --- | --- |
| 2.10 以降 | `iol-xe-17-18-02.tar.gz` | `ioll2-xe-17-18-02.tar.gz` | **そのまま**(名前を変えない) | `17.18.02` / `L2-17.18.02` |
| 2.9 以前 | `iol-xe-x.y.z/` の中の `x86_64_crb_linux-adventerprisek9-ms` | `ioll2-xe-x.y.z/` の中の同じ名前のファイル | `cisco_iol-17.12.01.bin` / `cisco_iol-L2-17.12.01.bin` | `17.12.01` / `L2-17.12.01` |

- 版の数字(17.18.02 など)は手元の ISO のフォルダ名に合わせます。
- **L2 版は名前に大文字の `L2-` を付けます。** タグは `cisco_iol-` と `.bin` の間の文字になるので、`cisco_iol-L2-17.12.01.bin` から `L2-17.12.01` ができます。
- ISO は Windows でダブルクリックすると開けます。取り出したファイルは WSL の中(例: `~/vrnetlab/cisco/iol/`)へコピーします。

### 3. vrnetlab でイメージにする

WSL のターミナルで打ちます。Docker は WSL の中の Docker を使います(設計メモの「WSL2 で作る」)。

```bash
cd ~
git clone https://github.com/srl-labs/vrnetlab.git
cd vrnetlab/cisco/iol
cp /mnt/c/Users/<自分>/Downloads/iol-xe-17-18-02.tar.gz .      # 例: CML 2.10 以降
cp /mnt/c/Users/<自分>/Downloads/ioll2-xe-17-18-02.tar.gz .
make IMAGE=iol-xe-17-18-02.tar.gz docker-build
make IMAGE=ioll2-xe-17-18-02.tar.gz docker-build
docker images | grep cisco_iol
```

2026-12-31 時点の vrnetlab の説明では、ファイルごとに `make IMAGE=<ファイル名> docker-build` で作ります(以前は `make` だけでした)。CML 2.9 以前の L2 版の元のファイル名は `x86_64_crb_linux_l2-adventerprisek9-ms` です。

`docker images` に次のように出れば成功です。

```text
vrnetlab/cisco_iol   L2-17.18.02   ...
vrnetlab/cisco_iol   17.18.02      ...
```

### 4. ラボで使う

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make check
make up IOL_IMAGE=vrnetlab/cisco_iol:17.18.02 IOL_L2_IMAGE=vrnetlab/cisco_iol:L2-17.18.02
```


## VyOS のイメージを作る(WSL2)

VyOS はコンテナを配っていないので、ISO から自分で作ります。手順は [containerlab の VyOS のページ](https://containerlab.dev/manual/kinds/vyosnetworks_vyos/) のとおりで、`build_vyos_image.sh` にまとめました。

1. ISO を手に入れる。**Stream 版は無料**です([vyos.net/get/stream](https://vyos.net/get/stream/))。LTS 版は有料の契約、毎晩の rolling 版も無料ですが変化が速いです。containerlab で試されているのは **VyOS 1.5 Q1 Stream 以降**です。
2. WSL2 の Ubuntu に道具を入れる(1 回だけ)。

    ```bash
    sudo apt-get update && sudo apt-get install -y squashfs-tools-ng libarchive-tools
    ```

3. イメージを作る(数分かかります)。既定の名前は `vyos:1.5-stream` です。

    ```bash
    cd ~/nirvana-lab/iac/ai-command-lab
    make vyos-image ISO=~/vyos-1.5-stream-2025-Q1-generic-amd64.iso
    make images        # vyos:1.5-stream が出れば OK
    make up TOPO=vyos-mix.clab.yml
    ```

別の名前で作ったときは `VYOS_IMAGE=` で渡します(`make up` と `make down` の両方)。

VyOS の最初の設定 `vyos-mix/v1.config.boot` は、containerlab の既定の設定を**丸ごと置き換えます**。そのため、containerlab の既定(管理 IF・`admin`/`admin`・SSH・HTTP API・証明書)をそのまま写し、IF のアドレス・OSPF・BGP・SNMP を足した形にしています。消すと SSH で入れなくなります(`make check` が見つけます)。

確かめ方の例(VyOS には `ssh admin@172.30.34.21`、パスワード `admin`):

```text
show ip ospf neighbor     # r1(10.255.0.1)が Full
show ip bgp summary       # f1(10.0.15.2)が Established
show ip route             # 10.255.0.1/32 が O、10.255.0.31/32 が B
```

## SR Linux で gNMI を試す

[containerlab の SR Linux のページ](https://containerlab.dev/manual/kinds/srl/) によると、SR Linux は無料で公開されているイメージ(`ghcr.io/nokia/srlinux`)を pull するだけで使え、containerlab の既定の設定で gNMI(ポート 57400)と JSON-RPC が有効になります。ログインは `admin` / `NokiaSrl1!` です。ひな形は版を `25.3.1` に固定しています(containerlab の文書で使われている版)。

```bash
make up TOPO=srl-gnmi.clab.yml
make gnmi        # s1 の BGP ネイバーの状態(established になるはず)
make down TOPO=srl-gnmi.clab.yml
```

`make gnmi` は [gnmic](https://gnmic.openconfig.net/) を使います。WSL に gnmic が無ければ、Docker の `ghcr.io/openconfig/gnmic` で動かします。読む場所は `GNMI_PATH=` で変えられます(例: `make gnmi GNMI_PATH=/system/name/host-name`)。

`s1.cli` は「足りない分だけ」の CLI で、containerlab の既定の設定の上に重なります。SR Linux 側からは f1 のループバックを受け取るだけにしてあり、自分のループバックを広告する export のポリシーはまだ書いていません(書き方が版で変わるため)。

## 監視とログを足す(monitor.clab.yml)

機器の数字とログを、画面(Grafana)で見られるようにしたひな形です。機器は `srl-gnmi` と同じ s1(SR Linux)と f1(FRR)で、そこに監視の部品を 6 個足しています。

```mermaid
flowchart LR
  s1["s1 SR Linux"] ---|BGP| f1["f1 FRR"]
  s1 -- "gNMI(57400)" --> gnmic["gnmic"]
  s1 -- "SNMP(161)" --> snmp["snmp_exporter"]
  s1 -- "syslog(UDP 1514)" --> alloy["Alloy"]
  gnmic --> prom["Prometheus\n数字をためる"]
  snmp --> prom
  alloy --> loki["Loki\nログをためる"]
  prom --> graf["Grafana\n画面"]
  loki --> graf
```

| 部品 | 役目 | 管理 IP |
| --- | --- | --- |
| gnmic | s1 から gNMI で IF の流量・BGP の状態を 10 秒ごとに受け取り、Prometheus が読める形にする | .101(:9804) |
| Prometheus | 数字をためる | .102(Windows のブラウザから http://localhost:9090) |
| snmp_exporter | SNMP で s1 の IF の流量を読む(gNMI との見比べ用) | .103(:9116) |
| Loki | ログをためる | .104(:3100) |
| Alloy | s1 からの syslog を受けて Loki に送る | .105(UDP 1514) |
| Grafana | 画面。ダッシュボード「containerlab 監視ラボ(s1)」が最初から入っています | .106(http://localhost:3300、`admin` / `admin`) |

### 動かし方(WSL2)

```bash
make up TOPO=monitor.clab.yml
make devices TOPO=monitor.clab.yml   # AI がつなぐのは s1・f1 だけ(監視の部品は外します)
# Windows のブラウザで http://localhost:3300 を開く(admin / admin)
make down TOPO=monitor.clab.yml
```

数字が出るまで 1〜2 分かかります(SR Linux の起動と、gnmic の最初の受信を待つため)。ログは s1 で設定を変えたときや、BGP の隣接が張られたときに出ます。

### 確かめたこと・まだのこと

- 作業環境で、Prometheus・snmp_exporter・Loki・Alloy・Grafana を同じ管理 IP で起動しました。SR Linux の形(RFC 5424)の syslog を UDP で Alloy に送ると Loki に入り、`host=s1`・`app` のラベルが付くこと、Grafana にデータソース 2 つとダッシュボードが入ることを確かめました。
- Prometheus の設定は `promtool check config` で OK、Alloy の設定は `alloy fmt` で OK、snmp_exporter の `if_mib`・`public_v2` は既定の設定にあること、gnmic(0.42.1)が設定を読んで :9804 で待ち受けることを確かめました。
- **まだのこと**: SR Linux・FRR・gnmic のイメージはこの作業環境で pull できず、containerlab もこの環境では動かないため、s1 から実際に数字とログが届くところは試していません。特に、s1.cli の syslog の書き方(25.3.1 で通るか)と、ダッシュボードの数字の名前(gnmic が付ける名前は推測で、`gnmic_.*_in_octets` のように幅を持たせています)は、WSL2 で動かしたときに確かめる必要があります。

### もとの案から直したこと

- ログを送る部品は Promtail ではなく **Grafana Alloy** にしました。Promtail は 2026 年 3 月でサポートが終わっています(Grafana の文書)。
- SR Linux の SNMP と gNMI は、containerlab の既定で最初から有効です(containerlab の SR Linux のページ)。機器側で足したのは syslog の送り先だけです。
- Zabbix と OpenSearch はこのひな形には入れていません。どちらも重く、Zabbix は `iac/zabbix-lab`、OpenSearch はニルヴァーナの送り先(`engine/opensearch_sink.py`)があります。管理網(172.30.40.0/24)の機器に向ければ、同じ s1 を見られます。

## 攻撃と検知を試す(ids.clab.yml)

攻撃役から怪しい通信を出し、途中に置いた Suricata(侵入検知の定番ソフト)がそれを見つけるところを試すひな形です。ラボの中だけで閉じていて、外には何も送りません。

```mermaid
flowchart LR
  atk["atk 攻撃役\n10.0.60.66"] --- ids["ids Suricata\n見えない橋"]
  ids --- r1["r1 FRR\n10.0.60.1 / 10.0.70.1"]
  r1 --- srv["srv サーバー役\n10.0.70.10"]
  ids -. "見つけたら記録" .-> log["ids/logs/fast.log\neve.json"]
```

ids は atk と r1 のあいだに「見えない橋」としてはさまり、通る通信を全部見ます。IP アドレスを持たないので、atk からは ids があることが分かりません。

| 部品 | 役目 | 管理 IP |
| --- | --- | --- |
| r1(FRR) | 攻撃側の網(10.0.60.0/24)とサーバー側の網(10.0.70.0/24)をつなぐルータ。AI がつなぐのはこの 1 台だけ | .31 |
| atk | 攻撃役(netshoot)。`/attack.sh` で 5 種類の攻撃のまねをする | .51 |
| ids | Suricata 7.0.11。AF_PACKET の IPS(インライン)モードで eth1 と eth2 をつなぐ | .52 |
| srv | サーバー役。HTTP(80)は `srv: hello` を返し、22 番は SSH のあいさつだけ返す | .53 |

見つける攻撃(`ids/local.rules`)は次の 5 つです。どれも**記録するだけ**で、通信は止めません。

| 番号 | 見つけるもの | 目安 |
| --- | --- | --- |
| 1000001 | ポートスキャン | 同じ相手から 10 秒に 20 回以上の接続のはじまり(SYN) |
| 1000002 | ping で生きている機器を探す | 10 秒に 5 回以上 |
| 1000003 | SSH の総当たりのまね | 22 番へ 30 秒に 5 回以上 |
| 1000004 | ディレクトリトラバーサル(`../`) | URL に `../` |
| 1000005 | SQL インジェクション(`UNION SELECT`) | URL に union と select |

### 動かし方(WSL2)

```bash
make up TOPO=ids.clab.yml
docker exec clab-idslab-atk sh /attack.sh   # 5 種類の攻撃のまねと、ふつうの通信を 1 回
tail -f ids/logs/fast.log                    # 見つけたものが 1 行ずつ出る(くわしくは ids/logs/eve.json)
make down TOPO=ids.clab.yml
```

`attack.sh` が向かう先はこのラボの srv(10.0.70.10)だけです。ほかの機器やネットに向けないでください。ルールを足したら、`docker kill -s USR2 clab-idslab-ids` で読み直せます(止めずに入れ替わります)。

### 確かめたこと・まだのこと

- 作業環境で、同じ 4 台を docker と veth(仮想の線)で同じ形につなぎ、`attack.sh` を流して 5 つのルールがすべて `fast.log` に出ること、ふつうの `curl` は `srv: hello` が返ること(通信を止めていないこと)を確かめました。ids は `--privileged` なしで、入口を `start.sh` にし、`NET_ADMIN`・`NET_RAW`・`SYS_NICE` を足した形(このひな形と同じ)で、Suricata が root ではない `suricata` ユーザで動くことも確かめました。r1 は FRR の代わりに Linux の転送で試しています。
- トポロジーは `netlab_inventory.py --check` と containerlab の公式スキーマ(`entrypoint`・`cap-add` を含む)で OK です。
- **まだのこと**: FRR のイメージと containerlab はこの作業環境で動かないため、containerlab で立てたときに `entrypoint`・`cap-add` が上の形どおりに効くか、r1(FRR)越しに同じ結果になるかは、WSL2 で動かして確かめる必要があります。

### 気をつけること

- atk と srv で `ethtool -K eth1 tx off` を入れています。veth はチェックサムの計算を後回しにするので、Suricata が写した通信ではチェックサムが壊れて見え、TCP がつながりませんでした(作業環境で起きたことです)。これを外すと HTTP・SSH の攻撃が届きません。
- Suricata の文書のとおり、橋の両側(eth1・eth2)の MTU はそろえる必要があるので、`start.sh` で両方 1500 にしています。
- 止める(drop)ルールにしたいときは、`alert` を `drop` に変えます。AF_PACKET の `copy-mode: ips` にしてあるので、drop は効きます。

### もとの案から直したこと

- Suricata のイメージは起動するとすぐ suricata を動かす作りなので、containerlab の `cmd:` では `start.sh` を動かせません。`entrypoint:` で入口ごと `start.sh` に替え、線(eth1・eth2)がつながるのを待ってから suricata を動かしています。
- `../` を見つけるには、ふつうの `http.uri`(Suricata が `../` を整えたあとの URL)ではなく `http.uri.raw`(届いたままの URL)を見る必要がありました。

## 遅延・ロスを入れる(netem)

ラボの線(リンク)をわざと遅くしたり、パケットを落としたりして、ルーティングがどう動くかを試します。containerlab に入っている `containerlab tools netem` を、決まった型で呼ぶだけの `netem.sh` を足しました。下の図は、いちばん軽い FRR の三角形(`frr-triangle.clab.yml`)で f1 → f2 の線を切ったときの様子です。

```mermaid
flowchart LR
  f1["f1\n1.1.1.1"] -- "eth1 → ✕ 切る(cut)" --> f2["f2\n2.2.2.2"]
  f1 -- "eth2" --> f3["f3\n3.3.3.3"]
  f3 -- "eth1" --> f2
```

f1 から f2 へ向かう通信だけを落とすと、約 40 秒(OSPF の Dead 時間)で f2 が f1 を隣接から外し、f1 から 2.2.2.2 への道が f3 回りに変わります。外すと 10 秒ほどで元に戻ります。

| 型 | 入れるもの | 試せること |
| --- | --- | --- |
| `slow` | 遅延 100ms | 遠い拠点。ping の時間が延びる |
| `jitter` | 遅延 50ms ±30ms のゆらぎ | 音声・映像のような揺れに弱い通信 |
| `lossy` | 5% のパケットを落とす | 調子の悪い回線。TCP の再送 |
| `narrow` | 1000 kbit/s に絞る | 細い回線。大きな転送が遅くなる |
| `cut` | 100% 落とす | 線が切れたとき。ルーティングの切り替え |
| `clear` | 入れたものを全部外す | 元に戻す |

### 動かし方(WSL2)

```bash
sudo modprobe sch_netem                       # 初回だけ(下の「気をつけること」)
make up TOPO=frr-triangle.clab.yml
make netem KIND=cut NODE=f1 IF=eth1 TOPO=frr-triangle.clab.yml   # f1 → f2 を切る
sleep 45
docker exec clab-frr-triangle-f1 vtysh -c 'show ip route 2.2.2.2'   # 10.0.13.3(f3)経由になる
make netem-show TOPO=frr-triangle.clab.yml    # 今入っているもの
make netem-clear NODE=f1 IF=eth1 TOPO=frr-triangle.clab.yml        # 外す
make down TOPO=frr-triangle.clab.yml
```

`./netem.sh slow f1 eth1` のように直接打っても同じです。`NETEM_DRY=1 ./netem.sh slow f1 eth1` で、実際には入れずに打つコマンドだけ表示します。

### 気をつけること

- **片方向だけ**: netem は「出ていく側」にだけ効きます。f1 の eth1 に入れると f1 → f2 だけが遅く(または落ちる)なり、f2 → f1 はそのままです。両方向にしたいときは、相手側(この例なら `NODE=f2 IF=eth1`)にも入れます。
- **入れ直すと置き換わる**: 同じ IF にもう一度入れると、前に入れたものは消えて新しいものだけになります(遅延とロスを両方入れたいときは `netem.sh` の型ではなく、`containerlab tools netem set ... --delay 100ms --loss 5` と 1 回で打ちます)。
- **コンテナが動いている間だけ**: ラボを立て直すと消えます。
- **WSL2 のカーネル**: netem はカーネルのモジュール(`sch_netem`)です。今の WSL2 のカーネルの設定(6.6 系・6.18 系とも `CONFIG_NET_SCH_NETEM=m`)ではモジュールとして入っているので、`sudo modprobe sch_netem` で読み込めるはずです。古い WSL2(4.19 のころ)では「見つからない」という報告がありました。`wsl --update` で新しくしてください。

### 確かめたこと・まだのこと

- `netem.sh` の 6 つの型が、containerlab の公式の説明どおりのコマンド(`set` は `-n`・`-i` と `--delay`/`--jitter`/`--loss`/`--rate`、外すのは `reset`)になることを確かめました。
- 作業環境で FRR 3 台を同じ三角形につなぎ、f1 → f2 だけを落として、約 35 秒で f2 が f1 を外し、f1 の 2.2.2.2 への道が f3 経由(コスト 10 → 20)に変わること、traceroute が f3 を通ること、外すと 10 秒で元の道に戻ることを確かめました。
- **まだのこと**: 作業環境のカーネルには netem が入っていないため、「落とす」は iptables で代わりに試しました。netem そのもの(遅延・ゆらぎ・ロス・帯域)と `containerlab tools netem` は、WSL2 で動かして確かめる必要があります。

### もとの案から直したこと

- containerlab の新しい版では、トポロジの YAML の線(links)に直接 netem を書けるようになりました(2026-11 に取り込み)。まだ番号付きの版で出ていないため、このひな形では使わず、どの版でも動く `containerlab tools netem` にしました。

## 外の実機とつなぐ(uplink.clab.yml)

ラボ(WSL2 の中のコンテナ)と、手元にある本物のルータやスイッチを 1 本の道でつなぎます。ラボ側の出口役は FRR 1 台(edge)で、実機とは eBGP で経路をやりとりします。

```mermaid
flowchart LR
  pc["pc\n10.0.98.10"] -- "eth1 ↔ eth2\n10.0.98.0/24" --> edge["edge(FRR)\nAS 65098\n10.0.99.2"]
  edge -- "eth1 ↔ clab-uplink\n10.0.99.0/30" --> wsl["WSL2\n10.0.99.1\n(NAT で外へ)"]
  wsl -- "Windows の LAN" --> real["実機\n(例: AS 65001)"]
```

- ラボの中から実機へ向かう通信は、WSL2 で **NAT**(送り元を Windows の IP に書き換え)されて出ていきます。実機からは「Windows の PC から来た」ように見えます。
- そのため、**実機から BGP を張りに来ることはできません**。ラボ(edge)から張りに行き、実機側は「待つだけ(passive)」にします。

| つなぎ方 | 中身 | このひな形 |
| --- | --- | --- |
| `host:clab-uplink`(既定) | edge の線の片方を WSL2 そのものに出す。WSL2 から先は NAT | これを使う |
| WSL2 のミラーモード | WSL2 が Windows と同じ IP を持つ。外から WSL2 へ届きやすくなる | 下の「外から入ってくる通信」 |
| `macvlan:` | コンテナを LAN に直接出す | WSL2 では動かないことが多い(下) |
| vxlan(`vxlan-stitch`) | 別の Linux とトンネルでつなぐ | 参考のみ(下) |

### 動かし方(WSL2)

```bash
make up TOPO=uplink.clab.yml        # edge と pc を立てる(sudo が要ります)
make uplink-up                      # WSL2 側: IP・転送・NAT・ファイアウォールの許可
make uplink-bgp PEER=192.168.1.254 PEER_AS=65001   # 実機の IP と AS
make uplink-show                    # WSL2 の経路・NAT と、edge の BGP の様子
docker exec clab-uplinklab-pc ping -c 3 192.168.1.254   # pc → 実機
```

片付けは `make uplink-down` のあと `make down TOPO=uplink.clab.yml` です。`UPLINK_DRY=1 ./uplink.sh up` で、実際には入れずに打つコマンドだけ表示します。WSL2 の外へ出る口(既定は WSL2 の既定経路の口、ふつうは `eth0`)を変えるときは `WAN_IF=eth1 make uplink-up` のように渡します。

### 実機側の設定(Cisco IOS の例)

Windows の LAN 側の IP が `192.168.1.10`、実機が `192.168.1.254`(AS 65001)の例です。ラボからの BGP は NAT で Windows の IP から来るので、相手(neighbor)には **Windows の IP** を書き、自分からは張りに行かない(passive)ようにします。

```
router bgp 65001
 neighbor 192.168.1.10 remote-as 65098
 neighbor 192.168.1.10 transport connection-mode passive
 neighbor 192.168.1.10 ebgp-multihop 4
 address-family ipv4
  network 192.168.50.0 mask 255.255.255.0
  neighbor 192.168.1.10 activate
```

- `ebgp-multihop` は、返事が Windows の NAT と WSL2 を通って edge に届くまでの段数の分です(edge 側も `make uplink-bgp` で 8 にしています)。
- ラボの中から、実機の**後ろの網**(上の例の 192.168.50.0/24)へ ping を通すには、BGP で経路を覚えるだけでは足りません。WSL2(と、Windows)がその網への道を知っている必要があります。`make uplink-up` は WSL2 の既定経路をそのまま使うので、実機の後ろの網が Windows の既定経路と違う方向にあるときは、Windows で道を足します(管理者の PowerShell): `route -p add 192.168.50.0 mask 255.255.255.0 192.168.1.254`
- 実機の IOS が古くて `transport connection-mode passive` が無いときは、その行を省いてもかまいません(実機から張りに来ても NAT で届かず、ラボからの接続だけが通ります)。

### 外から入ってくる通信(実機 → ラボ)

既定の NAT モードでは、実機からラボの中の IP(10.0.98.10 など)へは届きません。ラボ → 実機の向きだけで足りる試験(BGP・ping・traceroute・SNMP の取得)なら、このままで十分です。

逆向きも試したいときは、WSL2 をミラーモードにします。

1. Windows 11 22H2 以降で、`%UserProfile%\.wslconfig` に次を書き、`wsl --shutdown` で WSL2 を止めてから開き直します。
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```
2. ミラーモードでは、外から WSL2 へ入る通信を Hyper-V のファイアウォールが止めます。管理者の PowerShell で許可します。
   `Set-NetFirewallHyperVVMSetting -Name '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -DefaultInboundAction Allow`
3. 実機に、ラボの網への道を足します(例: `ip route 10.0.98.0 255.255.255.0 192.168.1.10`)。WSL2 の NAT(MASQUERADE)を外すかどうかも合わせて考えます。

**この手順はまだ確かめていません。** ミラーモードはこの作業環境では試せず、Windows の設定に手を入れるので、試すときは自分の PC で一つずつ確かめてください。

### 気をつけること

- **macvlan**: コンテナを LAN に直接出す `macvlan:` は、WSL2 の仮想の LAN では外まで届かないという報告が多く、このひな形では使っていません。
- **vxlan**: 別の Linux の PC(実機の近くに置いたもの)とトンネルでつなぐなら、containerlab の `vxlan-stitch`(相手の IP・VNI・UDP 4789)が使えます。トンネルの分だけ 50 バイト小さい MTU にする必要があります。ここでは参考として挙げるだけで、ひな形は用意していません。
- **ポートの転送(portproxy)**: Windows の `netsh interface portproxy` は TCP しか転送しないので、BGP(TCP 179)には使えても ping や SNMP(UDP)には使えません。
- **Docker Desktop**: containerlab の Windows の説明では、WSL2 の中に Docker を直接入れる形(Docker Desktop を使わない)が前提です。WSL の版は 2.4.4 以降。
- **管理網**: `uplinklab` の管理網は 172.30.42.0/24 で、ほかのひな形とは重なりません。ラボの網(10.0.98.0/24・10.0.99.0/30)が手元の LAN と重なるときは、`uplink.clab.yml`・`uplink/edge.frr.conf`・`uplink.sh` の 3 つを同じように書き換えます(3 つが合っているかは試験で見ています)。

### 確かめたこと・まだのこと

- 作業環境で、Docker のコンテナを WSL2 役と実機役(FRR)に見立てて同じつなぎ方を組み、次を確かめました。
  - edge → 実機の eBGP が Established になり、経路をやりとりすること。
  - pc → 実機の ping が通ること。実機の後ろの網へは、WSL2 役に道を足したあとで通ること。
  - 実機 → ラボの向きは NAT のため届かないこと(予想どおり)。
  - `uplink.sh down` で、足したもの(IP・経路・NAT・ファイアウォールの許可)が全部消えること。
- 途中で見つけて直したこと: containerlab のコンテナでは、FRR に書いた既定経路(`ip route 0.0.0.0/0`)が管理網の既定経路に負けて使われません。edge の起動時に `ip route replace default via 10.0.99.1 dev eth1 onlink` を入れるようにしました。また、既定経路しか道が無い相手との eBGP は「Waiting for NHT」のまま張れないので、`ip nht resolve-via-default` を入れています。
- トポロジは `make check` と containerlab の公式のスキーマで OK、`uplink.sh` の打つコマンドは `UPLINK_DRY=1` で確かめ、試験(`tests/test_ai_command_lab.py`)に入れました。
- **まだのこと**: 本物の WSL2 での `make up`・`make uplink-up`、本物のルータとの BGP、ミラーモードでの逆向きの通信。

## VM の機器を動かす(vios.clab.yml)

IOL・FRR・VyOS はコンテナそのものとして動きます。Cisco vIOS のように「VM でしか動かない」機器は、**コンテナの中で VM(QEMU)を動かす**形で containerlab に入れます。この入れ物を作る道具が vrnetlab です。

```mermaid
flowchart LR
  subgraph win["Windows"]
    subgraph wsl["WSL2(Linux)"]
      subgraph c1["コンテナ v1"]
        q1["QEMU の VM\nvIOS"]
      end
      subgraph c2["コンテナ v2"]
        q2["QEMU の VM\nvIOS"]
      end
      f1["コンテナ f1\nFRR"]
      kvm["/dev/kvm\n(VM を速く動かす)"]
    end
  end
  q1 -- "Gi0/1 ↔ Gi0/1\n10.43.12.0/24" --- q2
  q2 -- "Gi0/2 ↔ eth1\n10.43.23.0/24" --- f1
  f1 -- "eth2 ↔ Gi0/2\n10.43.13.0/24" --- q1
  kvm -.-> q1
  kvm -.-> q2
```

- WSL2 自体が Windows の上の VM なので、その中でさらに VM を動かすことになります(**入れ子の仮想化**)。これが使えないと、vIOS はとても遅くなるか起動しません。
- 3 台は OSPF(area 0)でつながり、各機器のループバック(10.43.255.1〜3)へ互いに届けば成功です。

### 手順(WSL2)

**1. Windows 側の準備**(最初の 1 回)

- Windows 11 であること(入れ子の仮想化は Windows 11 だけ)。
- BIOS(UEFI)で CPU の仮想化(Intel VT-x / AMD-V・SVM)を有効にする。
- `%UserProfile%\.wslconfig` に次を書き、`wsl --shutdown` で WSL2 を止めてから開き直します。`nestedVirtualization` は既定で有効ですが、明示しておくと分かりやすいです。
  ```ini
  [wsl2]
  nestedVirtualization=true
  memory=8GB
  processors=4
  ```
  vIOS はルータ 1 台に約 512 MB(スイッチ版は 768 MB)、ほかに WSL2・Docker の分が要ります。

**2. 使えるか確かめる**

```bash
make check-kvm
```

`/dev/kvm` が OK、CPU の `vmx`/`svm` が OK なら次へ。`/dev/kvm` があっても権限で使えないときは、`/etc/wsl.conf` に次を足して WSL2 を開き直します(containerlab の WSL の説明にある書き方です)。

```ini
[boot]
command = /bin/bash -ec "chown -v root:kvm /dev/kvm && chmod 660 /dev/kvm"
```

**3. vIOS のイメージを作る**(vrnetlab)

vIOS の元のファイル(qcow2)は、CML の refplat(`vios-adventerprisek9-m.spa.159-3.m10.qcow2` など)から持ってきます。IOL と同じで、配っていい物ではないので自分のものを使います。

```bash
git clone https://github.com/srl-labs/vrnetlab.git ~/vrnetlab
cd ~/vrnetlab/cisco/vios
cp ~/refplat/vios-adventerprisek9-m.spa.159-3.m10.qcow2 cisco_vios-159-3.M10.qcow2   # 名前を決まった形に
make docker-image
docker images | grep cisco_vios      # vrnetlab/cisco_vios:159-3.M10 ができる
```

- ファイル名は `cisco_vios-<版>.qcow2`(スイッチ版は `cisco_viosl2-<版>.qcow2`、タグは `L2-<版>`)。この名前からタグが決まります。
- 名前が既定(`vrnetlab/cisco_vios:159-3.M10`)と違うときは、`make up TOPO=vios.clab.yml VIOS_IMAGE=vrnetlab/cisco_vios:<タグ>` のように渡します(`down` のときも同じ)。

**4. 立てて確かめる**

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=vios.clab.yml       # v2 は v1 の起動が終わってから(VM なので数分かかります)
make status TOPO=vios.clab.yml
ssh admin@172.30.43.11           # パスワード admin
```

v1 に入ったら、次を打ちます。

```
show ip interface brief          ← Gi0/1・Gi0/2 に 10.43.x.1 が付いているか
show ip ospf neighbor            ← v2 と f1 が FULL か
ping 10.43.255.2 source lo0
ping 10.43.255.3 source lo0
```

片付けは `make down TOPO=vios.clab.yml` です。

### 気をつけること

- **起動に時間がかかる**: IOL は数十秒ですが、vIOS は VM の起動と、containerlab が最初の設定を流し込む分で数分かかります。`v2` は `v1` が起動し終わる(healthy)まで待ってから作るようにしています(2 台同時に起動して WSL2 を詰まらせないため)。
- **Gi0/0 は管理用**: containerlab の vIOS の基本の設定では、Gi0/0 は管理網(VRF `clab-mgmt`)です。配線は `eth1` から書き、ひな形の `eth1`・`eth2` は Gi0/1・Gi0/2 になるはずです。
- **IF の名前は要確認**: containerlab の vIOS の説明には「eth1 = GigabitEthernet0」とも書かれていて、上の「eth1 = Gi0/1」と食い違います。最初に `show ip interface brief` で確かめ、違っていたら `vios/v1.cfg`・`vios/v2.cfg` の IF 名を直してください(`make check` は `eth1` と `Gi<番号>` のどちらの書き方も通します)。
- **最初の設定は「足す」形**: `vios/*.cfg` の中身は、containerlab が入れる基本の設定(管理 IP・`admin` ユーザ・SSH)の後ろに足されます。IOL の `.partial.cfg` と同じ考え方です。
- **KVM が無いと**: vrnetlab は `/dev/kvm` が無いと KVM 無しで VM を動かします。動くこともありますが、とても遅く、ラボとしては実用になりません。

### 確かめたこと・まだのこと

- `make check TOPO=vios.clab.yml` と containerlab の公式のスキーマで OK(`stages` の `wait-for` も含む)。vIOS の IF 名・`type`(router か switch)の検査を `netlab_inventory.py` に足し、試験(`tests/test_ai_command_lab.py`)に入れました。
- `make check-kvm` は作業環境で動かし、「/dev/kvm が無い・vmx/svm が無い」と正しく表示することを確かめました(この作業環境では VM を動かせません)。
- **まだのこと**: vrnetlab でのイメージ作り、本物の WSL2 での `make up`、vIOS の IF 名(Gi0/1 か Gi0)、OSPF の隣接。どれも手元の WSL2 で確かめる必要があります。

## VyOS・SR Linux でできること(BGP・OSPF・SNMP・gNMI)

| やりたいこと | IOL | VyOS | SR Linux | FRR |
| --- | --- | --- | --- | --- |
| OSPF | ○ | ○(`vyos-mix` で IOL と) | ○(このひな形では未使用) | ○ |
| BGP | ○ | ○(`vyos-mix` で FRR と eBGP) | ○(`srl-gnmi` で FRR と eBGP) | ○ |
| SNMP | ○(設定すれば) | ○(`vyos-mix` の v1 で `netlab-ro` を有効にしてある) | ○(containerlab の既定で v2c・community `public` が有効。`monitor` で読む) | — |
| gNMI | 未確認 | **無し**(VyOS の設定の定義に gNMI・gRPC の項目が見当たらない) | ○(既定で有効、57400 番) | — |
| 設定の API | — | HTTP API(containerlab の既定で有効) | JSON-RPC | — |

VyOS の欄は、VyOS の設定の定義(GitHub の `vyos/vyos-1x` の `interface-definitions`、2026-12-14 時点の最新)で確かめました。`service snmp` はあり、gNMI・gRPC・OpenConfig の項目はありません。VyOS の BGP は、FRR の既定と違って `ebgp-requires-policy` が切ってあるので、ポリシー無しで eBGP の経路をやり取りします(同じ定義のテンプレートで確認)。

コンテナで動かす VyOS は、IPsec・WireGuard のようにカーネルの機能を使うものが WSL2 のカーネル次第になります。containerlab・VyOS の文書には書かれておらず、**試していません**。

## つまずきやすいところ

| 症状 | 原因と直し方 |
| --- | --- |
| `image not found` で立たない | `image:` の名前とタグが `docker images` と一字でも違う。`make images` で確かめ、`IOL_IMAGE=` で渡す。L2 版の `L2-` の大文字・小文字にも注意 |
| スイッチのはずが L3 で動く(VLAN が使えない) | L2 版のイメージなのに `type: l2` が無い。`iol-switch.clab.yml` の `sw1` のように書く(`make check` が見つけます) |
| 途中で固まる・コンテナが落ちる | WSL のメモリ不足。IOL は 1 台に約 1 vCPU・768 MB。Windows の `%UserProfile%\.wslconfig` で `memory=8GB` などに増やし、`wsl --shutdown` してから開き直す |
| Ethernet0/0 に配線したら管理網とぶつかった | IOL の Ethernet0/0 は管理用(VRF `clab-mgmt`)。配線は Ethernet0/1 から。1 つのスロットはポート 0〜3 で、5 本目からは Ethernet1/0 |
| 設定を直したのに反映されない | 最初の設定が入るのは最初の起動だけ。`make reset`(全部消して立て直す)。なお `make save` で保存した設定も消えます |
| IOL と FRR の間の OSPF が ExStart で止まる | MTU の違い(containerlab の配線は 9500、IOL は 1500)。`ailab.clab.yml` の r2⇔r3 には `mtu: 1500` を書いています(実機ではまだ確かめていません) |
| FRR に SSH できない | FRR の普通のタグには SSH が無い。`containerlab-` の付いたタグ(ひな形どおり)を使う |
| ファイルの読み書きが遅い | トポロジを `/mnt/c/...`(Windows 側)に置いている。WSL の中(`~/` の下)に置く |
| VyOS に SSH できない | `v1.config.boot` から `user admin`・`ssh {`・管理 IF(`ethernet eth0`)を消した。VyOS は既定の設定が丸ごと置き換わる |
| VyOS の設定を直したのに反映されない | 一度立てると `clab-vyosmix/v1/config/config.boot` が優先されます。`make reset TOPO=vyos-mix.clab.yml` |
| SR Linux や VyOS が途中で止まる | IOL・FRR より重い機器です(必要なメモリの目安はまだ確かめていません)。まず WSL のメモリを増やす(上の行と同じ) |
| Docker Desktop と WSL の Docker が両方ある | どちらの Docker に作ったイメージか分からなくなる。設計メモどおり WSL の中の Docker だけにする(Docker Desktop の WSL integration は切る) |

## 確かめたこと・まだのこと

**確かめたこと(このリポジトリの作業環境で):**

- 10 のトポロジを `make check` 相当(`netlab_inventory.py --check`)で確かめ、すべて OK。IF 名の書き方(IOL は `Ethernet<スロット>/<ポート>`・FRR と VyOS は `eth1` から・SR Linux は `e1-1`)、管理 IP が網の中か・重なりが無いか、L2 版のイメージと `type: l2` が合っているか、最初の設定のファイルがあるか、を見ています。
- containerlab の公式のスキーマ(`schemas/clab.schema.json`、2026-12-14 時点)でも 10 とも OK。わざと間違えた書き方は検出されることも確かめました。
- `containerlab inspect --format json` の形(ラボ名 → 機器の配列、`ipv4_address` は `172.20.20.4/24` のように `/24` 付き)は containerlab のソースで確かめ、その形から機器の一覧を作る試験を `tests/test_ai_command_lab.py` に入れています。

- VyOS の `v1.config.boot` は Go のテンプレートとして展開でき(containerlab と同じ書き方)、括弧の数が合うことを確かめました。使った項目(IF のアドレス・OSPF の area と network・BGP の system-as・neighbor・SNMP の community)は `vyos/vyos-1x` の設定の定義にあります。
- `build_vyos_image.sh` は書き方の検査と、ISO が無いときの案内だけ確かめました。

**まだのこと:**

- 実際の `make up`(containerlab・IOL・FRR はこの環境では動かせません)。
- IOL の最初の設定(`*.partial.cfg`)が入って OSPF の隣接が張れること。
- IOL⇔FRR の `mtu: 1500` が要るかどうか。
- vrnetlab でのイメージ作り(手元の CML の refplat が要ります)。IOL・vIOS とも。
- VyOS のイメージ作り(ISO から)と、`vyos-mix` の OSPF・BGP・SNMP が実際に動くこと。
- SR Linux の `s1.cli` が 25.3.1 で通ること(`afi-safi` と `ebgp-default-policy` の書き方)と、`make gnmi` の結果。

## 出典

参照日は 2026-12-14 です。

- [vrnetlab: cisco/iol](https://github.com/srl-labs/vrnetlab/tree/master/cisco/iol)(イメージの作り方、ファイル名とタグの表)
- [containerlab: Cisco IOL](https://containerlab.dev/manual/kinds/cisco_iol/)(`type: l2`、IF の名前、管理 IF、`.partial` の設定)
- [containerlab: VyOS](https://containerlab.dev/manual/kinds/vyosnetworks_vyos/)(イメージの作り方、`admin:admin`、`eth0` は管理用、`startup-config` が既定を置き換える)と、その既定の設定 [nodes/vyosnetworks_vyos/vyos.config.boot](https://github.com/srl-labs/containerlab/blob/main/nodes/vyosnetworks_vyos/vyos.config.boot)
- [containerlab: Nokia SR Linux](https://containerlab.dev/manual/kinds/srl/)(無料のイメージ、`admin` / `NokiaSrl1!`、既定で gNMI、CLI の startup-config)、書き方の参考に [lab-examples/clos02](https://github.com/srl-labs/containerlab/tree/main/lab-examples/clos02)
- [VyOS の設定の定義: vyos/vyos-1x の interface-definitions](https://github.com/vyos/vyos-1x/tree/current/interface-definitions)(SNMP はあり、gNMI は無し、BGP の `ebgp-requires-policy` の既定)。docs.vyos.io はこの作業環境から開けませんでした
- [containerlab の公式の例: lab-examples/cisco_iol](https://github.com/srl-labs/containerlab/tree/main/lab-examples/cisco_iol)
- 監視: [Grafana Alloy: loki.source.syslog](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.syslog/)、[Promtail のサポート終了](https://grafana.com/docs/loki/latest/send-data/promtail/)、SR Linux の SNMP・gNMI の既定は [containerlab: Nokia SR Linux](https://containerlab.dev/manual/kinds/srl/)、[gnmic の Prometheus 出力](https://gnmic.openconfig.net/user_guide/outputs/prometheus_output/)、[snmp_exporter](https://github.com/prometheus/snmp_exporter)
- 攻撃と検知: [Suricata: AF_PACKET の IPS(インライン)モード](https://docs.suricata.io/en/latest/setting-up-ipsinline-for-linux.html)(`copy-mode: ips`、両側の MTU をそろえる)、[しきい値(threshold)](https://docs.suricata.io/en/latest/rules/thresholding.html)、[HTTP のキーワード(`http.uri.raw`)](https://docs.suricata.io/en/latest/rules/http-keywords.html)、イメージ [jasonish/suricata](https://hub.docker.com/r/jasonish/suricata)、containerlab のノードの [`entrypoint`・`cap-add`](https://containerlab.dev/manual/nodes/)(公式のスキーマでも確認)
- 遅延・ロス: [containerlab: tools netem set](https://containerlab.dev/cmd/tools/netem/set/) / [reset](https://containerlab.dev/cmd/tools/netem/reset/) / [show](https://containerlab.dev/cmd/tools/netem/show/)(出ていく側だけ、入れ直すと置き換わる)、YAML で書けるようにした変更 [srl-labs/containerlab#3595](https://github.com/srl-labs/containerlab/pull/3595)、WSL2 のカーネルの設定 [microsoft/WSL2-Linux-Kernel の config-wsl](https://github.com/microsoft/WSL2-Linux-Kernel/blob/linux-msft-wsl-6.18.y/arch/x86/configs/config-wsl)(`CONFIG_NET_SCH_NETEM=m`)、読み込めるモジュールが増えた話 [microsoft/WSL#11837](https://github.com/microsoft/WSL/issues/11837)
- [containerlab: FRR](https://containerlab.dev/manual/kinds/frr/) / [inspect](https://containerlab.dev/cmd/inspect/) / [Windows(WSL)](https://containerlab.dev/windows/)
- [Microsoft: WSL の詳細設定(.wslconfig)](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- 外の実機とつなぐ: [containerlab: リンクの種類(`host`・`macvlan`・`mgmt-net`)](https://containerlab.dev/manual/network/)、[vxlan-stitch](https://containerlab.dev/manual/multi-node/)、[Microsoft: WSL のネットワーク(NAT・ミラーモード、Hyper-V のファイアウォール)](https://learn.microsoft.com/en-us/windows/wsl/networking)、ミラーモードで外から入れない件 [microsoft/WSL#10535](https://github.com/microsoft/WSL/issues/10535)、WSL2 の macvlan [Docker Community Forums 149534](https://forums.docker.com/t/149534)、FRR の [`ip nht resolve-via-default`](https://docs.frrouting.org/en/latest/zebra.html)
- VM の機器: [containerlab: Cisco vIOS](https://containerlab.dev/manual/kinds/cisco_vios/)(`type` は router と switch、Gi0/0 は管理用、最初の設定は足す形)、[containerlab: vrnetlab](https://containerlab.dev/manual/vrnetlab/)(入れ子の仮想化が要る)、[vrnetlab: cisco/vios](https://github.com/srl-labs/vrnetlab/tree/master/cisco/vios)(ファイル名とタグ、メモリ)、[containerlab: ノードの `stages`](https://containerlab.dev/manual/nodes/#stages)(`wait-for` の healthy)、[Microsoft: .wslconfig の `nestedVirtualization`・`memory`・`processors`](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
