const pptxgen = require('pptxgenjs');
const { applyTheme } = require('/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js');

const OUT = process.argv[2] || 'deck.pptx';
const THEME = {
  name: 'AI Driven Behind EN',
  headFontFace: 'Calibri',
  bodyFontFace: 'Calibri',
  colors: {
    dk1: '070D17', lt1: 'FFFFFF', dk2: '13213A', lt2: 'DBE6F3',
    accent1: '4FD6E8', accent2: 'F2A93B', accent3: 'FF5A6A', accent4: 'A98BFF',
    accent5: '5FE0A0', accent6: '8BA0B8', hlink: '4FD6E8', folHlink: 'A98BFF',
  },
};

const pres = new pptxgen();
pres.layout = 'LAYOUT_16x9'; // 10 x 5.625
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'Behind the Scenes of AI-Driven Development';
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
    { text: { text: 'Behind the Scenes of AI-Driven Development', options: { x: 0.5, y: 5.2, w: 6, h: 0.3, fontSize: 9, color: C.accent6, margin: 0 } } },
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
pres.addSection({ title: 'Introduction' });
let s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'Introduction' });
s.addText('Behind the Scenes of AI-Driven Development', { placeholder: 'title' });
s.addText('A summary of AI-driven development: definition, CI/CD and the sandbox', { placeholder: 'body' });
hex(s, 7.75, 0.45, 0.9, C.accent1, '', 'motif hex 1');
hex(s, 8.55, 0.95, 0.65, C.accent2, '', 'motif hex 2');
hex(s, 7.95, 1.25, 0.5, C.accent3, '', 'motif hex 3');
txt(s, '2026-11-27', { x: 0.6, y: 4.7, w: 4, h: 0.3, fontSize: 12, color: C.accent6 });
s.addNotes('This deck covers what AI-driven development is, how CI/CD runs inside it, what the sandbox where Claude works looks like, and how much it can handle. The subject is the development of a network device emulator. The request is a single sentence, and from there Claude carries the work through research, implementation, testing, checks with real tools, GitHub CI and merging into main.');

// AI ドリブン開発とは(一般的な定義)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('What is AI-driven development? (general definition)', { placeholder: 'title' });
txt(s, 'There is no single fixed definition. Generally: "AI plans, writes code and tests across the development stages and moves the work forward, while people set the goal, verify and approve"', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
const DH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 11 };
const dn = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: '', options: DH }, { text: 'Traditional', options: DH }, { text: 'AI-assisted', options: DH }, { text: 'AI-driven', options: DH }],
  [dn('Role of AI'), { text: 'None, or very little' }, { text: 'Completion and chat; helps with parts of a person\'s work' }, { text: 'Plans, writes code, tests and configs across stages and moves the work forward' }],
  [dn('Role of people'), { text: 'Does everything' }, { text: 'People write; they pick from AI suggestions' }, { text: 'Set the goal, verify the AI\'s output and approve it' }],
  [dn('Example tools'), { text: 'Editor, manual work' }, { text: 'Code completion, IDE chat' }, { text: 'Agents such as Claude Code and Kiro' }],
], { x: 0.5, y: 1.55, w: 9.0, colW: [1.5, 2.1, 2.6, 2.8], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.5, valign: 'middle', objectName: 'ai driven definition table' });
card(s, 0.5, 3.75, 4.4, 1.15, 'ai-dlc card');
txt(s, 'Where the term comes from', { x: 0.65, y: 3.82, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent5 });
txt(s, 'In 2025 AWS announced a methodology called "AI-Driven Development Lifecycle (AI-DLC)". AI proposes plans, and people verify and approve as the stages move forward', { x: 0.65, y: 4.12, w: 4.1, h: 0.75, fontSize: 9.5 });
card(s, 5.1, 3.75, 4.4, 1.15, 'vibe card');
txt(s, 'How it differs from "vibe coding"', { x: 5.25, y: 3.82, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent3 });
txt(s, 'Vibe coding means trusting the generated code without looking closely. AI-driven development builds human review and approval into the process', { x: 5.25, y: 4.12, w: 4.1, h: 0.75, fontSize: 9.5 });
txt(s, 'AI-driven in this deck: one-sentence request, Claude carries it from research to merging into main, verified by tests and real tools', { x: 0.5, y: 4.97, w: 9, h: 0.28, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('There is no single fixed definition of AI-driven development. Generally it means a way of developing where AI plans and writes code and tests across the development stages and moves the work forward, while people set the goal, verify what the AI produced and approve it. It is often compared with AI-assisted development, where completion and chat help with parts of a person\'s work. People still write the code and pick from AI suggestions. As an example of where the term comes from, in 2025 AWS announced a methodology called the AI-Driven Development Lifecycle, or AI-DLC. The idea is that AI proposes plans and people verify and approve them as the stages move forward. The similar term vibe coding means trusting the generated code without looking closely, which differs from AI-driven development, where human review and approval are part of the process. In this deck, AI-driven means: the request is one sentence, Claude carries it from research to merging into main, and verification is done with tests and real tools. Sources: AWS DevOps Blog "AI-Driven Development Life Cycle", IBM "The AI-DLC".');

// 1b. チャット型の AI
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('Chat-style AI: the AI thinks, the person does the work', { placeholder: 'title' });
s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.6, y: 1.05, w: 2.3, h: 0.5, rectRadius: 0.08, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'chat model box' });
txt(s, 'AI model (LLM)', { x: 0.6, y: 1.05, w: 2.3, h: 0.5, fontSize: 13, bold: true, color: C.text1, align: 'center', valign: 'middle' });
vArrow(1.55, 1.6, 2.2, true, C.accent6, false, 'chat to model');
vArrow(1.95, 1.6, 2.2, false, C.accent6, false, 'model to chat');
txt(s, 'Answer (draft code)', { x: 2.1, y: 1.7, w: 1.6, h: 0.35, fontSize: 9.5, color: C.accent6 });
s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.6, y: 2.25, w: 2.3, h: 0.62, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: C.accent6, width: 1.25 }, objectName: 'browser box' });
txt(s, [{ text: 'Chat window', options: { bold: true, fontSize: 14, breakLine: true } }, { text: 'Browser', options: { fontSize: 9.5 } }],
    { x: 0.6, y: 2.25, w: 2.3, h: 0.62, color: C.background1, align: 'center', valign: 'middle' });
// 人(真ん中)
hex(s, 3.55, 2.25, 0.7, C.accent2, 'Human', 'chat human hex');
s.addShape(SH.LINE, { x: 2.95, y: 2.45, w: 0.55, h: 0.001, line: { color: C.accent2, width: 1.75, beginArrowType: 'triangle' }, objectName: 'ask arrow chat' });
s.addShape(SH.LINE, { x: 2.95, y: 2.7, w: 0.55, h: 0.001, line: { color: C.accent2, width: 1.75, endArrowType: 'triangle' }, objectName: 'answer arrow chat' });
txt(s, 'Paste questions and errors', { x: 2.55, y: 1.95, w: 1.6, h: 0.3, fontSize: 9, color: C.accent2, align: 'center' });
txt(s, 'Read it', { x: 2.6, y: 2.8, w: 1.3, h: 0.3, fontSize: 9, color: C.accent2, align: 'center' });
const chatHands = [['Copy and paste into a file', C.accent5], ['Run commands yourself', C.accent2], ['Paste the error and ask again', C.accent3]];
chatHands.forEach(([t, col], i) => {
  const y = 1.75 + i * 0.6;
  dArrow(4.3, 2.6, 4.7, y + 0.21, col, 'chat hand arrow ' + (i + 1));
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 4.75, y, w: 1.75, h: 0.42, rectRadius: 0.06, fill: { color: C.text2 }, line: { color: col, width: 1.25 }, objectName: 'chat hand box ' + (i + 1) });
  txt(s, t, { x: 4.77, y, w: 1.71, h: 0.42, fontSize: 9.5, color: C.background1, align: 'center', valign: 'middle' });
});
s.addShape(SH.ROUNDED_RECTANGLE, { x: 2.75, y: 3.75, w: 2.4, h: 0.42, rectRadius: 0.06, fill: { color: C.text1 }, line: { color: C.accent3, width: 1.25 }, objectName: 'mediator note' });
txt(s, 'A person has to be the go-between', { x: 2.75, y: 3.75, w: 2.4, h: 0.42, fontSize: 11, bold: true, color: C.accent3, align: 'center', valign: 'middle' });
card(s, 6.8, 1.05, 2.7, 3.35, 'chat point card');
txt(s, 'Key points', { x: 7.0, y: 1.12, w: 2.3, h: 0.32, fontSize: 13, bold: true, color: C.background1 });
txt(s, [
  { text: 'The AI gives answers (the brains) but does not do the work itself', options: { bullet: true, breakLine: true } },
  { text: 'Saving, running and re-pasting errors is the person\'s job', options: { bullet: true, breakLine: true } },
  { text: 'Every round trip stops the person\'s hands', options: { bullet: true } },
], { x: 7.0, y: 1.5, w: 2.35, h: 2.8, fontSize: 10.5, paraSpaceAfter: 8 });
txt(s, 'Next page: an agent does this "go-between" work itself', { x: 0.5, y: 4.62, w: 9, h: 0.3, fontSize: 11, italic: true, color: C.accent1 });
s.addNotes('First, chat-style AI. You have it write code while chatting in a browser, but you copy and paste the code into your own files, run the commands yourself, and if it doesn\'t work, paste the error message and ask again. A person does all of this. The AI gives answers, the brains, but does not do the work itself. Because a person has to be the go-between, their hands stop on every round trip. The agent style on the next page does this go-between work itself.');

