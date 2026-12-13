const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require("/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js");

const THEME = {
  name: "Router Hosted Monitoring",
  headFontFace: "メイリオ",
  bodyFontFace: "メイリオ",
  colors: {
    dk1: "1A1F2B", lt1: "FFFFFF", dk2: "12304A", lt2: "EDF3F6",
    accent1: "D64545", accent2: "E39B2D", accent3: "1F8A7E",
    accent4: "2F6690", accent5: "6B7A8F", accent6: "9FD3EA",
    hlink: "1F8A7E", folHlink: "6B7A8F",
  },
};
const HEX = THEME.colors;
const OUT = process.argv[2] || "c1111x-zabbix-apphosting.pptx";
const MONO = "Courier New";
const FOOT = "ルーターの中で監視を動かす";

async function icon(name, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "ルーターの中で監視を動かす";
  pres.author = "Claude Code";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "DARK_TITLE",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.1, w: 6.6, h: 1.6, fontSize: 34, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.9, w: 6.6, h: 1.0, fontSize: 16, color: C.accent6, valign: "top", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.28, w: 8.3, h: 0.7, fontSize: 22, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: FOOT, options: { x: 0.5, y: 5.25, w: 5, h: 0.25, fontSize: 9, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 9.0, y: 5.25, w: 0.5, h: 0.25, fontSize: 9, color: C.accent5, align: "right" },
  });

  const W = HEX.lt1;
  const ic = {};
  for (const [k, n, c] of [
    ["net", "FaNetworkWired", HEX.accent6], ["server", "FaServer", W], ["eye", "FaEye", W], ["box", "FaCube", W],
    ["route", "FaRoute", W], ["memory", "FaMemory", W], ["flask", "FaFlask", W], ["check", "FaCheck", W],
    ["question", "FaQuestion", W], ["tools", "FaTools", W], ["heart", "FaHeartbeat", W], ["chart", "FaChartLine", W],
    ["microchip", "FaMicrochip", W], ["terminal", "FaTerminal", W], ["warn", "FaExclamationTriangle", W],
  ]) ic[k] = await icon(n, c);

  const circleIcon = (s, key, x, y, d, fill) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: "icon circle" });
    const p = d * 0.24;
    s.addImage({ data: ic[key], x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, objectName: "icon" });
  };
  const num = (s, n, x, y, d, fill, fs) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: "number circle" });
    s.addText(String(n), { x, y, w: d, h: d, fontSize: fs || Math.round(d * 30), bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  };
  const card = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08, objectName: name });
  const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, valign: "top", color: C.text1 }, o));
  const content = (sec, title) => {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
    s.addText(title, { placeholder: "title" });
    return s;
  };
  const TAG = { "確認済み": C.accent3, "推定": C.accent2, "未検証": C.accent1, "未確認": C.accent1, "推測": C.accent2 };
  const tag = (s, label, x, y, w = 0.85, h = 0.3) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: TAG[label] }, line: { color: TAG[label] }, rectRadius: 0.06, objectName: "status " + label });
    txt(s, label, { x, y, w, h, fontSize: 10, bold: true, color: C.background1, align: "center", valign: "middle" });
  };
  const arrow = (s, x, y, w, color, left, name) => s.addShape(pres.shapes.LINE, {
    x, y, w, h: 0, line: Object.assign({ color, width: 2.25 }, left ? { beginArrowType: "triangle" } : { endArrowType: "triangle" }), objectName: name,
  });
  const th = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, fontSize: 11, valign: "middle" } });
  const td = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 10.5, color: C.text1, fill: { color: C.background1 }, valign: "middle" }, o) });
  const tdz = (t, o = {}) => td(t, Object.assign({ fill: { color: C.background2 } }, o));
  const SEC = { bg: "背景：なぜルーターの中か", how: "作り方", test: "サンドボックスでの検証", end: "まとめ" };

  // ===== 1 Title =====
  pres.addSection({ title: SEC.bg });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.bg });
  s.addText("ルーターの中で\n監視を動かす", { placeholder: "title" });
  s.addText("C1111X のアプリホスティングに Zabbix エージェントを載せる", { placeholder: "body" });
  s.addImage({ data: ic.net, x: 7.55, y: 1.45, w: 1.9, h: 1.9, objectName: "network icon" });
  txt(s, "ニルヴァーナ（自作エミュレーター）でのサンドボックス検証から　2026年12月", { x: 0.6, y: 4.5, w: 8, h: 0.35, fontSize: 12, color: C.background2, valign: "middle" });
  s.addNotes("拠点ルーターの Cisco C1111X には、ルーターの中でコンテナを動かすアプリホスティングという機能があります。今日は、そこに Zabbix のエージェントを載せて、ルーターの中から監視を動かす話をします。材料は、自作のネットワークエミュレーター、ニルヴァーナを使ったサンドボックスでの検証と、そこから作った実機用のパッケージと手順書です。最初にお断りすると、実機へのビルドと導入はまだ試していません。");

  // ===== 2 Key messages =====
  s = content(SEC.bg, "今日お伝えしたいこと");
  const km = [
    ["route", C.accent4, "ルーターの中に見張り役を置ける", "C1111X の「X」はアプリホスティング対応の 8GB モデル。IOx のコンテナでエージェントを動かす"],
    ["flask", C.accent3, "通信の流れはサンドボックスで確認済み", "パッシブ・アクティブの両方で状態を読めた。止めると切れ、起動すると戻ることも確かめた"],
    ["warn", C.accent1, "実機への導入はこれから", "パッケージと手順書は用意した。ビルド・梱包・IOx への導入はまだ試していない"],
  ];
  km.forEach(([k, col, h, b], i) => {
    const x = 0.5 + i * 3.08;
    card(s, x, 1.25, 2.84, 3.55, C.background2, "message card " + (i + 1));
    circleIcon(s, k, x + 0.25, 1.48, 0.7, col);
    txt(s, h, { x: x + 0.25, y: 2.35, w: 2.4, h: 0.8, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.25, y: 3.2, w: 2.4, h: 1.5, fontSize: 12.5, color: C.text1 });
  });
  s.addNotes("結論を先に3つ。1つ目、C1111X の X はアプリホスティングに対応した 8GB のモデルで、IOx のコンテナとして Zabbix エージェントを動かせます。2つ目、サンドボックスでは、サーバーから聞きに行くパッシブ、エージェントから送るアクティブの両方で状態を読めました。アプリを止めると切れ、起動すると戻ることも確かめています。3つ目、実機用のパッケージと手順書は用意しましたが、実機でのビルドと導入はこれからです。");

  // ===== 3 Why =====
  s = content(SEC.bg, "なぜルーターの中に置くのか");
  const why = [
    ["eye", "拠点の中から見た疎通を確かめられる", "ルーターの中から ping・ポート・Web の応答を見る置き場所になる"],
    ["memory", "8GB モデルならアプリを載せる余地がある", "「X」は 8GB DRAM・アプリホスティング対応（Cisco 1000 Series ISR データシート）"],
    ["server", "拠点に監視用の機器を足さずに済む", "小さな拠点でも、ルーター1台の中にエージェントを置ける（推測）"],
  ];
  why.forEach(([k, h, b], i) => {
    const y = 1.2 + i * 1.2;
    circleIcon(s, k, 0.5, y + 0.05, 0.62, C.accent4);
    txt(s, h, { x: 1.32, y, w: 4.75, h: 0.38, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: 1.32, y: y + 0.42, w: 4.75, h: 0.6, fontSize: 12, color: C.text1 });
  });
  card(s, 6.45, 1.2, 3.05, 3.6, C.text2, "role split card");
  txt(s, "役割を分ける", { x: 6.68, y: 1.35, w: 2.6, h: 0.4, fontSize: 14, bold: true, color: C.accent6, valign: "middle" });
  txt(s, [
    { text: "SNMP（Cisco IOS テンプレート）", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "ルーター本体の CPU・インターフェース・温度。これまでどおり", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "Zabbix エージェント（ルーターの中）", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "ルーターの中から見た疎通確認", options: { color: C.background2 } },
  ], { x: 6.68, y: 1.85, w: 2.62, h: 2.0, fontSize: 12 });
  txt(s, "コンテナから見える CPU・メモリは割り当て分で、ルーター本体の値ではない（推定）", { x: 6.68, y: 3.85, w: 2.62, h: 0.8, fontSize: 10.5, color: C.accent2 });
  s.addNotes("なぜルーターの中に置くのか。一番の使いどころは、拠点の中から見た疎通確認です。ルーターの中から ping やポート、Web の応答を見る置き場所になります。C1111X の X は 8GB DRAM でアプリホスティングに対応したモデルなので、載せる余地があります。拠点に監視用の機器を足さずに済むのも利点だと考えていますが、ここは私の推測です。右側の役割分担が大事で、ルーター本体の CPU やインターフェース、温度は、これまでどおり SNMP で取ります。コンテナの中から見える CPU やメモリは、コンテナに割り当てた分で、ルーター本体の値ではないと考えています。これも実機では未確認です。");

  // ===== 4 Architecture =====
  pres.addSection({ title: SEC.how });
  s = content(SEC.how, "全体の形：エージェントだけをルーターに載せる");
  card(s, 0.5, 1.45, 2.15, 1.7, C.text2, "zabbix server");
  circleIcon(s, "chart", 0.7, 1.62, 0.5, C.accent3);
  txt(s, "Zabbix サーバー", { x: 1.27, y: 1.62, w: 1.36, h: 0.5, fontSize: 11.5, bold: true, color: C.background1, valign: "middle" });
  txt(s, "10.0.0.10（例）\nルーターの外の\n社内サーバーや VM", { x: 0.7, y: 2.22, w: 1.85, h: 0.85, fontSize: 11, color: C.background2 });
  // arrows
  txt(s, "アクティブ 10051/tcp\nエージェント → サーバー", { x: 2.72, y: 1.3, w: 1.9, h: 0.48, fontSize: 10, bold: true, color: C.accent3, align: "center" });
  arrow(s, 2.72, 1.9, 2.0, HEX.accent3, true, "active arrow");
  arrow(s, 2.72, 2.35, 2.0, HEX.accent5, false, "passive arrow");
  txt(s, "パッシブ 10050/tcp\nサーバー → エージェント\n（使う場合のみ）", { x: 2.72, y: 2.47, w: 1.9, h: 0.7, fontSize: 10, color: C.accent5, align: "center" });
  // router box
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.75, y: 1.15, w: 4.75, h: 2.95, fill: { color: C.background2 }, line: { color: C.accent4, width: 1 }, rectRadius: 0.08, objectName: "c1111x box" });
  txt(s, "C1111X（IOS-XE）", { x: 4.92, y: 1.2, w: 3, h: 0.3, fontSize: 11, bold: true, color: C.accent4, valign: "middle" });
  card(s, 4.92, 1.6, 1.85, 0.95, C.accent4, "wan interface");
  txt(s, "Gi0/0/0（WAN）\nip nat outside", { x: 5.04, y: 1.6, w: 1.65, h: 0.95, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  card(s, 4.92, 2.95, 1.85, 0.95, C.accent4, "virtual port group");
  txt(s, "VirtualPortGroup0\n192.168.35.1\nip nat inside", { x: 5.04, y: 2.95, w: 1.65, h: 0.95, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: 5.85, y: 2.55, w: 0, h: 0.4, line: { color: HEX.accent5, width: 1.5, dashType: "dash" }, objectName: "nat link" });
  txt(s, "NAT", { x: 5.95, y: 2.6, w: 0.6, h: 0.3, fontSize: 10, bold: true, color: C.accent5, valign: "middle" });
  arrow(s, 6.77, 3.42, 0.33, HEX.accent5, false, "vpg to app");
  card(s, 7.1, 1.6, 2.22, 2.3, C.accent3, "iox app");
  circleIcon(s, "box", 7.28, 1.75, 0.5, C.text2);
  txt(s, "IOx Docker アプリ\nzbxagent", { x: 7.85, y: 1.72, w: 1.42, h: 0.6, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  txt(s, [
    { text: "eth0 192.168.35.2", options: { breakLine: true } },
    { text: "zabbix_agent2", options: { bold: true } },
  ], { x: 7.28, y: 2.5, w: 1.95, h: 0.7, fontSize: 11.5, color: C.background1 });
  txt(s, "ルーターに載せるのはエージェントだけ", { x: 7.28, y: 3.25, w: 1.95, h: 0.55, fontSize: 10, color: C.background2 });
  card(s, 0.5, 4.3, 9.0, 0.7, C.text2, "nat note");
  txt(s, "NAT の内側にいるので、エージェントから送るアクティブチェックを基本にする。パッシブを使うなら 10050 を静的 NAT するか、192.168.35.0/24 をサーバーまでルーティングする", { x: 0.7, y: 4.3, w: 8.6, h: 0.7, fontSize: 11.5, color: C.background1, valign: "middle" });
  s.addNotes("全体の形です。Zabbix サーバーはルーターの外、社内のサーバーや VM に置き、ルーターの上にはエージェントだけを載せます。ルーターの中では VirtualPortGroup0 を 192.168.35.1 にして NAT の内側、WAN 側の Gi0/0/0 を外側にし、コンテナは 192.168.35.2 で動きます。NAT の内側にいるので、エージェントからサーバーへ送るアクティブチェックを基本にすると楽です。サーバーから聞きに行くパッシブを使う場合は、10050 番を静的 NAT するか、ルーティングで届けます。アドレスはすべて例です。");

  // ===== 5 Pre-check =====
  s = content(SEC.how, "実機で最初に確かめること");
  const pre = [
    ["8GB モデルか", "show version", "メモリ量", "確認済み"],
    ["IOS-XE の版", "show version", "17.x 系が望ましい", "推定"],
    ["CPU の種類", "show version の Processor 行", "x86_64 か aarch64 か", "未確認"],
    ["アプリホスティングの空き", "show app-hosting resource", "CPU・メモリ・ストレージ", "確認済み"],
    ["IOx が動くか", "show iox-service", "設定後に Running になるか", "確認済み"],
  ];
  const tagFill = { "確認済み": HEX.accent3, "推定": HEX.accent2, "未確認": HEX.accent1 };
  const preRows = [[th("確認すること"), th("コマンド"), th("見るところ"), th("資料での裏付け")]];
  pre.forEach((r, i) => {
    const f = i % 2 ? td : tdz;
    preRows.push([f(r[0], { bold: true, color: C.text2 }), f(r[1], { fontFace: MONO, fontSize: 10 }), f(r[2]),
      { text: r[3], options: { fontSize: 10.5, bold: true, color: C.background1, fill: { color: tagFill[r[3]] }, align: "center", valign: "middle" } }]);
  });
  s.addTable(preRows, { x: 0.5, y: 1.15, w: 9.0, colW: [2.1, 2.9, 2.5, 1.5], rowH: 0.46, border: { type: "solid", pt: 0.5, color: "D5DCE6" }, objectName: "precheck table" });
  card(s, 0.5, 4.05, 9.0, 0.85, C.background2, "arch note");
  circleIcon(s, "microchip", 0.68, 4.19, 0.56, C.accent1);
  txt(s, "C1111X の CPU の種類は Cisco の公開文書で確かめきれなかった（ISR1100X は x86 とあるが、同じかは不明）。両方のパッケージを作れば、種類が違う方は install の時点で失敗するので、そこで判別できる", { x: 1.42, y: 4.1, w: 7.95, h: 0.75, fontSize: 11, color: C.text1, valign: "middle" });
  s.addNotes("実機で最初に確かめることです。show version で 8GB モデルかどうか、IOS-XE の版、それから CPU の種類を見ます。表の右端は、資料でどこまで裏付けが取れたかです。IOS-XE は 17.x 系が望ましいと書きましたが、これは 17.x の文書をもとに組み立てたからで、推定です。一番の不明点は CPU の種類で、C1111X について Cisco の公開文書では確かめきれませんでした。そこで x86 と ARM の両方のパッケージを作れるようにしてあり、合わない方は install の時点で失敗するので、そこで判別できます。");

  // ===== 6 Package build =====
  s = content(SEC.how, "パッケージを作る：手元の PC で4段階");
  const steps = [
    ["Dockerfile", "Alpine に zabbix-agent2 と tini を入れた小さなイメージ。中身を把握しやすいよう自作"],
    ["entrypoint.sh", "環境変数（ホスト名・サーバー）から設定ファイルを作り、前面で起動"],
    ["build.sh", "buildx で CPU の種類ごとに作り、docker save で rootfs.tar に"],
    ["ioxclient", "package.yaml と合わせて package.tar に包む"],
  ];
  steps.forEach(([h, b], i) => {
    const x = 0.5 + i * 2.31;
    card(s, x, 1.2, 2.1, 2.35, C.background2, "build step " + (i + 1));
    num(s, i + 1, x + 0.18, 1.38, 0.48, C.accent4, 15);
    txt(s, h, { x: x + 0.18, y: 1.98, w: 1.8, h: 0.38, fontSize: 13, bold: true, color: C.text2, valign: "middle", fontFace: MONO });
    txt(s, b, { x: x + 0.18, y: 2.4, w: 1.8, h: 1.1, fontSize: 11, color: C.text1 });
    if (i < 3) arrow(s, x + 2.11, 2.37, 0.19, HEX.accent5, false, "build arrow " + (i + 1));
  });
  card(s, 0.5, 3.75, 4.4, 1.15, C.text2, "needs card");
  txt(s, [
    { text: "必要なもの", options: { bold: true, color: C.accent6, breakLine: true } },
    { text: "Docker（buildx）と ioxclient（Cisco DevNet から入手）", options: { color: C.background1, breakLine: true } },
    { text: "./build.sh x86_64 / ./build.sh aarch64", options: { color: C.background1, fontFace: MONO } },
  ], { x: 0.7, y: 3.85, w: 4.05, h: 0.95, fontSize: 11 });
  card(s, 5.1, 3.75, 4.4, 1.15, C.background2, "estimate card");
  tag(s, "推定", 5.28, 3.88);
  txt(s, "割り当ては cpu 500・memory 128MB・disk 64MB と小さめの見積もり。docker save の tar を直接入れる方法は C1111X で未確認なので、ioxclient で包む方を基本にする", { x: 6.25, y: 3.82, w: 3.1, h: 1.02, fontSize: 10.5, color: C.text1, valign: "middle" });
  s.addNotes("パッケージは手元の PC で作ります。Dockerfile は Alpine に zabbix-agent2 と tini を入れただけの小さなイメージで、公式イメージより中身を把握しやすいので自作にしました。entrypoint.sh は、環境変数からホスト名とサーバーのアドレスを読んで設定ファイルを作り、前面で起動します。build.sh が CPU の種類ごとに buildx でビルドして docker save し、最後に ioxclient で package.tar に包みます。package.yaml の書き方は Cisco の IOx パッケージの手順の例に合わせました。割り当てるリソースは小さめに見積もった値で、実機では見直しが要るかもしれません。");

  // ===== 7 IOS-XE config =====
  s = content(SEC.how, "IOS-XE の設定：VirtualPortGroup とアプリの定義");
  card(s, 0.5, 1.15, 5.15, 3.8, C.text1, "config code");
  const code = [
    "iox",
    "interface VirtualPortGroup0",
    " ip address 192.168.35.1 255.255.255.0",
    " ip nat inside",
    "app-hosting appid zbxagent",
    " app-vnic gateway0 virtualportgroup 0",
    "  guest-interface 0",
    "  guest-ipaddress 192.168.35.2",
    "   netmask 255.255.255.0",
    " app-default-gateway 192.168.35.1",
    "  guest-interface 0",
    " app-resource docker",
    "  run-opts 1 \"-e ZBX_HOSTNAME=... -e ...\"",
    " app-resource profile custom",
    "  cpu 500 / memory 128 / vcpu 1",
  ];
  txt(s, code.map((l, i) => ({ text: l, options: Object.assign({ color: l.includes("run-opts") ? HEX.accent2 : (l.startsWith(" ") ? HEX.lt2 : HEX.accent6) }, i < code.length - 1 ? { breakLine: true } : {}) })),
    { x: 0.72, y: 1.28, w: 4.8, h: 3.55, fontSize: 10.5, fontFace: MONO, lineSpacingMultiple: 0.98 });
  const notes7 = [
    ["確認済み", "iox・VirtualPortGroup・app-vnic gateway0・リソースの書き方は、Cisco DevNet の IR1101 の手順と同じ構文"],
    ["推定", "ISR 1000 系も同じ VirtualPortGroup 方式。表の最後の行は実機では cpu・memory・vcpu の3行に分けて書く"],
    ["推定", "run-opts の -e で環境変数を渡せるかは C1111X で未確認。効かなければ Dockerfile の ENV に書いて作り直す"],
  ];
  notes7.forEach(([t, b], i) => {
    const y = 1.2 + i * 1.25;
    tag(s, t, 5.9, y);
    txt(s, b, { x: 5.9, y: y + 0.38, w: 3.6, h: 0.8, fontSize: 11, color: C.text1 });
  });
  s.addNotes("IOS-XE の設定です。iox を有効にし、VirtualPortGroup0 をアプリ用の内側のネットワークにして、app-hosting でアプリのアドレス、デフォルトゲートウェイ、リソースを定義します。この書き方は Cisco DevNet の IR1101 の手順と同じ構文で、文書で確かめました。ISR 1000 系も同じ方式だと考えていますが、ここは推定です。run-opts は Catalyst 9000 の文書で確かめた構文で、1行 235 文字まで、変更したら stop、deactivate、activate、start のやり直しが必要です。C1111X で -e による環境変数の受け渡しが効くかは未確認なので、効かない場合は Dockerfile に直接書いて作り直します。スライドでは長い行を省略していて、正確な設定は手順書の ios-xe-config.txt にあります。");

  // ===== 8 Lifecycle =====
  s = content(SEC.how, "入れる・動かす：状態は3段階で進む");
  card(s, 0.5, 1.3, 1.75, 1.5, C.background2, "copy step");
  circleIcon(s, "terminal", 0.68, 1.45, 0.48, C.accent5);
  txt(s, "bootflash: に\nコピー", { x: 0.68, y: 2.0, w: 1.5, h: 0.65, fontSize: 12, bold: true, color: C.text2 });
  const states = [["DEPLOYED", C.accent5], ["ACTIVATED", C.accent4], ["RUNNING", C.accent3]];
  const fwd = ["install", "activate", "start"];
  const back = ["uninstall", "deactivate", "stop"];
  states.forEach(([st, col], i) => {
    const x = 3.0 + i * 2.25;
    card(s, x, 1.65, 1.5, 0.8, col, "state " + st);
    txt(s, st, { x, y: 1.65, w: 1.5, h: 0.8, fontSize: 13.5, bold: true, color: C.background1, align: "center", valign: "middle" });
  });
  fwd.forEach((c, i) => {
    const x0 = i === 0 ? 2.25 : 3.0 + (i - 1) * 2.25 + 1.5;
    const x1 = 3.0 + i * 2.25;
    arrow(s, x0, 1.85, x1 - x0, HEX.accent3, false, "forward " + c);
    txt(s, c, { x: x0 - 0.1, y: 1.3, w: x1 - x0 + 0.2, h: 0.4, fontSize: 10.5, bold: true, color: C.accent3, align: "center", valign: "bottom", fontFace: MONO });
    arrow(s, x0, 2.25, x1 - x0, HEX.accent5, true, "back " + back[i]);
    txt(s, back[i], { x: x0 - 0.15, y: 2.5, w: x1 - x0 + 0.3, h: 0.4, fontSize: 10.5, color: C.accent5, align: "center", valign: "top", fontFace: MONO });
  });
  card(s, 0.5, 3.15, 5.55, 1.75, C.text1, "commands code");
  const cmds = [
    "copy scp://user@<PC>/package.tar \\",
    "     bootflash:zbxagent.tar",
    "app-hosting install appid zbxagent \\",
    "     package bootflash:zbxagent.tar",
    "app-hosting activate appid zbxagent",
    "app-hosting start appid zbxagent",
  ];
  txt(s, cmds.map((l, i) => ({ text: l, options: i < cmds.length - 1 ? { breakLine: true } : {} })), { x: 0.7, y: 3.3, w: 5.25, h: 1.5, fontSize: 12, fontFace: MONO, color: C.background2, valign: "middle" });
  card(s, 6.3, 3.15, 3.2, 1.75, C.background2, "verify card");
  tag(s, "確認済み", 6.48, 3.3);
  txt(s, [
    { text: "show app-hosting list", options: { fontFace: MONO, bold: true, color: C.text2, breakLine: true } },
    { text: "で RUNNING になっていれば起動完了。止めるときは逆の順に stop → deactivate → uninstall", options: { color: C.text1 } },
  ], { x: 6.48, y: 3.72, w: 2.88, h: 1.1, fontSize: 11 });
  s.addNotes("入れて動かす流れです。作った package.tar を scp で bootflash にコピーし、install、activate、start の順に進めます。状態は DEPLOYED、ACTIVATED、RUNNING と進み、show app-hosting list で RUNNING になれば起動完了です。止めるときは逆の順で、stop、deactivate、uninstall です。この状態の進み方は Cisco の文書で確かめています。");

  // ===== 9 Sandbox method =====
  pres.addSection({ title: SEC.test });
  s = content(SEC.test, "サンドボックスでの確かめ方");
  const sb = [
    ["route", C.accent4, "ルーター役：ニルヴァーナ", "自作エミュレーターに C1111X 形式の app-hosting 設定を追加し、IOS-XE 側の流れを再現（PR #72、2026-12-12 にマージ）"],
    ["heart", C.accent3, "エージェント：本物の Zabbix 7.0.6", "ソースから作った C 版の zabbix_agentd を 192.168.35.2 で動かし、app-hosting の start・stop と連動させた"],
    ["chart", C.accent2, "サーバー役：zabbix_get と小さな受け口", "パッシブは zabbix_get で聞き、アクティブは 10051 で項目一覧を渡して値を受け取る"],
  ];
  sb.forEach(([k, col, h, b], i) => {
    const y = 1.2 + i * 1.22;
    circleIcon(s, k, 0.5, y + 0.05, 0.62, col);
    txt(s, h, { x: 1.32, y, w: 4.85, h: 0.38, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: 1.32, y: y + 0.42, w: 4.85, h: 0.72, fontSize: 11.5, color: C.text1 });
  });
  card(s, 6.5, 1.2, 3.0, 3.65, C.text2, "substitutes card");
  txt(s, "実機の代わりにしたもの", { x: 6.7, y: 1.33, w: 2.65, h: 0.4, fontSize: 13, bold: true, color: C.accent6, valign: "middle" });
  const subs = [["IOS-XE と IOx", "ニルヴァーナ"], ["IOx のコンテナ", "本物のエージェント"], ["Zabbix サーバー", "zabbix_get と受け口"]];
  subs.forEach(([a, b], i) => {
    const y = 1.85 + i * 0.75;
    txt(s, a, { x: 6.7, y, w: 2.65, h: 0.3, fontSize: 11, color: C.background2 });
    txt(s, "→ " + b, { x: 6.7, y: y + 0.3, w: 2.65, h: 0.32, fontSize: 11.5, bold: true, color: C.background1 });
  });
  txt(s, "C 版と agent2 は実装が違うが、通信の約束事は同じ", { x: 6.7, y: 4.15, w: 2.65, h: 0.6, fontSize: 10, color: C.accent2 });
  s.addNotes("サンドボックスでの確かめ方です。サンドボックスには Docker も実機の IOx も無いので、3つの役を置き換えました。ルーター役は自作エミュレーターのニルヴァーナで、C1111X 形式の app-hosting 設定を受け付けるように手を入れ、12月12日にマージしています。コンテナの代わりには、GitHub のソースから作った本物の Zabbix エージェント 7.0.6 を、アプリのアドレス 192.168.35.2 で動かし、エミュレーター上の start と stop に連動させました。これは C 版の zabbix_agentd で、実機用に入れる agent2 とは実装が違いますが、サーバーとの通信の約束事は同じです。サーバー役は、パッシブは zabbix_get、アクティブは 10051 番で待つ小さな受け口で代用しました。");

  // ===== 10 Results =====
  s = content(SEC.test, "結果：読めた・拒んだ・止めると切れた");
  const res = [
    ["パッシブで状態を読む", "agent.ping / agent.version / agent.hostname", "1 / 7.0.6 / C1111X-zbxagent"],
    ["稼働時間・負荷・メモリ", "system.uptime ほか", "値が返る（サンドボックス自身の値）"],
    ["許可していない送信元", "127.0.0.1 から agent.ping", "空応答で拒否（期待どおり）"],
    ["アクティブで送る", "名乗って項目一覧を取得", "5秒ごとに値を送信、12件受信"],
    ["アプリを止める", "app-hosting stop → agent.ping", "cannot connect（期待どおり）"],
    ["もう一度起動", "app-hosting start → agent.ping", "1 に戻った"],
  ];
  const resRows = [[th("確かめたこと"), th("やったこと"), th("結果"), th("")]];
  res.forEach((r, i) => {
    const f = i % 2 ? td : tdz;
    resRows.push([f(r[0], { bold: true, color: C.text2 }), f(r[1], { fontSize: 10 }), f(r[2]),
      { text: "OK", options: { fontSize: 10.5, bold: true, color: C.background1, fill: { color: HEX.accent3 }, align: "center", valign: "middle" } }]);
  });
  s.addTable(resRows, { x: 0.5, y: 1.15, w: 9.0, colW: [2.15, 3.15, 3.05, 0.65], rowH: 0.46, border: { type: "solid", pt: 0.5, color: "D5DCE6" }, objectName: "results table" });
  card(s, 0.5, 4.45, 9.0, 0.5, C.background2, "results note");
  txt(s, "取れた CPU やメモリの値はサンドボックスの機械のもので、ルーターの値ではない（2026-12-12 の検証記録より）", { x: 0.7, y: 4.45, w: 8.6, h: 0.5, fontSize: 10.5, color: C.accent5, valign: "middle" });
  s.addNotes("結果です。パッシブでは、agent.ping が 1、版が 7.0.6、ホスト名も設定どおりに返り、稼働時間や CPU 負荷、メモリも取れました。許可していない送信元から聞くと、空の応答で拒否されました。これは期待どおりの動きです。アクティブでは、エージェントが C1111X-zbxagent と名乗って項目一覧を取りに来て、5秒ごとに値を送ってきました。最後に、app-hosting stop で止めると接続できなくなり、start で戻ることも確かめました。ただし取れた CPU やメモリの値はサンドボックスの機械のもので、ルーターの値ではありません。");

  // ===== 11 Not yet verified =====
  s = content(SEC.test, "まだ確かめていないこと");
  const todo = [
    ["未検証", "コンテナのビルド、ioxclient での梱包、IOx への導入そのもの"],
    ["未確認", "C1111X の CPU が x86_64 か aarch64 か"],
    ["推定", "run-opts の -e で環境変数を渡せるか"],
    ["推定", "cpu 500・memory 128MB・disk 64MB で足りるか"],
    ["推定", "コンテナから見える CPU・メモリが割り当て分になること"],
    ["推定", "Zabbix 7.0 のテンプレート名（Linux by Zabbix agent active）"],
  ];
  todo.forEach(([t, b], i) => {
    const y = 1.18 + i * 0.6;
    tag(s, t, 0.5, y + 0.08, 0.9, 0.32);
    txt(s, b, { x: 1.6, y, w: 4.5, h: 0.48, fontSize: 12, color: C.text1, valign: "middle" });
  });
  card(s, 6.45, 1.2, 3.05, 3.6, C.background2, "verified card");
  circleIcon(s, "check", 6.65, 1.36, 0.5, C.accent3);
  txt(s, "確かめた範囲", { x: 7.27, y: 1.36, w: 2.1, h: 0.5, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "「X」= 8GB・アプリホスティング対応（データシート）", options: { bullet: true, breakLine: true } },
    { text: "設定の構文と状態の進み方（Cisco の文書）", options: { bullet: true, breakLine: true } },
    { text: "Zabbix の通信、拒否、停止と復帰（サンドボックス）", options: { bullet: true } },
  ], { x: 6.65, y: 2.05, w: 2.7, h: 2.6, fontSize: 11.5, color: C.text1, paraSpaceAfter: 8 });
  s.addNotes("まだ確かめていないことを正直に並べます。一番大きいのは、コンテナのビルド、ioxclient での梱包、IOx への導入そのものを試していないことです。CPU の種類も未確認です。run-opts で環境変数を渡せるか、リソースの見積もりで足りるか、コンテナから見える値が割り当て分になるか、Zabbix 7.0 のテンプレート名は、文書から組み立てた推定です。一方で確かめた範囲は右のとおりで、モデルの仕様と設定の構文は Cisco の文書で、Zabbix 側の動きはサンドボックスで確かめています。");

  // ===== 12 Next steps (dark) =====
  pres.addSection({ title: SEC.end });
  s = pres.addSlide({ sectionTitle: SEC.end });
  s.background = { color: HEX.dk2 };
  txt(s, "実機で試す順番", { x: 0.5, y: 0.35, w: 9.0, h: 0.6, fontSize: 26, bold: true, color: C.background1, valign: "middle" });
  const nx = [
    ["show version で確かめる", "メモリ・IOS-XE の版・CPU の種類"],
    ["パッケージを作って入れる", "合わない CPU の方は install で失敗するので判別できる"],
    ["RUNNING を確かめる", "show app-hosting list と detail"],
    ["サーバーから聞いてみる", "zabbix_get で agent.ping が 1 になるか"],
    ["Zabbix にホストを登録する", "ホスト名を ZBX_HOSTNAME と完全に同じにする"],
  ];
  nx.forEach(([h, b], i) => {
    const y = 1.15 + i * 0.75;
    num(s, i + 1, 0.5, y + 0.05, 0.5, C.accent3, 16);
    txt(s, h, { x: 1.18, y, w: 4.3, h: 0.34, fontSize: 14, bold: true, color: C.background1, valign: "middle" });
    txt(s, b, { x: 1.18, y: y + 0.34, w: 4.3, h: 0.32, fontSize: 11.5, color: C.accent6, valign: "middle" });
  });
  card(s, 5.85, 1.15, 3.65, 3.6, "1F4463", "trouble card");
  circleIcon(s, "tools", 6.05, 1.3, 0.5, C.accent2);
  txt(s, "つまずいたとき", { x: 6.68, y: 1.3, w: 2.7, h: 0.5, fontSize: 14, bold: true, color: C.accent2, valign: "middle" });
  txt(s, [
    { text: "空応答で「access permissions」", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "ZBX_SERVER_HOST に問い合わせ元の IP が入っていない", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "cannot connect", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "アプリが RUNNING でない、または NAT・ACL で 10050 が通っていない", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "-e が効かない", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "Dockerfile の ENV に書いて作り直す", options: { color: C.background2 } },
  ], { x: 6.05, y: 1.95, w: 3.25, h: 2.7, fontSize: 11.5 });
  txt(s, "手順書・IOS-XE の設定例・パッケージ一式（Dockerfile ほか）は別にまとめています", { x: 0.5, y: 4.95, w: 9.0, h: 0.3, fontSize: 10, color: C.background2 });
  s.addNotes("最後に、実機で試す順番です。まず show version でメモリ、版、CPU の種類を確かめます。次にパッケージを作って入れます。CPU の種類が分からなければ両方作れば、合わない方は install で失敗します。RUNNING になったら、サーバーから zabbix_get で agent.ping を聞いて 1 が返るかを見て、最後に Zabbix にホストを登録します。アクティブチェックはホスト名で照合されるので、ZBX_HOSTNAME と完全に同じ名前にします。つまずいたときの目安は右のとおりです。手順書と設定例、パッケージ一式は別にまとめてあります。");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
