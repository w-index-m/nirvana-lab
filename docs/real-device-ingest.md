# 実機からの読み取り専用の取り込み(設計案)

> **状態: 設計案です。まだ実装していません。**
> 実機には読み取りしかしません(設定は変えません)。

実機のルーティングテーブル・OSPF の状態を集めて、次の3つに使う案です。

1. ニルヴァーナの 3D 画面に実機の状態を出す
2. [経路の非対称チェック](path-symmetry.md) を実機のテーブルで回す
3. OSPF の LSDB がエリア内でそろっているかを確かめる
4. LLDP / CDP の近隣テーブルから接続図を作り、配線の間違いや片側だけ落ちたリンクを見つける

## すでにあるもの(単体版 `cyber-view-standalone`)

新しく作る前に、次を使い回します。詳しくは [nirvana-data-ingestion.md](nirvana-data-ingestion.md) です。

| 取るもの | 実装 | 使い回し方 |
|---|---|---|
| 経路表(SNMP) | `cvs/snmp_poll.py`(inetCidrRouteTable → ipCidrRouteTable → ipRouteTable) | 非対称チェックの入力に変換する |
| OSPF の隣接(SNMP) | `cvs/snmp_ospf.py`(ospfNbrTable・ospfIfAreaId) | LSDB 確認の隣接状態にそのまま使う |
| SNMPv3 | `cvs/snmp_usm.py` | そのまま |
| syslog | `cvs/syslog_receiver.py`、Loki | 取り直しのきっかけにする |
| 経路の差分 | `cvs/route_watch.py` | そのまま |
| 近隣から接続図 | 本体の `GET /api/topology/neighbors`、`tools/topology_diagram.py`(エミュレーター用) | 実機の近隣テーブルを同じ形にして渡す |

足りないのは、SSH での show コマンド取得・非対称チェックへの変換・LSDB の比較の3つです。

## 1. 取り方

### SNMP(第一候補)

- **v3(authPriv)を使います。** v2c は平文なので、どうしても v3 が使えない機種だけにします
- 装置側は読み取り専用の view にし、必要な木だけを見せます: IP-FORWARD-MIB、IP-MIB(ipAddrTable)、IF-MIB、OSPF-MIB
- 経路表は今の `snmp_poll.py` と同じく「経路数が変わった時と N 回に1回だけ表全体」を取ります
- 装置側の ACL でニルヴァーナの IP だけを許可します

### SSH で show コマンド(SNMP で足りない所だけ)

SNMP では取れない、または機種で差が大きい所に使います。例: VRF ごとの経路表、Null0 行きの区別、OSPF-MIB の LSDB を出さない機種。

- 装置側に**読み取り専用のアカウント**を作ります(IOS: privilege 1 + `show` だけを許すコマンド認可、Junos: read-only クラス、NX-OS: network-operator)
- ニルヴァーナ側でも、送れるコマンドを許可リストで固定します(`show` で始まるものだけ。`configure`・`copy`・`reload`・`debug`・`clear` は送らない)
- 鍵認証を使い、パスワードを使う場合は `${ENV}` で渡します。設定ファイルやログに残しません
- 同時接続数(例: 4)と装置ごとの間隔(例: 5分)を決め、装置の CPU に負担をかけません
- 取るコマンド(Cisco IOS / IOS-XE の例): `show ip route`、`show ip interface brief`、`show ip ospf neighbor`、`show ip ospf database`
- 出力の読み取り: IOS の経路表と IF 一覧は `engine/path_symmetry.py` の `parse_ios_show_ip_route()` / `parse_ios_interface_brief()` がすでに読めます。他の機種は機種ごとに読み取り部分を足します

SSH の接続に新しいライブラリ(paramiko / netmiko など)を足すかどうかは、作る前に決めます。

### syslog(取り直しのきっかけ)

次のメッセージが来たら、その装置の経路表と OSPF の状態をすぐ取り直し、チェックを回し直します。

- OSPF の隣接の変化(IOS: `%OSPF-5-ADJCHG`)
- IF の up/down(`%LINK-3-UPDOWN`、`%LINEPROTO-5-UPDOWN`)
- CDP のネイティブ VLAN の不一致(`%CDP-4-NATIVE_VLAN_MISMATCH`)、近隣の増減
- BGP の隣接の変化(`%BGP-5-ADJCHANGE`)

周期の取得だけだと最大で1周期遅れるので、変化の直後だけ早く取ります。

## 2. 非対称チェックに渡す

SNMP で取った値を、`check_symmetry()` の入力の形(`engine/path_symmetry.py` の先頭)に変換します。

