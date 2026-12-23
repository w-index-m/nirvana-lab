const pptxgen = require('pptxgenjs');
const { applyTheme } = require('/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js');

const OUT = process.argv[2] || 'deck.pptx';
const THEME = {
  name: 'AI Driven Behind',
  headFontFace: 'Meiryo',
  bodyFontFace: 'Meiryo',
  colors: {
    dk1: '070D17', lt1: 'FFFFFF', dk2: '13213A', lt2: 'DBE6F3',
    accent1: '4FD6E8', accent2: 'F2A93B', accent3: 'FF5A6A', accent4: 'A98BFF',
    accent5: '5FE0A0', accent6: '8BA0B8', hlink: '4FD6E8', folHlink: 'A98BFF',
  },
};

const pres = new pptxgen();
pres.layout = 'LAYOUT_16x9'; // 10 x 5.625
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'AI ドリブン開発の裏側';
pres.author = 'Claude Code';
const C = pres.SchemeColor;
const SH = pres.shapes;

// ── layouts ──
pres.defineSlideMaster({
  title: 'TITLE_DARK',
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.6, y: 1.55, w: 8.8, h: 1.4, fontSize: 36, bold: true, color: C.background1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 0.6, y: 3.05, w: 8.8, h: 1.5, fontSize: 16, color: C.accent1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  ],
});
pres.defineSlideMaster({
  title: 'CONTENT_DARK',
  background: { color: C.text1 },
  margin: [0.5, 0.5, 0.5, 0.5],
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.5, y: 0.3, w: 9.0, h: 0.7, fontSize: 26, bold: true, color: C.background1, valign: 'middle', align: 'left', margin: 0 }, text: '' } },
    { text: { text: 'AI ドリブン開発の裏側', options: { x: 0.5, y: 5.2, w: 6, h: 0.3, fontSize: 9, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 9.0, y: 5.2, w: 0.5, h: 0.3, fontSize: 9, color: C.accent6, align: 'right' },
});

// ── helpers ──
function hex(slide, x, y, size, color, label, name, labelColor) {
  slide.addShape(SH.HEXAGON, { x, y, w: size, h: size * 0.88, fill: { color }, line: { color, width: 0 }, objectName: name });
  if (label) {
    slide.addText(label, { x, y, w: size, h: size * 0.88, align: 'center', valign: 'middle', fontSize: Math.round(size * 18), bold: true, color: labelColor || C.text1, margin: 0, isTextBox: true, objectName: name + ' label' });
  }
}
function card(slide, x, y, w, h, name) {
  slide.addShape(SH.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: C.text2, width: 0 }, objectName: name });
}
function txt(slide, text, opt) {
  slide.addText(text, Object.assign({ isTextBox: true, margin: 0, color: C.background2, fontSize: 14, valign: 'top' }, opt));
}

// 縦の矢印(up=true なら上向き)と、右下・右上へ伸びる矢印
const vArrow = (x, y1, y2, up, col, dash, name) => s.addShape(SH.LINE, {
  x, y: y1, w: 0.001, h: y2 - y1,
  line: { color: col, width: 1.75, dashType: dash ? 'dash' : 'solid', beginArrowType: up ? 'triangle' : undefined, endArrowType: up ? undefined : 'triangle' }, objectName: name });
const dArrow = (x1, y1, x2, y2, col, name) => s.addShape(SH.LINE, {
  x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.max(Math.abs(y2 - y1), 0.001), flipV: y2 < y1,
  line: { color: col, width: 1.75, endArrowType: 'triangle' }, objectName: name });

// 1. タイトル
pres.addSection({ title: 'はじめに' });
let s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'はじめに' });
s.addText('AI ドリブン開発の裏側', { placeholder: 'title' });
s.addText('AI ドリブン開発の定義・CI/CD・サンドボックスのまとめ', { placeholder: 'body' });
hex(s, 7.75, 0.45, 0.9, C.accent1, '', 'motif hex 1');
hex(s, 8.55, 0.95, 0.65, C.accent2, '', 'motif hex 2');
hex(s, 7.95, 1.25, 0.5, C.accent3, '', 'motif hex 3');
txt(s, '2026-11-27', { x: 0.6, y: 4.7, w: 4, h: 0.3, fontSize: 12, color: C.accent6 });
s.addNotes('この資料は、AI ドリブン開発とは何か、その中で CI/CD がどう回っているか、Claude が作業する場所であるサンドボックスがどんなもので、どこまでさばけるかをまとめたものです。題材はネットワーク機器のエミュレータの開発で、依頼は一言、そこから調査・実装・テスト・本物のツールでの確認・GitHub の CI・main への取り込みまでを Claude が進めます。');

// AI ドリブン開発とは(一般的な定義)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('AI ドリブン開発とは(一般的な定義)', { placeholder: 'title' });
txt(s, '決まった 1 つの定義はない。一般には「AI が開発の工程をまたいで計画・コード・テストを作って進め、人は目的を決め、確かめて、承認する」開発のやり方', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
const DH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 11 };
const dn = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: '', options: DH }, { text: '従来の開発', options: DH }, { text: 'AI 支援(AI-assisted)', options: DH }, { text: 'AI ドリブン(AI-driven)', options: DH }],
  [dn('AI の役割'), { text: '使わない・ごく一部' }, { text: '補完・チャットで、人の作業を部分的に手伝う' }, { text: '工程をまたいで計画・コード・テスト・設定を作り、進める' }],
  [dn('人の役割'), { text: '全部を自分で' }, { text: '書くのは人。AI の提案を選ぶ' }, { text: '目的を決め、AI の成果を確かめて承認する' }],
  [dn('道具の例'), { text: 'エディタ・手作業' }, { text: 'コード補完、IDE のチャット' }, { text: 'Claude Code・Kiro などのエージェント' }],
], { x: 0.5, y: 1.55, w: 9.0, colW: [1.5, 2.1, 2.6, 2.8], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.5, valign: 'middle', objectName: 'ai driven definition table' });
card(s, 0.5, 3.75, 4.4, 1.15, 'ai-dlc card');
txt(s, '言葉の出どころの例', { x: 0.65, y: 3.82, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent5 });
txt(s, 'AWS は 2025 年に「AI-Driven Development Lifecycle(AI-DLC)」という方法論を発表。AI が計画を出し、人が確かめて承認しながら工程を進める', { x: 0.65, y: 4.12, w: 4.1, h: 0.75, fontSize: 9.5 });
card(s, 5.1, 3.75, 4.4, 1.15, 'vibe card');
txt(s, '「バイブコーディング」との違い', { x: 5.25, y: 3.82, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent3 });
txt(s, 'バイブコーディングは、出てきたコードを細かく見ずに任せる作り方。AI ドリブンは、人の確認と承認を工程に組み込む', { x: 5.25, y: 4.12, w: 4.1, h: 0.75, fontSize: 9.5 });
txt(s, 'この資料の AI ドリブン: 依頼は一言、Claude が調査から main への取り込みまで進め、確かめはテストと本物のツールで', { x: 0.5, y: 4.97, w: 9, h: 0.28, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('AI ドリブン開発には、決まった 1 つの定義はありません。一般には、AI が開発の工程をまたいで計画やコード、テストを作って進め、人は目的を決め、AI の成果を確かめて承認する開発のやり方を指します。よく比べられるのが AI 支援、AI-assisted の開発で、こちらは補完やチャットで人の作業を部分的に手伝う形です。書くのは人で、AI の提案を選びます。言葉の出どころの例として、AWS は 2025 年に AI-Driven Development Lifecycle、AI-DLC という方法論を発表しました。AI が計画を出し、人が確かめて承認しながら工程を進める考え方です。似た言葉のバイブコーディングは、出てきたコードを細かく見ずに任せる作り方で、人の確認と承認を工程に組み込む AI ドリブンとは違います。この資料でいう AI ドリブンは、依頼は一言、Claude が調査から main への取り込みまで進め、確かめはテストと本物のツールで行う、というやり方です。出典: AWS DevOps Blog「AI-Driven Development Life Cycle」、IBM「The AI-DLC」。');

// 1b. チャット型の AI
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('チャット型の AI: 考えるのは AI、手を動かすのは人', { placeholder: 'title' });
s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.6, y: 1.05, w: 2.3, h: 0.5, rectRadius: 0.08, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'chat model box' });
txt(s, 'AI モデル(LLM)', { x: 0.6, y: 1.05, w: 2.3, h: 0.5, fontSize: 13, bold: true, color: C.text1, align: 'center', valign: 'middle' });
vArrow(1.55, 1.6, 2.2, true, C.accent6, false, 'chat to model');
vArrow(1.95, 1.6, 2.2, false, C.accent6, false, 'model to chat');
txt(s, '答え(コードの案)', { x: 2.1, y: 1.7, w: 1.6, h: 0.35, fontSize: 9.5, color: C.accent6 });
s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.6, y: 2.25, w: 2.3, h: 0.62, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: C.accent6, width: 1.25 }, objectName: 'browser box' });
txt(s, [{ text: 'チャット画面', options: { bold: true, fontSize: 14, breakLine: true } }, { text: 'ブラウザ', options: { fontSize: 9.5 } }],
    { x: 0.6, y: 2.25, w: 2.3, h: 0.62, color: C.background1, align: 'center', valign: 'middle' });
// 人(真ん中)
hex(s, 3.55, 2.25, 0.7, C.accent2, '人', 'chat human hex');
s.addShape(SH.LINE, { x: 2.95, y: 2.45, w: 0.55, h: 0.001, line: { color: C.accent2, width: 1.75, beginArrowType: 'triangle' }, objectName: 'ask arrow chat' });
s.addShape(SH.LINE, { x: 2.95, y: 2.7, w: 0.55, h: 0.001, line: { color: C.accent2, width: 1.75, endArrowType: 'triangle' }, objectName: 'answer arrow chat' });
txt(s, '質問・エラーを貼る', { x: 2.55, y: 1.95, w: 1.6, h: 0.3, fontSize: 9, color: C.accent2, align: 'center' });
txt(s, '答えを読む', { x: 2.6, y: 2.8, w: 1.3, h: 0.3, fontSize: 9, color: C.accent2, align: 'center' });
const chatHands = [['コピペしてファイルに保存', C.accent5], ['自分でコマンドを実行', C.accent2], ['エラーを貼って聞き直す', C.accent3]];
chatHands.forEach(([t, col], i) => {
  const y = 1.75 + i * 0.6;
  dArrow(4.3, 2.6, 4.7, y + 0.21, col, 'chat hand arrow ' + (i + 1));
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 4.75, y, w: 1.75, h: 0.42, rectRadius: 0.06, fill: { color: C.text2 }, line: { color: col, width: 1.25 }, objectName: 'chat hand box ' + (i + 1) });
  txt(s, t, { x: 4.77, y, w: 1.71, h: 0.42, fontSize: 9.5, color: C.background1, align: 'center', valign: 'middle' });
});
s.addShape(SH.ROUNDED_RECTANGLE, { x: 2.75, y: 3.75, w: 2.4, h: 0.42, rectRadius: 0.06, fill: { color: C.text1 }, line: { color: C.accent3, width: 1.25 }, objectName: 'mediator note' });
txt(s, '人が仲介しなければいけない', { x: 2.75, y: 3.75, w: 2.4, h: 0.42, fontSize: 11, bold: true, color: C.accent3, align: 'center', valign: 'middle' });
card(s, 6.8, 1.05, 2.7, 3.35, 'chat point card');
txt(s, 'ポイント', { x: 7.0, y: 1.12, w: 2.3, h: 0.32, fontSize: 13, bold: true, color: C.background1 });
txt(s, [
  { text: 'AI は答え(頭脳)をくれるが、作業そのものはしない', options: { bullet: true, breakLine: true } },
  { text: '保存・実行・エラーの貼り直しは人の仕事', options: { bullet: true, breakLine: true } },
  { text: '往復のたびに人の手が止まる', options: { bullet: true } },
], { x: 7.0, y: 1.5, w: 2.35, h: 2.8, fontSize: 10.5, paraSpaceAfter: 8 });
txt(s, '次のページ: エージェント型は、この「人の仲介」を AI が自分でやる', { x: 0.5, y: 4.62, w: 9, h: 0.3, fontSize: 11, italic: true, color: C.accent1 });
s.addNotes('まずチャット型の AI です。ブラウザで会話しながらコードを作ってもらいますが、作られたコードを自分のファイルにコピペして保存し、自分でコマンドを実行し、動かなければエラーメッセージを貼り付けてまた聞き直す。こうした作業をするのは人です。AI は答え、つまり頭脳をくれますが、作業そのものはしてくれません。人が仲介しなければいけないので、往復のたびに人の手が止まります。次のページのエージェント型は、この仲介を AI が自分でやります。');

