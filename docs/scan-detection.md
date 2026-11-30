# スキャン・総当たりの検知(ニルヴァーナ単体版)

ニルヴァーナは、装置宛ての通信を直接は見られません。
そこで、装置が出す記録(syslog・フロー)を数えて「スキャンだ」と判定します。
装置は1行ずつ記録するだけで、判定はニルヴァーナが受け持ちます。

| 材料 | 装置の設定(IOS / IOS-XE の例) | 判定 | 警報 |
|---|---|---|---|
| ACL の拒否ログ `%SEC-6-IPACCESSLOGP` / `LOGDP` / `LOGS`、NX-OS `%ACLLOG-…` | ACL の拒否行に `log`(例 `deny ip any any log`) | 同じ送信元 → 同じ宛先に 60 秒で 10 ポート以上 | `conn_scan`(ポートスキャン) |
| 同上 | 同上 | 同じ送信元が 60 秒で 5 台以上を叩いた(標準 ACL のログは宛先が無いので、ログを出した装置で数える) | `scan`(スイープ) |
| ログイン失敗 `%SEC_LOGIN-4-LOGIN_FAILED`、sshd の `Failed password` | `login on-failure log` | 同じ送信元から 60 秒で 5 回以上 | `login_brute`(総当たり) |
| `%SEC_LOGIN-1-QUIET_MODE_ON` | `login block-for …` | 装置がログインを止めた時点ですぐ | `login_brute` |
| フロー(NetFlow / sFlow / IPFIX) | `ip flow-export` など | 同じ送信元 → 同じ宛先に 60 秒で 20 ポート以上 | `conn_scan` |
| 同上 | 同上 | 同じ送信元が 60 秒で自分の網の 10 台以上へ | `scan` |

どの警報も花びらは **IDS**、重要度は high です。状態ボードでは **セキュリティ観点** に数えます。
ダークネット(`DARKNET`)と外部のセキュリティ製品(`SENSOR`)の警報も、今回からセキュリティ観点に入れました。以前はセキュリティ観点に入っていませんでした。

警報の名前は、ラボ版と ATT&CK の対応表(`cvs/attack_map.py`)と同じにしています。そのため、ATT&CK の画面の進行度にもそのまま載ります。

| 警報 | ATT&CK の戦術 | 手法 |
|---|---|---|
| `conn_scan` | 偵察 | T1595 |
| `scan` | 探索 | T1046 |
| `login_brute` | 認証情報へのアクセス | T1110 |

## LLM を使わない理由

拒否ログやログイン失敗は、形の決まった1行です。
送信元・宛先・ポートを取り出して数える方が、速くて確実で、費用もかかりません。
LLM は「何が起きたか・次に何を確かめるか」の説明(AI ログ解析)に使います。

## フローの「台数」は自分の網の中だけ数える理由

普通の PC も、Web を見るだけでたくさんのサーバーにつなぎます。
インターネット側の台数まで数えると誤検知になるので、自分の網の中の宛先だけ数えます。

- 自分の網は、既定では設定の装置のインタフェースのサブネットです。
- 自分の装置が出した通信(装置 → 装置)は数えません。
- ポートの数は宛先ごとに数えます。1台の宛先に 20 種類のポートを叩くことは、普通の利用ではまずありません。

## 設定(`sources.scan_detect`、すべて省略可)

```yaml
sources:
  scan_detect:
    window: 60          # 数える時間(秒)
    acl_ports: 10       # ACL の拒否ログ: 同じ宛先へのポート数
    acl_hosts: 5        # ACL の拒否ログ: 宛先の台数
    login_failures: 5   # ログイン失敗の回数
    flow_ports: 20      # フロー: 同じ宛先へのポート数
    flow_hosts: 10      # フロー: 自分の網の宛先の台数
    cooldown: 120       # 同じ相手の警報を次に出すまでの秒数
    internal: [10.0.0.0/8, 192.168.0.0/16]   # 自分の網(省略時は装置の IF のサブネット)
```

## 実機の装置側の注意

