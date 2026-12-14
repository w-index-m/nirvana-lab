# 第6章 認証は、会社用は802.1X、ゲストは暗号化つきのオープン

| 方式 | しくみ | 使いどころ |
| --- | --- | --- |
| WPA3-Personal(SAE) | 共通パスワード。総当たりに強い交換方式 | 小規模、IoT |
| WPA3-Enterprise | 802.1XでユーザーごとにRADIUS認証。192bitモードもある | 社員用SSID |
| 移行モード | WPA2とWPA3を同じSSIDで混在 | 古い端末が残る間だけ |
| OWE(Enhanced Open) | パスワードなしで通信を暗号化 | ゲスト、キャプティブポータルと併用 |

WPA3では管理フレーム保護(PMF)が必須です。CiscoのWPA3-Enterpriseの192bitモードは、一部のAPとFlexConnectでは使えません。

---

[← 前の章](05-rf.md) | [目次](README.md) | [次の章 →](07-cauth.md)
