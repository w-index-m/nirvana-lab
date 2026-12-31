# WSL2 と containerlab で Cisco IOL と FRR を動かす手順書(記録シートつき)

Windows の PC 1 台に WSL2 を入れ、その中の containerlab で Cisco IOL(ルータ)と FRR(ルータ)を 1 台ずつ立て、OSPF でつながるところまで進める手順書です。

各ステップの最後に**記録欄**があります。手順どおりに進まなかったところ、出たエラー、どう直したかを書き込んでください。この記録が、あとで「ハマりどころ」をまとめるときの材料になります。

> **この手順書は、まだ誰も通しで試していません。** 書いた時点(2026-12-31)で、公式の文書(Microsoft の WSL、containerlab、WSL-Containerlab、vrnetlab、FRR)の原稿を読んで組み立てました。作業環境には Windows も containerlab も無いので、コマンドを実際に打って確かめたのは、ラボの設計図の書き方の検査(`make check`)だけです。確かめていない所には **(未確認)** と書いています。

## 全体の絵

```mermaid
flowchart LR
  subgraph win["Windows 10 / 11"]
    wt["Windows Terminal"]
  end
  subgraph wsl["WSL2 の Linux(Containerlab ディストリ)"]
    dk["Docker"]
    clab["containerlab"]
    subgraph lab["ラボ iol-frr(管理網 172.30.37.0/24)"]
      r1["r1<br/>Cisco IOL<br/>172.30.37.11"]
      f1["f1<br/>FRR<br/>172.30.37.12"]
      r1 -- "Ethernet0/1 ⇄ eth1<br/>10.0.12.0/24  OSPF" --- f1
    end
    clab --> dk --> lab
  end
  wt -- "wsl -d Containerlab" --> clab
```

- **Windows** で使うのはターミナルの窓だけです。
- **WSL2** は Windows の中で動く小さな Linux です。ラボは全部この中で動きます。
- **Docker** はコンテナ(小さな箱)を動かす道具です。IOL も FRR もコンテナとして動きます。
- **containerlab** は、設計図(`*.clab.yml`)に書いたとおりに、コンテナを並べてケーブルでつなぐ道具です。

## 進め方

| 順番 | やること | どこで打つか | 目安の時間(未確認) |
| --- | --- | --- | --- |
| 0 | 事前チェック(Windows の版・仮想化・メモリ) | Windows | 10 分 |
| 1 | WSL を入れる・新しくする | PowerShell(管理者) | 15 分 + 再起動 |
| 2 | Containerlab 専用の WSL を入れる | Windows | 10 分 |
| 3 | Docker Desktop との連携を切る(使っている人だけ) | Docker Desktop | 5 分 |
| 4 | WSL に渡すメモリと CPU を決める | Windows | 5 分 |
| 5 | Docker と containerlab が動くか確かめる | WSL | 5 分 |
| 6 | ラボのファイルを WSL に置く | WSL | 5 分 |
| 7 | FRR だけのラボで練習する | WSL | 10 分 |
| 8 | Cisco IOL のイメージを作る | Windows + WSL | 30 分 |
| 9 | IOL + FRR の 2 台ラボを立てて確かめる | WSL | 15 分 |
| 10 | 片付ける | WSL | 5 分 |

Cisco IOL を持っていなくても、7 まではそのまま進められます。

## 準備するもの

| もの | 中身 | 補足 |
| --- | --- | --- |
| Windows 10 または 11 | WSL2 が動く版 | IOL と FRR はどちらも「コンテナ型」なので Windows 10 でも動きます。仮想マシン型の機器は Windows 11 だけです(WSL-Containerlab の説明) |
| CPU の仮想化 | BIOS/UEFI で Intel VT-x または AMD-V(SVM)が有効 | 無効だと WSL2 が動きません |
| メモリ | 16 GB 以上あると安心 | IOL は 1 台あたり 768 MB 以上、1 vCPU 以上(containerlab の説明) |
| ディスクの空き | 数十 GB(目安、未確認) | WSL の仮想ディスクは使った分だけ増えます |
| Cisco IOL のファイル | CML(Cisco Modeling Labs)の契約で手に入れたもの | **ネットに置いてあるファイルは使いません。** IOL は検証用で、人に配ったり公開の場所に上げたりもしません |
| ネット接続 | GitHub・quay.io(FRR のイメージ)に届くこと | 会社のネットワークでプロキシがあるときは、ステップ 2 の初回設定で設定できます |