- **vty の ACL で見えるのは 22 / 23 番だけ**: `line vty` の `access-class` が効くのは、ログインの口だけです。他のポートへのスキャンも拒否ログにしたい場合は、装置宛ての通信に効くインタフェースの ACL か、コントロールプレーンの ACL に `log` を付けます。
- **IOS の ACL ログは間引かれる**: 同じ組み合わせの2回目以降は、5 分ごとの件数にまとめられます。ポートが違えば別の行になるので、スキャンは数えられます。
- **ログを出すと CPU を使う**: 量は `ip access-list logging interval` などで抑えます。
- **ログイン失敗は既定ではログに出ない**: IOS は `login on-failure log` が無いと、ログイン失敗を syslog に出しません。

## エミュレータ側で直したこと(ラボで通しで確かめるため)

- **ACL の `log`**: 番号付き・名前付きの標準・拡張 ACL で、行末の `log` を覚えるようにしました(running-config にも出ます)。vty の `access-class` で `log` 付きの行が拒否したときは、実機と同じ書式でログを出します。
  - 拡張 ACL: `%SEC-6-IPACCESSLOGP: list VTY-IN denied tcp 192.0.2.50(43569) -> 10.240.12.1(22), 1 packet`
  - 標準 ACL: `%SEC-6-IPACCESSLOGS: list 20 denied 192.0.2.51 1 packet`
- **ログを `logging host` へ送るようになった**: ログイン失敗(`SEC_LOGIN`)と ACL のログは、以前は装置の中(`show logging`)に残るだけで、外の syslog サーバーには届いていませんでした。今は実機と同じく、`logging host` へ送ります。
  - SSH / Telnet の受付スレッドから送るため、`SyslogDispatcher.emit_sync` を足しました。

## ライブ検証(本物の nmap・SSH → エミュレータ → syslog → Loki → ニルヴァーナ単体版)

ラボは `iac/nirvana-monitoring` です。`lab/provision_nirvana_lab.sh` で CR1 / CR2 に次を入れました。

- SSH(`crypto key generate rsa`)
- `login on-failure log`
- 拡張 ACL `VTY-IN`(ラボの帯を permit し、`deny ip any any log`)を `line vty` の `access-class` に付ける

ラボで SSH を受ける装置は 2 台なので、`nirvana/config.yaml` で `scan_detect.acl_hosts: 2` にしています。実機の既定は 5 台です。

1. 許可していない送信元 192.0.2.50 から、本物の nmap で CR1・CR2 の 22 番を叩きました。

   ```
   nmap -sT -Pn -p 22 -S 192.0.2.50 -e lo 10.240.12.1 10.240.12.2
   ```

   CR1・CR2 が `%SEC-6-IPACCESSLOGP` を出し、syslog → Loki に入りました。

   ```
   Nov 30 16:53:05 CR2 *Nov 30 16:53:05.132: %SEC-6-IPACCESSLOGP: list VTY-IN denied tcp 192.0.2.50(56829) -> 10.240.12.2(22), 1 packet
   Nov 30 16:53:05 CR1 *Nov 30 16:53:05.127: %SEC-6-IPACCESSLOGP: list VTY-IN denied tcp 192.0.2.50(59125) -> 10.240.12.1(22), 1 packet
   ```

   ニルヴァーナは `scan IDS high 192.0.2.50 が 60秒に 2 台を叩いた(ACL の拒否ログ。例 10.240.12.1, 10.240.12.2)` を出しました。

2. 許可した送信元 10.240.77.7 から、間違ったパスワードで CR2 に SSH ログインを 6 回試しました(paramiko)。
   - nmap の `ssh-brute` も試しましたが、この 2 回は 4 回しか試行しませんでした。
   - CR2 は `%SEC_LOGIN-4-LOGIN_FAILED: Login failed [user: admin] [Source: 10.240.77.7] [localport: 22] …` を出しました。
   - ニルヴァーナは `login_brute IDS high cr2 10.240.77.7 から 60秒に 5 回ログイン失敗(port 22)` を出しました。

3. 状態ボードのセキュリティ観点は「異常 アラート 2件」になりました。

![スキャンと総当たりの検知](images/scan-detection-links.jpg)

**確かめていないこと**: フローからのポートスキャン・スイープの検知は、テスト(合成したフロー)だけで確かめています。エミュレータが NetFlow を出すのは ping のときだけで、TCP の接続はフローにならないためです。実機で `ip flow monitor` を設定して確かめるのが次の一歩です。

テストは `tests/test_scan_detection.py` にあります(書式の読み取り・しきい値・時間の窓・冷却・誤検知しないこと・単体版への組み込み・エミュレータの ACL ログ)。
