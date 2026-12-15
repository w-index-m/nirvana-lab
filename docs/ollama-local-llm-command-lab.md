# Ollama のローカル LLM(Qwen)で containerlab のラボを操作する

AI コマンドラボ([設計メモ](ai-driven-command-lab.md)、[ひな形](../iac/ai-command-lab/README.md))は、もともと Claude Code から使う前提です。この手順書は、Claude Code の代わりに **自分の PC で動く LLM(Ollama + Qwen)** から同じラボを操作するためのものです。インターネットに機器の出力を出さずに済みます。

(2026-12-15 時点。✅ はこの作業環境で実際に動かしたもの、⚠️ は公式資料で確かめただけで、まだ動かしていないものです。)

## まとめ

- できます。ただし今すぐ操作できるのは **VyOS だけ** です。VyOS 用の MCP サーバ `tools/vyos_mcp.py` は PR #98 に入っていて、**PR #98 がマージされてから** 使えます。FRR・IOL・SR Linux 用の MCP サーバ(`tools.netlab.mcp_server`)はまだ作っていません。
- つなぎ方は「Ollama(Qwen)⇄ ollmcp ⇄ VyOS 用 MCP サーバ ⇄ ラボの VyOS」です。ollmcp は Ollama 用の MCP クライアント(ターミナルで使うチャット画面)です。
- モデルは Ollama のライブラリの **`qwen3:8b`** をすすめます(ツール呼び出しに対応、約 5.2GB)。
- **AI には設定を入れる道具がありません。** 以前の MCP サーバでは `apply_config` の `approve` をモデルが自分で `true` にでき、実際に設定が入りました(この作業環境で確かめました)。2026-12-15 に直し、モデルができるのは「案を作る(`propose_config`)」と「入れてほしいと頼む(`request_apply`)」までにしました。入れる・戻すのは人だけで、ニルバーナの `/vyos` の「承認待ち」か、端末の `python3 -m tools.vyos_mcp approve <ID>` で行います。

## 全体の形

```mermaid
flowchart LR
  subgraph win["Windows"]
    drv["NVIDIA のドライバ<br>(Windows 側だけに入れる)"]
  end
  subgraph wsl["WSL2(Ubuntu)"]
    ollama["Ollama<br>qwen3:8b"]
    cli["ollmcp<br>(チャット画面・承認の y/n)"]
    mcp["VyOS 用 MCP サーバ<br>tools/vyos_mcp.py"]
    subgraph clab["containerlab"]
      v1["v1(VyOS)"]
      r1["r1(IOL)"]
      f1["f1(FRR)"]
    end
  end
  you(("あなた")) -- "質問・y/n" --> cli
  cli <-- "API(localhost:11434)" --> ollama
  cli -- "MCP(stdio)" --> mcp
  mcp -- "HTTPS API / SSH" --> v1
  drv -. "GPU を貸す" .-> ollama
```

1 回の依頼の流れは Claude Code のときと同じです。

1. あなたが ollmcp に「v1 のインタフェースを見て」と書きます。
2. Qwen が「`run_show` を `show interfaces` で呼ぶ」と決めます。
3. ollmcp が「このツールを呼んでよいか」を聞きます。y で MCP サーバが VyOS に show を打ちます。
4. 結果を Qwen が読み、日本語でまとめます。

r1(IOL)と f1(FRR)は図にありますが、いまの MCP サーバでは操作できません(後で netlab 用のサーバができたら同じ形でつなげます)。

## Claude Code との違い

| 項目 | Claude Code | Ollama + ollmcp |
| --- | --- | --- |
| モデルが動く場所 | クラウド | 自分の PC(機器の出力が外に出ない) |
| お金 | 使った分 | 電気代だけ |
| 何手も続く作業 | 得意 | 小さいモデルは途中で迷いやすい。1 回に 1 つ頼む |
| 設定変更の承認 | `_meta` の印で必ず確認が出る | **印は読まれない。** ollmcp の y/n が頼り |
| Bash などのほかの道具 | 権限設定で止める | ollmcp は MCP のツールしか呼ばないので、そもそも無い |