// 1c. AI エージェントの役割
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('AI エージェントの役割: 自分で手を動かす', { placeholder: 'title' });
// AI モデル
s.addShape(SH.ROUNDED_RECTANGLE, { x: 1.2, y: 1.05, w: 2.3, h: 0.5, rectRadius: 0.08, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'model box' });
txt(s, 'AI モデル(LLM)', { x: 1.2, y: 1.05, w: 2.3, h: 0.5, fontSize: 13, bold: true, color: C.text1, align: 'center', valign: 'middle' });
vArrow(2.15, 1.6, 2.2, true, C.accent6, false, 'agent to model');
vArrow(2.55, 1.6, 2.2, false, C.accent6, false, 'model to agent');
txt(s, '次の一手・コード', { x: 2.7, y: 1.7, w: 1.6, h: 0.35, fontSize: 9.5, color: C.accent6 });
// エージェント
s.addShape(SH.ROUNDED_RECTANGLE, { x: 1.0, y: 2.25, w: 2.7, h: 0.62, rectRadius: 0.08, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: 'agent box' });
txt(s, [{ text: 'AI エージェント', options: { bold: true, fontSize: 14, breakLine: true } }, { text: 'Claude Code・Kiro など', options: { fontSize: 9.5 } }],
    { x: 1.0, y: 2.25, w: 2.7, h: 0.62, color: C.text1, align: 'center', valign: 'middle' });
// 手を動かす先
const hands = [['ファイルを読み書き', C.accent5], ['コマンド・テストを実行', C.accent2], ['結果を見て直す', C.accent3]];
hands.forEach(([t, col], i) => {
  const y = 1.75 + i * 0.6;
  dArrow(3.75, 2.56, 4.15, y + 0.21, col, 'hand arrow ' + (i + 1));
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 4.2, y, w: 1.7, h: 0.42, rectRadius: 0.06, fill: { color: C.text2 }, line: { color: col, width: 1.25 }, objectName: 'hand box ' + (i + 1) });
  txt(s, t, { x: 4.22, y, w: 1.66, h: 0.42, fontSize: 10, color: C.background1, align: 'center', valign: 'middle' });
});
// 人
vArrow(1.75, 2.92, 3.85, true, C.accent2, false, 'request arrow');
vArrow(2.95, 2.92, 3.85, false, C.accent2, true, 'ask arrow');
txt(s, '依頼', { x: 0.75, y: 3.45, w: 0.95, h: 0.3, fontSize: 10.5, bold: true, color: C.accent2, align: 'right' });
txt(s, 'ときどき確認・許可', { x: 3.08, y: 3.45, w: 1.6, h: 0.3, fontSize: 10.5, bold: true, color: C.accent2 });
hex(s, 2.05, 3.9, 0.62, C.accent2, '人', 'human hex');
txt(s, '指示を出せば、ある程度は自分で進める', { x: 0.5, y: 4.62, w: 5.4, h: 0.3, fontSize: 11, italic: true, color: C.accent1 });
// 右: チャット型との違い
card(s, 6.1, 1.05, 3.4, 2.15, 'chat vs agent card');
txt(s, 'チャット型との違い', { x: 6.3, y: 1.12, w: 3.0, h: 0.32, fontSize: 13, bold: true, color: C.background1 });
txt(s, [
  { text: 'チャット型: ', options: { bold: true, color: C.accent6 } }, { text: '人が仲介する(前のページ)', options: { breakLine: true } },
  { text: 'エージェント型: ', options: { bold: true, color: C.accent1 } }, { text: '自分でファイルに書き、実行し、エラーが出たら直して再実行する', options: {} },
], { x: 6.3, y: 1.5, w: 3.05, h: 1.65, fontSize: 10.5, paraSpaceAfter: 8 });
card(s, 6.1, 3.35, 3.4, 1.55, 'roles card');
txt(s, 'この開発での分担', { x: 6.3, y: 3.42, w: 3.0, h: 0.3, fontSize: 13, bold: true, color: C.accent2 });
txt(s, [
  { text: 'エージェント: 調査・実装・テスト・本物のツールでの確認・記録', options: { bullet: true, breakLine: true } },
  { text: '人: 何を作るか、main への取り込み、鍵の扱い', options: { bullet: true } },
], { x: 6.3, y: 3.76, w: 3.05, h: 1.1, fontSize: 10, paraSpaceAfter: 4 });
txt(s, 'ファイル操作やコマンドは環境を壊すおそれもあるので、危ない操作の前には人に尋ねるのが既定', { x: 0.5, y: 4.95, w: 9, h: 0.28, fontSize: 10, color: C.accent3 });
s.addNotes('AI エージェントの役割を整理します。チャット型の AI は答えを返すだけなので、人がそれをファイルに保存し、実行し、エラーが出たら貼り直して聞き直す、という仲介役をしていました。エージェント型は、自分でファイルを読み書きし、コマンドを実行し、結果を見て直してまた実行する、という一連の流れを自分で回します。考える部分は AI モデルが担い、エージェントはその提案を実際の操作に変える役です。人は依頼を出し、ときどき確認や許可を求められます。ファイル操作やコマンドは環境を壊すおそれもあるので、危ない操作の前に人に尋ねるのが既定の動きです。この開発では、エージェントが調査・実装・テスト・本物のツールでの確認・記録を担い、人は何を作るか、main への取り込み、鍵の扱いを持っています。');

// 1d. AI エージェントのメリット
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('AI エージェントのメリット', { placeholder: 'title' });
const merits = [
  ['人の仲介が消える', '書く・動かす・エラーを見て直すを自分で回す。人は「何をしたいか」を言うだけ', C.accent1],
  ['確かめるまでやる', 'テストを書いて実行し、本物のツールで確認。例: 課題作りでエミュレータの穴を 5 件発見', C.accent5],
  ['広い範囲を一度に', 'コード・テスト・説明書・資料・PR まで一続きで進める', C.accent2],
  ['疲れずに繰り返す', '「直す → 全体テスト 20 分 → 原因を探す」を何度でも回す', C.accent4],
  ['記録が残る', 'コミット・テスト・証跡に、何をなぜ変えたかが残る', C.accent6],
];
merits.forEach(([h, b, col], i) => {
  const y = 1.05 + i * 0.66;
  hex(s, 0.5, y + 0.03, 0.46, col, String(i + 1), 'merit hex ' + (i + 1));
  txt(s, h, { x: 1.1, y, w: 2.0, h: 0.52, fontSize: 13, bold: true, color: C.background1, valign: 'middle' });
  txt(s, b, { x: 3.1, y, w: 3.4, h: 0.52, fontSize: 10, valign: 'middle' });
});
card(s, 6.75, 1.05, 2.75, 3.25, 'merit caution card');
txt(s, '裏返しで気をつけること', { x: 6.95, y: 1.12, w: 2.4, h: 0.32, fontSize: 12.5, bold: true, color: C.accent3 });
txt(s, [
  { text: '権限が強い: 危ない操作は人の承認に', options: { bullet: true, breakLine: true } },
  { text: '「直った」と言いがち: テストや本物のツールなど、AI 以外の判定を用意する', options: { bullet: true, breakLine: true } },
  { text: '届かない先は確かめられない: 未確認は未確認と書く', options: { bullet: true } },
], { x: 6.95, y: 1.5, w: 2.4, h: 2.75, fontSize: 10, paraSpaceAfter: 8 });
txt(s, '一言で: 「考える」だけでなく「手を動かして確かめる」まで任せられる。人の役目は、どこまで任せ、どこを握るかを決めること',
    { x: 0.5, y: 4.45, w: 9, h: 0.55, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('AI エージェントのメリットは五つです。一つ目は人の仲介が消えること。書く・動かす・エラーを見て直すを自分で回すので、人は何をしたいかを言うだけです。二つ目は確かめるまでやること。テストを書いて実行し、本物のツールで確認します。この開発では、自律型ラボの課題を作るときに障害が本当に入るかを確かめ、エミュレータの OSPF の穴を 5 件見つけました。三つ目は広い範囲を一度に扱えること。コードからテスト、説明書、資料、PR まで一続きです。四つ目は疲れずに繰り返せること。20 分かかる全体テストを何度でも回し、落ちたら原因を探します。五つ目は記録が残ることです。裏返しで気をつけることもあります。権限が強いので危ない操作は人の承認にする、エージェントは直ったと言いがちなのでテストや本物のツールなど AI 以外の判定を用意する、サンドボックスから届かない先は確かめられないので未確認は未確認と書く、の三つです。一言でいえば、考えるだけでなく手を動かして確かめるまで任せられるのがメリットで、人の役目はどこまで任せ、どこを握るかを決めることです。');

// 2. 要旨
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('一言の依頼が、確かめられた変更として main に入る', { placeholder: 'title' });
const pillars = [
  ['任せる', C.accent1, '人は「何をしたいか」を一言で。Claude がコードを読み、作り、テストを書く'],
  ['確かめる', C.accent2, '単体テストに加えて、本物のサーバーと本物のツール(snmpwalk・gnmic・ブラウザ)で動きを見る'],
  ['直し切る', C.accent3, 'テストが落ちたら再実行で済ませず、原因を再現してから直す'],
];
pillars.forEach(([head, col, body], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.3, 2.85, 3.5, 'pillar card ' + (i + 1));
  hex(s, x + 0.3, 1.6, 0.75, col, String(i + 1), 'pillar hex ' + (i + 1));
  txt(s, head, { x: x + 0.3, y: 2.45, w: 2.3, h: 0.5, fontSize: 20, bold: true, color: C.background1 });
  txt(s, body, { x: x + 0.3, y: 3.0, w: 2.3, h: 1.65, fontSize: 13 });
});
s.addNotes('要点は三つです。任せる、確かめる、直し切る。どの依頼もこの流れで進めます。');

// 3. 開発ループ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'はじめに' });
s.addText('1 つの依頼が通る 8 つの工程', { placeholder: 'title' });
const steps = [
  ['依頼', '一言で方向を伝える'], ['読む', 'コードを調べる'], ['作る', '実装する'], ['単体テスト', 'サンドボックス内'],
  ['本物で確認', 'サンドボックス内の本物のツールで'], ['全体テスト', '約 2,100 件・17 分'], ['PR と CI', 'GitHub で同じテストをもう一度'], ['取り込み', '緑なら main へ'],
];
steps.forEach(([h, b], i) => {
  const row = Math.floor(i / 4), col = i % 4;
  const x = 0.5 + col * 2.3, y = 1.3 + row * 1.85;
  hex(s, x, y, 0.6, i === 4 ? C.accent2 : C.accent1, String(i + 1), 'step hex ' + (i + 1));
  txt(s, h, { x: x + 0.72, y: y + 0.02, w: 1.45, h: 0.35, fontSize: 15, bold: true, color: C.background1 });
  txt(s, b, { x: x + 0.72, y: y + 0.4, w: 1.45, h: 0.9, fontSize: 11, color: C.background2 });
});
txt(s, '4〜6 は LLM サンドボックス(次のスライド)の中で動かす。落ちたら「読む」に戻る', { x: 0.5, y: 4.85, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('工程は 8 つです。特徴は 5 番目の「本物で確認」です。単体テストが通っても、実際に起動したサーバーに本物の snmpwalk や gnmic を当てて、数字が期待どおり動くかを見ます。ここで見つかるバグが多いです。');

// 3b. LLM サンドボックス
pres.addSection({ title: 'サンドボックス' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'サンドボックス' });
s.addText('テストを動かす場所: LLM サンドボックス', { placeholder: 'title' });
// 左: 流れの図
const flow = [
  ['Claude', '読む・書く・判断する', C.accent1, 0.95],
  ['LLM サンドボックス', 'クラウド上の使い捨ての Linux コンテナ', C.accent2, 2.1],
  ['GitHub', 'push・PR・CI', C.accent4, 3.95],
];
flow.forEach(([h, b, col, y], i) => {
  const hh = i === 1 ? 1.65 : 0.8;
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.5, y: y + 0.25, w: 4.4, h: hh, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: col, width: 1.5 }, objectName: 'flow box ' + (i + 1) });
  txt(s, h, { x: 0.7, y: y + 0.32, w: 4.0, h: 0.35, fontSize: 15, bold: true, color: col });
  txt(s, b, { x: 0.7, y: y + 0.65, w: 4.0, h: 0.3, fontSize: 11, color: C.background2 });
});
const chips = ['エミュレータ', 'pytest', 'snmpwalk', 'gnmic', 'Playwright'];
chips.forEach((t, i) => {
  const cx = 0.7 + (i % 3) * 1.4, cy = 3.05 + Math.floor(i / 3) * 0.38;
  s.addShape(SH.ROUNDED_RECTANGLE, { x: cx, y: cy, w: 1.3, h: 0.3, rectRadius: 0.05, fill: { color: C.text1 }, line: { color: C.accent2, width: 0.75 }, objectName: 'chip ' + t });
  txt(s, t, { x: cx, y: cy, w: 1.3, h: 0.3, fontSize: 9, align: 'center', valign: 'middle', color: C.background1 });
});
// 右: 特徴
const feats = [
  ['隔離されている', 'あなたの PC や実機には触れない'],
  ['本物を動かせる', 'サーバーを起動し、snmpwalk などを当てる'],
  ['外への通信は許可制', 'PyTorch の配布元などは届かない'],
  ['使い捨て', '途中で入れ替わることも。残す物は Git へ'],
];
feats.forEach(([h, b], i) => {
  const y = 1.25 + i * 0.92;
  hex(s, 5.25, y, 0.45, C.accent2, String(i + 1), 'feat hex ' + (i + 1));
  txt(s, h, { x: 5.85, y: y - 0.02, w: 3.65, h: 0.32, fontSize: 14, bold: true, color: C.background1 });
  txt(s, b, { x: 5.85, y: y + 0.3, w: 3.65, h: 0.55, fontSize: 11 });
});
s.addNotes('4 から 6 の工程は、LLM サンドボックスの中で動いています。クラウド上に用意された使い捨ての Linux コンテナで、Claude はここでエミュレータのサーバーを起動し、net-snmp や gnmic、Playwright を入れて本物のツールを当てます。ユーザーの PC や実機からは隔離されていて、外への通信は許可されたものだけです。コンテナは使い捨てなので、残したい物は Git に push します。作業の途中でコンテナが入れ替わり、依存を入れ直すこともあります。');

