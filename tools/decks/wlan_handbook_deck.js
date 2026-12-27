// 無線LAN導入ハンドブック(docs/wlan-handbook)を、横向き 16:9 のスライドにする。
//   npm i pptxgenjs
//   node tools/decks/wlan_handbook_deck.js ja docs/slides/wlan-handbook.pptx
//   node tools/decks/wlan_handbook_deck.js en docs/slides/wlan-handbook.en.pptx
// 日本語は docs/wlan-handbook/*.md、英語は tools/decks/wlan-handbook/en/*.md を読む。
// 章の順番は README.md の目次の順。章を足したら目次に足せば、スライドにも入る。
// 図は docs/wlan-handbook/images/*.svg(rect・line・text だけでできている)を、
// スライドの図形と文字に描き直す。英語の図の文字は tools/decks/wlan-handbook/svg-text.en.json。
// 第3引数で、日本語の原稿と図のフォルダを変えられる(まだ main に入っていない章を試すとき)。
// 見た目は syslog-analyzer の使い方デッキ(docs/slides/build_usage_guide_deck.js)に合わせる。
"use strict";
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const LANG = process.argv[2] === "en" ? "en" : "ja";
const OUT = process.argv[3] || (LANG === "en" ? "wlan-handbook.en.pptx" : "wlan-handbook.pptx");
const ROOT = path.resolve(__dirname, "..", "..");
const JA_DIR = process.argv[4] ? path.resolve(process.argv[4]) : path.join(ROOT, "docs", "wlan-handbook");
const SRC = LANG === "en" ? path.join(__dirname, "wlan-handbook", "en") : JA_DIR;
const IMG = path.join(JA_DIR, "images");
const SVG_EN = LANG === "en"
  ? JSON.parse(fs.readFileSync(path.join(__dirname, "wlan-handbook", "svg-text.en.json"), "utf8"))
  : null;

const C = {
  ink: "16202A", deep: "0E3B43", deep2: "12505A", paper: "FFFFFF", mist: "EEF4F4",
  amber: "F2A541", teal: "1F8A7E", red: "C8433F", blue: "2F6690", gray: "5F6B7A",
  line: "CFDCDC", mint: "D9F0EC", sand: "FCEBD2", rose: "F6DEDD", sky: "DBE8F3",
  brown: "8A5A12", slate: "3D5560", sub: "4D5B66", pale: "C9DCDC",
};
const F = "メイリオ";
const MONO = "Consolas";
const W = 13.333;
const X0 = 0.6, XW = W - 1.2;          // 本文の左端と幅
const Y0 = 1.5, YMAX = 6.85;           // 本文の上端と下端
const T = {
  ja: {
    cont: "(続き)", toc: "目次", fig: /^図[::]\s*/, partPrefix: "",
    tocLead: "章の順番は導入の順。番号の章は、どこから読んでも分かるように書いています。",
    coverNote: "2026年12月 ・ 横向き 16:9 のスライド版",
    aboutTitle: "このハンドブックについて",
  },
  en: {
    cont: "(cont.)", toc: "Contents", fig: /^Figure[::]\s*/, partPrefix: "",
    tocLead: "Chapters follow the order of a deployment. Each chapter can be read on its own.",
    coverNote: "December 2026 ・ Landscape 16:9 slide edition",
    aboutTitle: "About this handbook",
  },
}[LANG];

