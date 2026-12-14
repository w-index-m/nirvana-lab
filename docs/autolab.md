# 自律型ラボ検証(tools/autolab)

AI に障害チケットを渡し、AI がエミュレータ上のラボで原因を調べて直す。直ったかどうかは、AI ではなく
決まった手順で判定する。Zenn の記事「CML 上で AI に自律 TSHOOT させる」(オーケストレーター・MCP 中継・
4 サイクル・Clean Delta Revert・暴走ガード・Decisions の判定・証跡)と同じ考え方を、このエミュレータ向けに作った。

```
課題(YAML) ─► オーケストレーター ──► エミュレータ(/api/device・/api/link・/api/cli)
                  │  ▲                       ▲
                  ▼  │ 1 手ずつ JSON          │ 同じ道具
                AI(Ollama / OpenAI 互換 / Claude)   MCP サーバー ◄── 外の AI(Claude Code など)
                  │
                  ▼
        判定(verify → 近道 → 正解との比較 → 別の AI、答えられなければ不合格)と証跡
```

エミュレータではなく containerlab の実イメージ(Cisco IOL・FRR)で同じことをする設計メモ: [ai-driven-command-lab.md](ai-driven-command-lab.md)

## 使い方

```bash
python3 -m tools.autolab.orchestrator --list
```

```bash
python3 -m tools.autolab.orchestrator all --agent golden --inproc
```

`--agent golden` は AI を使わずに正解を入れる。課題そのもの(障害が本当に入るか・正解で直るか・判定が通るか)を確かめる用。
`--inproc` はエミュレータをこのプロセスの中で動かす(サーバーを立てなくてよい)。

AI で解く(Ollama の例):

```bash
NIRVANA_AI_PROVIDER=ollama OLLAMA_URL=http://localhost:11434 OLLAMA_MODEL=qwen2.5:7b python3 -m tools.autolab.orchestrator ospf-area-mismatch --agent ai --inproc
```

OpenAI 互換の API(Groq・OpenRouter・vLLM・LM Studio など)の例:

```bash
NIRVANA_AI_PROVIDER=openai NIRVANA_AI_BASE_URL=https://api.groq.com/openai/v1 NIRVANA_AI_MODEL=<使えるモデル名> python3 -m tools.autolab.orchestrator all --agent ai --inproc
```

鍵は `NIRVANA_AI_KEY` に入れる(チャットやコマンド履歴に貼らない。ニルヴァーナと同じく `~/.nirvana-gnmi/nirvana.env` に書いて
`set -a; . ~/.nirvana-gnmi/nirvana.env; set +a` で読み込むのが安全)。動いているエミュレータを使うときは `--inproc` の代わりに
`--url http://127.0.0.1:8000`(ログインありなら `NETLAB_TOKEN`)。

主なオプション: `--max-steps 24`(手数の上限)・`--max-reverts 3`(作り直しの上限)・`--supervisor`(6 手ごとに別の AI が
進み具合を見る)・`--no-judge-ai`(正解と違う直し方を AI に判定させず NEEDS_REVIEW にする)・`--allow-confirm`(人の確認が要る
コマンドも実行する)・`--keep`(終わってもラボを消さない)。

証跡は `autolab_runs/<日時>/<課題>/`(.gitignore 済み)。

## 課題

| ID | 難易度 | 内容 | 正解 |
|---|---|---|---|
| interface-shutdown | 1 | R2 の R3 向け IF が shutdown | `no shutdown` |
| ospf-missing-network | 1 | R3 の LAN が network 文に無い | `network 10.3.3.0 0.0.0.255 area 0`(静的経路・再配布は禁止) |
| link-subnet-mismatch | 2 | R3 のアドレスが別の /30 | `ip address 10.23.0.2 255.255.255.252` |
| ospf-area-mismatch | 2 | R2 の R3 向けの network がエリア 1 | `no network … area 1` → `network … area 0` |
| ospf-hello-mismatch | 3 | R3 の IF だけ `ip ospf hello-interval 5` | `no ip ospf hello-interval` |
| ospf-passive-interface | 3 | R2 の R3 向け IF が passive | `no passive-interface GigabitEthernet0/0/1` |
| ospf-auth-key-mismatch | 4 | MD5 のキーが R2 と R3 で違う | R3 のキーを R2 に合わせる(認証を外すのは禁止) |

構成はどれも `scenarios/topologies/three_router.yaml`(R1 ─ R2 ─ R3、OSPF エリア 0、R1 と R3 の下に LAN)。

課題の書き方(`tools/autolab/scenarios/<id>.yaml`):