// 3b2. サンドボックスは Claude だけのもの?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'サンドボックス' });
s.addText('サンドボックスは Claude だけのもの?', { placeholder: 'title' });
const HD = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 11 };
const yes = (t) => ({ text: t, options: { color: THEME.colors.accent5, bold: true } });
const no = (t) => ({ text: t, options: { color: THEME.colors.accent3, bold: true } });
const nm = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: '製品', options: HD }, { text: '作業場所', options: HD }, { text: 'どこで動くか・外への通信', options: HD }],
  [nm('Claude Code(クラウド版、今回)'), yes('あり'), { text: 'Anthropic のコンテナ。許可制のプロキシ経由' }],
  [nm('OpenAI Codex(クラウド版)'), yes('あり'), { text: 'タスクごとのコンテナ。作業中の通信は既定でオフ' }],
  [nm('ChatGPT のコード実行'), yes('あり'), { text: 'Python 専用の隔離環境。外へは基本出ない' }],
  [nm('GitHub Copilot のコーディングエージェント'), yes('あり'), { text: 'GitHub Actions の使い捨て環境。ファイアウォールで制御' }],
  [nm('Jules・Devin・Cursor の裏方など'), yes('あり'), { text: '各社のクラウドの仮想環境' }],
  [nm('エディタ内の Copilot / Claude Code(PC 版)'), no('なし'), { text: '利用者の PC で直接動く' }],
], { x: 0.5, y: 1.1, w: 9.0, colW: [3.3, 0.9, 4.8], fontSize: 10.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.4, valign: 'middle', objectName: 'sandbox table' });
txt(s, '理由はどこも同じ: 安全(PC や本番を壊さない)・使い捨て(毎回まっさら)・出入りを絞れる(許可した宛先だけ)', { x: 0.5, y: 4.05, w: 9, h: 0.4, fontSize: 11 });
txt(s, '特別なのはサンドボックスがあることではなく、その中で本物のツールを動かして確かめた使い方', { x: 0.5, y: 4.5, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
txt(s, '2026-11-22 時点。製品の機能・名前はよく変わる(出典は docs/ai-agent-sandboxes.md)', { x: 0.5, y: 4.88, w: 9, h: 0.28, fontSize: 9, color: C.accent6 });
s.addNotes('このサンドボックスは Claude だけのものではありません。OpenAI の Codex のクラウド版はタスクごとにコンテナを用意し、作業中の外への通信は既定でオフです。GitHub Copilot のコーディングエージェントは、GitHub Actions の使い捨て環境で作業して PR を出します。ChatGPT のコード実行も、Python 専用の隔離環境です。一方、エディタの中で動く Copilot や PC 版の Claude Code は、利用者の PC で直接動くのでサンドボックスではありません。サンドボックスを使う理由はどこも同じで、安全、使い捨て、出入りを絞れることです。この開発で特別だったのは、サンドボックスがあること自体ではなく、その中で本物のツールを動かして確かめながら進めた使い方の方です。');

// 3c. サンドボックスの中身と、さばける量
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'サンドボックス' });
s.addText('サンドボックスの中身と、さばける量', { placeholder: 'title' });
const SPEC = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 12 };
const sp = (a, b) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }];
s.addTable([
  [{ text: '項目', options: SPEC }, { text: '2026-11-20 時点', options: SPEC }],
  sp('OS', 'Ubuntu 24.04.5 LTS'),
  sp('CPU', '4 コア(Xeon 2.1 GHz)'),
  sp('メモリ', '15 GB'),
  sp('ディスク', '空き 27 GB(使い切ると書き込めない)'),
  sp('言語', 'Python 3.11 ・ Node 22 ・ Go 1.24'),
  sp('外への通信', '許可制のプロキシ経由'),
], { x: 0.5, y: 1.2, w: 4.4, colW: [1.2, 3.2], fontSize: 11, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'spec table' });
s.addChart(pres.charts.BAR, [{ name: '失敗率(%)', labels: ['20 同時', '50 同時', '200 同時'], values: [0, 0.09, 4.73] }], {
  x: 5.15, y: 1.15, w: 4.35, h: 2.55, barDir: 'col', objectName: 'k6 failure chart',
  showTitle: true, title: '同時アクセス数と失敗率(%)', titleFontSize: 11, titleColor: THEME.colors.lt1, titleFontFace: '+mn-lt',
  chartColors: [THEME.colors.accent3], showValue: true, dataLabelPosition: 'outEnd', dataLabelColor: THEME.colors.lt1, dataLabelFontSize: 10, dataLabelFontFace: '+mn-lt', dataLabelFormatCode: '0.00',
  catAxisLabelColor: THEME.colors.lt2, valAxisLabelColor: THEME.colors.lt2, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
  catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt',
  valGridLine: { color: THEME.colors.dk2, size: 0.5 }, catGridLine: { style: 'none' }, showLegend: false,
});
card(s, 5.15, 3.85, 4.35, 1.15, 'cps card');
txt(s, '約 100/秒', { x: 5.35, y: 3.92, w: 1.75, h: 0.6, fontSize: 24, bold: true, color: C.accent2, valign: 'middle' });
txt(s, '新規接続(SSH)の上限。超えると失敗が急増', { x: 7.1, y: 3.95, w: 2.3, h: 0.6, fontSize: 11 });
txt(s, '壁はサンドボックスでなく、エミュレータの中継の作り', { x: 5.35, y: 4.55, w: 4.05, h: 0.4, fontSize: 10, color: C.accent6 });
s.addNotes('サンドボックスは Ubuntu 24.04.5 LTS、4 コア、メモリ 15 GB です。以前 k6 で ALB のエミュレータに負荷をかけたとき、同時 20 アクセスなら失敗 0%、50 で 0.09%、200 で 4.73% でした。SSH の新規接続は 1 秒あたり約 100 で頭打ちです。どちらも、壁はサンドボックスの性能ではなく、エミュレータの中継部分が 1 接続ごとにスレッドを 2 本使う作りであることが原因です。数百〜数千の同時接続を試すには、非同期 I/O への作り替えが次の一手になります。');

// 3d. サンドボックスと性能の壁(11/22 実測)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'サンドボックス' });
s.addText('サンドボックスと性能の壁(11/22 実測)', { placeholder: 'title' });
const chartBase = {
  barDir: 'col', showTitle: true, titleFontSize: 11, titleColor: THEME.colors.lt1, titleFontFace: '+mn-lt',
  showValue: true, dataLabelPosition: 'outEnd', dataLabelColor: THEME.colors.lt1, dataLabelFontSize: 10, dataLabelFontFace: '+mn-lt',
  catAxisLabelColor: THEME.colors.lt2, valAxisLabelColor: THEME.colors.lt2, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
  catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt',
  valGridLine: { color: THEME.colors.dk2, size: 0.5 }, catGridLine: { style: 'none' }, showLegend: false,
};
card(s, 0.5, 1.1, 4.35, 2.95, 'direct card');
card(s, 5.15, 1.1, 4.35, 2.95, 'relay card');
s.addChart(pres.charts.BAR, [{ name: '万 pps', labels: ['1 プロセス', '2 プロセス', '4 プロセス'], values: [76, 147, 285] }],
  Object.assign({}, chartBase, { x: 0.6, y: 1.15, w: 4.15, h: 2.3, objectName: 'direct chart', title: '中継なしの送信(万 pps)',
    chartColors: [THEME.colors.accent5], dataLabelFormatCode: '0' }));
txt(s, 'コアを足すとそのまま伸びる(3.7 倍)', { x: 0.75, y: 3.5, w: 3.9, h: 0.45, fontSize: 12, bold: true, color: C.accent5 });
s.addChart(pres.charts.BAR, [{ name: 'req/s', labels: ['中継に 1 コア', '中継に 2 コア'], values: [2300, 1300] }],
  Object.assign({}, chartBase, { x: 5.25, y: 1.15, w: 4.15, h: 2.3, objectName: 'relay chart', title: 'BIG-IP の中継経由の HTTP(req/s)',
    chartColors: [THEME.colors.accent3], dataLabelFormatCode: '#,##0' }));
txt(s, 'コアを足すと約半分に落ちる(GIL の取り合い)', { x: 5.4, y: 3.5, w: 3.9, h: 0.45, fontSize: 12, bold: true, color: C.accent3 });
txt(s, '200 同時の p95: 直接 4 ms / 中継経由 約 1 秒。中継の CPU は 1 コアの約 7 割で、使い切ってはいない(原因は調査中)', { x: 0.5, y: 4.2, w: 9, h: 0.4, fontSize: 11 });
txt(s, '壁はサンドボックスの性能ではなく、エミュレータの中継の作り(Python のスレッド)', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('前の数字が、サンドボックスの性能で決まっていたのかを測り直しました。中継を通さずに送るだけなら、ルートインジェクターの送信は 1 プロセス 76 万 pps から 4 プロセス 285 万 pps へ、コアに比例して 3.7 倍に伸びます。9 月に測ったときも 58 万から 224 万で 3.9 倍でした。一方、BIG-IP の中継は Python のスレッドで動くので、2 コアを渡すと GIL の取り合いで処理量が約半分に落ちます。なお 1 コアのときの 2,300 は、負荷をかける側(Python)の上限で、中継の上限ではありません。200 同時になると、中継を通したときだけ p95 が約 1 秒に跳ねます。このとき中継の CPU には余裕があり、待ち受けの列を広げても変わらなかったので、原因はまだ調査中です。詳しくは docs/sandbox-performance-wall.md にあります。');

// 3e. 運ぶ量(Gbps)で見ると
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'サンドボックス' });
s.addText('運ぶ量(Gbps)で見ると', { placeholder: 'title' });
card(s, 0.5, 1.1, 5.5, 3.45, 'gbps card');
s.addChart(pres.charts.BAR, [{ name: 'Gbps', labels: ['UDP 送るだけ\n(ルートインジェクター)', 'TCP 直接\n(iperf3)', 'TCP 中継経由\n1 コア', 'TCP 中継経由\n2 コア・4 本'], values: [9.0, 17.2, 6.5, 3.6] }],
  Object.assign({}, chartBase, { x: 0.6, y: 1.15, w: 5.3, h: 3.35, objectName: 'gbps chart', title: '2 つの IP の間(Gbps、同じ機械の中)',
    chartColors: [THEME.colors.accent1], dataLabelFormatCode: '0.0', catAxisLabelFontSize: 9 }));
