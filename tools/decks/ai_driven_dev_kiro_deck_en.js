const pptxgen = require('pptxgenjs');
const { applyTheme } = require('/root/.claude/skills/synced/873d3bbd-f5ee-4b8c-9a98-2572553cb7c0_eea210e2-e365-400d-9ef2-489ddbf84912/pptx/scripts/apply_theme.js');

const OUT = process.argv[2] || 'deck.pptx';
const THEME = {
  name: 'Nirvana Behind',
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
pres.title = 'Building AWS with Kiro';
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
    { text: { text: 'Nirvana Lab · Building AWS with Kiro', options: { x: 0.5, y: 5.2, w: 6, h: 0.3, fontSize: 9, color: C.accent6, margin: 0 } } },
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

// タイトル
pres.addSection({ title: 'Introduction' });
let s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'Introduction' });
s.addText('Building AWS with Kiro', { placeholder: 'title' });
s.addText('Building VPC, Direct Connect, ALB and NLB; requirements, design and procedure docs; operating steps and change management (as of 2026-11-22)', { placeholder: 'body' });
hex(s, 7.75, 0.45, 0.9, C.accent1, '', 'motif hex 1');
hex(s, 8.55, 0.95, 0.65, C.accent2, '', 'motif hex 2');
hex(s, 7.95, 1.25, 0.5, C.accent3, '', 'motif hex 3');
s.addNotes('This deck sorts out how to build on AWS with Kiro, the AWS AI development tool. We look in turn at what Kiro is, what becomes easier on AWS and what stays with people, points to watch for VPC, Direct Connect, ALB and NLB, and how to produce requirements and design documents. The content was checked against official documentation as of November 2026; Kiro itself was not actually run. Only the automatic generation of design documents was really tried, using the lab\'s mock ALB. It continues the parent deck "Behind the Scenes of AI-Driven Development".');

pres.addSection({ title: 'What is Kiro' });
// 11c. AWS の Kiro で開発するなら
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'What is Kiro' });
s.addText('What is Kiro: an AI development tool that starts from specs', { placeholder: 'title' });
txt(s, 'Kiro: AWS\'s AI development tool (VS Code-style editor, CLI, web). Its hallmark is writing a "spec" before the code', { x: 0.5, y: 1.0, w: 9, h: 0.4, fontSize: 12, color: C.accent1 });
const KH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 11 };
const kn = (t) => ({ text: t, options: { bold: true, color: C.background1 } });
s.addTable([
  [{ text: 'Kiro mechanism', options: KH }, { text: 'What it does', options: KH }, { text: 'Equivalent in this project (Claude Code)', options: KH }],
  [kn('Specs'), { text: 'From a request, first writes requirements.md, design.md and tasks.md, then implements task by task' }, { text: 'Requirements decided in conversation, results kept in docs/' }],
  [kn('Steering'), { text: 'Passes the project\'s rules as Markdown every time' }, { text: 'CLAUDE.md' }],
  [kn('Hooks'), { text: 'Runs fixed tasks in the background on save, create, etc.' }, { text: 'Claude Code hooks (e.g. prompting commit and push before finishing)' }],
  [kn('Cloud sessions / autonomous agent'), { text: 'Keeps working in a managed, isolated cloud environment even after you close your machine' }, { text: 'LLM sandbox (this project\'s workspace)' }],
  [kn('MCP, Powers'), { text: 'Connects external tools. Powers come with guides for AWS, such as SAM' }, { text: 'MCP (GitHub, etc.), skills' }],
], { x: 0.5, y: 1.45, w: 9.0, colW: [2.3, 3.6, 3.1], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.46, valign: 'middle', objectName: 'kiro table' });
txt(s, 'For AWS builds: requirements in Specs, architecture diagram in design, Terraform/SAM work split into tasks, then follow the parent deck\'s "Building AWS the AI-driven way" flow (plan → human approval → apply)', { x: 0.5, y: 4.3, w: 9, h: 0.45, fontSize: 11 });
txt(s, 'Caution: Kiro\'s isolated cloud environment has unrestricted outbound traffic by default (this project\'s sandbox is allow-listed). Handle keys with equal care', { x: 0.5, y: 4.75, w: 9, h: 0.4, fontSize: 10.5, color: C.accent3 });
s.addNotes('AWS has an AI development tool called Kiro. Besides a VS Code-style editor, it can be used from a CLI or the web. Its hallmark is creating a spec before writing code: from a request it produces three Markdown files, requirements, design and tasks, and implements in task order. Steering, which passes the project\'s rules every time, corresponds to this project\'s CLAUDE.md. Hooks, which run tasks in the background on save and similar events, correspond to Claude Code\'s hooks. Cloud sessions and the autonomous agent keep working in a managed, isolated cloud environment, the same idea as this project\'s LLM sandbox. To use it for building on AWS, put requirements in Specs, the architecture in design, and Terraform or SAM work in tasks, then follow the parent deck\'s "Building AWS the AI-driven way" flow. As a caution, Kiro\'s isolated cloud environment has no outbound restrictions by default, so handle keys carefully. This deck did not actually run Kiro. The content was checked against official documentation as of November 2026.');

pres.addSection({ title: 'Building on AWS' });
// 11d. Kiro で AWS 構築は楽になる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Does Kiro make building on AWS easier?', { placeholder: 'title' });
card(s, 0.5, 1.1, 4.35, 3.4, 'kiro easy card');
card(s, 5.15, 1.1, 4.35, 3.4, 'kiro hard card');
txt(s, 'Stages that get easier', { x: 0.75, y: 1.25, w: 3.9, h: 0.35, fontSize: 15, bold: true, color: C.accent5 });
const kEasy = [
  ['Write', 'Produce CDK, CloudFormation or Terraform from a request. Powers (CDK/CFn, SAM, Terraform) include guides and tools'],
  ['Research', 'Build while looking up docs and current resources with AWS MCP servers'],
  ['Deploy', 'AWS MCP Server\'s deployment SOP goes as far as creating CDK and deploying with CloudFormation (preview)'],
];
kEasy.forEach(([h, b], i) => {
  const y = 1.7 + i * 0.9;
  txt(s, h, { x: 0.75, y, w: 0.9, h: 0.3, fontSize: 13, bold: true, color: C.background1 });
  txt(s, b, { x: 1.6, y, w: 3.1, h: 0.85, fontSize: 10.5 });
});
txt(s, 'Stages that don\'t get easier, or grow', { x: 5.4, y: 1.25, w: 3.9, h: 0.35, fontSize: 15, bold: true, color: C.accent3 });
const kHard = [
  ['Write the spec', 'Specs (requirements, design, tasks) come first, so the first stage grows. In exchange, rework drops'],
  ['Decide', 'People decide network design, permissions and cost'],
  ['Verify', 'People check the plan and the result. "Verifying is harder than building" holds with Kiro too'],
];
kHard.forEach(([h, b], i) => {
  const y = 1.7 + i * 0.9;
  txt(s, h, { x: 5.4, y, w: 1.15, h: 0.3, fontSize: 13, bold: true, color: C.background1 });
  txt(s, b, { x: 6.55, y, w: 2.8, h: 0.85, fontSize: 10.5 });
});
txt(s, '"Write, research, deploy" gets faster. Deciding and verifying stay with people', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('With Kiro, three parts of building on AWS get easier: writing, researching and deploying. It can produce CDK, CloudFormation or Terraform code from a request, and the AWS Powers bundle guides and tools. With AWS MCP servers it can build while looking up docs and current resources, and with the deployment SOP it can go as far as creating CDK and deploying with CloudFormation. That is a preview feature, though. On the other hand, Specs come first, so the first stage actually grows. Decisions on network design, permissions and cost, and checking the plan and the result, stay with people.');

// 11e. 条件と、AWS を変更する 2 つの方法
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Are the requirements strict? Can Kiro change AWS?', { placeholder: 'title' });
txt(s, 'Getting started isn\'t hard. What deserves strict thought is how AWS permissions are handed over', { x: 0.5, y: 1.0, w: 9, h: 0.35, fontSize: 12, color: C.accent1 });
s.addTable([
  [{ text: 'Item', options: KH }, { text: 'Requirement', options: KH }],
  [kn('Signing in to Kiro'), { text: 'GitHub, Google, AWS Builder ID or IAM Identity Center. For company use, IAM Identity Center is assumed' }],
  [kn('Plan'), { text: 'The free tier is small at 50 credits a month. Serious use needs a paid plan (Enterprise billed through AWS for companies)' }],
  [kn('Changing AWS'), { text: 'Needs valid AWS credentials on that PC and IAM permissions sufficient for the change' }],
], { x: 0.5, y: 1.4, w: 9.0, colW: [2.0, 7.0], fontSize: 10.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'kiro cond table' });
txt(s, 'Kiro can change AWS. Two ways', { x: 0.5, y: 3.25, w: 9, h: 0.35, fontSize: 13, bold: true, color: C.accent5 });
card(s, 0.5, 3.65, 4.35, 1.05, 'kiro way1 card');
card(s, 5.15, 3.65, 4.35, 1.05, 'kiro way2 card');
hex(s, 0.65, 3.8, 0.4, C.accent1, '1', 'kiro way1 hex');
hex(s, 5.3, 3.8, 0.4, C.accent1, '2', 'kiro way2 hex');
txt(s, 'Via terminal commands', { x: 1.15, y: 3.75, w: 3.6, h: 0.3, fontSize: 12, bold: true, color: C.background1 });
txt(s, 'Runs aws, cdk deploy, terraform apply, etc.', { x: 1.15, y: 4.08, w: 3.6, h: 0.55, fontSize: 10.5 });
txt(s, 'Via AWS MCP Server', { x: 5.8, y: 3.75, w: 3.6, h: 0.3, fontSize: 12, bold: true, color: C.background1 });
txt(s, 'Calls AWS APIs directly. Auth via SigV4 (MCP Proxy for AWS) or AWS Sign-in OAuth', { x: 5.8, y: 4.08, w: 3.6, h: 0.55, fontSize: 10.5 });
txt(s, 'Either way, authentication uses that PC\'s AWS settings (~/.aws, environment variables, IAM role), not Kiro', { x: 0.5, y: 4.8, w: 9, h: 0.35, fontSize: 11, italic: true, color: C.accent2 });
s.addNotes('The requirements for starting with Kiro aren\'t hard. Sign-in is through GitHub, Google, AWS Builder ID or IAM Identity Center, and company use assumes IAM Identity Center. The free tier is small at 50 credits a month, so serious use needs a paid plan. What deserves strict thought is how AWS permissions are handed over. Kiro can change AWS, in two ways: running aws, cdk deploy or terraform apply in a terminal, or calling AWS APIs directly through the AWS MCP Server. In both cases authentication uses that PC\'s AWS settings, not Kiro itself.');

// 11f. 必要なものと安全のためのおすすめ
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('What you need to change AWS with Kiro', { placeholder: 'title' });
card(s, 0.5, 1.1, 4.35, 3.75, 'kiro need card');
card(s, 5.15, 1.1, 4.35, 3.75, 'kiro safe card');
txt(s, 'What you need', { x: 0.75, y: 1.25, w: 3.9, h: 0.35, fontSize: 15, bold: true, color: C.accent1 });
const kNeed = [
  ['Kiro', 'The editor or CLI, and an account to sign in'],
  ['AWS CLI and credentials', 'Temporary SSO (IAM Identity Center) credentials are best'],
  ['Build tools', 'CDK 2.x or Terraform. The SAM CLI if you use SAM'],
  ['MCP settings', 'Install via ~/.kiro/settings/mcp.json or Powers'],
  ['IAM permissions', 'Only what the resources you build require'],
];
kNeed.forEach(([h, b], i) => {
  const y = 1.7 + i * 0.62;
  hex(s, 0.75, y, 0.36, C.accent1, String(i + 1), 'need hex ' + (i + 1));
  txt(s, h, { x: 1.2, y: y - 0.04, w: 3.5, h: 0.28, fontSize: 11.5, bold: true, color: C.background1 });
  txt(s, b, { x: 1.2, y: y + 0.24, w: 3.5, h: 0.3, fontSize: 10 });
});
txt(s, 'Safety recommendations', { x: 5.4, y: 1.25, w: 3.9, h: 0.35, fontSize: 15, bold: true, color: C.accent3 });
const kSafe = [
  'Try it first in a test AWS account',
  'Give Kiro read-only permissions. apply to production only after human approval (or from CI)',
  'Set a spending-limit alert with AWS Budgets',
  'Kiro\'s isolated cloud environment has no outbound restrictions by default. Don\'t put powerful keys there',
];
txt(s, kSafe.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < kSafe.length - 1 } })), { x: 5.4, y: 1.7, w: 3.95, h: 3.0, fontSize: 11.5, paraSpaceAfter: 8 });
s.addNotes('You need five things to change AWS from Kiro: Kiro itself and an account to sign in, the AWS CLI with valid credentials on that PC, build tools such as CDK or Terraform, settings such as the AWS MCP Server, and only the IAM permissions the resources you build require. Temporary IAM Identity Center credentials are recommended. For safety, we recommend four things: try it first in a test account, give Kiro read-only permissions and apply to production only after human approval, set a spending-limit alert with AWS Budgets, and don\'t put powerful keys in Kiro\'s isolated cloud environment.');