// 1c. AI エージェントの役割
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('The role of an AI agent: doing the work itself', { placeholder: 'title' });
// AI モデル
s.addShape(SH.ROUNDED_RECTANGLE, { x: 1.2, y: 1.05, w: 2.3, h: 0.5, rectRadius: 0.08, fill: { color: C.accent6 }, line: { color: C.accent6, width: 0 }, objectName: 'model box' });
txt(s, 'AI model (LLM)', { x: 1.2, y: 1.05, w: 2.3, h: 0.5, fontSize: 13, bold: true, color: C.text1, align: 'center', valign: 'middle' });
vArrow(2.15, 1.6, 2.2, true, C.accent6, false, 'agent to model');
vArrow(2.55, 1.6, 2.2, false, C.accent6, false, 'model to agent');
txt(s, 'Next move, code', { x: 2.7, y: 1.7, w: 1.6, h: 0.35, fontSize: 9.5, color: C.accent6 });
// エージェント
s.addShape(SH.ROUNDED_RECTANGLE, { x: 1.0, y: 2.25, w: 2.7, h: 0.62, rectRadius: 0.08, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: 'agent box' });
txt(s, [{ text: 'AI agent', options: { bold: true, fontSize: 14, breakLine: true } }, { text: 'Claude Code, Kiro, etc.', options: { fontSize: 9.5 } }],
    { x: 1.0, y: 2.25, w: 2.7, h: 0.62, color: C.text1, align: 'center', valign: 'middle' });
// 手を動かす先
const hands = [['Read and write files', C.accent5], ['Run commands and tests', C.accent2], ['Look at results and fix', C.accent3]];
hands.forEach(([t, col], i) => {
  const y = 1.75 + i * 0.6;
  dArrow(3.75, 2.56, 4.15, y + 0.21, col, 'hand arrow ' + (i + 1));
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 4.2, y, w: 1.7, h: 0.42, rectRadius: 0.06, fill: { color: C.text2 }, line: { color: col, width: 1.25 }, objectName: 'hand box ' + (i + 1) });
  txt(s, t, { x: 4.22, y, w: 1.66, h: 0.42, fontSize: 10, color: C.background1, align: 'center', valign: 'middle' });
});
// 人
vArrow(1.75, 2.92, 3.85, true, C.accent2, false, 'request arrow');
vArrow(2.95, 2.92, 3.85, false, C.accent2, true, 'ask arrow');
txt(s, 'Request', { x: 0.75, y: 3.45, w: 0.95, h: 0.3, fontSize: 10.5, bold: true, color: C.accent2, align: 'right' });
txt(s, 'Occasional checks and approvals', { x: 3.08, y: 3.45, w: 1.6, h: 0.3, fontSize: 10.5, bold: true, color: C.accent2 });
hex(s, 2.05, 3.9, 0.62, C.accent2, 'Human', 'human hex');
txt(s, 'Give it direction and it moves forward largely on its own', { x: 0.5, y: 4.62, w: 5.4, h: 0.3, fontSize: 11, italic: true, color: C.accent1 });
// 右: チャット型との違い
card(s, 6.1, 1.05, 3.4, 2.15, 'chat vs agent card');
txt(s, 'How it differs from chat-style', { x: 6.3, y: 1.12, w: 3.0, h: 0.32, fontSize: 13, bold: true, color: C.background1 });
txt(s, [
  { text: 'Chat-style:', options: { bold: true, color: C.accent6 } }, { text: ' a person is the go-between (previous page)', options: { breakLine: true } },
  { text: 'Agent:', options: { bold: true, color: C.accent1 } }, { text: ' writes files, runs them, fixes errors and runs again on its own', options: {} },
], { x: 6.3, y: 1.5, w: 3.05, h: 1.65, fontSize: 10.5, paraSpaceAfter: 8 });
card(s, 6.1, 3.35, 3.4, 1.55, 'roles card');
txt(s, 'Division of work in this project', { x: 6.3, y: 3.42, w: 3.0, h: 0.3, fontSize: 13, bold: true, color: C.accent2 });
txt(s, [
  { text: 'Agent: research, implementation, tests, checks with real tools, records', options: { bullet: true, breakLine: true } },
  { text: 'People: what to build, merging into main, handling keys', options: { bullet: true } },
], { x: 6.3, y: 3.76, w: 3.05, h: 1.1, fontSize: 10, paraSpaceAfter: 4 });
txt(s, 'File and command operations can break the environment, so by default it asks a person before risky operations', { x: 0.5, y: 4.95, w: 9, h: 0.28, fontSize: 10, color: C.accent3 });
s.addNotes('Let\'s sort out the role of an AI agent. Chat-style AI only returns answers, so a person acted as the go-between: saving them to files, running them, and pasting errors back to ask again. An agent runs that whole loop itself: it reads and writes files, runs commands, looks at the results, fixes and runs again. The AI model does the thinking, and the agent turns its suggestions into real operations. People make requests and are occasionally asked to check or approve. File and command operations can break the environment, so by default it asks a person before risky operations. In this project the agent handles research, implementation, tests, checks with real tools and records, and people own what to build, merging into main and handling keys.');

