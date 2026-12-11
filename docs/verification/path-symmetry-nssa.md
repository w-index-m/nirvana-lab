# 経路の非対称チェックと OSPF NSSA の試験(エミュレーター上で15項目)

動いているエミュレーターに小さな構成を6つ組み、[経路の非対称チェック](../path-symmetry.md)(`GET /api/path-symmetry`)と [OSPF NSSA](../ospf-nssa.md) の ABR まわりを確かめます。

最終実行: 2026-12-11 ✅ 15/15

## 流し方

```bash
# 1. エミュレーターを起動し直す(前の構成とアドレスが重ならないように)
NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --host 127.0.0.1 --port 8765

# 2. 別の端末で全部流す(全部合格なら終了コード 0)
python3 tools/verification/path_symmetry_nssa_live.py

# 一部だけ・別の URL
python3 tools/verification/path_symmetry_nssa_live.py --base http://127.0.0.1:8000 t_fw t_nssa
```

- 使うアドレスは 10.240.0.0〜10.245.255.255 と 198.51.100.0/24 です
- 機器 ID には実行ごとの印(例: `va-1a2b`)が付きます。下の表では印を省いています
- 経路が載るまで最大 20〜60 秒待ってから判定します

手で確かめるときは、下の「投入」を `/api/cli`(または画面の CLI)で入れ、`GET /api/path-symmetry?src=<機器>&dst=<機器>`(`&format=text` で文章)を見ます。

---

## 1. FW が戻りだけに入る非対称(`t_fw`)

```
          10.240.12.0/30        10.240.24.0/30
   va ─────────────── vr2 ─────────────── vb
   │ LAN 10.240.1.0/24                     │ LAN 10.240.2.0/24
   └──────── vfw (ASA) ────────────────────┘
     10.240.13.0/30       10.240.34.0/30
```

| 機器 | 投入(要点) |
|---|---|
| va | Gi0/0/0 10.240.12.1/30、Gi0/0/1 10.240.13.1/30、Gi0/0/2 10.240.1.1/24、`ip route 10.240.2.0 255.255.255.0 10.240.12.2` |
| vr2 | Gi0/0/0 10.240.12.2/30、Gi0/0/1 10.240.24.2/30、`ip route 10.240.1.0 … 10.240.12.1`、`ip route 10.240.2.0 … 10.240.24.4` |
| vfw(ASA) | Gi0/1 `nameif inside` 10.240.13.3/30、Gi0/0 `nameif outside` 10.240.34.3/30、`route inside 10.240.1.0 255.255.255.0 10.240.13.1`、`route outside 10.240.2.0 255.255.255.0 10.240.34.4` |
| vb | Gi0/0/0 10.240.24.4/30、Gi0/0/1 10.240.34.4/30、Gi0/0/2 10.240.2.4/24、`ip route 10.240.1.0 255.255.255.0 10.240.34.3`(戻りだけ FW へ) |

| # | 確認 | 期待する結果 |
|---|---|---|
| 1 | `src=va&dst=vb` | `issues` に `asymmetric`、`severity: high`、`stateful_on_one_side: [vfw]`。行き `va > vr2 > vb`、帰り `vb > vfw > va` |
| 2 | vb の戻りを `ip route 10.240.1.0 … 10.240.24.2` に直す | `results` が空(問題なし) |

## 2. ループ(`t_loop`)

`vl1 ─ vl2 ─ vl3`(vl1 LAN 10.241.1.0/24、vl3 LAN 10.241.3.0/24)。vl2 に `ip route 10.241.3.0 255.255.255.0 10.241.12.1`(vl3 の LAN を vl1 へ戻してしまう誤り)。

| # | 確認 | 期待する結果 |
|---|---|---|
| 3 | `src=vl1&dst=vl3` | `issues` に `loop`、`severity: high`、行き `vl1 > vl2 > vl1`(loop) |

## 3. Null0 のブラックホール(`t_null0`)

`vk1 ─ vk2`(vk1 LAN 10.242.1.0/24、vk2 LAN 10.242.2.0/24)。vk2 に戻りの `ip route 10.242.1.0 255.255.255.0 10.242.12.1` と、より長い `ip route 10.242.1.0 255.255.255.128 Null0`。