// 11f2. VPC・Direct Connect・ALB・NLB を Kiro で作るなら
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Building VPC, DX, ALB and NLB with Kiro', { placeholder: 'title' });
const PH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 10 };
const pc = (t, color) => ({ text: t, options: color ? { color } : {} });
s.addTable([
  [{ text: 'Component', options: PH }, { text: 'What Kiro can take on', options: PH }, { text: 'What people do and decide', options: PH }, { text: 'Watch out for', options: PH }],
  [kn('VPC'), pc('Codifying CIDR, subnets (multiple AZs), route tables, NAT, VPC endpoints and flow logs'), pc('CIDR design (no overlap with on-prem or other VPCs), number of AZs, number of NATs (cost)'), pc('Changing CIDR or subnets later means rebuilding. The initial design matters most', THEME.colors.accent2)],
  [kn('Direct Connect'), pc('Codifying the DX gateway, VGW / TGW associations, VIFs (dedicated), route propagation'), pc('Ordering the circuit, LOA, on-site cabling, dealing with the carrier. BGP ASN, VLAN, auth key. BGP config on the on-prem router'), pc('Physical work and contracts can\'t be codified. A wrong route stops production traffic', THEME.colors.accent3)],
  [kn('ALB'), pc('Listeners, rules, target groups, health checks, SG and WAF associations'), pc('Certificates (ACM DNS validation), exposure scope, rule priority design'), pc('DNS validation needs work on the DNS side. Wrong rule order sends traffic to the wrong server', THEME.colors.accent2)],
  [kn('NLB'), pc('Codifying listeners, target groups, fixed IPs per AZ (EIP), cross-zone and TLS'), pc('Whether fixed IPs are needed, whether to keep the source IP (depends on target type), health check method'), pc('Changing subnets or EIPs tends to mean rebuilding. Source IP handling changes the server-side SG', THEME.colors.accent2)],
], { x: 0.4, y: 1.0, w: 9.2, colW: [1.35, 2.75, 2.75, 2.35], fontSize: 8.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: [0.32, 0.72, 0.72, 0.72, 0.72], valign: 'middle', objectName: 'aws parts table' });
txt(s, 'Kiro writes code. Physical work, contracts, design decisions and approving production rollout are for people', { x: 0.4, y: 4.88, w: 9.2, h: 0.3, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('We sorted the four, VPC, Direct Connect, ALB and NLB, by component. For VPC, Kiro can take on codifying CIDR, subnets, route tables and so on, but people decide the CIDR design. Changing it later means rebuilding, so the initial design matters most. Direct Connect is different in nature: ordering the circuit, cabling, dealing with the carrier and the BGP config on the on-prem router can\'t be codified. A wrong route stops production traffic. For ALB, watch certificate DNS validation and rule order; for NLB, fixed IPs and source IP handling.');

// 11f3. 4 つを進めるときの決まりごと・ラボで先に試せること
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('House rules for doing these four with Kiro', { placeholder: 'title' });
card(s, 0.5, 1.1, 5.1, 3.85, 'aws rules card');
card(s, 5.8, 1.1, 3.7, 3.85, 'aws lab card');
const awsRules = [
  ['Stop when a rebuild (replace) appears', 'If plan shows forces replacement, don\'t proceed until a person decides. Write it in Steering or detect it with Hooks (common with VPC, subnets, NLB)'],
  ['Double-check Direct Connect routes', 'Have design list advertised routes, received routes and priorities in a table, and compare with the on-prem config'],
  ['Roll out to production from CI/CD in a set change window', 'VPC route and DX changes affect everything. Don\'t apply directly from Kiro'],
  ['Manage values in tables', 'The parameter sheet is the source of truth for CIDR, ASN, VLAN and EIP; code derives from it. Check with describe after rollout'],
];
awsRules.forEach(([h, b], i) => {
  const y = 1.22 + i * 0.92;
  hex(s, 0.65, y + 0.02, 0.4, C.accent3, String(i + 1), 'aws rule hex ' + (i + 1));
  txt(s, h, { x: 1.15, y: y - 0.02, w: 4.35, h: 0.3, fontSize: 11.5, bold: true, color: C.background1 });
  txt(s, b, { x: 1.15, y: y + 0.28, w: 4.35, h: 0.6, fontSize: 9.5 });
});
txt(s, 'What this lab can try first', { x: 6.0, y: 1.22, w: 3.35, h: 0.32, fontSize: 12.5, bold: true, color: C.accent5 });
const awsLab = [
  ['ALB', 'Load balancing, health checks and auto-generated design docs on the mock device'],
  ['NLB', 'No dedicated mock. The BIG-IP mock device behaves similarly for L4 load balancing'],
  ['DX BGP', 'Cisco and Catalyst speak real BGP (TCP 179). Try on-prem advertisements, filters and AS paths in advance'],
  ['VPC', 'No mock. Check CIDR overlap and routing tables with small tools'],
];
awsLab.forEach(([h, b], i) => {
  const y = 1.62 + i * 0.82;
  txt(s, h, { x: 6.0, y, w: 3.35, h: 0.28, fontSize: 11, bold: true, color: C.background1 });
  txt(s, b, { x: 6.0, y: y + 0.27, w: 3.35, h: 0.52, fontSize: 9.5 });
});
s.addNotes('When doing these four with Kiro, set four house rules. Stop when plan shows a rebuild, until a person decides. For Direct Connect, have advertised routes, received routes and priorities written in a table and compare them with the on-prem side. Roll out to production from CI/CD in a set change window, and don\'t apply directly from Kiro. Treat the parameter sheet as the source of truth for values such as CIDR, ASN, VLAN and EIP, and check with describe after rollout. In this lab, the ALB can be tried on the mock device up to auto-generated design docs, and the on-prem BGP side of Direct Connect can be tried in advance with Cisco and Catalyst, which speak real BGP.');

// DX → DXGW → VPC は 1 回の作業でできる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Does DX → DXGW → VPC connect in one go?', { placeholder: 'title' });
txt(s, 'The AWS-side settings fit in one apply. But the whole thing has 3 tiers, and without a circuit it won\'t finish in a day', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
const dxStages = [
  ['1. Physical circuit', C.accent3, 'People, carrier', ['Order a circuit (dedicated) or a partner connection (hosted)', 'Get the LOA-CFA and request on-site cabling (cross connect)', 'Can\'t be codified'], 'Days to weeks (depends on the carrier and on-site work)'],
  ['2. AWS-side logic', C.accent1, 'Kiro writes IaC', ['DXGW, VIF (private / transit)', 'Attach a VGW to the VPC (or TGW)', 'Association with DXGW, route propagation'], 'One apply. Minutes to tens of minutes'],
  ['3. On-prem BGP', C.accent2, 'People', ['VLAN, IP, ASN, auth key on the router', 'Peer or AWS first, either order. The VIF gives a sample config, so AWS → peer is easier', 'BGP comes up and the VIF becomes available'], 'Within the change window (same day)'],
];
dxStages.forEach(([h, col, who, items, time], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.42, 2.9, 2.85, 'dx stage card ' + (i + 1));
  txt(s, h, { x: x + 0.15, y: 1.5, w: 2.6, h: 0.32, fontSize: 13, bold: true, color: col });
  txt(s, who, { x: x + 0.15, y: 1.82, w: 2.6, h: 0.25, fontSize: 9.5, color: C.accent6 });
  txt(s, items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1 } })), { x: x + 0.15, y: 2.12, w: 2.65, h: 1.45, fontSize: 9.5, paraSpaceAfter: 4 });
  txt(s, time, { x: x + 0.15, y: 3.65, w: 2.65, h: 0.5, fontSize: 10, bold: true, color: col });
});
card(s, 0.5, 4.38, 9.0, 0.62, 'dx oneday card');
txt(s, [
  { text: 'Order: ', options: { bold: true, color: C.accent5 } },
  { text: 'No need to wait for the circuit: DXGW, VGW and associations can be built ahead, in parallel with tier 1. A VIF is built on top of the circuit (connection) and works once physical and BGP are connected. If the circuit is ready, the rest is the same day. For hosted VIFs, the partner creates them and you accept' },
], { x: 0.7, y: 4.43, w: 8.6, h: 0.55, fontSize: 9.5, valign: 'middle' });
txt(s, 'Durations are rough. Check the physical circuit\'s lead time first and plan for it', { x: 0.5, y: 5.02, w: 9, h: 0.22, fontSize: 9.5, italic: true, color: C.accent2 });
s.addNotes('The question is whether connecting from Direct Connect through a Direct Connect gateway to a VPC can be done in one go. The AWS-side settings fit in one Terraform apply, but the whole thing splits into 3 tiers. Tier 1 is the physical circuit: ordering it, receiving the LOA-CFA and requesting on-site cabling. It can\'t be codified and takes days to weeks depending on the carrier and on-site work. Tier 2 is the AWS-side logical configuration: the Direct Connect gateway, the virtual interface, the virtual private gateway attached to the VPC, the association, and route propagation. Kiro can write this as IaC and put it in with one apply, taking minutes to tens of minutes. Tier 3 is the BGP configuration on the on-prem router; once BGP comes up, the virtual interface becomes usable. You can configure either the peer router or AWS first. Creating the virtual interface lets you download a sample router config, so doing AWS first and the peer afterwards is easier. You don\'t need to connect the physical circuit before creating the Direct Connect gateway. The Direct Connect gateway, the virtual private gateway and their association can be built ahead, in parallel with arranging the circuit. A virtual interface is built on top of the circuit, that is, the connection, and only becomes usable once the physical circuit and BGP are connected. If the circuit is already there, the rest can be done the same day. With a hosted connection, the partner creates the virtual interface and you only accept it. Durations are rough, so check the physical circuit\'s lead time first and plan for it.');

