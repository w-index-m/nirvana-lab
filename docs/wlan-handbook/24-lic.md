# 第24章 ライセンスは「AP 1台ごと × 期間」。切れたときの動きが各社で違う

![ライセンスが切れると何が起きるか](images/lic-1.svg)

*図: ライセンスが切れると何が起きるか*

どの社も、AP の本体は買い切りで、管理機能を期間で借りる形です。Meraki の共同期限方式だけは、期限と猶予が過ぎると**端末の通信そのものが止まります**。ほかは管理画面が使えなくなる、または表示が変わるだけです。

### 段階ごとにできること

| 製品 | 段階 | 上位で増えるもの | 期間 |
| --- | --- | --- | --- |
| **Cisco(9800 / Meraki)** | Essentials / Advantage | Advantage: AI-RRM、AP の自動位置推定、Adaptive Policy(Meraki)など | Wi-Fi 7 は 36か月以上。6/6E の DNA は 3・5・7年 |
| **Juniper Mist** | SUB-MAN(必須)+ 追加 | SUB-VNA: Marvis(AI アシスタント)。SUB-AST・SUB-ENG: 位置情報。SUB-1S/2S/3S・SUB-AI はまとめ売り | 1・3・5年 |
| **HPE Aruba Central** | Foundation / Advanced | Advanced: AI 機能など。Copilot はアカウント内の 90% 以上の機器が Advanced であることが条件 | 1・3・5・7・10年 |

### ひも付け方と管理する場所

| 製品 | ひも付け | 管理する場所 |
| --- | --- | --- |
| **Cisco 9800** | AP が参加すると1台ごとに使用。同じコントローラの AP は同じ段階にそろえる。評価用 90 日は1回だけ | CSSM(Smart Licensing Using Policy、17.3.2 以降)。Wi-Fi 7 はオンプレなら CSSM、クラウドなら Meraki Dashboard |
| **Meraki** | Co-term: 組織全体で1つの終了日(台数は合算)。Subscription: 期間ごと。1つの組織で2方式は混ぜられない | Meraki Dashboard |
| **Juniper Mist** | 組織単位。サイトの AP 台数分が必要 | Mist ポータル |
| **HPE Aruba Central** | 機器ごと。AP 用とゲートウェイ用は別で、種類をまたいで使い回せない。直販なら最大 90 日の開始延期 | HPE GreenLake |

> **発注でよくある落とし穴**
>
> - Cisco の Wi-Fi 6E AP を -MR で買うと、9800 ではなく Meraki のライセンスが要る。
> - Cisco の Wi-Fi 7 は新規で36か月未満を選べない。9800-CL はライセンスなしだと AP 50台まで。
> - Meraki は新しい組織が既定で Co-term。Subscription の鍵を入れると組織ごと切り替わり、戻せない前提で考える。
> - Meraki の Co-term は、AP を足すと全体の終了日が前に動く(台数で平均するため)。
> - Mist は SUB-MAN がないと他のサブスクを足しても使えない。AP の台数とサブスクの数をそろえる。
> - Aruba のゲートウェイ用は Advanced しかない。AOS 10 の AP を Instant モードで使うと、ゲートウェイ前提の機能(ライブアップグレード、L2/L3 ローミングなど)が使えない。

---

[← 前の章](23-bom.md) | [目次](README.md) | [次の章 →](25-price.md)