// 1d. AI エージェントのメリット
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('Benefits of AI agents', { placeholder: 'title' });
const merits = [
  ['No human go-between', 'Writes, runs, reads errors and fixes on its own. People only say what they want', C.accent1],
  ['Goes all the way to verification', 'Writes and runs tests, checks with real tools. Example: found 5 emulator gaps while building exercises', C.accent5],
  ['Covers a wide scope at once', 'Code, tests, docs, decks and PRs in one continuous flow', C.accent2],
  ['Repeats without getting tired', 'Loops "fix, 20-minute full test run, find the cause" as many times as needed', C.accent4],
  ['Leaves a record', 'Commits, tests and evidence show what changed and why', C.accent6],
];
merits.forEach(([h, b, col], i) => {
  const y = 1.05 + i * 0.66;
  hex(s, 0.5, y + 0.03, 0.46, col, String(i + 1), 'merit hex ' + (i + 1));
  txt(s, h, { x: 1.1, y, w: 2.0, h: 0.52, fontSize: 13, bold: true, color: C.background1, valign: 'middle' });
  txt(s, b, { x: 3.1, y, w: 3.4, h: 0.52, fontSize: 10, valign: 'middle' });
});
card(s, 6.75, 1.05, 2.75, 3.25, 'merit caution card');
txt(s, 'The flip side to watch for', { x: 6.95, y: 1.12, w: 2.4, h: 0.32, fontSize: 12.5, bold: true, color: C.accent3 });
txt(s, [
  { text: 'Strong permissions: risky operations need human approval', options: { bullet: true, breakLine: true } },
  { text: 'Tends to say "fixed": provide checks other than AI, such as tests and real tools', options: { bullet: true, breakLine: true } },
  { text: 'Can\'t verify what it can\'t reach: write unverified as unverified', options: { bullet: true } },
], { x: 6.95, y: 1.5, w: 2.4, h: 2.75, fontSize: 10, paraSpaceAfter: 8 });
txt(s, 'In short: you can hand over not just "thinking" but "doing and verifying". The person\'s job is deciding how much to hand over and what to keep',
    { x: 0.5, y: 4.45, w: 9, h: 0.55, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('AI agents have five benefits. First, the human go-between disappears. The agent writes, runs, reads errors and fixes on its own, so people only say what they want. Second, it goes all the way to verification. It writes and runs tests and checks with real tools. In this project, while building exercises for the autonomous lab, it checked that faults were really injected and found 5 gaps in the emulator\'s OSPF. Third, it covers a wide scope at once: code, tests, docs, decks and PRs in one continuous flow. Fourth, it repeats without getting tired. It runs the 20-minute full test suite as many times as needed and finds the cause when something fails. Fifth, it leaves a record. There is also a flip side to watch for. Its permissions are strong, so risky operations need human approval. Agents tend to say something is fixed, so provide checks other than AI, such as tests and real tools. And it can\'t verify destinations the sandbox can\'t reach, so unverified things should be written as unverified. In short, the benefit is that you can hand over not just thinking but doing and verifying, and the person\'s job is deciding how much to hand over and what to keep.');

// 2. 要旨
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('A one-sentence request lands in main as a verified change', { placeholder: 'title' });
const pillars = [
  ['Delegate', C.accent1, 'The person says what they want in one sentence. Claude reads the code, builds it and writes tests'],
  ['Verify', C.accent2, 'Beyond unit tests, watch real behavior with a real server and real tools (snmpwalk, gnmic, a browser)'],
  ['Fix it for real', C.accent3, 'When a test fails, don\'t just rerun it: reproduce the cause, then fix it'],
];
pillars.forEach(([head, col, body], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.3, 2.85, 3.5, 'pillar card ' + (i + 1));
  hex(s, x + 0.3, 1.6, 0.75, col, String(i + 1), 'pillar hex ' + (i + 1));
  txt(s, head, { x: x + 0.3, y: 2.45, w: 2.3, h: 0.5, fontSize: 20, bold: true, color: C.background1 });
  txt(s, body, { x: x + 0.3, y: 3.0, w: 2.3, h: 1.65, fontSize: 13 });
});
s.addNotes('There are three key points: delegate, verify, and fix it for real. Every request follows this flow.');

// 3. 開発ループ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Introduction' });
s.addText('The 8 stages a request goes through', { placeholder: 'title' });
const steps = [
  ['Request', 'Give the direction in one sentence'], ['Read', 'Study the code'], ['Build', 'Implement'], ['Unit tests', 'In the sandbox'],
  ['Real-tool check', 'With real tools in the sandbox'], ['Full test run', 'About 2,100 tests, 17 min'], ['PR and CI', 'Same tests again on GitHub'], ['Merge', 'Green goes to main'],
];
steps.forEach(([h, b], i) => {
  const row = Math.floor(i / 4), col = i % 4;
  const x = 0.5 + col * 2.3, y = 1.3 + row * 1.85;
  hex(s, x, y, 0.6, i === 4 ? C.accent2 : C.accent1, String(i + 1), 'step hex ' + (i + 1));
  txt(s, h, { x: x + 0.72, y: y + 0.02, w: 1.45, h: 0.35, fontSize: 15, bold: true, color: C.background1 });
  txt(s, b, { x: x + 0.72, y: y + 0.4, w: 1.45, h: 0.9, fontSize: 11, color: C.background2 });
});
txt(s, 'Stages 4 to 6 run inside the LLM sandbox (next slide). On failure, go back to "Read"', { x: 0.5, y: 4.85, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('There are 8 stages. The distinctive one is stage 5, "check with real tools". Even when unit tests pass, we point real snmpwalk and gnmic at the running server and check that the numbers move as expected. Many bugs are found here.');

// 3b. LLM サンドボックス
pres.addSection({ title: 'Sandbox' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Sandbox' });
s.addText('Where the tests run: the LLM sandbox', { placeholder: 'title' });
// 左: 流れの図
const flow = [
  ['Claude', 'Read, write, decide', C.accent1, 0.95],
  ['LLM sandbox', 'A disposable Linux container in the cloud', C.accent2, 2.1],
  ['GitHub', 'push, PR, CI', C.accent4, 3.95],
];
flow.forEach(([h, b, col, y], i) => {
  const hh = i === 1 ? 1.65 : 0.8;
  s.addShape(SH.ROUNDED_RECTANGLE, { x: 0.5, y: y + 0.25, w: 4.4, h: hh, rectRadius: 0.08, fill: { color: C.text2 }, line: { color: col, width: 1.5 }, objectName: 'flow box ' + (i + 1) });
  txt(s, h, { x: 0.7, y: y + 0.32, w: 4.0, h: 0.35, fontSize: 15, bold: true, color: col });
  txt(s, b, { x: 0.7, y: y + 0.65, w: 4.0, h: 0.3, fontSize: 11, color: C.background2 });
});
const chips = ['Emulator', 'pytest', 'snmpwalk', 'gnmic', 'Playwright'];
chips.forEach((t, i) => {
  const cx = 0.7 + (i % 3) * 1.4, cy = 3.05 + Math.floor(i / 3) * 0.38;
  s.addShape(SH.ROUNDED_RECTANGLE, { x: cx, y: cy, w: 1.3, h: 0.3, rectRadius: 0.05, fill: { color: C.text1 }, line: { color: C.accent2, width: 0.75 }, objectName: 'chip ' + t });
  txt(s, t, { x: cx, y: cy, w: 1.3, h: 0.3, fontSize: 9, align: 'center', valign: 'middle', color: C.background1 });
});
// 右: 特徴
const feats = [
  ['Isolated', 'Doesn\'t touch your PC or real devices'],
  ['Can run the real thing', 'Starts servers and points snmpwalk and the like at them'],
  ['Outbound traffic is allow-listed', 'Some sources, such as PyTorch\'s download site, are unreachable'],
  ['Disposable', 'May be swapped mid-task. Anything to keep goes to Git'],
];
feats.forEach(([h, b], i) => {
  const y = 1.25 + i * 0.92;
  hex(s, 5.25, y, 0.45, C.accent2, String(i + 1), 'feat hex ' + (i + 1));
  txt(s, h, { x: 5.85, y: y - 0.02, w: 3.65, h: 0.32, fontSize: 14, bold: true, color: C.background1 });
  txt(s, b, { x: 5.85, y: y + 0.3, w: 3.65, h: 0.55, fontSize: 11 });
});
s.addNotes('Stages 4 to 6 run inside the LLM sandbox. It is a disposable Linux container in the cloud, where Claude starts the emulator server, installs net-snmp, gnmic and Playwright, and points real tools at it. It is isolated from the user\'s PC and real devices, and only allowed outbound traffic gets through. The container is disposable, so anything worth keeping is pushed to Git. The container is sometimes swapped mid-task and dependencies have to be installed again.');

// 3b2. サンドボックスは Claude だけのもの?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Sandbox' });
s.addText('Is the sandbox only for Claude?', { placeholder: 'title' });
const HD = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 11 };
const yes = (t) => ({ text: t, options: { color: THEME.colors.accent5, bold: true } });
const no = (t) => ({ text: t, options: { color: THEME.colors.accent3, bold: true } });
const nm = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: 'Product', options: HD }, { text: 'Sandbox', options: HD }, { text: 'Where it runs, outbound traffic', options: HD }],
  [nm('Claude Code (cloud, this project)'), yes('Yes'), { text: 'Anthropic\'s container. Through an allow-list proxy' }],
  [nm('OpenAI Codex (cloud)'), yes('Yes'), { text: 'A container per task. Network off by default while working' }],
  [nm('ChatGPT code execution'), yes('Yes'), { text: 'Python-only isolated environment. Basically no outbound access' }],
  [nm('GitHub Copilot coding agent'), yes('Yes'), { text: 'Disposable GitHub Actions environment. Controlled by a firewall' }],
  [nm('Jules, Devin, Cursor\'s backend, etc.'), yes('Yes'), { text: 'Each vendor\'s cloud virtual environment' }],
  [nm('Copilot in the editor / Claude Code (desktop)'), no('No'), { text: 'Runs directly on the user\'s PC' }],
], { x: 0.5, y: 1.1, w: 9.0, colW: [3.3, 0.9, 4.8], fontSize: 10.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.4, valign: 'middle', objectName: 'sandbox table' });
txt(s, 'The reasons are the same everywhere: safety (won\'t break your PC or production), disposable (fresh every time), controlled traffic (only allowed destinations)', { x: 0.5, y: 4.05, w: 9, h: 0.4, fontSize: 11 });
txt(s, 'What was special was not having a sandbox, but using it to run real tools and verify', { x: 0.5, y: 4.5, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
txt(s, 'As of 2026-11-22. Product features and names change often (sources: docs/ai-agent-sandboxes.md)', { x: 0.5, y: 4.88, w: 9, h: 0.28, fontSize: 9, color: C.accent6 });
s.addNotes('This kind of sandbox is not unique to Claude. The cloud version of OpenAI\'s Codex prepares a container per task, with outbound traffic off by default while it works. The GitHub Copilot coding agent works in a disposable GitHub Actions environment and opens a PR. ChatGPT\'s code execution is also a Python-only isolated environment. On the other hand, Copilot inside the editor and the desktop version of Claude Code run directly on the user\'s PC, so they are not sandboxes. The reasons for using a sandbox are the same everywhere: safety, disposability, and control over what goes in and out. What was special in this project was not having a sandbox as such, but the way we used it: running real tools inside it and verifying as we went.');

// 3c. サンドボックスの中身と、さばける量
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Sandbox' });
s.addText('What\'s in the sandbox, and how much it can handle', { placeholder: 'title' });
const SPEC = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 12 };
const sp = (a, b) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }];
s.addTable([
  [{ text: 'Item', options: SPEC }, { text: 'As of 2026-11-20', options: SPEC }],
  sp('OS', 'Ubuntu 24.04.5 LTS'),
  sp('CPU', '4 cores (Xeon 2.1 GHz)'),
  sp('Memory', '15 GB'),
  sp('Disk', '27 GB free (writes fail when full)'),
  sp('Languages', 'Python 3.11, Node 22, Go 1.24'),
  sp('Outbound traffic', 'Through an allow-list proxy'),
], { x: 0.5, y: 1.2, w: 4.4, colW: [1.2, 3.2], fontSize: 11, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'spec table' });
s.addChart(pres.charts.BAR, [{ name: 'Failure rate (%)', labels: ['20 concurrent', '50 concurrent', '200 concurrent'], values: [0, 0.09, 4.73] }], {
  x: 5.15, y: 1.15, w: 4.35, h: 2.55, barDir: 'col', objectName: 'k6 failure chart',
  showTitle: true, title: 'Concurrent connections vs failure rate (%)', titleFontSize: 11, titleColor: THEME.colors.lt1, titleFontFace: '+mn-lt',
  chartColors: [THEME.colors.accent3], showValue: true, dataLabelPosition: 'outEnd', dataLabelColor: THEME.colors.lt1, dataLabelFontSize: 10, dataLabelFontFace: '+mn-lt', dataLabelFormatCode: '0.00',
  catAxisLabelColor: THEME.colors.lt2, valAxisLabelColor: THEME.colors.lt2, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
  catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt',
  valGridLine: { color: THEME.colors.dk2, size: 0.5 }, catGridLine: { style: 'none' }, showLegend: false,
});
card(s, 5.15, 3.85, 4.35, 1.15, 'cps card');
txt(s, '~100/s', { x: 5.35, y: 3.92, w: 1.75, h: 0.6, fontSize: 24, bold: true, color: C.accent2, valign: 'middle' });
txt(s, 'Limit on new SSH connections. Failures jump beyond it', { x: 7.1, y: 3.95, w: 2.3, h: 0.6, fontSize: 11 });
txt(s, 'The wall is not the sandbox but the emulator\'s relay design', { x: 5.35, y: 4.55, w: 4.05, h: 0.4, fontSize: 10, color: C.accent6 });
s.addNotes('The sandbox is Ubuntu 24.04.5 LTS with 4 cores and 15 GB of memory. When we load-tested the ALB emulator with k6 earlier, 20 concurrent connections had 0% failures, 50 had 0.09%, and 200 had 4.73%. New SSH connections level off at about 100 per second. In both cases the wall is not the sandbox\'s performance but the emulator\'s relay, which uses two threads per connection. To test hundreds or thousands of concurrent connections, the next step is rewriting it with asynchronous I/O.');

