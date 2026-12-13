const pptxgen = require("pptxgenjs");
const path = require("path");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require("/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js");

const THEME = {
  name: "AI Network Lab",
  headFontFace: "メイリオ",
  bodyFontFace: "メイリオ",
  colors: {
    dk1: "1B2A33", lt1: "FFFFFF", dk2: "0E2F3A", lt2: "EEF4F5",
    accent1: "12A594", accent2: "E8962A", accent3: "D9534F",
    accent4: "3A7CA5", accent5: "6C8A96", accent6: "2BD9A0",
    hlink: "12A594", folHlink: "6C8A96",
  },
};
const HEX = THEME.colors;
// Usage: node tools/decks/ai_driven_network_lab_deck.js [out.pptx]
//        python3 tools/decks/fixfont_meiryo.py out.pptx   (sets the East Asian font to Meiryo)
// English version: python3 tools/decks/ai_driven_network_lab_en.py writes ai_driven_network_lab_en_deck.js
const REPO = path.resolve(__dirname, "..", "..");
const NB = path.join(REPO, "docs", "images", "neighbor-check") + path.sep;
const IMG = path.join(REPO, "docs", "images") + path.sep;
const VIMG = path.join(REPO, "docs", "verification", "img") + path.sep;
const OUT = process.argv[2] || "ai-driven-network-lab.pptx";