card(s, 6.25, 1.1, 3.25, 3.45, 'gbps note card');
txt(s, '小さな接続をたくさん', { x: 6.45, y: 1.25, w: 2.9, h: 0.35, fontSize: 13, bold: true, color: C.accent2 });
txt(s, '1,300 req/s ≒ 3〜10 Mbps。重いのは運ぶ量ではなく、接続 1 本ごとの手間', { x: 6.45, y: 1.6, w: 2.9, h: 0.8, fontSize: 11 });
txt(s, '大きなデータを 1 本で', { x: 6.45, y: 2.45, w: 2.9, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
txt(s, '中継経由は直接の約 4 割(17 → 6.5 Gbps)。中継は 1 コアを使い切る(97%)。2 コアだとさらに落ちる', { x: 6.45, y: 2.8, w: 2.9, h: 0.95, fontSize: 11 });
txt(s, '見つけた実バグ: 中継が TCP の半クローズを扱えず、iperf3 の最後のやり取りが切れる', { x: 6.45, y: 3.8, w: 2.9, h: 0.7, fontSize: 10, color: C.accent3 });
txt(s, 'サンドボックスの中は 1 本で約 17 Gbps 出る。中継を通すと 6.5 Gbps、小さな接続だと Mbps 単位', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('req/s は帯域の試験ではないので、Gbps に直しました。前の HTTP の試験は 1 回あたり数百バイトなので、1,300 req/s は 3〜10 Mbps にしかなりません。大きなデータを 2 つの IP の間で流すと、ルートインジェクターで UDP を送るだけなら 1 プロセス約 9 Gbps、iperf3 の TCP 1 本で直接 17.2 Gbps、BIG-IP の中継経由で 6.5 Gbps でした。中継は 1 コアを使い切っていて、2 コアを渡すと 4 本で 3.6 Gbps に落ちました。ラボの装置は VM ではなく、1 つのコンテナの中で別々の IP を持っているだけなので、これは同じ機械の中の本物の TCP の値です。測る途中で、中継が TCP の半クローズを扱えないバグも見つけました。');

// 4. テストの 4 層
pres.addSection({ title: 'テストと CI/CD' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('テストは 4 層。下ほど数が多く、上ほど本物に近い', { placeholder: 'title' });
const layers = [
  ['GitHub CI', 'push と PR のたびに自動', C.accent4, 4.4],
  ['本物のツールで確認', 'snmpwalk・gnmic・Playwright', C.accent2, 5.0],
  ['シナリオ回帰', '本物のサーバーで 12 シナリオ・62 チェック', C.accent5, 5.6],
  ['pytest', '172 ファイル・約 2,160 件', C.accent1, 6.2],
];
layers.forEach(([h, b, col, w], i) => {
  const y = 1.2 + i * 0.92;
  const x = 0.5 + (6.2 - w) / 2;
  s.addShape(SH.ROUNDED_RECTANGLE, { x, y, w, h: 0.8, rectRadius: 0.08, fill: { color: col }, line: { color: col, width: 0 }, objectName: 'layer ' + h });
  txt(s, [{ text: h, options: { bold: true, fontSize: 15, breakLine: true } }, { text: b, options: { fontSize: 11 } }],
      { x, y, w, h: 0.8, align: 'center', valign: 'middle', color: C.text1 });
});
txt(s, [
  { text: 'なぜ 4 層か', options: { bold: true, color: C.background1, fontSize: 15, breakLine: true } },
  { text: 'pytest は速く何度でも回せるが、作り物の中で完結する。', options: { breakLine: true } },
  { text: '本物のツールは、実機の監視ツールから見て正しいかを確かめる。', options: { breakLine: true } },
  { text: 'CI は「自分の環境では通る」を防ぐ最後の関門。', options: {} },
], { x: 7.0, y: 1.3, w: 2.5, h: 3.5, fontSize: 12, paraSpaceAfter: 8 });
s.addNotes('テストは 4 層です。一番下の pytest が約 2,160 件。その上のシナリオ回帰は、本物のサーバーを起動して OSPF・BGP・STP などを 12 シナリオで確かめます。さらに本物のツールでの確認、最後に GitHub の CI で同じテストをもう一度回します。');

// 4b. pytest と仲間の道具 / PyTorch の位置づけ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('テストの道具と、テストされる側の PyTorch', { placeholder: 'title' });
const tools4 = [
  ['pytest', 'テストを集めて実行する本体'],
  ['pytest-asyncio', '時間で動く処理(BGP など)'],
  ['pytest-cov', 'テストがコードのどこまでを通ったか'],
  ['TestClient', '起動せずに API を呼ぶ'],
  ['ruff', 'コードの書き方チェック'],
];
txt(s, 'テストの道具(CI も同じ一式を入れる)', { x: 0.5, y: 1.15, w: 5.2, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
tools4.forEach(([h, b], i) => {
  const y = 1.6 + i * 0.66;
  hex(s, 0.5, y, 0.42, C.accent1, '', 'tool hex ' + (i + 1));
  txt(s, h, { x: 1.05, y: y - 0.02, w: 1.65, h: 0.4, fontSize: 13, bold: true, color: C.background1, valign: 'middle' });
  txt(s, b, { x: 2.75, y: y - 0.02, w: 3.0, h: 0.4, fontSize: 11, valign: 'middle' });
});
card(s, 6.0, 1.15, 3.5, 3.85, 'torch card');
hex(s, 6.25, 1.35, 0.5, C.accent4, '', 'torch hex');
txt(s, 'PyTorch', { x: 6.9, y: 1.37, w: 2.4, h: 0.42, fontSize: 16, bold: true, color: C.background1, valign: 'middle' });
txt(s, [
  { text: 'テストの道具ではなく、異常検知(CPU などの「いつもと違う」)に使う側', options: { bullet: true, breakLine: true } },
  { text: '配布元に届かないため、手元で落としたものを GitHub の Release に置いて入れた', options: { bullet: true, breakLine: true } },
  { text: '本体には不要。入っていなければテスト 8 件を飛ばす', options: { bullet: true, breakLine: true } },
  { text: '既定は NumPy 版で、こちらは毎回テストしている', options: { bullet: true } },
], { x: 6.25, y: 2.0, w: 3.05, h: 2.9, fontSize: 11, paraSpaceAfter: 6 });
s.addNotes('テストの道具は pytest が中心で、時間で動く処理には pytest-asyncio、どこまでテストが通ったかは pytest-cov、サーバーを起動せずに API を呼ぶには FastAPI の TestClient、書き方のチェックに ruff を使います。CI も同じ一式を入れています。PyTorch はテストの道具ではなく、異常検知に使うテストされる側のライブラリです。サンドボックスからは配布元に届かないため、手元で落としたファイルを GitHub の Release 経由で入れる回り道をしました。本体には不要なので、入っていない環境ではそのテストを飛ばします。');

// 6. 本物のツール
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('本物のツールを当てて確かめる', { placeholder: 'title' });
const H = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 13 };
const R = (a, b, c) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }, { text: c, options: { color: C.accent2 } }];
s.addTable([
  [{ text: 'ツール', options: H }, { text: '確かめたこと', options: H }, { text: '結果', options: H }],
  R('snmpwalk / snmpget', '待機中のアップリンクの IF-MIB', 'BPDU が 2 秒ごとに増加'),
  R('snmpget', 'PC から ping 10 回(1000 B)', 'ユニキャスト 10 個・10,280 B'),
  R('gnmic', 'gNMI の 1 秒ストリーム', '1 秒ごとに届き、ping の分だけ増加'),
  R('Playwright', 'ブラウザで画面を開いて操作する', '表示と操作でエラー 0'),
  R('uvicorn + curl', '本物のサーバーに CLI を流す', 'show の出力と API の値が一致'),
  R('pyATS / Genie', 'show の出力を実機用の解析器で読む', '読めない形を見つけて直した(以前)'),
  R('Batfish / GoBGP', '経路計算と本物の BGP と突き合わせ', '食い違いを見つけて直した(以前)'),
], { x: 0.5, y: 1.25, w: 9.0, colW: [2.1, 3.4, 3.5], fontSize: 12, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.45, valign: 'middle', objectName: 'tools table' });
s.addNotes('単体テストは作り物の中で完結するので、実機の監視ツールから見て正しいかは別に確かめます。net-snmp の snmpwalk、gnmic、ブラウザを動かす Playwright などを使います。');

// 6b. 試験の全体像
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('試験の全体像: 作り物の中と、外から本物で', { placeholder: 'title' });
const OV = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 12 };
const ov = (a, b, c, inside) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b },
  { text: c, options: { color: inside ? C.accent1 : C.accent2 } }];
s.addTable([
  [{ text: '試験', options: OV }, { text: '何を確かめるか', options: OV }, { text: '道具', options: OV }],
  ov('単体・結合', '1 つ 1 つの部品が正しく動くか', 'pytest(約 2,160 件)', true),
  ov('シナリオ回帰', '本物のサーバーで OSPF・BGP・STP が通しで動くか', 'scenario_regression(12 本)', true),
  ov('機種×プロトコル', '3 機種 × 4 プロトコルの正常・障害・復旧・フラップ', '総当たり 144 項目', true),
  ov('LLM による判定', '文字列の一致では書きにくい「意味として正しいか」', 'llm_judge', true),
  ov('本物のツール', '監視・自動化ツールから見て正しいか', 'snmpwalk・gnmic・pyATS など', false),
  ov('ルートインジェクター', '外から本物の RIP / BGP を打ち込み、受け取って広めるか', 'route_injector_cli', false),
  ov('実環境', '自宅の本物の Catalyst で SNMP・gNMI・trap', '実機', false),
  ov('CI', '「自分の環境では通る」を防ぐ', 'GitHub Actions', false),
], { x: 0.5, y: 1.15, w: 9.0, colW: [1.9, 4.4, 2.7], fontSize: 11, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.39, valign: 'middle', objectName: 'overview table' });
txt(s, [{ text: '水色', options: { color: C.accent1, bold: true } }, { text: ' = 作り物の中で確かめる   ' },
        { text: '橙', options: { color: C.accent2, bold: true } }, { text: ' = 外から本物で叩く。片方で漏れたバグをもう片方が拾う' }],
    { x: 0.5, y: 4.82, w: 9, h: 0.3, fontSize: 11 });
s.addNotes('試験は大きく 8 種類あります。上の 4 つは作り物の中で確かめる試験、下の 4 つは外から本物で叩く試験です。STP の実バグ 2 件も、単体試験は通っていて、本物のツールで数値を見て初めて見つかりました。両方あることで漏れが減ります。');

// 6c. 自律型ラボ検証
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('AI に障害を直させ、決まった手順で判定する', { placeholder: 'title' });
const auto = [
  ['課題', '壊したラボと正解', C.accent2],
  ['観察', '症状を見る', C.accent1],
  ['絞り込み', '原因を 1 つに', C.accent1],
  ['修正', '最小限の設定', C.accent1],
  ['確認', '決まった手順で', C.accent5],
];
auto.forEach(([h, b, col], i) => {
  const x = 0.55 + i * 1.86;
  hex(s, x + 0.35, 1.1, 0.62, col, String(i + 1), 'autolab hex ' + (i + 1));
  txt(s, h, { x, y: 1.7, w: 1.32, h: 0.3, fontSize: 13, bold: true, color: C.background1, align: 'center' });
  txt(s, b, { x, y: 2.0, w: 1.32, h: 0.35, fontSize: 11, align: 'center' });
  if (i < auto.length - 1) {
    s.addShape(SH.RIGHT_ARROW, { x: x + 1.38, y: 1.33, w: 0.4, h: 0.22, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'autolab arrow ' + (i + 1) });
  }
});
txt(s, '確認が通らなければ、ラボを壊れた状態に作り直して 2 からやり直す', { x: 0.5, y: 2.42, w: 9, h: 0.3, fontSize: 11, color: C.accent2, align: 'center' });
card(s, 0.5, 2.85, 4.35, 2.2, 'autolab guard card');
txt(s, '暴走させない仕組み', { x: 0.75, y: 2.98, w: 3.9, h: 0.32, fontSize: 14, bold: true, color: C.accent3 });
txt(s, [
  { text: 'reload・write erase などは実行しない', options: { bullet: true, breakLine: true } },
  { text: '手数・作り直し・時間に上限', options: { bullet: true, breakLine: true } },
  { text: '同じコマンドで同じ結果が 3 回なら止める', options: { bullet: true, breakLine: true } },
  { text: '1 手ごとに「何を確かめたいか」を書かせて証跡に残す', options: { bullet: true } },
], { x: 0.75, y: 3.35, w: 3.95, h: 1.65, fontSize: 11, paraSpaceAfter: 4 });
const JH = { bold: true, color: C.text1, fill: { color: C.accent5 }, fontSize: 11 };
const jr = (a, b, col) => [{ text: a, options: { bold: true, color: col } }, { text: b }];
s.addTable([
  [{ text: '判定', options: JH }, { text: '意味', options: JH }],
  jr('正解どおり', '正解と同じ変更で直った', THEME.colors.accent5),
  jr('別解', '違う直し方。別の AI が同じ考え方と判定', THEME.colors.accent5),
  jr('人が確認', '直ったが判定できない。解けた数に入れない', THEME.colors.accent2),
  jr('未解決', '直っていない・静的経路などの近道', THEME.colors.accent3),
], { x: 5.15, y: 2.85, w: 4.35, colW: [1.2, 3.15], fontSize: 10.5, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'autolab judge table' });
s.addNotes('AI に障害チケットを渡して、エミュレータ上のラボで原因を調べて直させる仕組みを作りました。直ったかどうかは AI に聞かず、経路表と ping という決まった手順で判定します。確認が通らなければラボを壊れた状態に作り直してやり直させます。reload のような危ないコマンドは実行せず、手数や時間に上限を設け、同じことを繰り返したら止めます。正解と違う直し方は別の AI に判定させ、判定できないときは合格にしません。AI は Ollama などの OpenAI 互換 API でも、Claude Code から MCP 経由でもつなげます。');

// 6d. 課題を作るとエミュレータの穴が見つかる
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('課題を作るだけで、エミュレータの穴が見つかった', { placeholder: 'title' });
const AH = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 11 };
const ar = (a, b, c) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }, { text: c, options: { color: THEME.colors.accent5, bold: true } }];
s.addTable([
  [{ text: '課題(OSPF の 3 台)', options: AH }, { text: '作る前のエミュレータ', options: AH }, { text: '結果', options: AH }],
  ar('エリア違い', '直しても隣接が戻らない', '解ける'),
  ar('Hello 間隔の違い', 'IF の設定を無視、隣接が張れたまま', '解ける'),
  ar('passive-interface', 'IF を指定すると効かない', '解ける'),
  ar('MD5 認証キーの違い', '認証のコマンドが動いていない', '解ける'),
  ar('network 文の抜け', '後から足しても経路が出ない', '解ける'),
  ar('サブネット違い・shutdown', '問題なし', '解ける'),
], { x: 0.5, y: 1.15, w: 5.6, colW: [1.8, 2.9, 0.9], fontSize: 10.5, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.45, valign: 'middle', objectName: 'autolab fault table' });
txt(s, '7 課題すべて、正解を入れると「正解どおり」で直る(1 課題 13〜26 秒)', { x: 0.5, y: 4.4, w: 5.6, h: 0.5, fontSize: 11, color: C.accent1 });
card(s, 6.35, 1.15, 3.15, 3.9, 'autolab mcp card');
hex(s, 6.6, 1.32, 0.5, C.accent4, '', 'autolab mcp hex');
txt(s, 'MCP で外の AI から', { x: 7.2, y: 1.36, w: 2.2, h: 0.42, fontSize: 14, bold: true, color: C.background1, valign: 'middle' });
txt(s, [
  { text: 'Claude が正解を見ずに Hello 間隔の課題を解いた: 7 手・72 秒で「正解どおり」', options: { bullet: true, breakLine: true } },
  { text: 'AI に見せる道具は 5 つだけ(チケット・コマンド・ログ・確認・終了)。作り直しや正解は見せない', options: { bullet: true, breakLine: true } },
  { text: 'Ollama などでの実行は、手元の PC で試す(サンドボックスから届かない)', options: { bullet: true } },
], { x: 6.6, y: 1.95, w: 2.75, h: 3.0, fontSize: 11, paraSpaceAfter: 6 });
s.addNotes('課題を作るときは、障害を入れて本当に壊れるか、正解を入れて本当に直るかを先に確かめます。これをやったところ、7 つのうち 5 つの課題で、エミュレータの OSPF 側に穴が見つかりました。エリア違いを直しても隣接が戻らない、インタフェースの Hello 間隔を無視する、passive-interface を IF 指定すると効かない、MD5 認証のコマンドが動いていない、後から足した network 文の経路が出ない、の 5 つです。直したあとは、7 課題すべてが正解で直ることを確かめています。Claude Code が MCP 経由で外の AI として、正解を見ずに Hello 間隔の課題を解き、7 手・72 秒で正解どおりに直しました。Ollama などのローカル AI での実行は、サンドボックスからモデルを取れないので、手元の PC で試します。');