// DXGW に VPC をつなぐには
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Can a VPC connect to a DXGW?', { placeholder: 'title' });
txt(s, 'Yes. But not the VPC directly: you associate a VPC-side "gateway" with the DXGW. There are 3 kinds', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'Gateway', options: KH }, { text: 'DX-side VIF', options: KH }, { text: 'When it fits', options: KH }, { text: 'Default limit', options: KH }],
  [kn('VGW (virtual private gateway)'), { text: 'private VIF' }, { text: 'Few VPCs. Attach a VGW to each VPC. VPCs in other regions or accounts are fine' }, { text: '20 VGWs per DXGW (can\'t be raised)' }],
  [kn('TGW (Transit Gateway)'), { text: 'transit VIF' }, { text: 'Many VPCs, or VPC-to-VPC traffic too. Gather VPCs on a TGW' }, { text: '6 TGWs per DXGW' }],
  [kn('Cloud WAN core network'), { text: '—' }, { text: 'Multiple regions tied together with Cloud WAN' }, { text: 'Check before you use it' }],
], { x: 0.5, y: 1.4, w: 9.0, colW: [2.4, 1.3, 3.3, 2.0], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: [0.32, 0.66, 0.6, 0.5], valign: 'middle', objectName: 'dxgw attach table' });
card(s, 0.5, 3.65, 9.0, 1.3, 'dxgw note card');
const dxgwNotes = [
  'VPCs don\'t talk to each other through the DXGW (with VGW associations). Use TGW or peering for VPC-to-VPC',
  'One VGW or one private VIF can attach to only one DXGW',
  'With TGW associations, specify the prefixes advertised to on-prem (allowed prefixes). Use different ASNs for TGW and DXGW',
];
txt(s, dxgwNotes.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < dxgwNotes.length - 1 } })), { x: 0.7, y: 3.75, w: 8.6, h: 1.15, fontSize: 10, paraSpaceAfter: 4 });
txt(s, 'All of these are AWS-side logical settings, so Kiro can write the IaC (tier 2 on the previous page)', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('The question is whether a VPC can connect to a Direct Connect gateway. It can, but not by attaching the VPC directly: you associate a VPC-side gateway with the Direct Connect gateway. There are three kinds. The first is the virtual private gateway, paired with a private virtual interface. You attach one per VPC, and VPCs in other regions or other accounts can connect too. A Direct Connect gateway takes up to 20, and that limit can\'t be raised. The second is the Transit Gateway, paired with a transit virtual interface. It fits when there are many VPCs or when VPCs also need to talk to each other, and a Direct Connect gateway takes up to 6. The third is a Cloud WAN core network. Points to watch: with virtual private gateway associations, VPCs don\'t talk to each other through the Direct Connect gateway. One virtual private gateway and one private virtual interface can attach to only one Direct Connect gateway. With a Transit Gateway, specify the prefixes advertised to on-prem and use separate ASNs. All of these are AWS-side logical settings, so Kiro can write the IaC.');

// 対向がキャリアのサービスなら
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('If the peer is a carrier service, do you need a site there?', { placeholder: 'title' });
txt(s, 'You don\'t need your own equipment or site at the DX location. Your site just needs to be connected to the carrier\'s network (e.g. a private network\'s AWS connection option)', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: '', options: KH }, { text: 'Your own dedicated connection', options: KH }, { text: 'Carrier service (L3)', options: KH }, { text: 'Carrier service (L2)', options: KH }],
  [kn('Equipment at the DX location'), { text: 'Your own router, rack and on-site cabling' }, { text: 'Not needed (the carrier\'s equipment)' }, { text: 'Not needed (the carrier\'s equipment)' }],
  [kn('BGP with AWS'), { text: 'Your own router' }, { text: 'The carrier peers. You agree routes with the carrier' }, { text: 'Peers from your site\'s router' }],
  [kn('What you accept on the AWS side'), { text: 'Connection + VIFs you create' }, { text: 'Accept the hosted VIF or connection → attach to DXGW', options: { colspan: 2 } }],
  [kn('Your work'), { text: 'All of tiers 1-3' }, { text: 'Contract, accept, DXGW and VPC side', options: {} }, { text: 'Contract, accept, DXGW and VPC side, site BGP' }],
], { x: 0.5, y: 1.6, w: 9.0, colW: [1.9, 2.1, 2.5, 2.5], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: [0.32, 0.5, 0.58, 0.5, 0.5], valign: 'middle', objectName: 'carrier table' });
card(s, 0.5, 4.15, 9.0, 0.82, 'carrier note card');
txt(s, [
  { text: 'Check: ', options: { bold: true, color: C.accent5 } },
  { text: 'how much the carrier handles (BGP, redundancy, bandwidth), ASN and advertised routes, a second line for redundancy. E.g. NTT Com\'s FIC offers "Port to AWS" and "FIC-Router to AWS" (private / public / transit VIF). Fujitsu offers "Cloud Connect for AWS Direct Connect". Check each provider\'s documents before signing' },
], { x: 0.7, y: 4.2, w: 8.6, h: 0.72, fontSize: 9.5, valign: 'middle' });
txt(s, 'Kiro (IaC) can take on accepting, DXGW and the VPC side. Contracts and route agreements with the carrier are for people', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('The question is whether you need a site when the peer is a carrier service. You don\'t need your own equipment or site at the Direct Connect location. With a service like a carrier private network\'s AWS connection option, the carrier\'s equipment sits at the location, and it\'s enough for your site to be connected to the carrier\'s network. Services come in two broad types. With the L3 type, the carrier runs BGP with AWS and you agree routes with the carrier. With the L2 type, you run BGP with AWS from your own site\'s router. In both cases, on the AWS side you accept the hosted virtual interface or connection the carrier created and attach it to the Direct Connect gateway. Things to check are how much the carrier handles, the ASN and advertised routes, and whether the second redundant line goes to a different location or a different carrier. For example, NTT Communications\' Flexible InterConnect can connect from a port to AWS or from a FIC-Router to AWS, and supports private, public and transit virtual interfaces. Fujitsu has a service called Cloud Connect for AWS Direct Connect. What each service includes differs by carrier, so check their documents before signing. Kiro can take on accepting, the Direct Connect gateway and the VPC-side settings, while people handle the carrier contract and route agreements.');

// VPC 内の ALB・NLB と ACM も含めると
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Building on AWS' });
s.addText('Including the ALB and NLB in the VPC, and ACM', { placeholder: 'title' });
txt(s, 'That understanding is right. An HTTPS ALB needs an ACM certificate (same region). The wait is DNS validation', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
const albSteps = [
  ['VPC foundation', 'Public subnets (2+ AZs, route to IGW), private subnets, SGs', 'Kiro (IaC)'],
  ['ACM certificate', 'Request the domain name (and SANs) → DNS validation CNAME → wait for Issued', 'If DNS is Route 53, in the same apply. With external DNS, a person registers the CNAME'],
  ['ALB (internet-facing)', 'Place in public subnets. Certificate on the 443 listener, 80 redirects to 443. Target groups, health checks', 'Kiro (IaC). Whether to expose it is for people'],
  ['NLB (inside the VPC)', 'No certificate needed if passing TCP through. ACM needed for TLS. From DX, routes and SGs for on-prem → NLB', 'Kiro (IaC). People decide source IP handling'],
  ['Point the name', 'Route 53 ALIAS (CNAME for external DNS) to the ALB. Open with https and check the certificate', 'External DNS by people. Checks by people'],
];
albSteps.forEach(([h, b, who], i) => {
  const y = 1.35 + i * 0.67;
  hex(s, 0.5, y + 0.03, 0.4, i === 1 ? C.accent2 : C.accent1, String(i + 1), 'alb step hex ' + (i + 1));
  txt(s, h, { x: 1.0, y, w: 2.2, h: 0.3, fontSize: 11.5, bold: true, color: C.background1 });
  txt(s, b, { x: 1.0, y: y + 0.27, w: 5.1, h: 0.38, fontSize: 8.5 });
  txt(s, who, { x: 6.2, y: y + 0.04, w: 3.3, h: 0.58, fontSize: 9.5, color: C.accent2 });
});
card(s, 0.5, 4.72, 9.0, 0.45, 'alb oneday card');
txt(s, [
  { text: 'Done in a day?: ', options: { bold: true, color: C.accent5 } },
  { text: 'If DNS is Route 53, it tends to fit in the same day as DX tiers 2 and 3. If another department owns external DNS, waiting for the CNAME can push it to the next day' },
], { x: 0.7, y: 4.75, w: 8.6, h: 0.4, fontSize: 9.5, valign: 'middle' });
s.addNotes('This is the case where you also build an ALB and an NLB inside the VPC, and the ALB takes traffic from the internet using an ACM certificate. An internet-facing ALB that serves HTTPS needs an ACM certificate, created in the same region as the ALB. There are five steps. First, the VPC foundation: create public subnets for the ALB in two or more AZs and add a route to the internet gateway. Second, the ACM certificate: request the domain name, place the DNS validation CNAME, and wait for it to be issued. If DNS is Route 53, the CNAME can be created and waited on within the same apply, but with external DNS a person registers the CNAME. This is where waiting is most likely. Third, the internet-facing ALB: attach the certificate to the 443 listener and redirect 80 to 443. Fourth, the NLB inside the VPC: no certificate is needed if it passes TCP through, but ACM is needed to terminate TLS. From Direct Connect, check the route and SGs from on-prem to the NLB. Fifth, point the name at the ALB with a Route 53 ALIAS or similar, open it with https and check the certificate. If DNS is Route 53, this tends to fit in the same day as Direct Connect tiers 2 and 3. If another department owns external DNS, waiting for the CNAME registration can push it to the next day.');

pres.addSection({ title: 'Requirements and design documents' });
// 11f4. 要件定義書も Kiro で作れる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Can Kiro write requirements documents too?', { placeholder: 'title' });
txt(s, 'As a draft, yes. Kiro\'s requirements.md covers "one feature\'s requirements". Japanese requirements documents are broader, so fill in the missing chapters', { x: 0.5, y: 0.98, w: 9, h: 0.45, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'Requirements chapter', options: KH }, { text: 'In Kiro\'s requirements.md', options: KH }, { text: 'How to fill the gap', options: KH }],
  [kn('Functional requirements'), { text: 'Strong (user stories + EARS acceptance criteria)' }, { text: 'Usable as is. People align the granularity' }],
  [kn('Business requirements, background, scope'), { text: 'Only what was in the request' }, { text: 'Set up headings via a chapter outline in Steering; people fill them in' }],
  [kn('Non-functional requirements'), { text: 'Thin unless asked' }, { text: 'Put IPA\'s non-functional requirements grade in Steering and have it ask item by item' }],
  [kn('Migration, operations, constraints, assumptions'), { text: 'Almost never produced' }, { text: 'Provide them as template chapters' }],
], { x: 0.5, y: 1.48, w: 9.0, colW: [2.3, 3.2, 3.5], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'req table' });
card(s, 0.5, 3.92, 9.0, 0.98, 'req nw card');
txt(s, 'Easily missed requirements for VPC, DX, ALB and NLB', { x: 0.7, y: 3.98, w: 8.6, h: 0.3, fontSize: 12, bold: true, color: C.accent5 });
txt(s, 'Sites to connect and bandwidth, redundancy (two DX circuits, or VPN as backup?), acceptable downtime (SLA), overlap with existing IP ranges, exposure scope and certificates, log retention, cost ceiling', { x: 0.7, y: 4.28, w: 8.6, h: 0.6, fontSize: 10.5 });
txt(s, 'AI\'s role is to reduce what gets missed. The decisions belong to people who know the business and the budget', { x: 0.5, y: 4.95, w: 9, h: 0.28, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('Kiro can write a draft requirements document too. But Kiro\'s requirements.md is user stories and acceptance criteria for a single feature, much narrower than a Japanese requirements document. It is strong on functional requirements but produces almost nothing for business requirements, background, non-functional requirements, migration and operations, or constraints and assumptions. Put your company\'s chapter outline in Steering, give it IPA\'s non-functional requirements grade as an item table, and have it ask item by item to reduce gaps. For this VPC, Direct Connect, ALB and NLB case, easily missed items are sites and bandwidth, redundancy, acceptable downtime, overlap with existing IP ranges, exposure scope and certificates, log retention, and the cost ceiling. AI\'s role is to reduce what gets missed, and the decisions belong to people who know the business and the budget.');

// 11g. 設計書も Kiro で作れる?(Specs と日本の設計書)
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Can Kiro write basic and detailed design documents?', { placeholder: 'title' });
txt(s, 'Yes. But what comes out is a "design memo for development", not the exact format of a Japanese SIer\'s design document. Have it draft, and people shape the format and content', { x: 0.5, y: 0.98, w: 9, h: 0.45, fontSize: 11.5, color: C.accent1 });
const specs = [
  ['requirements.md', 'User stories and acceptance criteria (a fixed format called EARS)'],
  ['design.md', 'Architecture, components, data shapes, error handling, test approach'],
  ['tasks.md', 'Implementation steps split into tasks with checkboxes'],
];
txt(s, 'What Kiro produces by default (Specs)', { x: 0.5, y: 1.45, w: 9, h: 0.3, fontSize: 12.5, bold: true, color: C.background1 });
specs.forEach(([h, b], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.8, 2.9, 0.95, 'spec card ' + (i + 1));
  txt(s, h, { x: x + 0.15, y: 1.86, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: C.accent2 });
  txt(s, b, { x: x + 0.15, y: 2.16, w: 2.6, h: 0.55, fontSize: 9.5 });
});
s.addTable([
  [{ text: 'Japanese design document', options: KH }, { text: 'Closest in Kiro', options: KH }, { text: 'What\'s missing', options: KH }],
  [kn('Requirements document'), { text: 'requirements.md' }, { text: 'Non-functional requirements (performance, availability, operations) are thin unless asked' }],
  [kn('Basic design document'), { text: 'Architecture and approach in design.md' }, { text: 'Cover page, revision history, company chapter outline' }],
  [kn('Detailed design document, parameter sheet'), { text: 'Part of design.md' }, { text: 'Per-item value tables (subnets, SG rules, ALB settings, etc.)' }],
], { x: 0.5, y: 2.9, w: 9.0, colW: [2.4, 2.4, 4.2], fontSize: 10.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'kiro doc table' });
s.addNotes('Kiro can write basic and detailed design documents too. But what Kiro produces is a design memo for development, not the exact format of the design documents commonly used by Japanese SIers. By default Kiro produces three Markdown files: requirements.md, with user stories and acceptance criteria in a fixed format called EARS; design.md, with architecture, components, data shapes, error handling and test approach; and tasks.md, with implementation steps split into tasks with checkboxes. Compared with Japanese design documents, requirements.md is close to a requirements document, the architecture and approach in design.md are close to a basic design document, and detailed design documents and parameter sheets correspond to part of design.md. What\'s missing is non-functional requirements, the cover page, revision history and company chapter outline, and per-item value tables.');

// 11h. 設計書を会社の形に寄せる
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Bringing design documents into your company\'s format', { placeholder: 'title' });
const docHow = [
  ['Put a template in Steering', 'Write your company\'s design document outline and style in Steering (Markdown), and every draft comes out in that format'],
  ['Derive values from "what actually exists"', 'Don\'t let AI invent values. Generate them mechanically from IaC code and describe output (aws elbv2 describe-load-balancers, etc.). Prevents mismatches between documents and reality'],
  ['Deliver as Excel or Word', 'Kiro writes Markdown. Convert to Word with pandoc or similar, and to an Excel parameter sheet with a small Python conversion script'],
];
docHow.forEach(([h, b], i) => {
  const y = 1.1 + i * 1.02;
  hex(s, 0.55, y + 0.05, 0.5, C.accent5, String(i + 1), 'dochow hex ' + (i + 1));
  txt(s, h, { x: 1.2, y, w: 4.6, h: 0.32, fontSize: 13, bold: true, color: C.background1 });
  txt(s, b, { x: 1.2, y: y + 0.33, w: 4.7, h: 0.66, fontSize: 10 });
});
card(s, 6.05, 1.1, 3.45, 2.9, 'doc warn card');
txt(s, 'Points to watch', { x: 6.25, y: 1.22, w: 3.1, h: 0.32, fontSize: 13, bold: true, color: C.accent3 });
const docWarn = [
  { h: 'Human review is required', b: 'Design documents are for agreement and approval. AI drafts mix in plausible mistakes such as nonexistent settings or outdated specs. Review can\'t be skipped' },
  { h: 'Don\'t have it write secrets', b: 'Check company rules on whether account IDs, IP designs, keys and other confidential data may be passed to an external AI as is' },
];
docWarn.forEach((w, i) => {
  const y = 1.62 + i * 1.18;
  txt(s, w.h, { x: 6.25, y, w: 3.1, h: 0.3, fontSize: 11.5, bold: true, color: C.background1 });
  txt(s, w.b, { x: 6.25, y: y + 0.3, w: 3.1, h: 0.85, fontSize: 9.5 });
});
txt(s, 'Tried in this lab too (next slide): basic design doc and parameter sheet generated from the mock ALB\'s describe output', { x: 0.5, y: 4.2, w: 9, h: 0.4, fontSize: 11 });
txt(s, 'AI speeds up drafting and transcription. People and "what actually exists" decide whether the content is correct', { x: 0.5, y: 4.7, w: 9, h: 0.35, fontSize: 12, italic: true, color: C.accent2 });
s.addNotes('There are three ways to bring Kiro\'s design memo into your company\'s format. First, write your company\'s design document outline and style in Steering, and every draft comes out in that format. Next, don\'t let AI invent the parameter sheet\'s values; generate them mechanically from IaC code or describe commands such as aws elbv2 describe-load-balancers. That prevents mismatches between the documents and reality. Finally, Kiro writes Markdown, so make Word with pandoc or similar and the Excel parameter sheet with a small conversion script. Two points to watch: design documents are for agreement and approval, so a person needs to review the plausible mistakes that creep into AI drafts. And check your company\'s rules on whether confidential data such as account IDs, IP designs and keys may be passed to an external AI.');