// 3d. サンドボックスと性能の壁(11/22 実測)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Sandbox' });
s.addText('The sandbox and the performance wall (measured 11/22)', { placeholder: 'title' });
const chartBase = {
  barDir: 'col', showTitle: true, titleFontSize: 11, titleColor: THEME.colors.lt1, titleFontFace: '+mn-lt',
  showValue: true, dataLabelPosition: 'outEnd', dataLabelColor: THEME.colors.lt1, dataLabelFontSize: 10, dataLabelFontFace: '+mn-lt',
  catAxisLabelColor: THEME.colors.lt2, valAxisLabelColor: THEME.colors.lt2, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
  catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt',
  valGridLine: { color: THEME.colors.dk2, size: 0.5 }, catGridLine: { style: 'none' }, showLegend: false,
};
card(s, 0.5, 1.1, 4.35, 2.95, 'direct card');
card(s, 5.15, 1.1, 4.35, 2.95, 'relay card');
s.addChart(pres.charts.BAR, [{ name: 'x10k pps', labels: ['1 process', '2 processes', '4 processes'], values: [76, 147, 285] }],
  Object.assign({}, chartBase, { x: 0.6, y: 1.15, w: 4.15, h: 2.3, objectName: 'direct chart', title: 'Sending without a relay (x10k pps)',
    chartColors: [THEME.colors.accent5], dataLabelFormatCode: '0' }));
txt(s, 'Scales with cores (3.7x)', { x: 0.75, y: 3.5, w: 3.9, h: 0.45, fontSize: 12, bold: true, color: C.accent5 });
s.addChart(pres.charts.BAR, [{ name: 'req/s', labels: ['1 core for the relay', '2 cores for the relay'], values: [2300, 1300] }],
  Object.assign({}, chartBase, { x: 5.25, y: 1.15, w: 4.15, h: 2.3, objectName: 'relay chart', title: 'HTTP through the BIG-IP relay (req/s)',
    chartColors: [THEME.colors.accent3], dataLabelFormatCode: '#,##0' }));
