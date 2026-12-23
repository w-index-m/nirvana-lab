// index.src.html の /*ENGINE*/ に engine.js を埋め込み、1ファイルの index.html を作る
// 使い方: node tools/mini-eve-ng/build.js
const fs = require('fs'), path = require('path');
const dir = __dirname;
const src = fs.readFileSync(path.join(dir, 'index.src.html'), 'utf8');
const eng = fs.readFileSync(path.join(dir, 'engine.js'), 'utf8');
if (!src.includes('/*ENGINE*/')) throw new Error('index.src.html に /*ENGINE*/ がありません');
fs.writeFileSync(path.join(dir, 'index.html'), src.replace('/*ENGINE*/', () => eng));
console.log('index.html を作りました');