| 入力 | SNMP での取り方 |
|---|---|
| `interfaces` | ipAddrTable の IP とマスク(→ プレフィックス長)、ifName |
| `routes` | inetCidrRouteTable の行。同じ宛先に行が複数あれば ECMP として `next_hops` にまとめる |
| `discard` | inetCidrRouteType が reject(2) か blackhole(5) |
| `connected` | inetCidrRouteType が local(3)、または次ホップが 0.0.0.0 |
| `stateful` | 装置の設定(`devices[].role: firewall / nat / lb`)で指定。SNMP からは決めない |

- 総当たりは装置数の2乗で増えるので、実機では「大事な通信の組」を設定に書きます(例: 利用者の LAN ↔ サーバーのセグメント)
- 取得の時刻は装置ごとにずれます。経路が変わっている最中の結果は信用せず、2回続けて同じ結果になったものだけを出します

## 3. OSPF の LSDB の確認

同じエリアのルータは、同じ LSDB を持つはずです。OSPF-MIB で各ルータの LSDB の見出しを集めて比べます。

### 読むもの

| 表 | OID | 使う列 |
|---|---|---|
| ospfLsdbTable | `1.3.6.1.2.1.14.4.1` | 索引(エリア・LSA の種類・LS ID・広告ルータ)、.5 シーケンス番号、.6 経過時間、.7 チェックサム |
| ospfNbrTable | `1.3.6.1.2.1.14.10.1` | .3 相手の Router-ID、.6 状態 |
| ospfExtLsdbTable | `1.3.6.1.2.1.14.12.1` | Type-5(AS 全体)。機種によっては ospfLsdbTable に入る |

LSA の本体(ospfLsdbAdvertisement、.8)は大きいので、ふだんは取りません。

### 判定

| 判定 | 内容 |
|---|---|
| LSA が欠けている | エリアのあるルータにだけ無い LSA。Type-5 は stub / NSSA 以外の全ルータ、Type-7 は NSSA の中だけで比べる |
| 中身が食い違う | 同じ LSA で、シーケンス番号かチェックサムがルータによって違う |
| MaxAge のまま残る | 経過時間が 3600 秒のまま、2回以上続けて消えない |
| 隣接が Full にならない | ospfNbrTable で ExStart / Exchange に止まる(MTU の不一致を疑う)、Init に止まる(片方向) |

- 2-Way は、ブロードキャストのセグメントで DR / BDR ではない者どうしなら正常なので、警告にしません
- LSA の作り直しや流し直しの間は一時的にずれるので、**2回続けて同じずれ**が出た時だけ警告にします
- 結果は 3D 画面のエリアの色と、ずれた LSA を持つルータの印で出します

### 機種による違い(作る前に確認が必要なもの)

