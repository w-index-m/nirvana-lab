# A. 読み取り専用オペレーター — nirvana-lab × SNMP 状況把握 (設計メモ 2027-01-01)

## 狙い
LLMが機器を直接触るのではなく、SNMPで集めた「証拠」を読んで状況を把握し、説明し、次に見るべきものを選ぶ。変更は一切しない。

## 既にある土台 (nirvana-lab)
- 仮想SNMPエージェント: MIB-II system/interfaces + CISCO-PROCESS-MIB CPU (cpmCPUTotalTable)。`/api/snmp/dashboard` でポーリング表示、history 60件保持。
- 実UDP SNMPエージェント (`engine/snmp_udp_agent.py`, SNMPv2c): net-snmp / Prometheus snmp_exporter から UDP/161 で引ける。
- SNMPv3 USM実装 (`engine/snmp_usm.py` / `engine/snmp_v3.py`): AES-128/192/256、HMAC-SHA-2。
- Trap→Prometheusブリッジ (`tools/snmp_trap_receiver.py`): Trap受信を /metrics 化。
- スタンドアロン版 `sources.snmp`: 実機 mgmt_ip へ直接SNMPv2cポーリング。経路表 IP-FORWARD-MIB (inetCidrRouteTable / ipCidrRouteTable)、`full_every` で重いwalkを抑制。

## 構成
```
nirvana仮想機器 / 実機
  │  SNMP GET/WALK (読み取り専用・OID許可リスト) + Trap受信
  ▼
コレクター (決定的コード)
  - 差分・レート・フラップ回数・前回との変化を計算
  - 情/注/警 の判定はコード (閾値・変化検出)
  - 状態スナップショットJSONを生成 (証拠のOID値つき)
  ▼
LLM (読む・説明する・次を選ぶ)
  - 状況レポート: 何が起きたか / 影響範囲 / 根拠 / 次に確認すべきこと
  - 追加調査が必要なら、許可リスト内のOIDカタログから次の取得を選ぶ (ツール呼び出し)
  - 質問応答: 「いま一番危ないのはどこ?」「さっきから何が変わった?」
  ▼
Cyber View / チャット / 朝のダイジェスト
```

## 取得するもの (許可リスト案)
- system: sysDescr, sysUpTime, sysName (再起動検知はsysUpTimeの巻き戻り)
- interfaces: ifOperStatus/ifAdminStatus, ifHCInOctets/OutOctets (レート), ifInErrors/OutErrors, ifInDiscards/OutDiscards, ifLastChange (フラップ検知)
- CPU: cpmCPUTotal5sec/1min/5min (Cisco系)。メモリはCISCO-MEMORY-POOL-MIB未実装なので追加候補。
- 経路: inetCidrRouteTable の件数と差分 (full_everyで抑制)、デフォルトルートのnext-hop変化
- 追加候補MIB: BGP peer state (BGP4-MIB)、OSPF neighbor (OSPF-MIB)、entPhysicalTable (構成・電源・ファン)

## LLMの仕事と、させないこと
- させる: 変化の物語化、影響範囲の推定、仮説と反証条件、次に引くOIDの選択、報告書の下書き。
- させない: SET、閾値判定そのもの、数値の暗算、根拠なしの断定。主張には必ずOID値・時刻を添える。

## 安全設計
- 読み取り専用コミュニティ / SNMPv3 authPriv、送信元ACL、OID許可リスト、walkのレート制限と経路表の取得間隔制御。
- Trap/sysDescr等の文字列は信頼できない入力として扱う (埋め込み指示に従わない)。

## 実験の進め方 (ラボで)
1. 平常時のスナップショット→LLMに状況レポートを書かせ、誤認がないか採点。
2. 障害注入: リンクダウン、フラップ、CPU高騰、経路変化、装置再起動 (sysUpTime巻き戻り)。
3. 採点基準: 検知できたか / 影響範囲は正しいか / 根拠を引いているか / 次の一手は妥当か / 誤報はないか。
4. Trap併用で「ポーリング間隔の谷」を埋められるか確認。
5. 実機スタンドアロン版 (sources.snmp) へ同じコレクター+LLMを載せ替える。