txt(s, 'Adding a core roughly halves it (GIL contention)', { x: 5.4, y: 3.5, w: 3.9, h: 0.45, fontSize: 12, bold: true, color: C.accent3 });
txt(s, 'p95 at 200 concurrent: 4 ms direct / about 1 s through the relay. The relay uses about 70% of one core, not all of it (cause under investigation)', { x: 0.5, y: 4.2, w: 9, h: 0.4, fontSize: 11 });
txt(s, 'The wall is not the sandbox\'s performance but the emulator\'s relay design (Python threads)', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('We re-measured whether the earlier numbers were set by the sandbox\'s performance. Sending without a relay, the route injector scales with cores, from 760k pps with 1 process to 2.85M pps with 4 processes, 3.7x. A September measurement also went from 580k to 2.24M, 3.9x. The BIG-IP relay, however, runs on Python threads, so giving it 2 cores roughly halves its throughput because of GIL contention. The 2,300 with 1 core is the limit of the load generator (Python), not of the relay. At 200 concurrent, p95 jumps to about 1 second only when going through the relay. The relay\'s CPU still had headroom then, and enlarging the listen queue made no difference, so the cause is still under investigation. Details are in docs/sandbox-performance-wall.md.');

// 3e. 運ぶ量(Gbps)で見ると
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Sandbox' });
s.addText('Looking at throughput (Gbps)', { placeholder: 'title' });
card(s, 0.5, 1.1, 5.5, 3.45, 'gbps card');
s.addChart(pres.charts.BAR, [{ name: 'Gbps', labels: ['UDP send only\n(route injector)', 'TCP direct\n(iperf3)', 'TCP via relay\n1 core', 'TCP via relay\n2 cores, 4 streams'], values: [9.0, 17.2, 6.5, 3.6] }],
  Object.assign({}, chartBase, { x: 0.6, y: 1.15, w: 5.3, h: 3.35, objectName: 'gbps chart', title: 'Between 2 IPs (Gbps, on the same machine)',
    chartColors: [THEME.colors.accent1], dataLabelFormatCode: '0.0', catAxisLabelFontSize: 9 }));
card(s, 6.25, 1.1, 3.25, 3.45, 'gbps note card');
txt(s, 'Many small connections', { x: 6.45, y: 1.25, w: 2.9, h: 0.35, fontSize: 13, bold: true, color: C.accent2 });
txt(s, '1,300 req/s ≈ 3-10 Mbps. The load is the per-connection overhead, not the volume', { x: 6.45, y: 1.6, w: 2.9, h: 0.8, fontSize: 11 });
txt(s, 'Large data over one stream', { x: 6.45, y: 2.45, w: 2.9, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
txt(s, 'Via the relay is about 40% of direct (17 → 6.5 Gbps). The relay maxes out one core (97%). Worse with 2 cores', { x: 6.45, y: 2.8, w: 2.9, h: 0.95, fontSize: 11 });
txt(s, 'A real bug found: the relay can\'t handle TCP half-close, so iperf3\'s final exchange is cut off', { x: 6.45, y: 3.8, w: 2.9, h: 0.7, fontSize: 10, color: C.accent3 });
txt(s, 'Inside the sandbox one stream reaches about 17 Gbps. Via the relay it\'s 6.5 Gbps, and with small connections it\'s in Mbps', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('req/s is not a bandwidth test, so we converted to Gbps. Each request in the earlier HTTP test is a few hundred bytes, so 1,300 req/s is only 3 to 10 Mbps. Sending large data between 2 IPs, UDP-only sending with the route injector reached about 9 Gbps per process, a single iperf3 TCP stream reached 17.2 Gbps direct, and 6.5 Gbps through the BIG-IP relay. The relay used a full core, and with 2 cores and 4 streams it dropped to 3.6 Gbps. The lab devices are not VMs; they are just separate IPs inside one container, so these are real TCP values within the same machine. While measuring, we also found a bug where the relay can\'t handle TCP half-close.');

// 4. テストの 4 層
pres.addSection({ title: 'Tests and CI/CD' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Four test layers: more below, more real above', { placeholder: 'title' });
const layers = [
  ['GitHub CI', 'Automatic on every push and PR', C.accent4, 4.4],
  ['Checks with real tools', 'snmpwalk, gnmic, Playwright', C.accent2, 5.0],
  ['Scenario regression', '12 scenarios, 62 checks on a real server', C.accent5, 5.6],
  ['pytest', '172 files, about 2,160 tests', C.accent1, 6.2],
];
layers.forEach(([h, b, col, w], i) => {
  const y = 1.2 + i * 0.92;
  const x = 0.5 + (6.2 - w) / 2;
  s.addShape(SH.ROUNDED_RECTANGLE, { x, y, w, h: 0.8, rectRadius: 0.08, fill: { color: col }, line: { color: col, width: 0 }, objectName: 'layer ' + h });
  txt(s, [{ text: h, options: { bold: true, fontSize: 15, breakLine: true } }, { text: b, options: { fontSize: 11 } }],
      { x, y, w, h: 0.8, align: 'center', valign: 'middle', color: C.text1 });
});
txt(s, [
  { text: 'Why four layers', options: { bold: true, color: C.background1, fontSize: 15, breakLine: true } },
  { text: 'pytest is fast and can run again and again, but stays inside the emulated world.', options: { breakLine: true } },
  { text: 'Real tools check that things look right from real monitoring tools.', options: { breakLine: true } },
  { text: 'CI is the last gate that prevents "it passes on my machine".', options: {} },
], { x: 7.0, y: 1.3, w: 2.5, h: 3.5, fontSize: 12, paraSpaceAfter: 8 });
s.addNotes('There are four test layers. The bottom layer is pytest, about 2,160 tests. Above it, scenario regression starts a real server and checks OSPF, BGP, STP and more in 12 scenarios. Then come checks with real tools, and finally GitHub CI runs the same tests again.');

// 4b. pytest と仲間の道具 / PyTorch の位置づけ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Test tools, and PyTorch as the code under test', { placeholder: 'title' });
const tools4 = [
  ['pytest', 'The core that collects and runs tests'],
  ['pytest-asyncio', 'Time-driven processing (BGP, etc.)'],
  ['pytest-cov', 'How much of the code the tests went through'],
  ['TestClient', 'Call the API without starting a server'],
  ['ruff', 'Code style checks'],
];
txt(s, 'Test tools (CI installs the same set)', { x: 0.5, y: 1.15, w: 5.2, h: 0.35, fontSize: 13, bold: true, color: C.accent1 });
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
  { text: 'Not a test tool; used for anomaly detection (CPU and other "unusual" behavior)', options: { bullet: true, breakLine: true } },
  { text: 'The download site is unreachable, so a locally downloaded copy was put in a GitHub Release and installed from there', options: { bullet: true, breakLine: true } },
  { text: 'Not required by the app. If missing, 8 tests are skipped', options: { bullet: true, breakLine: true } },
  { text: 'The default is the NumPy version, which is tested every time', options: { bullet: true } },
], { x: 6.25, y: 2.0, w: 3.05, h: 2.9, fontSize: 11, paraSpaceAfter: 6 });
s.addNotes('The main test tool is pytest, with pytest-asyncio for time-driven processing, pytest-cov for how far the tests reach, FastAPI\'s TestClient for calling the API without starting the server, and ruff for style checks. CI installs the same set. PyTorch is not a test tool; it is a library on the tested side, used for anomaly detection. Its download site is unreachable from the sandbox, so we took a detour: a locally downloaded file was installed via a GitHub Release. The app doesn\'t require it, so environments without it skip those tests.');

// 6. 本物のツール
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Verifying with real tools', { placeholder: 'title' });
const H = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 13 };
const R = (a, b, c) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }, { text: c, options: { color: C.accent2 } }];
s.addTable([
  [{ text: 'Tool', options: H }, { text: 'What was checked', options: H }, { text: 'Result', options: H }],
  R('snmpwalk / snmpget', 'IF-MIB of a standby uplink', 'BPDUs increase every 2 seconds'),
  R('snmpget', '10 pings from a PC (1000 B)', '10 unicasts, 10,280 B'),
  R('gnmic', 'gNMI 1-second stream', 'Arrives every second, grows by the ping traffic'),
  R('Playwright', 'Open and operate the UI in a browser', '0 errors in display and operation'),
  R('uvicorn + curl', 'Send CLI to a real server', 'show output matches API values'),
  R('pyATS / Genie', 'Read show output with a real-device parser', 'Found and fixed unreadable formats (earlier)'),
  R('Batfish / GoBGP', 'Compare route calculation with real BGP', 'Found and fixed mismatches (earlier)'),
], { x: 0.5, y: 1.25, w: 9.0, colW: [2.1, 3.4, 3.5], fontSize: 12, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.45, valign: 'middle', objectName: 'tools table' });
s.addNotes('Unit tests stay inside the emulated world, so we separately check whether things look right from real monitoring tools. We use net-snmp\'s snmpwalk, gnmic, Playwright to drive a browser, and more.');

// 6b. 試験の全体像
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('All the tests: emulated inside, real tools outside', { placeholder: 'title' });
const OV = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 12 };
const ov = (a, b, c, inside) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b },
  { text: c, options: { color: inside ? C.accent1 : C.accent2 } }];
