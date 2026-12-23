# ニルバーナから containerlab の VyOS を操作する

WSL2 の containerlab で動かす**本物の VyOS** に、ニルバーナの画面(`/vyos`)と AI から
コマンドを送り、結果を見るための仕組みです。VyOS をまねて作ったもの(エミュレーション)ではありません。

![/vyos の画面(偽の VyOS 相手に、変更案 → 承認 → 入れる まで動かしたところ)](images/vyos-containerlab-page.png)

## 全体の絵

```mermaid
flowchart LR
  subgraph PC["Windows の PC"]
    B["ブラウザ<br>http://localhost:8000/vyos"]
    subgraph WSL["WSL2 (Ubuntu)"]
      N["ニルバーナ<br>python app.py"]
      M["AI 用の窓口<br>python -m tools.vyos_mcp"]
      subgraph CL["containerlab (docker)"]
        V1["vy1<br>172.30.36.11"]
        V2["vy2<br>172.30.36.12"]
        V1 ---|eth1| V2
      end
    end
  end
  B --> N
  N -->|"HTTP API (https)<br>show / 設定"| V1
  N -->|"SSH<br>ping・traceroute"| V1
  N --> V2
  M --> V1
  M --> V2
```

- **show で見る**: `show interfaces` などはボタン一つで実行し、すぐ結果が出ます。
- **設定を変える**: いきなりは入れません。「変更案を作る」→ 中身を確かめて「承認」にチェック →「入れる」。
  入れたあとは、増えた行・消えた行と「元に戻すときに入れる行」が出て、「元に戻す」で取り消せます。
- **AI に案を作らせる**: 日本語で頼むと、AI が `set` 行の案を作ります(Groq・Mistral・Ollama のどれかが要ります)。
  案は変更案の欄に入るだけで、入れるのは人の承認のあとです。
- **承認待ち**: AI(MCP)が作った案や「入れてほしい」「戻してほしい」と頼まれた案は、画面の「承認待ち」に出ます。
  AI には装置に入れる道具がありません。入れる・戻すのは人だけです(下の「5. AI から使う」)。
- **操作の記録**: 誰が・どのノードに・何をしたかを `vyos_audit.jsonl` に 1 行ずつ残し、画面の下に出します。

### 守っていること

| 決まり | 理由 |
|---|---|
| 画面から実行できるのは `show`・`ping`・`traceroute` だけ | `configure`・`reboot`・`delete` などを打ち間違えても動かないように |
| 管理用の `eth0`、HTTP API の鍵、SSH・ログインのパスワードは変えない | ニルバーナからつながらなくなるため |
| 設定は「変更案 → 承認 → 入れる」の順 | 人が中身を見てから入れるため |
| AI(MCP)ができるのは案を作って頼むところまで。入れる・戻すのは人だけ | AI が承認の印を自分で付けて入れてしまわないように |
| つなぐ先はプライベートアドレスだけ(既定) | 間違えて外のサーバーに送らないように(`NIRVANA_VYOS_ALLOW` で変更) |
| 画面と記録ではパスワード・鍵を `****` に伏せる | 設定の表示に暗号化したパスワードが入るため |

## WSL2 での使い方

前提: WSL2 の Ubuntu に docker と containerlab(0.67 以降)が入っていること。
このリポジトリを WSL2 側に clone してあること(`git clone https://github.com/w-index-m/nirvana-lab.git`)。

### 1. VyOS のイメージを作る(最初の 1 回)

VyOS は docker イメージが配られていないので、ISO から作ります。VyOS 1.5 系(rolling / stream)の ISO を
VyOS のサイトから取ってきて、同じフォルダで次を実行します(`vyos.iso` は取ってきたファイル名に置き換え)。

```bash
sudo apt-get install -y squashfs-tools
mkdir -p rootfs unsquashfs
sudo mount -o loop vyos.iso rootfs
sudo unsquashfs -f -d unsquashfs/ rootfs/live/filesystem.squashfs
sudo tar -C unsquashfs -c . | docker import - vyos:latest
sudo umount rootfs
docker images vyos      # vyos  latest  … と出れば OK
```

手順が変わっていることがあるので、うまくいかないときは containerlab の公式ドキュメントの
「Kinds → VyOS」のページを見てください。イメージ名を `vyos:latest` 以外にしたときは、
次の手順で `VYOS_IMAGE=<名前>` を付けます。

### 2. ラボを立てる

