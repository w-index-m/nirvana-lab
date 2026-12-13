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
const OUT = process.argv[2] || "ai-driven-network-lab-en.pptx";

async function icon(name, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "AI-Driven Network Lab";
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
      { text: { text: "AI-Driven Network Lab", options: { x: 0.5, y: 5.2, w: 4, h: 0.3, fontSize: 9, color: C.accent5, margin: 0 } } },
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
  const BADGE = { "1": C.accent4, "2": C.accent1, "3": C.accent2, "4": C.text2 };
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
  const SEC = { ki: "1  Setup", sho: "2  What it can do", ten: "3  Twists", ketsu: "4  Wrap-up" };

  // ================= 起 =================
  pres.addSection({ title: SEC.ki });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.ki });
  s.addText("AI-Driven Network Lab", { placeholder: "title" });
  s.addText("Tell the AI to \"check it\": virtual devices start up,\nit inspects the topology and routing, and even injects routes to test", { placeholder: "body" });
  s.addText("From verification work on nirvana-lab  |  December 2026", { x: 0.7, y: 4.38, w: 6.2, h: 0.42, fontSize: 12, color: C.background2, valign: "middle", isTextBox: true, margin: 0 });
  s.addNotes("We ran a network emulator inside a sandbox (a cloud VM used as a workspace) and told the AI to check topology and routing. This deck walks through that work in four parts: setup, what it can do, twists, and wrap-up.");

  // 2 What it is (emulator vs VM)
  s = content(SEC.ki, "1", "Honest note: these are not real network OSes");
  txt(s, "Fake inside, real packets on the wire. So the AI can build, break and check as often as it likes", { x: 0.5, y: 1.0, w: 9.0, h: 0.34, fontSize: 13, bold: true, italic: true, color: C.accent1, valign: "middle" });
  card(s, 0.5, 1.42, 4.3, 2.5, C.background2, "typical lab");
  circleIcon(s, "vm", 0.72, 1.55, 0.52, C.accent5);
  txt(s, "A typical network lab", { x: 1.38, y: 1.56, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "EVE-NG, CML and similar", options: { bullet: true, breakLine: true } },
    { text: "Runs real OS images such as Cisco IOS in VMs", options: { bullet: true, breakLine: true } },
    { text: "Very faithful, but heavy and needs licenses", options: { bullet: true } },
  ], { x: 0.72, y: 2.17, w: 3.95, h: 1.6, fontSize: 12.5, paraSpaceAfter: 5 });
  card(s, 5.2, 1.42, 4.3, 2.5, C.text2, "this lab");
  circleIcon(s, "code", 5.42, 1.55, 0.52, C.accent1);
  txt(s, "This lab (nirvana-lab)", { x: 6.08, y: 1.56, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: C.background1, valign: "middle" });
  txt(s, [
    { text: "Home-made Python plays the devices", options: { bullet: true, breakLine: true } },
    { text: "Cisco IOS plus a dozen more, incl. Si-R and APRESIA", options: { bullet: true, breakLine: true } },
    { text: "Si-R and APRESIA use their own syntax", options: { bullet: true, breakLine: true } },
    { text: "OSPF, BGP, RIP, SNMP, gNMI use real packets", options: { bullet: true } },
  ], { x: 5.42, y: 2.17, w: 3.95, h: 1.65, fontSize: 12.5, color: C.background1, paraSpaceAfter: 5 });
  card(s, 0.5, 4.05, 9.0, 0.95, C.background2, "sandbox card");
  circleIcon(s, "box", 0.7, 4.245, 0.56, C.accent4);
  txt(s, [
    { text: "Why it works: the generative AI's sandbox (an isolated runtime)", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "The AI gets its own Linux in the cloud: it installs packages, starts the emulator, drives the API and CLI, reads the output, fixes things and tries again. It never touches your PC or production gear, so breaking things is safe", options: { color: C.text1 } },
  ], { x: 1.45, y: 4.09, w: 7.9, h: 0.87, fontSize: 11, valign: "middle", paraSpaceAfter: 2 });
  s.addNotes("\"AI-driven network lab\" is the right name. But inside there are no real device OS images: it is a home-made emulator that mimics the CLI and protocol behaviour of Cisco IOS, Fujitsu Si-R, APRESIA and more. Checks against real hardware are covered separately in part 3.");

  // 3 Core idea
  s = content(SEC.ki, "1", "The goal: tell the AI to check topology and routes");
  card(s, 0.5, 1.25, 3.6, 3.75, C.background2, "statement card");
  txt(s, [
    { text: "For example, just say this", options: { fontSize: 12, color: C.accent5, breakLine: true } },
    { text: "\"Inject OSPF routes into the emulated Catalyst and check it receives them\"", options: { fontSize: 16, bold: true, color: C.text2, breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "The AI handles startup, config, route injection, show checks and the report.", options: { fontSize: 12.5 } },
  ], { x: 0.75, y: 1.45, w: 3.1, h: 3.4, paraSpaceAfter: 4 });
  [["check", "Check the topology", "Test reachability, routing tables and adjacencies exhaustively"],
   ["route", "Add routes and test", "Inject RIP / BGP / OSPF routes with the route injector; watch how they arrive and age out"],
   ["pr", "Fix it and open a PR", "Fix what it finds, add tests, pass CI, then a human decides"]].forEach(([k, h, b], i) => {
    const y = 1.3 + i * 1.22;
    circleIcon(s, k, 4.5, y + 0.05, 0.7, C.accent1);
    txt(s, h, { x: 5.4, y, w: 4.1, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    txt(s, b, { x: 5.4, y: y + 0.42, w: 4.1, h: 0.75, fontSize: 12 });
  });
  s.addNotes("The core is checking topology and routing. With the route injector we can also see how devices react when routes are added.");

  // ================= 承 =================
  pres.addSection({ title: SEC.sho });
  s = content(SEC.sho, "2", "How it works: you → AI → sandbox ⇄ GitHub");
  const colBox = (x, w, key, head, lines, fill) => {
    card(s, x, 1.3, w, 2.95, fill, head + " box");
    circleIcon(s, key, x + w / 2 - 0.3, 1.45, 0.6, C.text2);
    txt(s, head, { x: x + 0.1, y: 2.1, w: w - 0.2, h: 0.4, fontSize: 14, bold: true, color: C.background1, align: "center" });
    txt(s, lines.map((t, i) => ({ text: t, options: { breakLine: i < lines.length - 1 } })), { x: x + 0.12, y: 2.55, w: w - 0.24, h: 1.6, fontSize: 11, color: C.background1, align: "center", paraSpaceAfter: 3 });
  };
  colBox(0.5, 1.6, "user", "You", ["Say what to check", "Decide on PRs and merges"], C.accent5);
  colBox(2.45, 1.75, "robot", "AI agent", ["Plans the steps", "Runs the commands", "Reads the output", "Finds causes and fixes"], C.accent4);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.55, y: 1.3, w: 2.85, h: 2.95, fill: { color: C.background2 }, line: { color: C.accent1, width: 1.5 }, rectRadius: 0.1, objectName: "sandbox box" });
  txt(s, "Sandbox (cloud workspace VM)", { x: 4.65, y: 1.38, w: 2.65, h: 0.35, fontSize: 10.5, bold: true, color: C.accent1, align: "center" });
  [["server", "Emulator", "Pretends to be devices. Real OSPF/BGP/RIP packets"], ["syringe", "Route injector", "Peer for RIP/BGP/OSPF. Injects routes"], ["terminal", "Check scripts", "Collect results via show and the API"]].forEach(([k, h, b], i) => {
    const y = 1.8 + i * 0.8;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.7, y, w: 2.55, h: 0.7, fill: { color: C.background1 }, line: { color: C.background1 }, rectRadius: 0.06, objectName: h });
    s.addImage({ data: ic[k], x: 4.8, y: y + 0.18, w: 0.34, h: 0.34 });
    txt(s, [{ text: h, options: { bold: true, fontSize: 11, color: C.text2, breakLine: true } }, { text: b, options: { fontSize: 9 } }], { x: 5.22, y: y + 0.04, w: 1.98, h: 0.62, valign: "middle" });
  });
  colBox(7.9, 1.6, "git", "GitHub", ["PRs and reviews", "CI on Actions", "Screenshots"], C.text2);
  [[2.1, 2.45], [4.2, 4.55], [7.4, 7.9]].forEach(([a, b]) => s.addShape(pres.shapes.LINE, { x: a + 0.03, y: 2.78, w: b - a - 0.06, h: 0, line: { color: C.accent5, width: 2, endArrowType: "triangle" }, objectName: "arrow" }));
  s.addShape(pres.shapes.LINE, { x: 7.45, y: 3.05, w: 0.4, h: 0, line: { color: C.accent5, width: 2, beginArrowType: "triangle" }, objectName: "arrow back" });
  card(s, 0.5, 4.45, 9.0, 0.55, C.background2, "return note");
  txt(s, "The AI reports results and PRs to you → you check and merge. Production devices are never touched", { x: 0.7, y: 4.45, w: 8.6, h: 0.55, fontSize: 12, color: C.text2, valign: "middle" });
  s.addNotes("The emulator and route injector run in the same sandbox and exchange real packets over loopback. Screens the sandbox could not capture were taken on GitHub Actions.");

  // 5 Loop
  s = content(SEC.sho, "2", "The flow: the AI runs eight steps");
  [["Ask", "Say in one line what to check"], ["Build the lab", "Start the emulator in the sandbox"],
   ["Configure", "Push router ospf / bgp / rip etc."], ["Inject routes", "Advertise routes with the injector"],
   ["Check", "Read show ip route, neighbors, the API"], ["Fix and test", "Find the cause, add a fix and tests"],
   ["PR and CI", "Automated tests and screenshots on GitHub"], ["You decide", "Look at the results and decide to merge"]].forEach(([h, b], i) => {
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
  s.addNotes("The AI drives steps 1 to 7; only step 8, the decision, stays with a human. When a problem turns up, it loops back from 5 to 6.");

  // 6 Instruction examples
  s = content(SEC.sho, "2", "Example asks, and what the AI did");
  const ex = [
    ["\"Check reachability on the emulator\"", "Started the devices and tested every pair on the same segment", "All 15 checks passed (14 at first)"],
    ["\"Inject routes with the route injector\"", "Configured RIP / BGP / OSPF on a Catalyst, injected routes, checked with show", "All 3 received. Found 2 problems"],
    ["\"Show me LLDP / CDP neighbors on screen\"", "Built an adjacency check, reproduced 4 states, took screenshots", "4 screenshots (taken on Actions)"],
    ["\"Do something about the slow startup\"", "Timed startup and skipped the pip install on every run", "10.1 s → 0.8 s"],
  ];
  s.addTable([[th("Your ask"), th("What the AI did"), th("Result")], ...ex.map((r, i) => {
    const f = i % 2 ? td : tdz;
    return [f(r[0], { bold: true, color: C.text2 }), f(r[1]), f(r[2], { bold: true, color: C.accent1 })];
  })], { x: 0.5, y: 1.25, w: 9.0, colW: [2.9, 3.9, 2.2], rowH: [0.42, 0.85, 0.85, 0.85, 0.85], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.08 });
  s.addNotes("Each ask is one line. The AI picks the steps and commands, runs them, reads the output and reports back.");

  // 7 Case reachability
  s = content(SEC.sho, "2", "Can do 1: exhaustive reachability checks");
  card(s, 0.5, 1.25, 3.0, 3.75, C.text2, "stat card");
  txt(s, "15 / 15", { x: 0.6, y: 1.55, w: 2.8, h: 1.0, fontSize: 48, bold: true, color: C.accent6, align: "center" });
  txt(s, "Every reachability check passes", { x: 0.7, y: 2.6, w: 2.6, h: 0.5, fontSize: 13, color: C.background1, align: "center" });
  txt(s, "14 / 15 at first", { x: 0.7, y: 3.2, w: 2.6, h: 0.4, fontSize: 12, color: C.background2, align: "center" });
  txt(s, "PR #67 (merged)", { x: 0.7, y: 4.4, w: 2.6, h: 0.4, fontSize: 11, color: C.accent6, align: "center" });
  [["What it found", "ASA routes were missing from the table, so traffic through the firewall looked like a \"hole\""],
   ["What it fixed", "Added the ASA routes and limited the sweep to devices on the same segment"],
   ["Fixed along the way", "Changing an area to no-summary did not recompute other routers' routes"],
   ["What it added", "An asymmetry check that finds paths that differ each way (API + 11 tests)"]].forEach(([h, b], i) => {
    const y = 1.25 + i * 0.95;
    txt(s, h, { x: 3.85, y, w: 5.65, h: 0.32, fontSize: 13, bold: true, color: C.accent1 });
    txt(s, b, { x: 3.85, y: y + 0.33, w: 5.65, h: 0.55, fontSize: 12 });
  });
  s.addNotes("The AI chased the one failing check, found the missing ASA routes and fixed them.");

  // 8 Route injector
  s = content(SEC.sho, "2", "Can do 2: add routes and test");
  const rt = [["RIP", "None", "2 routes (R)", "—"], ["BGP", "Established", "2 routes (B)", "Idle; routes gone too"], ["OSPF", "Full", "2 routes (O E2)", "Both gone in about 1 min"]];
  s.addTable([[th("Protocol"), th("Neighbor"), th("Routes received"), th("When the peer stops")], ...rt.map((r, i) => {
    const f = i % 2 ? td : tdz;
    return [f(r[0], { bold: true, color: C.text2 }), f(r[1], { bold: true, color: C.accent1 }), f(r[2]), f(r[3])];
  })], { x: 0.5, y: 1.25, w: 5.1, colW: [1.05, 1.2, 1.25, 1.6], rowH: [0.42, 0.6, 0.6, 0.6], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.06 });
  txt(s, "Peers: route_injector_cli.py (RIP / BGP) and OSPFNeighborFaker (OSPF). Target: the emulated Catalyst1 (10.9.9.1). Try what happens when routes grow or a peer disappears, before you change anything.", { x: 0.5, y: 3.85, w: 5.1, h: 1.15, fontSize: 11, color: C.accent5 });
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
  s.addNotes("Run in the sandbox on 2026-12-12. All three protocols received the routes, and the routes went away when the peer stopped.");

  // 9 LLDP
  s = content(SEC.sho, "2", "Can do 3: see device links with LLDP / CDP");
  txt(s, [
    { text: "Cyber View lines show whether both ends of a cable see each other", options: { breakLine: true } },
    { text: "Yellow: seen from one side only / port mismatch", options: { bullet: true, breakLine: true } },
    { text: "Red dotted: adjacency lost", options: { bullet: true, breakLine: true } },
    { text: "No browser allowed in the sandbox, so GitHub Actions took the screenshots", options: { breakLine: true } },
    { text: "PR #69 (merged)", options: { bold: true, color: HEX.accent1 } },
  ], { x: 0.5, y: 1.25, w: 3.0, h: 3.75, fontSize: 12, paraSpaceAfter: 8 });
  [["1-normal.jpg", "1 Normal"], ["2-one-side.jpg", "2 One side only"], ["3-port-mismatch.jpg", "3 Port mismatch"], ["4-gone.jpg", "4 Adjacency lost"]].forEach(([f, cap], i) => {
    const x = 3.75 + (i % 2) * 2.95, y = 1.25 + Math.floor(i / 2) * 1.92;
    s.addImage({ path: NB + f, x, y, w: 2.8, h: 1.75, altText: "Cyber View screens:" + cap, objectName: cap });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.08, y: y + 1.38, w: 1.6, h: 0.3, fill: { color: C.text2 }, line: { color: C.text2 }, rectRadius: 0.05, objectName: "caption bg" });
    txt(s, cap, { x: x + 0.14, y: y + 1.38, w: 1.5, h: 0.3, fontSize: 10, color: C.background1, valign: "middle" });
  });
  s.addNotes("We reproduced all four states on the emulator and confirmed you can tell them apart on screen.");

  // 10 multi-device STP / OSPF
  s = content(SEC.sho, "2", "Can do 4: STP and OSPF across several devices");
  [[VIMG + "catalyst-stp-normal.png", "STP: ring of 3 Catalysts", ["R3# show spanning-tree", "Gi1/0/2   Root  FWD", "Gi1/0/1   Altn  BLK"], "Drop a link and BLK clears to reroute; restore it and BLK returns (10/10)"],
   [VIMG + "catalyst-ospf-4dev-normal.png", "OSPF: chain of 4 Catalysts", ["%OSPF-5-ADJCHG: Nbr 10.61.123.1", "  from LOADING to FULL"], "R1 learns R4's LAN. Drop R3–R4 and the route goes away (14/14)"]].forEach(([img, h, cli, b], i) => {
    const x = 0.5 + i * 4.62;
    s.addImage({ path: img, x, y: 1.2, w: 4.38, h: 2.5, altText: h, objectName: h });
    txt(s, h, { x, y: 3.8, w: 4.38, h: 0.32, fontSize: 13, bold: true, color: C.text2 });
    card(s, x, 4.15, 4.38, 0.5, C.text1, "cli");
    txt(s, cli.join("\n"), { x: x + 0.12, y: 4.17, w: 4.2, h: 0.46, fontFace: "メイリオ", fontSize: 8.5, color: C.accent6, valign: "middle" });
    txt(s, b, { x, y: 4.7, w: 4.38, h: 0.42, fontSize: 10.5, color: C.text1 });
  });
  s.addNotes("Tests run on the emulator on 2026-11-16 (docs/verification). The device count is a parameter; addresses and links are assigned from it.");

  // 11 vendor x protocol matrix
  s = content(SEC.sho, "2", "Can do 5: every vendor × protocol");
  const ok = (t) => tdz(t, { bold: true, color: C.accent1, align: "center" });
  const okw = (t) => td(t, { bold: true, color: C.accent1, align: "center" });
  s.addTable([
    [th("Model"), th("STP"), th("RIP"), th("OSPF"), th("BGP")],
    [tdz("Catalyst", { bold: true, color: C.text2 }), ok("✓ 10/10"), ok("✓ 14/14"), ok("✓ 14/14"), ok("✓ 14/14")],
    [td("Fujitsu SR-S", { bold: true, color: C.text2 }), okw("✓ 10/10"), okw("✓ 14/14"), okw("✓ 14/14"), okw("✓ 14/14")],
    [tdz("Fujitsu Si-R", { bold: true, color: C.text2 }), ok("✓ 10/10"), ok("✓ 14/14"), ok("✓ 14/14"), ok("✓ 14/14")],
    [td("APRESIA", { bold: true, color: C.text2 }), td("VLAN, STP, LACP and loop detection work. STP checked in a ring with Catalysts (12/12). Not yet in this table", { colspan: 4, color: C.accent2 })],
  ], { x: 0.5, y: 1.25, w: 5.6, colW: [1.4, 1.05, 1.05, 1.05, 1.05], rowH: [0.42, 0.5, 0.5, 0.5, 0.62], border: { type: "solid", pt: 0.5, color: HEX.lt2 }, valign: "middle", margin: 0.06 });
  txt(s, "Run on 2026-11-16. Three devices of the same model each, judged on normal, fault, recovery and flap. Si-R configured with Si-R CLI (ospf use on, stp mode stp, etc.)", { x: 0.5, y: 3.95, w: 5.6, h: 1.05, fontSize: 11, color: C.accent5 });
  card(s, 6.4, 1.25, 3.1, 3.75, C.background2, "not yet card");
  circleIcon(s, "warn", 6.6, 1.42, 0.5, C.accent2);
  txt(s, "Not checked yet", { x: 7.2, y: 1.42, w: 2.2, h: 0.5, fontSize: 13, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "RIP and BGP across mixed vendors, and STP with Si-R", options: { bullet: true, breakLine: true } },
    { text: "An APRESIA test table, and how loop-detect output differs from hardware", options: { bullet: true, breakLine: true } },
    { text: "Every Si-R gets the same default address, so OSPF router IDs collide (logged)", options: { bullet: true } },
  ], { x: 6.6, y: 2.1, w: 2.75, h: 2.8, fontSize: 11, paraSpaceAfter: 8 });
  s.addNotes("The test table is docs/verification/README.md. Si-R–Catalyst OSPF and Catalyst–APRESIA STP were checked by hand on 2026-12-12 (next slide). APRESIA is emulated with an ApresiaLight-style CLI but is not in this table.");

  // 12 live mixed-vendor run
  s = content(SEC.sho, "2", "Can do 6: mixing vendors in one network");
  txt(s, "Output from starting the emulator in the sandbox and running it as-is on 2026-12-12", { x: 0.5, y: 1.08, w: 9.0, h: 0.36, fontSize: 12, color: C.accent5 });
  [["Si-R × Catalyst　OSPF", ["CAT1# show ip ospf neighbor", "10.70.12.1   Full/BDR  Gi1/0/1", "SIR1# show ip ospf neighbor", "10.70.12.2   Full/DR   lan0", "SIR1# show ip route", "O  10.70.1.0/24 via 10.70.12.2, lan0"], "Ping passed 5/5 in both directions"],
   ["2 Catalysts × APRESIA  STP ring", ["APR1# show spanning-tree", "Port1/0/1   Altn  BLK", "Port1/0/2   Root  FWD", "", "Stop CAT2–APR1 → Port1/0/1  Root FWD", "Restore → Port1/0/1  Altn BLK"], "APRESIA joined STP and the ring was blocked in one place"]].forEach(([h, cli, b], i) => {
    const x = 0.5 + i * 4.62;
    txt(s, h, { x, y: 1.5, w: 4.38, h: 0.34, fontSize: 13, bold: true, color: C.text2 });
    card(s, x, 1.88, 4.38, 1.62, C.text1, "cli");
    txt(s, cli.join("\n"), { x: x + 0.14, y: 1.95, w: 4.15, h: 1.5, fontFace: "メイリオ", fontSize: 9.5, color: C.accent6, valign: "top" });
    txt(s, b, { x, y: 3.55, w: 4.38, h: 0.32, fontSize: 11, color: C.text1 });
  });
  card(s, 0.5, 3.98, 9.0, 1.0, C.background2, "found card");
  circleIcon(s, "bug", 0.68, 4.2, 0.55, C.accent3);
  txt(s, [
    { text: "What running it turned up", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "Si-R keeps the OSPF route after the neighbor is gone (Catalyst drops it; ping fails). APRESIA prints show spanning-tree in Cisco format", options: { color: C.text1 } },
  ], { x: 1.4, y: 4.03, w: 7.95, h: 0.9, fontSize: 11, valign: "middle" });
  s.addNotes("Setup: OSPF between SIR1 lan0 and CAT1 Gi1/0/1 on 10.70.12.0/24. CAT2, CAT3 and APR1 form a ring with CAT2 as root. When the CAT1 port was shut, Si-R waited about 40 s (dead timer) before dropping the neighbor. Real hardware should notice the link down at once.");

  // virtual PCs
  s = content(SEC.sho, "2", "Can do 7: spin up many virtual PCs");
  txt(s, [
    { text: "50 PCs", options: { fontSize: 40, bold: true, color: C.accent1, breakLine: true } },
    { text: "50 PCs and 2 switches built in 0.4 s. Memory grew by about 11MB (2026-12-12)", options: { fontSize: 11, color: C.accent5 } },
  ], { x: 0.5, y: 1.15, w: 4.3, h: 1.25 });
  txt(s, "What a PC can do", { x: 0.5, y: 2.45, w: 4.3, h: 0.34, fontSize: 13, bold: true, color: C.text2 });
  txt(s, ["ping and traceroute for reachability", "ifconfig and arp to see its own settings", "nc, curl and ssh to talk to servers"].map((t, j, a) => ({ text: t, options: { bullet: true, breakLine: j < a.length - 1 } })), { x: 0.5, y: 2.8, w: 4.3, h: 1.0, fontSize: 12, paraSpaceAfter: 4 });
  card(s, 5.2, 1.15, 4.3, 2.0, C.text1, "cli");
  txt(s, ["pc1$ ifconfig", "  inet 10.80.1.1  netmask 255.255.255.0", "", "pc1$ ping 10.80.1.50   ← behind the other switch", "3 packets transmitted, 3 received", "", "pc30$ ping 10.80.1.2", "3 packets transmitted, 3 received"].join("\n"),
      { x: 5.34, y: 1.22, w: 4.05, h: 1.86, fontFace: "メイリオ", fontSize: 9.5, color: C.accent6, valign: "top" });
  txt(s, "PCs pinged each other even across switches", { x: 5.2, y: 3.2, w: 4.3, h: 0.32, fontSize: 11, color: C.text1 });
  card(s, 0.5, 3.92, 9.0, 1.05, C.background2, "real vm card");
  circleIcon(s, "vm", 0.68, 4.17, 0.55, C.accent5);
  txt(s, [
    { text: "Real VMs and containers can't be started", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "The sandbox is itself a VM with no /dev/kvm for nested VMs, and docker isn't running. Network namespaces could be created; beyond that is untested", options: { color: C.text1 } },
  ], { x: 1.4, y: 3.96, w: 7.95, h: 0.97, fontSize: 11, valign: "middle" });
  s.addNotes("Checked in the sandbox on 2026-12-12. 50 emulator pc nodes, 25 on each of 2 Catalysts. ping 3/3 from pc1 to pc50 behind the other switch, and from pc30 to pc2. Starting python3 -m http.server on port 8080 inside a PC clashed with a port on the host, so PC-to-PC HTTP is not confirmed yet.");

  // ================= 転 =================
  pres.addSection({ title: SEC.ten });
  // 10 AI finds its own tests
  s = content(SEC.ten, "3", "Twist 1: let the AI come up with its own tests");
  txt(s, "Not only what people ask: the AI reads the code, looks for weak spots and tries odd combinations", { x: 0.5, y: 1.2, w: 9.0, h: 0.6, fontSize: 13, color: C.text2 });
  [["bug", C.accent3, "Audit what is never saved", "New features' state was left out of saving, so every restart wiped the BIG-IP and ALB config. A real bug, fixed"],
   ["link", C.accent4, "Run gNMI through the BIG-IP", "Does gRPC pass through a relay built for HTTP and SSH? It did, as designed"],
   ["flask", C.accent2, "Question the automap source", "SNAT used the VIP when it should use the Self IP. A bug found only by running it, fixed"]].forEach(([k, col, h, b], i) => {
    const y = 1.95 + i * 1.03;
    circleIcon(s, k, 0.5, y, 0.6, col);
    txt(s, h, { x: 1.3, y: y - 0.02, w: 4.0, h: 0.34, fontSize: 13.5, bold: true, color: C.text2 });
    txt(s, b, { x: 1.3, y: y + 0.33, w: 4.0, h: 0.66, fontSize: 10.5 });
  });
  s.addChart(pres.charts.LINE, [{ name: "Achieved CPS", labels: ["10", "30", "60", "100", "200", "400", "800"], values: [9.9, 29.2, 56.7, 92.4, 105.2, 102.7, 109.4] }], {
    x: 5.6, y: 1.9, w: 3.9, h: 2.75, chartColors: [HEX.accent2], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    showTitle: true, title: "New SSH connections: target vs achieved", titleFontSize: 11, titleColor: HEX.dk2, titleFontFace: "+mn-lt",
    catAxisTitle: "Target CPS", showCatAxisTitle: true, catAxisTitleFontSize: 9, catAxisTitleColor: HEX.accent5,
    catAxisLabelColor: HEX.accent5, valAxisLabelColor: HEX.accent5, catAxisLabelFontSize: 9, valAxisLabelFontSize: 9,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisTitleFontFace: "+mn-lt",
    valGridLine: { color: "DDE5E7", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false, valAxisMaxVal: 120,
  });
  txt(s, "Tops out near 100 CPS. Change the axis and the wall shows", { x: 5.6, y: 4.7, w: 3.9, h: 0.4, fontSize: 11, bold: true, color: C.accent2 });
  s.addNotes("Experiments written up in docs/automated-verification-patterns.md and unusual-verifications-gnmi-cps-automap.md. Asking the AI for combinations people wouldn't think of turned up real bugs.");

  // 11 Break to find
  s = content(SEC.ten, "3", "Twist 2: breaking it is free, so go break it");
  [["warn", C.accent2, "Wrong output", "BGP peer router ID and the Next Hop in show ip bgp show the Catalyst's own 10.9.9.1"],
   ["warn", C.accent2, "Config lost on restart", "router rip / router bgp don't come back. The same \"forgot to save\" kind of gap the AI found before"],
   ["tip", C.accent1, "Tips when testing", "OSPF sticks in ExStart if an old injector process lingers. BGP routes vanish fast without keep-alive"]].forEach(([k, col, h, b], i) => {
    const x = 0.5 + i * 3.08;
    card(s, x, 1.25, 2.85, 2.7, C.background2, h + " card");
    circleIcon(s, k, x + 0.2, 1.45, 0.6, col);
    txt(s, h, { x: x + 0.2, y: 2.15, w: 2.45, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.2, y: 2.6, w: 2.45, h: 1.25, fontSize: 11.5 });
  });
  txt(s, "Flood routes and drop peers as often as you like, which you'd hesitate to do on hardware. Fix PRs for the two above are in progress", { x: 0.5, y: 4.2, w: 9.0, h: 0.55, fontSize: 13, bold: true, color: C.accent2, valign: "middle" });
  s.addNotes("Problems found only because we really injected routes. Fixes are being made in the nirvana-lab task.");

  // 12 Real device answer check
  s = content(SEC.ten, "3", "Twist 3: check the fake against real hardware");
  s.addImage({ path: IMG + "nirvana-real-3650-valhalla-both-links.jpg", x: 0.5, y: 1.25, w: 4.7, h: 2.83, altText: "Cyber View monitoring a real WS-C3650", objectName: "real 3650 screen" });
  txt(s, "Cyber View on a real WS-C3650 via gNMI and SNMP (2026-11-25)", { x: 0.5, y: 4.15, w: 4.7, h: 0.5, fontSize: 10, color: C.accent5 });
  [["2026-09-03", "Compared output with a real 3650", "show format mismatches: 27 → 9"],
   ["2026-09-04〜06", "Compared with a real Si-R G110B", "Matched config output; swapped RIP routes"],
   ["2026-11-21", "gNMI monitoring of a real 3650", "Worked around 16.12 quirks; traffic and status shown"],
   ["Next slide", "The route injector on real gear", "A tool built in the sandbox also worked in a real network"]].forEach(([d, h, b], i) => {
    const y = 1.25 + i * 0.95;
    txt(s, d, { x: 5.5, y, w: 4.0, h: 0.28, fontSize: 10.5, bold: true, color: C.accent2 });
    txt(s, h, { x: 5.5, y: y + 0.27, w: 4.0, h: 0.3, fontSize: 12.5, bold: true, color: C.text2 });
    txt(s, b, { x: 5.5, y: y + 0.56, w: 4.0, h: 0.38, fontSize: 10.5 });
  });
  s.addNotes("Emulator results don't guarantee hardware behaviour, so we checked against real devices. Those checks were done by hand with the user's PC and devices; the sandbox cannot reach real hardware.");

  // config-driven ports
  s = content(SEC.ten, "3", "Twist 4: the config decides the port count");
  [["vm", C.accent5, C.background2, C.text2, C.text1, "Hardware", "The chassis fixes the port count. Need more? Add a box. A stack needs one box per member"],
   ["code", C.accent1, C.text2, C.background1, C.background1, "This lab", "The AI creates whatever ports the config lists, on the spot. Device count and stacks grow or shrink to match the production config"]].forEach(([ik, icf, bg, hc, bc, h, b], i) => {
    const y = 1.2 + i * 1.5;
    card(s, 0.5, y, 4.3, 1.38, bg, h);
    circleIcon(s, ik, 0.7, y + 0.2, 0.5, icf);
    txt(s, h, { x: 1.35, y: y + 0.2, w: 3.3, h: 0.5, fontSize: 15, bold: true, color: hc, valign: "middle" });
    txt(s, b, { x: 0.7, y: y + 0.7, w: 3.95, h: 0.62, fontSize: 11, color: bc });
  });
  txt(s, [
    { text: "25 → 29", options: { fontSize: 40, bold: true, color: C.accent1, breakLine: true } },
    { text: "Default 25 ports, plus 4 from the config (2026-12-12)", options: { fontSize: 11, color: C.accent5 } },
  ], { x: 5.2, y: 1.2, w: 4.3, h: 1.15 });
  card(s, 5.2, 2.35, 4.3, 1.5, C.text1, "cli");
  txt(s, ["interface GigabitEthernet1/0/48", "interface GigabitEthernet3/0/12   ← stack member 3", "interface TenGigabitEthernet1/1/8", "interface Loopback100", "", "C9K2# ping 10.3.12.1", "!!!!!   Success rate is 100 percent (5/5)"].join("\n"),
      { x: 5.34, y: 2.42, w: 4.05, h: 1.38, fontFace: "メイリオ", fontSize: 9, color: C.accent6 });
  card(s, 5.2, 4.0, 4.3, 0.9, C.background2, "limit card");
  circleIcon(s, "warn", 5.36, 4.19, 0.52, C.accent2);
  txt(s, [
    { text: "Size limit (per config)", options: { bold: true, color: C.text2, fontSize: 12, breakLine: true } },
    { text: "Up to 512KB / 10,000 lines", options: { bold: true, color: C.accent2, fontSize: 16 } },
  ], { x: 6.02, y: 4.05, w: 3.4, h: 0.8, valign: "middle" });
  txt(s, "Imported ports show administratively down even without shutdown (ping still works). Logged as a display bug", { x: 0.5, y: 4.2, w: 4.3, h: 0.7, fontSize: 10.5, color: C.accent5 });
  s.addNotes("Checked in the sandbox on 2026-12-12. Posting a running-config to /api/device/{id}/import creates the interfaces it lists. Gi3/0/12 was linked to another Catalyst: ping 5/5. The limits are 512KB and 10,000 lines in engine/config_importer.py.");

  // route injector out to the real world
  s = content(SEC.ten, "3", "Twist 5: take a tool built in the lab out to real gear");
  [["robot", C.accent4, "Build it in the sandbox", "Build the route injector against the emulator and test RIP, BGP and OSPF routes"],
   ["box", C.accent1, "Take it out", "The same tool, as a Windows GUI app on your own PC"],
   ["plug", C.accent3, "It worked for real", "Run from your own PC toward real devices, it worked with real packets"]].forEach(([k, col, h, b], i) => {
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
    { text: "Recorded use on real hardware", options: { bold: true, color: C.accent6, breakLine: true } },
    { text: "On 2026-09-05/06 the tool's traffic generator sent UDP to a real Fujitsu Si-R G110B, and the Si-R's received frame count matched what was sent. There is also a how-to for injecting RIP routes into a real Catalyst", options: { color: C.background1 } },
  ], { x: 1.5, y: 3.65, w: 7.85, h: 1.25, fontSize: 11.5, valign: "middle", paraSpaceAfter: 3 });
  s.addNotes("That the route injector built in the virtual lab was taken out and worked in a real environment is per the user. Records: docs/sir-g110b-real-device-comparison.md (lab test 2, 2026-09-05/06) and the how-to docs/route_injector_catalyst_rip.md. The sandbox cannot reach hardware, so real-device work was done by a person from their own PC.");

  // 13 Bloopers
  s = content(SEC.ten, "3", "Bonus: where the AI stumbled too");
  [["dizzy", "OSPF stuck in ExStart", "The last injector was still alive. Stop it every time and use a new IP"],
   ["dizzy", "BGP routes vanish instantly", "keep-alive of 0 s: it hung up right after advertising"],
   ["dizzy", "The 3650 cancels the subscription", "16.12 dislikes single-value subscriptions. Subscribe to /state as a whole"],
   ["dizzy", "Empty graphs", "The device clock was off, so Prometheus dropped the values"],
   ["dizzy", "No browser allowed", "Refused in the sandbox. Asked GitHub Actions to take screenshots"],
   ["dizzy", "10 s to start", "It ran pip install every time. Added a marker: 0.8 s"]].forEach(([k, h, b], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.5 + col * 3.08, y = 1.25 + row * 1.9;
    card(s, x, y, 2.85, 1.7, C.background2, h);
    circleIcon(s, k, x + 0.15, y + 0.15, 0.5, C.accent2);
    txt(s, h, { x: x + 0.75, y: y + 0.15, w: 1.95, h: 0.55, fontSize: 12.5, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: x + 0.15, y: y + 0.8, w: 2.55, h: 0.82, fontSize: 11 });
  });
  s.addNotes("Every failure is logged and fed into the next round of checks.");

  // ================= 結 =================
  pres.addSection({ title: SEC.ketsu });
  // performance numbers
  s = content(SEC.ketsu, "4", "Speed and limits of the sandbox, in numbers");
  { let x = 0.5;
    [["CPU", "Xeon 2.1GHz × 4", 2.2], ["RAM", "16GB", 1.35], ["GPU", "None", 1.05], ["Disk", "~60GB free", 1.95], ["OS", "Ubuntu 24.04", 2.13]].forEach(([k, v, w]) => {
      card(s, x, 1.12, w, 0.46, C.text2, "spec " + k);
      txt(s, [{ text: k + "  ", options: { color: C.accent6, bold: true } }, { text: v, options: { color: C.background1 } }], { x: x + 0.1, y: 1.12, w: w - 0.12, h: 0.46, fontSize: 10.5, valign: "middle" });
      x += w + 0.08;
    });
  }
  txt(s, "Read from the workspace Linux on 2026-12-12. May differ per session", { x: 0.5, y: 1.62, w: 9.0, h: 0.2, fontSize: 9, color: C.accent5, valign: "middle" });
  [["26 Gbps", "TCP inside the VM", "Loopback inside one VM: 4 GiB in 1.3 s. Outside traffic goes via a proxy"],
   ["540 req/s", "CLI calls via the API", "About 540 one at a time; about 610 with 16 in parallel"],
   ["110 CPS", "New SSH connections", "Tops out near 110 through the BIG-IP relay (twist 1)"],
   ["512KB", "Limit per config", "Up to 10,000 lines"]].forEach(([v, h, b], i) => {
    const x = 0.5 + i * 2.3;
    card(s, x, 1.82, 2.1, 1.85, C.background2, "stat " + h);
    txt(s, v, { x: x + 0.12, y: 1.9, w: 1.9, h: 0.6, fontSize: 22, bold: true, color: i === 3 ? C.accent2 : C.accent1, valign: "middle" });
    txt(s, h, { x: x + 0.12, y: 2.52, w: 1.9, h: 0.42, fontSize: 12, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.12, y: 2.95, w: 1.9, h: 0.66, fontSize: 10.5, color: C.text1 });
  });
  card(s, 0.5, 3.82, 9.0, 1.13, C.text2, "dataplane card");
  circleIcon(s, "tip", 0.7, 4.1, 0.56, C.accent2);
  txt(s, [
    { text: "Data-plane traffic is computed, so bandwidth can't be measured", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "10,000 pings of 1500 bytes finish in 0.01 s and only counters go up. Link BW 1Gbps is a configured value. Real packets flow only on the control side: OSPF, BGP, RIP, SNMP, gNMI", options: { color: C.background2 } },
  ], { x: 1.45, y: 3.86, w: 7.9, h: 1.05, fontSize: 11, valign: "middle", paraSpaceAfter: 2 });
  s.addNotes("Measured on 2026-12-12. Sandbox: Intel Xeon 2.1GHz 4 vCPU (KVM), 16GB RAM, no GPU (no /dev/nvidia, no nvidia-smi), ~60GB free disk, Ubuntu 24.04. TCP: 4 GiB sent to 127.0.0.1 with Python sockets (internet access goes through a limited proxy, not measured). CLI: show ip interface brief to /api/cli 300 times and 800 times (16 in parallel). CPS is from an earlier BIG-IP test.");

  s = content(SEC.ketsu, "4", "Who does what, and current limits");
  [["robot", C.accent4, "The AI does", ["Start the lab and push config", "Inject routes and read show output", "Investigate, fix and test", "Open PRs and watch CI"]],
   ["user", C.accent5, "You decide", ["What to check", "Whether to open or merge a PR", "Whether packages may be installed", "Whether to go to hardware or production"]],
   ["warn", C.accent2, "Current limits", ["The sandbox can't reach real hardware", "Screens checked only via Actions", "Results are emulator results", "Fidelity gaps, e.g. config lost on restart"]]].forEach(([k, col, h, items], i) => {
    const x = 0.5 + i * 3.08;
    circleIcon(s, k, x, 1.25, 0.55, col);
    txt(s, h, { x: x + 0.7, y: 1.25, w: 2.2, h: 0.55, fontSize: 15, bold: true, color: C.text2, valign: "middle" });
    txt(s, items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1 } })), { x, y: 2.0, w: 2.85, h: 2.15, fontSize: 12.5, paraSpaceAfter: 8 });
  });
  card(s, 0.5, 4.3, 9.0, 0.65, C.text2, "punchline");
  txt(s, "The AI is fast with its hands. People are fast with judgment. Take the best of both", { x: 0.75, y: 4.3, w: 8.5, h: 0.65, fontSize: 14, bold: true, color: C.accent6, valign: "middle" });
  s.addNotes("The AI does the hands-on work, people decide. Checks on real hardware are a separate step done by people.");

  s = content(SEC.ketsu, "4", "Next steps");
  [["Fix the 2 problems found", "BGP output and config lost on restart. Re-check with the same steps once merged"],
   ["Run route injection as CI scenarios", "Turn RIP / BGP / OSPF injection and checks into automated tests on every change"],
   ["Ingest routes and neighbors from hardware", "Build the design for reading real routing tables and OSPF neighbors over SNMP (real-device-ingest.md)"],
   ["Automate mixed-vendor tests", "Add today's hand-checked Si-R / Catalyst / APRESIA setup to the test scripts"]].forEach(([h, b], i) => {
    const y = 1.25 + i * 0.93;
    s.addShape(pres.shapes.OVAL, { x: 0.5, y: y + 0.05, w: 0.55, h: 0.55, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: "next number" });
    txt(s, String(i + 1), { x: 0.5, y: y + 0.05, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, h, { x: 1.3, y, w: 8.2, h: 0.36, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: 1.3, y: y + 0.37, w: 8.2, h: 0.42, fontSize: 12 });
  });
  s.addNotes("First, finish the fix PRs. Then put the injection checks we ran by hand into CI, so every change verifies route behaviour.");

  s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.ketsu });
  s.addText("Ask → check → fix", { placeholder: "title" });
  s.addText("The AI runs this loop inside the sandbox.\nAdding routes and breaking things costs nothing. Final calls and real hardware are for people.", { placeholder: "body" });
  ["1", "2", "3", "4"].forEach((k, i) => {
    s.addShape(pres.shapes.OVAL, { x: 0.6 + i * 0.62, y: 4.35, w: 0.48, h: 0.48, fill: { color: BADGE[k] === C.text2 ? C.accent5 : BADGE[k] }, line: { color: C.background1, width: 1 }, objectName: "chapter dot" });
    s.addText(k, { x: 0.6 + i * 0.62, y: 4.35, w: 0.48, h: 0.48, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  });
  s.addNotes("Summary: tell the AI to check topology and routing, and add routes with the route injector to see the reaction. Results and fixes come back as PRs; decisions and hardware checks stay with people.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("done");
})();