// ---------- 文字の幅と行数の見積もり ----------
function chW(ch) {
  const c = ch.codePointAt(0);
  if (c >= 0x2e80 || (c >= 0x2190 && c <= 0x21ff) || (c >= 0x2460 && c <= 0x24ff) || (c >= 0x25a0 && c <= 0x27bf)) return 1.0;
  if (ch === " ") return 0.3;
  if ("mwMW@%".includes(ch)) return 0.88;
  if (/[A-Z]/.test(ch)) return 0.68;
  if (/[a-z0-9]/.test(ch)) return 0.58;
  if (/[.,:;'!|ilj()\[\]]/.test(ch)) return 0.34;
  return 0.6;
}
function em(s) { let w = 0; for (const ch of s) w += chW(ch); return w; }
// 欧文は単語ごと、和文は1字ごとに折り返すとみなして行数を数える
function countLines(text, fsz, w) {
  const per = Math.max(4, ((w - 0.12) * 72) / fsz) * 0.96;
  let lines = 0;
  for (const para of String(text).split("\n")) {
    const toks = para.match(/[\u2e80-\uffff]|[^\s\u2e80-\uffff]+|\s+/g) || [""];
    let cur = 0, n = 1;
    for (const t of toks) {
      const tw = em(t);
      if (cur + tw > per && cur > 0) {
        n++;
        cur = /^\s+$/.test(t) ? 0 : tw;
        while (cur > per) { n++; cur -= per; }
      } else cur += tw;
    }
    lines += n;
  }
  return lines;
}
const LS = 1.38; // 行送り(文字の大きさの倍率)。テキストボックスは固定の行送りにする

// ---------- Markdown の読み込み ----------
function parseInline(s) {
  const out = [];
  const re = /\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)]+)\)|`([^`]+)`/g;
  let last = 0, m;
  const push = (text, o = {}) => { if (text) out.push(Object.assign({ text }, o)); };
  while ((m = re.exec(s))) {
    push(s.slice(last, m.index));
    if (m[1] !== undefined) parseInline(m[1]).forEach((r) => out.push(Object.assign(r, { bold: true })));
    else if (m[2] !== undefined) parseInline(m[2]).forEach((r) => out.push(Object.assign(r, { url: m[3] })));
    else push(m[4], { code: true });
    last = re.lastIndex;
  }
  push(s.slice(last));
  return out;
}
const plain = (inl) => inl.map((r) => r.text).join("");

function parseBlocks(lines) {
  const blocks = [];
  let i = 0;
  const isTable = (l) => /^\s*\|/.test(l);
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)$/))) { blocks.push({ t: "h", level: m[1].length, text: m[2].trim() }); i++; continue; }
    if (/^---+\s*$/.test(l)) { blocks.push({ t: "hr" }); i++; continue; }
    if ((m = l.match(/^!\[([^\]]*)\]\(([^)]+)\)/))) { blocks.push({ t: "img", alt: m[1], src: m[2] }); i++; continue; }
    if (/^\*[^*].*\*\s*$/.test(l) && blocks.length && blocks[blocks.length - 1].t === "img") {
      blocks[blocks.length - 1].caption = l.trim().replace(/^\*|\*$/g, "").replace(T.fig, "");
      i++; continue;
    }
    if (isTable(l)) {
      const rows = [];
      while (i < lines.length && isTable(lines[i])) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells.map(parseInline));
        i++;
      }
      blocks.push({ t: "table", head: rows[0], rows: rows.slice(1) });
      continue;
    }
    if (/^>/.test(l)) {
      const inner = [];
      while (i < lines.length && /^>/.test(lines[i])) { inner.push(lines[i].replace(/^>\s?/, "")); i++; }
      blocks.push({ t: "quote", blocks: parseBlocks(inner) });
      continue;
    }
    if ((m = l.match(/^\s*(-|\*|\d+\.)\s+(.*)$/))) {
      const ordered = /\d/.test(m[1]);
      const items = [];
      const start = ordered ? parseInt(m[1], 10) : 1;
      while (i < lines.length && (m = lines[i].match(/^\s*(-|\*|\d+\.)\s+(.*)$/))) { items.push(parseInline(m[2])); i++; }
      blocks.push({ t: "list", ordered, start, items });
      continue;
    }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|>|!\[|\s*\||---|\s*(-|\*|\d+\.)\s)/.test(lines[i])) { buf.push(lines[i].trim()); i++; }
    if (!buf.length) { buf.push(l.trim()); i++; }
    const text = buf.join(LANG === "en" ? " " : "");
    // 章の下の「前の章 | 目次 | 次の章」は使わない
    if (/\]\(README\.md\)/.test(text)) continue;
    blocks.push({ t: "p", inl: parseInline(text) });
  }
  return blocks;
}
function readMd(file) {
  return parseBlocks(fs.readFileSync(path.join(SRC, file), "utf8").replace(/\r/g, "").split("\n"));
}

// ---------- 見出しの分解 ----------
const PREFIX = LANG === "ja"
  ? /^(序章|第[0-9０-９]+章(?:の[0-9０-９]+)?|実習|付録[A-ZＡ-Ｚ])\s*(.*)$/
  : /^(Introduction|Chapter [0-9][\w.-]*|Exercise|Appendix [A-Z])\s*:?\s*(.*)$/;
function splitH1(h1) {
  const m = h1.match(PREFIX);
  return m ? { prefix: m[1], head: m[2] } : { prefix: "", head: h1 };
}

// ---------- スライドの土台 ----------
const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pptx.theme = { headFontFace: F, bodyFontFace: F };
let page = 0;
let DECK = "";

function fitTitle(title, w, sizes) {
  for (const s of sizes) if ((em(title) * s) / 72 <= w * 0.97) return { size: s, lines: 1 };
  const s2 = sizes[sizes.length - 1];
  return { size: s2, lines: countLines(title, s2, w + 0.12) };
}
function base(label, title, opt = {}) {
  const s = pptx.addSlide();
  page++;
  const dark = !!opt.dark;
  s.background = { color: dark ? C.deep : C.paper };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
  if (label) s.addText(label, { x: X0, y: 0.24, w: XW, h: 0.3, fontFace: F, fontSize: 12, bold: true, color: dark ? C.amber : C.teal, margin: 0 });
  if (title) {
    const ft = fitTitle(title, XW, [26, 24, 22, 20]);
    const two = ft.lines > 1;
    s.addText(title, {
      x: X0, y: two ? 0.52 : 0.58, w: XW, h: two ? 0.9 : 0.62, fontFace: F, fontSize: two ? 19 : ft.size,
      bold: true, color: dark ? C.paper : C.deep, margin: 0, valign: "top", lineSpacing: Math.round((two ? 19 : ft.size) * 1.22),
    });
  }
  s.addText(DECK + (label ? ` ・ ${label}` : ""), { x: X0, y: 7.05, w: 9, h: 0.3, fontFace: F, fontSize: 10, color: dark ? "8FB3B6" : C.gray, margin: 0 });
  s.addText(String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontFace: F, fontSize: 10, color: dark ? "8FB3B6" : C.gray, align: "right", margin: 0 });
  return s;
}
function box(s, x, y, w, h, fill, line) {
  s.addShape(pptx.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: line || fill, width: 1 } });
}

// 文字の部分(太字・リンク・コード)を pptxgenjs の形にする
function runs(inl, o) {
  return inl.map((r) => {
    const op = Object.assign({}, o);
    if (r.bold) op.bold = true;
    if (r.code) { op.fontFace = MONO; op.color = C.deep2; }
    if (r.url && /^https?:\/\//.test(r.url)) op.hyperlink = { url: r.url };
    return { text: r.text, options: op };
  });
}

// ---------- 本文の部品: 高さの見積もりと描画 ----------
const SIZES = { p: 15, list: 14.5, quote: 13 };
function sizeFor(item, w) {
  const narrow = w < 8;
  if (item.t === "p") return item.size || (narrow ? 14 : SIZES.p);
  if (item.t === "list") return item.size || (narrow ? 13.5 : SIZES.list);
  return item.size || SIZES.quote;
}
function measure(item, w) {
  const fz = sizeFor(item, w);
  const lh = (fz * LS) / 72;
  if (item.t === "p") return countLines(plain(item.inl), fz, w) * lh + 0.16;
  if (item.t === "list") {
    const ind = 0.32;
    return item.items.reduce((a, it) => a + countLines(plain(it), fz, w - ind) * lh, 0) + 0.04 * item.items.length + 0.16;
  }
  if (item.t === "quote") {
    return item.blocks.reduce((a, b) => a + measure(Object.assign({}, b, { size: fz }), w - 0.45), 0) + 0.22;
  }
  if (item.t === "h") return countLines(item.text, 15, w) * (15 * LS) / 72 + 0.1;
  return 0;
}
function draw(s, item, x, y, w, color) {
  const fz = sizeFor(item, w);
  const h = measure(item, w);
  const base0 = { fontFace: F, fontSize: fz, color: color || C.ink, lineSpacing: Math.round(fz * LS) };
  if (item.t === "p") {
    s.addText(runs(item.inl, base0), { x, y, w, h: h - 0.1, margin: 0, valign: "top", fit: "none" });
  } else if (item.t === "h") {
    s.addText(item.text, { x, y, w, h: h - 0.05, fontFace: F, fontSize: 15, bold: true, color: C.deep, margin: 0, valign: "top", lineSpacing: Math.round(15 * LS) });
  } else if (item.t === "list") {
    const arr = [];
    item.items.forEach((it, k) => {
      const rr = runs(it, Object.assign({}, base0, { paraSpaceAfter: 3 }));
      if (item.ordered) rr.unshift({ text: `${item.start + k}. `, options: Object.assign({}, base0, { bold: true, color: C.teal, paraSpaceAfter: 3, indentLevel: 0 }) });
      else rr[0].options = Object.assign({}, rr[0].options, { bullet: { indent: 16 } });
      if (k < item.items.length - 1) rr[rr.length - 1].options.breakLine = true;
      arr.push(...rr);
    });
    s.addText(arr, { x, y, w, h: h - 0.1, margin: 0, valign: "top", fit: "none" });
  } else if (item.t === "quote") {
    box(s, x, y, w, h - 0.06, C.sand, C.sand);
    s.addShape(pptx.ShapeType.rect, { x, y, w: 0.08, h: h - 0.06, fill: { color: C.amber }, line: { color: C.amber } });
    let yy = y + 0.1;
    item.blocks.forEach((b) => {
      const bb = Object.assign({}, b, { size: fz });
      draw(s, bb, x + 0.25, yy, w - 0.45, C.ink);
      yy += measure(bb, w - 0.45);
    });
  }
  return h;
}
// 1枚に入らないときに分ける(箇条書きは項目ごと、囲みは中身ごと)
function split(item, w, avail) {
  if (item.t === "list" && item.items.length > 1) {
    for (let n = item.items.length - 1; n >= 1; n--) {
      const head = Object.assign({}, item, { items: item.items.slice(0, n) });
      if (measure(head, w) <= avail) return [head, Object.assign({}, item, { items: item.items.slice(n), start: item.start + n })];
    }
  }
  if (item.t === "quote") {
    const bs = item.blocks;
    for (let n = bs.length; n >= 1; n--) {
      const head = Object.assign({}, item, { blocks: bs.slice(0, n) });
      if (measure(head, w) <= avail) return n < bs.length ? [head, Object.assign({}, item, { blocks: bs.slice(n) })] : [head, null];
      const last = bs[n - 1];
      if (last.t === "list" && last.items.length > 1) {
        const sp = split(Object.assign({}, last, { size: sizeFor(item, w) }), w - 0.45, avail - measure(Object.assign({}, item, { blocks: bs.slice(0, n - 1) }), w) + 0.0);
        if (sp) {
          const hd = Object.assign({}, item, { blocks: bs.slice(0, n - 1).concat([sp[0]]) });
          const tl = Object.assign({}, item, { blocks: [sp[1]].concat(bs.slice(n)) });
          if (measure(hd, w) <= avail) return [hd, tl];
        }
      }
    }
  }
  return null;
}

// ---------- 表 ----------
function colWidths(tbl, w, fz) {
  const all = [tbl.head].concat(tbl.rows);
  const n = tbl.head.length;
  const weights = [];
  const minW = [];
  for (let c = 0; c < n; c++) {
    const lens = all.map((r) => em(plain(r[c] || [])));
    const mx = Math.max(...lens), avg = lens.reduce((a, b) => a + b, 0) / lens.length;
    weights.push(Math.max(3.5, 0.55 * Math.min(mx, 34) + 0.45 * avg));
    const longest = Math.max(...all.map((r) => Math.max(0, ...(plain(r[c] || []).match(/[^\s\u2e80-\uffff]+/g) || [""]).map(em))));
    const headW = em(plain(tbl.head[c] || []));
    minW.push(Math.min(w / n * 1.4, (Math.max(longest, Math.min(headW, 8)) * fz) / 72 + 0.2));
  }
  const sum = weights.reduce((a, b) => a + b, 0);
  let cw = weights.map((x) => (x / sum) * w);
  for (let k = 0; k < 4; k++) {
    let extra = 0, free = 0;
    cw = cw.map((x, i) => { if (x < minW[i]) { extra += minW[i] - x; return minW[i]; } free += x; return x; });
    if (extra < 0.001) break;
    cw = cw.map((x, i) => (x > minW[i] + 0.001 ? x - (extra * x) / free : x));
  }
  return cw;
}
function rowH(row, cw, fz) {
  const lh = (fz * 1.32) / 72;
  return Math.max(...row.map((cell, i) => countLines(plain(cell || []), fz, cw[i] - 0.06))) * lh + 0.13;
}
function pagesOf(l) {
  let pages = 1, y = l.hh;
  for (const h of l.rh) { if (y + h > YMAX - Y0 && y > l.hh) { pages++; y = l.hh; } y += h; }
  return { pages, last: y };
}
function tableLayout(tbl, w) {
  const n = tbl.head.length;
  let fz = n >= 5 ? 11 : n >= 4 ? 11.5 : 12.5;
  const mk = (f) => { const cw = colWidths(tbl, w, f); return { fz: f, cw, hh: rowH(tbl.head, cw, f), rh: tbl.rows.map((r) => rowH(r, cw, f)) }; };
  let lay = mk(fz);
  while (Math.max(lay.hh, ...lay.rh) + lay.hh > YMAX - Y0 && fz > 9) { fz -= 0.5; lay = mk(fz); }
  // 最後のページが少しだけになるなら、字を少し小さくして減らす
  const p0 = pagesOf(lay);
  if (p0.pages > 1 && p0.last < 1.6) {
    for (let f = fz - 0.5; f >= fz - 1.5 && f >= 9; f -= 0.5) {
      const l2 = mk(f);
      if (pagesOf(l2).pages < p0.pages) return l2;
    }
  }
  return lay;
}
function drawTable(s, tbl, lay, idx, x, y) {
  const cell = (inl, o) => ({ text: runs(inl.length ? inl : [{ text: "" }], { fontFace: F, fontSize: lay.fz, color: o.color || C.ink, lineSpacing: Math.round(lay.fz * 1.32 * 10) / 10 }), options: o });
  const rows = [tbl.head.map((c) => cell(c, { bold: true, color: C.paper, fill: { color: C.deep2 }, valign: "middle" }))];
  idx.forEach((ri, k) => {
    rows.push(tbl.rows[ri].map((c) => cell(c || [], { fill: { color: k % 2 ? C.mist : C.paper }, valign: "top" })));
  });
  s.addTable(rows, {
    x, y, w: lay.cw.reduce((a, b) => a + b, 0), colW: lay.cw, rowH: [lay.hh].concat(idx.map((i) => lay.rh[i])),
    fontFace: F, fontSize: lay.fz, border: { type: "solid", pt: 0.75, color: C.line }, margin: 4, autoPage: false,
  });
  return lay.hh + idx.reduce((a, i) => a + lay.rh[i], 0);
}

// ---------- 図(SVG をスライドの図形に描き直す) ----------
const TXT = {
  bt: { fs: 15, bold: true, color: "14201C" }, bl: { fs: 13, color: "14201C" },
  lc: { fs: 12.5, bold: true, color: "00695A" }, lk: { fs: 12.5, color: "4D5C56" }, ns: { fs: 12.5, color: "4D5C56" },
  tt: { fs: 12, color: "14201C" }, gt: { fs: 12, color: "14201C" }, at: { fs: 12, color: "14201C" },
};
const BOXFILL = { cloud: "E3F0FB", ctrl: "E6F5C8", sw: "EEF1F3", ap: "FFF3E6", lic: "FFE8E4", ok: "DFF3E8", ng: "FFD9D2", q: "EEF1F3" };
function attrs(s) { const o = {}; s.replace(/([\w-]+)="([^"]*)"/g, (_, k, v) => { o[k] = v; }); return o; }
function unesc(s) { return s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&"); }
function svgSize(file) {
  const t = fs.readFileSync(path.join(IMG, file), "utf8");
  const m = t.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  return { vw: +m[1], vh: +m[2], t };
}
function drawSvg(s, file, x, y, maxW, maxH) {
  const { vw, vh, t } = svgSize(file);
  const sc = Math.min(maxW / vw, maxH / vh);
  const tr = SVG_EN ? SVG_EN[file] || {} : null;
  const els = [];
  // <rect .../> と <rect ...></rect> のどちらの書き方もある
  t.replace(/<(rect|line)\b([^>]*?)\/?>(?:<\/(?:rect|line)>)?|<text\b([^>]*)>([\s\S]*?)<\/text>/g, (_, tag, a, ta, inner) => {
    els.push(tag ? { tag, a: attrs(a) } : { tag: "text", a: attrs(ta), inner });
  });
  const rects = [];
  const X = (v) => x + v * sc, Y = (v) => y + v * sc;
  for (const e of els) {
    const cls = (e.a.class || "").split(/\s+/);
    if (e.tag === "rect") {
      if (e.a.fill) continue; // 白い下地
      const rx = +e.a.x, ry = +e.a.y, rw = +e.a.width, rh = +e.a.height, rr = +(e.a.rx || 0);
      rects.push({ x: rx, y: ry, w: rw, h: rh });
      let fill = "FFFFFF", stroke = "D6DED9", sw = 1;
      if (cls.includes("bx")) sw = 1.4;
      if (cls.includes("tm")) fill = "E6F5C8";
      if (cls.includes("gr")) fill = "FFF1C2";
      for (const k of Object.keys(BOXFILL)) if (cls.includes(k)) fill = BOXFILL[k];
      const o = {
        x: X(rx), y: Y(ry), w: rw * sc, h: rh * sc, fill: { color: fill },
        line: { color: stroke, width: Math.max(0.5, sw * sc * 72), dashType: cls.includes("opt") ? "dash" : "solid" },
      };
      if (rr > 0) o.rectRadius = Math.min(rr * sc, (Math.min(rw, rh) * sc) / 2);
      s.addShape(rr > 0 ? pptx.ShapeType.roundRect : pptx.ShapeType.rect, o);
    } else if (e.tag === "line") {
      const x1 = +e.a.x1, y1 = +e.a.y1, x2 = +e.a.x2, y2 = +e.a.y2;
      let color = "4D5C56", lw = 2, dash = "solid";
      if (cls.includes("t")) { color = "00695A"; lw = 3; }
      if (cls.includes("m")) dash = "dash";
      if (cls.includes("ex")) { color = "FF6F59"; lw = 2.5; }
      if (cls.includes("nt")) { lw = 2; dash = "sysDash"; }
      // 幅・高さがマイナスの図形は使わない。右上がりの線は左右反転で表す
      s.addShape(pptx.ShapeType.line, {
        x: X(Math.min(x1, x2)), y: Y(Math.min(y1, y2)), w: Math.abs(x2 - x1) * sc, h: Math.abs(y2 - y1) * sc,
        flipH: (x2 - x1) * (y2 - y1) < 0, line: { color, width: Math.max(0.75, lw * sc * 72), dashType: dash },
      });
    } else {
      let str = unesc(e.inner || "");
      if (tr && tr[str]) str = tr[str];
      const st = TXT[cls[0]] || TXT.bl;
      const tx = +e.a.x, ty = +e.a.y;
      // 文字の右にある余白(入っている箱の右端、なければ図の右端)まで
      const inside = rects.filter((r) => tx >= r.x - 1 && tx <= r.x + r.w && ty - st.fs * 0.4 >= r.y - 1 && ty - st.fs * 0.4 <= r.y + r.h)
        .sort((a, b) => a.w * a.h - b.w * b.h)[0];
      const avail = (inside ? inside.x + inside.w : vw) - tx - 3;
      const need = em(str) * st.fs;
      const k = need > avail ? Math.max(0.6, avail / need) : 1;
      const fs = st.fs * k;
      const hb = fs * 1.6;
      s.addText(str, {
        x: X(tx), y: Y(ty - fs * 0.36 - hb / 2), w: Math.max(0.3, (need * k + 6) * sc), h: hb * sc,
        fontFace: F, fontSize: Math.round(fs * sc * 72 * 10) / 10, bold: !!st.bold, color: st.color,
        margin: 0, valign: "middle", align: "left", wrap: false,
      });
    }
  }
  return { w: vw * sc, h: vh * sc };
}
// 図を枠つきで置く。キャプションは下に
function figure(s, img, x, y, maxW, maxH) {
  const pad = 0.12;
  const capH = img.caption ? 0.34 : 0;
  const { vw, vh } = svgSize(img.file);
  const sc = Math.min((maxW - 2 * pad) / vw, (maxH - 2 * pad - capH) / vh);
  const fw = vw * sc, fh = vh * sc;
  box(s, x, y, fw + 2 * pad, fh + 2 * pad, C.paper, C.line);
  drawSvg(s, img.file, x + pad, y + pad, fw, fh);
  if (img.caption) {
    s.addText(img.caption, { x, y: y + fh + 2 * pad + 0.04, w: Math.max(fw + 2 * pad, 4), h: 0.3, fontFace: F, fontSize: 11, color: C.gray, margin: 0, valign: "top" });
  }
  return { w: fw + 2 * pad, h: fh + 2 * pad + capH };
}
function figSize(img, maxW, maxH) {
  const pad = 0.12, capH = img.caption ? 0.34 : 0;
  const { vw, vh } = svgSize(img.file);
  const sc = Math.min((maxW - 2 * pad) / vw, (maxH - 2 * pad - capH) / vh);
  return { w: vw * sc + 2 * pad, h: vh * sc + 2 * pad + capH };
}

// ---------- 章をスライドにする ----------
function sections(blocks) {
  const secs = [{ title: null, items: [] }];
  for (const b of blocks) {
    if (b.t === "h" && b.level === 1) continue;
    if (b.t === "hr") continue;
    if (b.t === "h") { secs.push({ title: b.text, items: [] }); continue; }
    if (b.t === "img") b.file = path.basename(b.src);
    secs[secs.length - 1].items.push(b);
  }
  return secs.filter((s) => s.items.length || s.title);
}
const isFlow = (b) => b.t === "p" || b.t === "list" || b.t === "quote" || b.t === "h";
// 図も表もない短い節は、見出しを本文の小見出しにして1枚にまとめる
function groupSections(secs, head) {
  const out = [];
  const textOnly = (sec) => sec.items.length && sec.items.every(isFlow) && sec.items.reduce((a, b) => a + measure(b, XW), 0) < 2.6;
  secs.forEach((sec, k) => {
    const prev = out[out.length - 1];
    if (sec.title && textOnly(sec) && prev && prev.group) {
      prev.items.push({ t: "h", level: 3, text: sec.title }, ...sec.items);
      prev.count++;
      return;
    }
    if (sec.title && textOnly(sec)) {
      out.push({ title: sec.title, items: [{ t: "h", level: 3, text: sec.title }, ...sec.items], group: true, count: 1, first: k === 0 });
      return;
    }
    out.push(sec);
  });
  return out.map((g) => {
    if (!g.group) return g;
    if (g.count === 1) return { title: g.title, items: g.items.slice(1) };
    return { title: head, items: g.items };
  });
}

function renderSection(label, title, items) {
  let i = 0, n = 0, pendingTable = null;
  const mk = () => base(label, n++ ? `${title} ${T.cont}` : title);
  if (!items.length) { mk(); return; }
  while (i < items.length) {
    const it = items[i];
    if (it.t === "img") {
      // 図は左、説明は右。説明がなければ図を大きく真ん中に
      i++;
      const flows = [];
      while (i < items.length && isFlow(items[i])) flows.push(items[i++]);
      const s = mk();
      const availH = YMAX - Y0;
      // 説明のない縦長の図が2つ続くなら、横に並べる
      const nx = items[i];
      const tall = (im) => { const z = svgSize(im.file); return z.vh / z.vw > 0.6; };
      if (!flows.length && nx && nx.t === "img" && !(items[i + 1] && isFlow(items[i + 1])) && tall(it) && tall(nx)) {
        i++;
        const half = (XW - 0.4) / 2;
        const a1 = figSize(it, half, availH), a2 = figSize(nx, half, availH);
        const gap = (XW - a1.w - a2.w) / 3;
        figure(s, it, X0 + gap, Y0, half, availH);
        figure(s, nx, X0 + 2 * gap + a1.w, Y0, half, availH);
        continue;
      }
      if (!flows.length) {
        const fsz = figSize(it, 11, availH);
        figure(s, it, X0 + (XW - fsz.w) / 2, Y0, 11, availH);
        continue;
      }
      const textH = flows.reduce((a, b) => a + measure(b, 5.6), 0);
      const { vw, vh } = svgSize(it.file);
      let maxW = vh / vw > 0.85 ? 6.0 : 6.6;
      if (textH < 1.2) maxW = 7.6;
      const fsz = figSize(it, maxW, availH);
      figure(s, it, X0, Y0, maxW, availH);
      const cx = X0 + fsz.w + 0.4, cw = X0 + XW - cx;
      let y = Y0;
      const rest = [];
      for (let k = 0; k < flows.length; k++) {
        const f = flows[k];
        if (rest.length) { rest.push(f); continue; }
        const h = measure(f, cw);
        if (y + h <= YMAX) { draw(s, f, cx, y, cw); y += h; continue; }
        const sp = split(f, cw, YMAX - y);
        if (sp) { draw(s, sp[0], cx, y, cw); y = YMAX; if (sp[1]) rest.push(sp[1]); } else rest.push(f);
      }
      if (rest.length) items.splice(i, 0, ...rest);
      continue;
    }
    if (it.t === "table" || pendingTable) {
      const first = pendingTable;
      pendingTable = null;
      let lay = tableLayout(it, XW);
      // 表のすぐ後の短い説明が、次のスライドに1つだけ残らないよう、字を少し小さくして同じスライドに収める
      if (!first) {
        let tailH = 0;
        for (let k = i + 1; k < items.length && isFlow(items[k]); k++) tailH += measure(items[k], XW);
        const p0 = pagesOf(lay);
        if (tailH > 0 && tailH <= 2.2 && p0.last + 0.2 + tailH > YMAX - Y0) {
          for (let f = lay.fz - 0.5; f >= lay.fz - 1.5 && f >= 9; f -= 0.5) {
            const cw = colWidths(it, XW, f);
            const l2 = { fz: f, cw, hh: rowH(it.head, cw, f), rh: it.rows.map((r) => rowH(r, cw, f)) };
            const p2 = pagesOf(l2);
            if (p2.pages <= p0.pages && p2.last + 0.2 + tailH <= YMAX - Y0) { lay = l2; break; }
          }
        }
      }
      let r = 0;
      while (r < it.rows.length || (r === 0 && !it.rows.length)) {
        const s = r === 0 && first ? first.s : mk();
        let y = r === 0 && first ? first.y : Y0;
        const idx = [];
        let h = lay.hh;
        while (r < it.rows.length && (y + h + lay.rh[r] <= YMAX || !idx.length)) { h += lay.rh[r]; idx.push(r++); }
        y += drawTable(s, it, lay, idx, X0, y) + 0.2;
        // 表の後ろに短い説明が続くなら、同じスライドの下に置く
        while (r >= it.rows.length && i + 1 < items.length && isFlow(items[i + 1]) && y + measure(items[i + 1], XW) <= YMAX) {
          y += draw(s, items[i + 1], X0, y, XW); i++;
        }
        if (!it.rows.length) break;
      }
      i++;
      continue;
    }
    // 文章だけのスライド
    const s = mk();
    let y = Y0;
    while (i < items.length && isFlow(items[i])) {
      const f = items[i];
      const h = measure(f, XW);
      if (f.t === "h" && y > Y0 && i + 1 < items.length) {
        const nx = items[i + 1];
        const need = h + (isFlow(nx) ? Math.min(measure(nx, XW), 0.9) : 1.2);
        if (y + need > YMAX) break;
      }
      if (y + h <= YMAX) { draw(s, f, X0, y, XW); y += h; i++; continue; }
      if (y > Y0) {
        const sp = f.t === "h" ? null : split(f, XW, YMAX - y);
        if (sp) { draw(s, sp[0], X0, y, XW); items[i] = sp[1]; if (!sp[1]) i++; }
        break;
      }
      const sp = split(f, XW, YMAX - y);
      if (sp) { draw(s, sp[0], X0, y, XW); if (sp[1]) items[i] = sp[1]; else i++; }
      else { const g = Object.assign({}, f, { size: 12 }); draw(s, g, X0, y, XW); i++; }
      break;
    }
    // 表が続くときは、空きが十分あれば同じスライドから始める
    if (i < items.length && items[i].t === "table" && y > Y0) {
      const lay = tableLayout(items[i], XW);
      const total = lay.hh + lay.rh.reduce((a, b) => a + b, 0);
      const room = YMAX - y - 0.05;
      if (total <= room || (room >= 2.0 && lay.hh + (lay.rh[0] || 0) + (lay.rh[1] || 0) <= room)) pendingTable = { s, y: y + 0.05 };
    }
  }
}

// 出典: リンクの一覧を2列で
function renderSources(label, title, blocks) {
  const items = [];
  const intro = [];
  blocks.forEach((b) => { if (b.t === "list") b.items.forEach((x) => items.push(x)); else if (b.t === "p") intro.push(b); });
  const fz = 10.5, colW = (XW - 0.4) / 2, lh = (fz * 1.3) / 72;
  let k = 0, n = 0;
  while (k < items.length) {
    const s = base(label, n++ ? `${title} ${T.cont}` : title);
    let y0 = Y0;
    if (n === 1) intro.forEach((p) => { y0 += draw(s, Object.assign({}, p, { size: 13 }), X0, y0, XW); });
    for (let col = 0; col < 2 && k < items.length; col++) {
      const arr = [];
      let y = y0;
      while (k < items.length) {
        const h = countLines(plain(items[k]), fz, colW - 0.2) * lh + 0.05;
        if (y + h > YMAX && arr.length) break;
        const rr = runs(items[k], { fontFace: F, fontSize: fz, color: C.ink, lineSpacing: Math.round(fz * 1.3), paraSpaceAfter: 2 });
        rr[0].options = Object.assign({}, rr[0].options, { bullet: { indent: 10 } });
        if (arr.length) arr[arr.length - 1].options.breakLine = true;
        arr.push(...rr);
        y += h; k++;
      }
      s.addText(arr, { x: X0 + col * (colW + 0.4), y: y0, w: colW, h: YMAX - y0, margin: 0, valign: "top", fit: "none" });
    }
  }
}

// ---------- README: 表紙・目次・部 ----------
const readme = readMd("README.md");
const h1 = readme.find((b) => b.t === "h" && b.level === 1).text;
DECK = h1;
pptx.title = h1;
const intro = [];
let quick = null;
const parts = [];
{
  let mode = "intro", cur = null;
  for (const b of readme) {
    if (b.t === "h" && b.level === 2) { mode = quick ? "toc" : "quick"; if (mode === "quick") quick = { title: b.text, items: [] }; continue; }
    if (b.t === "h" && b.level === 1) continue;
    if (mode === "intro") intro.push(b);
    else if (mode === "quick") quick.items.push(b);
    else if (b.t === "h" && b.level === 3) { cur = { name: b.text, items: [] }; parts.push(cur); }
    else if (b.t === "list" && cur) b.items.forEach((it) => { const l = it.find((r) => r.url); if (l) cur.items.push({ file: l.url, label: l.text }); });
  }
}

// 表紙
{
  const s = pptx.addSlide();
  page++;
  s.background = { color: C.deep };
  s.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: W, h: 0.12, fill: { color: C.amber }, line: { color: C.amber } });
  const cft = fitTitle(h1, 7.4, [44, 40, 36]);
  s.addText(h1, { x: 0.7, y: 1.4, w: 7.6, h: 1.9, fontFace: F, fontSize: cft.lines > 1 ? 40 : cft.size, bold: true, color: C.paper, margin: 0, valign: "top" });
  const p0 = intro.find((b) => b.t === "p");
  if (p0) s.addText(plain(p0.inl), { x: 0.7, y: 3.45, w: 6.9, h: 1.6, fontFace: F, fontSize: 16, color: C.pale, margin: 0, valign: "top", lineSpacing: 24 });
  s.addText(T.coverNote, { x: 0.7, y: 5.4, w: 6.9, h: 0.4, fontFace: F, fontSize: 13, color: "8FB3B6", margin: 0 });
  // 右の絵: 4つの管理方式の早見を、箱の並びで
  const vend = ["Cisco Catalyst 9800", "Cisco Meraki", "Juniper Mist", "HPE Aruba"];
  vend.forEach((v, i) => {
    const y = 1.45 + i * 1.12;
    box(s, 8.6, y, 3.9, 0.86, i % 2 ? "D6E3E4" : C.paper, i % 2 ? "D6E3E4" : C.paper);
    s.addShape(pptx.ShapeType.ellipse, { x: 8.8, y: y + 0.2, w: 0.46, h: 0.46, fill: { color: [C.teal, C.blue, C.amber, C.red][i] }, line: { color: C.paper } });
    s.addText(v, { x: 9.45, y: y + 0.12, w: 2.95, h: 0.62, fontFace: F, fontSize: 16, bold: true, color: C.deep, margin: 0, valign: "middle" });
  });
  s.addText(String(page), { x: W - 1.1, y: 7.05, w: 0.5, h: 0.3, fontFace: F, fontSize: 10, color: "8FB3B6", align: "right", margin: 0 });
}
// このハンドブックについて
{
  const rest = intro.filter((b, k) => !(b.t === "p" && k === intro.findIndex((x) => x.t === "p")));
  if (rest.length) renderSection("", T.aboutTitle, rest);
}
// 早見表
if (quick) renderSection("", quick.title, quick.items);
// 目次
{
  const s = base("", T.toc);
  s.addText(T.tocLead, { x: X0, y: 1.2, w: XW, h: 0.35, fontFace: F, fontSize: 14, color: C.sub, margin: 0 });
  const fz = 11.5, lh = (fz * 1.32) / 72, colW = (XW - 0.3 * 3) / 4;
  let col = 0, y = 1.7;
  const colors = [C.amber, C.teal, C.blue, C.brown, C.red, C.slate];
  parts.forEach((p, pi) => {
    const hh = 0.42 + p.items.reduce((a, it) => a + countLines(it.label, fz, colW - 0.25) * lh + 0.03, 0);
    if (y + hh > YMAX + 0.05 && y > 1.7) { col++; y = 1.7; }
    const x = X0 + col * (colW + 0.3);
    s.addShape(pptx.ShapeType.rect, { x, y, w: colW, h: 0.05, fill: { color: colors[pi % colors.length] }, line: { color: colors[pi % colors.length] } });
    s.addText(p.name, { x, y: y + 0.08, w: colW, h: 0.3, fontFace: F, fontSize: 13, bold: true, color: C.deep, margin: 0 });
    let yy = y + 0.42;
    p.items.forEach((it) => {
      const hgt = countLines(it.label, fz, colW - 0.25) * lh;
      s.addText(it.label, { x: x + 0.1, y: yy, w: colW - 0.1, h: hgt + 0.02, fontFace: F, fontSize: fz, color: C.ink, margin: 0, valign: "top", lineSpacing: Math.round(fz * 1.32) });
      yy += hgt + 0.03;
    });
    y = yy + 0.25;
  });
}

// 部ごとに、扉のスライドと章
parts.forEach((p, pi) => {
  if (p.items.length > 1) {
    const s = base("", null, { dark: true });
    s.addText(p.name, { x: 0.7, y: 1.5, w: 11.5, h: 1.0, fontFace: F, fontSize: 36, bold: true, color: C.paper, margin: 0 });
    const half = Math.ceil(p.items.length / 2);
    [p.items.slice(0, half), p.items.slice(half)].forEach((list, c) => {
      list.forEach((it, k) => {
        s.addText(it.label, { x: 0.75 + c * 6.0, y: 2.9 + k * 0.48, w: 5.7, h: 0.42, fontFace: F, fontSize: 16, color: C.pale, margin: 0, valign: "middle" });
      });
    });
  }
  p.items.forEach((it) => {
    const file = it.file;
    if (!fs.existsSync(path.join(SRC, file))) throw new Error(`missing ${path.join(SRC, file)}`);
    const blocks = readMd(file);
    const hb = blocks.find((b) => b.t === "h" && b.level === 1);
    const { prefix, head } = splitH1(hb ? hb.text : it.label);
    const short = it.label.replace(/^[0-9A-Z]+(の[0-9]+)?[.．]\s*/, "").replace(/^[0-9]+-[0-9]+[.．]\s*/, "");
    const label = prefix && !short.startsWith(prefix) ? `${prefix} ${short}` : short;
    const secs = groupSections(sections(blocks), head);
    if (/^sources/.test(file)) { renderSources(label, head, blocks.filter((b) => b.t !== "h")); return; }
    secs.forEach((sec, k) => renderSection(label, !sec.title ? head : sec.title, sec.items));
  });
});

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