// 11i. このラボで試した: 現物から設計書を起こす
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Tried in the lab: design docs from what exists', { placeholder: 'title' });
s.addImage({ path: 'docs/images/design-docs-parameter-sheet.png', x: 0.5, y: 1.05, w: 5.6, h: 2.45, altText: 'A parameter sheet (Excel) generated automatically from describe output. Tables of target groups, targets and rules', objectName: 'param sheet image' });
txt(s, 'The resulting parameter sheet (Excel). Every value comes from describe output', { x: 0.5, y: 3.55, w: 5.6, h: 0.3, fontSize: 9.5, color: C.accent6 });
const tried = [
  ['Build', 'Build an ALB with aws-cli syntax (web-tg, api-tg, a /api/* rule)'],
  ['Verify', 'With real HTTP, /index.html alternates between web1 and web2, /api/* goes to api1'],
  ['Generate', 'Read describe output and automatically produce the basic design doc (Markdown) and parameter sheet (Excel)'],
];
tried.forEach(([h, b], i) => {
  const y = 1.1 + i * 0.85;
  hex(s, 6.35, y, 0.45, C.accent1, String(i + 1), 'tried hex ' + (i + 1));
  txt(s, h, { x: 6.9, y: y - 0.03, w: 2.6, h: 0.3, fontSize: 12.5, bold: true, color: C.background1 });
  txt(s, b, { x: 6.9, y: y + 0.27, w: 2.6, h: 0.55, fontSize: 9.5 });
});
card(s, 0.5, 3.95, 9.0, 0.95, 'tried note card');
txt(s, [
  { text: 'Basic design doc: ', options: { bold: true, color: C.accent5 } },
  { text: 'the diagram, load balancing, rules and health check approach are built from values; purpose and scope, non-functional requirements and open questions are left as "for people to write".', options: { breakLine: true } },
  { text: 'Tool: ', options: { bold: true, color: C.accent5 } },
  { text: 'tools/design_docs/alb_design_docs.py. Only calls describe (read-only). --lab for the lab, --aws for real AWS (not yet verified)' },
], { x: 0.7, y: 4.03, w: 8.6, h: 0.82, fontSize: 10.5 });
s.addNotes('We actually did the previous slide\'s "derive values from what actually exists" in this lab. We built an ALB with aws-cli syntax, with two target groups for web and API and a rule that sends /api/ to the API side. After confirming with real HTTP that /index.html alternates between web1 and web2 and /api/ goes to api1, we read the describe output and automatically produced the basic design document and the parameter sheet. Every value is transcribed from describe, so the documents and the real thing don\'t diverge. In the basic design document, the diagram and approach are built from the values, while purpose and non-functional requirements are left as sections for people to write. The same tool is built so it can also point at real AWS, but that hasn\'t been tried yet.');

// サンプル: AWS ネットワーク設計書
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Sample: basic design document for an AWS network', { placeholder: 'title' });
txt(s, 'A sample covering 6 services. Made by Claude in this lab; Kiro\'s output may differ in format', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 10.5, color: C.accent1 });
s.addImage({ path: 'docs/design-samples/aws-network/diagram.png', x: 0.5, y: 1.38, w: 9.0, h: 3.19, altText: 'AWS network diagram. From IGW and VGW through a per-AZ Firewall to public and app. DX primary and secondary, WAF associated with the ALB', objectName: 'aws network diagram' });
const nwParts = [
  ['Basic design document', 'Purpose, assumptions, diagram, traffic flows, design of 6 services, availability, monitoring, 13 test items, open issues'],
  ['Parameter sheet', 'Excel, 11 sheets (VPC, subnets, routes, SG, DX, ALB, NAT, WAF, NFW, tests)'],
];
nwParts.forEach(([h, b], i) => {
  const x = 0.5 + i * 4.55;
  card(s, x, 4.62, 4.45, 0.55, 'nw part card ' + (i + 1));
  txt(s, [{ text: h + ': ', options: { bold: true, color: C.accent5 } }, { text: b }], { x: x + 0.12, y: 4.66, w: 4.2, h: 0.48, fontSize: 9, valign: 'middle' });
});
s.addNotes('This is a sample basic design document and parameter sheet for an AWS network. It covers VPC, Direct Connect, ALB, NAT gateway, WAF and Network Firewall. Claude made it in this lab, so its format and items may differ from the design documents Kiro actually produces. Company names and IP addresses are all fictional. The architecture places public, firewall, app and db subnets in two AZs in the Tokyo region, and inspects traffic to and from both the internet and on-prem with Network Firewall. Direct Connect has one line at each of two locations, and WAF is associated with the ALB. The basic design document runs from purpose to tests and open issues, and the parameter sheet has 11 Excel sheets.');

s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Requirements and design documents' });
s.addText('Catch contradictions in design documents by calculation', { placeholder: 'title' });
txt(s, 'Kept the values in one place, produced the design doc and parameter sheet, and mechanically checked 12 items such as route symmetry', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11, color: C.accent1 });
card(s, 0.5, 1.4, 4.2, 3.5, 'nw check card');
txt(s, 'What to check (12 items)', { x: 0.65, y: 1.48, w: 3.9, h: 0.3, fontSize: 12, bold: true, color: C.accent5 });
const nwChecks = [
  'Subnets inside the VPC, no overlap, no overlap with on-prem',
  'Route targets are defined, using the Firewall and NAT in the same AZ',
  'Outbound traffic always goes through the Firewall',
  'Outbound and return paths go through the same Firewall (if they differ, traffic breaks)',
  'SG references, WAF WCU, DX\'s 2 locations and communities',
];
txt(s, nwChecks.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < nwChecks.length - 1 } })), { x: 0.65, y: 1.85, w: 3.95, h: 3.0, fontSize: 10, paraSpaceAfter: 6 });
card(s, 4.9, 1.4, 4.6, 3.5, 'nw found card');
txt(s, 'Gap found (first version)', { x: 5.05, y: 1.48, w: 4.3, h: 0.3, fontSize: 12, bold: true, color: C.accent3 });
s.addTable([
  [{ text: 'Traffic', options: KH }, { text: 'Outbound', options: KH }, { text: 'Return', options: KH }],
  [{ text: 'public → on-prem' }, { text: 'Firewall 1a → VGW' }, { text: 'VGW → direct (skips the Firewall)', options: { color: C.accent3, bold: true } }],
], { x: 5.05, y: 1.88, w: 4.3, colW: [1.25, 1.35, 1.7], fontSize: 9, color: C.background2, fill: { color: C.text1 }, border: { type: 'solid', pt: 1, color: C.text2 }, rowH: 0.42, valign: 'middle', objectName: 'nw found table' });
const nwFix = [
  'Cause: the VGW-side route table had no row for the public subnet',
  'Fix: add the row so the return also goes to the Firewall in the same AZ',
  'One more: the parameter sheet lacked the Firewall policy settings (found by a test)',
];
txt(s, nwFix.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < nwFix.length - 1 } })), { x: 5.05, y: 3.0, w: 4.35, h: 1.85, fontSize: 10, paraSpaceAfter: 6 });
txt(s, 'Same idea with Kiro: values in one place, contradictions caught by calculation. Values are fictional, not deployed to AWS', { x: 0.5, y: 4.97, w: 9, h: 0.28, fontSize: 9.5, color: C.accent6 });
s.addNotes('In this sample we kept the values in one place, produced both the design document and the parameter sheet from them, and checked for contradictions by calculation. We check 12 items, such as subnet overlap, whether the Firewall and NAT in the same AZ are used, whether outbound traffic always goes through the Firewall, and whether outbound and return paths go through the same Firewall. The first version actually had a gap. Traffic from the public subnet to on-prem went through the Firewall outbound, but the VGW-side route table had no row for public, so the return skipped the Firewall and came back directly. If outbound and return paths differ, stateful inspection breaks the traffic. We fixed it by adding the row. We also found, with a test, that the parameter sheet lacked the Firewall policy settings. The same idea works for design documents made with Kiro: keep values in one place, and catch contradictions by calculation rather than by eye. The values are fictional and nothing was deployed to real AWS.');

