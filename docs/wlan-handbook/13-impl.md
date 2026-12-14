# 第13章 同じ機能でも、各社で作り方が違う

![同じ機能でも「どこで・いつ動くか」が各社で違う](images/impl-1.svg)

*図: 同じ機能でも「どこで・いつ動くか」が各社で違う*

無線LANの規格は共通でも、設定のまとめ方、電波の自動調整、通信をどこに集めるか、認証をどこでするかは各社の作りが違います。移行や混在のときに効いてくるのはこの差です。

| 機能 | Cisco 9800 / Meraki | Juniper Mist | HPE Aruba |
| --- | --- | --- | --- |
| **設定のまとめ方** | 9800: Policy・Site・RF の3つのタグにプロファイルをぶら下げ、APにタグを付ける。Meraki: 組織の中のネットワーク単位 | 組織のテンプレート(WLAN・RF)→サイト→機器の順に引き継ぐ。サイトの設定がテンプレートより優先 | AOS 10: Centralで設定。AOS 8: コントローラ(Mobility Conductor)に設定を集める |
| **電波の自動調整** | 9800: RRM(DCAは600秒ごと、TPC、カバレッジ穴の検出)。上位ライセンスでAI-RRM | クラウドが30日分の履歴と体感指標(容量SLE)で判断し、毎晩3時ごろ反映。SLEが90%以上なら変えない。レーダーや干渉はAPがその場で対応 | AirMatch: Centralが24時間ごとに計画し、決まった時刻に反映。8%以上良くなるときだけ適用(既定)。間はAPが干渉に反応 |
| **通信の集約(トンネル)** | 9800: CAPWAPで中央へ、またはFlexConnectで拠点で降ろす。Meraki: SSIDごとにMXへトンネル(L3ローミング、在宅) | Mist Edge(オンプレの装置)へトンネル。別サブスク | ゲートウェイへGRE in IPsec(tunnel/mixed)。bridgeは1つのVLAN範囲でAP 500台・端末5,000台まで |
| **認証基盤(NAC)** | RADIUSにISEなどを使う。MerakiはMeraki Cloud Authenticationも選べる | Access Assurance: クラウドのNAC。802.1XとMAB、Entra ID・Okta・Google Workspaceと連携。ハード不要 | ClearPass、またはCentralのNAC(Pro NACは同時接続端末数で数える) |
| **クラウドが切れたら** | 9800はオンプレなので関係なし。Meraki: 接続済みの端末は使い続けられ、設定変更は反映されない。新しい端末を入れるかは設定次第 | このハンドブックでは未確認 | AirMatchの定期計画は止まるが、今の計画は残り、レーダーや雑音への反応は続く |
| **位置情報・BLE** | 9800の上位ライセンスでAPの自動位置推定。CW9176はUWBとGNSSを内蔵 | vBLE(電池式ビーコンが要らない位置情報)。Asset Visibility・Engagementは別サブスク | このハンドブックでは未確認 |

> API と自動化の作り(9800のNETCONF/RESTCONF、Meraki・Mist・CentralのREST API など)は、このハンドブックのためには確認していないので表に入れていません。

---

[← 前の章](12-lock.md) | [目次](README.md) | [次の章 →](14-hw.md)
