// 特集（data/sp.json）の試合ごとの共有画像を作る。試合のURL（?a=&b=）を𝕏などに貼ったときに出る絵になる
//   今日の一戦の画像（today.html）と同じ形で、見出しを「Wikipedia M-1」、日付の欄を回戦名にする。結果は載せない
//   技の並びと記事の短い説明は、実際のページを開いて、ページと同じ計算と同じ説明（Wikipedia の短い説明）で決める
//   英字だけの名前は単語の途中で折り返さず、文字を小さくして1行に収める（today.html）
//   環境変数: SITE（既定 https://hyakkakenten.com）, OUT（書き出す場所。既定 ../../data/sp/og）, ONLY（特集のidで絞る。省略で全部）, CHROME
//   できるファイル: <特集のid>-<試合の番号>.jpg（番号は sp.json の m の並び。0から）。すでにあるファイルは作り直さない（FORCE=1 で作り直す）
import { chromium } from 'playwright-core';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const SITE = process.env.SITE || 'https://hyakkakenten.com';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = process.env.OUT || path.join(HERE, '../../data/sp/og');
const SP = JSON.parse(fs.readFileSync(path.join(HERE, '../../data/sp.json'), 'utf8'));
fs.mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' });
const page = await browser.newPage();
await page.goto(SITE + '/?nostat=1', { waitUntil: 'domcontentloaded' });
await page.waitForFunction(() => typeof loadTitle === 'function' && typeof pickMoves === 'function' && typeof F !== 'undefined', null, { timeout: 60000 });
const card = await browser.newPage({ viewport: { width: 1200, height: 630 } });
let made = 0;
for (const x of SP.list) {
  if (process.env.ONLY && x.id !== process.env.ONLY) continue;
  for (const [k, m] of x.m.entries()) {
    const f = path.join(OUT, `${x.id}-${k}.jpg`);
    if (fs.existsSync(f) && !process.env.FORCE) continue;
    const M = await page.evaluate(async ({ m, kh }) => {
      const desc = async t => { try { const d = await fetch('https://ja.wikipedia.org/api/rest_v1/page/summary/' + encodeURIComponent(t.replace(/ /g, '_')), { headers: { 'Api-User-Agent': 'hyakka-kenten (+https://github.com/y-krn)' } }).then(r => r.ok ? r.json() : null);
        let h = ((d && d.description) || '').trim(); if (h.length > 42) h = h.slice(0, 40) + '…'; return h; } catch (_) { return ''; } };
      const a = await loadTitle(m.a), b = await loadTitle(m.b); if (a < 0 || b < 0) return null;
      const mv = (p, q) => { try { return [...new Set(pickMoves(p, q).map(z => z[8] || z[1]))]; } catch (_) { return []; } };
      return { a: { name: m.na || F[a][0], title: F[a][1], q: await desc(F[a][1]), mv: mv(a, b) }, b: { name: m.nb || F[b][0], title: F[b][1], q: await desc(F[b][1]), mv: mv(b, a) },
        ra: kh ? '紅組' : '', rb: kh ? '白組' : '' };
    }, { m, kh: x.kind === 'kh' });
    if (!M) { console.error('記事が読めない', x.id, k, m.a, m.b); continue; }
    M.ttl = x.title; M.dtx = m.r; M.day = m.d; M.kh = x.kind === 'kh';   // 紅白は左を紅、右を白の色にする
    await card.goto('file://' + path.join(HERE, 'today.html'));
    await card.evaluate(z => window.draw(z), M);
    await card.waitForSelector('body[data-ready]'); await card.waitForTimeout(150);
    fs.writeFileSync(f, await card.screenshot({ type: 'jpeg', quality: 86 }));
    console.log('作った', path.basename(f), M.a.name, 'vs', M.b.name); made++;
  }
}
await browser.close();
console.log('作った画像', made, '枚');