// 9c. 知らないうちに CI/CD
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'テストと CI/CD' });
s.addText('知らないうちに CI/CD を回している', { placeholder: 'title' });
const cicdFlow = [
  ['人', '「やって」', C.accent2],
  ['Claude', '作業ブランチに push', C.accent1],
  ['CI', 'GitHub が全試験を自動で', C.accent5],
  ['人', '「取り込んで」', C.accent2],
  ['CD', 'main を Render が公開', C.accent4],
];
cicdFlow.forEach(([who, what, col], i) => {
  const x = 0.55 + i * 1.86;
  hex(s, x + 0.35, 1.15, 0.62, col, String(i + 1), 'flow hex ' + (i + 1));
  txt(s, who, { x, y: 1.75, w: 1.32, h: 0.3, fontSize: 13, bold: true, color: C.background1, align: 'center' });
  txt(s, what, { x, y: 2.05, w: 1.32, h: 0.5, fontSize: 11, align: 'center' });
  if (i < cicdFlow.length - 1) {
    s.addShape(SH.RIGHT_ARROW, { x: x + 1.38, y: 1.38, w: 0.4, h: 0.22, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'flow arrow ' + (i + 1) });
  }
});
card(s, 0.5, 2.75, 4.35, 2.05, 'ci card');
card(s, 5.15, 2.75, 4.35, 2.05, 'cd card');
txt(s, 'CI(継続的インテグレーション)', { x: 0.75, y: 2.9, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: C.accent5 });
txt(s, '変更を小さく何度も混ぜ、そのたびに自動で全部試す。ここでは push のたびに GitHub Actions が pytest 約 2,200 件とシナリオ回帰を回す(約 20 分)。赤なら直すまで取り込まない', { x: 0.75, y: 3.3, w: 3.9, h: 1.4, fontSize: 11.5 });
txt(s, 'CD(継続的デリバリー)', { x: 5.4, y: 2.9, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: C.accent4 });
txt(s, '試験に通ったものを、いつでも出せる状態に保って出す。ここでは main を常に緑に保ち、Render の公開版(network-lab-emulator.onrender.com)が main から作られる', { x: 5.4, y: 3.3, w: 3.9, h: 1.4, fontSize: 11.5 });
txt(s, '例: 設定例を変えたのに試験を直し忘れた push を、CI が赤で止めた(11/21)', { x: 0.75, y: 4.2, w: 3.9, h: 0.5, fontSize: 11, color: C.accent5 });
txt(s, '例: 赤いコミットのある PR は、緑になるまで「取り込んで」を待つ', { x: 5.4, y: 4.2, w: 3.9, h: 0.5, fontSize: 11, color: C.accent4 });
txt(s, '用語を知らなくても、「やって」と「取り込んで」の 2 つの言葉が CI/CD のスイッチになっている', { x: 0.5, y: 4.88, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('CI/CD という言葉を意識しなくても、この開発は CI/CD の形で回っています。人が「やって」と言うと、Claude が作業ブランチに push し、そのたびに GitHub Actions が約 2,200 件の試験とシナリオ回帰を自動で流します。これが CI です。緑になってから人が「取り込んで」と言うと main に入り、公開版は main から作られます。これが CD です。人は用語を知らなくても、2 つの言葉で承認の関門を握っています。');

// 7. CI が落ちたとき
pres.addSection({ title: '失敗への対応' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: '失敗への対応' });
s.addText('CI が落ちたら、再実行ではなく原因を探す', { placeholder: 'title' });
const cases = [
  ['L2 ループ', '裏の定期処理が、テストより先に警報を出していた', 'テスト中は定期処理を止め、検知を直接呼ぶ', C.accent2],
  ['STP の復旧ログ', 'no shutdown の途中で BPDU がポートを作り直し、相手側の up ログが出ない', 'エミュレータの実バグ。落としたポートは復旧処理だけが作り直す', C.accent3],
  ['RIP のシナリオ', 'フィルタより先に経路が隣へ届くことがあった', 'distribute-list を network の前に入れる', C.accent2],
];
cases.forEach(([h, cause, fix, col], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.25, 2.85, 3.65, 'case card ' + (i + 1));
  hex(s, x + 0.25, 1.45, 0.5, col, i === 1 ? '警' : '注', 'case hex ' + (i + 1), i === 1 ? C.background1 : C.text1);
  txt(s, h, { x: x + 0.9, y: 1.5, w: 1.8, h: 0.45, fontSize: 15, bold: true, color: C.background1, valign: 'middle' });
  txt(s, '原因', { x: x + 0.25, y: 2.15, w: 2.4, h: 0.3, fontSize: 11, bold: true, color: C.accent6 });
  txt(s, cause, { x: x + 0.25, y: 2.45, w: 2.4, h: 1.05, fontSize: 12 });
  txt(s, '直し方', { x: x + 0.25, y: 3.5, w: 2.4, h: 0.3, fontSize: 11, bold: true, color: C.accent6 });
  txt(s, fix, { x: x + 0.25, y: 3.8, w: 2.4, h: 1.0, fontSize: 12, color: C.background1 });
});
s.addNotes('ある日、GitHub の CI で落ちたのは 3 件でした。どれも「時々落ちる」で片付けず、原因を突き止めました。2 件目の STP は、テストではなくエミュレータ自体の実バグでした。');

// 8. 再現してから直す
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: '失敗への対応' });
s.addText('まず同じ失敗を手元で再現する', { placeholder: 'title' });
card(s, 0.5, 1.25, 4.35, 3.2, 'before card');
card(s, 5.15, 1.25, 4.35, 3.2, 'after card');
txt(s, '直す前のコード', { x: 0.8, y: 1.45, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: C.accent3 });
txt(s, '「ループを閉じた直後に 2.5 秒待つ」をテストに一時的に足すと、CI と全く同じ失敗が毎回起きる', { x: 0.8, y: 1.95, w: 3.8, h: 1.1, fontSize: 13 });
s.addText('assert (0 == 1)\n1 failed', { x: 0.8, y: 3.2, w: 3.8, h: 0.9, fontFace: 'Courier New', fontSize: 14, color: C.accent3, fill: { color: C.text1 }, margin: 8, isTextBox: true, objectName: 'before output' });
txt(s, '直した後のコード', { x: 5.45, y: 1.45, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: C.accent5 });
txt(s, '同じ 2.5 秒の待ちを入れても通る。待ちを外して全体テストと CI でもう一度確かめる', { x: 5.45, y: 1.95, w: 3.8, h: 1.1, fontSize: 13 });
s.addText('29 passed', { x: 5.45, y: 3.2, w: 3.8, h: 0.9, fontFace: 'Courier New', fontSize: 14, color: C.accent5, fill: { color: C.text1 }, margin: 8, isTextBox: true, objectName: 'after output' });
txt(s, '再現できない修正は「たまたま通った」と区別がつかない', { x: 0.5, y: 4.65, w: 9, h: 0.35, fontSize: 13, italic: true, color: C.accent2 });
s.addNotes('時々しか落ちないテストは、落ちる条件を意図的に作って再現します。今回は待ち時間を 2.5 秒足すと、CI と同じ assert (0 == 1) が毎回出ました。直した後は同じ条件でも通ることを確かめています。');

// 9. 見つかった実バグ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: '失敗への対応' });
s.addText('確かめる中で見つかった実バグ(例)', { placeholder: 'title' });
const bugs = [
  ['STP', 'SVI のサブネットが違うと BPDU が届かず、2 台とも「ルート」のまま'],
  ['STP', 'no shutdown で戻したとき、相手側の up ログが出ず LINK DOWN が残る'],
  ['カウンタ', '1/30 を 60 回足すと 1.999… になり、LLDP を 1 個少なく数えていた'],
  ['SNMP', 'L2 のアクセスポートが IF-MIB に出ず、流量を読めなかった'],
  ['PC', 'ping -c / -s でカウンタが動かず、ifconfig で IP が設定されなかった'],
  ['スキャン', '最後の 1 台の途中で止めると「停止」が「完了」で上書きされる'],
];
bugs.forEach(([tag, b], i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const x = 0.5 + col * 4.6, y = 1.25 + row * 1.2;
  hex(s, x, y, 0.55, C.accent3, '!', 'bug hex ' + (i + 1), C.background1);
  txt(s, tag, { x: x + 0.7, y: y + 0.0, w: 3.6, h: 0.3, fontSize: 12, bold: true, color: C.accent3 });
  txt(s, b, { x: x + 0.7, y: y + 0.3, w: 3.7, h: 0.8, fontSize: 12 });
});
s.addNotes('作った機能を本物のツールで確かめると、関係する別の場所のバグも見つかります。見つけて直した実バグの例がこの 6 件です。STP の 1 件目は、SNMP のカウンタを確かめている最中に気づきました。最後の 1 件は、CI でだけ時々落ちていた試験の原因を探して見つけた、停止のタイミングの不具合です。');

// 9b. ある 1 日の実況
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: '失敗への対応' });
s.addText('ある 1 日の実況(2026-11-20)', { placeholder: 'title' });
const day = [
  ['CI', '午前の PR で、GitHub の試験が 3 件落ちる', C.accent3],
  ['再現して直す', '手元で同じ失敗を再現。うち 1 件は STP の実バグ(復旧ログが出ない)', C.accent3],
  ['依頼', '「各機器のポートの SNMP カウンタを」', C.accent1],
  ['作る・確かめる', '全体 2,134 件が通る。snmpwalk で「STP が 2 台ともルート」に気づく', C.accent2],
  ['原因', 'BPDU が「同じ IP サブネットか」の判定に入っていた。外して直す', C.accent3],
  ['取り込み', '緑を確かめて main へ。この資料にまとめる', C.accent5],
];
day.forEach(([h, b, col], i) => {
  const y = 1.12 + i * 0.64;
  hex(s, 0.6, y, 0.48, col, String(i + 1), 'day hex ' + (i + 1), col === C.accent3 ? C.background1 : C.text1);
  txt(s, h, { x: 1.25, y: y + 0.04, w: 1.75, h: 0.35, fontSize: 14, bold: true, color: C.background1 });
  txt(s, b, { x: 3.0, y: y + 0.04, w: 6.5, h: 0.35, fontSize: 12 });
});
s.addNotes('2026-11-20 の 1 日の流れです。午前は、PR の GitHub の試験が 3 件落ちました。手元で同じ失敗を再現して直し、うち 1 件は STP の復旧ログが出ないエミュレータの実バグでした。午後はポートの SNMP カウンタを頼まれて実装し、全体試験も通りました。ところが本物の snmpwalk で数値を見ていると、STP が 2 台ともルートのままになっていることに気づきました。原因は、L2 の BPDU が IP のサブネット判定に入っていたことでした。直して緑を確かめ、main に取り込みました。');