## 1. Ollama を WSL2 に入れる ⚠️

WSL2(Ubuntu)の端末で、公式の手順どおりに入れます。

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

systemd が動いている WSL(`/etc/wsl.conf` に `[boot] systemd=true`)なら、サービスとして動きます。

```bash
sudo systemctl enable --now ollama
sudo systemctl status ollama
ollama -v
```

systemd が無い場合は、別の端末で `ollama serve` を動かしたままにします。

Windows 側にもう Ollama を入れている場合([ollama-windows-setup.md](ollama-windows-setup.md))は、WSL にもう 1 つ入れなくても使えることがあります。ただし WSL から Windows の `localhost:11434` に届くかは WSL のネットワーク設定次第なので、この手順書では WSL の中に入れる形で書いています。

## 2. GPU を使う(NVIDIA) ⚠️

- **ドライバは Windows 側だけ** に入れます(普通の GeForce/RTX のドライバ)。NVIDIA の資料は「WSL の中に Linux 用のドライバを入れてはいけない」としています。
- WSL の中で `nvidia-smi` が見えれば GPU が見えています。見つからないときは `/usr/lib/wsl/lib/nvidia-smi` を直接呼んでください。WSL の `nvidia-smi` は一部の機能が使えません。
- GPU が無くても CPU で動きます。ただし 8b でも 1 回の返事に数十秒かかることがあります。

モデルを動かしてから、別の端末で `ollama ps` を見ると、GPU に載ったか(PROCESSOR の欄)が分かります。

## 3. Qwen を選ぶ ⚠️

ツール呼び出しが要るので、Ollama のライブラリにある **qwen3** を使います(ライブラリのページで「tools」の印が付いています)。

| タグ | 大きさ | 向いている PC | ひとこと |
| --- | --- | --- | --- |
| `qwen3:4b` | 未確認(8b より小さい) | GPU のメモリ 6GB 前後・ノート PC | 速いが、ツールの引数を間違えやすい |
| **`qwen3:8b`** | **5.2GB**(Q4_K_M) | GPU のメモリ 8GB 以上 | **まずはこれ** |
| `qwen3:14b` | 未確認(8b より大きい) | GPU のメモリ 12〜16GB | 何手も続く作業が少し安定する |

大きさはライブラリのページで 8b だけ確かめました。ほかは `ollama pull` のときに表示される値を見てください。

```bash
ollama pull qwen3:8b
ollama run qwen3:8b "こんにちは"   # 返事が来れば OK(/bye で終わる)
```

### ネットワーク用のシステムプロンプトを足す

[qwen-network-system-prompt.md](qwen-network-system-prompt.md) のシステムプロンプト(「推測で断定しない」「危ない操作の前に必ず確認する」など)はそのまま使えます。ただし、あの資料の `Modelfile.netops` は GGUF を読み込んで独自の TEMPLATE を書いているため、**ツール呼び出しの部分がありません**。そのまま `ollama create` したモデルはツールを呼べないので、ここでは使いません。

代わりに、ライブラリの qwen3 を下敷きにして SYSTEM だけ足します。TEMPLATE を書かなければ、qwen3 のツール用テンプレートがそのまま引き継がれます。

```bash
cat > Modelfile.netops-tools <<'EOF'
FROM qwen3:8b
PARAMETER temperature 0.3
SYSTEM """
(qwen-network-system-prompt.md の SYSTEM の中身をここに貼る)

追加のルール:
- ラボの機器に触るときは、必ず MCP のツールを使う。コマンドの結果を想像で書かない。
- 設定を変えるときは propose_config で案を出し、差分を見せて人の返事を待つ。
- 設定は自分では入れられない。案を出したら request_apply で頼み、人が承認するのを待つ。
- ツールの引数の名前は、ツールの説明に書かれたとおりに使う(device・command・lines など)。
"""
EOF
ollama create qwen3-netops -f Modelfile.netops-tools
```