## 書き込み方(記録欄)

各ステップの記録欄に、次の 5 つを書きます。うまくいったステップは「OK」と時間だけで十分です。

| 欄 | 書くこと |
| --- | --- |
| 日時 | 始めた時刻 |
| 結果 | OK / NG / 途中で止めた |
| 起きたこと | 画面に出たエラーはそのままコピーして貼る。スクリーンショットのファイル名でもよい |
| どう直したか | 調べたページ、打ったコマンド、変えた設定 |
| かかった時間 | 詰まった時間も含めて |

---

## ステップ 0: 事前チェック

**何をするか:** WSL2 を入れられる PC か確かめます。

1. Windows の版を見る: キーボードで `Windows キー + R` → `winver` と打って Enter。
2. 仮想化が有効か見る: タスクマネージャー(`Ctrl + Shift + Esc`)→「パフォーマンス」→「CPU」の右下にある**「仮想化: 有効」**。
3. メモリを見る: 同じ画面の「メモリ」。

**うまくいった目安:** Windows 10 か 11 で、「仮想化: 有効」と出ている。

**有効になっていないとき:** PC を再起動して BIOS/UEFI の設定画面に入り、Intel VT-x(Intel Virtualization Technology)または SVM(AMD-V)を有効にします。入り方は PC のメーカーで違います。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(Windows の版 / メモリの量 / CPU):

&nbsp;

---

## ステップ 1: WSL を入れる・新しくする

**何をするか:** WSL2 そのものを入れ、新しい版にします。Containerlab 専用の WSL は **WSL 2.4.4 以上**が要ります。

スタートボタンを右クリック →「ターミナル(管理者)」か「Windows PowerShell(管理者)」を開いて打ちます。

```powershell
wsl --install
```

- WSL がまだ無ければ、入れたあとに**再起動**します。
- すでに入っていると、ヘルプの文が出るだけです。そのときは次へ進みます。
- 0.0% のまま止まるときは、Microsoft の説明にある `wsl --install --web-download -d Debian` を試します(未確認)。

再起動のあと、新しくして版を確かめます。

```powershell
wsl --update
wsl --version
```

**うまくいった目安:** `WSL バージョン: 2.4.4.0` 以上(英語の画面なら `WSL version:`)。

古い Windows 10 で `wsl --install` が使えないときは、Microsoft の「古いバージョンの WSL の手動インストール手順」に沿って、`dism.exe` で 2 つの機能を有効にします(containerlab の説明に同じ手順があります)。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(`wsl --version` の表示):

&nbsp;

---

## ステップ 2: Containerlab 専用の WSL を入れる

**何をするか:** containerlab のチームが用意している WSL のディストリビューション「WSL-Containerlab」を入れます。Docker と containerlab が最初から入っているので、手間が少なく、containerlab の公式の説明もこちらをすすめています。