s.addTable([
  [{ text: 'Test', options: OV }, { text: 'What it checks', options: OV }, { text: 'Tools', options: OV }],
  ov('Unit and integration', 'Each part works correctly', 'pytest (about 2,160 tests)', true),
  ov('Scenario regression', 'OSPF, BGP and STP work end to end on a real server', 'scenario_regression (12)', true),
  ov('Model × protocol', 'Normal, fault, recovery and flap for 3 models × 4 protocols', '144 combinations', true),
  ov('LLM judgment', '"Is it correct in meaning", hard to write as string matching', 'llm_judge', true),
  ov('Real tools', 'Correct as seen by monitoring and automation tools', 'snmpwalk, gnmic, pyATS, etc.', false),
  ov('Route injector', 'Inject real RIP / BGP from outside; does it receive and propagate it?', 'route_injector_cli', false),
  ov('Real environment', 'SNMP, gNMI and traps on a real Catalyst at home', 'Real device', false),
  ov('CI', 'Prevents "it passes on my machine"', 'GitHub Actions', false),
], { x: 0.5, y: 1.15, w: 9.0, colW: [1.9, 4.4, 2.7], fontSize: 11, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.39, valign: 'middle', objectName: 'overview table' });
txt(s, [{ text: 'Cyan', options: { color: C.accent1, bold: true } }, { text: ' = checked inside the emulation' },
        { text: '   Orange', options: { color: C.accent2, bold: true } }, { text: ' = hit with real tools from outside. Bugs one side misses, the other catches' }],
    { x: 0.5, y: 4.82, w: 9, h: 0.3, fontSize: 11 });
s.addNotes('There are 8 main kinds of tests. The top 4 check things inside the emulation, and the bottom 4 hit it with real tools from outside. The 2 real STP bugs passed the unit tests and were only found by looking at the numbers with real tools. Having both reduces what slips through.');

// 6c. 自律型ラボ検証
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Letting AI fix faults, and judging with a fixed procedure', { placeholder: 'title' });
const auto = [
  ['Exercise', 'A broken lab and the answer', C.accent2],
  ['Observe', 'Look at the symptoms', C.accent1],
  ['Narrow down', 'Down to one cause', C.accent1],
  ['Fix', 'Minimal config', C.accent1],
  ['Confirm', 'With a fixed procedure', C.accent5],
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
txt(s, 'If the check fails, rebuild the lab in its broken state and start again from 2', { x: 0.5, y: 2.42, w: 9, h: 0.3, fontSize: 11, color: C.accent2, align: 'center' });
card(s, 0.5, 2.85, 4.35, 2.2, 'autolab guard card');
txt(s, 'Keeping it from running wild', { x: 0.75, y: 2.98, w: 3.9, h: 0.32, fontSize: 14, bold: true, color: C.accent3 });
txt(s, [
  { text: 'Never runs reload, write erase and the like', options: { bullet: true, breakLine: true } },
  { text: 'Limits on moves, rebuilds and time', options: { bullet: true, breakLine: true } },
  { text: 'Stops if the same command gives the same result 3 times', options: { bullet: true, breakLine: true } },
  { text: 'Must write "what it wants to check" for every move, kept as evidence', options: { bullet: true } },
], { x: 0.75, y: 3.35, w: 3.95, h: 1.65, fontSize: 11, paraSpaceAfter: 4 });
const JH = { bold: true, color: C.text1, fill: { color: C.accent5 }, fontSize: 11 };
const jr = (a, b, col) => [{ text: a, options: { bold: true, color: col } }, { text: b }];
s.addTable([
  [{ text: 'Verdict', options: JH }, { text: 'Meaning', options: JH }],
  jr('Matches the answer', 'Fixed with the same change as the answer', THEME.colors.accent5),
  jr('Alternative fix', 'A different fix. Another AI judged it the same idea', THEME.colors.accent5),
  jr('Needs a human check', 'Fixed but can\'t be judged. Not counted as solved', THEME.colors.accent2),
  jr('Unsolved', 'Not fixed, or a shortcut such as a static route', THEME.colors.accent3),
], { x: 5.15, y: 2.85, w: 4.35, colW: [1.2, 3.15], fontSize: 10.5, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'autolab judge table' });
s.addNotes('We built a setup that hands the AI a fault ticket and has it investigate and fix the cause in a lab on the emulator. Whether it\'s fixed is not asked of the AI; it\'s judged with a fixed procedure using the routing table and ping. If the check fails, the lab is rebuilt in its broken state and the AI tries again. Risky commands such as reload are never run, there are limits on moves and time, and it stops if it repeats itself. A fix that differs from the answer is judged by another AI, and if it can\'t be judged, it doesn\'t pass. The AI can be connected through an OpenAI-compatible API such as Ollama, or from Claude Code via MCP.');

// 6d. 課題を作るとエミュレータの穴が見つかる
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Just building the exercises exposed gaps in the emulator', { placeholder: 'title' });
const AH = { bold: true, color: C.text1, fill: { color: C.accent1 }, fontSize: 11 };
const ar = (a, b, c) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b }, { text: c, options: { color: THEME.colors.accent5, bold: true } }];
s.addTable([
  [{ text: 'Exercise (3 OSPF routers)', options: AH }, { text: 'Emulator before the work', options: AH }, { text: 'Result', options: AH }],
  ar('Area mismatch', 'Adjacency doesn\'t come back after the fix', 'Solvable'),
  ar('Hello interval mismatch', 'Ignored the IF setting; adjacency stayed up', 'Solvable'),
  ar('passive-interface', 'Didn\'t work when an IF was specified', 'Solvable'),
  ar('MD5 auth key mismatch', 'The auth command didn\'t work', 'Solvable'),
  ar('Missing network statement', 'No route even after adding it later', 'Solvable'),
  ar('Subnet mismatch, shutdown', 'No problem', 'Solvable'),
], { x: 0.5, y: 1.15, w: 5.6, colW: [1.8, 2.9, 0.9], fontSize: 10.5, color: C.background2, fill: { color: C.text2 },
     border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.45, valign: 'middle', objectName: 'autolab fault table' });
txt(s, 'All 7 exercises are fixed "matching the answer" when the answer is applied (13-26 s each)', { x: 0.5, y: 4.4, w: 5.6, h: 0.5, fontSize: 11, color: C.accent1 });
card(s, 6.35, 1.15, 3.15, 3.9, 'autolab mcp card');
hex(s, 6.6, 1.32, 0.5, C.accent4, '', 'autolab mcp hex');
txt(s, 'From an external AI via MCP', { x: 7.2, y: 1.36, w: 2.2, h: 0.42, fontSize: 14, bold: true, color: C.background1, valign: 'middle' });
txt(s, [
  { text: 'Claude solved the Hello interval exercise without seeing the answer: 7 moves, 72 s, "matches the answer"', options: { bullet: true, breakLine: true } },
  { text: 'The AI sees only 5 tools (ticket, command, logs, check, finish). Rebuild and the answer are hidden', options: { bullet: true, breakLine: true } },
  { text: 'Runs with Ollama and similar are tried on a local PC (unreachable from the sandbox)', options: { bullet: true } },
], { x: 6.6, y: 1.95, w: 2.75, h: 3.0, fontSize: 11, paraSpaceAfter: 6 });
s.addNotes('When building an exercise, we first check that injecting the fault really breaks things and applying the answer really fixes them. Doing this exposed gaps on the emulator\'s OSPF side in 5 of the 7 exercises: the adjacency didn\'t come back after fixing an area mismatch, the interface Hello interval was ignored, passive-interface didn\'t work when an interface was specified, the MD5 authentication command didn\'t work, and routes from a network statement added later didn\'t appear. After fixing them, we confirmed that all 7 exercises are fixed by their answers. Claude Code, acting as an external AI via MCP, solved the Hello interval exercise without seeing the answer and fixed it matching the answer in 7 moves and 72 seconds. Runs with local AI such as Ollama are tried on a local PC, because the sandbox can\'t download the models.');

