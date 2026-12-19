// nirvana-lab のパワポで共有する見た目(色・書体・見出し帯・カード・番号丸・矢印・書き出し)。
// 基準は syslog-analyzer の docs/slides/usage-guide.ja.pptx(build_usage_guide_deck.js)。
// 基準は 13.33 x 7.5 インチ、ここの資料は 10 x 5.625 インチ(LAYOUT_16x9)なので、寸法は 0.75 倍にしている。
//
//   const S = require("./deck_style");
//   const C = S.palette(...);              // 色は全部 6 桁の hex で渡す(テーマ色の参照は使わない)
//   S.masters(pres, { foot: "資料の名前", font: "メイリオ" });   // 表紙・中身の 2 つのマスター
//   ...
//   await S.finish(pres, OUT, "テーマ名");  // テーマ色を書き、zip を PowerPoint が読める形に詰め直す
const fs = require("fs");

// 基準の色(build_usage_guide_deck.js の C と同じ)
const STD = {
  ink: "16202A", deep: "0E3B43", deep2: "12505A", paper: "FFFFFF", mist: "EEF4F4",
  amber: "F2A541", teal: "1F8A7E", red: "C8433F", blue: "2F6690", gray: "5F6B7A",
  line: "CFDCDC", mint: "D9F0EC", sand: "FCEBD2", rose: "F6DEDD", sky: "DBE8F3",
  brown: "8A5A12", slate: "3D5560", wine: "7A3330", sub: "4D5B66", pale: "C9DCDC", green: "3ECF8E",
  // 白地に文字で使う緑(基準の green は濃い背景用なので、白地では暗めの緑にする)
  leaf: "2E8B57", foot: "8FB3B6",
};

// テーマ(theme1.xml)に書く色。既定の文字色・ノートの文字がここから決まる。
const THEME_COLORS = {
  dk1: STD.ink, lt1: STD.paper, dk2: STD.deep, lt2: STD.mist,
  accent1: STD.teal, accent2: STD.amber, accent3: STD.red, accent4: STD.blue,
  accent5: STD.gray, accent6: STD.pale, hlink: STD.teal, folHlink: STD.gray,
};

// pptxgenjs の SchemeColor と同じ名前で hex を返す。元の資料は C.text1 などで色を指していたので、
// 呼び出し側はそのままに、色だけを基準にそろえられる。
//   light: 白地の資料(text1 = 文字、background1 = 地)
//   dark : 黒地だった資料を白地に直すとき(text1 = 地、background1/2 = 文字)
// 黒地の資料には表紙のような濃い地のスライドも残るので、darkSlides に濃い地用の色を渡すと、
// trackMaster() で濃い地のマスターのスライドを作っている間だけ、そちらの色を返す。
const DARK_ON_DEEP = {
  text1: "0B2A30", text2: STD.deep2, background1: STD.paper, background2: STD.pale,
  accent1: "7FC9BD", accent2: STD.amber, accent3: "E8736F", accent4: "9CC0E0",
  accent5: STD.green, accent6: STD.foot,
};
function palette(kind, accents = {}, onDeep = {}) {
  const base = kind === "dark"
    ? { text1: STD.paper, text2: STD.mist, background1: STD.deep, background2: STD.ink }
    : { text1: STD.ink, text2: STD.deep, background1: STD.paper, background2: STD.mist };
  const light = Object.assign(base, {
    accent1: STD.teal, accent2: STD.amber, accent3: STD.red, accent4: STD.blue,
    accent5: STD.gray, accent6: STD.pale,
  }, accents);
  const deep = Object.assign({}, DARK_ON_DEEP, onDeep);
  let onDeepNow = false;
  const C = {};
  for (const k of Object.keys(light)) Object.defineProperty(C, k, { enumerable: true, get: () => (onDeepNow ? deep[k] : light[k]) });
  Object.defineProperty(C, "_setDeep", { value: (v) => { onDeepNow = v; } });
  return C;
}
// pres.addSlide を包み、濃い地のマスター(names)のスライドの間は C を濃い地用の色にする
function trackMaster(pres, C, names) {
  const add = pres.addSlide.bind(pres);
  pres.addSlide = (o = {}) => { C._setDeep(names.includes(o.masterName)); return add(o); };
}