```bash
cd nirvana-lab
sudo containerlab deploy -t iac/vyos-lab/vyos.clab.yml
# イメージ名を変えたとき: sudo VYOS_IMAGE=vyos:1.5 containerlab deploy -t iac/vyos-lab/vyos.clab.yml
./iac/vyos-lab/inventory.sh
```

`inventory.sh` は次のように表示します(ニルバーナはこのファイルを読んでノードを知ります)。

```
書きました: .../iac/vyos-lab/.netlab/inventory.json
  clab-vyos-vy1  vyosnetworks_vyos  172.30.36.11/24  running
  clab-vyos-vy2  vyosnetworks_vyos  172.30.36.12/24  running
```

VyOS が起動しきるまで 1〜2 分かかります。先に VyOS 側で動いているか確かめるなら:

```bash
docker exec -it clab-vyos-vy1 su - admin      # VyOS の CLI に入る(パスワード admin)
show version
exit
```

### 3. ニルバーナを起動する

```bash
export NIRVANA_VYOS_CA=$PWD/clab-vyos/.tls/ca/ca.pem    # containerlab の証明書(あれば)
NETLAB_AUTH_DISABLE=1 python app.py                       # ログインを省く場合
```

ブラウザで `http://localhost:8000/vyos` を開きます(ログインを省かないときは、先に `http://localhost:8000/`
でログインしておきます)。

`NIRVANA_VYOS_CA` を付けないと、証明書を確かめずにつなぎます(ラボ専用)。画面の上に
「証明書 未確認(ラボ用)」と出ます。

### 4. 画面で確かめる

1. 左の「ノード」に `vy1`・`vy2` が出ます。`vy1` を選んで「つながるか試す」を押すと、
   「HTTP API: つながりました 1.5-… vy1」「SSH: つながりました」と出れば OK です。
2. 「show interfaces」のボタンを押すと、`eth0`(管理)と `eth1` が出ます。
3. 変更案の欄に次を書いて「変更案を作る」→「承認」にチェック →「入れる」:
   ```
   set interfaces ethernet eth1 address '10.10.0.1/24'
   set interfaces ethernet eth1 description 'uplink'
   ```
4. もう一度 `show interfaces` を押すと、`eth1` に `10.10.0.1/24 uplink` が付いています。
5. `vy2` にも `set interfaces ethernet eth1 address '10.10.0.2/24'` を入れ、`vy1` で
   `ping 10.10.0.2` のボタンを押すと応答が返ります(ping は SSH で実行します)。
6. 「元に戻してよい」にチェックして「元に戻す」で、入れた行が消えます。

### 5. AI(Claude など)から使う

MCP の窓口を用意しています。AI に見せる道具は次の 8 つです。**AI には装置に設定を入れる道具がありません。**
AI ができるのは、調べる・変更案を作る・「入れてほしい」と頼むところまでです。

| 道具 | すること |
|---|---|
| `list_devices` | ノードの一覧 |
| `run_show` | show・ping・traceroute を実行 |
| `get_config` | 今の設定(`show configuration commands`、パスワードは伏せる) |
| `propose_config` | 変更案を作る(まだ入れない) |
| `request_apply` | 変更案を「入れてほしい」と頼む(装置には触らない。人の承認待ちになる) |
| `request_rollback` | 入れた変更案を「戻してほしい」と頼む(同じく人の承認待ち) |
| `get_change` | 変更案の今の状態(人が入れたか・戻したか) |
| `get_audit_log` | 操作の記録 |

```mermaid
flowchart LR
  AI["AI(MCP)"] -->|propose_config| P["変更案"]
  AI -->|request_apply| P
  P --> W["承認待ち"]
  H["人"] -->|"/vyos で承認<br>または端末で approve"| W
  W -->|入れる| V["VyOS"]
```

人が承認するのは次のどちらかです。

- ニルバーナの `/vyos` の「承認待ち」を押し、中身を見て「承認」にチェック →「入れる」。
- 端末で次を実行し、表示された中身を見て変更案の ID をもう一度打つ:
  ```bash
  python3 -m tools.vyos_mcp pending              # 承認待ちの一覧
  python3 -m tools.vyos_mcp approve <ID> --save  # 入れる(--save で保存も)
  python3 -m tools.vyos_mcp rollback <ID>        # 戻す
  ```
  キーボードのある端末でだけ動きます(パイプで流し込むと「端末で実行してください」と断ります)。

変更案は `vyos_changes.json`(`NIRVANA_VYOS_CHANGES`)に置き、MCP の窓口とニルバーナで同じものを見ます。
知らない引数(たとえば `device` の書き違いの `node`)・足りない引数・型の違う引数は、黙って無視せず
「使える引数: …」付きのエラーで返します。