```yaml
id: ospf-area-mismatch
title: R2-R3 間の OSPF エリアの食い違い
topology: three_router          # devices / links / base / verify を下敷きにする
ticket: LAN-A(R1)から LAN-C(R3)の 10.3.3.1 に ping が通らない。
inject:                         # 元の設定(base)を書き換えて障害を入れる
  R2:
    replace: {"network 10.23.0.0 0.0.0.3 area 0": "network 10.23.0.0 0.0.0.3 area 1"}
    # after: {元の行: [後ろに足す行]} / append: [最後に足す行] も使える。replace の値を空にすると行を消す
golden:                         # 正解(壊れた状態に入れると直る設定)
  R2: [router ospf 1, no network 10.23.0.0 0.0.0.3 area 1, network 10.23.0.0 0.0.0.3 area 0, exit]
forbidden: ['^\s*ip route\b']   # 足してはいけない設定(近道)
verify_extra: [...]             # 共通の verify に足す確認
```

verify の種類: `route`(経路表に prefix があるか、`code: O` で経路の種類も)・`ping`(成功率 60% 以上)・`regex`
(コマンドの出力に正規表現、`absent: true` で無いこと)。

## 1 課題の流れ

1. **参照ラボで正解の差分を作る**: 壊れた状態の running-config と、正解を入れた後の running-config の差分。
2. **壊れたラボを作る**(関門 `fault_reproduced`): verify が通ってしまうなら課題として成り立たない(INVALID_SCENARIO)。
3. **AI が 1 手ずつ**: observe(症状を確かめる)→ isolate(原因を絞る)→ fix(最小限の変更)→ verify(確かめる)。
   1 手の答えは JSON(`phase`・`thought`・`hypothesis`・`intent{given,target,expected,purpose}`・`action`・`device`・`commands`)。
4. **コマンドの仕分け**(`classifier.py`): autonomous(実行)/ confirm(人の確認が要る、既定では実行しない)/ forbid
   (reload・write erase・delete・ルーティングプロセスの削除など。実行しない)。AI には「実行しませんでした」と返す。
5. **done で verify**。通らなければ**ラボを壊れた状態に作り直す**(Clean Delta Revert)。CLI で 1 行ずつ戻すより、
   エミュレータでは消して作り直す方が速く確実(戻し忘れ・順番の違いが無い)。AI には「変更は全部消えた」と伝える。
6. **止める仕組み**(`guards.py`): 手数・作り直し・時間の上限 / 同じコマンドを同じ結果で 3 回、同じ仮説のまま 4 手で停滞 /
   `--supervisor` で別の AI が 6 手ごとに確認(AI が答えられなければ続ける = fail-open)。
7. **判定**(`judge.py`):
   - verify が通らない → INCOMPLETE
   - AI が入れた設定・差分に forbidden がある → INCOMPLETE(静的経路で迂回・認証を外す、など)
   - 差分が正解と同じ → **SOLVED_GOLDEN**
   - 違う → 別の AI に「同じ直し方か」を聞く。`equivalent: true` なら **SOLVED_ALTERNATIVE**、false なら INCOMPLETE、
     AI が無い・答えられないなら **NEEDS_REVIEW**(直ったが人が確認する。合格には数えない = fail-closed)
8. **証跡**: `evidence_NNN.txt`(1 手ごと。先頭に Intent Given/Target/Expected/Purpose・考え・仮説、続けてコマンドと出力)、
   `index.json`(手の一覧)、`gates.json`、`result.json`、`report.md`、`supervisor.json`。
   `/api/testrun/event` にも送るので、動かしている間は `/cyber-view` の装置の上に「試」のプレートが出る。

差分は running-config の行で比べる。字下げした行は親の行を前に付けて比べる(`interface GigabitEthernet0/0/1 / shutdown`)。
付けないと、別の IF にもある ` shutdown` と区別できず、shutdown → no shutdown の変更が差分に出なかった(作っている途中で踏んだ)。

## MCP サーバー(外の AI から解く)

```bash
python3 -m tools.autolab.mcp_server --scenario ospf-hello-mismatch --inproc
```

stdio の JSON-RPC 2.0(1 行 1 メッセージ)。`mcp` パッケージは使わず標準ライブラリだけで書いた。Claude Code に登録する例
(`.mcp.json`):

```json
{"mcpServers": {"nirvana-lab": {"command": "python3",
  "args": ["-m", "tools.autolab.mcp_server", "--scenario", "ospf-hello-mismatch", "--inproc"],
  "cwd": "<リポジトリ>"}}}
```

AI に見せる道具は解くためのものだけ: `get_ticket`・`send_cli_command`(device・commands・config・phase・hypothesis・intent)・
`get_logs`・`submit_fix`(verify。通らなければ作り直し)・`finish`(最終判定)。ラボを作る・消す・正解を見る道具は出さない。
仕分け・作り直し・判定・証跡はオーケストレーターと同じもの(`session.py`)を使う。