async function icon(name, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "AI driven ネットワークラボ";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "DARK_TITLE",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.35, w: 8.8, h: 1.3, fontSize: 36, bold: true, color: C.background1, valign: "bottom", align: "left" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.8, w: 8.8, h: 1.3, fontSize: 16, color: C.accent6, valign: "top", align: "left" }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.28, w: 8.2, h: 0.7, fontSize: 24, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "AI driven ネットワークラボ", options: { x: 0.5, y: 5.2, w: 4, h: 0.3, fontSize: 9, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 9.0, y: 5.2, w: 0.5, h: 0.3, fontSize: 9, color: C.accent5, align: "right" },
  });

  const ic = {};
  for (const [k, n, c] of [
    ["user", "FaUserTie", HEX.lt1], ["robot", "FaRobot", HEX.lt1], ["git", "FaGithub", HEX.lt1],
    ["check", "FaClipboardCheck", HEX.lt1], ["route", "FaRoute", HEX.lt1], ["pr", "FaCodeBranch", HEX.lt1],
    ["warn", "FaExclamationTriangle", HEX.lt1], ["tip", "FaLightbulb", HEX.lt1], ["bug", "FaBug", HEX.lt1],
    ["hammer", "FaHammer", HEX.lt1], ["flask", "FaFlask", HEX.lt1], ["link", "FaLink", HEX.lt1],
    ["server", "FaServer", HEX.accent1], ["syringe", "FaSyringe", HEX.accent1], ["terminal", "FaTerminal", HEX.accent1],
    ["vm", "FaHdd", HEX.lt1], ["box", "FaBoxOpen", HEX.lt1], ["code", "FaPython", HEX.lt1], ["dizzy", "FaDizzy", HEX.lt1], ["desktop", "FaDesktop", HEX.lt1], ["plug", "FaPlug", HEX.lt1],
  ]) ic[k] = await icon(n, c);

  const circleIcon = (s, key, x, y, d, fill) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: "icon circle" });
    const p = d * 0.25;
    s.addImage({ data: ic[key], x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, objectName: "icon" });
  };
  // 起承転結 badge (the deck's motif)
  const BADGE = { "起": C.accent4, "承": C.accent1, "転": C.accent2, "結": C.text2 };
  const badge = (s, k) => {
    s.addShape(pres.shapes.OVAL, { x: 8.9, y: 0.33, w: 0.6, h: 0.6, fill: { color: BADGE[k] }, line: { color: BADGE[k] }, objectName: "chapter badge" });
    s.addText(k, { x: 8.9, y: 0.33, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  };
  const content = (sec, k, title) => {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
    s.addText(title, { placeholder: "title" });
    badge(s, k);
    return s;
  };
  const card = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.1, objectName: name });
  const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, valign: "top", color: C.text1 }, o));
  const th = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, fontSize: 12 } });
  const td = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 11, color: C.text1, fill: { color: C.background1 } }, o) });
  const tdz = (t, o = {}) => td(t, Object.assign({ fill: { color: C.background2 } }, o));
  const SEC = { ki: "起　はじまり", sho: "承　できること", ten: "転　面白い発想", ketsu: "結　まとめ" };

  // ================= 起 =================
  pres.addSection({ title: SEC.ki });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.ki });
  s.addText("AI driven ネットワークラボ", { placeholder: "title" });
  s.addText("AIに「確かめて」と言うと、仮想の機器が立ち上がり、\n構成とルーティングを調べて、経路まで足して試してくれる", { placeholder: "body" });
  s.addText("ニルバーナ（nirvana-lab）での検証から　2026年12月", { x: 0.7, y: 4.38, w: 6.2, h: 0.42, fontSize: 12, color: C.background2, valign: "middle", isTextBox: true, margin: 0 });
  s.addNotes("サンドボックス（クラウド上の作業用の仮想マシン）でネットワークエミュレーターを動かし、AIに指示して構成やルーティングを確かめてきた流れを、起承転結でまとめました。");

  // 2 What it is (emulator vs VM)
  s = content(SEC.ki, "起", "まず正直に：これは「本物の OS」ではありません");
  txt(s, "中身はニセモノ、パケットはホンモノ。だから AI が何度でも立てて、壊して、確かめられる", { x: 0.5, y: 1.0, w: 9.0, h: 0.34, fontSize: 13, bold: true, italic: true, color: C.accent1, valign: "middle" });
  card(s, 0.5, 1.42, 4.3, 2.5, C.background2, "typical lab");
  circleIcon(s, "vm", 0.72, 1.55, 0.52, C.accent5);
  txt(s, "よくあるネットワークラボ", { x: 1.38, y: 1.56, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "EVE-NG・CML など", options: { bullet: true, breakLine: true } },
    { text: "Cisco IOS などの本物の OS イメージを VM で動かす", options: { bullet: true, breakLine: true } },
    { text: "再現度は高いが、重くてライセンスも要る", options: { bullet: true } },
  ], { x: 0.72, y: 2.17, w: 3.95, h: 1.6, fontSize: 12.5, paraSpaceAfter: 5 });
  card(s, 5.2, 1.42, 4.3, 2.5, C.text2, "this lab");
  circleIcon(s, "code", 5.42, 1.55, 0.52, C.accent1);
  txt(s, "このラボ（ニルバーナ）", { x: 6.08, y: 1.56, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: C.background1, valign: "middle" });
  txt(s, [
    { text: "自作の Python が機器のふりをする", options: { bullet: true, breakLine: true } },
    { text: "Cisco IOS に加え、富士通 Si-R・APRESIA など十数機種", options: { bullet: true, breakLine: true } },
    { text: "Si-R・APRESIA はそれぞれの書き方で設定", options: { bullet: true, breakLine: true } },
    { text: "OSPF・BGP・RIP・SNMP・gNMI は本物のパケットで話す", options: { bullet: true } },
  ], { x: 5.42, y: 2.17, w: 3.95, h: 1.65, fontSize: 12.5, color: C.background1, paraSpaceAfter: 5 });
  card(s, 0.5, 4.05, 9.0, 0.95, C.background2, "sandbox card");
  circleIcon(s, "box", 0.7, 4.245, 0.56, C.accent4);
  txt(s, [
    { text: "成り立つ理由：生成 AI のサンドボックス（隔離された実行環境）", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "AI が自分専用のクラウド上の Linux を持ち、パッケージを入れ、エミュレーターを起動し、API と CLI を叩いて出力を読み、直してまた試す。手元の PC や本番機器には触れないので、何度壊しても安全", options: { color: C.text1 } },
  ], { x: 1.45, y: 4.09, w: 7.9, h: 0.87, fontSize: 11, valign: "middle", paraSpaceAfter: 2 });
  s.addNotes("AI driven ネットワークラボという呼び方は合っています。ただし中身は実機の OS イメージではなく、Cisco IOS だけでなく富士通 Si-R や APRESIA も含めて、機器の CLI とプロトコルの動きをまねる自作エミュレーターです。実機での確認は「転」の章で別に紹介します。");

  // 3 Core idea
  s = content(SEC.ki, "起", "やりたいこと：AI に指示して構成と経路を確かめる");
  card(s, 0.5, 1.25, 3.6, 3.75, C.background2, "statement card");
  txt(s, [
    { text: "たとえば、こう言うだけ", options: { fontSize: 12, color: C.accent5, breakLine: true } },
    { text: "「エミュレーターの Catalyst に OSPF の経路を入れて、受け取れるか確かめて」", options: { fontSize: 16, bold: true, color: C.text2, breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "起動・設定・経路の注入・show での確認・報告まで、AI が進めます。", options: { fontSize: 12.5 } },
  ], { x: 0.75, y: 1.45, w: 3.1, h: 3.4, paraSpaceAfter: 4 });
  [["check", "構成をチェック", "到達性・経路表・隣接関係を総当たりで確かめる"],
   ["route", "経路を足して試す", "ルートインジェクターで RIP / BGP / OSPF の経路を入れ、受け取り方と消え方を見る"],
   ["pr", "直して PR にする", "見つけた問題を直してテストを足し、CI を通してから人が判断する"]].forEach(([k, h, b], i) => {
    const y = 1.3 + i * 1.22;
    circleIcon(s, k, 4.5, y + 0.05, 0.7, C.accent1);
    txt(s, h, { x: 5.4, y, w: 4.1, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    txt(s, b, { x: 5.4, y: y + 0.42, w: 4.1, h: 0.75, fontSize: 12 });
  });
  s.addNotes("中心は構成やルーティングのチェック。ルートインジェクターを入れたことで、経路を追加したときの動きまで確かめられます。");

  // ================= 承 =================
  pres.addSection({ title: SEC.sho });
  s = content(SEC.sho, "承", "しくみ：人 → AI → サンドボックス ⇄ GitHub");
  const colBox = (x, w, key, head, lines, fill) => {
    card(s, x, 1.3, w, 2.95, fill, head + " box");
    circleIcon(s, key, x + w / 2 - 0.3, 1.45, 0.6, C.text2);
    txt(s, head, { x: x + 0.1, y: 2.1, w: w - 0.2, h: 0.4, fontSize: 14, bold: true, color: C.background1, align: "center" });
    txt(s, lines.map((t, i) => ({ text: t, options: { breakLine: i < lines.length - 1 } })), { x: x + 0.12, y: 2.55, w: w - 0.24, h: 1.6, fontSize: 11, color: C.background1, align: "center", paraSpaceAfter: 3 });
  };
  colBox(0.5, 1.6, "user", "あなた", ["何を確かめるか指示", "PR・マージを判断"], C.accent5);
  colBox(2.45, 1.75, "robot", "AI エージェント", ["手順を考える", "コマンドを実行", "出力を読む", "原因を調べて直す"], C.accent4);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.55, y: 1.3, w: 2.85, h: 2.95, fill: { color: C.background2 }, line: { color: C.accent1, width: 1.5 }, rectRadius: 0.1, objectName: "sandbox box" });
  txt(s, "サンドボックス（クラウドの作業用 VM）", { x: 4.65, y: 1.38, w: 2.65, h: 0.35, fontSize: 10.5, bold: true, color: C.accent1, align: "center" });
  [["server", "エミュレーター", "機器のふり。OSPF/BGP/RIP は実パケット"], ["syringe", "ルートインジェクター", "RIP/BGP/OSPF の相手役。経路を注入"], ["terminal", "確認スクリプト", "show・API で結果を集める"]].forEach(([k, h, b], i) => {
    const y = 1.8 + i * 0.8;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.7, y, w: 2.55, h: 0.7, fill: { color: C.background1 }, line: { color: C.background1 }, rectRadius: 0.06, objectName: h });
    s.addImage({ data: ic[k], x: 4.8, y: y + 0.18, w: 0.34, h: 0.34 });
    txt(s, [{ text: h, options: { bold: true, fontSize: 11, color: C.text2, breakLine: true } }, { text: b, options: { fontSize: 9 } }], { x: 5.22, y: y + 0.04, w: 1.98, h: 0.62, valign: "middle" });
  });
  colBox(7.9, 1.6, "git", "GitHub", ["PR とレビュー", "Actions の CI", "画面の撮影"], C.text2);
  [[2.1, 2.45], [4.2, 4.55], [7.4, 7.9]].forEach(([a, b]) => s.addShape(pres.shapes.LINE, { x: a + 0.03, y: 2.78, w: b - a - 0.06, h: 0, line: { color: C.accent5, width: 2, endArrowType: "triangle" }, objectName: "arrow" }));
  s.addShape(pres.shapes.LINE, { x: 7.45, y: 3.05, w: 0.4, h: 0, line: { color: C.accent5, width: 2, beginArrowType: "triangle" }, objectName: "arrow back" });
  card(s, 0.5, 4.45, 9.0, 0.55, C.background2, "return note");
  txt(s, "結果と PR を AI があなたに報告 → あなたが確認してマージ。本番の機器には一切触らない", { x: 0.7, y: 4.45, w: 8.6, h: 0.55, fontSize: 12, color: C.text2, valign: "middle" });
  s.addNotes("エミュレーターとルートインジェクターを同じサンドボックスで動かし、ループバック経由で実際にパケットをやり取りします。サンドボックスで撮れない画面は GitHub Actions で撮影しました。");

  // 5 Loop
  s = content(SEC.sho, "承", "検証の流れ：8 つのステップを AI が回す");
  [["指示", "確かめたいことを一言で伝える"], ["環境を立てる", "エミュレーターをサンドボックスで起動"],
   ["設定を入れる", "router ospf / bgp / rip などを投入"], ["経路を注入", "ルートインジェクターで経路を広告"],
   ["確かめる", "show ip route・ネイバー・API を読む"], ["直してテスト", "原因を調べ、修正とテストを足す"],
   ["PR と CI", "GitHub で自動テスト・画面撮影"], ["あなたが判断", "結果を見てマージするか決める"]].forEach(([h, b], i) => {
    const col = i % 4, row = Math.floor(i / 4);
    const x = 0.5 + col * 2.3, y = 1.25 + row * 1.95;
    const last = i === 7;
    card(s, x, y, 2.0, 1.7, last ? C.accent2 : C.background2, "step " + (i + 1));
    s.addShape(pres.shapes.OVAL, { x: x + 0.15, y: y + 0.15, w: 0.45, h: 0.45, fill: { color: last ? C.background1 : C.accent1 }, line: { color: last ? C.background1 : C.accent1 }, objectName: "step number" });
    txt(s, String(i + 1), { x: x + 0.15, y: y + 0.15, w: 0.45, h: 0.45, fontSize: 14, bold: true, color: last ? C.accent2 : C.background1, align: "center", valign: "middle" });
    txt(s, h, { x: x + 0.15, y: y + 0.68, w: 1.75, h: 0.35, fontSize: 14, bold: true, color: last ? C.background1 : C.text2 });
    txt(s, b, { x: x + 0.15, y: y + 1.03, w: 1.75, h: 0.6, fontSize: 10.5, color: last ? C.background1 : C.text1 });
    if (col < 3) s.addShape(pres.shapes.LINE, { x: x + 2.03, y: y + 0.85, w: 0.24, h: 0, line: { color: C.accent5, width: 1.5, endArrowType: "triangle" }, objectName: "flow arrow" });
  });
  s.addNotes("1〜7 は AI が進め、8 の判断だけは人が持ちます。問題が見つかれば 5 から 6 に戻ってやり直します。");

  // 6 Instruction examples
  s = content(SEC.sho, "承", "指示の例と、AI がやったこと");
  const ex = [
    ["「エミュレーターで到達性を確かめて」", "機器を起動し、同じセグメントでつながる機器を総当たりで確認", "15 項目すべて通過（最初は 14）"],
    ["「ルートインジェクターで経路を入れて」", "Catalyst に RIP / BGP / OSPF を設定し、経路を注入して show で確認", "3 つとも受信。問題を 2 つ発見"],
    ["「LLDP / CDP のつながりを画面で見せて」", "隣接チェックを作り、4 つの状態を再現して撮影", "画面 4 枚（Actions で撮影）"],
    ["「起動が遅いのを何とかして」", "起動時間を計測し、毎回の pip install を省く", "10.1 秒 → 0.8 秒"],
  ];
  s.addTable([[th("あなたの指示"), th("AI がやったこと"), th("結果")], ...ex.map((r, i) => {
    const f = i % 2 ? td : tdz;
    return [f(r[0], { bold: true, color: C.text2 }), f(r[1]), f(r[2], { bold: true, color: C.accent1 })];
  })], { x: 0.5, y: 1.25, w: 9.0, colW: [2.9, 3.9, 2.2], rowH: [0.42, 0.85, 0.85, 0.85, 0.85], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.08 });
  s.addNotes("どれも指示は一言。手順とコマンドは AI が決めて実行し、出力を読んで結果を返しています。");

  // 7 Case reachability
  s = content(SEC.sho, "承", "できること①　構成と到達性を総当たりでチェック");
  card(s, 0.5, 1.25, 3.0, 3.75, C.text2, "stat card");
  txt(s, "15 / 15", { x: 0.6, y: 1.55, w: 2.8, h: 1.0, fontSize: 48, bold: true, color: C.accent6, align: "center" });
  txt(s, "到達性の確認項目がすべて通過", { x: 0.7, y: 2.6, w: 2.6, h: 0.5, fontSize: 13, color: C.background1, align: "center" });
  txt(s, "最初は 14 / 15", { x: 0.7, y: 3.2, w: 2.6, h: 0.4, fontSize: 12, color: C.background2, align: "center" });
  txt(s, "PR #67（マージ済み）", { x: 0.7, y: 4.4, w: 2.6, h: 0.4, fontSize: 11, color: C.accent6, align: "center" });
  [["見つけたこと", "ASA の経路が経路表に入っておらず、FW 経由の通信が「穴」に見えていた"],
   ["直したこと", "ASA の経路を加え、総当たりは同じセグメントでつながる機器だけに絞った"],
   ["ついでに直した", "エリア種別を no-summary に変えても、他のルーターの経路が再計算されなかった"],
   ["足した機能", "行きと帰りの経路が違う所を探す非対称チェック（API とテスト 11 件）"]].forEach(([h, b], i) => {
    const y = 1.25 + i * 0.95;
    txt(s, h, { x: 3.85, y, w: 5.65, h: 0.32, fontSize: 13, bold: true, color: C.accent1 });
    txt(s, b, { x: 3.85, y: y + 0.33, w: 5.65, h: 0.55, fontSize: 12 });
  });
  s.addNotes("1 項目落ちた原因を AI が追い、ASA の経路が抜けていたことを突き止めて直しました。");

  // 8 Route injector
  s = content(SEC.sho, "承", "できること②　経路を足して試す");
  const rt = [["RIP", "なし", "2経路 (R)", "—"], ["BGP", "Established", "2経路 (B)", "Idle、経路も消えた"], ["OSPF", "Full", "2経路 (O E2)", "約1分で両方消えた"]];
  s.addTable([[th("プロトコル"), th("ネイバー"), th("受けた経路"), th("相手を止めると")], ...rt.map((r, i) => {
    const f = i % 2 ? td : tdz;
    return [f(r[0], { bold: true, color: C.text2 }), f(r[1], { bold: true, color: C.accent1 }), f(r[2]), f(r[3])];
  })], { x: 0.5, y: 1.25, w: 5.1, colW: [1.05, 1.2, 1.25, 1.6], rowH: [0.42, 0.6, 0.6, 0.6], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.06 });
  txt(s, "相手役：route_injector_cli.py（RIP / BGP）と OSPFNeighborFaker（OSPF）。注入先はエミュレーターの Catalyst1（10.9.9.1）。経路が増えたとき・相手が消えたときの動きを、構成を変える前に試せる。", { x: 0.5, y: 3.85, w: 5.1, h: 1.15, fontSize: 11, color: C.accent5 });
  card(s, 5.85, 1.25, 3.65, 3.75, C.text1, "cli output");
  txt(s, [
    { text: "Catalyst1# show ip ospf neighbor", options: { color: HEX.accent6, breakLine: true } },
    { text: "10.9.9.60  1  Full/DROTHER", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Catalyst1# show ip route ospf", options: { color: HEX.accent6, breakLine: true } },
    { text: "O E2 192.168.200.0/24", options: { breakLine: true } },
    { text: "     [110/20] via 10.9.9.60", options: { breakLine: true } },
    { text: "O E2 192.168.201.0/24", options: { breakLine: true } },
    { text: "     [110/30] via 10.9.9.60", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Catalyst1# show ip route bgp", options: { color: HEX.accent6, breakLine: true } },
    { text: "B    172.16.60.0/24 [20/0]", options: { breakLine: true } },
    { text: "B    172.16.61.0/24 [20/0]" },
  ], { x: 6.0, y: 1.4, w: 3.4, h: 3.5, fontFace: "メイリオ", fontSize: 10, color: C.background1 });
  s.addNotes("2026-12-12 にサンドボックスで実施。3 プロトコルとも経路を受け取り、相手を止めると経路が消えることまで確かめました。");

  // 9 LLDP
  s = content(SEC.sho, "承", "できること③　LLDP / CDP で機器のつながりを見る");
  txt(s, [
    { text: "ケーブルの両側で隣接が見えているかを、サイバービューの線で表示", options: { breakLine: true } },
    { text: "黄色：片側だけ見えている／ポートが食い違い", options: { bullet: true, breakLine: true } },
    { text: "赤の点線：隣接が消えた", options: { bullet: true, breakLine: true } },
    { text: "サンドボックスにブラウザを入れられず、撮影は GitHub Actions に頼んだ", options: { breakLine: true } },
    { text: "PR #69（マージ済み）", options: { bold: true, color: HEX.accent1 } },
  ], { x: 0.5, y: 1.25, w: 3.0, h: 3.75, fontSize: 12, paraSpaceAfter: 8 });
  [["1-normal.jpg", "1 正常"], ["2-one-side.jpg", "2 片側だけ"], ["3-port-mismatch.jpg", "3 ポート食い違い"], ["4-gone.jpg", "4 隣接が消えた"]].forEach(([f, cap], i) => {
    const x = 3.75 + (i % 2) * 2.95, y = 1.25 + Math.floor(i / 2) * 1.92;
    s.addImage({ path: NB + f, x, y, w: 2.8, h: 1.75, altText: "サイバービューの画面：" + cap, objectName: cap });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.08, y: y + 1.38, w: 1.6, h: 0.3, fill: { color: C.text2 }, line: { color: C.text2 }, rectRadius: 0.05, objectName: "caption bg" });
    txt(s, cap, { x: x + 0.14, y: y + 1.38, w: 1.5, h: 0.3, fontSize: 10, color: C.background1, valign: "middle" });
  });
  s.addNotes("4 つの状態をエミュレーターで再現し、画面で見分けられることを確認しました。");

  // 10 multi-device STP / OSPF
  s = content(SEC.sho, "承", "できること④　複数台で STP と OSPF を見る");
  [[VIMG + "catalyst-stp-normal.png", "STP：Catalyst 3 台のリング", ["R3# show spanning-tree", "Gi1/0/2   Root  FWD", "Gi1/0/1   Altn  BLK"], "1 本落とすと BLK が外れて迂回、戻すとまた BLK（10/10）"],
   [VIMG + "catalyst-ospf-4dev-normal.png", "OSPF：Catalyst 4 台のチェーン", ["%OSPF-5-ADJCHG: Nbr 10.61.123.1", "  from LOADING to FULL"], "R1 が R4 の LAN を学習。R3–R4 を落とすと経路が消える（14/14）"]].forEach(([img, h, cli, b], i) => {
    const x = 0.5 + i * 4.62;
    s.addImage({ path: img, x, y: 1.2, w: 4.38, h: 2.5, altText: h, objectName: h });
    txt(s, h, { x, y: 3.8, w: 4.38, h: 0.32, fontSize: 13, bold: true, color: C.text2 });
    card(s, x, 4.15, 4.38, 0.5, C.text1, "cli");
    txt(s, cli.join("\n"), { x: x + 0.12, y: 4.17, w: 4.2, h: 0.46, fontFace: "メイリオ", fontSize: 8.5, color: C.accent6, valign: "middle" });
    txt(s, b, { x, y: 4.7, w: 4.38, h: 0.42, fontSize: 10.5, color: C.text1 });
  });
  s.addNotes("2026-11-16 にエミュレーター上で実施した試験（docs/verification）。台数は指定でき、アドレスとリンクは台数から自動で割り当てます。");

  // 11 vendor x protocol matrix
  s = content(SEC.sho, "承", "できること⑤　機種 × プロトコルを総当たり");
  const ok = (t) => tdz(t, { bold: true, color: C.accent1, align: "center" });
  const okw = (t) => td(t, { bold: true, color: C.accent1, align: "center" });
  s.addTable([
    [th("機種"), th("STP"), th("RIP"), th("OSPF"), th("BGP")],
    [tdz("Catalyst", { bold: true, color: C.text2 }), ok("✓ 10/10"), ok("✓ 14/14"), ok("✓ 14/14"), ok("✓ 14/14")],
    [td("富士通 SR-S", { bold: true, color: C.text2 }), okw("✓ 10/10"), okw("✓ 14/14"), okw("✓ 14/14"), okw("✓ 14/14")],
    [tdz("富士通 Si-R", { bold: true, color: C.text2 }), ok("✓ 10/10"), ok("✓ 14/14"), ok("✓ 14/14"), ok("✓ 14/14")],
    [td("APRESIA", { bold: true, color: C.text2 }), td("VLAN・STP・LACP・ループ検知が動く。STP は Catalyst との輪で確認（12/12）。この表の試験はまだ", { colspan: 4, color: C.accent2 })],
  ], { x: 0.5, y: 1.25, w: 5.6, colW: [1.4, 1.05, 1.05, 1.05, 1.05], rowH: [0.42, 0.5, 0.5, 0.5, 0.62], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.06 });
  txt(s, "2026-11-16 実行。各機種とも同じ機種の 3 台で、正常・障害・復旧・フラップを判定。Si-R は Si-R 形式の CLI（ospf use on・stp mode stp など）で設定", { x: 0.5, y: 3.95, w: 5.6, h: 1.05, fontSize: 11, color: C.accent5 });
  card(s, 6.4, 1.25, 3.1, 3.75, C.background2, "not yet card");
  circleIcon(s, "warn", 6.6, 1.42, 0.5, C.accent2);
  txt(s, "まだ確かめていないこと", { x: 7.2, y: 1.42, w: 2.2, h: 0.5, fontSize: 13, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "機種を混ぜた構成での RIP・BGP と、Si-R を入れた STP", options: { bullet: true, breakLine: true } },
    { text: "APRESIA の試験表と、ループ検知の表示の実機との違い", options: { bullet: true, breakLine: true } },
    { text: "Si-R は既定アドレスが全台同じで、OSPF の router ID が重なる（記録あり）", options: { bullet: true } },
  ], { x: 6.6, y: 2.1, w: 2.75, h: 2.8, fontSize: 11, paraSpaceAfter: 8 });
  s.addNotes("試験表は docs/verification/README.md。Si-R と Catalyst の OSPF、Catalyst と APRESIA の STP は、2026-12-12 に手作業で確かめました（次のスライド）。APRESIA は ApresiaLight 形式の CLI でエミュレートされていますが、この試験表には入っていません。");

  // 12 live mixed-vendor run
  s = content(SEC.sho, "承", "できること⑥　機種を混ぜてつないでみた");
  txt(s, "2026-12-12、サンドボックスでエミュレーターを起動し、そのまま実行した出力です", { x: 0.5, y: 1.08, w: 9.0, h: 0.36, fontSize: 12, color: C.accent5 });
  [["Si-R × Catalyst　OSPF", ["CAT1# show ip ospf neighbor", "10.70.12.1   Full/BDR  Gi1/0/1", "SIR1# show ip ospf neighbor", "10.70.12.2   Full/DR   lan0", "SIR1# show ip route", "O  10.70.1.0/24 via 10.70.12.2, lan0"], "両方向の ping も 5/5 で通った"],
   ["Catalyst 2 台 × APRESIA　STP の輪", ["APR1# show spanning-tree", "Port1/0/1   Altn  BLK", "Port1/0/2   Root  FWD", "", "CAT2–APR1 を止める → Port1/0/1  Root FWD", "戻す → Port1/0/1  Altn BLK"], "APRESIA も STP に加わり、輪を 1 か所で止めた"]].forEach(([h, cli, b], i) => {
    const x = 0.5 + i * 4.62;
    txt(s, h, { x, y: 1.5, w: 4.38, h: 0.34, fontSize: 13, bold: true, color: C.text2 });
    card(s, x, 1.88, 4.38, 1.62, C.text1, "cli");
    txt(s, cli.join("\n"), { x: x + 0.14, y: 1.95, w: 4.15, h: 1.5, fontFace: "メイリオ", fontSize: 9.5, color: C.accent6, valign: "top" });
    txt(s, b, { x, y: 3.55, w: 4.38, h: 0.32, fontSize: 11, color: C.text1 });
  });
  card(s, 0.5, 3.98, 9.0, 1.0, C.background2, "found card");
  circleIcon(s, "bug", 0.68, 4.2, 0.55, C.accent3);
  txt(s, [
    { text: "動かしたら見つかったこと", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "Si-R はネイバーが消えても OSPF の経路が表に残る（Catalyst 側は消える。ping は通らない）。APRESIA の show spanning-tree が Cisco と同じ書式で出る", options: { color: C.text1 } },
  ], { x: 1.4, y: 4.03, w: 7.95, h: 0.9, fontSize: 11, valign: "middle" });
  s.addNotes("構成：SIR1 lan0 と CAT1 Gi1/0/1 を 10.70.12.0/24 で OSPF。CAT2・CAT3・APR1 の 3 台で輪を作り、CAT2 をルートに。CAT1 側のポートを止めると、Si-R は約 40 秒（dead タイマー）待ってからネイバーを消した。実機ならリンクダウンですぐ気付くはず。");

  // virtual PCs
  s = content(SEC.sho, "承", "できること⑦　仮想 PC を何台も立てる");
  txt(s, [
    { text: "50 台", options: { fontSize: 40, bold: true, color: C.accent1, breakLine: true } },
    { text: "PC 50 台とスイッチ 2 台を 0.4 秒で作成。メモリの増加は約 11MB（2026-12-12）", options: { fontSize: 11, color: C.accent5 } },
  ], { x: 0.5, y: 1.15, w: 4.3, h: 1.25 });
  txt(s, "PC でできること", { x: 0.5, y: 2.45, w: 4.3, h: 0.34, fontSize: 13, bold: true, color: C.text2 });
  txt(s, ["ping・traceroute で到達性を見る", "ifconfig・arp で自分の設定を見る", "nc・curl・ssh でサーバー役と話す"].map((t, j, a) => ({ text: t, options: { bullet: true, breakLine: j < a.length - 1 } })), { x: 0.5, y: 2.8, w: 4.3, h: 1.0, fontSize: 12, paraSpaceAfter: 4 });
  card(s, 5.2, 1.15, 4.3, 2.0, C.text1, "cli");
  txt(s, ["pc1$ ifconfig", "  inet 10.80.1.1  netmask 255.255.255.0", "", "pc1$ ping 10.80.1.50   ← 隣のスイッチの先", "3 packets transmitted, 3 received", "", "pc30$ ping 10.80.1.2", "3 packets transmitted, 3 received"].join("\n"),
      { x: 5.34, y: 1.22, w: 4.05, h: 1.86, fontFace: "メイリオ", fontSize: 9.5, color: C.accent6, valign: "top" });
  txt(s, "スイッチをまたいでも、PC 同士の ping が通った", { x: 5.2, y: 3.2, w: 4.3, h: 0.32, fontSize: 11, color: C.text1 });
  card(s, 0.5, 3.92, 9.0, 1.05, C.background2, "real vm card");
  circleIcon(s, "vm", 0.68, 4.17, 0.55, C.accent5);
  txt(s, [
    { text: "本物の仮想マシンやコンテナは立てられない", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "サンドボックス自体が VM で、入れ子の VM に要る /dev/kvm が無い。docker も起動していない。ネットワーク名前空間は作れたが、その先は未検証", options: { color: C.text1 } },
  ], { x: 1.4, y: 3.96, w: 7.95, h: 0.97, fontSize: 11, valign: "middle" });
  s.addNotes("2026-12-12 にサンドボックスで確認。エミュレーターの pc 型を 50 台、Catalyst 2 台に 25 台ずつつないだ。pc1 から隣のスイッチの pc50、pc30 から pc2 へ ping 3/3。PC の中で python3 -m http.server を 8080 番で起こすとホスト側の番号と重なって失敗したので、PC 同士の HTTP はまだ確かめていない。");

  // ================= 転 =================
  pres.addSection({ title: SEC.ten });
  // 10 AI finds its own tests
  s = content(SEC.ten, "転", "ひねり①　検証のネタを AI 自身に考えさせる");
  txt(s, "人が頼むだけでなく、AI がコードを読んで弱そうな所を探し、変わった組み合わせで試す", { x: 0.5, y: 1.2, w: 9.0, h: 0.6, fontSize: 13, color: C.text2 });
  [["bug", C.accent3, "設定を保存し忘れる箇所を監査", "新機能の状態が保存の対象に入っておらず、再起動のたびに BIG-IP・ALB の設定が全部消えていた。実バグ、修正済み"],
   ["link", C.accent4, "gNMI を BIG-IP に通してみる", "HTTP と SSH 用に作った中継に、gRPC を流しても素通りするか。結果は設計どおり成功"],
   ["flask", C.accent2, "automap の送信元を疑う", "SNAT が VIP を使っていて、Self IP を使うべきだった。動かして初めて分かったバグ、修正済み"]].forEach(([k, col, h, b], i) => {
    const y = 1.95 + i * 1.03;
    circleIcon(s, k, 0.5, y, 0.6, col);
    txt(s, h, { x: 1.3, y: y - 0.02, w: 4.0, h: 0.34, fontSize: 13.5, bold: true, color: C.text2 });
    txt(s, b, { x: 1.3, y: y + 0.33, w: 4.0, h: 0.66, fontSize: 10.5 });
  });
  s.addChart(pres.charts.LINE, [{ name: "達成 CPS", labels: ["10", "30", "60", "100", "200", "400", "800"], values: [9.9, 29.2, 56.7, 92.4, 105.2, 102.7, 109.4] }], {
    x: 5.6, y: 1.9, w: 3.9, h: 2.75, chartColors: [HEX.accent2], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    showTitle: true, title: "SSH の新規接続：狙った数 vs 出た数", titleFontSize: 11, titleColor: HEX.dk2, titleFontFace: "+mn-lt",
    catAxisTitle: "狙った CPS", showCatAxisTitle: true, catAxisTitleFontSize: 9, catAxisTitleColor: HEX.accent5,
    catAxisLabelColor: HEX.accent5, valAxisLabelColor: HEX.accent5, catAxisLabelFontSize: 9, valAxisLabelFontSize: 9,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisTitleFontFace: "+mn-lt",
    valGridLine: { color: "DDE5E7", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false, valAxisMaxVal: 120,
  });
  txt(s, "約 100 CPS で頭打ち。軸を変えると壁が見える", { x: 5.6, y: 4.7, w: 3.9, h: 0.4, fontSize: 11, bold: true, color: C.accent2 });
  s.addNotes("リポジトリの docs/automated-verification-patterns.md と unusual-verifications-gnmi-cps-automap.md にまとめた試み。人が思いつかない組み合わせを AI に出させると、実バグが見つかりました。");

  // 11 Break to find
  s = content(SEC.ten, "転", "ひねり②　壊してもタダ。だから壊しにいく");
  [["warn", C.accent2, "表示がおかしい", "BGP の相手の router ID と show ip bgp の Next Hop が、Catalyst 自身の 10.9.9.1 と出る"],
   ["warn", C.accent2, "再起動で設定が消える", "router rip / router bgp が戻らない。前に AI が見つけた「保存し忘れ」と同じ型の穴がまた出た"],
   ["tip", C.accent1, "試すときのコツ", "OSPF は古い注入プロセスが居座ると ExStart で止まる。BGP は keep-alive を付けないと経路がすぐ消える"]].forEach(([k, col, h, b], i) => {
    const x = 0.5 + i * 3.08;
    card(s, x, 1.25, 2.85, 2.7, C.background2, h + " card");
    circleIcon(s, k, x + 0.2, 1.45, 0.6, col);
    txt(s, h, { x: x + 0.2, y: 2.15, w: 2.45, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.2, y: 2.6, w: 2.45, h: 1.25, fontSize: 11.5 });
  });
  txt(s, "実機ではためらう「経路を流す・相手を落とす」を何度でも。上の 2 つは修正 PR を作成中", { x: 0.5, y: 4.2, w: 9.0, h: 0.55, fontSize: 13, bold: true, color: C.accent2, valign: "middle" });
  s.addNotes("ルートインジェクターで実際に経路を入れたからこそ見つかった問題。修正はニルバーナ対応のタスクで進めています。");

  // 12 Real device answer check
  s = content(SEC.ten, "転", "ひねり③　ニセモノを実機で答え合わせする");
  s.addImage({ path: IMG + "nirvana-real-3650-valhalla-both-links.jpg", x: 0.5, y: 1.25, w: 4.7, h: 2.83, altText: "実機 WS-C3650 を監視したサイバービューの画面", objectName: "real 3650 screen" });
  txt(s, "実機 WS-C3650 を gNMI と SNMP で監視したサイバービュー（2026-11-25）", { x: 0.5, y: 4.15, w: 4.7, h: 0.5, fontSize: 10, color: C.accent5 });
  [["2026-09-03", "実機 3650 と出力を突き合わせ", "show の書式の食い違い 27 件 → 9 件"],
   ["2026-09-04〜06", "実機 Si-R G110B と比較", "設定表示を実機に合わせ、実機と RIP で経路を交換"],
   ["2026-11-21", "実機 3650 で gNMI 監視", "16.12 の癖に対処し、流量と正常表示まで確認"],
   ["次のページ", "ルートインジェクターを実機へ", "サンドボックスで作った道具が実環境でも動いた"]].forEach(([d, h, b], i) => {
    const y = 1.25 + i * 0.95;
    txt(s, d, { x: 5.5, y, w: 4.0, h: 0.28, fontSize: 10.5, bold: true, color: C.accent2 });
    txt(s, h, { x: 5.5, y: y + 0.27, w: 4.0, h: 0.3, fontSize: 12.5, bold: true, color: C.text2 });
    txt(s, b, { x: 5.5, y: y + 0.56, w: 4.0, h: 0.38, fontSize: 10.5 });
  });
  s.addNotes("エミュレーターの結果は実機の保証ではないので、実機で答え合わせをしてきました。実機の確認はユーザーの PC と機器で手で行ったもので、サンドボックスからは実機に届きません。");

  // config-driven ports
  s = content(SEC.ten, "転", "ひねり④　ポート数はコンフィグが決める");
  [["vm", C.accent5, C.background2, C.text2, C.text1, "実機", "ポート数は筐体で決まる。足りなければ機器を足す。スタックなら台数分の箱が要る"],
   ["code", C.accent1, C.text2, C.background1, C.background1, "このラボ", "渡されたコンフィグに書かれたポートを、AI がその場で作る。台数もスタックも、本番のコンフィグに合わせて伸び縮みする"]].forEach(([ik, icf, bg, hc, bc, h, b], i) => {
    const y = 1.2 + i * 1.5;
    card(s, 0.5, y, 4.3, 1.38, bg, h);
    circleIcon(s, ik, 0.7, y + 0.2, 0.5, icf);
    txt(s, h, { x: 1.35, y: y + 0.2, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: hc, valign: "middle" });
    txt(s, b, { x: 0.7, y: y + 0.7, w: 3.95, h: 0.62, fontSize: 11, color: bc });
  });
  txt(s, [
    { text: "25 → 29", options: { fontSize: 40, bold: true, color: C.accent1, breakLine: true } },
    { text: "Catalyst の初期 25 ポートに、コンフィグで 4 つ増えた（2026-12-12）", options: { fontSize: 11, color: C.accent5 } },
  ], { x: 5.2, y: 1.2, w: 4.3, h: 1.15 });
  card(s, 5.2, 2.35, 4.3, 1.5, C.text1, "cli");
  txt(s, ["interface GigabitEthernet1/0/48", "interface GigabitEthernet3/0/12   ← スタック 3 台目", "interface TenGigabitEthernet1/1/8", "interface Loopback100", "", "C9K2# ping 10.3.12.1", "!!!!!   Success rate is 100 percent (5/5)"].join("\n"),
      { x: 5.34, y: 2.42, w: 4.05, h: 1.38, fontFace: "メイリオ", fontSize: 9, color: C.accent6 });
  card(s, 5.2, 4.0, 4.3, 0.9, C.background2, "limit card");
  circleIcon(s, "warn", 5.36, 4.19, 0.52, C.accent2);
  txt(s, [
    { text: "容量の上限（コンフィグ 1 つにつき）", options: { bold: true, color: C.text2, fontSize: 12, breakLine: true } },
    { text: "512KB・1 万行まで", options: { bold: true, color: C.accent2, fontSize: 16 } },
  ], { x: 6.02, y: 4.05, w: 3.4, h: 0.8, valign: "middle" });
  txt(s, "取り込んだポートは shutdown を書いていなくても administratively down と出る（ping は通る）。表示のずれとして記録", { x: 0.5, y: 4.2, w: 4.3, h: 0.7, fontSize: 10.5, color: C.accent5 });
  s.addNotes("2026-12-12 にサンドボックスで確認。/api/device/{id}/import に running-config を渡すと、書かれたインタフェースが作られる。Gi3/0/12 を別の Catalyst とつなぎ、ping 5/5。上限は engine/config_importer.py の 512KB・10,000 行。");

  // route injector out to the real world
  s = content(SEC.ten, "転", "ひねり⑤　仮想で作った道具を、実機へ持ち出す");
  [["robot", C.accent4, "サンドボックスで作る", "ルートインジェクターをエミュレーター相手に作り、RIP・BGP・OSPF の経路を入れて試す"],
   ["box", C.accent1, "取り出す", "同じ道具を Windows の画面つきツールとして手元の PC へ"],
   ["plug", C.accent3, "実環境でも動いた", "手元の PC から実機に向けて動かし、本物のパケットで動いた"]].forEach(([k, col, h, b], i) => {
    const x = 0.5 + i * 3.08;
    card(s, x, 1.2, 2.85, 2.2, C.background2, h);
    circleIcon(s, k, x + 0.2, 1.38, 0.6, col);
    txt(s, h, { x: x + 0.2, y: 2.05, w: 2.5, h: 0.4, fontSize: 14, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.2, y: 2.45, w: 2.5, h: 0.9, fontSize: 11, color: C.text1 });
    if (i < 2) txt(s, "▶", { x: x + 2.85, y: 2.05, w: 0.23, h: 0.4, fontSize: 12, color: C.accent5, align: "center", margin: 0 });
  });
  card(s, 0.5, 3.6, 9.0, 1.35, C.text2, "record card");
  circleIcon(s, "check", 0.7, 3.98, 0.58, C.accent2);
  txt(s, [
    { text: "記録に残っている実機での使用", options: { bold: true, color: C.accent6, breakLine: true } },
    { text: "2026-09-05〜06、実機の富士通 Si-R G110B に、この道具のトラフィック生成で UDP を送り、Si-R の受信フレーム数が送った数と一致した。実機 Catalyst へ RIP 経路を入れる手順書もある", options: { color: C.background1 } },
  ], { x: 1.5, y: 3.65, w: 7.85, h: 1.25, fontSize: 11.5, valign: "middle", paraSpaceAfter: 3 });
  s.addNotes("仮想環境で作ったルートインジェクターを取り出して実環境で使い、動いたことは利用者の確認による。記録は docs/sir-g110b-real-device-comparison.md（2026-09-05〜06 のラボ試験 2）と、手順書 docs/route_injector_catalyst_rip.md。サンドボックスからは実機に届かないので、実機での操作は手元の PC から人が行った。");

  // 13 Bloopers
  s = content(SEC.ten, "転", "おまけ：AI もつまずいた NG 集");
  [["dizzy", "OSPF が ExStart で固まる", "前回の注入役が裏で生きていた。毎回止めて、新しい IP で"],
   ["dizzy", "BGP の経路が一瞬で消える", "keep-alive 0 秒で、広告した直後に自分で切っていた"],
   ["dizzy", "3650 に購読を打ち切られる", "値 1 つだけの購読は 16.12 が嫌う。/state をまとめて購読"],
   ["dizzy", "グラフが空っぽ", "装置の時計がずれていて、Prometheus が値を捨てていた"],
   ["dizzy", "ブラウザが入らない", "サンドボックスでは拒否。GitHub Actions に撮影を頼んだ"],
   ["dizzy", "起動に 10 秒", "毎回 pip install していた。印を付けて 0.8 秒に"]].forEach(([k, h, b], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.5 + col * 3.08, y = 1.25 + row * 1.9;
    card(s, x, y, 2.85, 1.7, C.background2, h);
    circleIcon(s, k, x + 0.15, y + 0.15, 0.5, C.accent2);
    txt(s, h, { x: x + 0.75, y: y + 0.15, w: 1.95, h: 0.55, fontSize: 12.5, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: x + 0.15, y: y + 0.8, w: 2.55, h: 0.82, fontSize: 11 });
  });
  s.addNotes("失敗もすべて記録に残し、次の検証の手順に反映しています。");

  // ================= 結 =================
  pres.addSection({ title: SEC.ketsu });
  // performance numbers
  s = content(SEC.ketsu, "結", "サンドボックスでの速さと限界を数字で");
  { let x = 0.5;
    [["CPU", "Xeon 2.1GHz × 4", 2.2], ["メモリ", "16GB", 1.35], ["GPU", "なし", 1.05], ["ディスク", "空き約 60GB", 1.95], ["OS", "Ubuntu 24.04", 2.13]].forEach(([k, v, w]) => {
      card(s, x, 1.12, w, 0.46, C.text2, "spec " + k);
      txt(s, [{ text: k + "  ", options: { color: C.accent6, bold: true } }, { text: v, options: { color: C.background1 } }], { x: x + 0.1, y: 1.12, w: w - 0.12, h: 0.46, fontSize: 10.5, valign: "middle" });
      x += w + 0.08;
    });
  }
  txt(s, "2026-12-12 に作業環境の Linux から読み取った値。セッションごとに変わることがある", { x: 0.5, y: 1.62, w: 9.0, h: 0.2, fontSize: 9, color: C.accent5, valign: "middle" });
  [["26 Gbps", "VM の中の TCP 転送", "同じ VM の中の折り返し。4 GiB を 1.3 秒。外への通信は中継経由で別"],
   ["540 回/秒", "CLI を API で叩く速さ", "1 本ずつで約 540。16 本並べても約 610"],
   ["110 CPS", "SSH の新規接続", "BIG-IP の中継越しで約 110 が頭打ち（転 ①）"],
   ["512KB", "コンフィグ 1 つの上限", "行数は 1 万行まで"]].forEach(([v, h, b], i) => {
    const x = 0.5 + i * 2.3;
    card(s, x, 1.82, 2.1, 1.85, C.background2, "stat " + h);
    txt(s, v, { x: x + 0.12, y: 1.9, w: 1.9, h: 0.6, fontSize: 22, bold: true, color: i === 3 ? C.accent2 : C.accent1, valign: "middle" });
    txt(s, h, { x: x + 0.12, y: 2.52, w: 1.9, h: 0.42, fontSize: 12, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.12, y: 2.95, w: 1.9, h: 0.66, fontSize: 10.5, color: C.text1 });
  });
  card(s, 0.5, 3.82, 9.0, 1.13, C.text2, "dataplane card");
  circleIcon(s, "tip", 0.7, 4.1, 0.56, C.accent2);
  txt(s, [
    { text: "データの流れは「計算」なので、帯域は測れない", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "1500 バイトの ping を 1 万回打っても 0.01 秒で終わり、カウンタだけが増える。リンクの BW 1Gbps は設定上の値。本物のパケットが流れるのは OSPF・BGP・RIP・SNMP・gNMI などの制御側", options: { color: C.background2 } },
  ], { x: 1.45, y: 3.86, w: 7.9, h: 1.05, fontSize: 11, valign: "middle", paraSpaceAfter: 2 });
  s.addNotes("2026-12-12 に測定。サンドボックスは Intel Xeon 2.1GHz 4 vCPU（KVM）・メモリ 16GB・GPU なし（/dev/nvidia も nvidia-smi も無し）・ディスク空き約 60GB・Ubuntu 24.04。TCP は Python のソケットで 127.0.0.1 に 4 GiB 送った値（外のインターネットは中継経由で制限あり、測っていない）。CLI は /api/cli に show ip interface brief を 300 回・800 回（16 並列）。CPS は以前の BIG-IP 検証の値。");

  s = content(SEC.ketsu, "結", "役割分担と、まだの制約");
  [["robot", C.accent4, "AI がやること", ["環境の起動と設定投入", "経路の注入と show の読み取り", "原因の調査と修正・テスト", "PR 作成と CI の確認"]],
   ["user", C.accent5, "あなたが決めること", ["何を確かめるか", "PR を作るか・マージするか", "パッケージを入れてよいか", "実機や本番に広げるか"]],
   ["warn", C.accent2, "まだの制約", ["サンドボックスから実機には届かない", "画面の確認は Actions 頼み", "結果はエミュレーター上の話", "再起動で設定が消える等の再現度"]]].forEach(([k, col, h, items], i) => {
    const x = 0.5 + i * 3.08;
    circleIcon(s, k, x, 1.25, 0.55, col);
    txt(s, h, { x: x + 0.7, y: 1.25, w: 2.2, h: 0.55, fontSize: 15, bold: true, color: C.text2, valign: "middle" });
    txt(s, items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1 } })), { x, y: 2.0, w: 2.85, h: 2.15, fontSize: 12.5, paraSpaceAfter: 8 });
  });
  card(s, 0.5, 4.3, 9.0, 0.65, C.text2, "punchline");
  txt(s, "AI は手が速い。人は判断が速い。いいとこ取りでいく", { x: 0.75, y: 4.3, w: 8.5, h: 0.65, fontSize: 14, bold: true, color: C.accent6, valign: "middle" });
  s.addNotes("手を動かすのは AI、判断は人。実機での確認は別の段階として人が行います。");

  s = content(SEC.ketsu, "結", "次の一手");
  [["見つかった 2 点を直す", "BGP の表示と、再起動で設定が消える件。マージしたら同じ手順で確かめ直す"],
   ["経路注入をシナリオにして CI で毎回回す", "RIP / BGP / OSPF の注入と確認を自動テストにし、変更のたびに確かめる"],
   ["実機の経路・ネイバーを取り込む", "SNMP で実機の経路表と OSPF ネイバーを読む設計案（real-device-ingest.md）を形にする"],
   ["機種混在を自動試験にする", "今回手で確かめた Si-R・Catalyst・APRESIA の構成を、試験スクリプトに足して毎回回す"]].forEach(([h, b], i) => {
    const y = 1.25 + i * 0.93;
    s.addShape(pres.shapes.OVAL, { x: 0.5, y: y + 0.05, w: 0.55, h: 0.55, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: "next number" });
    txt(s, String(i + 1), { x: 0.5, y: y + 0.05, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, h, { x: 1.3, y, w: 8.2, h: 0.36, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: 1.3, y: y + 0.37, w: 8.2, h: 0.42, fontSize: 12 });
  });
  s.addNotes("まずは修正 PR の仕上げ。そのあと、今回手で回した注入の確認を CI に載せると、変更のたびに経路の動きを確かめられます。");

  s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.ketsu });
  s.addText("指示する → 確かめる → 直す", { placeholder: "title" });
  s.addText("この流れを、サンドボックスの中で AI が回す。\n経路を足して壊してもタダ。最後の判断と実機は、人の出番。", { placeholder: "body" });
  ["起", "承", "転", "結"].forEach((k, i) => {
    s.addShape(pres.shapes.OVAL, { x: 0.6 + i * 0.62, y: 4.35, w: 0.48, h: 0.48, fill: { color: BADGE[k] === C.text2 ? C.accent5 : BADGE[k] }, line: { color: C.background1, width: 1 }, objectName: "chapter dot" });
    s.addText(k, { x: 0.6 + i * 0.62, y: 4.35, w: 0.48, h: 0.48, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  });
  s.addNotes("まとめ：AI に指示して構成とルーティングを確かめ、ルートインジェクターで経路を足して反応を見る。結果と修正は PR で受け取り、判断と実機での確認は人が行う。");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("done");
})();
