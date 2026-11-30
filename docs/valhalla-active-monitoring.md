# ヴァルハラの拡張: 能動監視(ping・DNS・TLS・HTTP)と BGP の隣接監視

ヴァルハラ(Prometheus)に次の 2 つを足しました。ニルヴァーナはその結果をヴァルハラから読み、状態ボードと「情」「注」「警」で見せます。

- **能動監視(合成監視)**: 実際の通信を待たず、こちらから調べます。部品は Prometheus 公式の blackbox_exporter です。
- **BGP の隣接監視**: 今の snmp_exporter に BGP4-MIB を足し、隣接の状態と張り直しの回数を取ります。

測る・貯める・警報を出すのはヴァルハラ、見せるのはニルヴァーナ、という分担です。ニルヴァーナを止めても、測定と履歴はヴァルハラに残ります。

## 何を見るか

| 項目 | 部品 | ヴァルハラのメトリクス | ニルヴァーナでの出し方 |
|---|---|---|---|
| ping の疎通・往復時間 | blackbox `icmp` | `probe_success`・`probe_icmp_duration_seconds{phase="rtt"}` | 失敗で「警」、戻ると「情」 |
| ping のロス・揺らぎ(5分) | 同上を記録ルールで集計 | `valhalla:probe_loss:ratio5m`・`valhalla:probe_jitter_seconds:5m` | ロス 20% 超・揺らぎ 30ms 超で「注」 |
| DNS の遅延・失敗 | blackbox `dns_*` | `probe_dns_duration_seconds`(段階の合計 `valhalla:probe_dns_seconds`) | 失敗で「警」、500ms 超で「注」 |
| 証明書の期限 | blackbox `tls_expiry` | `probe_ssl_earliest_cert_expiry` | 30 日未満で「注」、切れたら異常 |
| 証明書の設定ミス | blackbox `tls_verify` | `probe_success`(検証するので、期限切れ・名前違い・信頼できない CA で失敗) | 状態ボードの「注」とヴァルハラの警報 |
| Web の応答時間(外から見た APM) | blackbox `http_2xx` | `probe_http_duration_seconds{phase=…}`・`probe_http_status_code` | 失敗で「警」、1 秒超・400 以上で「注」 |
| BGP の隣接 | snmp_exporter(BGP4-MIB) | `bgpPeerState`(6 = established)・`bgpPeerFsmEstablishedTransitions` | 断で「警」、戻ると「情」、15 分で 3 回以上の張り直しで「注」 |

DNS の遅延には `probe_dns_duration_seconds` を使います。最初は `probe_dns_lookup_time_seconds` を使っていましたが、本物の blackbox_exporter で確かめると、これは宛先のホスト名を引く時間でした。DNS サーバーの応答時間ではないため、全モジュールに出ていました。

## 置き場所

**iac/nirvana-monitoring(docker compose)**

| ファイル | 中身 |
|---|---|
| `docker-compose.yml` | `blackbox-exporter`(:9118、ping のために `NET_RAW`)を足し、ヴァルハラに `probes/` と `active_rules.yml` をマウント |
| `blackbox/blackbox.yml` | `icmp`・`dns_lab`・`tls_expiry`・`tls_verify`・`http_2xx` のモジュール |
| `prometheus/prometheus.yml` | `blackbox` ジョブ。宛先は `prometheus/probes/*.yml`、ラベル `module` で blackbox のモジュールを選ぶ |
| `prometheus/probes/lab.yml` | ラボの宛先。`device` はニルヴァーナの装置 ID、`probe_name` は画面に出す名前 |
| `prometheus/active_rules.yml` | 能動監視の警報(`ValhallaProbeFailed`・`ValhallaDnsSlow`・`ValhallaHttpSlow`・`ValhallaCertExpiringSoon`・`ValhallaTlsVerifyFailed` など) |
| `lab/probe_targets.py` | ラボ用の小さな DNS(:5353/udp)・HTTPS(:8443、残り 20 日の自己署名証明書)・HTTP(:8088)。`deploy.sh up` が裏で起動する |
| `lab/provision_nirvana_lab.sh` | CR1(AS65001)⇄ CR2(AS65002)の BGP を追加 |