// 操作手順
pres.addSection({ title: 'Usage and operations' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Operating steps: from Kiro to a built AWS environment', { placeholder: 'title' });
const steps = [
  ['People', 'Prepare', 'Install Kiro and sign in. Open the Git repository'],
  ['People', 'Steering', 'Have it create product.md, tech.md and structure.md; add company rules and the stop-on-rebuild rule'],
  ['People', 'AWS setup', 'Install MCP and Powers, and prepare a read-only AWS profile (SSO)'],
  ['Kiro', 'Create the spec', 'From the request: requirements → design → tasks. A person reads and approves each stage'],
  ['Kiro', 'Run the tasks', 'In Supervised mode. A person checks each file change'],
  ['Kiro', 'Up to plan', 'fmt, validate, plan. Stop if a rebuild (replace) appears'],
  ['People', 'Roll out', 'PR → CI checks → human approval → apply from CI/CD'],
  ['Kiro', 'Verify', 'Check with describe, regenerate the design doc and parameter sheet'],
];
steps.forEach(([who, h, b], i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const x = 0.5 + col * 4.6, y = 1.05 + row * 0.98;
  const c = who === 'People' ? C.accent2 : C.accent1;
  hex(s, x, y + 0.02, 0.45, c, String(i + 1), 'step hex ' + (i + 1));
  txt(s, `${h} (${who})`, { x: x + 0.55, y: y - 0.02, w: 3.85, h: 0.3, fontSize: 12, bold: true, color: C.background1 });
  txt(s, b, { x: x + 0.55, y: y + 0.28, w: 3.85, h: 0.62, fontSize: 9.5 });
});
txt(s, 'Kiro defaults to Autopilot (hands-off). For important code or while getting used to it, use Supervised (review as it goes)', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 9.5, color: C.accent6 });
s.addNotes('These are the operating steps for building AWS with Kiro. First install Kiro, sign in and open the Git repository. Next have it create product.md, tech.md and structure.md as Steering, and add your company\'s rules and a rule to stop when a rebuild appears. Install MCP and Powers, and prepare a read-only AWS profile. From here, ask Kiro to create the Spec, and a person reads and approves each stage: requirements, design and tasks. Run tasks in Supervised mode so each file change is reviewed. Kiro only goes as far as plan, and stops if a rebuild appears. Rollout goes through a PR and CI, and after human approval it\'s applied from CI/CD. Finally, check with describe and regenerate the design document and parameter sheet. Kiro defaults to Autopilot, so switching to Supervised is recommended while you\'re getting used to it.');

// Kiro で作ったら変更も Kiro?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('If Kiro built it, must changes go through Kiro too?', { placeholder: 'title' });
txt(s, 'No. Kiro produces ordinary IaC code and Markdown in Git. People or other tools can change it. Infrastructure keeps running even if you stop using Kiro', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
card(s, 0.5, 1.6, 4.35, 3.3, 'change must card');
card(s, 5.15, 1.6, 4.35, 3.3, 'change kiro card');
txt(s, 'Rules whichever tool makes the change', { x: 0.75, y: 1.72, w: 3.9, h: 0.32, fontSize: 13, bold: true, color: C.accent3 });
const chMust = [
  'Always change through IaC. Don\'t change directly in the console (code and reality drift apart)',
  'Find drift regularly: terraform plan / CloudFormation drift detection',
  'If changed outside Kiro, update the Spec and design docs too',
  'Production rollout is always PR → CI → human approval → CI/CD',
];
txt(s, chMust.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < chMust.length - 1 } })), { x: 0.75, y: 2.1, w: 3.95, h: 2.7, fontSize: 10.5, paraSpaceAfter: 6 });
txt(s, 'What\'s easier when changing with Kiro', { x: 5.4, y: 1.72, w: 3.9, h: 0.32, fontSize: 13, bold: true, color: C.accent5 });
const chKiro = [
  'Changes start from the Spec too: fix requirements and design, then have it create tasks, and spec and reality stay aligned',
  'Steering and Hooks rules (such as stop on rebuild) apply automatically every time',
  'The previous Spec remains, so you can trace why the architecture was chosen',
];
txt(s, chKiro.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < chKiro.length - 1 } })), { x: 5.4, y: 2.1, w: 3.95, h: 2.7, fontSize: 10.5, paraSpaceAfter: 6 });
txt(s, 'What matters is not standardizing tools but keeping to "change through IaC, keep spec and reality aligned"', { x: 0.5, y: 4.98, w: 9, h: 0.28, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('There\'s no rule that something built with Kiro must also be changed with Kiro. Kiro produces ordinary IaC code and Markdown, which go into Git. People or other tools can change them, and the infrastructure keeps running even if you stop using Kiro. Whatever tool you use, keep these rules: always change through IaC, never directly in the console; find drift regularly; if you change things outside Kiro, update the Spec and design documents too; and production rollout always goes through a PR, CI and human approval. Changing with Kiro is easier because you fix the Spec before creating tasks, so spec and reality stay aligned, and the Steering and Hooks rules apply every time.');

// 操作手順書も作れる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Can Kiro write procedures and runbooks too?', { placeholder: 'title' });
txt(s, 'As drafts, yes. From IaC code, tasks.md and describe output, it can produce procedures with commands and checks', { x: 0.5, y: 0.98, w: 9, h: 0.42, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'Procedure chapter', options: KH }, { text: 'What Kiro writes', options: KH }, { text: 'What people confirm', options: KH }],
  [kn('Pre-checks'), { text: 'describe and plan commands to see the current state, and the expected results' }, { text: 'Whether it\'s OK to start (notifications, change window)' }],
  [kn('Work steps'), { text: 'Commands in order (including how to run CI/CD)' }, { text: 'Order, wait times, stop conditions' }],
  [kn('Verification'), { text: 'A check command for each step, and the output when correct' }, { text: 'Whether expected values match reality' }],
  [kn('Rollback'), { text: 'Steps to return to the previous version (apply the previous commit, etc.)' }, { text: 'Whether it can really be rolled back (rebuilds sometimes can\'t)' }],
  [kn('Operations (daily procedures)'), { text: 'Monitoring, checks on alerts, certificate renewal, etc.' }, { text: 'Owners and contacts, decision criteria' }],
], { x: 0.5, y: 1.45, w: 9.0, colW: [1.9, 3.85, 3.25], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.42, valign: 'middle', objectName: 'runbook table' });
card(s, 0.5, 4.1, 9.0, 0.8, 'runbook note card');
txt(s, [
  { text: 'Tips: ', options: { bold: true, color: C.accent5 } },
  { text: 'put your company\'s procedure template in Steering / take values from what exists / run through the procedure once in a test environment before production / align Direct Connect physical work with the carrier\'s procedure' },
], { x: 0.7, y: 4.18, w: 8.6, h: 0.65, fontSize: 10.5 });
txt(s, 'You only know a procedure is correct after actually running it in a test environment', { x: 0.5, y: 4.98, w: 9, h: 0.28, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('Kiro can draft work procedures and operations runbooks too. From IaC code, tasks.md and describe output, it can produce procedures with commands and checks. For each chapter, pre-checks, work steps, verification, rollback and daily operations, we split what Kiro writes from what people confirm. Rollback in particular needs a person to confirm, because changes that caused a rebuild sometimes can\'t be rolled back. Put your company\'s procedure template in Steering, take values from what exists, and run through the procedure once in a test environment before using it in production. Direct Connect physical work must be aligned with the carrier\'s procedure.');

// チャットで firewall を変えられる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Can you change firewalls through chat, like with Claude?', { placeholder: 'title' });
txt(s, 'Yes. But not by "logging in to a device": it calls APIs with your local AWS permissions. Don\'t change production directly; the right way is chat → IaC diff → approval → CI/CD', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
card(s, 0.5, 1.6, 4.35, 3.3, 'fw direct card');
card(s, 5.15, 1.6, 4.35, 3.3, 'fw iac card');
txt(s, 'A. Change directly from chat', { x: 0.75, y: 1.72, w: 3.9, h: 0.32, fontSize: 13, bold: true, color: C.accent3 });
const fwDirect = [
  'Kiro calls APIs via aws-cli or an AWS MCP server (security groups, NACLs, Network Firewall, WAF)',
  'Only works within the permissions given to Kiro. Runs on the local PC\'s credentials',
  'Security group changes take effect immediately. A mistake can cut your own connection',
  'Code and reality drift and no review is left → test environments and investigation only',
];
txt(s, fwDirect.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < fwDirect.length - 1 } })), { x: 0.75, y: 2.1, w: 3.95, h: 2.7, fontSize: 10.5, paraSpaceAfter: 6 });
txt(s, 'B. Have chat fix the IaC (production)', { x: 5.4, y: 1.72, w: 3.95, h: 0.32, fontSize: 13, bold: true, color: C.accent5 });
const fwIac = [
  'Ask "limit 443 to the internal network" and Kiro rewrites the IaC rule and runs plan',
  'A person reads the diff (no deletions, 0.0.0.0/0 or rebuilds?)',
  'PR → CI → human approval → CI/CD rolls it out. Don\'t give Kiro production write permissions',
  'On-prem FortiGate and Palo Alto follow the same flow if there\'s a Terraform provider',
];
txt(s, fwIac.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < fwIac.length - 1 } })), { x: 5.4, y: 2.1, w: 3.95, h: 2.7, fontSize: 10.5, paraSpaceAfter: 6 });
txt(s, 'Claude in this lab is the same: mock devices were changed directly from chat, but the user configured the real device at home (WS-C3650) by hand', { x: 0.5, y: 4.98, w: 9, h: 0.28, fontSize: 10.5, italic: true, color: C.accent2 });
s.addNotes('The answer to whether Kiro can change firewalls and the like, as in a chat with Claude, is yes. But it doesn\'t log in to a device and configure it; it calls APIs through aws-cli or an AWS MCP server, using the AWS credentials on your local PC. Targets include security groups, network ACLs, Network Firewall and WAF, and it only works within the permissions given to Kiro. Changing directly from chat is fast, since security group changes take effect immediately, but a mistake can cut your own connection, code and reality drift apart, and no review is left. Keep it to test environments and investigation. In production, have chat rewrite the IaC rule and run plan, have a person read the diff, and roll out from CI/CD after a PR, CI and human approval. Don\'t give Kiro production write permissions. On-prem FortiGate and Palo Alto can follow the same flow if there\'s a Terraform provider. Claude in this lab is the same: mock devices were changed directly from chat, but the user configured the real device at home by hand.');

