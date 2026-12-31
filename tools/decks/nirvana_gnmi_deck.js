// 「ニルヴァーナで gNMI の値を見る(gnmic → Prometheus 経由)」のスライド。中身は docs/nirvana-gnmi-via-gnmic.md
//   NODE_PATH=<pptxgenjs のある node_modules> node tools/decks/nirvana_gnmi_deck.js docs/slides/nirvana-gnmi-via-gnmic.pptx
// リポジトリのルートで実行する(docs/images を読む)。見た目は wsl2_containerlab_guide_deck.js に合わせる。
"use strict";
const pptxgen = require("pptxgenjs");
const OUT = process.argv[2] || "nirvana-gnmi-via-gnmic.pptx";
const C = {
  ink: "16202A", deep: "0E3B43", paper: "FFFFFF", mist: "EEF4F4", amber: "F2A541", teal: "1F8A7E", red: "C8433F", blue: "2F6690",
  gray: "5F6B7A", line: "CFDCDC", mint: "D9F0EC", sand: "FCEBD2", rose: "F6DEDD", sky: "DBE8F3", brown: "8A5A12", sub: "4D5B66",
  pale: "C9DCDC", foot: "8FB3B6", code: "10262B",
};
const F = "メイリオ", MONO = "Consolas", W = 13.333, X0 = 0.6, XW = W - 1.2, IMG = "docs/images/";
const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE";
pptx.theme = { headFontFace: F, bodyFontFace: F };
pptx.title = "ニルヴァーナで gNMI の値を見る(gnmic → Prometheus 経由)";
let page = 0;

