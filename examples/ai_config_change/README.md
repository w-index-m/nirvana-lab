# AI が書いたスクリプトで構成を変える(ニルヴァーナ用の例)

ニルヴァーナの擬似 Catalyst(`catalyst`)に RESTCONF で設定を入れる例です。
**ラボのエミュレータ専用です。本物の機器や外部のホストには向けないでください。**

| ファイル | 中身 |
|---|---|
| `nirvana_api.py` | RESTCONF と `/api/cli` を呼ぶ小さな関数(標準ライブラリだけ) |
| `enable_restconf.py` | `catalyst` で `ip http secure-server` と `restconf` を入れる |
| `change_interface.py` | 1 つのインタフェースの description と shutdown を変える(差分表示 → `--apply` で適用 → 読み直し) |
| `ai_change.py` / `llm_backends.py` | 日本語の依頼を LLM に JSON にさせ、検査と承認のあとで同じ RESTCONF で入れる |
| `terraform/` | Cisco の iosxe プロバイダで同じことを試すための .tf と変換プロキシ |

## 1. 準備

```bash
pip install -r requirements.txt          # リポジトリ直下
python -m uvicorn app:app --host 127.0.0.1 --port 8000
cd examples/ai_config_change
python enable_restconf.py                # catalyst で RESTCONF を有効にする
```

接続先と認証は環境変数で変えられます: `NIRVANA_URL`(既定 `http://127.0.0.1:8000`)、
`NETLAB_AUTH_USER` / `NETLAB_AUTH_PASS`(既定 admin / admin)。

## 2. スクリプトで変える(change_interface.py)

```bash
# ドライラン: 今の設定と変更後の差分を見せるだけ。何も変えない
python change_interface.py --interface GigabitEthernet1/0/1 --description "Uplink to PC-1 (set by AI script)"

# 適用: --apply を付けたときだけ PUT する。そのあと読み直して確かめ、切り戻しのコマンドを表示する
python change_interface.py --interface GigabitEthernet1/0/1 --description "Uplink to PC-1 (set by AI script)" --apply

# 止める / 上げる
python change_interface.py --interface GigabitEthernet1/0/4 --disable --apply
python change_interface.py --interface GigabitEthernet1/0/4 --enable --apply
```

実際の出力(抜粋):

```
--- 現在 (running)
+++ 変更後 (予定)
-  "description": "#### To PC-1 ####"
+  "description": "Uplink to PC-1 (set by AI script)"
=== 適用(RESTCONF PUT) ===
PUT 成功 (HTTP 204)
結果: 狙いどおり変わりました
```

同じコマンドをもう一度流すと「すでに狙いどおりの設定です。何もしません。」で終わります。
存在しないインタフェースは HTTP 404 で止まり、何も変えません。

## 3. LLM 版(ai_change.py)

LLM には「変更の中身(JSON)」を作らせるだけで、機器には触らせません。

1. 日本語で頼む: `python ai_change.py "Gi1/0/5 を止めて、説明に Printer-3F と入れて"`
2. LLM が `{"changes":[{"interface":..., "description":..., "enabled":...}], "summary":...}` を返す
3. スクリプトが検査する: 項目は `interface` / `description` / `enabled` だけ、インタフェースは今あるものだけ、
   description は半角 80 文字まで、一度に 5 か所まで
4. 不合格なら理由を LLM に返してやり直させる(最大 3 回)。それでもだめなら何も変えずに終わる
5. 差分と CLI の相当コマンドを見せ、`y` と打ったときだけ `change_interface.py` と同じ RESTCONF PUT で入れて読み直す

### Ollama で使う(既定)

Claude に常につなげない環境でも動くよう、既定はローカルの Ollama です。

```bash
# https://ollama.com からインストールしたあと
ollama pull qwen2.5:7b        # 約 4.7GB
ollama serve                  # 既に常駐していれば不要。URL は http://localhost:11434
python ai_change.py "Gi1/0/2 の説明を To-PC-2 にして"
```

- **qwen2.5:7b を勧める理由:** 小さめのモデルの中では、決まった形の JSON を返すのと日本語の指示を読むのが得意です。
  メモリが少ない PC なら `qwen2.5:3b`(約 1.9GB)でも動きますが、検査で落ちてやり直す回数が増えます。
