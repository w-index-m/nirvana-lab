# OSPF NSSA（2026-09-04）

## 何をしたか

`docs/feature-inventory.md`に「計画中」だったOSPF NSSAを実装した。

このエミュレーターのOSPFはエリア=ノード単位の簡易モデル（実機のような
ABRでの複数エリア境界を跨いだLSDBは持たない）のため、実機フル互換の
Type-7↔Type-5変換までは再現していない。その代わり、**最も観測しやすく
実務でも確認頻度が高い違い**を実装した:

> NSSAエリアで再配信された経路は、実機では`show ip route`上で
> `E2`ではなく`N2`（NSSA External）と表示される。

## 設定

```
router ospf 1
 network 10.50.50.0 0.0.0.255 area 5
 area 5 nssa
 redistribute static subnets
```

`area <id> stub`も同じ経路で受け付ける（`no-summary`は構文として
許容するが、Totally NSSA/Totally Stubby特有のsummary抑制動作までは
今回実装していない）。

## 動作確認

```
catalyst# show ip protocols
Routing Protocol is "ospf 1"
  ...
  Number of areas in this router is 1. 0 normal 0 stub 1 nssa

cat# show ip route
Codes: L - local, C - connected, S - static, R - RIP, B - BGP,
       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area,
       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2,
       E1 - OSPF external type 1, E2 - OSPF external type 2,
       i - IS-IS, * - candidate default, U - per-user static route

N2       10.9.9.0/24 [110/20] via catalyst,
```

同一エリアの隣接に再配信すると`O E2`ではなく`O N2`で表示される。
通常エリア（NSSAでない）での再配信は従来どおり`O E2`のまま
（回帰テストで確認済み）。

## 実装箇所

- `OspfEngine.set_area_type()` / `is_area_nssa()` — `n['area_types']`
  にエリアID→'nssa'/'stub'を保持
- Hello送信時に`area_is_nssa`フラグを載せ、受信側は
  `_learned_external`にNSSA由来かどうかを記録
- `_inject_external_routes()`でNSSA由来なら`type: 'O N2'`、
  そうでなければ従来どおり`'O E2'`
- `RibEngine.format_show_ip_route()`のコード表示を`ospf_code`優先に
  変更し、N1/N2/E1/E2の凡例を追加
- `show ip protocols`のエリア集計（normal/stub/nssa）を実際の設定
  から動的に算出（以前は`1 normal 0 stub 0 nssa`固定だった）

## 追加（2026-12-12）: ABR の Type-7 → Type-5 変換と no-summary

その後エンジンがリンクごとのエリア(ABR)を持つようになったので、残していた2点を実装した。

構成例: r1(area 0) -- r2(ABR: area 0 + area 5 NSSA) -- r3(area 5 NSSA, static を再配信)

| 見る場所 | 表示 |
|---|---|
| r2(NSSA 内) | `O N2 198.51.100.0/24` |
| r1(ABR の向こう) | `O E2 198.51.100.0/24`（ABR が Type-7 を Type-5 に変換） |
| r3(r2 に `area 5 nssa no-summary`) | `O IA` が消え、`O IA* 0.0.0.0/0` だけ |

- Hello に `nssa_by_peer`(ピアへ向くリンクのエリアが NSSA か)を載せ、ABR が再配信したときも
  リンクごとに N2/E2 を判定する。
- ABR は NSSA 側から受けた外部経路を `translated_external` として、NSSA でない側のピアにだけ流す。
  NSSA・stub のリンクでは Type-5 を受け取らない。
- `no-summary` は ABR 側の設定(`n['area_no_summary']`)。そのエリアだけに属する内部ルータは
  `O IA` を捨て、一番近い ABR への既定経路を持つ。`area <id> stub no-summary`(Totally Stubby)も同じ扱い。
- `show ip ospf`(サフィックス無し)を `ospf_engine` の状態から出すようにした(以前は rules.py の
  固定テンプレートでエリア種別を見ていなかった)。`show ip protocols` のエリア数も ABR で正しく数える。
- `show running-config` に `area 5 nssa no-summary` が出る。`no area <id> nssa` で戻せる。

## わかっている制約

- `area <id> nssa default-information-originate`(NSSA への既定経路の Type-7 広告)は未実装。
- 外部経路は今も「隣接から1ホップ」で受け取る簡易モデル。変換もこの範囲(ABR の直接の隣接)で再現している。

## テスト

`tests/test_protocols.py`の`TestOspfNssa`に5件追加。ABR まわりは `tests/test_ospf_nssa_abr.py`(4件)。