function base(label, title, notes, dark) {
  const s = pptx.addSlide();
  page++;
  s.background = { color: dark ? C.deep : C.paper };
  s.addShape("rect", { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
  if (label) txt(s, label, { x: X0, y: 0.24, w: XW, h: 0.3, fontSize: 12, bold: true, color: dark ? C.amber : C.teal });
  if (title) txt(s, title, { x: X0, y: 0.58, w: XW, h: 0.62, fontSize: 26, bold: true, color: dark ? C.paper : C.deep });
  txt(s, "ニルヴァーナで gNMI の値を見る", { x: X0, y: 7.05, w: 9, h: 0.3, fontSize: 10, color: dark ? C.foot : C.gray });
  txt(s, String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontSize: 10, color: dark ? C.foot : C.gray, align: "right" });
  if (notes) s.addNotes(notes);
  return s;
}
function txt(s, text, o) { s.addText(text, Object.assign({ fontFace: F, fontSize: 14, color: C.ink, margin: 0, valign: "top" }, o)); }
function box(s, x, y, w, h, fill, line) {
  s.addShape("roundRect", { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: line || fill, width: 1 } });
}
function num(s, n, x, y, d, fill) {
  s.addShape("ellipse", { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
  txt(s, String(n), { x, y, w: d, h: d, fontSize: 14, bold: true, color: C.paper, align: "center", valign: "middle" });
}
function code(s, lines, x, y, w, fz = 13) {
  const h = 0.32 + lines.length * (fz * 1.35) / 72;
  box(s, x, y, w, h, C.code);
  txt(s, lines.join("\n"), { x: x + 0.18, y: y + 0.12, w: w - 0.3, h: h - 0.22, fontFace: MONO, fontSize: fz, color: "E6F2F0", lineSpacing: Math.round(fz * 1.35) });
  return h;
}
function arrow(s, x, y, w, color) { s.addShape("line", { x, y, w, h: 0, line: { color: color || C.gray, width: 2.25, endArrowType: "triangle" } }); }
function table(s, rows, y, colW, fz = 13, rowH = 0.5, x = X0) {
  const w = colW.reduce((a, b) => a + b, 0);
  const cell = (c, o) => ({ text: c.replace(/`/g, ""), options: Object.assign({ fontSize: fz, valign: "middle", fontFace: /^`/.test(c) ? MONO : F }, o) });
  const body = rows.slice(1).map((r, i) => r.map((c, j) => cell(c, { color: C.ink, bold: j === 0, fill: { color: i % 2 ? C.paper : C.mist } })));
  s.addTable([rows[0].map((c) => cell(c, { bold: true, color: C.paper, fill: { color: C.deep } })), ...body],
    { x, y, w, colW, rowH, border: { type: "solid", pt: 0.5, color: C.line }, margin: [3, 7, 3, 7] });
}
function note(s, head, text, y, h, fill = C.sand, line = C.amber, color = C.brown) {
  box(s, X0, y, XW, h, fill, line);
  txt(s, [{ text: head + "  ", options: { bold: true, color } }, { text }], { x: X0 + 0.25, y, w: XW - 0.5, h, fontSize: 14, valign: "middle" });
}
function pic(s, path, x, y, w, ratio, cap) {
  s.addImage({ path, x, y, w, h: w / ratio, altText: cap });
  if (cap) txt(s, cap, { x, y: y + w / ratio + 0.06, w, h: 0.28, fontSize: 11, color: C.sub });
}
const bullets = (a, fz) => a.map((t) => ({ text: t, options: { bullet: { indent: 14 }, breakLine: true, fontSize: fz, paraSpaceAfter: 7 } }));

// 1 表紙
{
  const s = base("", "", "gnmic と Prometheus を間に挟んで、Catalyst の gNMI の値をニルヴァーナに出す方法です。ラボと、実機の WS-C3650(IOS XE 16.12.11)で確かめた内容をまとめました。", true);
  txt(s, "ニルヴァーナで\ngNMI の値を見る", { x: 0.9, y: 1.5, w: 11, h: 1.9, fontSize: 44, bold: true, color: C.paper });
  txt(s, "gnmic → Prometheus(ヴァルハラ)経由", { x: 0.9, y: 3.6, w: 11, h: 0.6, fontSize: 24, color: C.amber, bold: true });
  txt(s, "仕組み・設定・実機 Catalyst 3650 でつまずいた所", { x: 0.9, y: 4.3, w: 11, h: 0.5, fontSize: 18, color: C.pale });
  txt(s, "確かめた環境: WS-C3650-24TD / IOS XE 16.12.11、Windows 11 + WSL、Prometheus 2.54.1", { x: 0.9, y: 6.3, w: 11, h: 0.4, fontSize: 13, color: C.foot });
}
// 2 流れ
{
  const s = base("全体の流れ", "装置の値は、4 つの箱を通って画面に出る",
    "ニルヴァーナは gNMI を直接は話しません。gnmic が装置から受け取り、Prometheus が貯め、ニルヴァーナが読みます。向きに注意: 装置から gnmic へは装置が送ってきます。gnmic から先は、Prometheus とニルヴァーナが取りに行きます。");
  const b = [["Catalyst", "値を持つ装置", "gNMI サーバー\n:50052", C.sky, C.blue], ["gnmic", "通訳", "購読して受け取り、\n:9804/metrics に出す", C.mint, C.teal],
    ["Prometheus", "ためる場所(ヴァルハラ)", "定期的に取りに行き、\n履歴を持つ :9090", C.mint, C.teal], ["ニルヴァーナ", "見る画面", "流量と断を\n3D で表示 :8091", C.sand, C.amber]];
  b.forEach(([a, r, d, fill, ln], i) => {
    const x = X0 + i * 3.16;
    box(s, x, 1.85, 2.65, 2.2, fill, ln);
    txt(s, a, { x, y: 2.0, w: 2.65, h: 0.45, fontSize: 20, bold: true, align: "center", color: C.deep });
    txt(s, r, { x, y: 2.48, w: 2.65, h: 0.35, fontSize: 13, align: "center", color: C.sub });
    txt(s, d, { x: x + 0.1, y: 2.98, w: 2.45, h: 0.9, fontSize: 14, align: "center" });
    if (i < 3) arrow(s, x + 2.69, 2.95, 0.43);
  });
  ["装置が送ってくる", "Prometheus が取りに行く", "ニルヴァーナが取りに行く"].forEach((t, i) => txt(s, t, { x: X0 + i * 3.16 + 1.75, y: 4.2, w: 2.35, h: 0.3, fontSize: 12, align: "center", color: C.gray }));
  txt(s, "画面に出すもの", { x: X0, y: 4.85, w: 5, h: 0.35, fontSize: 16, bold: true, color: C.deep });
  txt(s, bullets(["流量: ポートの送受信バイト数(カウンタ)が増える速さから計算", "リンクの断: ポートの状態 oper-status(UP / DOWN / LOWER_LAYER_DOWN)"], 15), { x: X0, y: 5.28, w: XW, h: 1.2 });
}
// 3 gNMI とは
{
  const s = base("gNMI とは", "装置のほうから、名前の付いた値を送ってもらう",
    "gNMI は、gRPC という通信の上で装置の設定と状態をやりとりする決まりです。操作は Capabilities、Get、Set、Subscribe の 4 つで、ここで使うのは Subscribe(購読)だけです。設定は変えません。");
  table(s, [["", "SNMP", "gNMI"], ["取り方", "監視側が毎回聞きに行く(ポーリング)", "一度頼むと、頼んだ間隔で装置が送り続ける(購読)"],
    ["値の名前", "番号(OID)  例 1.3.6.1.2.1.31.1.1.1.6", "読める道すじ  例 /interfaces/interface/state/counters"],
    ["通信", "UDP 161", "gRPC(TCP。IOS XE の暗号化なしは 50052)"], ["この資料での役割", "CPU・経路など、gNMI で取っていないもの", "ポートの流量と状態"]], 1.5, [2.2, 4.9, 5.03], 14, 0.66);
  note(s, "使うのは「読む」だけ", "gNMI には設定を変える操作(Set)もありますが、この構成では使いません。", 5.35, 0.7, C.mint, C.teal, C.teal);
}
// 4 なぜ挟むか
{
  const s = base("この構成の理由", "なぜ gnmic と Prometheus を挟むのか",
    "ニルヴァーナに gNMI を直接話させることもできますが、間に挟むほうが得なことが 3 つあります。短所は、動かすものが増えることです。");
  [["1", "履歴が残る", "Prometheus が値をためるので、過去の再生や、ふだんとの比較ができます。画面を閉じている間の値も残ります。"],
    ["2", "SNMP と同じ口で読める", "SNMP の値も同じ Prometheus に入れられます。ニルヴァーナは 1 か所を読むだけです。"],
    ["3", "ほかの道具でも使える", "同じ値を Grafana などからも見られます。gNMI を話せない道具でも使えます。"]].forEach(([n, h, d], i) => {
    const x = X0 + i * 4.13;
    box(s, x, 1.6, 3.87, 3.0, C.mist, C.line);
    num(s, n, x + 0.25, 1.85, 0.42, C.teal);
    txt(s, h, { x: x + 0.8, y: 1.85, w: 2.95, h: 0.42, fontSize: 17, bold: true, color: C.deep, valign: "middle" });
    txt(s, d, { x: x + 0.25, y: 2.55, w: 3.4, h: 1.9, fontSize: 14, lineSpacingMultiple: 1.2 });
  });
  note(s, "短所", "動かすものが gnmic と Prometheus の 2 つ増えます。次のページからの「操作パネル」が、用意と起動をまとめて引き受けます。", 5.0, 0.8);
}
// 5 装置
{
  const s = base("手順 1 ・ 装置", "Catalyst で gNMI を有効にする",
    "16 系では netconf-yang も要ります。gNMI の土台になる仕組みを起こすためです。設定してから使えるまで 1 から 3 分かかります。最後に write memory を忘れると、再起動で消えます。");
  txt(s, "IOS XE 16.x(例: 3650 の 16.12)", { x: X0, y: 1.4, w: 6, h: 0.35, fontSize: 15, bold: true, color: C.teal });
  code(s, ["aaa new-model", "aaa authentication login default local", "aaa authorization exec default local", "username admin privilege 15 secret <パスワード>", "netconf-yang", "gnmi-yang", "gnmi-yang server", "end", "write memory"], X0, 1.8, 6.4, 15);
  txt(s, "17.x では gnmi-yang の代わりに gnxi / gnxi server", { x: X0, y: 4.95, w: 6.4, h: 0.35, fontSize: 13, color: C.sub });
  txt(s, "確かめ方", { x: 7.5, y: 1.4, w: 5, h: 0.35, fontSize: 15, bold: true, color: C.teal });
  code(s, ["show platform software \\", "  yang-management process"], 7.5, 1.8, 5.23, 14);
  txt(s, "gnmib が Running になるまで 1〜3 分待ちます。", { x: 7.5, y: 2.7, w: 5.23, h: 0.4, fontSize: 14 });
  code(s, ["show clock"], 7.5, 3.4, 5.23, 14);
  txt(s, "時計がずれていないかも見ておきます。後でつまずく原因になります(実機でつまずいた所のページ)。", { x: 7.5, y: 4.05, w: 5.23, h: 0.8, fontSize: 14 });
  note(s, "注意", "この設定の gNMI は暗号化されません。監視用の閉じたネットワークで使い、外に見える所では暗号化ありの方式にします。", 5.7, 0.8, C.rose, C.red, C.red);
}
// 6 操作パネル
{
  const s = base("手順 2 ・ いちばん簡単な方法", "操作パネルに IP とパスワードを入れて「開始」",
    "Windows では start-nirvana.bat をダブルクリックすると、ブラウザに操作パネルが開きます。gnmic と Prometheus の用意から起動、値が届いたかの確認までを自動で行います。中では WSL を使います。");
  pic(s, IMG + "nirvana-panel-start-native.png", X0, 1.4, 6.5, 1100 / 820, "操作パネルの「はじめる」タブ(版 21)");
  [["start-nirvana.bat をダブルクリック", "操作パネルがブラウザに開きます。"], ["「ネイティブ」を選ぶ", "装置から直接読む見方です。"], ["装置の IP とパスワードを入れる", "見るポートは「詳しい設定」で選びます。"], ["「開始」を押す", "gnmic と Prometheus の用意・設定・起動・確認まで進みます。"]].forEach(([h, d], i) => {
    const y = 1.45 + i * 1.0;
    num(s, i + 1, 7.5, y, 0.42, C.teal);
    txt(s, h, { x: 8.1, y: y - 0.02, w: 4.7, h: 0.4, fontSize: 16, bold: true, color: C.deep });
    txt(s, d, { x: 8.1, y: y + 0.4, w: 4.7, h: 0.5, fontSize: 13, color: C.sub });
  });
  box(s, 7.5, 5.55, 5.23, 0.95, C.mint, C.teal);
  txt(s, "Windows では WSL が要ります。gnmic が Windows では動かないためです。", { x: 7.7, y: 5.55, w: 4.85, h: 0.95, fontSize: 13, valign: "middle" });
}
// 7 gnmic
{
  const s = base("中身 1 ・ gnmic", "gnmic の設定は「何を・どう出すか」だけ",
    "操作パネルが書く設定の、大事な所だけを抜き出しました。16 系ではポート名を 1 つずつ書きます。strings-as-labels を外すと、リンクの断が分からなくなります。");
  code(s, ["encoding: json_ietf", "insecure: true", "targets:", "  192.168.1.1:50052: {}", "subscriptions:", "  if-state:", "    paths:", '      - "/interfaces/interface', '         [name=GigabitEthernet1/0/1]/state"', "    stream-mode: sample", "    sample-interval: 10s", "outputs:", "  prom:", "    type: prometheus", "    listen: 0.0.0.0:9804", "    strings-as-labels: true", "    expiration: 25s"], X0, 1.4, 6.3, 13);
  table(s, [["設定", "なぜ要るか"], ["`[name=...]", "16.x はポート名の無い頼み方を断る"], ["`/state", "状態とカウンタを 1 本でまとめて頼む"], ["`strings-as-labels", "UP / DOWN は数字でないため、ラベルにして渡す。断の判定に使う"], ["`expiration: 25s", "状態が変わった後、古い値を早く消す(間隔の 2.5 倍)"]], 1.4, [2.1, 3.43], 13, 0.72, 7.2);
  txt(s, "パスは 1 行で書きます(ここでは幅の都合で折り返し)。ユーザー名とパスワードは環境変数で渡します。", { x: 7.2, y: 5.3, w: 5.53, h: 0.7, fontSize: 12, color: C.sub });
}
// 8 Prometheus / Nirvana
{
  const s = base("中身 2 ・ Prometheus とニルヴァーナ", "合わせるのは「名前」と「IP」の 2 か所",
    "job の名前と、装置の IP。この 2 つが食い違うと、値は届いているのに画面に出ない、という状態になります。リンクは gnmic からは分からないので、手で書きます。操作パネルを使うときは自動で書かれます。");
  txt(s, "Prometheus(prometheus.yml)", { x: X0, y: 1.4, w: 6, h: 0.35, fontSize: 15, bold: true, color: C.teal });
  code(s, ["scrape_configs:", "  - job_name: gnmic", "    static_configs:", "      - targets: ['127.0.0.1:9804']"], X0, 1.8, 5.8, 14);
  txt(s, "ニルヴァーナ(nirvana.yaml)", { x: 6.95, y: 1.4, w: 5.8, h: 0.35, fontSize: 15, bold: true, color: C.teal });
  code(s, ["devices:", "  - id: sw1", "    hostname: Switch", "    type: catalyst", "    mgmt_ip: 192.168.1.1", "sources:", "  prometheus:", "    url: http://127.0.0.1:9090", "    flavor: gnmic      # SNMP も使うなら both", "    gnmic_job: gnmic"], 6.95, 1.8, 5.78, 14);
  table(s, [["そろえるもの", "どことどこ"], ["名前", "Prometheus の job_name = ニルヴァーナの gnmic_job"], ["装置の IP", "gnmic の targets = ニルヴァーナの mgmt_ip"]], 3.6, [1.5, 4.3], 13, 0.5);
  note(s, "手で書くもの", "どの装置とどの装置がつながっているか(links)。gnmic の値だけでは分からないためです。操作パネルなら自動で入ります。", 5.6, 0.8);
}
// 9 実機
{
  const s = base("結果 ・ 実機 3650", "実機の値が ROUTER LINKS に出た",
    "2026 年 11 月 21 日、Windows の PC を Gi1/0/1 に直結して確かめました。流量が小さいのは、流れているのが監視の通信だけだからです。");
  pic(s, IMG + "nirvana-gnmi-3650-real.jpg", X0, 1.4, 8.1, 1456 / 872, "WS-C3650-24TD の Gi1/0/1 と PC のリンク(2026-11-21)");
  txt(s, "画面から分かること", { x: 9.0, y: 1.45, w: 3.7, h: 0.4, fontSize: 16, bold: true, color: C.deep });
  txt(s, bullets(["リンクは NORMAL、流量は約 1 kbps", "取得元は SOURCE: VALHALLA(Prometheus)", "SYSTEM STATUS は「総合 正常」"], 14), { x: 9.0, y: 1.95, w: 3.73, h: 2.2 });
  s.addImage({ path: IMG + "nirvana-gnmi-setup-gui-ok.png", x: 9.0, y: 4.35, w: 3.73, h: 3.73 * 158 / 725, altText: "gnmic・Prometheus・ニルヴァーナが動作中、Gi1/0/1 が UP" });
  txt(s, "操作パネルの確認欄。Gi1/0/1 が UP で、受信バイトが届いている", { x: 9.0, y: 5.25, w: 3.73, h: 0.6, fontSize: 11, color: C.sub });
}
// 10 つまずき
{
  const s = base("実機でつまずいた所", "実機の 3650 でつまずいた 5 つのこと",
    "この表が、この資料でいちばん役に立つ所だと思います。特に 3 番目は、動いているように見えて値だけが無いので、気づきにくいです。");
  table(s, [["起きたこと", "原因", "対処"],
    ["購読が断られる(has missing keys)", "16.x は、ポート名の無いパスを受け付けない", "[name=GigabitEthernet1/0/1] を付ける"],
    ["状態だけの購読が、途中で切られる", "16.12 が、値 1 つだけの購読を打ち切る", "/state をまとめて購読する"],
    ["up は 1 なのに、値が空", "装置の時計がずれ、Prometheus が古い値として捨てた", "export-timestamps を外す。時計も合わせる"],
    ["gnmic が何も言わない", "--log が無いと、エラーを出さない", "最初は --log を付けて起動する"],
    ["前の日の設定が消えた", "write memory を忘れた", "設定したら write memory"]], 1.45, [3.9, 4.3, 3.93], 14, 0.72);
  note(s, "Python の pygnmi では", "読み取り(get)は通りましたが、購読は 16.12 に断られました。gnmic は同じ装置で通りました。", 6.05, 0.7, C.sky, C.blue, C.blue);
}
// 11 系列の二重
{
  const s = base("しくみの注意点", "状態が変わると、同じポートの線が 2 本になる",
    "状態をラベルにしているので、UP と DOWN は Prometheus から見ると別の系列です。古いほうもしばらく残ります。ニルヴァーナは、流量は 1 本にまとめ、状態は新しいほうを選びます。自分で Grafana のグラフを作るときも、同じ工夫が要ります。");
  const x = 2.6, w = 8.9;
  [["oper_status=\"UP\"", 2.05, x, 5.3, C.teal, "ここまで残る(最大 25 秒)"], ["oper_status=\"DOWN\"", 2.95, x + 4.2, w - 4.2, C.red, ""]].forEach(([l, y, a, ww, c, t]) => {
    txt(s, l, { x: X0, y: y - 0.02, w: 1.95, h: 0.35, fontSize: 11, fontFace: MONO, valign: "middle" });
    s.addShape("rect", { x: a, y, w: ww, h: 0.32, fill: { color: c }, line: { color: c } });
    if (t) txt(s, t, { x: a + ww + 0.15, y, w: 3.4, h: 0.32, fontSize: 12, color: C.sub, valign: "middle" });
  });
  s.addShape("line", { x: x + 4.2, y: 1.75, w: 0, h: 1.75, line: { color: C.amber, width: 2, dashType: "dash" } });
  txt(s, "ここで shutdown", { x: x + 3.2, y: 1.4, w: 2, h: 0.3, fontSize: 12, bold: true, color: C.brown, align: "center" });
  txt(s, "2 本を足すと 2 倍に、切れ目で数えると途切れて見えます。ニルヴァーナは次のように読みます。", { x: X0, y: 3.75, w: XW, h: 0.4, fontSize: 14 });
  txt(s, "流量: ポートごとに 1 本へまとめてから計算", { x: X0, y: 4.35, w: 6, h: 0.35, fontSize: 14, bold: true, color: C.teal });
  code(s, ["max by (source, interface_name) (...)"], X0, 4.75, 5.9, 13);
  txt(s, "状態: いちばん新しい系列を選ぶ", { x: 6.85, y: 4.35, w: 5.9, h: 0.35, fontSize: 14, bold: true, color: C.teal });
  code(s, ["topk by (source, interface_name)", "  (1, timestamp(M) and (M == 1))"], 6.85, 4.75, 5.88, 13);
  txt(s, "M は interfaces_interface_state_oper_status。timestamp(M == 1) と書くと、問い合わせた時刻になってしまい、新旧を見分けられません。", { x: 6.85, y: 5.6, w: 5.88, h: 0.7, fontSize: 12, color: C.sub });
}
// 12 SNMP も
{
  const s = base("もう一歩", "SNMP も同じ Prometheus に入れる",
    "操作パネルで SNMP community を入れておくと、snmp_exporter も一緒に起動します。同じポートの値が両方から来たときは SNMP を優先し、無い所を gNMI で補います。起動直後の UNKNOWN は故障ではなく、まだ取りに行っていないだけです。");
  pic(s, IMG + "nirvana-real-3650-valhalla-targets-up.png", X0, 1.4, 7.4, 1533 / 520, "実機 3650: gnmic と snmp がどちらも UP(2026-11-25)");
  txt(s, "増えるもの", { x: 8.35, y: 1.45, w: 4.4, h: 0.4, fontSize: 16, bold: true, color: C.deep });
  txt(s, bullets(["CPU 使用率を装置の横に表示", "過去の再生と、使用率の予測", "装置の「応答なし」が分かる"], 14), { x: 8.35, y: 1.95, w: 4.38, h: 1.9 });
  table(s, [["", "gNMI だけ", "gNMI + SNMP"], ["ポートの流量・断", "○", "○(同じポートは SNMP を優先)"], ["CPU 使用率", "取っていない", "○"], ["装置の応答なし", "判定しない", "○"]], 4.6, [2.8, 3.3, 6.03], 13, 0.44);
}
// 13 ラボの確認
{
  const s = base("ラボでの確認", "断と復旧が、画面まで正しく伝わるか",
    "エミュレータの Catalyst 2 台に、本物の gnmic と Prometheus をつないで確かめました。エミュレータは gnxi server で動かしています。");
  table(s, [["操作", "gnmic の出力", "ニルヴァーナ"], ["起動した直後", "UP", "up・0 bps"], ["大きな ping を流す", "カウンタが増える", "約 8.1 Mbps ずつ"], ["片側を shutdown", "DOWN(古い UP もしばらく残る)", "リンク断と表示"], ["no shutdown", "UP(古い DOWN もしばらく残る)", "復旧と表示"]], 1.5, [3.4, 4.7, 4.03], 15, 0.68);
  note(s, "この確認で見つかった誤り", "最初の書き方では新旧の系列を見分けられず、復旧しても断のままになり得ました。直してから上の結果になりました。", 5.4, 0.85);
}
// 14 出ないとき
{
  const s = base("困ったとき", "画面に出ないときは、装置に近いほうから見る",
    "どこまで届いているかを、装置に近い順に確かめます。最初に止まっている所が原因です。操作パネルの「点検」ボタンも使えます。");
  table(s, [["順番", "見る所", "正しいとき", "違うとき"],
    ["1", "装置: gnmib の状態", "Running", "1〜3 分待つ。netconf-yang を確かめる"],
    ["2", "装置まで届くか(50052 番)", "つながる", "IP・ACL・配線を確かめる"],
    ["3", "http://localhost:9804/metrics", "in_octets の行がある", "gnmic のログ。ポート名とパスワード"],
    ["4", "http://localhost:9090/targets", "gnmic が UP", "job の設定。起動直後の UNKNOWN は待つ"],
    ["5", "Prometheus で in_octets を検索", "数字が出る", "装置の時計と export-timestamps"],
    ["6", "ニルヴァーナ", "SOURCE: VALHALLA", "mgmt_ip と gnmic_job の食い違い"]], 1.45, [0.8, 4.2, 2.9, 4.23], 14, 0.6);
  note(s, "ボタンで", "操作パネルの右上の「点検」を押すと、gnmic・Prometheus・ニルヴァーナが動いているかをまとめて確かめます。", 6.0, 0.7, C.mint, C.teal, C.teal);
}
// 15 まとめ
{
  const s = base("まとめ", "gNMI は動く。つまずくのは、版ごとの違いと時計",
    "できていないことも正直に書いています。暗号化ありの gNMI と、17 系の実機は、まだ試していません。", true);
  const col = (x, h, a, c) => {
    txt(s, h, { x, y: 1.6, w: 5.7, h: 0.45, fontSize: 19, bold: true, color: c });
    txt(s, bullets(a, 16), { x, y: 2.2, w: 5.7, h: 3.8, color: C.paper });
  };
  col(X0, "分かったこと", ["gnmic と Prometheus を挟めば、履歴も残り、SNMP とも並べられる", "16.12 では、ポート名を付けて /state をまとめて購読する", "up が 1 でも安心しない。値が届いているかまで見る", "ラボで通っても、実機で確かめる"], C.amber);
  col(7.0, "まだできていない・確かめていないこと", ["暗号化あり(TLS)の gNMI", "IOS XE 17.x の実機(ラボは確認済み)", "多くの装置・多くのポートをまとめて見たときの負荷", "gNMI だけでの、装置の「応答なし」の判定"], C.pale);
  txt(s, "くわしい手順: docs/nirvana-gnmi-via-gnmic.md(github.com/w-index-m/nirvana-lab)", { x: X0, y: 6.3, w: XW, h: 0.4, fontSize: 13, color: C.foot });
}
pptx.writeFile({ fileName: OUT }).then(() => console.log(OUT, page));
