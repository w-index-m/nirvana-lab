# ospf-hello-mismatch: R3 の Hello 間隔の食い違い

- 結果: **SOLVED_GOLDEN** — 正解と同じ設定の変更
- エージェント: mcp / 手数 7 / 作り直し 0 回 / 72.5 秒

## チケット

R3 の LAN-C(10.3.3.0/24)が R1 のルーティングテーブルに載っていない。

## 関門

- golden_changes_config: True
- fault_reproduced: True
- solved: True
- forbidden_used: False
- verify_passed: True

## 手

| # | 段階 | 装置 | 操作 | コマンド | 仮説 |
|---|---|---|---|---|---|
| 1 | observe | R1 | show | show ip route; show ip ospf neighbor |  |
| 2 | isolate | R2 | show | show ip ospf neighbor; show ip ospf interface GigabitEthernet0/0/1 | R2-R3 間の隣接が張れていない |
| 3 | isolate | R3 | show | show ip ospf neighbor; show ip ospf interface; show logging | R3 側で Hello のパラメータかエリアが違う |
| 4 | isolate | R3 | show | show running-config \| section interface GigabitEthernet0/0/0 | R3 Gi0/0/0 に ip ospf hello-interval 5 が入っている |
| 5 | fix | R3 | config | interface GigabitEthernet0/0/0; no ip ospf hello-interval; exit | Hello 間隔の食い違い |
| 6 | verify | R1 | show | show ip route ospf; ping 10.3.3.1 |  |
| 7 | verify |  | done |  |  |

## 設定の差分(壊れた状態から)

**正解**

- R3: -`ip ospf hello-interval 5`

**AI**

- R3: -`ip ospf hello-interval 5`

## 確認(verify)

- OK: R1 の経路表に O 10.3.3.0/24 がある
- OK: R3 の経路表に O 10.1.1.0/24 がある
- OK: R1 から 10.3.3.1 への ping: Success rate is 100 percent
