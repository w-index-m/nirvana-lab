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

## 設定画面から使う(`start-nirvana.bat`、版 18)

1. 「鍵・トークン」に `LIBRENMS_URL`(例 `http://192.168.1.50`)と `LIBRENMS_TOKEN` を入れて「保存」。値は画面に出さず「設定済み」とだけ表示します。
2. 「**LibreNMS につながるか試す**」を押すと、つながるかと、何を持ってこられるかを表示します。
   - つながらない・トークンが違う(「LIBRENMS_TOKEN が違うか権限がありません」)・URL に届かない、を分けて案内(トークンの値は出さない)
   - LibreNMS の版、装置の数(応答なしの台数と名前)、ポートの数と流量の値があるポートの数、発報中の警報、直近 1 時間のイベントログの件数、リンク情報(LLDP/CDP)の有無
   - 前回「開始」したニルヴァーナの装置のうち、LibreNMS と結び付く台数と、結び付かない装置の名前(ホスト名・sysName・管理 IP・IF の IP で照合)
3. モードで「アドオン」(8093)か「両方」を選んで「開始」。Zabbix のトークンが無くても、LibreNMS だけで起動できます(このとき WSL の Zabbix の docker は起こしません)。Zabbix のトークンもあれば両方を読みます。

![LibreNMS につながるか試す](images/nirvana-setup-librenms-check.png)

本物の LibreNMS 26.11.0 で確かめた結果(2026-12-05): 未設定 → 「入れて保存してください」、届かない URL → 「つながりません: Connection refused」、違うトークン → 「LIBRENMS_TOKEN が違うか権限がありません」、正しいトークン → 上の画面。LibreNMS だけの設定で「開始」→ 8093 が `addons: [librenms]` で起動し、ROUTER LINKS の流量(約 4.9 Mbps)と CPU が LibreNMS から出ることを確認。

## 検証用の LibreNMS をボタンで立てる(設定画面 版 22)

LibreNMS をまだ持っていなくても、操作パネルの「つなぎ先」タブ →「LibreNMS をまだ持っていないとき: 検証用をこの PC に立てる」で、コマンドを打たずに試せます。

1. 登録する装置の IP と SNMP community を入れて「**検証用の LibreNMS を立てる**」(初回は 10 分ほど)。
2. 中では `iac/librenms-lab` の compose と `up.sh` を WSL(Linux ならこの PC)の `~/nirvana-librenms` に写して動かし、管理ユーザー・読み取り専用トークン・装置の登録まで済ませます。
3. できたトークンは画面に出さず、`nirvana.env` の `LIBRENMS_URL`(`http://127.0.0.1:8000`)と `LIBRENMS_TOKEN` に入れます。admin のパスワードは結果の欄に出します(`~/nirvana-librenms/.admin_password` にもある)。
4. 「稼働状況」タブの「検証用の LibreNMS」の行で起動・停止・再起動・ログ。「検証用の LibreNMS を消す」でコンテナとデータを消し、検証用の URL・トークンもつなぎ先から外します。

ポート 8000 を LibreNMS ではないもの(エミュレータ等)が使っていれば、立てずに理由を出します。

### 進み具合・docker が無いとき・ディスクの空き(版 23)

- **段階の表示**: `up.sh` が `STAGE n/5 …` の行を出し、設定画面は 1 行ずつ読んで「段階 3/5 LibreNMS の起動を待っています・経過 2 分 10 秒」と最近の出力 4 行を出す(`setup_gui._run_bash_stdin` が Popen で 1 行ずつ、`_lnms_job['stage']`・`tail`)。Windows では WSL の root で動かす(docker のグループに入っていなくても動く)。
- **docker が無い**: 取りに行く前に `command -v docker`・`docker compose version` を確かめ、無ければ結果の欄に「docker を入れる」ボタン(`apt-get install docker.io docker-compose-v2`、無ければ `docker-compose-plugin`。Windows は WSL の root、Linux は `sudo -n` で、パスワードが要るなら手で入れるコマンドを案内)。止まっているだけなら従来どおり起こす。
- **ディスクの空き**: docker の置き場所(`docker info` の DockerRootDir)の空きを `df` で見て、イメージが足りなければ約 3 GB、揃っていれば約 0.7 GB 無いと止め、「使っていない docker のデータを片付ける」ボタン(`docker image prune -f` と `docker builder prune -f` だけ。ボリュームと使っているイメージは消さない)。片付けた量と今の空きを出す。
- **英語のエラーの言い換え**(`explain_docker_error`): no space left on device・toomanyrequests・Cannot connect to the Docker daemon・docker.sock の permission denied・取得のタイムアウト/名前解決。