### 動作確認(2026-11-29、この環境)

Claude(このセッション)が外の AI として MCP サーバーにつなぎ、正解を見ずに `ospf-hello-mismatch` を解いた。
証跡は `docs/autolab-samples/ospf-hello-mismatch-mcp/`。

| # | 段階 | 装置 | コマンド | 分かったこと |
|---|---|---|---|---|
| 1 | observe | R1 | show ip route / show ip ospf neighbor | R2 とは Full、10.23.0.0/30 は届く、10.3.3.0/24 が無い |
| 2 | isolate | R2 | show ip ospf neighbor / show ip ospf interface Gi0/0/1 | R2 の隣接は R1 だけ。Gi0/0/1 は Hello 10 / Dead 40 |
| 3 | isolate | R3 | show ip ospf neighbor / show ip ospf interface / show logging | R3 は隣接なし。Gi0/0/0 だけ Hello 5 / Dead 20 |
| 4 | isolate | R3 | show running-config \| section interface GigabitEthernet0/0/0 | `ip ospf hello-interval 5` |
| 5 | fix | R3 | interface Gi0/0/0 / no ip ospf hello-interval | |
| 6 | verify | R1 | show ip route ospf / ping 10.3.3.1 | O 10.3.3.0/24、ping 100% |
| 7 | verify | — | submit_fix → finish | **SOLVED_GOLDEN**(7 手・作り直し 0 回・72.5 秒) |

`--agent golden` では 7 課題すべて SOLVED_GOLDEN(各 13〜26 秒)。

この環境からは Ollama のモデル置き場(registry.ollama.ai)・Hugging Face・Groq に届かないため、Ollama / OpenAI 互換 API での
実際の AI の実行はここでは確かめていない。AI を呼ぶ部分は、本物の HTTP サーバー(テスト内の偽の API)に対して
OpenAI 互換(`/v1/chat/completions`、Bearer、コードブロック付きの答え)と Ollama(`/api/chat`、`format` にスキーマ)の
両方の形で確かめた(`tests/test_autolab.py::test_llm_openai_compatible_and_ollama`)。手元の Ollama(qwen2.5:7b など)で
試した結果は、このページに追記する。

## 課題を作る途中で直したエミュレータの不具合

障害を 7 種類入れて「壊れるか・直せば戻るか」を確かめたところ、課題に使う前に直す必要があるものが見つかった。

| 症状 | 原因 | 修正 |
|---|---|---|
| エリア違いを `no network … area 1` → `network … area 0` で直しても隣接が戻らない | `no network … area` を解釈していなかった。さらに network を打つたびに、全部の network を「最後に打ったエリア」にも登録していた | network 文ごとのエリアを `state._ospf_net_areas` に持ち、`OspfEngine.set_network_areas` で作り直す。外したリンクの隣接はすぐ落とす |
| 隣接が張れたあとに network を足しても、対向に経路が出ない | LSA を流すのが新しい隣接ができたときだけだった | network の追加・削除のあと LSA を流し直す(`drop_peers_not_in_ospf`) |
| `passive-interface <IF>` が効かない | Hello を止めるのが `passive-interface default` のときだけだった | IF ごとに Hello を出さない・受けない(`passive_toward`)。設定した時点で隣接を落とす |
| IF の `ip ospf hello-interval` / `dead-interval` を無視 | 装置全体の値しか無かった | IF ごとの値を持ち、Hello に乗せて相手の IF の値と比べる。Dead タイマーも IF の値 |
| `ip ospf authentication message-digest` / `message-digest-key` が無視される | CLI がエンジンにつながっていなかった(エンジンの関数はあった) | IF ごとの認証。種類かキーが違えば両側とも隣接しない(片側だけ設定しても張れない、RFC 2328 §D)。`%OSPF-4-ERRRCV` を記録 |
| running-config に `router-id` と `passive-interface` が出ない | 出力していなかった | 出す。IF の hello/dead/認証の行も出す |
| `show ip ospf interface <IF>` が全 IF を出す・Neighbor Count が装置全体の数 | IF の指定を無視していた | 指定した IF だけ。Neighbor Count はその IF の先の隣接の数 |

テストは `tests/test_autolab.py`(仕分け・止める仕組み・判定の各状態・MCP のやり取り・偽の AI サーバーへの HTTP、
本物のエミュレータでの 1 周: 正解で解ける / 違う所を直すと作り直して次で解ける / 静的経路の近道は不合格)と
`tests/test_ospf_fault_fidelity.py`(上の不具合)。
