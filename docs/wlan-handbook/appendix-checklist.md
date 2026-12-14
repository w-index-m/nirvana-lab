# 付録A メーカー別の導入チェックリスト

![メーカー別の要点(詳しくは表)](images/check-1.svg)

*図: メーカー別の要点(詳しくは表)*

各章の内容を、メーカーごとに導入の順に並べ直したものです。「未確認」の項目は、販売店かメーカーの資料で確かめてください。

| 項目 | Cisco Catalyst 9800 | Cisco Meraki | Juniper Mist | HPE Aruba AOS 10 |
| --- | --- | --- | --- | --- |
| **アカウント** | Smart Account(CSSM) | Dashboard の組織 | Mist の組織(地域を選ぶ) | HPE GreenLake と Central |
| **管理する機器** | 9800(アプライアンスか仮想) | 不要(クラウド) | 不要(トンネルするなら Mist Edge) | トンネルするならゲートウェイ |
| **AP のライセンス** | Essentials / Advantage([ライセンス](24-lic.md)) | Co-term か Subscription | AP ごとの SUB-MAN(必須)。Marvis は SUB-VNA | Central Foundation / Advanced |
| **AP が相手を探す** | DHCP 43、DNS、静的指定 | 外向きにクラウド | DHCP、DNS、外向きにクラウド | 外向きにクラウド |
| **FW で開ける** | UDP 5246/5247 | UDP 7351、HTTPS、DNS、NTP | TCP 443 | TCP 443。GW へ GRE と UDP 4500 |
| **802.1X の判断役** | ISE など別の RADIUS | Access Manager か外部 RADIUS | Access Assurance か外部 RADIUS | Central NAC か ClearPass |
| **国の設定** | Wi-Fi 7 AP は設置後に国を決める | 未確認 | 未確認 | 未確認 |
| **版の条件** | Wi-Fi 7 AP は 17.15.2 以降 | 6GHz の WPA3 移行モードは MR 31.1 / 32.1 以降 | WPA3 の MPSK は 0.14 以降 | 他社の機器を NAC で扱うなら GW が 10.7.2 以降 |
| **クラウドが切れたら** | オンプレなので影響なし | 接続済みの端末は続く。設定変更は不可 | Site Survivability を入れれば EAP-TLS と MAB は続く | 今の電波計画は残る。認証の動きは未確認 |

---

[← 前の章](33-care.md) | [目次](README.md) | [次の章 →](appendix-manuals.md)
