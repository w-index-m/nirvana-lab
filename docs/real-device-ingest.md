# 実機からの読み取り専用の取り込み(設計案)

> **状態: 設計案です。まだ実装していません。**
> 実機には読み取りしかしません(設定は変えません)。

実機のルーティングテーブル・OSPF の状態を集めて、次の3つに使う案です。

1. ニルヴァーナの 3D 画面に実機の状態を出す
2. [経路の非対称チェック](path-symmetry.md) を実機のテーブルで回す
3. OSPF の LSDB がエリア内でそろっているかを確かめる

## すでにあるもの(単体版 `cyber-view-standalone`)

新しく作る前に、次を使い回します。詳しくは [nirvana-data-ingestion.md](nirvana-data-ingestion.md) です。

| 取るもの | 実装 | 使い回し方 |
|---|---|---|
| 経路表(SNMP) | `cvs/snmp_poll.py`(inetCidrRouteTable → ipCidrRouteTable → ipRouteTable) | 非対称チェックの入力に変換する |
| OSPF の隣接(SNMP) | `cvs/snmp_ospf.py`(ospfNbrTable・ospfIfAreaId) | LSDB 確認の隣接状態にそのまま使う |
| SNMPv3 | `cvs/snmp_usm.py` | そのまま |
| syslog | `cvs/syslog_receiver.py`、Loki | 取り直しのきっかけにする |
| 経路の差分 | `cvs/route_watch.py` | そのまま |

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

## 4. 3D 画面への反映

- 非対称: 片側だけに状態を持つ機器がある組を赤で、それ以外を黄で、行きと帰りの経路を別の色の線で出します
- ループ・ブラックホール: 止まった機器に印を付けます
- LSDB: エリアごとに、そろっていれば緑、ずれていれば黄で出します

## 5. 進め方(案)

| 段階 | 内容 |
|---|---|
| 1 | 保存した `show ip route` の出力を読み込んで、非対称チェックを回す(実機に触らない) |
| 2 | 単体版で SNMP の経路表 → 非対称チェック |
| 3 | SNMP で LSDB の見出しを集めて比べる |
| 4 | SSH の取得(新しいライブラリを足すかを決めてから) |
| 5 | 3D 画面への表示 |

## 決めてほしいこと

- 対象の機種(Cisco IOS-XE だけか、NX-OS・Junos・FortiGate も含むか)
- SSH を使うか、SNMP だけで始めるか
- SSH 用のライブラリを足してよいか
