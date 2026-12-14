# 第4章 SSIDをVLANに降ろす場所が、設計の中心になる

### ローカルスイッチング

通信はAPから直接スイッチへ。APがつながるスイッチポートはクライアントVLANを通すトランクにし、DHCPサーバが別VLANならSVIにIPヘルパーを設定する。ACLはAPに配る。

### 中央スイッチング

通信はCAPWAPでWLCまで運ばれ、WLCで有線に出る。VLANはWLC側に必要で、ACLもWLCに集まる。APのスイッチポートはAP管理用VLANだけでよい。

### Catalyst 9800は「3つのタグ」で組み立てる

| タグ | 中身 | 有線でいうと |
| --- | --- | --- |
| Policy Tag | SSID(WLAN Profile)とPolicy Profile(VLANやACL)の対応表 | ポートにVLANを割り当てる設定 |
| Site Tag | ローカルモードかFlexConnectか、Flex Profile(APが知るべきVLANとネイティブVLAN) | 拠点ごとのテンプレート |
| RF Tag | 2.4/5/6GHzの電波設定(RF Profile) | 物理層の設定 |

### Aruba AOS 10とMistの考え方

Aruba AOS 10には、APで降ろす**ブリッジ**、ゲートウェイへGRE(IPsec内)で運ぶ**トンネル**、VLANで分ける**ミックス**の3つがあります。ブリッジだけで組む場合、HPEの検証値は1つのVLANドメインあたりAP 500台・クライアント5,000台までで、L3の境界をまたぐとIPが変わる「ハードローミング」になります。Mistも通常はAPで降ろし、集約が要るSSIDだけMist Edgeへトンネルします。

---

[← 前の章](03-join.md) | [目次](README.md) | [次の章 →](05-rf.md)