1. ブラウザで [WSL-Containerlab のリリースページ](https://github.com/srl-labs/wsl-containerlab/releases/latest) を開き、`.wsl` のファイル(説明では `clab.wsl`)をダウンロードします。
2. ダウンロードしたファイルを**ダブルクリック**します。または PowerShell で次を打ちます(パスは自分の場所に合わせます)。

    ```powershell
    wsl --install --from-file C:\Users\<自分>\Downloads\clab.wsl
    ```

3. スタートメニューの「Containerlab」か、PowerShell の次のコマンドで開きます。

    ```powershell
    wsl -d Containerlab
    ```

4. **初回だけ**、設定の画面が出ます。
    - シェル(zsh か bash)とプロンプトの見た目を選ぶ
    - Fira Code のフォントを入れるか選ぶ(説明ではすすめられています)
    - プロキシがあるときは、ここで設定できる
    - Windows の SSH の鍵が WSL にコピーされる(無ければ作られる)
5. 終わったら Windows Terminal を一度閉じて開き直します(見た目の設定を読み直すため)。

既定のユーザーとパスワードは `clab` / `clab` です。初回の設定をやり直すときは、WSL の中で `/etc/oobe.sh` を打ちます。

**うまくいった目安:** Windows Terminal のタブに「Containerlab」が出て、開くと Linux のプロンプトになる。PowerShell で `wsl -l -v` を打つと、`Containerlab` が `VERSION 2` で並ぶ。

**別のやり方(専用の WSL を使わない場合):** Debian の WSL に、公式のスクリプトで Docker と containerlab を入れます。こちらも公式の手順です。

```powershell
wsl --install -d Debian
```

```bash
# Debian の中で
sudo apt update && sudo apt -y install curl
curl -sL https://containerlab.dev/setup | sudo -E bash -s "all"
```

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(ダウンロードしたファイルの名前と版 / 選んだシェル / プロキシの有無):

&nbsp;

---

## ステップ 3: Docker Desktop との連携を切る(使っている人だけ)

**何をするか:** Windows に Docker Desktop が入っていると、WSL の中の Docker とぶつかり、containerlab が動きません。Containerlab の WSL との連携だけを外します。

1. Docker Desktop を開き、右上の歯車(Settings)を押す。
2. 「Resources」→「WSL integration」を開く。
3. 「Containerlab」の連携を**オフ**にする。

Docker Desktop を入れていなければ、このステップは飛ばします。

**うまくいった目安:** 連携の一覧で Containerlab がオフになっている。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## ステップ 4: WSL に渡すメモリと CPU を決める

**何をするか:** WSL2 は何も書かないと、Windows のメモリの 50%、CPU は全部を使います(Microsoft の説明)。IOL と FRR を 2 台動かすだけなら既定のままでも足りるはずですが、Windows 側が重くなるときは上限を決めます。

Windows のエクスプローラーのアドレス欄に `%UserProfile%` と打って開き、`.wslconfig` というファイルを作ります(メモ帳で作るときは、`.wslconfig.txt` にならないように「ファイルの種類: すべてのファイル」で保存します)。

```ini
[wsl2]
memory=8GB
processors=4
```

書いたら PowerShell で WSL を止めます。Microsoft の説明では、止まってから **8 秒ほど**待ってから開き直すと設定が効きます。

```powershell
wsl --shutdown
```

WSL を開き直して確かめます。

```bash
free -h
nproc
```

**うまくいった目安:** `free -h` の Mem の total が 8GB 前後、`nproc` が 4。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(決めたメモリと CPU):

&nbsp;

---

## ステップ 5: Docker と containerlab が動くか確かめる

**何をするか:** WSL の中で、道具がそろっているか確かめます。ここからは**WSL のターミナル**で打ちます。

```bash
docker version
clab version
```

`permission denied` と出たら、頭に `sudo` を付けて打ち直します。

**うまくいった目安:** `docker version` に Client と Server の両方が出る。`clab version` に版の番号が出る。

ラボのファイルを取ってくるのに使う道具も確かめます。無ければ入れます(専用の WSL に最初から入っているかは未確認)。

```bash
git --version
make --version
python3 --version
# 無いものがあれば
sudo apt update && sudo apt -y install git make python3
```

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(docker と containerlab の版):

&nbsp;

---

## ステップ 6: ラボのファイルを WSL に置く

**何をするか:** このリポジトリ(nirvana-lab)を WSL の中のホーム(`~`)に取ってきます。**ファイルは必ず WSL 側に置きます。** Windows 側(`/mnt/c/...`)に置くと遅く、ファイルの権限も崩れやすいです。

```bash
cd ~
git clone https://github.com/w-index-m/nirvana-lab.git
cd ~/nirvana-lab/iac/ai-command-lab
make check
```

`make check` は設計図の書き方だけを確かめます(機器は立てず、sudo も要りません)。

**うまくいった目安:** 設計図ごとに `OK(ラボ …、機器 … 台、リンク … 本、管理 …)` と並ぶ。

リポジトリが非公開でログインを求められたときは、GitHub の認証(`gh auth login` など)をしてからやり直します。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## ステップ 7: FRR だけのラボで練習する

**何をするか:** Cisco のイメージが要らない、FRR 3 台の三角形のラボで、立てる → 確かめる → 片付けるの流れを 1 回通します。FRR のイメージは、初回に自動でダウンロードされます。

```text
   f1 ──── f2
     \    /
      \  /
       f3        3 台とも OSPF area 0
```

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=frr-triangle.clab.yml
```

`make up` は中で `sudo containerlab deploy` を打つので、パスワードを聞かれたら WSL のユーザーのパスワード(専用の WSL なら既定は `clab`)を入れます。最後に機器の一覧が出ます。

OSPF の隣が見えるか確かめます(30 秒〜1 分ほど待ってから)。

```bash
docker exec -it clab-frr-triangle-f1 vtysh -c "show ip ospf neighbor"
```

**うまくいった目安:** 隣の 2 台が `Full` の状態で並ぶ。

終わったら片付けます。

```bash
make down TOPO=frr-triangle.clab.yml
```

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(`show ip ospf neighbor` の表示を貼る):

&nbsp;

---

## ステップ 8: Cisco IOL のイメージを作る

**何をするか:** CML に入っている IOL のファイルを取り出し、vrnetlab という道具で Docker のイメージにします。

```mermaid
flowchart LR
  iso["CML の refplat ISO<br/>(契約で入手)"] -- "IOL のファイルを取り出す" --> vr["vrnetlab<br/>cisco/iol"]
  vr -- "make IMAGE=… docker-build" --> img["Docker イメージ<br/>vrnetlab/cisco_iol:17.18.02"]
  img --> clab["containerlab で使う"]
```

### 8-1. ライセンスについて

- IOL は **CML の契約(Personal など)で手に入れたもの**を使います。ネットに置いてあるファイルは使いません。
- IOL は検証用で、実機には入りません。作ったイメージを人に配ったり、公開のレジストリに上げたりもしません。

### 8-2. CML から IOL のファイルを取り出す

CML の refplat(リファレンスプラットフォームの ISO)の中にあります。CML の版で形が違います(vrnetlab の `cisco/iol/README.md`、2026-12-31 に確認)。

| CML の版 | ルータ(IOL)のファイル | スイッチ(IOL-L2)のファイル | vrnetlab に置くときの名前 | できるイメージのタグ |
| --- | --- | --- | --- | --- |
| 2.10 以降 | `iol-xe-17-18-02.tar.gz` | `ioll2-xe-17-18-02.tar.gz` | **そのまま**(名前を変えない) | `17.18.02` / `L2-17.18.02` |
| 2.9 以前 | `x86_64_crb_linux-adventerprisek9-ms` | `x86_64_crb_linux_l2-adventerprisek9-ms` | `cisco_iol-17.12.01.bin` / `cisco_iol-L2-17.12.01.bin` | `17.12.01` / `L2-17.12.01` |

- 版の数字(17.18.02 など)は、手元の ISO の中のファイル名に合わせます。
- この手順書の 2 台ラボで使うのは**ルータの方だけ**です。
- ISO は Windows でダブルクリックすると開けます。取り出したファイルは、Windows のダウンロードフォルダなどにコピーしておきます。
- vrnetlab の説明では、前提に「Cisco のライセンスと `.iourc` ファイル」が挙がっています。2.10 以降は ISO の中のファイルから自動で取り出されます。2.9 以前で `.iourc` をどう用意するかは、説明に書かれていません(未確認)。

### 8-3. vrnetlab でイメージにする

WSL のターミナルで打ちます。`<自分>` は Windows のユーザー名に置き換えます。

```bash
cd ~
git clone https://github.com/srl-labs/vrnetlab.git
cd ~/vrnetlab/cisco/iol
cp /mnt/c/Users/<自分>/Downloads/iol-xe-17-18-02.tar.gz .
make IMAGE=iol-xe-17-18-02.tar.gz docker-build
docker images | grep cisco_iol
```

CML 2.9 以前のときは、名前を変えて置いてから作ります。

```bash
cp /mnt/c/Users/<自分>/Downloads/x86_64_crb_linux-adventerprisek9-ms ./cisco_iol-17.12.01.bin
make IMAGE=cisco_iol-17.12.01.bin docker-build
```

**うまくいった目安:** `docker images` に次のような行が出る。

```text
vrnetlab/cisco_iol   17.18.02   ...
```

この `17.18.02` が、次のステップで使う**タグ**です。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(CML の版 / 使ったファイル名 / できたタグ):

&nbsp;

---

## ステップ 9: IOL + FRR の 2 台ラボを立てて確かめる

**何をするか:** IOL のルータ r1 と FRR のルータ f1 を 1 本のケーブルでつなぎ、OSPF で互いのループバックが見えるところまで確かめます。設計図は [`iac/ai-command-lab/iol-frr.clab.yml`](../iac/ai-command-lab/iol-frr.clab.yml) です。

```text
  ┌──────────────┐  Ethernet0/1      eth1  ┌──────────────┐
  │ r1  Cisco IOL│ 10.0.12.1 ───── 10.0.12.2│ f1  FRR      │
  │ Lo0 1.1.1.1  │       OSPF area 0        │ lo  2.2.2.2  │
  └──────────────┘                          └──────────────┘
   管理 172.30.37.11                          管理 172.30.37.12
```

| 機器 | 種類 | 管理 IP | 入り方 | ループバック |
| --- | --- | --- | --- | --- |
| r1 | Cisco IOL | 172.30.37.11 | `ssh admin@172.30.37.11`(パスワード `admin`) | 1.1.1.1/32 |
| f1 | FRR | 172.30.37.12 | `ssh admin@172.30.37.12`(パスワード `admin`、vtysh が開く) | 2.2.2.2/32 |

### 9-1. 立てる

`IOL_IMAGE=` に、ステップ 8 で作ったイメージの名前を入れます。

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=iol-frr.clab.yml IOL_IMAGE=vrnetlab/cisco_iol:17.18.02
```

**うまくいった目安:** 最後に機器の一覧が出て、r1 と f1 の 2 行が並ぶ。

### 9-2. IOL 側で確かめる

IOL は起動に少し時間がかかります(どのくらいかは未確認。1〜2 分待ってから)。

```bash
ssh admin@172.30.37.11
```

```text
show ip interface brief
show ip ospf neighbor
show ip route ospf
ping 2.2.2.2 source Loopback0
exit
```

**うまくいった目安:**

| コマンド | 見るところ |
| --- | --- |
| `show ip interface brief` | Ethernet0/1 が 10.0.12.1 で up / up |
| `show ip ospf neighbor` | Neighbor ID 2.2.2.2 が `FULL` |
| `show ip route ospf` | `O 2.2.2.2 [110/…] via 10.0.12.2` |
| `ping 2.2.2.2 source Loopback0` | `!!!!!`(成功率 100 パーセント) |

### 9-3. FRR 側で確かめる

```bash
ssh admin@172.30.37.12
```

```text
show ip ospf neighbor
show ip route
exit
```

ping は FRR のコンテナの Linux から打ちます。

```bash
docker exec clab-iol-frr-f1 ping -c 3 -I 2.2.2.2 1.1.1.1
```

**うまくいった目安:** `show ip ospf neighbor` に 1.1.1.1 が `Full`、`show ip route` に `O>* 1.1.1.1/32`、ping が `3 received`。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

メモ(r1 の `show ip ospf neighbor` / f1 の `show ip route` の表示を貼る):

&nbsp;

---

## ステップ 10: 片付ける

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make down TOPO=iol-frr.clab.yml IOL_IMAGE=vrnetlab/cisco_iol:17.18.02
```

containerlab は片付けのときも設計図を読み直すので、`IOL_IMAGE=` は立てたときと同じものを渡します。

WSL ごと止めたいときは、PowerShell で次を打ちます。

```powershell
wsl --shutdown
```

**うまくいった目安:** `docker ps` に `clab-iol-frr-` で始まるコンテナが残っていない。

**記録欄**

| 日時 | 結果 | 起きたこと | どう直したか | かかった時間 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## 困ったとき(公式の文書に書かれている注意)

ここに挙げたのは、公式の文書に書かれている注意と、このリポジトリのひな形を作るときに気をつけた点です。**実際に起きるかは試していません。** 起きたら、そのステップの記録欄に書いてください。

| 起きること | ありそうな原因 | 直し方 |
| --- | --- | --- |
| WSL が起動しない / 仮想化のエラー | BIOS/UEFI で仮想化が無効 | ステップ 0 に戻る |
| `.wsl` のファイルを開けない | WSL が 2.4.4 より古い | `wsl --update` |
| 「Nested virtualization is not supported」と出る | Windows 10、または WSL の入れ子の仮想化がオフ | IOL と FRR(コンテナ型)には関係ないので、そのまま進めてよいはず(未確認)。仮想マシン型を使うときは Windows 11 で「WSL Settings」→「Optional features」→「Enable nested virtualization」 |
| containerlab が Docker につながらない | Docker Desktop の連携が有効 | ステップ 3 |
| `make up` で IOL のイメージを pull しようとして失敗する | `IOL_IMAGE=` のタグが、作ったイメージと違う | `docker images \| grep cisco_iol` のタグをそのまま渡す |
| OSPF が `EXSTART` / `ExStart` のまま止まる | リンクの MTU が IOL(1500)とそろっていない | ひな形ではリンクに `mtu: 1500` を書いてある。自分で書いた設計図なら同じ行を足す |
| 設定ファイルを直したのに反映されない | 最初の設定(startup-config)が効くのは最初の起動だけ | `make down` してから `make up`(または `make reset`) |
| `ssh` で `REMOTE HOST IDENTIFICATION HAS CHANGED` | 立て直すと機器の鍵が変わる | `ssh-keygen -R 172.30.37.11` を打ってからつなぎ直す |
| 管理 IP に、社内のネットワークや VPN と同じ番号がある | 管理網(172.30.37.0/24)が重なっている | 設計図の `mgmt` の `ipv4-subnet` と `mgmt-ipv4` を、重ならない番号に変える |
| Windows のアプリ(TeraTerm など)から管理 IP に届かない | 管理網は WSL の中にある | WSL のターミナルから `ssh` する。Windows から入りたいときは、WSL-Containerlab の説明にある「Windows に静的ルートを足す」方法がある(未確認) |
| しばらく放っておくとラボが止まっている | ターミナルを全部閉じると WSL が止まる | ラボを使う間はターミナルを 1 つ開いておく |
| とても遅い | ファイルを `/mnt/c` の下に置いている | ステップ 6 のとおり `~` の下に置く |
| containerlab が動かない(IPv6 関係) | カーネルで IPv6 を無効にしている | containerlab の前提では IPv6 を無効にしない |

## 記録のまとめ

全部終わったら、ここに一覧で書きます。記事にするときは、この表と各ステップの記録欄をもとに組み立てます。

| ステップ | 結果 | 詰まった時間 | ひとことメモ |
| --- | --- | --- | --- |
| 0 事前チェック |  |  |  |
| 1 WSL |  |  |  |
| 2 Containerlab の WSL |  |  |  |
| 3 Docker Desktop |  |  |  |
| 4 メモリと CPU |  |  |  |
| 5 Docker と containerlab |  |  |  |
| 6 ラボのファイル |  |  |  |
| 7 FRR だけのラボ |  |  |  |
| 8 IOL のイメージ |  |  |  |
| 9 IOL + FRR |  |  |  |
| 10 片付け |  |  |  |

いちばん時間がかかったところ:

&nbsp;

手順書と違っていたところ(この手順書を直すため):

&nbsp;

## 確かめたこと・まだのこと

| 項目 | 状態 |
| --- | --- |
| WSL・WSL-Containerlab・containerlab・vrnetlab・FRR の手順 | 公式の原稿(GitHub 上)を 2026-12-31 に読んで確認 |
| 2 台ラボの設計図 `iol-frr.clab.yml` | `make check` とリポジトリの試験(`tests/test_ai_command_lab.py`)は通った |
| Windows での WSL の導入、`make up`、OSPF の隣接、ping | **未確認**(この手順書を使って初めて試す) |
| 各ステップの所要時間、IOL の起動にかかる時間 | **未確認**(表の時間は目安) |
| 専用の WSL に git・make・python3 が入っているか | **未確認** |
| リンクの MTU をそろえないと OSPF が止まるか | **未確認**(ひな形ではそろえてある) |

## 出典

- Microsoft: [WSL のインストール](https://learn.microsoft.com/ja-jp/windows/wsl/install) / [WSL の詳細設定(.wslconfig)](https://learn.microsoft.com/ja-jp/windows/wsl/wsl-config)
- containerlab: [Windows(WSL)](https://containerlab.dev/windows/) / [インストール](https://containerlab.dev/install/) / [Cisco IOL](https://containerlab.dev/manual/kinds/cisco_iol/) / [FRR](https://containerlab.dev/manual/kinds/frr/)
- [WSL-Containerlab(srl-labs/wsl-containerlab)](https://github.com/srl-labs/wsl-containerlab)
- [vrnetlab の Cisco IOL の説明(srl-labs/vrnetlab の cisco/iol/README.md)](https://github.com/srl-labs/vrnetlab/blob/master/cisco/iol/README.md)
- このリポジトリ: [AI コマンド実行ラボの設計メモ](ai-driven-command-lab.md) / [ラボのひな形の README](../iac/ai-command-lab/README.md)
