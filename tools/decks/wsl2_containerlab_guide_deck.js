// WSL2 と containerlab で Cisco IOL と FRR を動かす手順書(docs/wsl2-containerlab-iol-frr-guide.md)のスライド版。
//   npm i pptxgenjs jszip
//   node tools/decks/wsl2_containerlab_guide_deck.js ja docs/slides/wsl2-containerlab-iol-frr-guide.pptx
//   node tools/decks/wsl2_containerlab_guide_deck.js en docs/slides/wsl2-containerlab-iol-frr-guide.en.pptx
// 見た目は syslog-analyzer の使い方デッキ(docs/slides/build_usage_guide_deck.js)に合わせる(色・見出し帯・カード)。
// 手順書の中身を変えたら、下の STEPS と各スライドの文字も同じように直す(日英とも)。
"use strict";
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const LANG = process.argv[2] === "en" ? "en" : "ja";
const OUT = process.argv[3] || (LANG === "en" ? "wsl2-containerlab-iol-frr-guide.en.pptx" : "wsl2-containerlab-iol-frr-guide.pptx");
const J = LANG === "ja";
const t = (ja, en) => (J ? ja : en);

const C = {
  ink: "16202A", deep: "0E3B43", deep2: "12505A", paper: "FFFFFF", mist: "EEF4F4",
  amber: "F2A541", teal: "1F8A7E", red: "C8433F", blue: "2F6690", gray: "5F6B7A",
  line: "CFDCDC", mint: "D9F0EC", sand: "FCEBD2", rose: "F6DEDD", sky: "DBE8F3",
  brown: "8A5A12", slate: "3D5560", sub: "4D5B66", pale: "C9DCDC", foot: "8FB3B6", code: "10262B",
};
const F = J ? "メイリオ" : "Calibri";
const MONO = "Consolas";
const W = 13.333;
const X0 = 0.6, XW = W - 1.2;
const DECK = t("WSL2 + containerlab 手順書", "WSL2 + containerlab guide");

const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE";
pptx.theme = { headFontFace: F, bodyFontFace: F };
pptx.title = t("WSL2 と containerlab で Cisco IOL と FRR を動かす手順書", "Running Cisco IOL and FRR with WSL2 and containerlab");
let page = 0;

