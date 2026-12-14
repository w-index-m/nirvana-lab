# AI コマンド実行ラボ(containerlab + Cisco IOL)のひな形

Windows の WSL2 の中に containerlab で Cisco IOL(IOS on Linux)と FRR を並べ、AI(Claude Code)に MCP サーバ経由で show を打たせるためのひな形です。考え方は設計メモ [docs/ai-driven-command-lab.md](../../docs/ai-driven-command-lab.md) にあります。

> **このリポジトリの作業環境では、containerlab も IOL も動かしていません。** IOL のイメージは Cisco の契約が要るためここには無く、containerlab も入っていません。確かめたのは「トポロジの書き方」と「機器の一覧を作る部分」だけです(最後の「確かめたこと・まだのこと」)。初めて `make up` するときは、うまく立たない所が出るかもしれません。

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

1. **IOL の Docker イメージを作る**(最初の 1 回だけ。下の「IOL のイメージを作る」)
2. **`make up` でラボを立てる**(人が打つ。sudo が要ります)
3. **AI に機器の一覧を渡す**(`make up` が `.netlab/inventory.json` を書き、MCP サーバはこのファイルだけを読みます)

## ひな形

| ファイル | 中身 | 図 | イメージの手間 |
| --- | --- | --- | --- |
| `frr-triangle.clab.yml` | FRR 3 台の三角形、OSPF | f1 ─ f2 ─ f3 ─ f1 | なし(公開イメージ) |
| `iol-pair.clab.yml` | IOL ルータ 2 台、OSPF | r1 ─ r2 | IOL |
| `iol-switch.clab.yml` | IOL ルータ 2 台 + IOL-L2 スイッチ 1 台、VLAN 10 | r1 ─ sw1 ─ r2 | IOL と IOL-L2 |
| `ailab.clab.yml` | IOL 2 台 + FRR 1 台、OSPF(設計メモの本番の形) | r1 ─ r2 ─ r3 | IOL |

どのひな形も、管理網(Ethernet0/0・eth0 がつながる網)の IP を固定しています。ひな形ごとに網を分けているので、2 つ同時に立ててもぶつかりません。

| ひな形 | 管理網 | 機器と管理 IP |
| --- | --- | --- |
| `ailab` | 172.30.30.0/24 | r1 .11 / r2 .12 / r3(FRR).13 |
| `frr-triangle` | 172.30.31.0/24 | f1 .11 / f2 .12 / f3 .13 |
| `iol-pair` | 172.30.32.0/24 | r1 .11 / r2 .12 |
| `iol-switch` | 172.30.33.0/24 | r1 .11 / r2 .12 / sw1 .13 |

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
| 手元の IOL / FRR のイメージ | `make images` |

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
| Docker Desktop と WSL の Docker が両方ある | どちらの Docker に作ったイメージか分からなくなる。設計メモどおり WSL の中の Docker だけにする(Docker Desktop の WSL integration は切る) |

## 確かめたこと・まだのこと

**確かめたこと(このリポジトリの作業環境で):**

- 4 つのトポロジを `make check` 相当(`netlab_inventory.py --check`)で確かめ、すべて OK。IF 名の書き方(IOL は `Ethernet<スロット>/<ポート>`・FRR は `eth1` から)、管理 IP が網の中か・重なりが無いか、L2 版のイメージと `type: l2` が合っているか、最初の設定のファイルがあるか、を見ています。
- containerlab の公式のスキーマ(`schemas/clab.schema.json`、2026-12-14 時点)でも 4 つとも OK。わざと間違えた書き方は検出されることも確かめました。
- `containerlab inspect --format json` の形(ラボ名 → 機器の配列、`ipv4_address` は `172.20.20.4/24` のように `/24` 付き)は containerlab のソースで確かめ、その形から機器の一覧を作る試験を `tests/test_ai_command_lab.py` に入れています。

**まだのこと:**

- 実際の `make up`(containerlab・IOL・FRR はこの環境では動かせません)。
- IOL の最初の設定(`*.partial.cfg`)が入って OSPF の隣接が張れること。
- IOL⇔FRR の `mtu: 1500` が要るかどうか。
- vrnetlab でのイメージ作り(手元の CML の refplat が要ります)。

## 出典

参照日は 2026-12-14 です。

- [vrnetlab: cisco/iol](https://github.com/srl-labs/vrnetlab/tree/master/cisco/iol)(イメージの作り方、ファイル名とタグの表)
- [containerlab: Cisco IOL](https://containerlab.dev/manual/kinds/cisco_iol/)(`type: l2`、IF の名前、管理 IF、`.partial` の設定)
- [containerlab の公式の例: lab-examples/cisco_iol](https://github.com/srl-labs/containerlab/tree/main/lab-examples/cisco_iol)
- [containerlab: FRR](https://containerlab.dev/manual/kinds/frr/) / [inspect](https://containerlab.dev/cmd/inspect/) / [Windows(WSL)](https://containerlab.dev/windows/)
- [Microsoft: WSL の詳細設定(.wslconfig)](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