SNMP の宛先(`prometheus/targets/*.yml`)と能動監視の宛先(`prometheus/probes/*.yml`)は、別のフォルダに置いています。同じフォルダにすると、SNMP のジョブが ping の宛先にも問い合わせてしまうためです。

**iac/cisco-traffic-monitoring(Grafana 版と共通)**

| ファイル | 中身 |
|---|---|
| `snmp_exporter/snmp.yml` | `cisco_if` モジュールに BGP4-MIB(`bgpLocalAs`・`bgpPeerState`・`bgpPeerFsmEstablishedTransitions`・`bgpPeerFsmEstablishedTime`) |
| `prometheus/alert_rules.yml` | `cisco-bgp` グループ(`CiscoBgpPeerDown`・`CiscoBgpPeerFlapping`) |

**WSL の単体版(`cyber-view-standalone/gnmi-quickstart.sh`)**

- blackbox_exporter 0.25.0(:9115)を GitHub から取ってきて起動します。装置への ping は既定で入ります。
- オプションで監視対象を足せます。
  - `--probe-dns サーバー=名前`: DNS の遅延と失敗
  - `--probe-url URL`: Web の応答時間。https なら証明書の残り日数と検証も
- `--no-probes` で能動監視を止めます。環境変数 `GNMI_PROBES` / `GNMI_PROBE_DNS` / `GNMI_PROBE_URLS` でも指定できます。
- 警報のルール(`active_rules.yml`)と snmp_exporter のモジュールは、iac と同じ中身をスクリプトに埋め込んでいます。ずれはテストで検出します。
- ping が権限で打てないときは、`check` が `sudo setcap cap_net_raw+ep <blackbox_exporter>` か `net.ipv4.ping_group_range` の設定を案内します。

**エミュレータ(`engine/protocols.py`)**

- SNMP エージェントが BGP4-MIB(RFC 4273)を返すようにしました。返すのは `bgpLocalAs` と bgpPeerTable の state・remote AS・Established になった回数・Established の秒数です。
- 回数を数えるため、`BgpSession.established_count` を足しました。

**ニルヴァーナ単体版**

| 場所 | 変更 |
|---|---|
| `cvs/sources.py` | `Prometheus.probes()`(blackbox の結果を宛先・モジュールごとに 1 行)と `bgp_peers()`。ジョブ名は `sources.prometheus.probe_job`(既定 `blackbox`) |
| `cvs/collector.py` | `poll_active()` が変化を拾う。失敗・BGP 断は「警」(`probe_fail`・`bgp_down`)、戻ったら「情」(`probe_ok`・`bgp_up`) |
| 状態ボード | 「能動監視」の観点(印 `PRB`)を足した。BGP 断はネットワーク観点に入れた |
| `GET /api/active` | 最後に読んだ結果と、気になる点(issues) |
| 警報の取り込み | ニルヴァーナが自分で拾う `ValhallaProbeFailed`・`CiscoBgpPeerDown` は取り込まない(二重に出さない) |

## ライブ検証(本物の blackbox_exporter 0.25・snmp_exporter 0.28・Prometheus 2.54 + エミュレータ)

エミュレータを `NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --port 8000` で起動し、次を実行しました。

```bash
cd iac/nirvana-monitoring
./deploy.sh up
```

続けて `./deploy.sh check` を流した結果です(この環境の docker は `nohup dockerd &` で起動し、イメージは `mirror.gcr.io` から取得)。