- スクリプトは Ollama に JSON の形(スキーマ)を渡し、温度 0 で聞きます。それでも小さいモデルは外すので、
  検査とやり直しの上限はそのために入れています。推測で補って入れることはしません。
- 変えたいとき: `OLLAMA_MODEL=llama3.1:8b`、`OLLAMA_URL=http://別のPC:11434`

### Claude API で使う(任意)

```bash
pip install anthropic
ant auth login                # または ANTHROPIC_API_KEY を環境変数に入れる
python ai_change.py --backend claude "Gi1/0/2 の説明を To-PC-2 にして"
```

モデルは `claude-opus-5-5`(`CLAUDE_MODEL` で変更可)。答えの形は JSON スキーマで固定し、
安全上の理由で断られたときは別のモデルに回す設定(`fallbacks`)を入れています。
**API キーはリポジトリに書かないでください。**

### 流れだけ試す(stub)

```bash
echo y | python ai_change.py --backend stub "何でもよい"
STUB_RESPONSE='{"changes":[{"interface":"GigabitEthernet1/0/1","description":null,"enabled":null,"ip":"10.0.0.1"}],"summary":"x"}' \
  python ai_change.py --backend stub "IP を変えて"    # 検査で 3 回落ちて、何も変えずに終わる
```

## 4. Terraform(terraform/)

Cisco 公式の `CiscoDevNet/iosxe` プロバイダは `https://機器/restconf/data/...` に話しかけますが、
ニルヴァーナは `/restconf/{device_id}/data/...` で、PATCH もありません。そこで間に小さなプロキシを置きます。

```bash
cd terraform
python restconf_proxy.py --device catalyst      # 127.0.0.1:8443 で待ち受け、届いた要求を1行ずつ表示
terraform init
terraform plan                                  # 差分を見る
terraform apply
terraform plan                                  # 「No changes」になれば、ずれなし
```

- プロキシは `/restconf/data` を `/restconf/catalyst/data` に直し、PATCH を PUT に置き換えます。
- ニルヴァーナは `ietf-interfaces` モデルしか持たないので、専用の `iosxe_interface_ethernet` などは使えません。
  汎用の `iosxe_restconf` リソースで `ietf-interfaces:interfaces/interface=...` を指定しています。
- DELETE は 405 になるので、`terraform destroy` は失敗します。元に戻すときは description を書き換えて apply してください。
- プロバイダが HTTP を受け付けない場合は、`--cert` / `--key` を渡してプロキシを HTTPS にし、`main.tf` の `url` を `https://` にします。
- **この .tf は作者の環境では動かしていません**(プロバイダの配布元に届かなかったため)。
  プロキシ自体は GET 200、PATCH→PUT 204、DELETE 405 を確かめています。プロバイダが他のパスを呼んで失敗したら、
  プロキシの表示にその要求が出ます。

## 既知の問題(ニルヴァーナ側)

- RESTCONF の `enabled` は、リンクが落ちているだけ(notconnect / down)のポートでも `false` を返します。
- RESTCONF で `enabled: false` にしたあと、`show running-config interface` には `no shutdown` と出ます
  (`show interfaces status` は administratively down)。読み直しの判定は RESTCONF の値で行っています。

## English (short)

Examples that change the nirvana emulator's pseudo-Catalyst over RESTCONF. Lab emulator only.

- `change_interface.py`: dry run shows a diff; `--apply` PUTs, reads back and prints a rollback command.
- `ai_change.py`: an LLM (Ollama by default, `--backend claude` optional, `--backend stub` for tests) returns a JSON change only;
  the script validates it against an allow-list (description / enabled on existing interfaces), retries up to 3 times
  on bad output, shows the diff, asks y/N, then applies through the same RESTCONF code path. The LLM never touches the device.
- `terraform/`: `restconf_proxy.py` adapts the iosxe provider's URL shape and PATCH to nirvana; `main.tf` uses `iosxe_restconf`.
  Not run by the author; `terraform destroy` fails (no DELETE). Keep state files out of git.
