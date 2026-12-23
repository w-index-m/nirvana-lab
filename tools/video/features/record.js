// 実装機能の紹介動画の画面を録画する(build.py から呼ぶ)。node record.js <作業フォルダ> <リポジトリ> [--shots]
// --shots は録画せず、場面ごとの静止画(全部出た状態)を <作業フォルダ>/shot-*.png に書く
const { chromium } = require('playwright');
const fs = require('fs');
const [work, root, shots] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  const c = await b.newContext({ viewport: { width: 1280, height: 720 },
    ...(shots ? {} : { recordVideo: { dir: work, size: { width: 1280, height: 720 } } }) });
  const p = await c.newPage();
  p.on('pageerror', e => { console.error('PAGEERROR ' + e); process.exitCode = 1; });
  await p.goto('file://' + __dirname + '/page.html');
  const d = JSON.parse(fs.readFileSync(work + '/timeline.json', 'utf8'));
  const over = await p.evaluate(([d, r, k]) => setup(d, 'file://' + r + '/', 'file://' + k + '/'), [d, root, work]);
  if (over.length) console.log('はみ出し: ' + over.join(' '));
  if (shots) {
    await p.evaluate(() => document.getElementById('sync').remove());
    for (let i = 0; i < d.scenes.length; i++) {
      await p.evaluate(([i, n]) => at(i, n - 1), [i, d.scenes[i].lines.length]);
      await p.waitForTimeout(900);
      await p.screenshot({ path: `${work}/shot-${String(i).padStart(2, '0')}.png` });
    }
    return b.close();
  }
  await p.waitForTimeout(1500);
  await p.evaluate(() => play());
  const v = p.video();
  await c.close();
  console.log('VIDEO ' + await v.path());
  await b.close();
})();