// 9c. 知らないうちに CI/CD
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Tests and CI/CD' });
s.addText('Running CI/CD without even noticing', { placeholder: 'title' });
const cicdFlow = [
  ['Human', '"Do it"', C.accent2],
  ['Claude', 'Push to a work branch', C.accent1],
  ['CI', 'GitHub runs all tests automatically', C.accent5],
  ['Human', '"Merge it"', C.accent2],
  ['CD', 'Render publishes main', C.accent4],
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
txt(s, 'CI (continuous integration)', { x: 0.75, y: 2.9, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: C.accent5 });
txt(s, 'Merge small changes often and test everything automatically each time. Here, every push runs about 2,200 pytest tests and scenario regression on GitHub Actions (~20 min). Red means no merge until fixed', { x: 0.75, y: 3.3, w: 3.9, h: 1.4, fontSize: 11.5 });
txt(s, 'CD (continuous delivery)', { x: 5.4, y: 2.9, w: 3.9, h: 0.35, fontSize: 14, bold: true, color: C.accent4 });
txt(s, 'Keep what passed the tests ready to ship at any time, and ship it. Here, main is always kept green and the public Render build (network-lab-emulator.onrender.com) is built from main', { x: 5.4, y: 3.3, w: 3.9, h: 1.4, fontSize: 11.5 });
txt(s, 'Example: CI stopped a push in red that changed a sample config but forgot to update the test (11/21)', { x: 0.75, y: 4.2, w: 3.9, h: 0.5, fontSize: 11, color: C.accent5 });
txt(s, 'Example: a PR with a red commit waits for "merge it" until it turns green', { x: 5.4, y: 4.2, w: 3.9, h: 0.5, fontSize: 11, color: C.accent4 });
txt(s, 'Even without knowing the terms, the two phrases "do it" and "merge it" act as the CI/CD switches', { x: 0.5, y: 4.88, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('Even without thinking about the term CI/CD, this project runs in CI/CD form. When the person says "do it", Claude pushes to a work branch, and each time GitHub Actions automatically runs about 2,200 tests and scenario regression. That is CI. When it\'s green and the person says "merge it", it goes into main, and the public build is made from main. That is CD. Without knowing the terms, the person holds the approval gates with two phrases.');

// 7. CI が落ちたとき
pres.addSection({ title: 'Handling failures' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Handling failures' });
s.addText('When CI fails, find the cause instead of rerunning', { placeholder: 'title' });
const cases = [
  ['L2 loop', 'A background periodic task raised the alarm before the test did', 'Stop the periodic task during the test and call detection directly', C.accent2],
  ['STP recovery log', 'During no shutdown, BPDUs rebuilt the port and the peer\'s up log never appeared', 'A real emulator bug. Only the recovery path rebuilds a port that was taken down', C.accent3],
  ['RIP scenario', 'Routes sometimes reached the neighbor before the filter', 'Put distribute-list before network', C.accent2],
];
cases.forEach(([h, cause, fix, col], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.25, 2.85, 3.65, 'case card ' + (i + 1));
  hex(s, x + 0.25, 1.45, 0.5, col, i === 1 ? 'Alert' : 'Warn', 'case hex ' + (i + 1), i === 1 ? C.background1 : C.text1);
  txt(s, h, { x: x + 0.9, y: 1.5, w: 1.8, h: 0.45, fontSize: 15, bold: true, color: C.background1, valign: 'middle' });
  txt(s, 'Cause', { x: x + 0.25, y: 2.15, w: 2.4, h: 0.3, fontSize: 11, bold: true, color: C.accent6 });
  txt(s, cause, { x: x + 0.25, y: 2.45, w: 2.4, h: 1.05, fontSize: 12 });
  txt(s, 'Fix', { x: x + 0.25, y: 3.5, w: 2.4, h: 0.3, fontSize: 11, bold: true, color: C.accent6 });
  txt(s, fix, { x: x + 0.25, y: 3.8, w: 2.4, h: 1.0, fontSize: 12, color: C.background1 });
});
s.addNotes('One day, 3 tests failed in GitHub CI. None were written off as "flaky"; we tracked down the cause of each. The second one, STP, was a real bug in the emulator itself, not in the test.');

// 8. 再現してから直す
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Handling failures' });
s.addText('First, reproduce the same failure locally', { placeholder: 'title' });
card(s, 0.5, 1.25, 4.35, 3.2, 'before card');
card(s, 5.15, 1.25, 4.35, 3.2, 'after card');
txt(s, 'Code before the fix', { x: 0.8, y: 1.45, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: C.accent3 });
txt(s, 'Temporarily adding "wait 2.5 s right after closing the loop" to the test triggers exactly the CI failure every time', { x: 0.8, y: 1.95, w: 3.8, h: 1.1, fontSize: 13 });
s.addText('assert (0 == 1)\n1 failed', { x: 0.8, y: 3.2, w: 3.8, h: 0.9, fontFace: 'Courier New', fontSize: 14, color: C.accent3, fill: { color: C.text1 }, margin: 8, isTextBox: true, objectName: 'before output' });
txt(s, 'Code after the fix', { x: 5.45, y: 1.45, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: C.accent5 });
txt(s, 'Passes even with the same 2.5 s wait. Remove the wait and confirm again with the full suite and CI', { x: 5.45, y: 1.95, w: 3.8, h: 1.1, fontSize: 13 });
s.addText('29 passed', { x: 5.45, y: 3.2, w: 3.8, h: 0.9, fontFace: 'Courier New', fontSize: 14, color: C.accent5, fill: { color: C.text1 }, margin: 8, isTextBox: true, objectName: 'after output' });
txt(s, 'A fix you can\'t reproduce can\'t be told apart from "it just happened to pass"', { x: 0.5, y: 4.65, w: 9, h: 0.35, fontSize: 13, italic: true, color: C.accent2 });
s.addNotes('For a test that fails only sometimes, we deliberately create the failing condition to reproduce it. This time, adding a 2.5-second wait produced the same assert (0 == 1) as CI every time. After the fix, we confirmed it passes under the same condition.');

// 9. 見つかった実バグ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Handling failures' });
s.addText('Real bugs found while verifying (examples)', { placeholder: 'title' });
const bugs = [
  ['STP', 'With a different SVI subnet, BPDUs didn\'t arrive and both switches stayed "root"'],
  ['STP', 'After no shutdown, the peer\'s up log didn\'t appear and LINK DOWN remained'],
  ['Counters', 'Adding 1/30 sixty times gives 1.999…, so one LLDP frame was undercounted'],
  ['SNMP', 'L2 access ports didn\'t appear in IF-MIB, so traffic couldn\'t be read'],
  ['PC', 'ping -c / -s didn\'t move counters, and ifconfig didn\'t set the IP'],
  ['Scan', 'Stopping during the last device let "complete" overwrite "stopped"'],
];
bugs.forEach(([tag, b], i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const x = 0.5 + col * 4.6, y = 1.25 + row * 1.2;
  hex(s, x, y, 0.55, C.accent3, '!', 'bug hex ' + (i + 1), C.background1);
  txt(s, tag, { x: x + 0.7, y: y + 0.0, w: 3.6, h: 0.3, fontSize: 12, bold: true, color: C.accent3 });
  txt(s, b, { x: x + 0.7, y: y + 0.3, w: 3.7, h: 0.8, fontSize: 12 });
});
s.addNotes('Checking a new feature with real tools also uncovers bugs in related places. These 6 are examples of real bugs we found and fixed. The first STP one was noticed while checking SNMP counters. The last one is a stop-timing bug, found while hunting the cause of a test that failed only sometimes in CI.');

// 9b. ある 1 日の実況
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Handling failures' });
s.addText('A day in the life (2026-11-20)', { placeholder: 'title' });
const day = [
  ['CI', 'In the morning PR, 3 GitHub tests fail', C.accent3],
  ['Reproduce and fix', 'Reproduced the same failures locally. One was a real STP bug (no recovery log)', C.accent3],
  ['Request', '"SNMP counters for each device\'s ports"', C.accent1],
  ['Build and verify', 'All 2,134 tests pass. snmpwalk reveals "STP: both switches are root"', C.accent2],
  ['Cause', 'BPDUs were going through the "same IP subnet?" check. Removed it and fixed', C.accent3],
  ['Merge', 'Confirmed green and merged into main. Summarized in this deck', C.accent5],
];
day.forEach(([h, b, col], i) => {
  const y = 1.12 + i * 0.64;
  hex(s, 0.6, y, 0.48, col, String(i + 1), 'day hex ' + (i + 1), col === C.accent3 ? C.background1 : C.text1);
  txt(s, h, { x: 1.25, y: y + 0.04, w: 1.75, h: 0.35, fontSize: 14, bold: true, color: C.background1 });
  txt(s, b, { x: 3.0, y: y + 0.04, w: 6.5, h: 0.35, fontSize: 12 });
});
s.addNotes('This is the flow of 2026-11-20. In the morning, 3 GitHub tests failed on a PR. We reproduced the same failures locally and fixed them; one was a real emulator bug where the STP recovery log didn\'t appear. In the afternoon, we were asked for port SNMP counters, implemented them, and the full suite passed. But while looking at the numbers with real snmpwalk, we noticed both STP switches were staying root. The cause was that L2 BPDUs were going through the IP subnet check. We fixed it, confirmed green and merged into main.');

// 10. 役割分担
pres.addSection({ title: 'Wrap-up' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Wrap-up' });
s.addText('What people decide, what Claude carries forward', { placeholder: 'title' });
card(s, 0.5, 1.25, 4.35, 3.6, 'human card');
card(s, 5.15, 1.25, 4.35, 3.6, 'claude card');
hex(s, 0.8, 1.45, 0.55, C.accent2, 'Human', 'human hex');
hex(s, 5.45, 1.45, 0.55, C.accent1, 'AI', 'claude hex');
txt(s, 'Human', { x: 1.5, y: 1.5, w: 3, h: 0.45, fontSize: 18, bold: true, color: C.background1, valign: 'middle' });
txt(s, 'Claude', { x: 6.15, y: 1.5, w: 3, h: 0.45, fontSize: 18, bold: true, color: C.background1, valign: 'middle' });
const humanList = ['Decide what to build and the priorities', 'Judge how the screens look', 'Try it on real devices at home (Catalyst)', 'Decide "merge into main"'];
const claudeList = ['Read code, implement, write tests', 'Verify behavior with real tools', 'Find and fix the causes of CI failures', 'Write docs and change summaries'];
txt(s, humanList.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < humanList.length - 1 } })), { x: 0.8, y: 2.25, w: 3.8, h: 2.4, fontSize: 14, paraSpaceAfter: 8 });
txt(s, claudeList.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < claudeList.length - 1 } })), { x: 5.45, y: 2.25, w: 3.8, h: 2.4, fontSize: 14, paraSpaceAfter: 8 });
s.addNotes('People decide direction and judgment: what to build, how it looks, whether to try it on real devices at home, and whether to merge into main. Claude carries out the hands-on work and the verification.');