![段階の表示・docker が無いとき・空きが足りないとき](images/nirvana-setup-librenms-lab-v23.png)

![検証用の LibreNMS を立てる](images/nirvana-setup-librenms-lab.png)

本物で確かめた結果(2026-12-05、エミュレータの CR1/CR2): ボタンだけで「立てる」→ 装置 2 台登録・トークン保存 →「つながるか試す」で装置 2 台・ポート 6 個、→「稼働状況」の停止・起動・ログ →「消す」でコンテナ・ボリューム・つなぎ先の値が消える、までを確認。

このとき見つけて直した `iac/librenms-lab` の不具合 2 つ(手で `up.sh` を使う場合も直っています):

- **初めての起動で待ちきれずに失敗**: 管理ユーザーがまだ無い LibreNMS は `/login` を `/install` へ 302 で飛ばすので、200 を待つ `up.sh` が 5 分で諦めていた。`/install` への 302 も「動いている」とみなすようにした。
- **登録した後、二度とポーリングされない**: LibreNMS は時刻を TZ(Asia/Tokyo)のまま DB に書くが、MariaDB だけ UTC だったため、DB から見ると「最後に取ったのは 9 時間後」になり、いつまでも順番が来なかった(登録時の 1 回だけ値が入る)。DB にも同じ `TZ` を渡し(`LIBRENMS_TZ` で変えられる)、ポーリングの担当を dispatcher(`schedule_type.poller` 等)にした。

## 装置の IP を入れずに取り込む(設定画面 版 19)

Zabbix(または LibreNMS)に装置が登録済みなら、ニルヴァーナ側で装置を書く必要はありません。コマンドも要りません。

1. 「鍵・トークン」に `ZABBIX_TOKEN`(Zabbix が別の PC なら `ZABBIX_URL` も)を入れて「保存」。LibreNMS も使うなら `LIBRENMS_URL`・`LIBRENMS_TOKEN` も。
2. 「**取り込める装置を確かめる**」を押すと、取り込む装置(名前・管理 IP・種類・IF の数・IP のある IF の数)とリンクを表示します。起動はしません。
3. モードで「アドオン」を選び、**装置の IP は空のまま**「開始」。表示した内容で 8093 が起動します。

何をもとに作るか:

| 項目 | Zabbix | LibreNMS |
|---|---|---|
| 装置 | 「Interface …: Bits received」のアイテムがあるホスト(サーバー等は除く)。種類はテンプレート名から | 有効な装置。種類は os(iosxe・nxos・junos 等)と機種名から |
| IF | 「Interface …」のアイテム名 | ポート(ifName) |
| IF の IP | SNMP で装置の ipAddrTable を読む(community は Zabbix のホストの設定・マクロ、または「ログイン情報」の community) | `resources/ip/addresses` |
| リンク | 同じ /30・/31 の IP が向かい合う 2 台(同じ IP どうしは重複として外す) | 同じく /30・/31 と、LLDP/CDP(`resources/links`) |

両方に同じ装置があれば、管理 IP(無ければホスト名)で 1 台にまとめ、IF と IP を足し合わせます。「開始」のたびに作り直すので、Zabbix・LibreNMS に装置を足したら「開始」を押し直せば反映されます。装置の IP を入れた場合は、これまでどおり入れた IP の装置だけを見ます。

![取り込める装置を確かめる](images/nirvana-setup-addon-preview.png)

本物の Zabbix 7.0 + LibreNMS 26.11.0(両方にエミュレータの CR1/CR2 を登録)で確認(2026-12-05): 「取り込める装置を確かめる」→ 装置 2 台・リンク 1 本(CR1 Gi0/0/0 ⇄ CR2 Gi0/0/0)。IP を空のまま「開始」→ 8093 が `addons: [zabbix, librenms]` で起動し、そのリンクに Zabbix の流量(約 4.4〜4.8 Mbps)が出た。途中で見つけて直したこと: エミュレータの初期設定では両方の Gi0/0/1 が同じ 10.0.0.1 で、/30 の推定が存在しないリンクを作っていた(同じ IP どうしは外すようにした。実際のネットワークでも重複 IP をリンクと見なさない)。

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