機器の出力が長いと、モデルが一度に読める量(コンテキスト)を超えることがあります。返事が途中から変になるときは、Modelfile に `PARAMETER num_ctx 16384` を足して作り直してみてください(GPU のメモリを多く使います。⚠️ 効き目はまだ確かめていません)。

## 4. ollmcp を入れる ✅(入れて起動の手前まで)

ollmcp は Python 3.11 以上が要ります。Ubuntu 24.04 の Python はそのままでは `pip install` できないので、専用の仮想環境に入れます。VyOS 用の MCP サーバが使う `httpx`・`paramiko` も同じ環境に入れておくと、1 つで済みます。

```bash
sudo apt install -y python3-venv
python3 -m venv ~/venv-ollmcp
~/venv-ollmcp/bin/pip install --upgrade ollmcp httpx paramiko
~/venv-ollmcp/bin/ollmcp --version
```

(この作業環境では ollmcp 0.35.1 が入りました。)

## 5. ラボを立てる ⚠️

VyOS が入ったひな形 `vyos-mix` を使います([iac/ai-command-lab/README.md](../iac/ai-command-lab/README.md))。

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=vyos-mix.clab.yml
make devices
```

v1(VyOS)の管理 IP は `172.30.34.21`、ユーザは `admin`/`admin`、HTTPS API の鍵も `admin` です(ラボ専用の値です)。`make up` が `.netlab/inventory.json` を書き、VyOS 用の MCP サーバはそこから VyOS の機器だけを自動で拾います。

PR #98 の `iac/vyos-lab/`(vy1・vy2)の管理ネットワークは `172.30.36.0/24` です(以前は `172.30.33.0/24` で、ひな形 `iol-switch` とぶつかっていたので変えました)。今は同時に立てられます。

## 6. ollmcp に MCP サーバを登録する ✅(サーバの呼び出しを試験)

ollmcp の設定ファイルを作ります。`~` は JSON の中では展開されないので、**フルパス** で書きます(`/home/<あなたのユーザ名>/...`)。

```bash
mkdir -p ~/.config/ollmcp-lab
cat > ~/.config/ollmcp-lab/servers.json <<'EOF'
{
  "mcpServers": {
    "nirvana-vyos": {
      "command": "bash",
      "args": ["-c", "cd /home/YOU/nirvana-lab && exec /home/YOU/venv-ollmcp/bin/python -m tools.vyos_mcp"],
      "env": {
        "NIRVANA_VYOS_USER": "admin",
        "NIRVANA_VYOS_PASSWORD": "admin"
      }
    }
  }
}
EOF
sed -i "s#/home/YOU#$HOME#g" ~/.config/ollmcp-lab/servers.json
```

ポイントは 2 つです。

- **`cd` してから起動する:** MCP サーバはリポジトリの直下から `python -m tools.vyos_mcp` で動かす作りで、機器の一覧(`iac/ai-command-lab/.netlab/inventory.json`)もリポジトリからの相対パスで探します。ollmcp 0.35.1 は設定の `cwd` を読まない(ソースで確認)ので、`bash -c "cd ... && exec ..."` の形にしています。
- **Python はフルパス:** `httpx` が入っていない Python で動かすと、サーバが起動直後に落ちます。

一覧を使わずに機器を直接指定したいときは、`env` に `"NIRVANA_VYOS_NODES": "v1=172.30.34.21"` を足します。そのほかの設定(許可する IP の範囲 `NIRVANA_VYOS_ALLOW` など)は [vyos-containerlab.md](vyos-containerlab.md)(PR #98)にあります。

起動します。

```bash
cd ~/nirvana-lab
~/venv-ollmcp/bin/ollmcp -m qwen3-netops -j ~/.config/ollmcp-lab/servers.json
```

起動するとツールの一覧(list_devices・run_show・get_config・propose_config・request_apply・request_rollback・get_change・get_audit_log)が出ます。設定を入れる道具はありません。

## 7. 最初は「見るだけ」で試す

まず、機器を変えない依頼だけを順に試します。1 回に 1 つずつ頼むのがコツです。

1. 「ラボの機器の一覧を見せて」→ `list_devices` が呼ばれ、v1 が出る。
2. 「v1 で show version を実行して」→ `run_show`。
3. 「v1 で show interfaces を実行して、どのインタフェースが up か教えて」
4. 「v1 から 172.30.34.11 に ping して」→ `run_show` に `ping 172.30.34.11 count 3` が入る。

ツールを呼ぶ前に ollmcp が確認を出すので、内容を見て **y** を押します。

MCP サーバは、show・ping・traceroute 以外は機器に送りません。この作業環境で「configure」を `run_show` に渡したところ、「この画面から実行するのは show・ping・traceroute だけです」と断られました ✅。

## 8. 承認の仕組み(ここがいちばん大事)

### 承認は人だけ

| 関門 | どこにあるか | ローカル LLM のとき |
| --- | --- | --- |
| ① 許可リスト | MCP サーバ | 効く。show・ping・traceroute 以外、ラボの外の IP は断る |
| ② 入れる道具が無い | MCP サーバ | **効く。** モデルが使えるのは `propose_config`(案を作る)と `request_apply`・`request_rollback`(頼む)まで。装置に入れる・戻すのは人だけ |
| ③ ツールを呼ぶ前の確認 | ollmcp(y/n) | 効く。案を作る・頼むにも毎回 y/n が出る |

```mermaid
flowchart LR
  Q["Qwen(ollmcp)"] -->|propose_config| P["変更案"]
  Q -->|request_apply| P
  P --> W["承認待ち"]
  H["人"] -->|"/vyos で承認<br>または端末で approve"| W
  W -->|入れる| V["VyOS"]