// 11. 安全装置
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Wrap-up' });
s.addText('Rules to keep it from going too far on its own', { placeholder: 'title' });
const rules = [
  ['Merge into main only when a person asks', 'Even with green CI, no merge without instruction'],
  ['Don\'t rewrite history', 'When a force push was blocked, a normal merge was used instead'],
  ['Never commit secrets', 'API keys in environment variables. Certificates in .gitignore'],
  ['Don\'t delete tests to get green', 'Fix the cause of failing tests. No skipping or disabling'],
];
rules.forEach(([h, b], i) => {
  const y = 1.25 + i * 0.9;
  hex(s, 0.5, y, 0.6, C.accent5, String(i + 1), 'rule hex ' + (i + 1));
  txt(s, h, { x: 1.3, y: y + 0.02, w: 8, h: 0.35, fontSize: 15, bold: true, color: C.background1 });
  txt(s, b, { x: 1.3, y: y + 0.38, w: 8, h: 0.4, fontSize: 12 });
});
s.addNotes('The more you hand to AI, the more the rules matter. When a force push was blocked by the environment, we handled it with a normal merge. Merging into main happens only when someone says "merge it".');

// 11b. AI ドリブンで AWS を作るなら
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Wrap-up' });
s.addText('Building AWS the AI-driven way', { placeholder: 'title' });
const awsFlow = [
  ['Human', 'State the requirements', C.accent2],
  ['Claude', 'Write Terraform, etc.', C.accent1],
  ['Sandbox', 'fmt, validate, plan, try in a mock environment', C.accent2],
  ['CI', 'lint, security checks, plan on the PR', C.accent5],
  ['Human', 'Review the plan and approve apply', C.accent2],
  ['Claude', 'Check with describe and keep a record', C.accent1],
];
awsFlow.forEach(([who, what, col], i) => {
  const x = 0.5 + i * 1.53;
  hex(s, x + 0.4, 1.1, 0.55, col, String(i + 1), 'aws hex ' + (i + 1));
  txt(s, who, { x, y: 1.65, w: 1.45, h: 0.3, fontSize: 12, bold: true, color: C.background1, align: 'center' });
  txt(s, what, { x, y: 1.95, w: 1.45, h: 0.7, fontSize: 9.5, align: 'center' });
});
card(s, 0.5, 2.8, 4.35, 2.2, 'aws done card');
card(s, 5.15, 2.8, 4.35, 2.2, 'aws guard card');
txt(s, 'What was actually done in this lab', { x: 0.75, y: 2.92, w: 3.9, h: 0.35, fontSize: 13, bold: true, color: C.accent5 });
const awsDone = [
  'Made the ALB a mock device buildable with aws-cli syntax and checked load balancing with real HTTP',
  'Compared it with the definitions aws-cli reads (botocore) and fixed missing items',
  'Not yet built on real AWS',
];
txt(s, awsDone.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < awsDone.length - 1 } })), { x: 0.75, y: 3.3, w: 3.95, h: 1.65, fontSize: 10.5, paraSpaceAfter: 4 });
txt(s, 'Rules for production AWS', { x: 5.4, y: 2.92, w: 3.9, h: 0.35, fontSize: 13, bold: true, color: C.accent3 });
const awsGuard = [
  'Keys given to AI are for plan (read-only) only. apply comes after human approval',
  'Don\'t paste keys into chat. Use time-limited credentials (OIDC, etc.)',
  'Outbound traffic is allow-listed: open only destinations for AWS APIs',
  'Costs and deletion (destroy) are always checked by a person',
];
txt(s, 'For Kiro on AWS, see the separate deck "Building AWS with Kiro" (docs/slides/ai-driven-dev-kiro.en.pptx)', { x: 0.5, y: 5.05, w: 6, h: 0.2, fontSize: 9, color: C.accent1 });
txt(s, awsGuard.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < awsGuard.length - 1 } })), { x: 5.4, y: 3.3, w: 3.95, h: 1.65, fontSize: 10.5, paraSpaceAfter: 4 });
s.addNotes('Building on AWS can also be AI-driven with the same flow as this deck. The person states the requirements, Claude writes Terraform or similar, runs fmt, validate and plan in the sandbox, and tries it in a mock environment. CI runs lint and security checks, and the plan output goes on the PR. The person reviews the plan and approves apply, and Claude checks the result with aws describe commands and keeps a record. What we actually did in this lab is turn the ALB into a mock device buildable with aws-cli syntax, check load balancing with real HTTP, and compare it with the definitions aws-cli reads. We have not built anything on real AWS yet. In production, we would keep four rules: keys given to AI are read-only and apply comes after human approval, keys are never pasted into chat, outbound traffic is open only to the AWS APIs, and a person checks costs and deletions. Details are in docs/ai-driven-aws.md.');

// 12. 次の一手
s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'Wrap-up' });
s.addText('Next steps', { placeholder: 'title' });
s.addText([
  { text: 'Parallelize the full test run to shorten CI\'s ~20 minutes', options: { bullet: true, breakLine: true } },
  { text: 'The sandbox performance wall: rewrite the relay with async I/O', options: { bullet: true, breakLine: true } },
  { text: 'For AWS: automate up to plan, apply with human approval', options: { bullet: true } },
], { placeholder: 'body', paraSpaceAfter: 6 });
hex(s, 7.75, 0.45, 0.9, C.accent1, '', 'motif hex 1');
hex(s, 8.55, 0.95, 0.65, C.accent2, '', 'motif hex 2');
hex(s, 7.95, 1.25, 0.5, C.accent3, '', 'motif hex 3');
s.addNotes('There are three next steps. Parallelize the full test run to shorten CI, which takes about 20 minutes on every push. Rewrite the relay that forms the sandbox performance wall (two threads per connection) with asynchronous I/O. And for building on AWS, set up a flow where AI and CI automate everything up to plan, and apply happens after human approval.');

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log('wrote', OUT);
})();