| # | 確認 | 期待する結果 |
|---|---|---|
| 4 | `src=vk1&dst=vk2` | `issues` に `blackhole`、`severity: high`。行きは届き、帰りは `vk2 で 10.242.1.0/25 が Null0 に捨てられる` |

## 4. ECMP(`t_ecmp`)

```
        ┌── ve2 ──┐
  ve1 ──┤         ├── ve4      ve1 LAN 10.243.1.0/24、ve4 LAN 10.243.4.0/24
        └── ve3 ──┘
```

ve1 に `ip route 10.243.4.0 255.255.255.0 10.243.12.2` と `… 10.243.13.3`(同じ AD の2本)。ve4 の戻りは ve2 だけ。

| # | 確認 | 期待する結果 |
|---|---|---|
| 5 | `src=ve1&dst=ve4` | `issues` に `ecmp`、`ecmp_at: [ve1]`、行きが `ve1 > ve2 > ve4` と `ve1 > ve3 > ve4` の2本。状態を持つ機器が無いので `severity: info` |

## 5. OSPF の対称な経路(`t_symmetric_ospf`)

`vs1 ─ vs2 ─ vs3`、全員 `router ospf 1` / `network 10.244.0.0 0.0.255.255 area 0`。

| # | 確認 | 期待する結果 |
|---|---|---|
| 6 | `src=vs1&dst=vs3&include_ok=true` | `severity: ok`、行き `vs1 > vs2 > vs3`、帰り `vs3 > vs2 > vs1` |

## 6. OSPF NSSA(`t_nssa`)

```
  vn1 (area 0) ──── vn2 (ABR: area 0 + area 5 NSSA) ──── vn3 (area 5 NSSA)
  LAN 10.245.1.0/24   10.245.12.0/30      10.245.23.0/30   LAN 10.245.3.0/24
                                                           ip route 198.51.100.0/24 Null0
                                                           redistribute static subnets
```

| 機器 | 投入(要点) |
|---|---|
| vn1 | `network 10.245.12.0 0.0.0.3 area 0`、`network 10.245.1.0 0.0.0.255 area 0` |
| vn2 | `network 10.245.12.0 0.0.0.3 area 0`、`network 10.245.23.0 0.0.0.3 area 5`、`area 5 nssa` |
| vn3 | `ip route 198.51.100.0 255.255.255.0 Null0`、`network 10.245.23.0 0.0.0.3 area 5`、`network 10.245.3.0 0.0.0.255 area 5`、`area 5 nssa`、`redistribute static subnets` |

| # | 確認 | 期待する結果 |
|---|---|---|
| 7 | vn2 `show ip route` | `O N2 198.51.100.0/24` |
| 8 | vn1 `show ip route` | `O E2 198.51.100.0/24`(ABR が Type-7 を Type-5 に変換) |
| 9 | vn3 `show ip route` | `O IA 10.245.1.0/24` があり、`0.0.0.0/0` は無い |
| 10 | vn2 `show ip ospf` | `area border router`、`NSSA`、`translation` が出る |
| 11 | vn2 に `area 5 nssa no-summary` → vn3 `show ip route` | `10.245.1.0/24`・`10.245.12.0/30` が消え、`O IA 0.0.0.0/0` だけ |
| 12 | 同じ状態で vn1 `show ip route` | `O E2 198.51.100.0/24` のまま |
| 13 | 同じ状態で `src=vn3&dst=vn1` | `results` が空(既定経路で行きも帰りも届く) |
| 14 | vn2 を `area 5 nssa` に戻す → vn3 `show ip route` | `O IA 10.245.1.0/24` が戻る |

## 7. 全機器の総当たり(`t_all_pairs`)

| # | 確認 | 期待する結果 |
|---|---|---|
| 15 | `GET /api/path-symmetry`(引数なし) | 1組以上を比べて返る。別々に組んだ構成どうし(線でつながっていない機器)は比べない |

総当たりでは、上の構成のうち静的経路で組んだもの(戻りの経路を入れていない組)がブラックホールとして出ます。これは構成どおりの結果です。

## これまでに見つかったこと

- 2026-12-11: ASA の `route <nameif> …` の経路を非対称チェックが拾えず、#1 の帰りがブラックホールに見えていた → `snapshot_from_emulator()` で機器の状態から足すよう直した
- 2026-12-11: 総当たりで、別々の構成どうしの組が大量にブラックホールとして出ていた → 同じセグメントでつながる機器どうしだけを比べるよう直した