**この仕組みで守れる範囲**: Ollama + ollmcp のように、AI が MCP の道具しか使えないとき。
Claude Code のように AI がシェルや HTTP を自由に使える場合は、AI が `/api/vyos/apply` を直接呼ぶことも
できてしまうので、その AI の「コマンドの実行前に確認する」設定(許可の一覧)で止めてください。

Claude Code に登録する例(リポジトリのフォルダで):

```bash
claude mcp add nirvana-vyos -- python -m tools.vyos_mcp
```

### 設定(環境変数)

| 名前 | 既定 | 中身 |
|---|---|---|
| `NIRVANA_VYOS_NODES` | なし | `vy1=172.30.36.11,vy2=172.30.36.12` のように「名前=管理IP」。inventory.json より優先 |
| `NIRVANA_VYOS_INVENTORY` | なし | `containerlab inspect --format json` の結果のファイル。無ければ `iac/vyos-lab/.netlab/inventory.json` などを探す |
| `NIRVANA_VYOS_USER` / `NIRVANA_VYOS_PASSWORD` | `admin` / `admin` | ラボの初期値。変えたらここも変える |
| `NIRVANA_VYOS_API_KEY` | パスワードと同じ | HTTP API の鍵(containerlab の VyOS はパスワードと同じ) |
| `NIRVANA_VYOS_CA` | なし | `clab-vyos/.tls/ca/ca.pem`。無ければ証明書を確かめない |
| `NIRVANA_VYOS_TRANSPORT` | `auto` | `api`(HTTP API だけ)/ `ssh`(SSH だけ)/ `auto`(API を先に、ping・traceroute は SSH) |
| `NIRVANA_VYOS_ALLOW` | プライベートアドレス | つないでよいネットワーク(カンマ区切り) |
| `NIRVANA_VYOS_AUDIT` | `vyos_audit.jsonl` | 操作の記録のファイル |
| `NIRVANA_VYOS_CHANGES` | `vyos_changes.json` | 変更案を置くファイル(MCP の窓口とニルバーナで共有) |
| `NIRVANA_VYOS_TIMEOUT` | `30` | 秒 |

管理ネットワーク `172.30.36.0/24` は、AI コマンドラボ(`iac/ai-command-lab/` の 172.30.30〜35・40。iol-switch は
172.30.33)と重ならないようにしてあります。以前は 172.30.33 で iol-switch とぶつかっていました。
すでに古い定義で立てていた場合は `containerlab destroy` してから立て直し、`./iac/vyos-lab/inventory.sh` を
もう一度実行してください。
PR #97 の `.netlab/inventory.json` も同じ形なので、そちらのラボに VyOS を足した場合も読めます。

## 困ったとき

| 出る文言 | 見るところ |
|---|---|
| `ノード 'vy1' が見つかりません` | `./iac/vyos-lab/inventory.sh` を実行したか。または `NIRVANA_VYOS_NODES` を付ける |
| `HTTP API の鍵が違います` | `NIRVANA_VYOS_PASSWORD` / `NIRVANA_VYOS_API_KEY` |
| `HTTP API につなげません` | VyOS が起動しきっているか(1〜2 分)。`docker ps` で `clab-vyos-vy1` が Up か |
| `SSH でつなげません` | ping・traceroute だけ使えません。show と設定は HTTP API で動きます |
| `つないでよいネットワークではありません` | `NIRVANA_VYOS_ALLOW` に管理ネットワークを足す |
| `AI(Groq・Mistral・Ollama)が見つからない` | AI の鍵か Ollama を用意するか、`set` 行を手で書く |

## 確かめたこと・まだのこと

### 本物の VyOS で確かめた(2026-12-15)

VyOS 公式のコンテナ **VyOS 1.3.0-epa2**(Docker Hub の `vyos/vyos:1.3-epa2`。この環境では Docker Hub が
混んでいたので同じものを `mirror.gcr.io` から取得)を docker で起動し、ニルバーナの API と MCP の窓口から
操作しました。VyOS 1.5 Stream の ISO は、この開発環境から VyOS のサイトに届かず使えていません。

