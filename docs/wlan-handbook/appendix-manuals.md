# 付録B メーカー別の公式マニュアル

![公式マニュアルを読む順番](images/manuals-1.svg)

*図: 公式マニュアルを読む順番*

各社の公式資料から、最初に読むと分かりやすいものを選びました。日本語があるものは日本語を先に載せています。まずクイックスタートで AP を1台動かし、構成ガイドで本番の設定を決め、最後にベストプラクティスで見落としを確かめる順番がおすすめです。

| メーカー | 資料 | 言語 | 何が分かるか |
| --- | --- | --- | --- |
| **Cisco 9800** | [Cisco Catalyst 9800 シリーズ コンフィギュレーション ベスト プラクティス](https://www.cisco.com/c/ja_jp/td/docs/wireless/controller/9800/technical-reference/c9800-best-practices.html) | 日本語 | プロファイルとタグ、RF、モビリティ、セキュリティの推奨設定。リリースを問わず使える |
| **Cisco 9800** | [Cisco Catalyst 9800-CL Cloud ワイヤレスコントローラ導入ガイド](https://www.cisco.com/c/ja_jp/td/docs/wireless/controller/9800/technical-reference/c9800-cl-dg.html) | 日本語 | 仮想版 9800-CL を VMware・KVM・Hyper-V に入れて初期設定するまで(2025年4月更新) |
| **Cisco 9800** | [Catalyst 9800 テクニカル リファレンス一覧](https://www.cisco.com/c/ja_jp/support/wireless/catalyst-9800-series-wireless-controllers/products-technical-reference-list.html) | 日本語 | AP の参加の流れ、Web UI 導入ガイド、WPA3 導入ガイド、冗長化(SSO)などの入り口 |
| **Meraki** | [MR クイック スタート](https://documentation.meraki.com/Wireless/Translated_Documents/MR_quick_start_jp) | 日本語 | AP をダッシュボードに登録し、電源と回線をつないで、クラウドにつながるまで |
| **Meraki** | [Getting Started Checklist](https://documentation.meraki.com/Getting_Started_with_Meraki/Getting_Started_Resources/Getting_Started_Checklist) | 英語 | アカウント、ネットワーク、機器とライセンスの登録の順番 |
| **Meraki** | [Wireless(無線のドキュメント入口)](https://documentation.meraki.com/Wireless) | 英語(日本語訳あり) | 設計、設置、運用、トラブル対応の各ガイド。Translated Documents に日本語訳がまとまっている |
| **Meraki** | [Install and Get Started](https://documentation.meraki.com/Wireless/Install_and_Get_Started) | 英語 | 機種ごとの設置ガイド(CW91xx、MR シリーズ) |
| **Juniper Mist** | [Mist Wi-Fi Assurance AP 導入ガイド Ver 2.5](https://www.juniper.net/content/dam/www/assets/additional-resources/jp/ja/mist-introduction-guide.pdf) | 日本語(PDF) | アカウント作成から組織・サイト、AP とサブスクリプションの登録、WLAN、フロアプラン、設置まで6ステップ |
| **Juniper Mist** | [Quick Start Guide for Mist](https://juniper.net/documentation/us/en/quick-start/software/mist/mist-qsg/mist-qsg.pdf) | 英語(PDF) | 組織の作成、サブスクリプションの有効化、管理者の招待の3ステップ |
| **Juniper Mist** | [Juniper Mist Wi-Fi Assurance: Get Started](https://www.juniper.net/documentation/us/en/software/mist/mist-wireless/topics/concept/get-started-chapter-overview.html) | 英語 | 機種選び、AP の設置、無線の設定の始め方 |
| **HPE Aruba** | [キャンパスネットワークの概要(Validated Solution Guide)](https://arubanetworking.hpe.com/techdocs/VSG/docs/ja/ja_020-campus-deploy/ja_esp-campus-deploy-030-campus-network-overview/) | 日本語 | AOS 10 と Central でのキャンパス導入。無線のグループ、ゲートウェイ、AirMatch・ClientMatch の設定へ続く |
| **HPE Aruba** | [Get Started with HPE Aruba Networking Central](https://arubanetworking.hpe.com/techdocs/new-central/content/get-started/get-started-new.htm) | 英語 | Central の始め方。対応機器、サブスクリプション、機器の登録 |
| **HPE Aruba** | [AOS-10 AP-Only Configuration](https://arubanetworking.hpe.com/techdocs/new-central/content/get-started/cfg-guides-ap.htm) | 英語 | ゲートウェイを置かない AOS 10 の構成手順(国コード、VLAN、WLAN) |
| **HPE Aruba** | [AOS-10 APs and Mobility Gateways Configuration](https://arubanetworking.hpe.com/techdocs/new-central/content/get-started/cfg-guides-ap-gw.htm) | 英語 | ゲートウェイにトンネルする AOS 10 の構成手順 |
| **HPE Aruba** | [AP Software Quick Start Guide](https://arubanetworking.hpe.com/techdocs/AP-QSG/Aruba-AP-Software-Quick-Start-Guide.pdf) | 英語(PDF) | AP の Central への登録、AOS 10 への切り替え、AOS 8 のコントローラ型とコントローラなしの展開 |
| **HPE Aruba** | [ArubaOS 8 User Guide](https://arubanetworking.hpe.com/techdocs/ArubaOS/AOS_8x_WebHelp/Content/gsg/preface.htm) | 英語 | AOS 8 のコントローラと AP の初期設定(8.11 系のヘルプ) |
| **Hamina** | [Hamina Knowledgebase](https://docs.hamina.com/) | 英語 | [実習の章](19a-hamina-practice.md)で使った画面と手順の元の資料 |

> どのリンクも 2026年12月14日に開けることを確かめました。Aruba の AOS 8 系の資料は版ごとに分かれていて、ここでは 8.11 系のヘルプを載せています。Juniper の日本語 PDF は Ver 2.5 で、発行日は書かれていません。

---

[← 前の章](appendix-checklist.md) | [目次](README.md) | [次の章 →](sources.md)