// 10. 役割分担
pres.addSection({ title: 'まとめ' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('人が決めること、Claude が進めること', { placeholder: 'title' });
card(s, 0.5, 1.25, 4.35, 3.6, 'human card');
card(s, 5.15, 1.25, 4.35, 3.6, 'claude card');
hex(s, 0.8, 1.45, 0.55, C.accent2, '人', 'human hex');
hex(s, 5.45, 1.45, 0.55, C.accent1, 'AI', 'claude hex');
txt(s, '人', { x: 1.5, y: 1.5, w: 3, h: 0.45, fontSize: 18, bold: true, color: C.background1, valign: 'middle' });
txt(s, 'Claude', { x: 6.15, y: 1.5, w: 3, h: 0.45, fontSize: 18, bold: true, color: C.background1, valign: 'middle' });
const humanList = ['何を作るか・優先順位を決める', '画面の見た目を判断する', '自宅の実機(Catalyst)で試す', '「main に取り込んで」と決める'];
const claudeList = ['コードを読み、実装し、テストを書く', '本物のツールで動きを確かめる', 'CI の失敗の原因を探して直す', 'ドキュメントと変更まとめを書く'];
txt(s, humanList.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < humanList.length - 1 } })), { x: 0.8, y: 2.25, w: 3.8, h: 2.4, fontSize: 14, paraSpaceAfter: 8 });
txt(s, claudeList.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < claudeList.length - 1 } })), { x: 5.45, y: 2.25, w: 3.8, h: 2.4, fontSize: 14, paraSpaceAfter: 8 });
s.addNotes('人が決めるのは方向と判断です。何を作るか、見た目はどうか、自宅の実機で試すか、main に取り込むか。手を動かして確かめる部分は Claude が進めます。');

// 11. 安全装置
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('勝手に進めすぎないための決まり', { placeholder: 'title' });
const rules = [
  ['main への取り込みは、人が頼んだときだけ', 'CI が緑でも、指示が無ければマージしない'],
  ['履歴を書き換えない', '強制 push が止められたときは、普通のマージで対応した'],
  ['秘密はコミットしない', 'API キーは環境変数。証明書は .gitignore'],
  ['テストを消して緑にしない', '落ちたテストは原因を直す。スキップや無効化はしない'],
];
rules.forEach(([h, b], i) => {
  const y = 1.25 + i * 0.9;
  hex(s, 0.5, y, 0.6, C.accent5, String(i + 1), 'rule hex ' + (i + 1));
  txt(s, h, { x: 1.3, y: y + 0.02, w: 8, h: 0.35, fontSize: 15, bold: true, color: C.background1 });
  txt(s, b, { x: 1.3, y: y + 0.38, w: 8, h: 0.4, fontSize: 12 });
});
s.addNotes('AI に任せる範囲が広いほど、決まりが大事です。強制 push が環境側で止められたときも、通常のマージで対応しました。main への取り込みは「取り込んで」と言われたときだけ行います。');

// 11a0. Skill・フック・ハーネスの違い
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('Rules・Skill・フック・ハーネスの違い', { placeholder: 'title' });
txt(s, 'AI を「新しく入った人」、ハーネスを「職場」にたとえると分かりやすい', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 12, color: C.accent1 });
const HH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 10.5 };
const hb = (t, col) => ({ text: t, options: { bold: true, color: col || C.background1 } });
s.addTable([
  [{ text: '名前', options: HH }, { text: 'たとえ', options: HH }, { text: '何をするか', options: HH }, { text: '守られ方', options: HH }, { text: 'この開発の例', options: HH }],
  [hb('ハーネス'), { text: '職場そのもの(机・道具・入館証・上司への確認)' }, { text: 'AI モデルに道具を渡し、権限を聞き、会話をまとめる仕組み' }, hb('土台', C.accent6), { text: 'Claude Code 本体' }],
  [hb('Rules'), { text: '職場の決まり・申し送り' }, { text: '毎回、最初に読ませる約束ごと' }, hb('読んで従う', C.accent2), { text: 'CLAUDE.md(約 2,900 行)' }],
  [hb('Skill'), { text: '作業ごとの手順書' }, { text: '必要になったときだけ開く手順' }, hb('読んで従う', C.accent2), { text: '.claude/skills/ の 5 つ(全体テスト・PR など)' }],
  [hb('フック'), { text: '自動改札・ゲート' }, { text: '決めた場面で毎回必ず動くチェック' }, hb('必ず動く', C.accent5), { text: 'コミット前の秘密の検査(1 つ)' }],
], { x: 0.5, y: 1.38, w: 9.0, colW: [1.15, 2.15, 2.6, 1.15, 1.95], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.52, valign: 'middle', objectName: 'harness terms table' });
card(s, 0.5, 4.15, 4.4, 0.85, 'ask card');
card(s, 5.1, 4.15, 4.4, 0.85, 'gate card');
txt(s, 'Rules・Skill = お願い', { x: 0.65, y: 4.22, w: 4.1, h: 0.28, fontSize: 12, bold: true, color: C.accent2 });
txt(s, 'AI が読んで従う。読み飛ばしや、呼び忘れがあり得る', { x: 0.65, y: 4.52, w: 4.1, h: 0.42, fontSize: 10 });
txt(s, 'フック = 仕組み', { x: 5.25, y: 4.22, w: 4.1, h: 0.28, fontSize: 12, bold: true, color: C.accent5 });
txt(s, 'ハーネスが AI と関係なく毎回実行する。絶対に止めたいことはこちら', { x: 5.25, y: 4.52, w: 4.1, h: 0.42, fontSize: 10 });
s.addNotes('言葉が多いので、AI を新しく入った人、ハーネスを職場にたとえます。ハーネスは職場そのもので、机や道具や入館証、上司に確認する流れにあたります。AI モデルに道具を渡し、危ない操作の前に権限を聞き、長い会話をまとめる仕組みです。この開発では Claude Code 本体です。Rules は職場の決まりや申し送りで、毎回最初に読ませる約束ごとです。この開発では CLAUDE.md で、約 2,900 行あります。Skill は作業ごとの手順書で、必要になったときだけ開きます。この開発では全体テストから push まで、PR とマージなど 5 つを作りました。フックは自動改札で、決めた場面で毎回必ず動くチェックです。この開発では、コミットの前に秘密が入っていないかを検査するフックを 1 つ入れました。大事な違いは守られ方です。Rules と Skill は AI が読んで従うお願いなので、読み飛ばしや呼び忘れがあり得ます。フックはハーネスが AI と関係なく毎回実行する仕組みなので、絶対に止めたいことはフックに回します。');

// 11a. プロンプト・Rules・Skills・ハーネスはどこまで自動になるか
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('Rules・Skills・ハーネスはどこまで自動になるか', { placeholder: 'title', fontSize: 22 });
txt(s, 'プロンプトも含め、自動で載る流れは来ている。ただし全部ではなく、人が握り続ける部分と分かれてきた', { x: 0.5, y: 1.0, w: 9, h: 0.35, fontSize: 12, color: C.accent1 });
const autoCols = [
  ['自動化が進む部分', C.accent5, [
    ['Rules・メモリ', '会話や作業から好みや規約を拾って書き溜める。/init でルールファイルの雛形'],
    ['Skills', '繰り返す手順をスキルにする流れ。Claude にも、スキルを勧める・作る仕組みがある(skill-creator など)'],
    ['ハーネス', 'ツール選択・文脈の圧縮・サブエージェントへの分担・権限確認は製品側が受け持つ'],
  ]],
  ['任せきれない部分', C.accent3, [
    ['膨らむ・古くなる', '一時的な指示が恒久ルールに残る、矛盾が混ざる。多いほど文脈を食い精度が落ちる'],
    ['正解は人が決める', '命名規則・設計書の粒度など、作業ログからは推測できない判断基準'],
    ['安全と責任', '権限や外部操作に関わるルールは、人が確かめて承認してから入れる'],
  ]],
  ['落としどころ', C.accent2, [
    ['ハーネス', '基本はおまかせ。詰まりが見えたときだけ手を入れる'],
    ['Rules・Skills', 'AI に下書きと提案をさせ、採否と剪定は人が握る'],
    ['プロンプト', '毎回書くものから、出力の形と判断基準を伝える薄いものへ'],
  ]],
];
autoCols.forEach(([head, col, items], ci) => {
  const x = 0.5 + ci * 3.05;
  card(s, x, 1.45, 2.9, 3.3, 'auto card ' + (ci + 1));
  txt(s, head, { x: x + 0.15, y: 1.53, w: 2.6, h: 0.32, fontSize: 13, bold: true, color: col });
  items.forEach(([h, b], i) => {
    const y = 1.92 + i * 0.93;
    txt(s, h, { x: x + 0.15, y, w: 2.6, h: 0.26, fontSize: 11, bold: true, color: C.background1 });
    txt(s, b, { x: x + 0.15, y: y + 0.27, w: 2.62, h: 0.62, fontSize: 9.5 });
  });
});
txt(s, 'この開発の例: ルールの書き溜め(CLAUDE.md)は約 2,900 行に育った。役に立つ一方、古い記述の手入れが要る', { x: 0.5, y: 4.85, w: 9, h: 0.3, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('プロンプト、Rules、Skills、ハーネスは、最近は製品が自動で載せてくれる流れが来ています。ただ、全部が自動になるわけではなく、自動になる部分と人が握り続ける部分に分かれてきています。自動化が進んでいるのは三つです。Rules やメモリは、会話や作業の中から好みや規約を拾って書き溜める方式が増え、/init のようにコードベースを読んでルールファイルの雛形を作る機能も標準になりました。Skills は、繰り返している手順をスキルにする流れが出てきていて、Claude にもスキルを勧める仕組みや、skill-creator のようにスキルを作る仕組みがあります。ハーネス、つまりツールの選び方、文脈の圧縮、サブエージェントへの分担、権限の確認は、利用者が設計しなくても製品側が面倒を見るようになりました。プロンプトの書き方より、ハーネスの設計が性能を左右するという見方も広がっています。一方で任せきれない部分もあります。自動で書き溜めたルールは膨らみやすく、古くなります。一時的な指示が恒久ルールとして残ったり、矛盾する指示が混ざったりし、ルールが増えるほど文脈を食って精度も落ちます。何が正解かは人にしか決められません。このお客様ではこの命名規則、この設計書はこの粒度、といった判断基準は、作業ログから推測できる範囲を超えます。安全や責任に関わるルールは、人が確かめて承認してから入れるべきです。自動で入ったものが権限や外部操作の動きを変えると、後から追えなくなります。落としどころは、ハーネスは基本おまかせで詰まりが見えたときだけ手を入れる、Rules と Skills は AI に下書きと提案をさせて採否と剪定は人が握る、プロンプトは毎回書くものから出力の形と判断基準を伝える薄いものに変わっていく、の三つです。この開発でも、ルールを書き溜めた CLAUDE.md は約 2,900 行に育ちました。役に立つ一方で、古い記述の手入れが要っています。');

// 11a1. AI だけでは決められない部分
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('スキルやフックを書くのは AI、決めるのは人', { placeholder: 'title', fontSize: 24 });
txt(s, 'スキルのファイルは数分で書ける。AI だけでは決められないのは次の 3 つ', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 12, color: C.accent1 });
const decide = [
  ['1. 何を書くか', C.accent2, [
    '今回の 5 つの中身は、これまでの失敗と人の指摘から来ている',
    '例: 保存設定が混ざって全体テストが落ちた、API のキー違いが黙って無視された、「マージは頼まれたときだけ」',
    'CLAUDE.md に溜まっていたから書けた。材料が無いと一般論になる',
  ]],
  ['2. スキルかフックか', C.accent5, [
    'スキルは読んで従うもの。使われない・読み飛ばされることがある',
    'フックはハーネスが毎回必ず実行する',
    '何をフックに回すか(秘密のコミット、main への直接 push など)は、AI をどこまで信用するかの判断',
  ]],
  ['3. 効いているかの確認', C.accent3, [
    '書いただけでは、呼ばれるか・結果が良くなるかは分からない',
    'skill-creator には、スキルあり・なしで同じ依頼を流して比べる仕組みがある',
    '今回の 5 つは、まだ比べていない',
  ]],
];
decide.forEach(([head, col, items], ci) => {
  const x = 0.5 + ci * 3.05;
  card(s, x, 1.4, 2.9, 2.1, 'decide card ' + (ci + 1));
  txt(s, head, { x: x + 0.15, y: 1.48, w: 2.6, h: 0.32, fontSize: 13, bold: true, color: col });
  txt(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })), { x: x + 0.15, y: 1.85, w: 2.65, h: 1.6, fontSize: 9.5, paraSpaceAfter: 4 });
});
card(s, 0.5, 3.62, 9.0, 1.42, 'local llm card');
txt(s, 'ローカル LLM でも同じ?', { x: 0.65, y: 3.7, w: 8.7, h: 0.3, fontSize: 13, bold: true, color: C.accent1 });
const local = [
  '考え方は同じ。Rules・Skill・フックはモデルではなくハーネスの機能なので、対応したハーネスにつなげば使える(対応は道具ごとに確認)',
  '小さいモデルほど手順書を読み飛ばしたり、使うべきスキルを選び損ねたりしやすい。必ず守らせたいことはフック側に寄せる比重が上がる',
];
txt(s, local.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < local.length - 1 } })), { x: 0.8, y: 4.05, w: 8.55, h: 0.95, fontSize: 10.5, paraSpaceAfter: 4 });
s.addNotes('このリポジトリでも、スキルのファイル 5 つは Claude が数分で書きました。決まった形式の文書なので、書く作業は AI で足ります。AI だけでは決められないのは 3 つです。1 つ目は何を書くかです。今回の 5 つの中身は AI が思いついたものではなく、これまでの失敗と人の指摘から来ています。前回の保存設定が混ざって全体テストが落ちたこと、装置を作る API のキーを間違えると黙って無視されたこと、マージは頼まれたときだけ、という決まりです。これらが CLAUDE.md に溜まっていたから書けました。材料が無いと、もっともらしい一般論のスキルになります。2 つ目はスキルとフックの使い分けです。スキルは AI が読んで従うものなので、使われないことや読み飛ばされることがあります。フックはハーネスが毎回必ず実行します。秘密のコミットや main への直接 push のような、絶対に止めたいことをフックに回すかどうかは、AI をどこまで信用するかという判断で、人が決めることです。3 つ目は効いているかの確認です。スキルは書いただけでは、ちゃんと呼ばれるか、結果が良くなるかが分かりません。skill-creator には、スキルあり・なしで同じ依頼を流して比べる仕組みがあり、それで初めて分かります。今回の 5 つはまだ比べていません。ローカル LLM でも考え方は同じです。Rules、Skill、フックはモデルではなくハーネスの機能なので、それに対応したハーネスにつなげば使えます。対応しているかは道具ごとに確かめてください。違いは、小さいモデルほど手順書を読み飛ばしたり、使うべきスキルを選び損ねたりしやすいことです。そのため、必ず守らせたいことをフックの側に寄せる比重が上がります。');