// 人が介在する手順書は IaC の前と後?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Do people step in before and after the IaC work?', { placeholder: 'title' });
txt(s, 'Mostly right. But also "in the middle": reading and approving the diff puts a person in the middle of the IaC. And work outside the IaC is also a human step', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
const phase3 = [
  ['Before', C.accent2, ['Change request and approval, change window, notifying stakeholders', 'Record the current rules (describe, export)', 'Decide rollback conditions (what triggers a rollback)']],
  ['Middle (approval)', C.accent3, ['Read the plan / change set diff (deletions, 0.0.0.0/0, rebuilds)', 'Approve the PR and the deployment', 'CI/CD does the rollout itself. Neither people nor Kiro apply by hand']],
  ['After', C.accent5, ['Traffic that should pass passes; traffic that should be blocked is blocked', 'Confirm with logs (VPC flow logs, Firewall logs)', 'Check monitoring and drift, report completion. Roll back if it fails']],
];
phase3.forEach(([h, col, items], i) => {
  const x = 0.5 + i * 3.05;
  card(s, x, 1.6, 2.9, 2.75, 'phase3 card ' + (i + 1));
  hex(s, x + 0.15, 1.72, 0.42, col, String(i + 1), 'phase3 hex ' + (i + 1));
  txt(s, h, { x: x + 0.68, y: 1.75, w: 2.1, h: 0.35, fontSize: 13, bold: true, color: col, valign: 'middle' });
  txt(s, items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1 } })), { x: x + 0.15, y: 2.25, w: 2.65, h: 2.05, fontSize: 10, paraSpaceAfter: 5 });
});
card(s, 0.5, 4.45, 9.0, 0.5, 'outside iac card');
txt(s, [
  { text: 'Outside the IaC: ', options: { bold: true, color: C.accent4 } },
  { text: 'write the peer\'s firewall, DX carrier, other teams\' settings and user checks as human tasks too' },
], { x: 0.7, y: 4.52, w: 8.6, h: 0.4, fontSize: 10.5, valign: 'middle' });
txt(s, 'Kiro writes the draft procedure and the check commands. People decide, approve and verify', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('The question is whether the human steps come before and after the IaC work. That\'s mostly right, but there\'s one more place: the middle of the IaC, where a person reads and approves the plan or change set diff. Before the work: the change request and approval, the change window and notifying stakeholders, recording the current rules, and deciding the rollback conditions. In the middle: read the diff for deletions, 0.0.0.0/0 allowances or rebuilds, and approve the PR and the deployment. The rollout itself is done by CI/CD; neither people nor Kiro apply by hand. After the work: check that traffic that should pass passes and traffic that should be blocked is blocked, confirm with VPC flow logs and Firewall logs, check monitoring and drift, and report completion. Roll back if it fails. Also, work outside the IaC, such as the peer\'s firewall, the Direct Connect carrier, other teams\' settings and checks by real users, is written into the procedure as human work.');

// Kiro への依頼のしかた
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('How do you ask Kiro when rolling out a config?', { placeholder: 'title' });
txt(s, 'Don\'t ask it to "roll it out". Ask only up to "fix the IaC, run plan, make a PR". CI/CD rolls it out', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
card(s, 0.5, 1.38, 3.0, 3.55, 'steering card');
txt(s, '0. Write the rules first', { x: 0.65, y: 1.46, w: 2.75, h: 0.3, fontSize: 12, bold: true, color: C.accent4 });
txt(s, '.kiro/steering/aws-change.md (once)', { x: 0.65, y: 1.76, w: 2.75, h: 0.25, fontSize: 9, color: C.accent6 });
const steerRules = [
  'Don\'t run apply or aws write commands',
  'Only change files under terraform/',
  'If plan has deletions, rebuilds or 0.0.0.0/0, stop and report',
  'PR body includes plan summary, impact, rollback and check commands',
];
txt(s, steerRules.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < steerRules.length - 1 } })), { x: 0.65, y: 2.08, w: 2.75, h: 2.3, fontSize: 9.5, paraSpaceAfter: 5 });
txt(s, 'This keeps every request short', { x: 0.65, y: 4.5, w: 2.75, h: 0.3, fontSize: 9.5, italic: true, color: C.accent5 });
const asks = [
  ['Have it create the Spec', 'On the production ALB SG, narrow inbound 443 from 0.0.0.0/0 to only the internal 203.0.113.0/24. Target: terraform/prod/network/sg_alb.tf. Create a Spec', 'A person approves requirements, design and task list one stage at a time'],
  ['Up to plan', 'Run the tasks. Up to fmt, validate and plan. Don\'t apply. Tell me first if there are deletions, rebuilds or 0.0.0.0/0', 'A person reads the plan diff (the middle approval)'],
  ['Have it make a PR', 'Commit on feature/sg-alb-restrict and open a PR. Put the plan summary, impact, rollback and check commands in the body', 'CI → human approval → CI/CD rolls it out'],
  ['Check after rollout', 'Rollout is done. Check the 443 rule with describe-security-groups and show it as a table. Update the parameter sheet too', 'A person checks it\'s as expected'],
];
asks.forEach(([h, q, who], i) => {
  const y = 1.38 + i * 0.9;
  hex(s, 3.7, y + 0.05, 0.4, C.accent1, String(i + 1), 'ask hex ' + (i + 1));
  txt(s, h, { x: 4.2, y: y, w: 1.9, h: 0.28, fontSize: 11.5, bold: true, color: C.background1 });
  txt(s, '→ ' + who, { x: 6.1, y: y + 0.02, w: 3.4, h: 0.26, fontSize: 9, color: C.accent2 });
  txt(s, '"' + q + '"', { x: 4.2, y: y + 0.3, w: 5.3, h: 0.55, fontSize: 9.5, color: C.background2 });
});
txt(s, 'Tips: be specific about environment, files and goal / say what not to do / ask for how to verify. "Fix the production SG" is a no-go', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 9.5, color: C.accent6 });
s.addNotes('This is how to ask when rolling out a config with Kiro. The key is not to ask it to "roll it out". Ask only as far as fixing the IaC, running plan and making a PR; CI/CD does the production rollout. First, write rules in Steering, once: don\'t run apply or AWS write commands, only change files under terraform, stop and report if plan has deletions, rebuilds or 0.0.0.0/0 allowances, and put the plan summary, impact, rollback and check commands in the PR body. This keeps every request short. Split the request into four. First, state the environment, file and goal and have it create a Spec, then approve requirements, design and task list one stage at a time. Second, have it run up to plan, and a person reads the diff. Third, have it make a PR, and after CI and human approval, CI/CD rolls it out. Fourth, after rollout, have it check with describe and update the parameter sheet. Avoid vague requests like "fix the production SG", because with the permissions Kiro might change it directly through the API. For a small one-line change, asking in chat without a Spec is enough.');

// 設定を入れるのは誰?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Kiro writes IaC, and a person applies with aws-cli?', { placeholder: 'title' });
txt(s, 'Not quite. With IaC, the IaC tool applies the config (terraform apply, change sets, cdk deploy). aws-cli is for checks before and after (describe)', { x: 0.5, y: 0.98, w: 9, h: 0.5, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'Approach', options: KH }, { text: 'What applies the config', options: KH }, { text: 'Role of people', options: KH }, { text: 'Watch out for', options: KH }],
  [kn('IaC + CI/CD (recommended)'), { text: 'The pipeline runs terraform apply, etc.' }, { text: 'Read the diff and approve' }, { text: 'Only the approved diff goes in. The record stays in Git' }],
  [kn('IaC + manual apply'), { text: 'A person runs terraform apply tfplan, etc.' }, { text: 'Approve, then apply yourself' }, { text: 'Apply the diff saved with plan -out as is. For CloudFormation, review the change set and execute it' }],
  [kn('Procedure doc (no IaC)'), { text: 'A person pastes aws-cli commands' }, { text: 'Review the procedure and apply' }, { text: 'No code, so it won\'t match reality. Rollback written separately. The only record is CloudTrail' }],
], { x: 0.5, y: 1.6, w: 9.0, colW: [2.1, 2.2, 1.9, 2.8], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.62, valign: 'middle', objectName: 'apply who table' });
card(s, 0.5, 4.2, 9.0, 0.7, 'apply who note card');
txt(s, [
  { text: 'Without CI/CD: ', options: { bold: true, color: C.accent5 } },
  { text: 'terraform plan -out=tfplan → a person reads the diff → terraform apply tfplan. Kiro can also write a procedure doc (the third option), but that isn\'t IaC' },
], { x: 0.7, y: 4.27, w: 8.6, h: 0.58, fontSize: 10.5, valign: 'middle' });
txt(s, 'Whatever the approach, aws-cli is basically for "verifying"', { x: 0.5, y: 4.98, w: 9, h: 0.28, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('The idea that Kiro writes IaC and a person applies it with aws-cli is slightly off. With IaC, the IaC tool applies the config: terraform apply for Terraform, executing a change set for CloudFormation, cdk deploy for CDK, and in production CI/CD runs it. aws-cli is used to check with describe and similar commands before and after the work. Companies without CI/CD apply by hand, but even then you don\'t type aws-cli commands: you apply the diff saved with terraform plan -out as is, with terraform apply tfplan. You can also have Kiro write an aws-cli procedure doc for a person to paste, but that\'s old-style procedure work, not IaC: with no code it won\'t match reality, rollback must be written separately, and the only record is CloudTrail.');

// AWS を変える方法: 直接変えるか、IaC か
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('How does Kiro change AWS? Directly or via IaC', { placeholder: 'title' });
txt(s, 'Only the 3 IaC tools ride the PR → CI/CD → human approval flow. Direct methods change AWS the moment they run', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'Type', options: KH }, { text: 'Method', options: KH }, { text: 'Approval flow', options: KH }, { text: 'Apply command, when to use', options: KH }],
  [kn('Direct change'), { text: 'API via AWS MCP server, Cloud Control API, SDK (boto3, etc.), aws-cli' }, { text: 'Not covered', options: { color: THEME.colors.accent3, bold: true } }, { text: 'Changes the moment it runs. In production, read (describe) only' }],
  [kn('IaC'), { text: 'Terraform' }, { text: 'Covered', options: { color: THEME.colors.accent5, bold: true } }, { text: 'terraform plan → apply' }],
  [kn(''), { text: 'CloudFormation' }, { text: 'Covered', options: { color: THEME.colors.accent5, bold: true } }, { text: 'aws cloudformation deploy, or change sets (create → execute). The only place aws-cli is the apply command' }],
  [kn(''), { text: 'AWS CDK' }, { text: 'Covered', options: { color: THEME.colors.accent5, bold: true } }, { text: 'cdk diff → cdk deploy (CloudFormation underneath)' }],
], { x: 0.5, y: 1.38, w: 9.0, colW: [1.2, 3.0, 1.1, 3.7], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: [0.3, 0.6, 0.38, 0.55, 0.38], valign: 'middle', objectName: 'change method table' });
txt(s, 'The right flow', { x: 0.5, y: 3.72, w: 9, h: 0.28, fontSize: 12, bold: true, color: C.accent5 });
const flow = ['Kiro writes IaC, produces the diff (plan, change set) and a PR', 'CI checks it', 'A person reads the diff and approves', 'CI/CD rolls it out (apply, deploy, execute change set)', 'Verify with aws-cli describe'];
flow.forEach((t, i) => {
  const x = 0.5 + i * 1.82;
  card(s, x, 4.05, 1.72, 0.85, 'flow card ' + (i + 1));
  hex(s, x + 0.08, 4.12, 0.32, i === 2 ? C.accent2 : C.accent1, String(i + 1), 'flow hex ' + (i + 1));
  txt(s, t, { x: x + 0.45, y: 4.1, w: 1.22, h: 0.75, fontSize: 8.5, valign: 'middle' });
});
txt(s, 'Not "write IaC with aws-cli". IaC is code; aws-cli is for verification (CloudFormation rollout is the exception)', { x: 0.5, y: 4.98, w: 9, h: 0.26, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('Here\'s how Kiro can change AWS, in two broad types. The first is direct change: calling APIs through an AWS MCP server, the Cloud Control API, SDKs such as boto3, and aws-cli. These change AWS the moment they run, so they don\'t ride the PR, CI/CD and human approval flow. In production, use them only for reads, that is, checks such as describe. The second is IaC: Terraform, CloudFormation and the AWS CDK. These are code, so they ride the flow from PR to approval. The apply commands are terraform apply for Terraform, cdk deploy for CDK, and aws cloudformation deploy or creating and executing a change set for CloudFormation. Only CloudFormation uses aws-cli for the apply command, so "apply with aws-cli" is half right if limited to CloudFormation. The right flow has five steps: Kiro writes IaC, produces the diff and opens a PR; CI checks it; a person reads and approves the diff; CI/CD rolls it out; and finally aws-cli describe verifies it.');

// 設定の正しさは別の AI に確かめさせる?
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Can another AI check whether the config is correct?', { placeholder: 'title' });
txt(s, 'A good method. But it adds a layer of checking rather than replacing human approval. Stack machine checks, another AI, people and real traffic', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
const layers = [
  ['Machine checks', 'terraform validate, tflint, checkov, cfn-lint, cfn-guard', 'Rules that must always hold (never open 22 to 0.0.0.0/0, etc.). Same result every time', C.accent4],
  ['Another AI', 'Compare the requirements doc with the plan diff', 'Gaps from requirements, typos, missed impact', C.accent1],
  ['People', 'Read the diff and approve', 'Fit with internal circumstances. People hold responsibility', C.accent2],
  ['Real traffic', 'VPC Reachability Analyzer, Network Access Analyzer, real connections', 'Does it really pass, does it really block', C.accent5],
];
layers.forEach(([h, how, what, col], i) => {
  const y = 1.4 + i * 0.6;
  hex(s, 0.5, y, 0.44, col, String(i + 1), 'layer hex ' + (i + 1));
  txt(s, h, { x: 1.05, y: y + 0.02, w: 1.5, h: 0.36, fontSize: 12, bold: true, color: col, valign: 'middle' });
  txt(s, how, { x: 2.55, y: y - 0.02, w: 3.3, h: 0.48, fontSize: 9.5, color: C.background1, valign: 'middle' });
  txt(s, what, { x: 5.95, y: y - 0.02, w: 3.55, h: 0.48, fontSize: 9.5, valign: 'middle' });
});
card(s, 0.5, 3.85, 4.4, 1.08, 'ai ask card');
txt(s, 'How to ask another AI', { x: 0.65, y: 3.92, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent1 });
txt(s, '✗ "Is this OK?"\n○ "Compare these requirements with this plan diff and list every mismatch"', { x: 0.65, y: 4.22, w: 4.1, h: 0.66, fontSize: 9.5 });
card(s, 5.1, 3.85, 4.4, 1.08, 'ai limit card');
txt(s, 'AI alone is not enough', { x: 5.25, y: 3.92, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent3 });
txt(s, 'It doesn\'t know internal circumstances (which IP is HQ) / it may say "no problem" even when wrong / a correctly written config may still not pass traffic', { x: 5.25, y: 4.22, w: 4.1, h: 0.66, fontSize: 9.5 });
txt(s, 'In this lab too, many bugs weren\'t found by reading code, only by running it', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('Having another AI check the config is a good method. But use it to add a layer of checking, not to replace human approval. We recommend stacking four layers. Layer 1 is machine checks such as terraform validate and checkov, covering rules that must always hold, like never opening 22 to 0.0.0.0/0. Its strength is giving the same result every time. Layer 2 is another AI, which compares the requirements document with the plan diff to find gaps from requirements and typos. Don\'t ask "Is this OK?"; ask it to "list every mismatch". Layer 3 is people, who check the fit with internal circumstances, approve and take responsibility. Layer 4 is real traffic after rollout: use VPC Reachability Analyzer, Network Access Analyzer and real connections to check that things really pass and really get blocked. AI doesn\'t know internal circumstances, may answer "no problem" even when wrong, and a correctly written config is a separate matter from whether traffic passes. In this lab too, many bugs were only found by running things.');

// Kiro から AWS の状態を見る
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Can Kiro look at AWS state directly?', { placeholder: 'title' });
txt(s, 'Yes. Read it with aws-cli in Kiro\'s terminal or with an AWS MCP server. Give it read-only permissions only', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
s.addTable([
  [{ text: 'What to look at', options: KH }, { text: 'Examples', options: KH }],
  [kn('Config'), { text: 'describe-security-groups, describe-route-tables, describe-load-balancers, describe-target-health' }],
  [kn('State, metrics'), { text: 'CloudWatch metrics and alarms, Direct Connect connections and BGP (describe-virtual-interfaces)' }],
  [kn('Change history'), { text: 'CloudTrail (who changed what, when), AWS Config (how settings changed)' }],
  [kn('Drift from IaC'), { text: 'terraform plan -refresh-only, CloudFormation drift detection' }],
], { x: 0.5, y: 1.4, w: 9.0, colW: [1.8, 7.2], fontSize: 10, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.36, valign: 'middle', objectName: 'status check table' });
card(s, 0.5, 3.35, 4.4, 1.58, 'status ask card');
txt(s, 'Example request', { x: 0.65, y: 3.43, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent1 });
txt(s, '"Read-only: check the target state of the production ALB and the port 443 rule of the ALB\'s SG, and show them as a table. Don\'t change any settings"', { x: 0.65, y: 3.75, w: 4.1, h: 1.1, fontSize: 10 });
card(s, 5.1, 3.35, 4.4, 1.58, 'status rule card');
txt(s, 'Rules for using it', { x: 5.25, y: 3.43, w: 4.1, h: 0.28, fontSize: 11, bold: true, color: C.accent3 });
const stRules = [
  'Config-only permissions such as ViewOnlyAccess or SecurityAudit, via temporary SSO credentials (ReadOnlyAccess can also read S3 contents, etc.)',
  'What it reads (IPs, architecture) is sent to the AI. Don\'t let it read secrets',
  'Permissions are what really prevent writes. Don\'t rely only on Steering rules',
];
txt(s, stRules.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < stRules.length - 1 } })), { x: 5.25, y: 3.73, w: 4.15, h: 1.15, fontSize: 9, paraSpaceAfter: 3 });
txt(s, 'In this lab too, Claude read device state directly via /api/cli to verify. The design doc tool only calls describe', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10, italic: true, color: C.accent2 });
s.addNotes('Kiro can look at AWS state directly. Kiro runs on your local PC, so it can read real AWS by typing aws-cli in Kiro\'s terminal or through an AWS MCP server. It can see configuration such as security groups, route tables, load balancers and target state; CloudWatch metrics and alarms; Direct Connect connection and BGP state; change history in CloudTrail and AWS Config; and drift between IaC and reality with terraform plan -refresh-only or drift detection. When asking, write "read-only, don\'t change any settings". As a rule, give it config-only permissions such as ViewOnlyAccess or SecurityAudit, through temporary SSO credentials. ReadOnlyAccess can also read some data itself, such as S3 contents. What it reads is sent to the AI, so don\'t let it read secrets. Permissions are what really prevent writes; don\'t rely only on Steering rules. In this lab too, Claude read device state directly to verify, and the design doc tool only calls describe. This was not tried with Kiro itself.');