- Cisco IOS の OSPF-MIB は、ふつうグローバルの OSPF プロセスだけを見せます。VRF のプロセスは SNMP のコンテキストが別です
- ospfLsdbAdvertisement を返さない、または途中で切る機種があります(本体を使わない設計にしているのはこのため)
- OSPFv3(IPv6)は OSPFV3-MIB(RFC 5643)が必要で、対応は機種によってまちまちです
- OSPF-MIB で LSDB を出さない機種は、SSH の `show ip ospf database` の見出し(Link ID・ADV Router・Age・Seq#・Checksum)で代わりにします
- 対応機種の一覧は、実機かメーカーの MIB 一覧で確かめてから作ります

## 4. 近隣テーブルから接続図を作る

機器どうしの LLDP / CDP の近隣テーブル(隣の機器名と、自分と相手のポート)を集めて、接続図を自動で作ります。人が書いた構成図と実際の配線の食い違いを見つけるのが目的です。

### 装置側の設定(おすすめ)

- **LLDP を基本にします。** Si-R、APRESIA、Palo Alto、F5、FortiGate、Junos など他社製が混ざっても共通で読めます
- **CDP は Cisco どうしの補助にします。** ネイティブ VLAN やデュプレックスの不一致も出るので、Cisco の間はオンのままで構いません
- **外向きと利用者向けのポートではオフにします。** インターネット側、他社との接続、PC をつなぐアクセスポートでは、機種名・OS のバージョン・管理 IP が相手に見えてしまうためです
  - IOS: `no lldp transmit` / `no lldp receive`、`no cdp enable`(IF ごと)
  - Junos: `set protocols lldp interface <IF> disable`
- 電話機の自動設定などで利用者向けポートに LLDP-MED が要る場合は、そのポートだけ例外にします

### 読むもの

| 取り方 | 中身 |
|---|---|
| SNMP(第一候補) | LLDP-MIB の `lldpRemTable`(相手のシステム名・ポート ID)と `lldpLocPortTable`(自分のポート)、CISCO-CDP-MIB の `cdpCacheTable` |
| SSH | `show lldp neighbors detail`、`show cdp neighbors detail`(Junos: `show lldp neighbors`) |

- 相手の名前はホスト名で返るので、ホスト名 → 装置の対応表で引き直します(エミュレーターの `/api/topology/neighbors` と同じやり方)
- ポート名は機種で書き方が違う(`Gi1/0/1` と `GigabitEthernet1/0/1`、`ge-0/0/0`)ので、比べる前にそろえます。`engine` の IF 名の正規化(`vnet._norm_iface` と同じ考え方)を使い回します
- LLDP と CDP の両方で同じリンクが見えたら1本にまとめます

### 判定

| 結果 | 条件 | 考えられる原因 |
|---|---|---|
| 正常 | A が B を、B が A を、互いのポートまで一致して見ている | |
| 片側だけ | A からは B が見えるが、B からは A が見えない | B 側で LLDP/CDP がオフ、受信だけ止めている、片方向の故障(光の片芯など) |
| ポートの食い違い | A は「B の Gi1/0/2」と言うが、B は「A とは Gi1/0/3 でつながる」と言う | 配線の間違い、途中に別の機器(メディアコンバーター・パッチパネルの差し間違い) |
| 消えた | 前回あった近隣が今回ない | リンク断、相手の停止。syslog の IF down と合わせて見ます |
| 図に無い | 構成図(保存した正解の一覧)に無い近隣がいる | 想定外の接続、ループの原因になる配線 |
| 図にあるのに見えない | 構成図にあるリンクが近隣テーブルに無い | 配線忘れ、LLDP/CDP がオフ(オフにした IF は除外の一覧に入れます) |

- 近隣テーブルは保持時間(LLDP は既定で 120 秒前後、CDP は 180 秒)の間は古い相手を残すので、「消えた」は2回続けて見えなかった時だけ出します
- 1つのポートに複数の近隣が見える時は、途中に LLDP/CDP を通すスイッチ(ハブ相当)があると見て、印を付けます

### エミュレーターでの試作(実装済み)

判定の部分だけ、エミュレーターの近隣テーブルで先に作りました。実機の取り込みはまだです。

- `engine/neighbor_check.py`: 判定(正常・片側だけ・ポートの食い違い・消えた)。入力は装置ごとの近隣の一覧だけなので、実機の lldpRemTable / cdpCacheTable を同じ形にすればそのまま使えます
- `GET /api/traffic/links`: リンクごとに `nbr`(状態・両側が名乗るポート・見えている側)、全体に `nbr_gone`(消えた組)を付けます。「消えた」は2回続けて見えず、最後に見えてから20秒以上たった時だけ出します
- cyber view の ROUTER LINKS: 片側だけ・食い違いは黄色の線と説明の札、見えている側に ◆、消えた組は赤の点線
- 試し方: `POST /api/topology/neighbors/simulate` で疑似の近隣テーブルを書き換えます(`{"device","peer","action":"remove"}` で片側だけ、`"action":"port","port":"Gi1/0/22"` で食い違い)。リンクを消すと約20秒後に「消えた」が出ます。リンクを張り直すと近隣テーブルは元に戻ります

### 他のチェックとの関係

- 非対称チェックや LSDB の確認で「隣接が上がらない」「経路が来ない」が出た時に、まず物理的につながっているかをこの図で確かめられます
- OSPF の隣接相手と LLDP の隣を比べ、LLDP では隣なのに OSPF の隣接が無いリンク(エリアや認証、MTU の不一致の疑い)を一覧にできます

## 5. 3D 画面への反映

- 非対称: 片側だけに状態を持つ機器がある組を赤で、それ以外を黄で、行きと帰りの経路を別の色の線で出します
- ループ・ブラックホール: 止まった機器に印を付けます
- LSDB: エリアごとに、そろっていれば緑、ずれていれば黄で出します
- 接続図: 近隣テーブルから作ったリンクを線で出し、片側だけ・ポートの食い違いは黄、消えたリンクは赤の点線にします

## 6. 進め方(案)

| 段階 | 内容 |
|---|---|
| 1 | 保存した `show ip route` の出力を読み込んで、非対称チェックを回す(実機に触らない) |
| 2 | 単体版で SNMP の経路表 → 非対称チェック |
| 3 | SNMP で LSDB の見出しを集めて比べる |
| 3.5 | SNMP の LLDP-MIB / CDP-MIB で近隣テーブルを集め、接続図と食い違いの一覧を作る |
| 4 | SSH の取得(新しいライブラリを足すかを決めてから) |
| 5 | 3D 画面への表示 |

## 決めてほしいこと

- 対象の機種(Cisco IOS-XE だけか、NX-OS・Junos・FortiGate も含むか)
- SSH を使うか、SNMP だけで始めるか
- SSH 用のライブラリを足してよいか
- 接続図の比べる相手(正解)を、保存した構成図の一覧にするか、初回に集めた近隣テーブルにするか