| 試したこと | 経路 | 結果 |
|---|---|---|
| つながるか試す | HTTP API・SSH | ○ 版 `VyOS 1.3.0-epa2`・ホスト名が両方で出る |
| show version / interfaces / ip route / configuration commands | HTTP API・SSH | ○ 本物の出力。設定のパスワード・API の鍵は `****` |
| ping / traceroute | SSH | ○ `2 received, 0% packet loss` |
| 変更案 → 承認なしで入れる | /vyos の API | ○ 「承認(approve)が無いので入れません」で断る |
| 変更案 → 承認して入れる(保存も) | HTTP API・SSH | ○ static route と host-name が入り、`/config/config.boot` にも保存 |
| 元に戻す | HTTP API・SSH | ○ 入れる前の設定に戻る(下の直し 1 のあと) |
| MCP: 知らない引数・`apply_config`・`request_apply` に `approve` | MCP の窓口 | ○ すべて断り、装置は変わらない |
| MCP: `request_apply` → 人が端末で承認 → `get_change` | MCP の窓口と端末 | ○ 頼んだ時点では装置は変わらず、人が ID を打ち直したときだけ入る。パイプからは断る |
| MCP: `request_rollback` → 人が /vyos で戻す | MCP とニルバーナ | ○ ニルバーナの承認待ちに「戻してほしい」と出て、戻すと元どおり |
| わざと断られる変更(next-hop の無い static route) | HTTP API・SSH | ○ VyOS の断りの文がそのまま出る(下の直し 2) |

本物で初めて分かり、直したこと:

1. **元に戻すと VyOS に断られた。** 足した static route を戻すとき、葉の `next-hop` だけを delete していたため、
   VyOS が「next-hop か blackhole が要る」で commit を断った。入れる前に無かった節ごと(例: `protocols static route`)
   delete するようにした。
2. **断られた変更でも一部が入っていた。** VyOS は節ごとに commit するので、`host-name` と壊れた static route を
   一度に入れると、host-name だけ入って static route は断られる。以前はこれを「失敗」とだけ記録して戻せなかった。
   今は入れる前と後の設定を比べ、変わっていれば **partial(一部だけ入った)** として承認待ちに出し、
   「元に戻す」で入れる前の設定に戻せる。
3. **「つながるか試す」で HTTP API が失敗と出た。** `GET /info` は新しめの版にしか無く、1.3 では 404 だった。
   無いときは `show version` とホスト名の読み出しで代わりに調べる。SSH の版も 1 語だけ(`VyOS`)しか
   読めていなかったのを直した。

この開発環境だけの事情で手を入れたところ(WSL2 では要らない見込み、未確認):

- この環境のカーネルに IPv6 が無いため、VyOS の nginx が `[::]` で待ち受けられず HTTP API が上がらなかった。
  コンテナの中の `/usr/share/vyos/templates/https/nginx.default.tmpl` から `listen [::]` の行を消した。
- コンテナには HTTPS の自己署名証明書が無かったので `make-ssl-cert generate-default-snakeoil` で作った。
- `eth0` の設定と dummy インタフェースは、IPv6 と dummy のカーネル機能が無く commit できないので使わなかった。
- 公式の 1.4-rolling(2021-12)のコンテナも試したが、この環境では commit のたびに
  「Failed to generate committed config」になり使えなかった。

まだ確かめていないこと(WSL2 で試してほしいこと):

- VyOS 1.5 Stream(containerlab の `vyosnetworks_vyos`)。1.3 と API の形は同じだったが、1.5 の出力の違いは未確認。
- containerlab の証明書(`NIRVANA_VYOS_CA`)で https の確認が通るか。
- `/vyos` の「承認待ち」の欄の見た目(この環境にブラウザが無く、画面の API と JavaScript の文法だけ確認)。

### ISO が無くても本物の VyOS で試す(WSL2)

containerlab を使わず、VyOS 公式の 1.3 のコンテナで試せます(上で確かめた方法)。

```bash
docker network create --subnet 172.30.36.0/24 vyosnet
docker run -d --name vy1 --hostname vy1 --privileged --network vyosnet --ip 172.30.36.11 \
  -v /lib/modules:/lib/modules:ro vyos/vyos:1.3-epa2 /sbin/init
sleep 40                                     # 起動を待つ
docker exec vy1 make-ssl-cert generate-default-snakeoil --force-overwrite
cat > /tmp/vy.sh <<'X'
#!/bin/vbash
source /opt/vyatta/etc/functions/script-template
configure
set service ssh
set service https api keys id nirvana key admin
commit
save
exit
X
docker cp /tmp/vy.sh vy1:/tmp/vy.sh && docker exec vy1 chmod 755 /tmp/vy.sh
docker exec vy1 sg vyattacfg -c /tmp/vy.sh

# ニルバーナ(リポジトリのフォルダで)。1.3 のログインは vyos / vyos
NIRVANA_VYOS_NODES=vy1=172.30.36.11 NIRVANA_VYOS_USER=vyos NIRVANA_VYOS_PASSWORD=vyos \
NIRVANA_VYOS_API_KEY=admin NETLAB_AUTH_DISABLE=1 python app.py
```

