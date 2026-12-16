// 特集（data/sp.json）の試合ごとの「結果」の共有画像を作る。結果の投稿に貼る試合のURL（?a=&b=&res=1）の共有カードに出る絵になる
//   実際のページ（?nostat=1 で数えない）を開いて試合を最後まで進め、結果の欄の上の部分（勝者・決め手・2つの記事の比較）を 1200×630 で写す
//   その日の試合の投稿（結果を書かない）には使わない。勝敗がついた試合（w がある、または引き分け）だけ作る。不戦勝は作らない
//   環境変数: SITE（既定 https://hyakkakenten.com）, OUT（書き出す場所。既定 ../../data/sp/res）, ONLY（特集のid）, FORCE（1 で作り直す）, CHROME
//   できるファイル: <特集のid>-<試合の番号>.jpg（番号は sp.json の m の並び。0から）
import { chromium } from 'playwright-core';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const SITE = process.env.SITE || 'https://hyakkakenten.com';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = process.env.OUT || path.join(HERE, '../../data/sp/res');
const SP = JSON.parse(fs.readFileSync(path.join(HERE, '../../data/sp.json'), 'utf8'));
fs.mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' });
const enc = s => encodeURIComponent(s);
let made = 0;
for (const x of SP.list) {
  if (process.env.ONLY && x.id !== process.env.ONLY) continue;
  for (const [k, m] of x.m.entries()) {
    if (m.bye || m.w === undefined) continue;
    const f = path.join(OUT, `${x.id}-${k}.jpg`);
    if (fs.existsSync(f) && !process.env.FORCE) continue;
    const page = await browser.newPage({ viewport: { width: 600, height: 1000 }, deviceScaleFactor: 2 });
    try {
      await page.goto(`${SITE}/?a=${enc(m.a)}&b=${enc(m.b)}&nostat=1`, { waitUntil: 'domcontentloaded' });
      await page.waitForSelector('#skip', { timeout: 60000 }); await page.click('#skip');
      await page.waitForSelector('#res .result', { timeout: 30000 });
      await page.evaluate(() => { document.querySelectorAll('.plnew,.tdnote,.tdnsh,.reshold,.achtoast,.toast').forEach(e => e.remove()); const r = document.getElementById('res'); if (r) r.hidden = false; });
      await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(400);
      const el = await page.$('#res .result'), b = await el.boundingBox();
      await page.screenshot({ path: f, type: 'jpeg', quality: 88, clip: { x: b.x, y: b.y, width: b.width, height: Math.min(b.height, b.width * 630 / 1200) } });
      made++; console.log('作った', path.basename(f), m.a, 'vs', m.b);
    } catch (e) { console.error('作れない', x.id, k, m.a, m.b, String(e).slice(0, 160)); }
    await page.close();
  }
}
await browser.close();
console.log('新しい結果の画像', made, '枚');