```
[deploy] OK   SNMP ポーリング: ヴァルハラが 3 台から取得
[deploy] OK   SNMP 許可: 10.240.0.0/16 からは応答
[deploy] OK   SNMP 制限: 許可していない 10.99.0.9 からは無応答
[deploy] OK   フロー: NetFlow / sFlow から(フロー 15 件)
[deploy] OK   BGP: bgpPeerState = 6 6(6 = established)
[deploy] CR1 Gi0/0/0 を shutdown しました。ヴァルハラの次の取得(15秒)を待ちます
[deploy] OK   リンク断を TRAP で検知
[deploy] OK   リンク断を SYSLOG で検知
[deploy] OK   リンク断を POLL で検知
[deploy] OK   BGP: リンク断で隣接が落ちたのを検知 (bgpPeerState = 1 1)
[deploy] CR1 Gi0/0/0 を戻しました
[deploy] OK   BGP: 張り直して Established に戻った
[deploy]     BGP の張り直し(15分): 3.2 回(3 回以上で CiscoBgpPeerFlapping)
[deploy] OK   syslog: Loki に UPDOWN が 6 行
[deploy] OK   能動監視 icmp: 成功
[deploy] OK   能動監視 dns_lab: 成功
[deploy] OK   能動監視 tls_expiry: 成功
[deploy] OK   能動監視 http_2xx: 成功
[deploy] OK   証明書: 残り 20 日(30 日未満なので「注」)
[deploy] OK   証明書の検証: 自己署名なので失敗を検知
[deploy] DNS を遅く、HTTP を 500 にしました。ヴァルハラの次の取得を待ちます
[deploy] OK   DNS の遅延を検知: 1.201053491 秒
[deploy] OK   HTTP の異常を検知: 500
[deploy] DNS と HTTP を戻しました
[deploy] 結果: OK 19 / NG 0
```

そのときのヴァルハラの警報(`/api/v1/alerts`、抜粋)です。

```
firing  ValhallaHttpSlow          ポータル(検索) の応答が遅い(1.501s)
firing  ValhallaCertExpiringSoon  ポータルの証明書 の証明書があと 20 日で切れる
firing  ValhallaTlsVerifyFailed   ポータルの証明書の検証: 証明書の検証に失敗(期限・名前・信頼できない CA のどれか)
pending ValhallaDnsSlow           社内 DNS(www.nirvana.lab) の名前解決が遅い(1.201s)
pending ValhallaHttpStatus        ポータル(トップ) が HTTP 500 を返している
firing  CiscoBgpPeerFlapping      CR1 の BGP 隣接 10.240.12.2 が 15 分で 3 回張り直し(フラップ)
```

ニルヴァーナ側(`:8090`)の出方です。

- **状態ボード**: 「能動監視 注意 5/8 正常・問題 3件」と出ました。中身は、応答 1.5 秒・証明書の残り 20 日・証明書の検証の失敗です。ネットワーク観点には「BGP フラップ 2」が出ました。
- **「警」**: `bgp_down` は CR1・CR2 の両方向で出ました(src/dst が装置に対応)。`probe_fail` はポータル(トップ)の HTTP 監視の失敗です。
- **「情」**: `bgp_up`(BGP 隣接 10.240.12.2 が Established に戻った)と `probe_ok`(ポータル(トップ)の HTTP が戻った)が出ました。

![状態ボードの能動監視](images/valhalla-active-status.jpg)

## 気をつけること

- **ラボの ping は落ちない**: ラボの装置 IP はホストの lo に載っているので、装置を shutdown しても OS が ping に返事をします。ラボで ping の失敗を見るには、どこにも無い IP を宛先に足します。実機ではそのまま疎通の監視になります。
- **DNS の監視は名前ごとにモジュールが要る**: blackbox_exporter の DNS モジュールは、問い合わせる名前をモジュールに書きます。gnmi-quickstart.sh は `--probe-dns` の 1 件ごとに `dns_1`・`dns_2` … を作ります。
- **張り直しの回数には最初の確立も入る**: BGP の張り直しの回数(15 分)には、最初に Established になった 1 回も数えます。ラボを作って 15 分以内に 2 回落とすと、フラップ(3 回)の警報になります。
- **まだ入れていないもの**: traceroute・mtr の経路の変化、iperf の帯域、構成ドリフト。経路と構成は「何が変わったか」を見せるものなので、Prometheus の数値の時系列ではなくニルヴァーナ側で作る予定です。
