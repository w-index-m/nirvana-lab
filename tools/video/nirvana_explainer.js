// ニルヴァーナ解説動画: 動いている /cyber-view を背景に、字幕を重ねて録画する(docs/nirvana-explainer-video.md)
// 使い方(エミュレータを 8000 番で起動しておく。saved_config.json は消しておくと前回の装置が混ざらない):
//   NETLAB_AUTH_DISABLE=1 python -m uvicorn app:app --port 8000
//   node tools/video/nirvana_explainer.js <出力フォルダ> [ja|en]   → <出力フォルダ>/*.webm と marks.txt(字幕の時刻)。en は英語の字幕
//   ffmpeg -i <webm> -vf fps=20 -c:v libx264 -preset slower -crf 30 -pix_fmt yuv420p -movflags +faststart out.mp4
// 流れ: タイトル → NETWORK → ROUTER LINKS → リンク断 → OSPF の迂回 → 復旧 → フラップ
//       → L2 ループ(STP の無いスイッチ 3 台)→ MAC フラップ → storm-control で遮断(LOOP CLEARED)→ 締め
const { chromium } = require('playwright');
const U = 'http://127.0.0.1:8000';
const OUT = process.argv[2];
// 字幕の言語: 3 つ目の引数 ja(既定)/ en
const LANG = process.argv[3] || 'ja';
const CAPS = {
  ja: {
    open: ['NIRVANA', 'ネットワークの「いま」を 3D で見る監視画面', '動いている画面で、何が見えるかを紹介します'],
    net: ['01  NETWORK', 'IP アドレス空間を 3D のパネルで', '装置は柱、通信は三角形の粒。流れる向きと量がそのまま見えます'],
    links: ['02  ROUTER LINKS', 'リンクごとの流量・使用率', '4 台のルータを OSPF でつないだデモのラボ。太さと粒の速さが流量です'],
    down: ['03  LINK DOWN', 'R3 ⇄ R4 を shutdown → 数秒で LINK DOWN', '「警」の印と、気づいた経路(STATE / SYSLOG / TRAP / POLL)を表示。声で読み上げることもできます'],
    ospf: ['04  OSPF', '隣接の状態と、宛先までの最短経路ツリー', '切れたリンクを避けて R2 経由に迂回。SPF の再計算は波紋で出ます'],
    up: ['05  RECOVERY', 'no shutdown で復旧 →「情」LINK UP', '戻ったことも、何が戻ったかと一緒に知らせます'],
    flap: ['06  FLAP', 'R1 ⇄ R2 が up / down を繰り返す →「注」', 'ログの形式ごとのルールで、短い間の繰り返しをフラップとして数えます'],
    loop1: ['07  L2 LOOP', 'STP の無いスイッチ 3 台を一列に', 'いまは正常。ここで ACC-SW3 と CORE-SW1 をつないで輪を作ります'],
    loop2: ['07  L2 LOOP', '輪がつながった瞬間に「L2 LOOP 発生中」', '輪が赤く脈打ち、嵐の粒が回って流量が一気に跳ね上がる。RESPONSE が遮断の候補を出す'],
    macflap: ['08  MAC FLAP', '%SW_MATM-4-MACFLAP_NOTIF', '同じ MAC アドレスが 2 つのポートを行き来する → ログの「注」と CPU の上昇'],
    stop: ['09  STOP', 'storm-control action shutdown で遮断', 'ポートが ERR-DISABLED になり輪が切れる →「情」LOOP CLEARED と止めた理由'],
    close: ['NIRVANA', '気づく・場所がわかる・戻ったことまで分かる', 'ラボ版 /cyber-view ・ 単体版 cyber-view-standalone(Zabbix / LibreNMS / Prometheus を読む)'],
  },
  en: {
    open: ['NIRVANA', 'See what your network is doing right now, in 3D', 'A tour of the live screen and what it shows you'],
    net: ['01  NETWORK', 'Your IP address space as 3D panels', 'Devices stand as pillars and traffic flows as particles, so direction and volume are visible at a glance'],
    links: ['02  ROUTER LINKS', 'Rate and utilization for every link', 'A lab of four routers running OSPF. Link width and particle speed follow the real traffic'],
    down: ['03  LINK DOWN', 'Shut down R3 ⇄ R4 → LINK DOWN within seconds', 'An alert mark, plus which sources confirmed it (STATE / SYSLOG / TRAP / POLL). It can also announce it out loud'],
    ospf: ['04  OSPF', 'Adjacencies and the shortest-path tree', 'Traffic reroutes through R2 around the failed link. Each SPF run shows as a ripple'],
    up: ['05  RECOVERY', 'no shutdown → info mark: LINK UP', 'Recoveries are reported too, along with exactly what came back'],
    flap: ['06  FLAP', 'R1 ⇄ R2 bouncing up and down → notice mark', 'Vendor-specific log rules count rapid repeats as a flap'],
    loop1: ['07  L2 LOOP', 'Three switches in a row, no spanning tree', 'All normal for now. Next we connect ACC-SW3 back to CORE-SW1 to close a ring'],
    loop2: ['07  L2 LOOP', 'The moment the ring closes: L2 LOOP detected', 'The ring pulses red and traffic spikes as the broadcast storm circles. RESPONSE suggests where to cut it'],
    macflap: ['08  MAC FLAP', '%SW_MATM-4-MACFLAP_NOTIF', 'The same MAC address hops between two ports → a notice from the logs, and CPU climbing'],
    stop: ['09  STOP', 'storm-control action shutdown cuts the loop', 'The port goes ERR-DISABLED and the ring breaks → info mark: LOOP CLEARED, with what stopped it'],
    close: ['NIRVANA', 'Notice it. Find it. Know when it is fixed.', 'Lab edition /cyber-view  ·  Standalone edition reads Zabbix, LibreNMS and Prometheus'],
  },
};
const L = CAPS[LANG] || CAPS.ja;
const FONT = LANG === 'en' ? "'DejaVu Sans',sans-serif" : "'WenQuanYi Zen Hei',sans-serif";
const sleep = ms => new Promise(r => setTimeout(r, ms));
const log = [];
const T0 = Date.now();
function mark(s) { const t = ((Date.now() - T0) / 1000).toFixed(1); log.push(`${t}s ${s}`); console.log(t, s); }