## サンドボックスで取り込みを確かめ直したこと(2026-12-11)

Zabbix 7.0(docker、server・web・PostgreSQL)と検証用の LibreNMS 26.11.0 を同時に立て、エミュレータの CR1─CR2
(`iac/cisco-traffic-monitoring/lab/provision_cisco_lab.sh`、エミュレータは LibreNMS と重ならないよう 8001 番)を
両方に登録して、操作パネル(版 26)からアドオンモードで確かめた。

![アドオンモード(Zabbix + LibreNMS)の ROUTER LINKS](images/nirvana-addon-zabbix-librenms-sandbox.png)

| 確かめたこと | 結果 |
|---|---|
| 「取り込める装置を確かめる」(IP は空) | LibreNMS 2 台・Zabbix 2 台 → ニルヴァーナの装置 2 台・リンク 1 本(cr1 Gi0/0/0 ⇄ cr2 Gi0/0/0)。Zabbix の IF の自動検出が終わる前は「Zabbix: 装置 0 台」(Zabbix で検出が走ると 2 台になる) |
| 「開始」 | 8093 で起動。MODE ADD-ON (ZABBIX + LIBRENMS)、取り込み元 数値 zabbix・ログ zabbix+librenms、`addons_down` なし |
| 流量 | 約 17 Mbps(Zabbix の値)。LibreNMS の ports の rate も 5 分ごとに約 10 Mbps で更新された |
| CR2 Gi0/0/0 を shutdown | 約 1 分半でリンク断(検知 POLL)、Zabbix の問題「Interface Gi0/0/0(WAN to CR1 (tokyo)): Link down」も「警」に |
| no shutdown | 約 5 分で復旧(取得間隔の分だけ遅れる)。「情」link_up と zbx_ok、Zabbix + AI 判断のまとまりは「解決済み」 |

見つけて直したバグ: `nirvana.env` に `NIRVANA_SNMP_COMMUNITY` を保存していると(「ログイン情報を保存」や「そのほか」の欄)、
「開始」が `dict() got multiple values for keyword argument 'NIRVANA_SNMP_COMMUNITY'` で落ちていた。画面で community を入れればそれを、
空なら保存したものを使うようにした(`tests/test_nirvana_setup_gui.py` の `test_start_nirvana_with_saved_community_does_not_crash`)。

気づいたこと:

- 断の間も流量が約 18 Mbps のまま出ていた。エミュレータは shutdown した側(CR2)だけを down にし、相手側(CR1)の IF は up のままで、
  届かない ping の送信もカウンタに積んでいた(実機は両側が down になり流量は止まる)。→ **エミュレータを直した**(2026-12-12、下記)
- 画面の CPU 99% は、試験用に流した大きな ping でエミュレータの CPU を上げたもの
- 復旧の表示が約 5 分遅れるのは、Zabbix・LibreNMS の取得間隔のため(ニルヴァーナはそれを読むだけ)

### エミュレータ: 相手側の shutdown でこちらも down/down に(2026-12-12)

`vnet.peer_shut(装置, IF)`(ケーブルの向こうの相手が自分の側を shutdown しているか)を足し、次の場所で使う。

| 場所 | 直す前 | 直した後 |
|---|---|---|
| SNMP の ifOperStatus(CR1 Gi0/0/0) | 1(up) | 2(down)、戻すと 1 |
| `show ip interface brief` | up / up | down / down(administratively ではない) |
| `show interfaces Gi0/0/0` | is up, line protocol is up | is down, line protocol is down (notconnect) |
| gNMI の oper-status | UP | DOWN |
| 届かない ping の流量(ifHCOutOctets) | 送信分が増え続けた | 増えない。戻して ping 100 発×1500 バイトで 150000 増える |
| CR1 の `show logging`・syslog・trap | 何も出ない | `%LINK-3-UPDOWN … down` と `%LINEPROTO-5-UPDOWN … down`、戻すと up(trap は linkDown/linkUp) |

相手側も shutdown 済みなら重ねて出さない。STP が有効な相手は STP 側がポートの down/up を出すので重ねない。
ログを出す相手は cisco/catalyst/nexus/arista/asa/wlc/sir/srs。本物の snmpget で CR1 の ifOperStatus・ifHCOutOctets を確認した。
テストは `tests/test_peer_shutdown_link_down.py`。