// マスター 2 つ: 表紙(濃い地)と中身(白地・上に琥珀の帯・見出しは濃い青緑・下に資料名とページ番号)
function masters(pres, o) {
  const font = o.font || "メイリオ";
  const titleName = o.titleName || "DARK_TITLE";
  const contentName = o.contentName || "CONTENT";
  pres.defineSlideMaster({
    title: titleName,
    background: { color: STD.deep },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.52, y: o.titleY || 1.0, w: o.titleW || 6.2, h: 1.7, fontFace: font, fontSize: o.titleSize || 33, bold: true, color: STD.paper, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.52, y: (o.titleY || 1.0) + 1.85, w: o.titleW || 6.2, h: 1.2, fontFace: font, fontSize: 14, color: STD.pale, valign: "top", align: "left", margin: 0 }, text: "" } },
      { text: { text: o.foot || "", options: { x: 0.45, y: 5.29, w: 6, h: 0.22, fontFace: font, fontSize: 7.5, color: STD.foot, margin: 0 } } },
    ],
  });
  pres.defineSlideMaster({
    title: contentName,
    background: { color: STD.paper },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { rect: { x: 0, y: 0, w: 10, h: 0.09, fill: { color: STD.amber }, line: { color: STD.amber } } },
      { placeholder: { options: { name: "title", type: "title", x: 0.45, y: 0.22, w: o.contentTitleW || 9.1, h: 0.6, fontFace: font, fontSize: o.contentTitleSize || 21, bold: true, color: STD.deep, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: o.foot || "", options: { x: 0.45, y: 5.29, w: 6, h: 0.22, fontFace: font, fontSize: 7.5, color: STD.gray, margin: 0 } } },
    ],
    slideNumber: { x: 9.05, y: 5.29, w: 0.5, h: 0.22, fontFace: font, fontSize: 7.5, color: STD.gray, align: "right" },
  });
}

// 部品(基準の box・card・circleNum・arrow と同じ形)
function box(pres, s, x, y, w, h, fill, line, name) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.09, fill: { color: fill }, line: { color: line || fill, width: 0.75 }, objectName: name });
}
// 白い(または薄い)カード。color があれば上に色の帯を付ける
function card(pres, s, x, y, w, h, color, o = {}) {
  box(pres, s, x, y, w, h, o.fill || STD.paper, o.line || STD.line, o.name);
  if (color) s.addShape(pres.shapes.RECTANGLE, { x: x + 0.015, y: y + 0.015, w: w - 0.03, h: 0.075, fill: { color }, line: { color }, objectName: (o.name || "card") + " band" });
}
function circleNum(pres, s, n, x, y, d = 0.32, o = {}) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: STD.amber }, line: { color: STD.amber }, objectName: "number circle" });
  s.addText(String(n), { x, y, w: d, h: d, fontFace: o.font, fontSize: o.fontSize || Math.max(9, Math.round(d * 34)), bold: true, color: STD.ink, align: "center", valign: "middle", isTextBox: true, margin: 0 });
}
// 矢印。幅・高さが負の図形は PowerPoint が読み込めないので、左向き・上向きは反転で表す
function arrow(pres, s, x1, y1, x2, y2, color, o = {}) {
  s.addShape(pres.shapes.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.max(Math.abs(x2 - x1), 0.001), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color: color || STD.amber, width: o.width || 2.25, dashType: o.dash ? "dash" : "solid", endArrowType: "triangle" },
    objectName: o.name || "arrow",
  });
}

// ---- 書き出し ----
const SLOTS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];

function themeXml(xml, name) {
  const nm = String(name).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const scheme = `<a:clrScheme name="${nm}">` + SLOTS.map((k) => `<a:${k}><a:srgbClr val="${THEME_COLORS[k]}"/></a:${k}>`).join("") + "</a:clrScheme>";
  const out = xml.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => scheme)
    .replace(/(<a:(?:theme|fontScheme)\b[^>]*?\bname=")[^"]*"/g, (_, h) => `${h}${nm}"`);
  if (!out.includes(scheme)) throw new Error("theme1.xml に clrScheme がありません");
  return out;
}

// pptxgenjs 3.12 の素の出力は無圧縮でフォルダの項目を含み、[Content_Types].xml が先頭にない。
// PowerPoint が読み込めなかったことがあるので、[Content_Types].xml を先頭に、フォルダの項目なし・deflate で詰め直す。
// あわせて、大きさが負の図形・6 桁でない色が無いことを確かめる。
async function finish(pres, out, themeName) {
  const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
  const buf = await pres.write({ outputType: "nodebuffer" });
  const src = await JSZip.loadAsync(buf);
  const names = Object.keys(src.files).filter((n) => !src.files[n].dir);
  names.sort((a, b) => (a === "[Content_Types].xml" ? -1 : b === "[Content_Types].xml" ? 1 : 0));
  const zip = new JSZip();
  for (const n of names) {
    let data = await src.file(n).async("nodebuffer");
    if (n.endsWith(".xml") || n.endsWith(".rels")) {
      let x = data.toString("utf8");
      if (n === "ppt/theme/theme1.xml") x = themeXml(x, themeName || "Nirvana Lab");
      const neg = x.match(/<a:ext cx="-|<a:ext cx="\d+" cy="-/);
      if (neg && n.startsWith("ppt/slides/")) throw new Error(`${n}: 大きさがマイナスの図形があります`);
      const bad = x.match(/<a:srgbClr val="((?![0-9A-Fa-f]{6}")[^"]*)"/);
      if (bad) throw new Error(`${n}: 6 桁でない色 ${bad[1]}`);
      x = x.replaceAll('<c:crossesAt val="autoZero"/>', '<c:crosses val="autoZero"/>');
      data = Buffer.from(x, "utf8");
    }
    zip.file(n, data, { createFolders: false });
  }
  const outBuf = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE", compressionOptions: { level: 6 } });
  fs.writeFileSync(out, outBuf);
  console.log("wrote", out);
}

module.exports = { STD, THEME_COLORS, palette, trackMaster, masters, box, card, circleNum, arrow, finish };
