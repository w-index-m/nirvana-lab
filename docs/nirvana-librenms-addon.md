# ニルヴァーナに LibreNMS を足す(Zabbix と同時に 1 つの画面へ)

既存の監視が Zabbix でも LibreNMS でも、その両方でも、ニルヴァーナ単体版(`cyber-view-standalone`)は **API で読むだけ** で 1 つの画面にまとめます。LibreNMS 側の設定は何も書き換えません。

![Zabbix と LibreNMS を同時につないだ画面](images/nirvana-addon-zabbix-librenms.jpg)

## 読むもの

| LibreNMS の API(`/api/v0`) | ニルヴァーナでの使い方 |
|---|---|
| `devices`(status / status_reason) | down の装置は「応答なし(NO RESPONSE)」 |
| `ports`(`ifIn/OutOctets_rate`・`ifOperStatus`・`ifAdminStatus`・`ifSpeed`) | リンクの流量(bytes/s を bps に)・使用率の分母・LINK DOWN の検知経路「POLL」。管理者の shutdown と lowerLayerDown も down |
| `devices/{id}/health/device_processor` | 装置の CPU(1 分ごと) |
| `alerts?state=1` | 発報中の警報を「警」(critical→high、warning→medium)。消えたら「情」INFO RESOLVED |
| `logs/eventlog/{host}` | ログの流れへ(`LibreNMS: Gi0/0/0 ifOperStatus: up -> down` のように IF 名を付ける)。重要度は変化後の状態で決める(`down -> up` は復旧なので warning にしない) |
| `resources/links` | 読む(LLDP/CDP)。ただしこの検証ではエミュレータが LLDP-MIB を返さないため空(404 `Links do not exist`)で、未確認 |

装置の対応づけ: LibreNMS のホスト名・sysName・IP を、設定の `hostname`・`mgmt_ip`・`librenms_host` と照合します。

## 設定

```yaml
sources:
  zabbix:
    url: http://zabbix.example.local/api_jsonrpc.php
    token: ${ZABBIX_TOKEN}
  librenms:
    url: http://librenms.example.local
    token: ${LIBRENMS_TOKEN}   # 読み取り専用(global-read)の利用者のトークンでよい
    # tz: Asia/Tokyo           # LibreNMS の時刻帯(省略時はこの PC)
    # logs: false
  # 同じ IF の流量が両方にあるときの優先順(既定は prometheus → zabbix → librenms → snmp → legacy)
  # rate_order: [librenms, zabbix]
```

- 流量は IF ごとに `rate_order` の先頭から値があるものを 1 つ使います。片方に無い IF はもう片方から取ります(リンクの `source` が `librenms+zabbix` のようになる)。
- 警報・問題・ログは両方から出します。状態ボードのネットワーク観点に「Zabbix の問題 N件 ・ LibreNMS の警報 N件」。
- モード表示: `MODE ADD-ON (ZABBIX + LIBRENMS)`。ネイティブのデータ元(gNMI・syslog 等)もあれば `NATIVE + ZABBIX + LIBRENMS`。データ元の札は LibreNMS が紫。
- `start_nirvana.py` のアドオンモード(2)は Zabbix と LibreNMS を残し、ネイティブモード(1)は両方を外します。

## 片方が止まっていても動く

LibreNMS(または Zabbix)に届かないときは、そのデータ元だけを飛ばして、残りで画面を作ります。

- `GET /api/traffic/health` の `errors` に理由(例: `Connection refused`)、`addons_down` に止まっているアドオン。
- 画面のモード表示に `LIBRENMS ✕` / 「LibreNMS(未接続)」。ログの札からも外す。
- 届かないことを「解決」とは見なしません(開いていた警報は、読めるようになるまでそのまま)。
- 戻れば次の取得で ✕ が消えます(再起動は不要)。

![LibreNMS が止まっていても Zabbix の値で動く](images/nirvana-addon-librenms-down.jpg)

## 検証用の LibreNMS(`iac/librenms-lab/`)

```bash
cd iac/librenms-lab && ./up.sh          # 既定でエミュレータの CR1/CR2(10.240.12.1/.2)を登録
LIBRENMS_TOKEN=$(cat iac/librenms-lab/.nirvana_token) python3 cyber-view-standalone/server.py -c config.yaml
./up.sh down                            # 止める(destroy でデータも消す)
```

`up.sh` は db(MariaDB 10.11)・redis・librenms(26.11.0)・dispatcher を host network で起動し、画面用の admin(パスワードは `.admin_password`)と、ニルヴァーナ用の読み取り専用ユーザー `nirvana-ro`(global-read)のトークン(`.nirvana_token`、600、画面には出さない)を作って、装置を SNMP v2c で登録します。どちらのファイルも .gitignore 済み。この環境では nginx が IPv6 で待ち受けられないので `LISTEN_IPV6: "false"`。

## 本物で確かめたこと(2026-12-02)

エミュレータの CR1/CR2(`snmp-server community netlab-ro RO`)を、本物の LibreNMS 26.11.0 と Zabbix 7.0(`Cisco IOS by SNMP` テンプレート)の両方で監視し、ニルヴァーナ単体版に両方をつないで確認しました。

| 操作 | ニルヴァーナに出たもの |
|---|---|
| 平常 | `mode: zabbix`、`addons: [zabbix, librenms]`、流量の取得元 zabbix、ログ `zabbix+librenms`、CPU は Zabbix |
| CR2 の SNMP を止め、Gi0/0/0 を shutdown | 「応答なし CR2」・LINK DOWN(POLL)・`librenms_alert`(high)`CR2: Devices up/down`・Zabbix の問題、の全部が同じ状態ボードに |
| 元に戻す | 「情」`lnms_ok`(LibreNMS の警報が解決)・`link_up`・`snmp_ok` |
| LibreNMS のコンテナを止めたまま起動 | Zabbix の流量・CPU・リンク・問題はそのまま。`errors.librenms = Connection refused`、`addons_down: [librenms]`、モード表示に ✕ |
| 設定に Zabbix だけ | 従来どおり(`addons: [zabbix]`、errors なし) |
| 動いたまま LibreNMS を起動 | 次の取得で `addons_down: []`、ログの取得元に librenms が戻る |
| 読み取り専用(global-read)のトークン | devices・ports・CPU・alerts・eventlog すべて読める。違うトークンは「トークンが違うか権限がありません (HTTP 401)」 |

気づいたこと:

- LibreNMS の既定の警報「Port status up/down」は管理者が shutdown した IF では出ません(`ifAdminStatus = up` が条件)。装置ダウンの警報(Devices up/down)で確かめました。
- LibreNMS のイベントログは装置ダウンも severity Info(2)で記録するため、重要度は文面の変化後の状態で決めています。
- エミュレータの既知の差: 相手側の IF を shutdown しても、こちら側の L3 IF の ifOperStatus は up のまま(実機は down)。未修正。

テスト: `tests/test_nirvana_librenms_addon.py`(偽の LibreNMS / Zabbix の HTTP サーバーで、読み取り・発報と解決・優先順・片方停止・起動モード・画面のコピー一致)。