// 11a1b. コンテキスト/ハーネスエンジニアリング(2026年12月時点)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('コンテキストとハーネス(2026 年 12 月時点)', { placeholder: 'title', fontSize: 24 });
txt(s, '書く・探す・まとめる作業は AI と製品に移ってきた。人に残るのは「何を正とし、どこで止めるか」の判断', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
const CEH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 10.5 };
const ce = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: '', options: CEH }, { text: 'コンテキストエンジニアリング', options: CEH }, { text: 'ハーネスエンジニアリング', options: CEH }],
  [ce('何のこと'), { text: 'AI に毎回何を読ませるか(ルール・関係するファイル・ツールの結果・過去の要約)' }, { text: 'AI をどう動かすか(道具・権限・分担・フック・試験での合否)' }],
  [ce('AI・製品に任せられる'), { text: 'ファイルを探して読む、スキルを必要なときだけ開く、長い会話をまとめる、ログは要る行だけ拾う' }, { text: '道具の選択・会話の圧縮・サブエージェントへの分担、ルール・スキル・フックの下書き、失敗からの改善案' }],
  [ce('人が握る'), { text: '古い情報を消す、食い違ったとき何を正とするか、鍵やお客様の情報を見せない、量の上限' }, { text: '何を止めるか(止められる側の AI に決めさせない)、何を合格とするか、提案の採否' }],
  [ce('この開発の例'), { text: 'CLAUDE.md は約 2,900 行。冒頭に古い記述(開発ブランチ・テスト件数と時間)が残り、手入れが要る' }, { text: 'スキル 5 つは AI が書いた。フックは AI が候補を出し、人が選んで 1 つ入れた(コミット前の秘密の検査)' }],
], { x: 0.5, y: 1.38, w: 9.0, colW: [1.7, 3.65, 3.65], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: [0.34, 0.6, 0.72, 0.72, 0.72], valign: 'middle', objectName: 'context harness table' });
txt(s, '設計に時間をかける価値は下がり、承認と手入れの価値が残る。これは私たちの開発からの整理で、業界の定まった定義ではない', { x: 0.5, y: 4.72, w: 9, h: 0.4, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('2026 年 12 月時点での、コンテキストエンジニアリングとハーネスエンジニアリングについての私たちの整理です。業界で定まった定義ではなく、この開発で見えたことからの整理です。コンテキストエンジニアリングは、AI に毎回何を読ませるかを決めることです。ルール、関係するファイル、ツールの結果、過去のやり取りの要約などが入ります。ハーネスエンジニアリングは、AI をどう動かすかを決めることで、道具、権限、分担、フック、試験での合否が入ります。どちらも、書く・探す・まとめる作業は AI と製品に移ってきました。ファイルを探して読む、スキルを必要なときだけ開く、長い会話をまとめる、ログは要る行だけ拾う。道具の選択や会話の圧縮、サブエージェントへの分担は製品が受け持ち、ルールやスキルやフックの下書き、失敗からの改善案も AI が出せます。人に残るのは判断です。コンテキストでは、古い情報を消すこと、食い違ったときに何を正とするか、鍵やお客様の情報を見せないこと、量の上限を意識すること。ハーネスでは、何を止めるかです。止められる側の AI に、自分を縛るルールを決めさせてはいけません。それから、何を合格とするか、提案を採るか捨てるかも人が決めます。この開発の例では、ルールを書き溜めた CLAUDE.md は約 2,900 行になり、冒頭には開発ブランチやテストの件数と時間など、古くなった記述が残っています。書き溜めは自動でも、消す判断は人が要ります。スキル 5 つは AI が書きました。フックは、AI が候補を出し、人が選んで、コミット前の秘密の検査を 1 つ入れました。まとめると、一から設計することに時間をかける価値は下がり、承認と手入れの価値が残ります。');

// 11a1c. ハーネスはどこまで AI に任せられるか
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('ハーネスは、かなりの部分を AI に任せられる', { placeholder: 'title', fontSize: 24 });
txt(s, '組み立ても手入れも AI ができる。人は「止める線」と「採るかどうか」だけを握れば回る', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 12, color: C.accent1 });
const delegate = [
  ['製品がやる(何もしなくてよい)', C.accent5, [
    '道具の選択、長い会話のまとめ',
    'サブエージェントへの分担',
    '危ない操作の前に確認を聞く',
  ]],
  ['AI に頼めばやる', C.accent1, [
    'スキル・ルール・フックの下書き(この開発のスキル 5 つは数分)',
    '作業の履歴から、許可してよい操作の一覧を提案',
    '失敗の記録から、手順への追記を提案',
    'スキルあり・なしで同じ依頼を流して比べる',
  ]],
  ['人が握る', C.accent3, [
    '何を止めるか(秘密のコミット、main への push など)',
    '何を合格とするか',
    '提案を採るか、捨てるか',
  ]],
];
delegate.forEach(([head, col, items], ci) => {
  const x = 0.5 + ci * 3.05;
  card(s, x, 1.4, 2.9, 2.35, 'delegate card ' + (ci + 1));
  txt(s, head, { x: x + 0.15, y: 1.48, w: 2.6, h: 0.32, fontSize: 12.5, bold: true, color: col });
  txt(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })), { x: x + 0.15, y: 1.85, w: 2.65, h: 1.85, fontSize: 10, paraSpaceAfter: 4 });
});
card(s, 0.5, 3.88, 9.0, 1.15, 'delegate flow card');
txt(s, '任せ方の流れ', { x: 0.65, y: 3.94, w: 8.7, h: 0.28, fontSize: 12, bold: true, color: C.accent2 });
const dFlow = ['① 失敗や手間を記録する(AI)', '② 直し方を提案する(AI)', '③ 採るか決める(人)', '④ 入れて試し、比べる(AI)', '⑤ 古くなったら消す案を出す(AI)→ 決める(人)'];
txt(s, dFlow.join('　'), { x: 0.65, y: 4.24, w: 8.7, h: 0.45, fontSize: 10 });
txt(s, 'Claude Code では、履歴から許可の一覧を提案する仕組みや、フックを設定する仕組みもスキルとして用意されている', { x: 0.65, y: 4.74, w: 8.7, h: 0.25, fontSize: 9.5, italic: true, color: C.accent6 });
s.addNotes('ハーネスは、かなりの部分を AI に任せられます。三つに分けて考えます。一つ目は製品がやる部分で、利用者は何もしなくてよいところです。道具の選び方、長い会話のまとめ、サブエージェントへの分担、危ない操作の前に確認を聞くこと。二つ目は、AI に頼めばやる部分です。スキル、ルール、フックの下書きは AI が書けます。この開発でも、スキル 5 つは Claude が数分で書きました。作業の履歴から、許可してよい操作の一覧を提案させることもできますし、失敗の記録から手順への追記を提案させることも、スキルあり・なしで同じ依頼を流して比べることもできます。三つ目が人が握る部分で、何を止めるか、何を合格とするか、提案を採るか捨てるかです。止められる側の AI に、止める線を決めさせないのが大事です。任せ方の流れは、失敗や手間を AI が記録し、直し方を AI が提案し、採るかを人が決め、入れて試して比べるのを AI がやり、古くなったら消す案を AI が出して人が決める、という形です。Claude Code では、作業の履歴から許可の一覧を提案する仕組みや、フックを設定する仕組みもスキルとして用意されています。つまり、ハーネスを一から人が組む時代ではなく、AI が組み、人が線を引く時代になってきています。');

// 11a1d. プロンプトも AI が補ってくれる
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('プロンプトも、AI が補ってくれる', { placeholder: 'title', fontSize: 24 });
txt(s, '大事なのは「どう書くか」から「何を伝えるか」へ。伝えるべき前提が AI の手元にあるかが効く', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 12, color: C.accent1 });
const pcols = [
  ['AI が補ってくれるもの', C.accent5, [
    '曖昧な依頼から意図を推測する',
    '足りない前提を、会話・ファイル・ルールから探す',
    '決めきれないときは聞き返す',
    '書き方の作法(役割を与える・手順を細かく指示する、はほぼ不要に)',
  ]],
  ['人の言葉が要るもの', C.accent3, [
    '目的と合格の基準(何ができたら完成か)',
    'AI が知りようのない事実(お客様の事情・社内の決まり・書いていない方針)',
    '推測が外れたときの訂正',
  ]],
];
pcols.forEach(([head, col, items], ci) => {
  const x = 0.5 + ci * 4.6;
  card(s, x, 1.4, 4.4, 2.1, 'prompt card ' + (ci + 1));
  txt(s, head, { x: x + 0.15, y: 1.48, w: 4.1, h: 0.32, fontSize: 13, bold: true, color: col });
  txt(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })), { x: x + 0.15, y: 1.85, w: 4.1, h: 1.6, fontSize: 10.5, paraSpaceAfter: 4 });
});
card(s, 0.5, 3.62, 9.0, 1.4, 'prompt example card');
txt(s, 'この開発の例', { x: 0.65, y: 3.68, w: 8.7, h: 0.28, fontSize: 12, bold: true, color: C.accent2 });
const pex = [
  '依頼は「お願いします」「パワポに追記して」のように短い。それでも通じるのは、直前の会話・CLAUDE.md・スキルの説明から「どの資料の、どこに、どの形で」を補っているから',
  '通じるのは過去の訂正が残っているから。まったく新しい場所で同じ一言を投げても、同じ精度にはならない',
];
txt(s, pex.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < pex.length - 1 } })), { x: 0.8, y: 4.0, w: 8.55, h: 0.98, fontSize: 10.5, paraSpaceAfter: 4 });
s.addNotes('プロンプトの書き方も、かなり AI が補ってくれるようになりました。AI が補ってくれるのは、曖昧な依頼から意図を推測すること、足りない前提を会話やファイルやルールから探すこと、決めきれないときに聞き返すこと、それから書き方の作法です。以前よく言われた、役割を与える、手順を細かく指示する、といった工夫はほぼ要らなくなりました。一方で、人の言葉が要るものも残っています。目的と合格の基準、つまり何ができたら完成かは、AI には推測しきれません。お客様の事情、社内の決まり、まだどこにも書いていない方針のように、AI が知りようのない事実も人が伝える必要があります。そして、推測が外れたときの訂正です。この開発でも、依頼は「お願いします」「パワポに追記して」のように短いことが多いです。それでも通じるのは、直前の会話、CLAUDE.md、スキルの説明から、どの資料の、どこに、どの形で、を AI が補っているからです。ただし、通じるのは過去の訂正が残っているからで、まったく新しい場所で同じ一言を投げても、同じ精度にはなりません。プロンプトで大事なのは、どう書くかから、何を伝えるかに移っています。そして、伝えるべき前提が AI の手元にあるかが効くので、前のページのコンテキストの話につながります。');

