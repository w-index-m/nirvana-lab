# ミニ EVE-NG(ブラウザだけで動く版)

ルータ・L3スイッチ・L2スイッチ・PC を画面に置いて線でつなぎ、各機器のコンソールで
Cisco IOS 風のコマンドを打って ping や traceroute を試せる、軽量な練習用ラボです。
サーバーもインストールも要りません。`index.html` を1つ開くだけで動きます。

本体のエミュレーター(`app.py`)のように本物のパケットは流しません。そのかわり、
スマホでもすぐ開けて、OSPF や VLAN の基本をさっと試せます。

- 公開ページ: https://claude.ai/artifact/L51VkLwh7Pe9Yhs76WesMP (Claude のアーティファクト。開けるのは共有された人だけ)
- 手元で開く: `tools/mini-eve-ng/index.html` をブラウザで開く

## できること

- 機器をドラッグで置く、「線をつなぐ」でポートを選んで配線する
- 機器をダブルクリック(スマホは2回タップ)でコンソール。`?` で候補、Tab で補完、↑↓ で履歴、`sh ip int br` のような省略形
- `enable` `conf t` `hostname` `interface` `ip address` `shutdown` `ip route` `router ospf`(network / router-id / passive-interface / ip ospf cost)
  `vlan` `switchport mode access|trunk` `switchport access vlan` `switchport trunk allowed vlan` `encapsulation dot1Q`
  `show ip interface brief` `show ip route` `show running-config` `show ip ospf neighbor` `show vlan brief` `show interfaces trunk`
  `show cdp neighbors` `ping` `traceroute`、出力の `| include` `| section` `| begin`
- ping は、アドレス・リンクの状態・ルーティングが本当に届くときだけ成功する(初回は ARP で `.!!!!`)
- OSPF の隣接(DR/BDR)と経路計算、リンクを落としたときの迂回、VLAN とトランク(DTP)、L3スイッチの VLAN 間ルーティング、ルータオンアスティック
- PC は VPCS 風(`ip 192.168.1.10/24 192.168.1.1`、`show ip`、`ping`、`trace`)
- 設定と配線はブラウザに自動保存。JSON で書き出し・読み込み
- 練習ラボ3つ(静的ルート、OSPF の三角形、VLAN と L3 スイッチ)。答えのコマンドを流し込める

## まだできないこと

- スパニングツリー(ループを作っても止まらない)
- OSPF のエリア分け(全部ひとつのエリアとして計算)、再配布
- EIGRP・BGP・RIP、ACL、NAT、DHCP、HSRP、EtherChannel、IPv6、interface range
- Si-R・NX-OS・APRESIA など他社の CLI(本体の `engine/rules.py` にある方言を後から移植できる)

## ファイル

| ファイル | 中身 |
|---|---|
| `engine.js` | 機器・配線・L2/L3 の計算・CLI。ブラウザでも node でも動く |
| `index.src.html` | 画面(キャンバス・コンソール・ラボ)。`/*ENGINE*/` の所に engine.js が入る |
| `index.html` | 上の2つを1つにまとめた、そのまま開けるページ |
| `build.js` | `node tools/mini-eve-ng/build.js` で index.html を作り直す |
| `test.js` | エンジンの試験。`node tools/mini-eve-ng/test.js`(pytest の `tests/test_mini_eve_ng.py` からも回る) |

engine.js か index.src.html を変えたら `build.js` を流して index.html も一緒にコミットしてください。
`tests/test_mini_eve_ng.py` が、index.html が作り直したものと一致するかを確かめます。