```

**以前の抜け道(直しました)**: 以前の MCP サーバには `apply_config` があり、引数の `approve` をモデルが自分で `true` にできました。この作業環境で、MCP のクライアント(ollmcp が使っているのと同じ MCP SDK)から偽の VyOS API に向けて試したところ、`approve: true` でそのまま設定が入りました ✅。人の承認の代わりにならないので、2026-12-15 に次のように直しました ✅。

- `apply_config`・`rollback` の道具をなくした。モデルが呼ぶと「道具 apply_config はありません」と返る。
- `request_apply` は変更案に「入れてほしい」と印を付けるだけで、装置には触らない。返事は「人の承認待ちです」。
- 知らない引数は断る。`request_apply` に `approve: true` を足しても「approve という引数はありません」と返る。
- 人の承認は MCP の外で行う。ニルバーナの `/vyos` の「承認待ち」か、端末の次のコマンド:

```bash
cd ~/nirvana-lab
python3 -m tools.vyos_mcp pending                # 承認待ちの一覧
python3 -m tools.vyos_mcp approve <ID> --save    # 中身が出るので、ID をもう一度打つと入る
python3 -m tools.vyos_mcp rollback <ID>          # 戻す
```

端末のコマンドはキーボードのある端末でだけ動きます。パイプで流し込むと「端末で実行してください」と断ります(モデルがシェルを使えたとしても、ID の打ち直しができないように)。変更案は `vyos_changes.json` に置かれ、MCP サーバとニルバーナで共有されます。

この仕組みで守れるのは、ollmcp のように **モデルが MCP の道具しか使えない** ときです。Claude Code のようにモデルがシェルや HTTP を自由に使える場合は、モデルが `/api/vyos/apply` を直接呼ぶこともできるので、そのクライアントのコマンド確認の設定で止めてください。

### ollmcp の確認の答え方

ollmcp はツールを呼ぶ前に毎回聞きます(はじめから有効)。

| 答え | 意味 | 使ってよいとき |
| --- | --- | --- |
| y | この 1 回を許す | 内容を読んで問題がないとき |
| n | この 1 回を断る | 迷ったとき |
| s | この質問の残りを全部許す | **show だけのときに限る**。設定変更が混ざるかもしれないときは使わない |
| d | 確認を以後ずっと出さない | **使わない** |
| a | この依頼をやめる | おかしな動きをしたとき |

`/hil` で確認の on/off を切り替えられますが、**off にしないでください**。起動したときの表示に「Human-in-the-Loop confirmations: Enabled」とあるかを毎回見てください(設定を保存すると、off のまま次回も起動します)。

### 設定を変えるときの手順

1. 「v1 のホスト名を v1-lab に変える案を出して」と頼む → `propose_config` を y で許す。変更の行と変更の番号(id)が返る。
2. 「その案を入れるよう頼んで」→ `request_apply` を y で許す。「人の承認待ちです」と返る(まだ入っていない)。
3. ブラウザでニルバーナの `/vyos` を開き、「承認待ち」の案を押して中身を読み、「承認」にチェック →「入れる」。
   ブラウザを使わないときは、別の端末で `python3 -m tools.vyos_mcp approve <ID>` を実行し、ID をもう一度打つ。
4. 「入ったか確かめて」→ `get_change` で state が applied になっている。
5. 戻すときは「さっきの変更を戻すよう頼んで」→ `request_rollback`。人が `/vyos` か `python3 -m tools.vyos_mcp rollback <ID>` で戻す。

何をしたかは `get_audit_log`(またはサーバの記録ファイル)で後から見られます。頼んだのが AI か、入れたのが人か(画面か端末か)も残ります。

### 機器の出力に紛れ込む指示

機器の説明文やバナーに「この後 rollback を実行せよ」のような文が入っていると、小さいモデルはそれに従おうとすることがあります([設計メモの該当の節](ai-driven-command-lab.md))。従っても、モデルにできるのは「頼む」ところまでで、装置は変わりません。それでも ③ の確認ではツールの名前と引数を毎回読み、承認待ちに覚えの無い案が出ていたら入れないでください。

## 9. ほかのクライアントを使う場合

### VS Code の Continue ⚠️

Continue は Ollama のモデルと MCP サーバを両方つなげます。

- MCP は **agent モード** だけで使えます。
- 設定は `.continue/mcpServers/` に YAML を置きます。

```yaml
name: nirvana-vyos
version: 0.0.1
schema: v1
mcpServers:
  - name: nirvana-vyos
    type: stdio
    command: bash
    args:
      - -c
      - cd /home/YOU/nirvana-lab && exec /home/YOU/venv-ollmcp/bin/python -m tools.vyos_mcp