// 会社の firewall の設定から AWS Network Firewall を作る
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Can you build Network Firewall from your current firewall?', { placeholder: 'title' });
txt(s, 'As a draft, yes. The key is having it also produce a mapping of "where each original rule went", and having a person check it', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11.5, color: C.accent1 });
card(s, 0.5, 1.4, 2.9, 3.5, 'fwmig make card');
txt(s, 'What to have Kiro produce', { x: 0.65, y: 1.48, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: C.accent5 });
const fwMake = [
  'Network Firewall IaC (policy, stateful rule groups, IP sets / port sets)',
  'Mapping: original rule number → new rule. Reasons for anything not migrated',
  'A list of test traffic (should pass / should be blocked)',
];
txt(s, fwMake.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < fwMake.length - 1 } })), { x: 0.65, y: 1.85, w: 2.65, h: 3.0, fontSize: 10, paraSpaceAfter: 6 });
const FKH = { bold: true, color: C.text1, fill: { color: C.accent2 }, fontSize: 10 };
s.addTable([
  [{ text: 'Current device (FortiGate, Palo Alto, ASA)', options: FKH }, { text: 'AWS side (what people decide)', options: FKH }],
  [kn('Zones (inside, outside, DMZ)'), { text: 'No zones. Build paths with VPCs, subnets and route tables (the hardest part)' }],
  [kn('Top to bottom, first match wins'), { text: 'Choose strict order to keep the ordering' }],
  [kn('NAT'), { text: 'Network Firewall doesn\'t do NAT. Add a NAT gateway or similar separately' }],
  [kn('IPsec VPN'), { text: 'Build separately, e.g. with Site-to-Site VPN' }],
  [kn('App and user identification, antivirus, URL categories'), { text: 'Partly via domain lists, Suricata rules and TLS inspection. Some won\'t be the same' }],
  [kn('Simple allow rules'), { text: 'Security groups are often enough' }],
], { x: 3.6, y: 1.4, w: 5.9, colW: [2.4, 3.5], fontSize: 9, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.48, valign: 'middle', objectName: 'fw mapping table' });
txt(s, 'AI is fast at changing config syntax. Designing the paths (zones → VPCs, routes) is for people', { x: 0.5, y: 5.0, w: 9, h: 0.25, fontSize: 10.5, italic: true, color: C.accent2 });
s.addNotes('You can paste your company\'s current firewall config into Kiro and have it produce an AWS Network Firewall config. But only as a draft, and the key is having it also produce a mapping of where each original rule went in the new config, and having a person check it. Have Kiro produce the Network Firewall IaC, that is, the policy, stateful rule groups, and IP sets and port sets corresponding to the original device\'s address and service objects, plus the mapping and a list of test traffic. Some things don\'t carry over as is. The current device\'s zones don\'t exist in AWS; paths are built with VPCs, subnets and route tables. This is the hardest part. To keep top-to-bottom evaluation, choose strict order. Network Firewall doesn\'t do NAT, so add a NAT gateway or similar separately, and build IPsec VPN separately too. App and user identification, antivirus and URL categories can be partly replaced with domain lists, Suricata rules and TLS inspection, but some won\'t be the same. Simple allow rules can often be handled by security groups.');

s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Firewall migration: before pasting, and how to proceed', { placeholder: 'title' });
card(s, 0.5, 1.05, 4.35, 3.85, 'fwmig caution card');
txt(s, 'Before pasting', { x: 0.75, y: 1.15, w: 3.9, h: 0.32, fontSize: 13, bold: true, color: C.accent3 });
const fwCaution = [
  'Company configs are confidential. Remove or replace VPN pre-shared keys, admin password hashes and SNMP community names. Global IPs and internal hostnames too if needed',
  'Check internal rules on whether it can go to an external AI. Also check how Kiro handles data (e.g. settings for training use)',
  'Unused rules are mixed in. Clean up by hit count before migrating, and checking the mapping gets easier',
];
txt(s, fwCaution.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < fwCaution.length - 1 } })), { x: 0.75, y: 1.55, w: 3.95, h: 3.25, fontSize: 10.5, paraSpaceAfter: 8 });
const fwSteps = [
  ['Hand it over with secrets masked', 'Have it produce the rule list and mapping'],
  ['A person checks the mapping', 'Reasons for unmigrated rules, zone replacement'],
  ['IaC and plan', 'Check with machine checks and another AI, then a person approves'],
  ['Test everything in a test environment', 'Traffic that should pass / should be blocked'],
  ['Run in parallel for a while', 'Compare logs with the current device before switching'],
];
fwSteps.forEach(([h, b], i) => {
  const y = 1.05 + i * 0.77;
  hex(s, 5.15, y + 0.03, 0.44, i === 1 || i === 3 ? C.accent2 : C.accent1, String(i + 1), 'fwmig step hex ' + (i + 1));
  txt(s, h, { x: 5.72, y: y, w: 3.8, h: 0.3, fontSize: 12, bold: true, color: C.background1 });
  txt(s, b, { x: 5.72, y: y + 0.32, w: 3.8, h: 0.3, fontSize: 10 });
});
txt(s, 'Next page: converted the lab\'s mock IPCOM for real and compared results with the original device', { x: 0.5, y: 4.97, w: 9, h: 0.3, fontSize: 9.5, color: C.accent6 });
s.addNotes('Here are the points to watch before pasting a config for a firewall migration, and how to proceed. Company configs are confidential, so remove or replace VPN pre-shared keys, admin password hashes and SNMP community names. Mask global IPs and internal hostnames too if needed. Check internal rules on whether it can go to an external AI, and also check how Kiro handles data. A config used for years has unused rules mixed in, so cleaning them up by hit count before migrating makes checking the mapping easier. There are five steps: hand it over with secrets masked and have it produce the rule list and mapping; a person checks the mapping; have it produce IaC and plan, check with machine checks and another AI, then a person approves; test all traffic that should pass and should be blocked in a test environment; and if possible, run in parallel with the current device for a while and compare logs before switching. On the next page we look at the results of actually converting this lab\'s mock IPCOM config.');

