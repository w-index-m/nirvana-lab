# 第11章 Cisco の中の2択: Catalyst Center と Meraki

![Cisco の2つの管理方式と、重なってきた部分](images/cisco-1.svg)

*図: Cisco の2つの管理方式と、重なってきた部分*

Cisco 自身の説明では、Meraki は「クラウドで簡単に」使いたい顧客向け、Catalyst は「強力で細かく作り込める」方式で、オンプレが必要な顧客、クラウドを避けたい顧客、インターネットから切り離した(閉域の)環境向けです。Catalyst Center は 9800 の上に置く管理・分析の仕組みで、9800 は Catalyst Center がなくても動きます。

差が出るのは**どこで動くか**と**どこまで作り込めるか**です。下の表は Cisco の無線ライセンス機能表にある項目で、上位の段階(Advantage)でしか使えないものは「Adv」と書いています。

| できること | Catalyst Center + 9800 | Meraki Dashboard |
| --- | --- | --- |
| **置き場所** | ○ 自社の専用機、または仮想(ESXi、AWS、Azure) | ○ Cisco のクラウド |
| **インターネットなしの閉域** | ○ Cisco が閉域向けとして勧めている | × クラウドにつながることが前提 |
| **CLI での細かい設定** | ○ 9800 は CLI と GUI の両方 | × 画面での設定が中心(推測: 細かい作り込みは 9800 ほどできない) |
| **初期設定の自動化** | ○ Plug and Play、拠点の設計と一括設定 | ○ ゼロタッチ(箱から出して挿すだけ) |
| **ソフト更新** | ○ イメージ管理(SWIM)、パッチ管理は Adv | ○ 自動のファーム更新 |
| **SD-Access(ファブリック)** | ○ Adv | × 機能表に記載なし |
| **グループで通信を分ける** | ○ ISE 連携のグループポリシー、柔軟なセグメンテーション(Adv) | ○ RADIUS とポリシー、Adaptive Policy(Adv) |
| **健康状態の画面** | ○ 全体・ネットワーク・端末・アプリの健康画面 | ○ Experience Metrics など |
| **AI 分析・原因の推定** | △ Adv: AI Network Analytics、問題の検出と対処の案内、Machine Reasoning Engine、Client 360 など | △ Adv: AI による設定の提案。Client 360 なども Cisco の資料に載る |
| **パケットキャプチャ** | △ Adv: Intelligent Capture とスペクトラム分析 | ○ Intelligent Capture。Adv で AI Packet Capture |
| **電波の自動調整** | ○ 最適化 RF。Adv で AI-RRM | ○ AutoRF。Adv で AI-RRM |
| **ゲスト用のログイン画面** | △ Adv: ISE を使ったゲストの自動設定 | ○ スプラッシュページが標準 |
| **位置情報** | ○ Cisco Spaces Essentials。Adv で AP の自動位置推定、Spaces Advantage | ○ 位置分析、Spaces Essentials、Scanning API。Adv で AP の自動位置推定 |
| **API・自動化** | ○ DevOps 連携。Adv で他社製品との連携 | ○ Automation API と Scanning API |
| **大規模・多拠点** | ○ Global Manager で複数の Catalyst Center をまとめて見る | ○ 1つの画面で多拠点(Cisco は規模の数字を出していない) |

> ○ = 使える、△ = 上位の段階(Advantage)で使える、× = 使えない、または機能表に記載がない。表は Cisco Wireless Licensing Feature Matrix に基づきます。「推測」と書いた部分は Cisco の資料にはない、この表の読み取りです。

### 重なってきた部分

- **同じ AP**: Wi-Fi 7 の AP(CW917x)は、9800 でも Meraki でも管理できます(第12章)。
- **同じライセンス**: Cisco Networking Subscription はオンプレでもクラウドでも同じ形です。ただし統一されたのは今のところ Wi-Fi 7 の AP だけで、Wi-Fi 6/6E は従来どおり別のライセンスです。
- **まとめて見る**: Meraki の画面で Catalyst 機器を監視する機能(Cloud Monitoring for Catalyst)と、両方に使える AI アシスタントがあります。スイッチでも C9350 のように、どちらでも管理できる機種が出ています。

> **選び方の目安(推測)**: ネットワーク担当が少なく拠点が多いなら Meraki、閉域が必要、SD-Access や ISE で細かく分けたい、CLI で作り込みたいなら Catalyst Center と 9800、というのが Cisco の説明から読み取れる分け方です。どちらにするかは、上位の段階を買うかどうかで使える機能が大きく変わる点も含めて決めます。

---

[← 前の章](10-vendor.md) | [目次](README.md) | [次の章 →](12-lock.md)
