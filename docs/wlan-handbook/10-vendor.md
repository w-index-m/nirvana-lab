# 第10章 Cisco・Juniper・Aruba は、無線の中身より「管理の置き場」と「ライセンス」が違う

### 同じところ

- 802.11の規格(Wi-Fi 6/6E/7)
- WPA3、802.1X、RADIUS
- 802.11k/r、SSIDをVLANに対応づける考え方
- APはPoEでアクセススイッチにつなぐ
- 電波の自動調整がある

### 違うところ

- 管理がオンプレかクラウドか、両方選べるか
- 通信をどこで降ろすか
- 設定の組み立て方(Ciscoはタグとプロファイル、Mistはテンプレートとサイト、Arubaはグループ)
- ライセンスの単位、期間、切れたときの動き
- AIによる運用支援の作り込み

### 管理の場所とライセンスの比較

| 製品 | 管理の場所 | ライセンス | 期限が切れたら |
| --- | --- | --- | --- |
| **Cisco Catalyst 9800** 9800-80/-40/-L、CW9800H1/H2/M、9800-CL(仮想)、EWC | オンプレ。9800-CLはパブリッククラウド上にも置ける | APごと。Wi-Fi 6/6E世代はDNA Wireless Essentials/Advantageを3・5・7年。Wi-Fi 7 APはCisco Networking Subscription(Wireless Essentials/Advantage、新規は最低36か月)をCSSMで管理 | APごとに「期限切れで非準拠」と表示される。APが止まるかは公式資料に明記なし |
| **Cisco Meraki** MRシリーズ、CW917x(Merakiモード) | クラウド(Meraki Dashboard) | AP台数分のサブスク。Wi-Fi 7 APはWireless Essentials/Advantageを1つのSKU系列(LIC-CW)で、Dashboardで管理 | Co-term(共同期限)方式: 30日の猶予の後、端末の通信が止まる。Subscription 方式: 通信は続く(Amber Mode)。第24章 |
| **Juniper Mist**(HPE) AP45、AP47 など | クラウド(Mist)。集約が要ればMist Edgeをオンプレに | SUB-MAN(Wireless Assurance、必須)にMarvisなどを追加。1・3・5年。組織単位で、サイトのAP台数分が必要 | APは動き続けるが、ポータルで監視・設定ができなくなる。90日前から通知 |
| **HPE Aruba AOS 8** Mobility Conductor+コントローラ、Instant AP | オンプレ(コントローラ、またはAP上の仮想コントローラ) | 9240ゲートウェイにはAP収容数を足す永続ライセンス(Silver/Gold)がある。AOS 8のAPライセンスの全体像はこのハンドブックでは確認できていない | 確認できていない |
| **HPE Aruba AOS 10** AP-635、730シリーズ、9240ゲートウェイ など | クラウド(Central)が必須。HPE GreenLakeに登録。トンネルが要ればゲートウェイをオンプレに | 機器ごとのサブスク Foundation/Advanced。1・3・5・7・10年。AP用とゲートウェイ用は別物 | 期限の後、Centralから切り離されて管理できなくなる。通信が続くかは公式資料に記載なし |

### 各社の特徴をひとことで

- **Cisco**: オンプレのCatalyst 9800とクラウドのMerakiの両方を持つ。Wi-Fi 7 APは同じ機器を後からどちらの管理にも切り替えられる。上位ライセンスにAI-RRMやAPの自動位置推定。
- **Juniper Mist**: 最初からクラウド前提でオンプレのコントローラはない。SLEとMarvisによる「なぜ体感が悪いか」の自動分析が売り。
- **HPE Aruba Networking**: 古いAOS 8はオンプレ(コントローラ、またはコントローラなしのInstant)、新しいAOS 10はCentral必須のクラウド管理。AOS 8から10への移行は、設定をCentralで作り直す大きな変更とされている。AIのCopilotなどはアカウント内の90%以上の機器がAdvancedであることが条件。

> **HPEとJuniperの関係**: HPEは2025年7月2日にJuniper Networksの買収を完了し、元JuniperのCEOのRami Rahim氏がHPEのネットワーク事業を率いています。HPEのサイトにはHPE Aruba Networking、HPE Juniper Networking、HPE Mist、HPE Marvisなどの名前が並んでいます。ArubaとMistを今後どう整理するかは、HPEの発表資料には書かれていません。

---

[← 前の章](09-roamv.md) | [目次](README.md) | [次の章 →](11-cisco.md)