function base(label, title, dark) {
  const s = pptx.addSlide();
  page++;
  s.background = { color: dark ? C.deep : C.paper };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
  if (label) s.addText(label, { x: X0, y: 0.24, w: XW, h: 0.3, fontFace: F, fontSize: 12, bold: true, color: dark ? C.amber : C.teal, margin: 0 });
  if (title) s.addText(title, { x: X0, y: 0.58, w: XW, h: 0.62, fontFace: F, fontSize: 26, bold: true, color: dark ? C.paper : C.deep, margin: 0, valign: "top" });
  s.addText(DECK + (label ? ` ・ ${label}` : ""), { x: X0, y: 7.05, w: 9, h: 0.3, fontFace: F, fontSize: 10, color: dark ? C.foot : C.gray, margin: 0 });
  s.addText(String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontFace: F, fontSize: 10, color: dark ? C.foot : C.gray, align: "right", margin: 0 });
  return s;
}
function box(s, x, y, w, h, fill, line) {
  s.addShape(pptx.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: line || fill, width: 1 } });
}
function txt(s, text, o) {
  s.addText(text, Object.assign({ fontFace: F, fontSize: 14, color: C.ink, margin: 0, valign: "top" }, o));
}
function num(s, n, x, y, d, fill) {
  s.addShape(pptx.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
  txt(s, String(n), { x, y, w: d, h: d, fontSize: Math.round(d * 30), bold: true, color: C.paper, align: "center", valign: "middle" });
}
function code(s, lines, x, y, w, fz = 13) {
  const h = 0.22 + lines.length * (fz * 1.3) / 72;
  box(s, x, y, w, h, C.code);
  txt(s, lines.join("\n"), { x: x + 0.18, y: y + 0.11, w: w - 0.3, h: h - 0.2, fontFace: MONO, fontSize: fz, color: "E6F2F0", lineSpacing: Math.round(fz * 1.3) });
  return h;
}
function arrow(s, x, y, w, color) {
  s.addShape(pptx.ShapeType.line, { x, y, w, h: 0, line: { color: color || C.gray, width: 2, endArrowType: "triangle" } });
}
function table(s, rows, x, y, w, colW, fz = 12, rowH = 0.42) {
  const head = rows[0].map((c) => ({ text: c, options: { bold: true, color: C.paper, fill: { color: C.deep }, fontSize: fz, valign: "middle", fontFace: F } }));
  const body = rows.slice(1).map((r, i) => r.map((c) => ({
    text: c, options: { fontSize: fz, color: C.ink, fill: { color: i % 2 ? C.paper : C.mist }, valign: "middle", fontFace: /`/.test(c) ? MONO : F },
  })));
  body.forEach((r) => r.forEach((c) => { c.text = c.text.replace(/`/g, ""); }));
  s.addTable([head, ...body], { x, y, w, colW, rowH, border: { type: "solid", pt: 0.5, color: C.line }, margin: [3, 6, 3, 6] });
}
// 記録欄: 5 つの欄と、書き込む余白
function record(s, x, y, w, h) {
  box(s, x, y, w, h, C.sand, C.amber);
  s.addShape(pptx.ShapeType.rect, { x, y, w: 0.08, h, fill: { color: C.amber }, line: { color: C.amber } });
  txt(s, t("記録欄", "Record box"), { x: x + 0.25, y: y + 0.12, w: w - 0.4, h: 0.32, fontSize: 14, bold: true, color: C.brown });
  const f = t(["日時", "結果 OK / NG", "起きたこと", "どう直したか", "かかった時間"], ["When", "Result OK / NG", "What happened", "How you fixed it", "Time taken"]);
  const big = [false, false, true, true, false];
  const rowsH = big.reduce((a, b) => a + (b ? 2 : 1), 0);
  const unit = (h - 0.6) / rowsH;
  let yy = y + 0.52;
  f.forEach((label, i) => {
    const hh = unit * (big[i] ? 2 : 1);
    txt(s, label, { x: x + 0.25, y: yy + 0.04, w: 1.6, h: 0.28, fontSize: 11, bold: true, color: C.sub });
    s.addShape(pptx.ShapeType.line, { x: x + 0.25, y: yy + hh - 0.04, w: w - 0.45, h: 0, line: { color: "E2C79A", width: 0.75, dashType: "dash" } });
    yy += hh;
  });
}

// ---------- 手順(日英) ----------
const STEPS = [
  {
    n: 0, title: t("事前チェック", "Pre-checks"), where: "Windows",
    what: t("WSL2 を入れられる PC か確かめる", "Make sure the PC can run WSL2"),
    body: t(
      ["Windows キー + R → winver で版を見る", "タスクマネージャー →「パフォーマンス」→「CPU」で「仮想化: 有効」", "同じ画面の「メモリ」で量を見る(16 GB 以上あると安心)"],
      ["Windows key + R → winver shows the version", "Task Manager → Performance → CPU shows \"Virtualization: Enabled\"", "Check memory on the same screen (16 GB or more is comfortable)"]),
    ok: t("Windows 10 / 11 で、仮想化が「有効」", "Windows 10 / 11 with virtualization \"Enabled\""),
    note: t("無効なら BIOS/UEFI で Intel VT-x か SVM(AMD-V)を有効にする", "If disabled, enable Intel VT-x or SVM (AMD-V) in BIOS/UEFI"),
  },
  {
    n: 1, title: t("WSL を入れる・新しくする", "Install or update WSL"), where: t("PowerShell(管理者)", "PowerShell (admin)"),
    what: t("WSL2 を入れて、2.4.4 以上にする", "Install WSL2 and bring it to 2.4.4 or later"),
    cmd: ["wsl --install", t("# 入っていなければ、ここで再起動", "# restart here if it was not installed"), "wsl --update", "wsl --version"],
    ok: t("WSL バージョン: 2.4.4.0 以上", "WSL version: 2.4.4.0 or later"),
    note: t("0.0% で止まるときは wsl --install --web-download -d Debian(未確認)", "If it hangs at 0.0%: wsl --install --web-download -d Debian (unverified)"),
  },
  {
    n: 2, title: t("Containerlab 専用の WSL を入れる", "Install the Containerlab WSL distro"), where: "Windows",
    what: t("Docker と containerlab が入った WSL-Containerlab を入れる(公式のおすすめ)", "Install WSL-Containerlab, which ships Docker and containerlab (officially recommended)"),
    cmd: [t("# リリースページから .wsl をダウンロードしてダブルクリック", "# download the .wsl file from the releases page, double-click it"), t("wsl --install --from-file C:\\Users\\<自分>\\Downloads\\clab.wsl", "wsl --install --from-file C:\\Users\\<you>\\Downloads\\clab.wsl"), "wsl -d Containerlab"],
    ok: t("Windows Terminal に「Containerlab」のタブが出る。wsl -l -v で VERSION 2", "A \"Containerlab\" tab appears; wsl -l -v shows VERSION 2"),
    note: t("初回にシェル・フォント・プロキシを選ぶ。既定のユーザーは clab / clab", "First run asks for shell, font and proxy. Default user clab / clab"),
  },
  {
    n: 3, title: t("Docker Desktop との連携を切る", "Turn off Docker Desktop integration"), where: "Docker Desktop",
    what: t("Docker Desktop を使っている人だけ。WSL の中の Docker とぶつかるため", "Only if you use Docker Desktop: it clashes with the Docker inside WSL"),
    body: t(["Docker Desktop → 歯車(Settings)", "Resources → WSL integration", "「Containerlab」をオフ"], ["Docker Desktop → gear icon (Settings)", "Resources → WSL integration", "Turn \"Containerlab\" off"]),
    ok: t("一覧で Containerlab がオフ", "Containerlab shows as off"),
    note: t("Docker Desktop が無ければ飛ばす", "Skip if you don't have Docker Desktop"),
  },
  {
    n: 4, title: t("メモリと CPU を決める", "Set memory and CPU for WSL"), where: "Windows",
    what: t("既定はメモリ 50%・CPU 全部。重いときは %UserProfile%\\.wslconfig で上限を決める", "Default is 50% of memory and all CPUs. Set limits in %UserProfile%\\.wslconfig if Windows gets slow"),
    cmd: ["[wsl2]", "memory=8GB", "processors=4", "", t("# PowerShell で止めて 8 秒待つ", "# stop from PowerShell, wait 8 seconds"), "wsl --shutdown", t("# WSL の中で", "# inside WSL"), "free -h ; nproc"],
    ok: t("free -h が 8GB 前後、nproc が 4", "free -h shows about 8 GB, nproc prints 4"),
    note: t("メモ帳で保存するときは .wslconfig.txt にならないように", "In Notepad, make sure it isn't saved as .wslconfig.txt"),
  },
  {
    n: 5, title: t("Docker と containerlab を確かめる", "Check Docker and containerlab"), where: "WSL",
    what: t("ここからは WSL のターミナルで打つ", "From here on, type in the WSL terminal"),
    cmd: ["docker version", "clab version", "git --version ; make --version ; python3 --version", t("# 無いものがあれば", "# if something is missing"), "sudo apt update && sudo apt -y install git make python3"],
    ok: t("docker に Client と Server、clab に版の番号", "docker shows Client and Server; clab prints a version"),
    note: t("permission denied なら頭に sudo。専用の WSL に git などがあるかは未確認", "On permission denied, add sudo. Whether the distro ships git etc. is unverified"),
  },
  {
    n: 6, title: t("ラボのファイルを WSL に置く", "Put the lab files in WSL"), where: "WSL",
    what: t("必ず WSL 側(~ の下)に置く。/mnt/c は遅く、権限も崩れる", "Keep files under ~ in WSL. /mnt/c is slow and breaks permissions"),
    cmd: ["cd ~", "git clone https://github.com/w-index-m/nirvana-lab.git", "cd ~/nirvana-lab/iac/ai-command-lab", "make check"],
    ok: t("設計図ごとに OK(…) が並ぶ", "One OK(...) line per topology file"),
    note: t("make check は書き方だけを見る。機器は立てない、sudo も不要", "make check only checks the files: nothing starts, no sudo"),
  },
  {
    n: 7, title: t("FRR だけのラボで練習する", "Practise on an FRR-only lab"), where: "WSL",
    what: t("Cisco のイメージが要らない FRR 3 台の三角形で、立てる → 確かめる → 片付ける", "Bring up, check and clean up a triangle of three FRR routers (no Cisco image needed)"),
    cmd: ["make up TOPO=frr-triangle.clab.yml", "docker exec -it clab-frr-triangle-f1 \\", "  vtysh -c \"show ip ospf neighbor\"", "make down TOPO=frr-triangle.clab.yml"],
    ok: t("隣の 2 台が Full", "Both neighbours in Full"),
    note: t("sudo のパスワードは WSL のユーザーのもの(専用の WSL なら clab)。隣接まで 30 秒〜1 分待つ", "sudo asks for your WSL password (clab on the distro). Wait 30 s to 1 min for adjacency"),
  },
];

// ---------- 表紙 ----------
{
  const s = pptx.addSlide();
  page++;
  s.background = { color: C.deep };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
  txt(s, t("WSL2 と containerlab で\nCisco IOL と FRR を動かす", "Running Cisco IOL and FRR\nwith WSL2 and containerlab"), { x: 0.7, y: 1.3, w: 7.6, h: 2.0, fontSize: 40, bold: true, color: C.paper });
  txt(s, t("Windows 1 台で、WSL2 を入れるところから IOL と FRR の OSPF がつながるところまで。各ステップに記録欄つき。", "On one Windows PC, from installing WSL2 to an OSPF adjacency between IOL and FRR. Every step has a record box."), { x: 0.7, y: 3.55, w: 7.0, h: 1.3, fontSize: 17, color: C.pale, lineSpacing: 26 });
  txt(s, t("2026年12月 ・ 手順書(試しながら記録を取る版)", "December 2026 ・ Step-by-step guide (record-as-you-go edition)"), { x: 0.7, y: 5.4, w: 7.4, h: 0.4, fontSize: 13, color: C.foot });
  // 右: 入れ子の箱
  box(s, 8.5, 1.3, 4.2, 4.6, "1A4E57", C.foot);
  txt(s, "Windows", { x: 8.7, y: 1.4, w: 3, h: 0.35, fontSize: 14, bold: true, color: C.foot });
  box(s, 8.75, 1.85, 3.7, 3.8, C.paper);
  txt(s, "WSL2 (Linux)", { x: 8.95, y: 1.95, w: 3, h: 0.32, fontSize: 13, bold: true, color: C.deep });
  box(s, 9.0, 2.4, 3.2, 0.55, C.mint);
  txt(s, "Docker + containerlab", { x: 9.0, y: 2.4, w: 3.2, h: 0.55, fontSize: 13, bold: true, color: C.deep, align: "center", valign: "middle" });
  box(s, 9.0, 3.4, 1.35, 1.0, C.blue);
  txt(s, "r1\nCisco IOL", { x: 9.0, y: 3.4, w: 1.35, h: 1.0, fontSize: 13, bold: true, color: C.paper, align: "center", valign: "middle" });
  box(s, 10.85, 3.4, 1.35, 1.0, C.teal);
  txt(s, "f1\nFRR", { x: 10.85, y: 3.4, w: 1.35, h: 1.0, fontSize: 13, bold: true, color: C.paper, align: "center", valign: "middle" });
  s.addShape(pptx.ShapeType.line, { x: 10.35, y: 3.9, w: 0.5, h: 0, line: { color: C.amber, width: 3 } });
  txt(s, "OSPF", { x: 9.0, y: 4.6, w: 3.2, h: 0.35, fontSize: 13, bold: true, color: C.brown, align: "center" });
  txt(s, String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontSize: 10, color: C.foot, align: "right" });
}

// ---------- 使い方 ----------
{
  const s = base(t("はじめに", "Introduction"), t("この手順書の使い方", "How to use this guide"));
  const cards = t(
    [["手順どおりに打つ", "コマンドをそのままコピーして打ちます。各ステップに「うまくいった目安」があります", C.teal],
     ["記録欄に書く", "進まなかった所・出たエラー・直し方・時間を書きます。うまくいったら OK と時間だけ", C.amber],
     ["あとで記事にする", "記録欄と最後のまとめ表が、ハマりどころを書くときの材料になります", C.blue]],
    [["Type as written", "Copy each command as is. Every step has a \"success looks like\" line", C.teal],
     ["Fill in the record box", "Note where you got stuck, the error, the fix and the time. If it just worked, OK and the time", C.amber],
     ["Write it up later", "The record boxes and the summary table become material for a write-up of the trip-ups", C.blue]]);
  cards.forEach(([h, b, col], i) => {
    const x = X0 + i * 4.1;
    box(s, x, 1.55, 3.85, 3.0, C.mist);
    num(s, i + 1, x + 0.25, 1.8, 0.6, col);
    txt(s, h, { x: x + 0.25, y: 2.6, w: 3.4, h: 0.45, fontSize: 18, bold: true, color: C.deep });
    txt(s, b, { x: x + 0.25, y: 3.15, w: 3.4, h: 1.3, fontSize: 14, lineSpacing: 21 });
  });
  box(s, X0, 4.95, XW, 1.6, C.rose);
  s.addShape(pptx.ShapeType.rect, { x: X0, y: 4.95, w: 0.08, h: 1.6, fill: { color: C.red }, line: { color: C.red } });
  txt(s, t("この手順書は、まだ誰も通しで試していません", "Nobody has run this guide end to end yet"), { x: X0 + 0.3, y: 5.08, w: XW - 0.5, h: 0.4, fontSize: 16, bold: true, color: C.red });
  txt(s, t("2026-12-31 に公式の文書(Microsoft WSL・containerlab・WSL-Containerlab・vrnetlab・FRR)を読んで組み立てました。実際に打って確かめたのは、設計図の検査(make check)だけです。確かめていない所は「未確認」と書いています。",
    "Built on 2026-12-31 from the official docs (Microsoft WSL, containerlab, WSL-Containerlab, vrnetlab, FRR). The only command actually run was the topology check (make check). Anything not verified is marked \"unverified\"."),
  { x: X0 + 0.3, y: 5.55, w: XW - 0.5, h: 0.9, fontSize: 14, lineSpacing: 21 });
}

// ---------- 全体の絵 ----------
{
  const s = base(t("はじめに", "Introduction"), t("全体の絵: ラボは全部 WSL2 の中で動く", "The big picture: the whole lab runs inside WSL2"));
  box(s, X0, 1.5, 7.9, 5.2, C.sky, C.blue);
  txt(s, "Windows 10 / 11", { x: X0 + 0.2, y: 1.6, w: 4, h: 0.35, fontSize: 15, bold: true, color: C.blue });
  box(s, X0 + 0.3, 2.05, 1.9, 0.9, C.paper, C.blue);
  txt(s, "Windows\nTerminal", { x: X0 + 0.3, y: 2.05, w: 1.9, h: 0.9, fontSize: 13, bold: true, color: C.blue, align: "center", valign: "middle" });
  box(s, X0 + 2.55, 2.05, 5.15, 4.45, C.paper, C.teal);
  txt(s, t("WSL2 の Linux(Containerlab ディストリ)", "Linux in WSL2 (Containerlab distro)"), { x: X0 + 2.75, y: 2.12, w: 4.8, h: 0.35, fontSize: 13, bold: true, color: C.teal });
  arrow(s, X0 + 2.2, 2.5, 0.35, C.blue);
  box(s, X0 + 2.8, 2.6, 4.65, 0.6, C.mint);
  txt(s, "containerlab  →  Docker", { x: X0 + 2.8, y: 2.6, w: 4.65, h: 0.6, fontSize: 14, bold: true, color: C.deep, align: "center", valign: "middle" });
  box(s, X0 + 2.8, 3.45, 4.65, 2.85, C.mist, C.pale);
  txt(s, t("ラボ iol-frr  管理網 172.30.37.0/24", "Lab iol-frr  management 172.30.37.0/24"), { x: X0 + 2.95, y: 3.52, w: 4.4, h: 0.3, fontSize: 12, bold: true, color: C.sub });
  box(s, X0 + 3.0, 4.0, 1.75, 1.6, C.blue);
  txt(s, "r1\nCisco IOL\n172.30.37.11", { x: X0 + 3.0, y: 4.0, w: 1.75, h: 1.6, fontSize: 13, bold: true, color: C.paper, align: "center", valign: "middle" });
  box(s, X0 + 5.5, 4.0, 1.75, 1.6, C.teal);
  txt(s, "f1\nFRR\n172.30.37.12", { x: X0 + 5.5, y: 4.0, w: 1.75, h: 1.6, fontSize: 13, bold: true, color: C.paper, align: "center", valign: "middle" });
  s.addShape(pptx.ShapeType.line, { x: X0 + 4.75, y: 4.8, w: 0.75, h: 0, line: { color: C.amber, width: 3 } });
  txt(s, "10.0.12.0/24  OSPF", { x: X0 + 3.0, y: 5.75, w: 4.25, h: 0.35, fontSize: 12, bold: true, color: C.brown, align: "center" });
  const items = t(
    [["Windows", "使うのはターミナルの窓だけ"], ["WSL2", "Windows の中で動く小さな Linux。ラボは全部ここ"], ["Docker", "コンテナ(小さな箱)を動かす道具。IOL も FRR もコンテナ"], ["containerlab", "設計図(*.clab.yml)どおりにコンテナを並べ、ケーブルでつなぐ"]],
    [["Windows", "Only provides the terminal window"], ["WSL2", "A small Linux inside Windows. The whole lab lives here"], ["Docker", "Runs containers (small boxes). IOL and FRR are both containers"], ["containerlab", "Starts and wires containers as the topology file (*.clab.yml) says"]]);
  items.forEach(([h, b], i) => {
    const y = 1.55 + i * 1.3;
    txt(s, h, { x: 8.85, y, w: 3.9, h: 0.38, fontSize: 16, bold: true, color: C.deep });
    txt(s, b, { x: 8.85, y: y + 0.42, w: 3.9, h: 0.8, fontSize: 13.5, lineSpacing: 20 });
  });
}

// ---------- 準備するもの ----------
{
  const s = base(t("はじめに", "Introduction"), t("準備するもの", "What you need"));
  table(s, t(
    [["もの", "中身", "補足"],
      ["Windows 10 / 11", "WSL2 が動く版", "IOL と FRR はコンテナ型なので Windows 10 でも動く。仮想マシン型は Windows 11 だけ"],
      ["CPU の仮想化", "BIOS/UEFI で VT-x または AMD-V(SVM)が有効", "無効だと WSL2 が動かない"],
      ["メモリ", "16 GB 以上あると安心", "IOL は 1 台 768 MB 以上・1 vCPU 以上"],
      ["ディスクの空き", "数十 GB(目安、未確認)", "WSL の仮想ディスクは使った分だけ増える"],
      ["Cisco IOL", "CML の契約で手に入れたファイル", "ネット上のファイルは使わない。人に配らない、公開しない"],
      ["ネット接続", "GitHub・quay.io に届く", "プロキシはステップ 2 の初回設定で設定できる"]],
    [["Item", "Details", "Notes"],
      ["Windows 10 / 11", "A version that runs WSL2", "IOL and FRR are container-based, so Windows 10 works. VM-based devices need Windows 11"],
      ["CPU virtualization", "VT-x or AMD-V (SVM) enabled in BIOS/UEFI", "WSL2 won't run without it"],
      ["Memory", "16 GB or more is comfortable", "Each IOL node: at least 768 MB and 1 vCPU"],
      ["Free disk", "Tens of GB (guess, unverified)", "The WSL virtual disk grows as used"],
      ["Cisco IOL", "Files from your CML subscription", "No files from the internet. Don't share or publish the image"],
      ["Internet", "GitHub and quay.io reachable", "Set a proxy during the first run in step 2"]]),
  X0, 1.5, XW, [2.4, 4.1, 5.63], 13, 0.62);
}

// ---------- 進め方 ----------
{
  const s = base(t("はじめに", "Introduction"), t("進め方: 11 のステップ", "The 11 steps"));
  const list = t(
    [["事前チェック", "Windows"], ["WSL を入れる・新しくする", "PowerShell"], ["Containerlab の WSL を入れる", "Windows"], ["Docker Desktop の連携を切る", "Docker Desktop"], ["メモリと CPU を決める", "Windows"], ["Docker と containerlab を確かめる", "WSL"],
      ["ラボのファイルを置く", "WSL"], ["FRR だけで練習する", "WSL"], ["IOL のイメージを作る", "Windows + WSL"], ["IOL + FRR の 2 台ラボ", "WSL"], ["片付ける", "WSL"]],
    [["Pre-checks", "Windows"], ["Install / update WSL", "PowerShell"], ["Install the Containerlab distro", "Windows"], ["Turn off Docker Desktop link", "Docker Desktop"], ["Set memory and CPU", "Windows"], ["Check Docker and containerlab", "WSL"],
      ["Put the lab files in WSL", "WSL"], ["Practise on FRR only", "WSL"], ["Build the IOL image", "Windows + WSL"], ["IOL + FRR two-node lab", "WSL"], ["Clean up", "WSL"]]);
  list.forEach(([h, where], i) => {
    const col = i < 6 ? 0 : 1;
    const row = i < 6 ? i : i - 6;
    const x = X0 + col * 6.15, y = 1.5 + row * 0.86;
    const color = i >= 8 ? C.blue : i >= 5 ? C.teal : C.amber;
    num(s, i, x, y, 0.62, color);
    txt(s, h, { x: x + 0.8, y: y + 0.02, w: 3.85, h: 0.6, fontSize: 15, bold: true, color: C.deep, valign: "middle" });
    txt(s, where, { x: x + 4.7, y: y + 0.02, w: 1.4, h: 0.6, fontSize: 12, color: C.sub, valign: "middle" });
  });
  box(s, X0 + 6.15, 1.5 + 5 * 0.86, 5.95, 0.62, C.mint);
  txt(s, t("Cisco IOL が無くても 7 まで進められる", "Steps up to 7 need no Cisco IOL"), { x: X0 + 6.35, y: 1.5 + 5 * 0.86, w: 5.6, h: 0.62, fontSize: 14, bold: true, color: C.teal, valign: "middle" });
}

// ---------- ステップのスライド ----------
function stepSlide(st) {
  const s = base(t(`ステップ ${st.n} ・ ${st.where}`, `Step ${st.n} ・ ${st.where}`), st.title);
  const lw = 7.6;
  txt(s, st.what, { x: X0, y: 1.42, w: lw, h: 0.75, fontSize: 16, color: C.sub, lineSpacing: 23 });
  let y = 2.2;
  if (st.cmd) {
    y += code(s, st.cmd, X0, y, lw, st.cmd.length > 6 ? 12.5 : 13.5) + 0.25;
  } else {
    st.body.forEach((b, i) => {
      num(s, i + 1, X0, y + 0.02, 0.42, C.teal);
      txt(s, b, { x: X0 + 0.6, y, w: lw - 0.6, h: 0.5, fontSize: 15, valign: "middle" });
      y += 0.65;
    });
    y += 0.15;
  }
  box(s, X0, y, lw, 0.75, C.mint);
  txt(s, t("うまくいった目安", "Success looks like"), { x: X0 + 0.2, y: y + 0.08, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: C.teal });
  txt(s, st.ok, { x: X0 + 0.2, y: y + 0.36, w: lw - 0.4, h: 0.35, fontSize: 14, bold: true, color: C.deep });
  y += 0.95;
  if (st.note) txt(s, "※ " + st.note, { x: X0, y, w: lw, h: 0.65, fontSize: 13, color: C.sub, lineSpacing: 19 });
  record(s, X0 + lw + 0.35, 1.42, XW - lw - 0.35, 5.45);
  return s;
}
STEPS.forEach(stepSlide);

// ---------- ステップ 8: IOL のイメージ ----------
{
  const s = base(t("ステップ 8 ・ Windows + WSL", "Step 8 ・ Windows + WSL"), t("Cisco IOL のイメージを作る", "Build the Cisco IOL image"));
  const flow = t(["CML の refplat ISO\n(契約で入手)", "vrnetlab\ncisco/iol", "Docker イメージ\nvrnetlab/cisco_iol:17.18.02"], ["CML refplat ISO\n(your subscription)", "vrnetlab\ncisco/iol", "Docker image\nvrnetlab/cisco_iol:17.18.02"]);
  const cols = [C.blue, C.teal, C.deep2];
  flow.forEach((f, i) => {
    const x = X0 + i * 2.75;
    box(s, x, 1.45, 2.3, 1.0, cols[i]);
    txt(s, f, { x, y: 1.45, w: 2.3, h: 1.0, fontSize: 12.5, bold: true, color: C.paper, align: "center", valign: "middle" });
    if (i < 2) arrow(s, x + 2.32, 1.95, 0.4, C.gray);
  });
  table(s, t(
    [["CML の版", "ルータのファイル", "置くときの名前", "タグ"], ["2.10 以降", "`iol-xe-17-18-02.tar.gz`", "そのまま", "17.18.02"], ["2.9 以前", "`x86_64_crb_linux-adventerprisek9-ms`", "`cisco_iol-17.12.01.bin`", "17.12.01"]],
    [["CML version", "Router file", "Name in vrnetlab", "Tag"], ["2.10 and later", "`iol-xe-17-18-02.tar.gz`", "Unchanged", "17.18.02"], ["2.9 and earlier", "`x86_64_crb_linux-adventerprisek9-ms`", "`cisco_iol-17.12.01.bin`", "17.12.01"]]),
  X0, 2.75, 7.9, [1.35, 3.3, 2.25, 1.0], 11.5, 0.42);
  code(s, ["cd ~ && git clone https://github.com/srl-labs/vrnetlab.git", "cd ~/vrnetlab/cisco/iol", t("cp /mnt/c/Users/<自分>/Downloads/iol-xe-17-18-02.tar.gz .", "cp /mnt/c/Users/<you>/Downloads/iol-xe-17-18-02.tar.gz ."), "make IMAGE=iol-xe-17-18-02.tar.gz docker-build", "docker images | grep cisco_iol"], X0, 4.2, 7.9, 12.5);
  box(s, X0, 5.75, 7.9, 1.1, C.rose);
  txt(s, t("IOL は CML の契約で手に入れたものを使う。ネット上のファイルは使わない。検証用で、作ったイメージは人に配らない・公開しない。版の数字は手元の ISO に合わせる",
    "Use IOL from your CML subscription, never files from the internet. It is for testing only: don't share or publish the image. Match the version to your ISO"),
  { x: X0 + 0.2, y: 5.85, w: 7.5, h: 0.95, fontSize: 13, color: C.wine || C.red, lineSpacing: 19 });
  record(s, X0 + 8.25, 1.42, XW - 8.25, 5.45);
}

// ---------- ステップ 9: 2 台ラボ ----------
{
  const s = base(t("ステップ 9 ・ WSL", "Step 9 ・ WSL"), t("IOL + FRR の 2 台ラボを立てる", "Bring up the IOL + FRR two-node lab"));
  box(s, X0, 1.45, 3.2, 2.0, C.blue);
  txt(s, "r1  Cisco IOL\nLo0 1.1.1.1\nEthernet0/1 10.0.12.1\n" + t("管理", "mgmt") + " 172.30.37.11", { x: X0 + 0.15, y: 1.5, w: 2.95, h: 1.9, fontSize: 13, bold: true, color: C.paper, valign: "middle", lineSpacing: 20 });
  box(s, X0 + 4.7, 1.45, 3.2, 2.0, C.teal);
  txt(s, "f1  FRR\nlo 2.2.2.2\neth1 10.0.12.2\n" + t("管理", "mgmt") + " 172.30.37.12", { x: X0 + 4.85, y: 1.5, w: 2.95, h: 1.9, fontSize: 13, bold: true, color: C.paper, valign: "middle", lineSpacing: 20 });
  s.addShape(pptx.ShapeType.line, { x: X0 + 3.2, y: 2.45, w: 1.5, h: 0, line: { color: C.amber, width: 3.5 } });
  txt(s, "OSPF\narea 0", { x: X0 + 3.2, y: 1.7, w: 1.5, h: 0.7, fontSize: 13, bold: true, color: C.brown, align: "center" });
  code(s, ["cd ~/nirvana-lab/iac/ai-command-lab", "make up TOPO=iol-frr.clab.yml \\", "  IOL_IMAGE=vrnetlab/cisco_iol:17.18.02", "", t("ssh admin@172.30.37.11    # r1 パスワード admin", "ssh admin@172.30.37.11    # r1 password admin"), t("ssh admin@172.30.37.12    # f1 vtysh が開く", "ssh admin@172.30.37.12    # f1 opens vtysh")], X0, 3.7, 7.9, 13);
  txt(s, t("※ IOL は起動に少し時間がかかる(1〜2 分待つ、未確認)。IOL_IMAGE は自分で作ったタグに合わせる", "※ IOL takes a little while to boot (wait 1–2 min, unverified). Set IOL_IMAGE to your own tag"),
    { x: X0, y: 5.75, w: 7.9, h: 0.7, fontSize: 13, color: C.sub, lineSpacing: 19 });
  record(s, X0 + 8.25, 1.42, XW - 8.25, 5.45);
}

// ---------- ステップ 9: 確かめ方 ----------
{
  const s = base(t("ステップ 9 ・ WSL", "Step 9 ・ WSL"), t("OSPF でつながったか確かめる", "Check the OSPF adjacency"));
  table(s, t(
    [["機器", "コマンド", "うまくいった目安"],
      ["r1(IOL)", "`show ip interface brief`", "Ethernet0/1 が 10.0.12.1 で up / up"],
      ["r1(IOL)", "`show ip ospf neighbor`", "2.2.2.2 が FULL"],
      ["r1(IOL)", "`show ip route ospf`", "O 2.2.2.2 [110/…] via 10.0.12.2"],
      ["r1(IOL)", "`ping 2.2.2.2 source Loopback0`", "!!!!!(成功率 100 パーセント)"],
      ["f1(FRR)", "`show ip ospf neighbor`", "1.1.1.1 が Full"],
      ["f1(FRR)", "`show ip route`", "O>* 1.1.1.1/32"],
      ["WSL", "`docker exec clab-iol-frr-f1 ping -c 3 -I 2.2.2.2 1.1.1.1`", "3 received"]],
    [["Node", "Command", "Success looks like"],
      ["r1 (IOL)", "`show ip interface brief`", "Ethernet0/1 at 10.0.12.1, up / up"],
      ["r1 (IOL)", "`show ip ospf neighbor`", "2.2.2.2 in FULL"],
      ["r1 (IOL)", "`show ip route ospf`", "O 2.2.2.2 [110/…] via 10.0.12.2"],
      ["r1 (IOL)", "`ping 2.2.2.2 source Loopback0`", "!!!!! (100 percent)"],
      ["f1 (FRR)", "`show ip ospf neighbor`", "1.1.1.1 in Full"],
      ["f1 (FRR)", "`show ip route`", "O>* 1.1.1.1/32"],
      ["WSL", "`docker exec clab-iol-frr-f1 ping -c 3 -I 2.2.2.2 1.1.1.1`", "3 received"]]),
  X0, 1.5, XW, [1.6, 6.2, 4.33], 13, 0.6);
  box(s, X0, 6.3, XW, 0.55, C.sand);
  txt(s, t("記録欄: r1 の show ip ospf neighbor と f1 の show ip route の表示を、手順書の記録欄に貼る", "Record box: paste r1's show ip ospf neighbor and f1's show ip route into the guide's record box"),
    { x: X0 + 0.2, y: 6.3, w: XW - 0.4, h: 0.55, fontSize: 13, bold: true, color: C.brown, valign: "middle" });
}

// ---------- ステップ 10 ----------
stepSlide({
  n: 10, title: t("片付ける", "Clean up"), where: "WSL",
  what: t("立てたときと同じ IOL_IMAGE を渡す(片付けのときも設計図を読み直すため)", "Pass the same IOL_IMAGE as when you brought it up (containerlab rereads the topology)"),
  cmd: ["make down TOPO=iol-frr.clab.yml \\", "  IOL_IMAGE=vrnetlab/cisco_iol:17.18.02", t("# WSL ごと止めるとき(PowerShell)", "# to stop WSL entirely (PowerShell)"), "wsl --shutdown"],
  ok: t("docker ps に clab-iol-frr- のコンテナが残っていない", "No clab-iol-frr- containers left in docker ps"),
  note: t("最後に手順書の「記録のまとめ」の表を埋める", "Finally, fill in the summary table at the end of the guide"),
});

// ---------- 困ったとき ----------
const TROUBLE = t(
  [["起きること", "ありそうな原因", "直し方"],
    ["WSL が起動しない", "BIOS/UEFI で仮想化が無効", "ステップ 0 に戻る"],
    [".wsl のファイルを開けない", "WSL が 2.4.4 より古い", "wsl --update"],
    ["Nested virtualization is not supported", "Windows 10、または入れ子の仮想化がオフ", "IOL・FRR はコンテナ型なので進めてよいはず(未確認)"],
    ["containerlab が Docker につながらない", "Docker Desktop の連携が有効", "ステップ 3"],
    ["make up で IOL を pull しようとして失敗", "IOL_IMAGE のタグが違う", "docker images のタグをそのまま渡す"],
    ["OSPF が ExStart のまま", "リンクの MTU が 1500 でない", "リンクに mtu: 1500(ひな形は書いてある)"],
    ["設定を直したのに反映されない", "startup-config は最初の起動だけ", "make down → make up(または make reset)"]],
  [["Symptom", "Likely cause", "Fix"],
    ["WSL won't start", "Virtualization disabled in BIOS/UEFI", "Back to step 0"],
    ["The .wsl file won't open", "WSL older than 2.4.4", "wsl --update"],
    ["Nested virtualization is not supported", "Windows 10, or nested virtualization off", "Fine for container-based IOL and FRR (unverified)"],
    ["containerlab can't reach Docker", "Docker Desktop integration on", "Step 3"],
    ["make up tries to pull IOL and fails", "Wrong IOL_IMAGE tag", "Pass the tag shown by docker images"],
    ["OSPF stuck in ExStart", "Link MTU isn't 1500", "mtu: 1500 on the link (the template has it)"],
    ["Config edits don't apply", "startup-config only on first boot", "make down → make up (or make reset)"]]);
const TROUBLE2 = t(
  [["起きること", "ありそうな原因", "直し方"],
    ["REMOTE HOST IDENTIFICATION HAS CHANGED", "立て直すと機器の鍵が変わる", "ssh-keygen -R 172.30.37.11"],
    ["管理 IP が社内や VPN と重なる", "172.30.37.0/24 が重なっている", "設計図の mgmt の番号を変える"],
    ["Windows のアプリから管理 IP に届かない", "管理網は WSL の中", "WSL から ssh。Windows に静的ルートを足す方法もある(未確認)"],
    ["しばらくするとラボが止まる", "ターミナルを全部閉じると WSL が止まる", "使う間はターミナルを 1 つ開いておく"],
    ["とても遅い", "ファイルが /mnt/c の下", "~ の下に置く(ステップ 6)"],
    ["containerlab が動かない(IPv6)", "カーネルで IPv6 を無効にしている", "IPv6 は無効にしない(containerlab の前提)"]],
  [["Symptom", "Likely cause", "Fix"],
    ["REMOTE HOST IDENTIFICATION HAS CHANGED", "Rebuilding gives the node a new key", "ssh-keygen -R 172.30.37.11"],
    ["Mgmt IPs clash with office or VPN", "172.30.37.0/24 overlaps", "Change the mgmt range in the topology"],
    ["Windows apps can't reach the mgmt IPs", "The mgmt network lives in WSL", "ssh from WSL. A Windows static route also works (unverified)"],
    ["The lab stops after a while", "WSL stops when all terminals close", "Keep one terminal open"],
    ["Very slow", "Files under /mnt/c", "Keep them under ~ (step 6)"],
    ["containerlab fails (IPv6)", "IPv6 disabled in the kernel", "Keep IPv6 enabled (containerlab requirement)"]]);
[TROUBLE, TROUBLE2].forEach((rows, i) => {
  const s = base(t("困ったとき", "Troubleshooting"), t(`困ったとき(公式の文書の注意)${i ? " 2/2" : " 1/2"}`, `When things go wrong (official cautions)${i ? " 2/2" : " 1/2"}`));
  table(s, rows, X0, 1.45, XW, [4.1, 3.9, 4.13], 12, 0.56);
  txt(s, t("どれも実際には試していません。起きたら、そのステップの記録欄に書いてください", "None of these has been reproduced. If one happens, note it in that step's record box"),
    { x: X0, y: 6.68, w: XW, h: 0.3, fontSize: 12, color: C.sub });
});

// ---------- 記録のまとめ ----------
{
  const s = base(t("記録", "Record"), t("記録のまとめ(全部終わったら埋める)", "Summary of the record (fill in when done)"));
  const names = t(["0 事前チェック", "1 WSL", "2 Containerlab の WSL", "3 Docker Desktop", "4 メモリと CPU", "5 Docker と containerlab", "6 ラボのファイル", "7 FRR だけのラボ", "8 IOL のイメージ", "9 IOL + FRR", "10 片付け"],
    ["0 Pre-checks", "1 WSL", "2 Containerlab distro", "3 Docker Desktop", "4 Memory and CPU", "5 Docker and containerlab", "6 Lab files", "7 FRR-only lab", "8 IOL image", "9 IOL + FRR", "10 Clean up"]);
  table(s, [t(["ステップ", "結果", "詰まった時間", "ひとことメモ"], ["Step", "Result", "Time stuck", "One-line note"]), ...names.map((n) => [n, "", "", ""])],
    X0, 1.4, XW, [3.2, 1.6, 1.9, 5.43], 11.5, 0.4);
  txt(s, t("いちばん時間がかかったところ・手順書と違っていたところも、手順書の最後に書く", "Also note where it took longest and where reality differed, at the end of the guide"),
    { x: X0, y: 6.7, w: XW, h: 0.3, fontSize: 12, color: C.sub });
}

// ---------- 確かめたこと ----------
{
  const s = base(t("まとめ", "Wrap-up"), t("確かめたこと・まだのこと", "What was checked and what wasn't"));
  const rows = t(
    [["WSL・WSL-Containerlab・containerlab・vrnetlab・FRR の手順", "公式の原稿を 2026-12-31 に読んで確認", C.teal],
      ["2 台ラボの設計図 iol-frr.clab.yml", "make check とリポジトリの試験は通った", C.teal],
      ["Windows での導入・make up・OSPF・ping", "未確認(この手順書で初めて試す)", C.red],
      ["各ステップの時間・IOL の起動時間", "未確認(表の時間は目安)", C.red],
      ["専用の WSL に git・make・python3 があるか", "未確認", C.red],
      ["MTU をそろえないと OSPF が止まるか", "未確認(ひな形ではそろえてある)", C.red]],
    [["Procedures for WSL, WSL-Containerlab, containerlab, vrnetlab, FRR", "Checked against official sources, 2026-12-31", C.teal],
      ["Two-node topology iol-frr.clab.yml", "Passes make check and the repo tests", C.teal],
      ["WSL install on Windows, make up, OSPF, ping", "Unverified (first tried with this guide)", C.red],
      ["Time per step, IOL boot time", "Unverified (times are guesses)", C.red],
      ["git, make, python3 in the dedicated distro", "Unverified", C.red],
      ["OSPF stalls without matching MTU", "Unverified (the template sets it)", C.red]]);
  rows.forEach(([h, st, col], i) => {
    const y = 1.5 + i * 0.86;
    box(s, X0, y, XW, 0.72, i % 2 ? C.paper : C.mist, C.line);
    s.addShape(pptx.ShapeType.rect, { x: X0, y, w: 0.1, h: 0.72, fill: { color: col }, line: { color: col } });
    txt(s, h, { x: X0 + 0.3, y, w: 6.9, h: 0.72, fontSize: 14.5, bold: true, color: C.deep, valign: "middle" });
    txt(s, st, { x: X0 + 7.3, y, w: 4.7, h: 0.72, fontSize: 14, bold: true, color: col, valign: "middle" });
  });
}

// ---------- 出典 ----------
{
  const s = base(t("まとめ", "Wrap-up"), t("出典", "Sources"));
  const src = [
    ["Microsoft: " + t("WSL のインストール", "Install WSL"), "https://learn.microsoft.com/" + t("ja-jp", "en-us") + "/windows/wsl/install"],
    ["Microsoft: " + t("WSL の詳細設定(.wslconfig)", "Advanced settings in WSL (.wslconfig)"), "https://learn.microsoft.com/" + t("ja-jp", "en-us") + "/windows/wsl/wsl-config"],
    ["containerlab: Windows (WSL)", "https://containerlab.dev/windows/"],
    ["containerlab: " + t("インストール", "Installation"), "https://containerlab.dev/install/"],
    ["containerlab: Cisco IOL", "https://containerlab.dev/manual/kinds/cisco_iol/"],
    ["containerlab: FRR", "https://containerlab.dev/manual/kinds/frr/"],
    ["WSL-Containerlab", "https://github.com/srl-labs/wsl-containerlab"],
    ["vrnetlab: cisco/iol/README.md", "https://github.com/srl-labs/vrnetlab/blob/master/cisco/iol/README.md"],
    [t("この手順書(Markdown)", "This guide (Markdown)"), "https://github.com/w-index-m/nirvana-lab/blob/main/docs/wsl2-containerlab-iol-frr-guide" + t("", ".en") + ".md"],
  ];
  src.forEach(([h, u], i) => {
    const y = 1.5 + i * 0.58;
    txt(s, h, { x: X0, y, w: 4.6, h: 0.5, fontSize: 14, bold: true, color: C.deep, valign: "middle" });
    s.addText([{ text: u, options: { hyperlink: { url: u }, color: C.teal } }], { x: X0 + 4.7, y, w: 7.4, h: 0.5, fontFace: F, fontSize: 11.5, margin: 0, valign: "middle" });
  });
}

// フォルダの項目を含まない zip にして書き出す([Content_Types].xml を先頭に)
(async () => {
  const JSZip = require("jszip");
  const buf = await pptx.write({ outputType: "nodebuffer" });
  const src = await JSZip.loadAsync(buf, { createFolders: false });
  const names = Object.keys(src.files).filter((n) => !src.files[n].dir);
  names.sort((a, b) => (a === "[Content_Types].xml" ? -1 : b === "[Content_Types].xml" ? 1 : 0));
  const out = new JSZip();
  for (const n of names) out.file(n, await src.files[n].async("nodebuffer"), { createFolders: false });
  fs.writeFileSync(OUT, await out.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log(`wrote ${OUT} (${page} slides)`);
})();