async function api(path, body) {
  const r = await fetch(U + path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  try { return await r.json(); } catch (e) { return null; }
}
async function cli(dev, ...cmds) { for (const c of cmds) await api('/api/cli', { device_id: dev, command: c }); }

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: OUT, size: { width: 1280, height: 720 } } });
  const pg = await ctx.newPage();
  pg.on('pageerror', e => mark('PAGEERROR ' + e));
  // デモを先に始めておく(OSPF が張れるまで少しかかる)
  await api('/api/demo/start', {});
  await pg.goto(U + '/cyber-view');
  const inject = async () => {
  await pg.addStyleTag({ content: `
    #cap{position:fixed;left:50%;bottom:34px;transform:translateX(-50%);z-index:99999;max-width:900px;
      background:rgba(4,12,24,.82);border:1px solid rgba(90,220,255,.55);border-left:5px solid #5ce1ff;
      padding:12px 22px 14px;border-radius:6px;color:#e9f7ff;font-family:${FONT};
      box-shadow:0 0 24px rgba(60,200,255,.25);opacity:0;transition:opacity .5s}
    #cap.on{opacity:1}
    #cap .k{font-size:13px;letter-spacing:.2em;color:#5ce1ff;margin-bottom:4px}
    #cap .t{font-size:25px;font-weight:bold;line-height:1.35}
    #cap .d{font-size:17px;color:#bfe3f2;margin-top:6px;line-height:1.5}
    #title{position:fixed;inset:0;z-index:99998;display:flex;flex-direction:column;align-items:center;justify-content:center;
      background:radial-gradient(ellipse at center,rgba(0,10,25,.55),rgba(0,5,15,.85));color:#e9f7ff;
      font-family:${FONT};opacity:0;transition:opacity .8s;pointer-events:none}
    #title.on{opacity:1}
    #title .a{font-size:60px;font-weight:bold;letter-spacing:.12em;color:#7fe9ff;text-shadow:0 0 22px rgba(80,220,255,.8)}
    #title .b{font-size:24px;margin-top:14px;color:#d6f3ff}
    #title .c{font-size:15px;margin-top:22px;color:#8fb8cc;letter-spacing:.1em}` });
  await pg.evaluate(() => {
    const c = document.createElement('div'); c.id = 'cap'; c.innerHTML = '<div class="k"></div><div class="t"></div><div class="d"></div>';
    document.body.appendChild(c);
    const t = document.createElement('div'); t.id = 'title'; t.innerHTML = '<div class="a"></div><div class="b"></div><div class="c"></div>';
    document.body.appendChild(t);
  });
  };
  await inject();
  const cap = async (k, t, d) => {
    mark(`CAP ${k} ${t}`);
    await pg.evaluate(([k, t, d]) => {
      const c = document.getElementById('cap');
      c.querySelector('.k').textContent = k; c.querySelector('.t').textContent = t; c.querySelector('.d').textContent = d || '';
      c.classList.add('on');
    }, [k, t, d]);
  };
  const capOff = () => pg.evaluate(() => document.getElementById('cap').classList.remove('on'));
  const title = (a, bb, c, on) => pg.evaluate(([a, bb, c, on]) => {
    const t = document.getElementById('title');
    t.querySelector('.a').textContent = a; t.querySelector('.b').textContent = bb; t.querySelector('.c').textContent = c;
    t.classList.toggle('on', on);
  }, [a, bb, c, on]);
  const mode = async id => { await pg.click('#' + id); await sleep(400); if (id === 'mLink') await pg.selectOption('#lInt', '10').catch(() => {}); };
  const closeResp = async () => { await pg.evaluate(() => { const x = document.getElementById('respX'); if (x) x.click(); }); };

  // ── 0. タイトル(起動演出の上に)
  await sleep(2500);
  await title(...L.open, true);
  await sleep(6500);
  await title('', '', '', false);

  // ── 1. NETWORK
  await cap(...L.net);
  await sleep(11000);

  // デモはラボを組むのに使い、組めたら止める。通信と障害はここから入れて字幕と合わせる
  for (let i = 0; i < 90; i++) { const st = await api('/api/demo/status'); if ((st.step || '').startsWith('通常運用')) break; await sleep(1000); }
  await api('/api/demo/stop', {});
  const IF0 = 'GigabitEthernet0/0/0', IF1 = 'GigabitEthernet0/0/1';
  let trafficOn = true;
  (async () => {
    let k = 0;
    while (trafficOn) {
      k++;
      await cli('demo-r1', `ping 10.200.103.1 repeat ${500 + 300 * (k % 3)} size 1400`);
      await cli('demo-r4', 'ping 10.200.12.2 repeat 40 size 200');
      await sleep(2500);
    }
  })();
  const c0 = Date.now();
  const at = async sec => { const w = c0 + sec * 1000 - Date.now(); if (w > 0) await sleep(w); };
  // ── 2. ROUTER LINKS
  await mode('mLink');
  await cap(...L.links);
  await at(16);
  // ── 3. リンク断
  await cli('demo-r4', 'configure terminal', `interface ${IF1}`, 'shutdown', 'end');
  mark('R3-R4 DOWN');
  await cap(...L.down);
  await at(31);
  // ── 4. OSPF
  await mode('mOspf');
  await cap(...L.ospf);
  await at(39);
  // ── 5. 復旧
  await mode('mLink');
  await cli('demo-r4', 'configure terminal', `interface ${IF1}`, 'no shutdown', 'end');
  mark('R3-R4 UP');
  await cap(...L.up);
  await at(48);
  // ── 6. フラップ
  await cap(...L.flap);
  for (let i = 0; i < 3; i++) {
    await cli('demo-r1', 'configure terminal', `interface ${IF0}`, 'shutdown', 'end'); await sleep(1500);
    await cli('demo-r1', 'configure terminal', `interface ${IF0}`, 'no shutdown', 'end'); await sleep(1500);
  }
  mark('FLAP DONE');
  await at(62);
  trafficOn = false;
  await capOff();
  // ループの輪が見やすいよう、デモのルータを片付ける(前回の録画のスイッチも)
  for (const d of ['demo-r1', 'demo-r2', 'demo-r3', 'demo-r4'])
    await fetch(U + '/api/device/' + d, { method: 'DELETE' });
  await sleep(1500);

  // ── 7. L2 ループ: STP の無いスイッチ 3 台
  const X = Date.now().toString(36).slice(-4);
  const SW = [['lp1-' + X, 'CORE-SW1'], ['lp2-' + X, 'DIST-SW2'], ['lp3-' + X, 'ACC-SW3']];
  const [S1, S2, S3] = SW.map(x => x[0]);
  for (const [id, h] of SW) await api('/api/device', { id, type: 'catalyst', hostname: h });
  await api('/api/link', { a: S1, b: S2, iface_a: 'GigabitEthernet1/0/1', iface_b: 'GigabitEthernet1/0/1' });
  await api('/api/link', { a: S2, b: S3, iface_a: 'GigabitEthernet1/0/2', iface_b: 'GigabitEthernet1/0/1' });
  await pg.goto(U + '/cyber-view?view=links'); await inject(); await sleep(1500); await pg.selectOption('#lInt', '10').catch(() => {}); await sleep(2000);
  await cap(...L.loop1);
  await sleep(8000);
  await api('/api/link', { a: S3, b: S1, iface_a: 'GigabitEthernet1/0/2', iface_b: 'GigabitEthernet1/0/2' });
  mark('LOOP CLOSED');
  await sleep(2500); await closeResp();
  await cap(...L.loop2);
  await sleep(6000); await closeResp();
  await sleep(6000); await closeResp();
  // ── 8. MAC フラップ
  await cap(...L.macflap);
  for (let i = 0; i < 8; i++) { await sleep(2000); await closeResp(); }
  // ── 9. 止める
  await cli(S3, 'configure terminal', 'interface GigabitEthernet1/0/2', 'storm-control broadcast level 5', 'storm-control action shutdown', 'end');
  mark('STORM-CONTROL');
  await cap(...L.stop);
  for (let i = 0; i < 10; i++) { await sleep(2000); await closeResp(); }

  await capOff();
  // ── 終わり
  await mode('mNet');
  await capOff();
  await title(...L.close, true);
  await sleep(7000);
  mark('END');
  const v = pg.video();
  await ctx.close();
  console.log('VIDEO', await v.path());
  require('fs').writeFileSync(OUT + '/marks.txt', log.join('\n'));
  await b.close();
})();