// 11a1e. ハーネスエンジニアは「使っている」だけではなれない
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('「生成 AI を使っている」と、ハーネスを作るの違い', { placeholder: 'title', fontSize: 22 });
txt(s, '使う人は自分が答えを得る。作る人は、ほかの人が使っても同じ品質で・安全に・確かめられる形で動くようにする', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
const hskills = [
  ['1', '止める線を決める', '何を許し、どこで人の承認を挟み、何をフックで必ず止めるか'],
  ['2', '合格の基準を作る', 'テスト・CI・比べる仕組みで、AI の出力を判定する'],
  ['3', '失敗を仕組みに戻す', '記録してルール・スキル・フックに反映し、古くなったら消す'],
  ['4', '効いたかを測る', '足す前と後で、結果が良くなったかを数字で確かめる'],
];
card(s, 0.5, 1.4, 5.3, 3.62, 'hskill card');
txt(s, '作る人に要ること(書く作業は AI がやる)', { x: 0.65, y: 1.47, w: 5.0, h: 0.3, fontSize: 12, bold: true, color: C.accent2 });
hskills.forEach(([n, h, b], i) => {
  const y = 1.88 + i * 0.78;
  hex(s, 0.68, y, 0.48, C.accent5, n, 'hskill hex ' + n);
  txt(s, h, { x: 1.3, y: y - 0.02, w: 4.4, h: 0.3, fontSize: 12.5, bold: true, color: C.background1 });
  txt(s, b, { x: 1.3, y: y + 0.28, w: 4.4, h: 0.42, fontSize: 10 });
});
card(s, 6.0, 1.4, 3.5, 3.62, 'hstatus card');
txt(s, 'この開発では', { x: 6.15, y: 1.47, w: 3.2, h: 0.3, fontSize: 12, bold: true, color: C.accent2 });
txt(s, 'やっている', { x: 6.15, y: 1.85, w: 3.2, h: 0.28, fontSize: 11, bold: true, color: C.accent5 });
const hdone = ['線引き: マージは頼まれたときだけ、鍵はチャットに貼らない', '失敗の反映: 指摘を CLAUDE.md に残し、スキルに', '確かめ方: push 前の全体テスト、本物のツールでの確認', 'フック: コミット前の秘密の検査を 1 つ'];
txt(s, hdone.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < hdone.length - 1 } })), { x: 6.2, y: 2.13, w: 3.2, h: 1.5, fontSize: 9.5, paraSpaceAfter: 3 });
txt(s, 'まだ', { x: 6.15, y: 3.68, w: 3.2, h: 0.28, fontSize: 11, bold: true, color: C.accent3 });
const hnot = ['スキルの効果を比べていない'];
txt(s, hnot.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < hnot.length - 1 } })), { x: 6.2, y: 3.96, w: 3.2, h: 0.6, fontSize: 9.5, paraSpaceAfter: 3 });
txt(s, '次の一歩: スキルを 1 つ評価する', { x: 6.15, y: 4.6, w: 3.25, h: 0.38, fontSize: 9.5, bold: true, color: C.accent1 });
txt(s, '「ハーネスエンジニア」はまだ新しい呼び名で、決まった定義はない。ここは私たちの整理', { x: 0.5, y: 5.05, w: 8.4, h: 0.2, fontSize: 8.5, italic: true, color: C.accent6 });
s.addNotes('生成 AI を使っていれば、ハーネスを作る人、いわゆるハーネスエンジニアになれるのか、という問いです。まず、ハーネスエンジニアはまだ新しい呼び名で、決まった定義はありません。ここからは私たちの整理です。違いは、誰のために動かすかです。使う人は、AI に頼んで自分が答えを得ます。作る人は、ほかの人やチームが AI を使っても、同じ品質で、安全に、確かめられる形で動くようにします。作る人に要ることは四つあります。一つ目は止める線を決めること。どの操作を許し、どこで人の承認を挟み、何をフックで必ず止めるか。権限や秘密、外への通信の知識が要ります。二つ目は合格の基準を作ること。テストや CI、比べる仕組みで AI の出力を判定します。三つ目は失敗を仕組みに戻すこと。記録して、ルールやスキルやフックに反映し、古くなったら消します。四つ目は効いたかを測ること。足す前と後で結果が良くなったかを数字で確かめます。書く作業は AI がやってくれますが、この四つは何を良しとするかの判断なので、人が持つ必要があります。この開発に当てはめると、線引き、失敗の反映、確かめ方の方針はすでにやっています。フックも、コミット前の秘密の検査を一つ入れました。まだなのは、スキルの効果を比べることです。次の一歩は、スキルを一つ評価することです。そこで、使っているから作っているに変わります。');

// 11a2. その外側: 実行・データ基盤の工夫
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('その外側: 実行・データ基盤の工夫', { placeholder: 'title' });
txt(s, 'プロンプトや Rules が「何をさせるか」なら、こちらは「どこで動かし、何を渡し、どう確かめるか」', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11, color: C.accent1 });
const INF = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 10.5 };
const ib = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: '工夫', options: INF }, { text: '何をするか', options: INF }, { text: 'この開発での例', options: INF }],
  [ib('使い捨ての実行環境'), { text: 'コンテナで動かし、壊しても作り直せる' }, { text: 'クラウドのコンテナ。docker・Prometheus・nmap もこの中' }],
  [ib('外への通信の許可制'), { text: '出られる宛先を絞る' }, { text: 'PyTorch・Groq に届かず、GitHub の Release などで代用' }],
  [ib('秘密を AI に見せない'), { text: '鍵は中継や環境変数で渡し、会話に載せない' }, { text: '鍵はチャットに貼らず nirvana.env に置く' }],
  [ib('毎回まっさらから'), { text: '前回の状態を持ち込まない' }, { text: '前回の保存設定が混ざり、全体テストでだけ落ちた' }],
  [ib('機械で合否を出す'), { text: '決まった試験と CI で判定する' }, { text: 'push 前に約 2,300 件・22 分、GitHub の CI でも' }],
  [ib('裏で流して通知'), { text: '長い作業は裏で動かし、終わったら知らせる' }, { text: '全体テストを裏で流し、CI の結果は通知で受ける' }],
  [ib('記録と証跡'), { text: '何をしたかを後から追える形で残す' }, { text: 'docs/ のライブ検証記録・ラボ検証の証跡' }],
  [ib('データへの接続'), { text: '社内のデータを API・MCP で読む' }, { text: 'GitHub・ヴァルハラ・Zabbix・Loki を API で' }],
], { x: 0.5, y: 1.35, w: 9.0, colW: [2.0, 3.2, 3.8], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.34, valign: 'middle', objectName: 'infra table' });
txt(s, '性能差は、モデルやプロンプトより、ここの作りで開くことが多い', { x: 0.5, y: 4.88, w: 9, h: 0.3, fontSize: 11, italic: true, color: C.accent2 });
s.addNotes('ハーネス、MCP、Skills、Rules、プロンプトの外側にも、実行とデータの基盤の工夫がたくさんあります。前者が AI に何をさせるかだとすると、こちらはどこで動かし、何を渡し、どう確かめるかです。この開発で効いたものを八つ並べました。使い捨ての実行環境は、コンテナで動かして、壊しても作り直せるようにすることです。docker や本物の Prometheus、nmap もこの中で動かしました。外への通信の許可制では、PyTorch や Groq に届かず、GitHub の Release や mirror から代わりに取りました。秘密は AI に見せず、鍵はチャットに貼らずに環境変数のファイルに置きます。毎回まっさらから始めることも大事で、前回の保存設定が混ざって全体テストでだけ落ちたことがありました。合否は決まった試験と CI で機械的に出し、長い作業は裏で流して終わったら通知を受けます。何をしたかは docs のライブ検証記録や証跡として残し、社内のデータは API や MCP で読みます。AI の出来の差は、モデルやプロンプトより、ここの作りで開くことが多いと感じています。');

// 11b. AI ドリブンで AWS を作るなら
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'まとめ' });
s.addText('AI ドリブンで AWS を作るなら', { placeholder: 'title' });
const awsFlow = [
  ['人', '要件を言う', C.accent2],
  ['Claude', 'Terraform などを書く', C.accent1],
  ['サンドボックス', 'fmt・validate・plan、模擬環境で試す', C.accent2],
  ['CI', 'lint・セキュリティ検査・plan を PR に', C.accent5],
  ['人', 'plan を見て apply を承認', C.accent2],
  ['Claude', 'describe で確かめ、記録を残す', C.accent1],
];
awsFlow.forEach(([who, what, col], i) => {
  const x = 0.5 + i * 1.53;
  hex(s, x + 0.4, 1.1, 0.55, col, String(i + 1), 'aws hex ' + (i + 1));
  txt(s, who, { x, y: 1.65, w: 1.45, h: 0.3, fontSize: 12, bold: true, color: C.background1, align: 'center' });
  txt(s, what, { x, y: 1.95, w: 1.45, h: 0.7, fontSize: 9.5, align: 'center' });
});
card(s, 0.5, 2.8, 4.35, 2.2, 'aws done card');
card(s, 5.15, 2.8, 4.35, 2.2, 'aws guard card');
txt(s, 'このラボで実際にやったこと', { x: 0.75, y: 2.92, w: 3.9, h: 0.35, fontSize: 13, bold: true, color: C.accent5 });
const awsDone = [
  'ALB を aws-cli の構文で作れる模擬装置にし、本物の HTTP で振り分けを確認',
  'aws-cli が読む定義(botocore)と突き合わせ、足りない項目を直した',
  '本物の AWS への構築はまだしていない',
];
txt(s, awsDone.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < awsDone.length - 1 } })), { x: 0.75, y: 3.3, w: 3.95, h: 1.65, fontSize: 10.5, paraSpaceAfter: 4 });
txt(s, '本番の AWS で守ること', { x: 5.4, y: 2.92, w: 3.9, h: 0.35, fontSize: 13, bold: true, color: C.accent3 });
const awsGuard = [
  'AI に渡す鍵は plan(読み取り)用だけ。apply は人の承認のあと',
  '鍵はチャットに貼らない。期限付きの権限(OIDC など)を使う',
  '外への通信は許可制: AWS の API に出る宛先だけ開ける',
  '費用と削除(destroy)は、必ず人が確かめる',
];
txt(s, 'AWS の Kiro を使う場合は別資料「Kiro で AWS を作る」(docs/slides/ai-driven-dev-kiro.pptx)', { x: 0.5, y: 5.05, w: 6, h: 0.2, fontSize: 9, color: C.accent1 });
txt(s, awsGuard.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < awsGuard.length - 1 } })), { x: 5.4, y: 3.3, w: 3.95, h: 1.65, fontSize: 10.5, paraSpaceAfter: 4 });
s.addNotes('AWS の構築も、この資料と同じ流れで AI ドリブンにできます。人が要件を言い、Claude が Terraform などを書き、サンドボックスで fmt・validate・plan を流し、模擬環境で試します。CI で lint やセキュリティ検査を通し、plan の結果を PR に載せます。人が plan を見て apply を承認し、Claude が aws の describe 系コマンドで出来上がりを確かめて記録を残します。このラボで実際にやったのは、ALB を aws-cli の構文で作れる模擬装置にして本物の HTTP で振り分けを確かめたことと、aws-cli が読む定義と突き合わせたことまでで、本物の AWS への構築はまだしていません。本番でやるなら、AI に渡す鍵は読み取り用だけにして apply は人の承認のあとにする、鍵はチャットに貼らない、外への通信は AWS の API だけ開ける、費用と削除は人が確かめる、の 4 つを守ります。詳しくは docs/ai-driven-aws.md にあります。');

// 12. 次の一手
s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'まとめ' });
s.addText('次の一手', { placeholder: 'title' });
s.addText([
  { text: '全体テストを並列化して、CI の約 20 分を短く', options: { bullet: true, breakLine: true } },
  { text: 'サンドボックスの性能の壁: 中継を非同期 I/O に作り替える', options: { bullet: true, breakLine: true } },
  { text: 'AWS は plan までを自動に、apply は人の承認で', options: { bullet: true } },
], { placeholder: 'body', paraSpaceAfter: 6 });
hex(s, 7.75, 0.45, 0.9, C.accent1, '', 'motif hex 1');
hex(s, 8.55, 0.95, 0.65, C.accent2, '', 'motif hex 2');
hex(s, 7.95, 1.25, 0.5, C.accent3, '', 'motif hex 3');
s.addNotes('次は三つです。全体テストを並列化して、push のたびに約 20 分かかる CI を短くすること。サンドボックスの性能の壁になっている中継の作り(1 接続ごとにスレッド 2 本)を非同期 I/O に作り替えること。AWS の構築では、plan までを AI と CI で自動にし、apply は人の承認のあとにする流れを作ることです。');

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log('wrote', OUT);
})();
