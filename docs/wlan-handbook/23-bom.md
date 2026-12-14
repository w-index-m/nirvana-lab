# 第23章 構成例: 発注するもの一式を絵で見る

どの方式も、**AP 本体**、**AP ごとのライセンス**、**PoE スイッチ**が要ります。違いは、コントローラやゲートウェイが要るか、ライセンスをどこで管理するかです。点線の箱は必要なときだけ買うものです。

![Catalyst 9800(オンプレ)の構成と必要な型番](images/bom-1.svg)

*図: Catalyst 9800(オンプレ)の構成と必要な型番*

![Meraki(クラウド)の構成と必要な型番](images/bom-2.svg)

*図: Meraki(クラウド)の構成と必要な型番*

![Juniper Mist(クラウド)の構成と必要な型番](images/bom-3.svg)

*図: Juniper Mist(クラウド)の構成と必要な型番*

![Aruba AOS 8(オンプレ)の構成](images/bom-4.svg)

*図: Aruba AOS 8(オンプレ)の構成*

![Aruba AOS 10(Central)の構成と必要な型番](images/bom-5.svg)

*図: Aruba AOS 10(Central)の構成と必要な型番*

### 発注表(型番の目安)

| 方式 | 本体 | ライセンス | 保守 | 必要なアカウント |
| --- | --- | --- | --- | --- |
| **Catalyst 9800** | コントローラ(CW9800L/M/H1/H2、C9800-L-C-K9、C9800-CL)、電源・電源コード、AP | AP ごと。Wi-Fi 7: Networking Subscription(LIC-CW-E/A、36か月以上、ハードだけの選択肢あり)。6/6E: AIR-DNA-E/A-3Y/5Y/7Y | Networking Subscription には製品サポートが含まれる。コントローラ本体の保守契約(Smart Net 等)はこのハンドブックでは未確認 | Smart Account(CSSM) |
| **Meraki** | AP(-MR 型番か Wi-Fi 7)、必要なら MX | AP 台数分。Essentials に 24 時間サポートと集中管理が含まれる | ライセンスに含まれる | Meraki Dashboard の組織 |
| **Mist** | AP、必要なら Mist Edge | SUB-MAN 必須 + 追加サブスク。1/3/5年 | サブスクにサポートが含まれるかは未確認 | Mist の組織 |
| **Aruba AOS 8** | コントローラ(または Instant)、AP | 9240 の Silver/Gold 永続ライセンス。ほかは未確認 | 未確認 | 未確認 |
| **Aruba AOS 10** | AP、必要ならゲートウェイ | AP: Foundation/Advanced。ゲートウェイ: Advanced のみ | サブスクに 24 時間の優先 TAC。ハード交換(Foundational Care)は別売 | HPE GreenLake と Central |

> **型番の付け方の注意(Cisco)**: 末尾 `-x` は地域コード、`-MR` は Meraki 用、`=` は予備品です。Wi-Fi 6E の 9166/9164/9162 は -x か -MR を選んで注文し、-MR を選ぶと Meraki のライセンスが要ります。Wi-Fi 7 の AP は地域コードなしの共通型番で、国は設置後に決まります(第33章)。

---

[← 前の章](22-cert.md) | [目次](README.md) | [次の章 →](24-lic.md)