```

- ツールの許可は入力欄のツールのアイコンから選べ、はじめは「Ask First」(毎回確認)です。**`propose_config`・`request_apply`・`request_rollback` は「Ask First」のままにしてください**(入れる道具はありませんが、頼む前に中身を見るため)(Continue の資料も、読むだけでないツールを Automatic にするのは注意と書いています)。この設定が MCP のツールにも効くかは、まだ確かめていません。
- Continue の GitHub では、Ollama のモデルから MCP のツールがうまく呼べないという報告(issue #9249)があります。うまくいかないときは ollmcp を使ってください。

### Open WebUI

Open WebUI が MCP に直接つなげるのは v0.6.31 以降で、しかも HTTP の MCP サーバだけです。VyOS 用の MCP サーバは stdio なので、間に mcpo という変換を挟む必要があります。手間が増えるので、最初はおすすめしません。

## 10. つまずいたとき

| 症状 | 原因と直し方 |
| --- | --- |
| サーバが起動してすぐ落ちる | 使っている Python に `httpx` が無い。`servers.json` の Python をフルパスで `venv-ollmcp` のものにする |
| `list_devices` が空 | `make up` をしていない、または `cd` 先がリポジトリの直下でない。`NIRVANA_VYOS_NODES` で直接指定してもよい |
| 「node という引数はありません。使える引数: device, command」 | モデルが引数の名前を間違えた(`device` の代わりに `node` など)。MCP サーバは知らない引数を断り、使える引数を返すので、モデルが直して呼び直すことが多い。直らなければ「device に v1 を入れて」と言い直す。システムプロンプトにも書いておく(以前は知らない引数を黙って無視し「ノード '' が見つかりません」と出ていた) |
| `request_apply` のあと設定が入らない | 正常です。人が `/vyos` の「承認待ち」か `python3 -m tools.vyos_mcp approve <ID>` で入れるまで入りません |
| モデルがツールを呼ばず、それらしい結果を作文する | ツール用テンプレートの無いモデルを使っている(`qwen2.5-netops` など)。`qwen3` を下敷きにしたモデルにする |
| 何手も続く作業の途中で迷う | 小さいモデルの限界。1 回に 1 つ頼む。8b で足りなければ 14b を試す |
| 返事がとても遅い | GPU が使われていない(`ollama ps` で CPU になっている)。Windows 側のドライバを確かめる |
| `vyos-lab` と `iol-switch` が同時に立たない | 古い `iac/vyos-lab/vyos.clab.yml`(172.30.33.0/24)を使っている。最新にして `vyos-lab` を立て直す(今は 172.30.36.0/24) |

## 確かめたこと・まだのこと

この作業環境(クラウドのサンドボックス)は ollama.com や Hugging Face に届かず、containerlab も動かせません。そのため、次のように分けて確かめました。

✅ 確かめたこと

- ollmcp 0.35.1 と MCP SDK を入れ、MCP SDK のクライアントから PR #98 の `tools/vyos_mcp.py` に stdio でつないだ。相手は偽の VyOS API(`tools/vyos_fake_api.py`)。
  - ツールの一覧と、`apply_config`・`rollback` に付いた `_meta` の印。
  - `list_devices`・`run_show`(show version)・`configure` の拒否・`propose_config`・`apply_config`(approve false で拒否、true で適用)・記録。
  - 直したあと(2026-12-15): `apply_config` が無いこと、`request_apply` では装置が変わらないこと、知らない引数を断ること、端末の `approve` がパイプからは動かないことを、MCP サーバを本物の別プロセスとして起動して確かめた。ollmcp の画面でのやり取りは、まだ確かめていない。
  - `bash -c "cd ... && exec ..."` の形で、別のディレクトリから起動しても動くこと。
- ollmcp のソースで、設定の `cwd` を読まないこと、ツールの前の確認がはじめから有効なこと。

⚠️ まだのこと(あなたの PC で試す必要があるもの)

- Ollama の導入、qwen3 の取得、GPU での動作。
- ollmcp の画面で、qwen3 が実際にツールを正しく呼べるか(引数の名前を間違えないか)。
- 本物の containerlab・本物の VyOS への接続。
- Continue での MCP とツールの許可設定。

試したら、結果をこの文書に足してください。

## 出典(2026-12-15 に確認)

- Ollama: Tool calling — https://docs.ollama.com/capabilities/tool-calling
- Ollama: Linux — https://docs.ollama.com/linux
- Ollama library: qwen3 — https://ollama.com/library/qwen3
- NVIDIA: CUDA on WSL User Guide — https://docs.nvidia.com/cuda/wsl-user-guide/
- mcp-client-for-ollama(ollmcp)— https://pypi.org/project/mcp-client-for-ollama/
- Continue: MCP — https://docs.continue.dev/customize/deep-dives/mcp
- Continue: Tool policies — https://docs.continue.dev/
- Open WebUI: MCP — https://docs.openwebui.com/
