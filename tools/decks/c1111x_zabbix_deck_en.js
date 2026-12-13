const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require("/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js");

const THEME = {
  name: "Router Hosted Monitoring EN",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1A1F2B", lt1: "FFFFFF", dk2: "12304A", lt2: "EDF3F6",
    accent1: "D64545", accent2: "E39B2D", accent3: "1F8A7E",
    accent4: "2F6690", accent5: "6B7A8F", accent6: "9FD3EA",
    hlink: "1F8A7E", folHlink: "6B7A8F",
  },
};
const HEX = THEME.colors;
const OUT = process.argv[2] || "c1111x-zabbix-apphosting.en.pptx";
const MONO = "Courier New";
const FOOT = "Running monitoring inside the router";

async function icon(name, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title = "Running monitoring inside the router";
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
  const TAG = { "Confirmed": C.accent3, "Estimate": C.accent2, "Untested": C.accent1, "Unconfirmed": C.accent1 };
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
  const SEC = { bg: "Background: why inside the router", how: "How to build it", test: "Sandbox test", end: "Wrap-up" };

  // ===== 1 Title =====
  pres.addSection({ title: SEC.bg });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: SEC.bg });
  s.addText("Running monitoring\ninside the router", { placeholder: "title" });
  s.addText("A Zabbix agent on C1111X application hosting", { placeholder: "body" });
  s.addImage({ data: ic.net, x: 7.55, y: 1.45, w: 1.9, h: 1.9, objectName: "network icon" });
  txt(s, "From a sandbox test on Nirvana (a home-built network emulator)   December 2026", { x: 0.6, y: 4.5, w: 8, h: 0.35, fontSize: 12, color: C.background2, valign: "middle" });
  s.addNotes("The Cisco C1111X branch router has a feature called application hosting, which runs containers inside the router. Today I will talk about putting a Zabbix agent there, so that monitoring runs from inside the router. The material comes from a sandbox test on Nirvana, a network emulator I built, plus the package and procedure I prepared for real hardware. Up front: I have not yet built or installed it on a real router.");

  // ===== 2 Key messages =====
  s = content(SEC.bg, "Three takeaways");
  const km = [
    ["route", C.accent4, "You can put a watcher inside the router", "The \"X\" in C1111X marks the 8 GB model with application hosting. The agent runs as an IOx container"],
    ["flask", C.accent3, "The traffic flow works in the sandbox", "State was readable in both passive and active mode. Stopping the app cut it off; starting it brought it back"],
    ["warn", C.accent1, "Real hardware comes next", "The package and procedure are ready. Building, packaging and installing on IOx are not yet tested"],
  ];
  km.forEach(([k, col, h, b], i) => {
    const x = 0.5 + i * 3.08;
    card(s, x, 1.25, 2.84, 3.55, C.background2, "message card " + (i + 1));
    circleIcon(s, k, x + 0.25, 1.48, 0.7, col);
    txt(s, h, { x: x + 0.25, y: 2.35, w: 2.4, h: 0.8, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.25, y: 3.2, w: 2.4, h: 1.5, fontSize: 12.5, color: C.text1 });
  });
  s.addNotes("Three conclusions first. One: the X in C1111X marks the 8 GB model that supports application hosting, so a Zabbix agent can run as an IOx container. Two: in the sandbox, state was readable both in passive mode, where the server asks, and in active mode, where the agent sends. Stopping the app cut it off and starting it brought it back. Three: the package and procedure for real hardware are ready, but building and installing on a real router is still to come.");

  // ===== 3 Why =====
  s = content(SEC.bg, "Why put it inside the router");
  const why = [
    ["eye", "Check reachability from inside the branch", "The router becomes a place to test ping, ports and web responses from inside"],
    ["memory", "The 8 GB model has room for an app", "\"X\" means 8 GB DRAM with application hosting (Cisco 1000 Series ISR data sheet)"],
    ["server", "No extra monitoring box at the branch", "Even a small site can host the agent inside its one router (my inference)"],
  ];
  why.forEach(([k, h, b], i) => {
    const y = 1.2 + i * 1.2;
    circleIcon(s, k, 0.5, y + 0.05, 0.62, C.accent4);
    txt(s, h, { x: 1.32, y, w: 4.85, h: 0.38, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: 1.32, y: y + 0.42, w: 4.85, h: 0.6, fontSize: 12, color: C.text1 });
  });
  card(s, 6.45, 1.2, 3.05, 3.6, C.text2, "role split card");
  txt(s, "Split the roles", { x: 6.68, y: 1.35, w: 2.6, h: 0.4, fontSize: 14, bold: true, color: C.accent6, valign: "middle" });
  txt(s, [
    { text: "SNMP (Cisco IOS template)", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "The router's own CPU, interfaces and temperature, as before", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "Zabbix agent (inside the router)", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "Reachability as seen from inside the router", options: { color: C.background2 } },
  ], { x: 6.68, y: 1.85, w: 2.62, h: 2.0, fontSize: 12 });
  txt(s, "The CPU and memory a container sees are its own allocation, not the router's (estimate)", { x: 6.68, y: 3.85, w: 2.62, h: 0.8, fontSize: 10.5, color: C.accent2 });
  s.addNotes("Why inside the router? The main use is checking reachability from inside the branch: the router becomes a place to test ping, ports and web responses. The X model has 8 GB of DRAM and supports application hosting, so there is room. Not needing an extra monitoring box at the branch is another benefit, but that is my inference. The role split on the right matters: the router's own CPU, interfaces and temperature still come from SNMP. I expect the CPU and memory seen inside the container to be the container's allocation, not the router's. That is also untested on hardware.");

  // ===== 4 Architecture =====
  pres.addSection({ title: SEC.how });
  s = content(SEC.how, "The shape: only the agent goes on the router");
  card(s, 0.5, 1.45, 2.15, 1.7, C.text2, "zabbix server");
  circleIcon(s, "chart", 0.7, 1.62, 0.5, C.accent3);
  txt(s, "Zabbix server", { x: 1.27, y: 1.62, w: 1.36, h: 0.5, fontSize: 12.5, bold: true, color: C.background1, valign: "middle" });
  txt(s, "10.0.0.10 (example)\nOutside the router, on an internal server or VM", { x: 0.7, y: 2.22, w: 1.85, h: 0.85, fontSize: 11, color: C.background2 });
  txt(s, "Active 10051/tcp\nagent → server", { x: 2.72, y: 1.3, w: 1.9, h: 0.48, fontSize: 10.5, bold: true, color: C.accent3, align: "center" });
  arrow(s, 2.72, 1.9, 2.0, HEX.accent3, true, "active arrow");
  arrow(s, 2.72, 2.35, 2.0, HEX.accent5, false, "passive arrow");
  txt(s, "Passive 10050/tcp\nserver → agent\n(only if used)", { x: 2.72, y: 2.47, w: 1.9, h: 0.7, fontSize: 10.5, color: C.accent5, align: "center" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.75, y: 1.15, w: 4.75, h: 2.95, fill: { color: C.background2 }, line: { color: C.accent4, width: 1 }, rectRadius: 0.08, objectName: "c1111x box" });
  txt(s, "C1111X (IOS-XE)", { x: 4.92, y: 1.2, w: 3, h: 0.3, fontSize: 11, bold: true, color: C.accent4, valign: "middle" });
  card(s, 4.92, 1.6, 1.85, 0.95, C.accent4, "wan interface");
  txt(s, "Gi0/0/0 (WAN)\nip nat outside", { x: 5.04, y: 1.6, w: 1.65, h: 0.95, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  card(s, 4.92, 2.95, 1.85, 0.95, C.accent4, "virtual port group");
  txt(s, "VirtualPortGroup0\n192.168.35.1\nip nat inside", { x: 5.04, y: 2.95, w: 1.65, h: 0.95, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: 5.85, y: 2.55, w: 0, h: 0.4, line: { color: HEX.accent5, width: 1.5, dashType: "dash" }, objectName: "nat link" });
  txt(s, "NAT", { x: 5.95, y: 2.6, w: 0.6, h: 0.3, fontSize: 10, bold: true, color: C.accent5, valign: "middle" });
  arrow(s, 6.77, 3.42, 0.33, HEX.accent5, false, "vpg to app");
  card(s, 7.1, 1.6, 2.22, 2.3, C.accent3, "iox app");
  circleIcon(s, "box", 7.28, 1.75, 0.5, C.text2);
  txt(s, "IOx Docker app\nzbxagent", { x: 7.85, y: 1.72, w: 1.42, h: 0.6, fontSize: 11, bold: true, color: C.background1, valign: "middle" });
  txt(s, [
    { text: "eth0 192.168.35.2", options: { breakLine: true } },
    { text: "zabbix_agent2", options: { bold: true } },
  ], { x: 7.28, y: 2.5, w: 1.95, h: 0.7, fontSize: 11.5, color: C.background1 });
  txt(s, "Only the agent runs on the router", { x: 7.28, y: 3.25, w: 1.95, h: 0.55, fontSize: 10.5, color: C.background2 });
  card(s, 0.5, 4.3, 9.0, 0.7, C.text2, "nat note");
  txt(s, "The agent sits behind NAT, so make active checks (agent sends to server) the default. For passive checks, add a static NAT for 10050 or route 192.168.35.0/24 to the server", { x: 0.7, y: 4.3, w: 8.6, h: 0.7, fontSize: 12, color: C.background1, valign: "middle" });
  s.addNotes("Here is the overall shape. The Zabbix server stays outside the router, on an internal server or VM; only the agent goes on the router. Inside the router, VirtualPortGroup0 at 192.168.35.1 is the NAT inside, the WAN port Gi0/0/0 is the outside, and the container runs at 192.168.35.2. Because the agent is behind NAT, active checks, where the agent sends to the server, are the easy default. For passive checks, where the server asks the agent, add a static NAT for port 10050 or route the subnet. All addresses are examples.");

  // ===== 5 Pre-check =====
  s = content(SEC.how, "What to check first on the real router");
  const pre = [
    ["Is it the 8 GB model", "show version", "Memory size", "Confirmed"],
    ["IOS-XE release", "show version", "17.x preferred", "Estimate"],
    ["CPU architecture", "show version (Processor line)", "x86_64 or aarch64", "Unconfirmed"],
    ["Free hosting resources", "show app-hosting resource", "CPU, memory, storage", "Confirmed"],
    ["Does IOx run", "show iox-service", "Running after config", "Confirmed"],
  ];
  const tagFill = { "Confirmed": HEX.accent3, "Estimate": HEX.accent2, "Unconfirmed": HEX.accent1 };
  const preRows = [[th("What to check"), th("Command"), th("Look for"), th("Backed by docs")]];
  pre.forEach((r, i) => {
    const f = i % 2 ? td : tdz;
    preRows.push([f(r[0], { bold: true, color: C.text2 }), f(r[1], { fontFace: MONO, fontSize: 10 }), f(r[2]),
      { text: r[3], options: { fontSize: 10.5, bold: true, color: C.background1, fill: { color: tagFill[r[3]] }, align: "center", valign: "middle" } }]);
  });
  s.addTable(preRows, { x: 0.5, y: 1.15, w: 9.0, colW: [2.1, 2.9, 2.4, 1.6], rowH: 0.46, border: { type: "solid", pt: 0.5, color: "D5DCE6" }, objectName: "precheck table" });
  card(s, 0.5, 4.05, 9.0, 0.85, C.background2, "arch note");
  circleIcon(s, "microchip", 0.68, 4.19, 0.56, C.accent1);
  txt(s, "Cisco's public documents did not settle the C1111X CPU type (the ISR1100X is described as x86, but it is unclear whether the C1111X matches). Build both packages: the wrong one fails at install, which tells you the answer", { x: 1.42, y: 4.1, w: 7.95, h: 0.75, fontSize: 11, color: C.text1, valign: "middle" });
  s.addNotes("What to check first on the real router. Use show version for the memory size, the IOS-XE release and the CPU type. The right-hand column shows how far each point is backed by documents. I wrote that 17.x is preferred because I built the procedure from 17.x documents, so that is an estimate. The biggest unknown is the CPU type: Cisco's public documents did not settle it for the C1111X. So the build script makes both x86 and ARM packages, and the wrong one fails at install, which tells you which it is.");

  // ===== 6 Package build =====
  s = content(SEC.how, "Building the package: four steps on your PC");
  const steps = [
    ["Dockerfile", "A small Alpine image with zabbix-agent2 and tini. Home-built so its contents are easy to follow"],
    ["entrypoint.sh", "Builds the config file from environment variables (host name, server) and runs in the foreground"],
    ["build.sh", "Builds per CPU type with buildx, then docker save into rootfs.tar"],
    ["ioxclient", "Wraps it with package.yaml into package.tar"],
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
    { text: "You need", options: { bold: true, color: C.accent6, breakLine: true } },
    { text: "Docker (buildx) and ioxclient (from Cisco DevNet)", options: { color: C.background1, breakLine: true } },
    { text: "./build.sh x86_64 / ./build.sh aarch64", options: { color: C.background1, fontFace: MONO } },
  ], { x: 0.7, y: 3.85, w: 4.05, h: 0.95, fontSize: 11 });
  card(s, 5.1, 3.75, 4.4, 1.15, C.background2, "estimate card");
  tag(s, "Estimate", 5.28, 3.88);
  txt(s, "Resources are a small guess: cpu 500, memory 128 MB, disk 64 MB. Installing the docker save tar directly is unverified on the C1111X, so wrap it with ioxclient by default", { x: 6.25, y: 3.82, w: 3.1, h: 1.02, fontSize: 10.5, color: C.text1, valign: "middle" });
  s.addNotes("The package is built on your own PC. The Dockerfile is just Alpine with zabbix-agent2 and tini; I built my own rather than using the official image because its contents are easier to follow. entrypoint.sh reads the host name and server address from environment variables, writes the config file and runs the agent in the foreground. build.sh builds for each CPU type with buildx, saves it with docker save, and ioxclient wraps it into package.tar. The package.yaml format follows the example in Cisco's IOx packaging guide. The resource figures are a small estimate and may need adjusting on hardware.");

  // ===== 7 IOS-XE config =====
  s = content(SEC.how, "IOS-XE config: VirtualPortGroup and the app definition");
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
    ["Confirmed", "iox, VirtualPortGroup, app-vnic gateway0 and the resource lines use the same syntax as Cisco DevNet's IR1101 guide"],
    ["Estimate", "ISR 1000 uses the same VirtualPortGroup approach. On a real router the last line is three lines: cpu, memory, vcpu"],
    ["Estimate", "Whether run-opts -e passes environment variables on the C1111X is unverified. If not, set ENV in the Dockerfile and rebuild"],
  ];
  notes7.forEach(([t, b], i) => {
    const y = 1.2 + i * 1.25;
    tag(s, t, 5.9, y);
    txt(s, b, { x: 5.9, y: y + 0.38, w: 3.6, h: 0.8, fontSize: 11, color: C.text1 });
  });
  s.addNotes("The IOS-XE configuration. Enable iox, make VirtualPortGroup0 the inside network for the app, and use app-hosting to define the app's address, default gateway and resources. This syntax matches Cisco DevNet's IR1101 guide, which I checked. I expect the ISR 1000 to use the same approach, but that is an estimate. run-opts follows the Catalyst 9000 documentation: up to 235 characters per line, and after a change you must stop, deactivate, activate and start again. Whether -e passes environment variables on the C1111X is unverified; if it does not, write them into the Dockerfile and rebuild. The long line is shortened on the slide; the exact config is in the procedure.");

  // ===== 8 Lifecycle =====
  s = content(SEC.how, "Install and run: three states");
  card(s, 0.5, 1.3, 1.75, 1.5, C.background2, "copy step");
  circleIcon(s, "terminal", 0.68, 1.45, 0.48, C.accent5);
  txt(s, "Copy to\nbootflash:", { x: 0.68, y: 2.0, w: 1.5, h: 0.65, fontSize: 12, bold: true, color: C.text2 });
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
  tag(s, "Confirmed", 6.48, 3.3);
  txt(s, [
    { text: "show app-hosting list", options: { fontFace: MONO, bold: true, color: C.text2, breakLine: true } },
    { text: "Started once it shows RUNNING. To remove, reverse the order: stop → deactivate → uninstall", options: { color: C.text1 } },
  ], { x: 6.48, y: 3.72, w: 2.88, h: 1.1, fontSize: 11 });
  s.addNotes("Installing and running. Copy package.tar to bootflash with scp, then install, activate and start. The state moves from DEPLOYED to ACTIVATED to RUNNING, and once show app-hosting list shows RUNNING, it has started. To remove it, reverse the order: stop, deactivate, uninstall. This state flow is confirmed in Cisco's documentation.");

  // ===== 9 Sandbox method =====
  pres.addSection({ title: SEC.test });
  s = content(SEC.test, "How the sandbox test worked");
  const sb = [
    ["route", C.accent4, "Router: Nirvana", "Added C1111X-style app-hosting config to my emulator to reproduce the IOS-XE side (PR #72, merged 2026-12-12)"],
    ["heart", C.accent3, "Agent: a real Zabbix 7.0.6", "A C zabbix_agentd built from source, listening on 192.168.35.2 and tied to app-hosting start and stop"],
    ["chart", C.accent2, "Server: zabbix_get and a small listener", "Passive checks via zabbix_get; active checks via a listener on 10051 that hands out items and takes values"],
  ];
  sb.forEach(([k, col, h, b], i) => {
    const y = 1.2 + i * 1.22;
    circleIcon(s, k, 0.5, y + 0.05, 0.62, col);
    txt(s, h, { x: 1.32, y, w: 4.85, h: 0.38, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
    txt(s, b, { x: 1.32, y: y + 0.42, w: 4.85, h: 0.72, fontSize: 11.5, color: C.text1 });
  });
  card(s, 6.5, 1.2, 3.0, 3.65, C.text2, "substitutes card");
  txt(s, "Stand-ins for real gear", { x: 6.7, y: 1.33, w: 2.65, h: 0.4, fontSize: 13, bold: true, color: C.accent6, valign: "middle" });
  const subs = [["IOS-XE and IOx", "Nirvana"], ["IOx container", "A real agent"], ["Zabbix server", "zabbix_get and a listener"]];
  subs.forEach(([a, b], i) => {
    const y = 1.85 + i * 0.75;
    txt(s, a, { x: 6.7, y, w: 2.65, h: 0.3, fontSize: 11, color: C.background2 });
    txt(s, "→ " + b, { x: 6.7, y: y + 0.3, w: 2.65, h: 0.32, fontSize: 11.5, bold: true, color: C.background1 });
  });
  txt(s, "The C agent and agent2 differ in code but speak the same protocol", { x: 6.7, y: 4.15, w: 2.65, h: 0.6, fontSize: 10.5, color: C.accent2 });
  s.addNotes("How the sandbox test worked. The sandbox has neither Docker nor real IOx, so I replaced three roles. The router is Nirvana, my emulator, which I extended to accept C1111X-style app-hosting config; that change was merged on December 12. In place of the container, I ran a real Zabbix agent 7.0.6 built from the GitHub source at the app's address, 192.168.35.2, and tied it to start and stop on the emulator. It is the C zabbix_agentd, which differs in code from the agent2 used on hardware, but speaks the same protocol to the server. The server role was zabbix_get for passive checks and a small listener on port 10051 for active checks.");

  // ===== 10 Results =====
  s = content(SEC.test, "Results: it answered, refused, and went quiet when stopped");
  const res = [
    ["Read state (passive)", "agent.ping / agent.version / agent.hostname", "1 / 7.0.6 / C1111X-zbxagent"],
    ["Uptime, load, memory", "system.uptime and others", "Values returned (the sandbox's own)"],
    ["Unallowed source", "agent.ping from 127.0.0.1", "Refused with an empty reply (as expected)"],
    ["Send (active)", "Agent names itself, fetches its item list", "Sends values every 5 s; 12 received"],
    ["Stop the app", "app-hosting stop → agent.ping", "cannot connect (as expected)"],
    ["Start again", "app-hosting start → agent.ping", "Back to 1"],
  ];
  const resRows = [[th("What we checked"), th("What we did"), th("Result"), th("")]];
  res.forEach((r, i) => {
    const f = i % 2 ? td : tdz;
    resRows.push([f(r[0], { bold: true, color: C.text2 }), f(r[1], { fontSize: 10 }), f(r[2]),
      { text: "OK", options: { fontSize: 10.5, bold: true, color: C.background1, fill: { color: HEX.accent3 }, align: "center", valign: "middle" } }]);
  });
  s.addTable(resRows, { x: 0.5, y: 1.15, w: 9.0, colW: [2.0, 3.25, 3.1, 0.65], rowH: 0.46, border: { type: "solid", pt: 0.5, color: "D5DCE6" }, objectName: "results table" });
  card(s, 0.5, 4.45, 9.0, 0.5, C.background2, "results note");
  txt(s, "The CPU and memory figures came from the sandbox machine, not a router (test record of 2026-12-12)", { x: 0.7, y: 4.45, w: 8.6, h: 0.5, fontSize: 10.5, color: C.accent5, valign: "middle" });
  s.addNotes("The results. In passive mode, agent.ping returned 1, the version was 7.0.6 and the host name matched the config; uptime, CPU load and memory came back too. Asking from a source that was not allowed got an empty reply, which is the expected refusal. In active mode, the agent named itself C1111X-zbxagent, fetched its item list and sent values every five seconds. Finally, app-hosting stop made it unreachable and start brought it back. Note that the CPU and memory figures came from the sandbox machine, not from a router.");

  // ===== 11 Not yet verified =====
  s = content(SEC.test, "What is not yet verified");
  const todo = [
    ["Untested", "Building the container, packaging with ioxclient, installing on IOx"],
    ["Unconfirmed", "Whether the C1111X CPU is x86_64 or aarch64"],
    ["Estimate", "Whether run-opts -e passes environment variables"],
    ["Estimate", "Whether cpu 500, memory 128 MB, disk 64 MB is enough"],
    ["Estimate", "That the container sees only its own CPU and memory"],
    ["Estimate", "Zabbix 7.0 template name (Linux by Zabbix agent active)"],
  ];
  todo.forEach(([t, b], i) => {
    const y = 1.18 + i * 0.6;
    tag(s, t, 0.5, y + 0.08, 1.05, 0.32);
    txt(s, b, { x: 1.75, y, w: 4.45, h: 0.48, fontSize: 12, color: C.text1, valign: "middle" });
  });
  card(s, 6.45, 1.2, 3.05, 3.6, C.background2, "verified card");
  circleIcon(s, "check", 6.65, 1.36, 0.5, C.accent3);
  txt(s, "What is verified", { x: 7.27, y: 1.36, w: 2.1, h: 0.5, fontSize: 14, bold: true, color: C.text2, valign: "middle" });
  txt(s, [
    { text: "\"X\" = 8 GB with application hosting (data sheet)", options: { bullet: true, breakLine: true } },
    { text: "Config syntax and the state flow (Cisco docs)", options: { bullet: true, breakLine: true } },
    { text: "Zabbix traffic, refusal, stop and restart (sandbox)", options: { bullet: true } },
  ], { x: 6.65, y: 2.05, w: 2.7, h: 2.6, fontSize: 11.5, color: C.text1, paraSpaceAfter: 8 });
  s.addNotes("To be honest about the gaps: the biggest is that building the container, packaging it with ioxclient and installing it on IOx are untested. The CPU type is unconfirmed. Whether run-opts passes environment variables, whether the resource estimate is enough, whether the container sees only its own values, and the Zabbix 7.0 template name are estimates built from documents. What is verified is on the right: the model and config syntax from Cisco documents, and the Zabbix behavior in the sandbox.");

  // ===== 12 Next steps (dark) =====
  pres.addSection({ title: SEC.end });
  s = pres.addSlide({ sectionTitle: SEC.end });
  s.background = { color: HEX.dk2 };
  txt(s, "Order of steps on a real router", { x: 0.5, y: 0.35, w: 9.0, h: 0.6, fontSize: 26, bold: true, color: C.background1, valign: "middle" });
  const nx = [
    ["Check with show version", "Memory, IOS-XE release, CPU type"],
    ["Build and install the package", "The wrong CPU type fails at install, so you can tell"],
    ["Confirm RUNNING", "show app-hosting list and detail"],
    ["Ask from the server", "Does zabbix_get return 1 for agent.ping"],
    ["Register the host in Zabbix", "Host name must match ZBX_HOSTNAME exactly"],
  ];
  nx.forEach(([h, b], i) => {
    const y = 1.15 + i * 0.75;
    num(s, i + 1, 0.5, y + 0.05, 0.5, C.accent3, 16);
    txt(s, h, { x: 1.18, y, w: 4.3, h: 0.34, fontSize: 14, bold: true, color: C.background1, valign: "middle" });
    txt(s, b, { x: 1.18, y: y + 0.34, w: 4.3, h: 0.32, fontSize: 11.5, color: C.accent6, valign: "middle" });
  });
  card(s, 5.85, 1.15, 3.65, 3.6, "1F4463", "trouble card");
  circleIcon(s, "tools", 6.05, 1.3, 0.5, C.accent2);
  txt(s, "If something goes wrong", { x: 6.68, y: 1.3, w: 2.7, h: 0.5, fontSize: 14, bold: true, color: C.accent2, valign: "middle" });
  txt(s, [
    { text: "Empty reply, \"access permissions\"", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "ZBX_SERVER_HOST lacks the asking IP", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "cannot connect", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "App not RUNNING, or NAT or an ACL blocks 10050", options: { color: C.background2, breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "-e has no effect", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "Set ENV in the Dockerfile and rebuild", options: { color: C.background2 } },
  ], { x: 6.05, y: 1.95, w: 3.25, h: 2.7, fontSize: 11.5 });
  txt(s, "The full procedure, IOS-XE config example and package files (Dockerfile and others) are kept separately", { x: 0.5, y: 4.95, w: 9.0, h: 0.3, fontSize: 10, color: C.background2 });
  s.addNotes("Finally, the order of steps on a real router. First check memory, release and CPU type with show version. Then build and install the package; if the CPU type is unknown, build both, and the wrong one fails at install. Once it is RUNNING, ask from the server with zabbix_get and check that agent.ping returns 1, then register the host in Zabbix. Active checks match on host name, so it must be exactly the same as ZBX_HOSTNAME. The right side lists what to look at when something goes wrong. The procedure, config example and package files are kept separately.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
