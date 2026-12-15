# AI コマンド実行ラボ(containerlab + Cisco IOL / VyOS / SR Linux)のひな形

Windows の WSL2 の中に containerlab で Cisco IOL(IOS on Linux)・FRR・VyOS・Nokia SR Linux を並べ、AI(Claude Code)に MCP サーバ経由で show を打たせるためのひな形です。考え方は設計メモ [docs/ai-driven-command-lab.md](../../docs/ai-driven-command-lab.md) にあります。自分の PC の LLM(Ollama + Qwen)から使う手順は [docs/ollama-local-llm-command-lab.md](../../docs/ollama-local-llm-command-lab.md) です。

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
| `iol-switch.clab.yml` | IOL ルータ 2 台 + IOL-L2 スイッチ 1 台、VLAN 10 | r1 ─ sw1 ─ r2 | IOL と IOL-L2 |
| `ailab.clab.yml` | IOL 2 台 + FRR 1 台、OSPF(設計メモの本番の形) | r1 ─ r2 ─ r3 | IOL |
| `vyos-mix.clab.yml` | IOL・VyOS・FRR を混ぜる。r1⇔v1 は OSPF、v1⇔f1 は eBGP。v1 は SNMP も有効 | r1 ─OSPF─ v1 ─BGP─ f1 | IOL と VyOS |
| `srl-gnmi.clab.yml` | SR Linux と FRR の eBGP。SR Linux の状態を gNMI で読む | s1 ─BGP─ f1 | なし(どちらも無料で pull) |
| `monitor.clab.yml` | `srl-gnmi` と同じ 2 台に、監視の部品(Prometheus・Grafana・Loki ほか)を足す | s1 ─BGP─ f1 + 監視 6 個 | なし(すべて無料で pull) |

どのひな形も、管理網(Ethernet0/0・eth0 がつながる網)の IP を固定しています。ひな形ごとに網を分けているので、2 つ同時に立ててもぶつかりません。

| ひな形 | 管理網 | 機器と管理 IP |
| --- | --- | --- |
| `ailab` | 172.30.30.0/24 | r1 .11 / r2 .12 / r3(FRR).13 |
| `frr-triangle` | 172.30.31.0/24 | f1 .11 / f2 .12 / f3 .13 |
| `iol-pair` | 172.30.32.0/24 | r1 .11 / r2 .12 |
| `iol-switch` | 172.30.33.0/24 | r1 .11 / r2 .12 / sw1 .13 |
| `vyos-mix` | 172.30.34.0/24 | r1 .11 / v1(VyOS).21 / f1(FRR).31 |
| `srl-gnmi` | 172.30.35.0/24 | s1(SR Linux).11 / f1(FRR).31 |
| `monitor` | 172.30.40.0/24 | s1 .11 / f1 .31 / gnmic .101 / prometheus .102 / snmp .103 / loki .104 / alloy .105 / grafana .106 |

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
| 手元の IOL / FRR / VyOS / SR Linux のイメージ | `make images` |
| VyOS のイメージを ISO から作る | `make vyos-image ISO=~/vyos-….iso` |
| SR Linux の BGP の状態を gNMI で読む | `make gnmi`(`srl-gnmi` を立てた後) |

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
make
docker images | grep cisco_iol
```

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

- 7 つのトポロジを `make check` 相当(`netlab_inventory.py --check`)で確かめ、すべて OK。IF 名の書き方(IOL は `Ethernet<スロット>/<ポート>`・FRR と VyOS は `eth1` から・SR Linux は `e1-1`)、管理 IP が網の中か・重なりが無いか、L2 版のイメージと `type: l2` が合っているか、最初の設定のファイルがあるか、を見ています。
- containerlab の公式のスキーマ(`schemas/clab.schema.json`、2026-12-14 時点)でも 6 つとも OK。わざと間違えた書き方は検出されることも確かめました。
- `containerlab inspect --format json` の形(ラボ名 → 機器の配列、`ipv4_address` は `172.20.20.4/24` のように `/24` 付き)は containerlab のソースで確かめ、その形から機器の一覧を作る試験を `tests/test_ai_command_lab.py` に入れています。

- VyOS の `v1.config.boot` は Go のテンプレートとして展開でき(containerlab と同じ書き方)、括弧の数が合うことを確かめました。使った項目(IF のアドレス・OSPF の area と network・BGP の system-as・neighbor・SNMP の community)は `vyos/vyos-1x` の設定の定義にあります。
- `build_vyos_image.sh` は書き方の検査と、ISO が無いときの案内だけ確かめました。

**まだのこと:**

- 実際の `make up`(containerlab・IOL・FRR はこの環境では動かせません)。
- IOL の最初の設定(`*.partial.cfg`)が入って OSPF の隣接が張れること。
- IOL⇔FRR の `mtu: 1500` が要るかどうか。
- vrnetlab でのイメージ作り(手元の CML の refplat が要ります)。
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
- [containerlab: FRR](https://containerlab.dev/manual/kinds/frr/) / [inspect](https://containerlab.dev/cmd/inspect/) / [Windows(WSL)](https://containerlab.dev/windows/)
- [Microsoft: WSL の詳細設定(.wslconfig)](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
