# 経路の非対称チェック(ループ・ブラックホール・ECMP)

各ルータのルーティングテーブルを集め、行きと帰りを1ホップずつ辿って比べます。

| 見つけるもの | 判定 |
|---|---|
| 非対称 | 行きと帰りで通る機器が違う |
| 片側だけに状態を持つ機器 | 非対称のうち、ASA・FortiGate・BIG-IP・ALB、または NAT を設定した機器が片側の経路だけにある(戻りのパケットがセッションを知らない機器に着いて捨てられるおそれ)。`severity: high` |
| ループ | 同じ機器に2回戻ってくる |
| ブラックホール | 途中の機器に経路が無い / Null0 に捨てられる / 次ホップの IP を持つ機器がいない / 32 ホップを超える |
| ECMP | 1台で次ホップが複数に分かれる。分岐ごとに経路を辿る |

非対称そのものは ECMP や設計上の都合でも起きるので、状態を持つ機器が絡まないものは `severity: info` です。

## 使い方

```
GET /api/path-symmetry                         # 全機器の総当たり(代表アドレスどうし)
GET /api/path-symmetry?src=R1&dst=R3           # 1組だけ(機器 ID か IP)
GET /api/path-symmetry?include_ok=true         # 問題の無い組も返す
GET /api/path-symmetry?format=text             # 人が読む用の文章
```

代表アドレスは Loopback があればそれ、無ければ一番広いセグメントの IP です。総当たりでは、同じセグメントを介してつながっている機器どうしだけを比べます(別々に作った構成どうしは比べません)。

## 実装

`engine/path_symmetry.py`

- `check_symmetry(devices, pairs=None)` / `trace(devices, start, dst)`: 計算部分。エミュレータに依存しません
- `snapshot_from_emulator()`: エミュレータの経路表(`rib_engine`)・IF(`icmp_engine`)・NAT 設定から入力を作ります。shutdown 中の IF は除きます。ASA の `route <nameif> <net> <mask> <nh>` は `rib_engine` に載らないので、機器の状態から足します
- `parse_ios_show_ip_route()` / `parse_ios_interface_brief()`: 実機の `show ip route`(ECMP の続き行・Null0・L 行)と `show ip interface brief` を同じ入力の形にします

入力の形は `engine/path_symmetry.py` の先頭に書いてあります。実機のテーブルを同じ形にすれば、同じチェックがそのまま使えます。実機から集める方法の設計は [real-device-ingest.md](real-device-ingest.md) です。

## できないこと

- ACL・PBR・VRF・トンネル・MPLS は見ません(経路表の最長一致だけで辿ります)
- NAT で宛先が書き換わる経路は、書き換え前のアドレスのまま辿ります
- 直結セグメント上のホスト(機器として登録していないもの)には、届いたものとして扱います

テスト: `tests/test_path_symmetry.py`(計算部分・IOS 出力の読み取り・API)

動いているエミュレーターでも、FW(ASA)が戻りだけに入る非対称・ループ・Null0 のブラックホール・ECMP・OSPF の対称な経路の5つを組んで確かめました(2026-12-11)。手順と期待する結果は [verification/path-symmetry-nssa.md](verification/path-symmetry-nssa.md)、流すスクリプトは `tools/verification/path_symmetry_nssa_live.py` です。