`http://localhost:8000/vyos` で「つながるか試す」が 2 つとも「つながりました」になれば準備完了です。
HTTP API が上がらないときは `docker exec vy1 journalctl -u nginx` を見てください(この開発環境では IPv6 が無いのが原因でした)。
片付けは `docker rm -f vy1 && docker network rm vyosnet`。

### 偽の VyOS で確かめたこと(2026-12-14〜15)

- 自動テスト(`tests/test_vyos_containerlab.py`): show/設定の振り分け、inventory.json の読み方、
  HTTP API に送るフォームの形(`data` と `key`)、鍵違い、変更案 → 承認 → 入れる → 元に戻す、
  VyOS が断ったとき・一部だけ入ったとき、`/info` の無い版、SSH で送るコマンド、画面の API、AI の案(AI はモック)、
  MCP の窓口。偽の VyOS は、本物で分かった振る舞い(値が 1 つの葉は置き換わる・節ごとの commit・`/info` が無い版)を
  まねるようにした。
- 承認の抜け道を塞いだあと: MCP の窓口と端末の承認を本物の別プロセスとして起動して確認。

### 偽の VyOS で試すとき(VyOS が無くても画面を見られる)

```bash
python -m tools.vyos_fake_api --port 18443 &
NETLAB_AUTH_DISABLE=1 NIRVANA_VYOS_NODES=vy1=http://127.0.0.1:18443 python app.py
```

### 記録(偽の VyOS 相手、2026-12-14)

```
$ curl -s localhost:8010/api/vyos/check?node=vy1
{"ok":true,"node":"vy1","host":"http://127.0.0.1:18443",
 "api":{"ok":true,"version":"1.5-stream-2025-Q2 (fake)","hostname":"vy1"},
 "ssh":{"ok":false,"error":"SSH でつなげません(SSHException: Error reading SSH protocol banner)"}}

$ curl -s -X POST localhost:8010/api/vyos/show -d '{"node":"vy1","command":"show version"}'
{"ok":true,"node":"vy1","command":"show version","via":"api",
 "output":"Version:          VyOS 1.5-stream-2025-Q2 (fake)\nRelease train:    current\nHostname:         vy1"}

$ curl -s -X POST localhost:8010/api/vyos/show -d '{"node":"vy1","command":"configure"}'
{"ok":false,"error":"この画面から実行するのは show・ping・traceroute だけです"}

$ curl -s -X POST localhost:8010/api/vyos/propose \
    -d '{"node":"vy1","lines":["set service https api keys id x key y","delete interfaces ethernet eth0"]}'
{"ok":true,"change":{"id":"37ae889029","node":"vy1","lines":[],
 "rejected":[{"line":"set service https api keys id x key y","reason":"HTTP API の鍵は変えません"},
             {"line":"delete interfaces ethernet eth0","reason":"管理用の eth0 は変えません(つながらなくなるため)"}], ...}}

$ curl -s -X POST localhost:8010/api/vyos/apply -d '{"change_id":"2626c89528"}'
{"ok":false,"error":"承認(approve)が無いので入れません"}

$ curl -s -X POST localhost:8010/api/vyos/ai_propose -d '{"node":"vy1","request":"eth1 に説明を"}'
{"ok":false,"error":"AI(Groq・Mistral・Ollama)が見つからないので案を作れません。set 行を手で書いてください"}
```

(`-H 'Content-Type: application/json'` は省略して書いています。)

## ファイル

| ファイル | 中身 |
|---|---|
| `engine/vyos_client.py` | VyOS への接続(HTTP API・SSH)、変更案・承認・元に戻す、記録 |
| `static/vyos.html` / `app.py` の `/api/vyos/*` | 画面と API |
| `tools/vyos_mcp.py` | AI 用の窓口(MCP、標準入出力) |
| `tools/vyos_fake_api.py` | 試験用の偽の VyOS(HTTP API だけ) |
| `iac/vyos-lab/vyos.clab.yml` / `inventory.sh` | containerlab のラボとノード一覧の作成 |
| `tests/test_vyos_containerlab.py` | テスト 55 件 |