// ラボで試した: 模擬 IPCOM → Network Firewall
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Usage and operations' });
s.addText('Tried in the lab: mock IPCOM → Network Firewall', { placeholder: 'title' });
txt(s, 'A tool that reads the config text and produces the Network Firewall config, mapping and test traffic (tools/fw_migrate/ipcom_to_nfw.py)', { x: 0.5, y: 0.98, w: 9, h: 0.3, fontSize: 11, color: C.accent1 });
const ipStats = [
  ['6 → 8', 'Original rules → new rules (split by port)', C.accent1],
  ['3 / 3', 'Migrated / needs review (outside rules with source any)', C.accent2],
  ['OK', 'JSON shape checked against the API type definitions (botocore)', C.accent5],
  ['3 lines', 'Secrets (passwords, communities, pre-shared keys) never output their values', C.accent4],
];
ipStats.forEach(([v, d, col], i) => {
  const y = 1.42 + i * 0.86;
  card(s, 0.5, y, 3.6, 0.76, 'ipcom stat card ' + (i + 1));
  txt(s, v, { x: 0.65, y: y + 0.08, w: 1.05, h: 0.6, fontSize: 20, bold: true, color: col, valign: 'middle' });
  txt(s, d, { x: 1.7, y: y + 0.08, w: 2.3, h: 0.6, fontSize: 9.5, valign: 'middle' });
});
card(s, 4.3, 1.42, 5.2, 3.44, 'ipcom diff card');
txt(s, 'Of 21 test flows, 1 gave a different result', { x: 4.5, y: 1.52, w: 4.85, h: 0.32, fontSize: 12.5, bold: true, color: C.accent3 });
s.addTable([
  [{ text: 'Traffic', options: KH }, { text: 'Original device', options: KH }, { text: 'New rules', options: KH }],
  [{ text: 'LAN (192.168.10.10) → outside 22/tcp' }, { text: 'PASS (LAN\'s lan-out)', options: { color: C.accent5, bold: true } }, { text: 'DROP (sid 12000)', options: { color: C.accent3, bold: true } }],
], { x: 4.5, y: 1.92, w: 4.85, colW: [1.95, 1.45, 1.45], fontSize: 9.5, color: C.background2, fill: { color: C.text1 }, border: { type: 'solid', pt: 1, color: C.text2 }, rowH: 0.4, valign: 'middle', objectName: 'ipcom diff table' });
const ipWhy = [
  'Cause: ssh-deny on the WAN (block source any → 22) originally applied only to "traffic coming in from outside"',
  'Network Firewall has no notion of interfaces, so it also blocks ssh going out from the LAN',
  'People decide the fix: narrow the source to the outside, or change the rule order',
];
txt(s, ipWhy.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < ipWhy.length - 1 } })), { x: 4.5, y: 2.95, w: 4.85, h: 1.85, fontSize: 10, paraSpaceAfter: 6 });
txt(s, 'Differences invisible from a syntax change are found by computing and comparing both verdicts. IPCOM syntax is mocked; not deployed to real AWS', { x: 0.5, y: 4.95, w: 9, h: 0.3, fontSize: 9.5, color: C.accent6 });
s.addNotes('In this lab we actually converted a mock IPCOM config to a Network Firewall config. The tool reads the config text and produces Network Firewall JSON and Terraform, a mapping and test traffic. The 6 original rules became 8 new rules, split by port. 3 carried over as is, and 3 outside rules with source any are marked for review. The JSON shape was checked against the same AWS API type definitions that aws-cli uses. For the 3 lines with a password, SNMP community and VPN pre-shared key, the values are never output anywhere; only line numbers are kept. For 21 test flows, we computed both what the original device would do and what the new rules would do, and compared them: exactly one gave a different result. It was ssh from the LAN to the outside. On the original device it\'s allowed by the LAN-side rule, but in the new rules, the ssh-blocking rule that was on the WAN matches first and blocks it. A rule that originally applied only to traffic coming in from outside now applies to inside traffic as well, because the interface distinction is gone. People decide the fix. Comparing both verdicts revealed a difference invisible from just changing the syntax. Note that the IPCOM syntax is mocked and nothing was deployed to real AWS.');

// ほかの AWS の AI 開発ツール
pres.addSection({ title: 'Other AWS AI tools' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Other AWS AI tools' });
s.addText('How Kiro differs from AWS\'s other AI development tools', { placeholder: 'title' });
s.addTable([
  [{ text: 'Tool', options: KH }, { text: 'What it\'s for', options: KH }, { text: 'Difference from Kiro', options: KH }],
  [kn('Kiro (editor, CLI, web)'), { text: 'Starts from specs (Specs) and produces code and IaC' }, { text: '— (the focus of this deck)' }],
  [kn('Kiro CLI'), { text: 'Kiro for the terminal' }, { text: 'Successor to Amazon Q Developer CLI (2025-11). The q command still works' }],
  [kn('Amazon Q Developer'), { text: 'Completion and chat added to your current IDE. Questions and research in the AWS console' }, { text: 'No spec-first workflow. Console integration is a Q Developer feature' }],
  [kn('AWS Transform'), { text: 'Dedicated to migration and modernization (VMware, mainframe, .NET)' }, { text: 'Not a tool for building new things but for moving what exists to AWS. Also handles VMware network conversion' }],
  [kn('AWS DevOps Agent'), { text: 'Operations and incident response (root-cause investigation, improvement suggestions)' }, { text: 'An operations tool for after it\'s built. Generally available 2026-03' }],
  [kn('Amazon Bedrock (AgentCore)'), { text: 'A platform for building your own AI agents' }, { text: 'Not a tool itself but the parts for building tools' }],
], { x: 0.5, y: 1.05, w: 9.0, colW: [2.4, 3.1, 3.5], fontSize: 9.5, color: C.background2, fill: { color: C.text2 }, border: { type: 'solid', pt: 1, color: C.text1 }, rowH: 0.52, valign: 'middle', objectName: 'aws ai tools table' });
txt(s, 'Each is good at something different: build, consult, migrate, protect, build your own', { x: 0.5, y: 4.85, w: 9, h: 0.3, fontSize: 11.5, italic: true, color: C.accent2 });
s.addNotes('Besides Kiro, AWS has several AI development tools. Kiro CLI is the successor to the former Amazon Q Developer CLI, switched over in November 2025. The q command still works. Amazon Q Developer provides completion and chat added to your current IDE, and questions and research in the AWS console; it has no spec-first workflow. AWS Transform is a tool for moving VMware, mainframe and .NET to AWS, and also handles VMware network conversion. AWS DevOps Agent is a tool for operations after building, investigating incident root causes and suggesting improvements, and became generally available in March 2026. Amazon Bedrock AgentCore is a platform for building your own AI agents.');

s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Other AWS AI tools' });
s.addText('What to use for VPC, DX, ALB and NLB?', { placeholder: 'title' });
const phases = [
  ['Migrate', 'AWS Transform', 'Migrating from your current VMware environment: inventorying the architecture, dependencies, converting network settings, ordering the migration', C.accent4],
  ['Build', 'Kiro', 'Requirements and design → IaC for VPC, DX, ALB and NLB → up to plan. Drafts of procedures and design docs', C.accent1],
  ['Consult', 'Amazon Q Developer', 'Ask in the AWS console, e.g. "what\'s the route for this subnet?". Completion in your current IDE', C.accent5],
  ['Protect', 'AWS DevOps Agent', 'Root-cause investigation in incidents, improvement suggestions (what it may touch is set in the Agent Space)', C.accent3],
  ['Build your own', 'Amazon Bedrock', 'When you want an AI agent for company-specific checks and automation (AgentCore)', C.accent2],
];
phases.forEach(([h, tool, b, col], i) => {
  const y = 1.05 + i * 0.75;
  hex(s, 0.5, y, 0.5, col, String(i + 1), 'phase hex ' + (i + 1));
  txt(s, h, { x: 1.15, y: y + 0.02, w: 1.1, h: 0.4, fontSize: 13, bold: true, color: C.background1, valign: 'middle' });
  txt(s, tool, { x: 2.25, y: y + 0.02, w: 2.2, h: 0.4, fontSize: 12, bold: true, color: col, valign: 'middle' });
  txt(s, b, { x: 4.45, y: y - 0.02, w: 5.05, h: 0.62, fontSize: 10, valign: 'middle' });
});
txt(s, 'Same for all: least privilege, production via human approval and CI/CD. No AI can codify DX\'s physical work and contracts', { x: 0.5, y: 4.88, w: 9, h: 0.28, fontSize: 10, color: C.accent6 });
s.addNotes('Applied to VPC, Direct Connect, ALB and NLB work, here\'s how to split the roles. When migrating from your current VMware environment, use AWS Transform to inventory the architecture, convert network settings and order the migration. For new builds, use Kiro to create requirements and design, write IaC and go up to plan. Day-to-day questions go to Amazon Q Developer in the AWS console, and AWS DevOps Agent handles incident response after the build. When you want company-specific checks as AI, build your own with Amazon Bedrock. Whichever you use, the rule is the same: least privilege, and production rollout through human approval and CI/CD. This deck did not actually run these tools; it is based on official information as of November 2026.');

// まとめ
pres.addSection({ title: 'Wrap-up' });
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Wrap-up' });
s.addText('Wrap-up', { placeholder: 'title' });
const sumItems = [
  ['Kiro is an AI development tool with a full set of AWS tooling', 'Specs, Steering, Hooks, MCP, Powers. Spec-first means documents remain'],
  ['Writing, researching and deploying get faster', 'Deciding (CIDR, routes, permissions, cost) and verifying stay with people'],
  ['How permissions are handed over matters most', 'Give read-only only; production rolls out from CI/CD after human approval'],
  ['Direct Connect involves physical work and contracts', 'Only part of the AWS side can be codified. Double-check routes'],
  ['Requirements, design and procedure docs are drafts only', 'Derive values from what exists (IaC, describe), run through a test environment, review and approval by people'],
  ['Changes don\'t have to go through Kiro', 'The output is ordinary IaC and Markdown. Change through IaC, keep spec and reality aligned'],
];
sumItems.forEach(([h, b], i) => {
  const y = 1.05 + i * 0.66;
  hex(s, 0.55, y, 0.45, C.accent1, String(i + 1), 'sum hex ' + (i + 1));
  txt(s, h, { x: 1.15, y: y - 0.03, w: 8.3, h: 0.32, fontSize: 13.5, bold: true, color: C.background1 });
  txt(s, b, { x: 1.15, y: y + 0.28, w: 8.3, h: 0.32, fontSize: 10.5 });
});
s.addNotes('To wrap up: Kiro is an AI development tool with a full set of AWS tooling, and because it starts from specs, documents remain. Writing, researching and deploying get faster, while deciding and verifying stay with people. What matters most is how permissions are handed over: give Kiro read-only access only, and roll out to production from CI/CD after human approval. Direct Connect involves physical work and contracts, so only part of the AWS side can be codified. Requirements and design documents are drafts only; derive values from what exists, and people do the review and approval.');

// 出典
s = pres.addSlide({ masterName: 'CONTENT_DARK', sectionTitle: 'Wrap-up' });
s.addText('Sources, and what wasn\'t verified', { placeholder: 'title' });
const srcs = [
  'Kiro Docs (CLI, Cloud sessions, Autonomous agent sandbox, Authentication, Autopilot, migrating from Q), Kiro FAQ and Pricing — kiro.dev',
  'Amazon Q Developer User Guide (migrating to Kiro), AWS Transform, AWS DevOps Agent announcement — aws.amazon.com / docs.aws.amazon.com',
  'AWS MCP Server (Deployment SOPs, Getting started) — docs.aws.amazon.com',
  'Introducing the AWS IaC MCP Server — aws.amazon.com/blogs/devops',
  'HashiCorp\'s Terraform power — hashicorp.com/blog',
  'Kiro articles on AWS Builder Center and SD Times',
];
txt(s, srcs.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < srcs.length - 1 } })), { x: 0.5, y: 1.1, w: 9, h: 2.3, fontSize: 11.5, paraSpaceAfter: 6 });
card(s, 0.5, 3.55, 9.0, 1.35, 'src note card');
txt(s, 'Not verified', { x: 0.7, y: 3.65, w: 8.6, h: 0.3, fontSize: 12.5, bold: true, color: C.accent3 });
txt(s, 'Kiro itself was not run (content based on official information as of 2026-11-22). The design doc tool\'s --aws (real AWS) is unverified. Version numbers, plans and the scope of preview features change often, so check the latest Docs before use. Link list in docs/ai-driven-aws.md', { x: 0.7, y: 3.98, w: 8.6, h: 0.85, fontSize: 10.5 });
s.addNotes('Sources include Kiro\'s official documentation, the AWS MCP Server documentation, and AWS and HashiCorp blogs. Kiro itself was not actually run. Using the design doc tool against real AWS hasn\'t been tried yet either. Versions, plans and the scope of preview features change often, so check the latest documentation before use.');

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log('wrote', OUT);
})();
