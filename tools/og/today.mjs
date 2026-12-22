// きのうの一戦の結果の投稿文を ntfy に知らせる。GitHub Actions から毎朝動かす（投稿ボタンを押すのは本人）
//   12/24 から投票をやめて、きのうの結果の1通だけにした（𝕏では投票より結果の投稿のほうが、サイトへのリンクを押されていたため）。今日の一戦の投稿は today_post.mjs が別に知らせる
//   「𝕏を開く」ひと押しで、本文とURLが入った投稿画面が開く。きのうの組み合わせの画像も添えるので、付けたいときだけ使う
//   組み合わせはページと同じ計算で決めたいので、実際のページをブラウザで開いて、ページの todayPair() を呼ぶ
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC, CHROME（省略時はインストール済みの Chrome）
//   ページに「今日の一戦」がまだないとき（公開前）は、何もしない
import { chromium } from 'playwright-core';

const SITE = process.env.SITE || 'https://hyakkakenten.com';
const NTFY = process.env.NTFY_TOPIC;
const DISC = '※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' });
const page = await browser.newPage();
await page.goto(SITE + '/', { waitUntil: 'domcontentloaded' });
// 「今日の一戦」の枠は、組み合わせが決まる前から「準備中」として出ているので、枠ではなく組み合わせ（TD）が決まるのを待つ
if (!(await page.$('#today'))) { console.log('このページには「今日の一戦」がありません（公開前？）。何もしません'); await browser.close(); process.exit(0); }
const ok = await page.waitForFunction(() => typeof TD !== 'undefined' && TD && TD.day, null, { timeout: 60000 }).then(() => true).catch(() => false);
if (!ok) { console.error('今日の一戦の組み合わせが決まりませんでした（ページの読み込みに失敗？）'); await browser.close(); process.exit(1); }
const td = await page.evaluate(() => ({ day: TD.day }));
// きのうの一戦（ページと同じ計算で組み合わせを出し、勝敗を出す）
const yd = await page.evaluate(async day => { try { const p = await todayPair(day); if (!p) return null; const r = analyze(p.a, p.b, true).r;
  return { day, a: F[p.a][0], b: F[p.b][0], w: r.w === null ? null : F[r.w][0] }; } catch (_) { return null; } },
  new Date(Date.parse(td.day + 'T00:00:00+09:00') - 864e5 + 9 * 3600e3).toISOString().slice(0, 10));
await browser.close();

const md = d => (+d.slice(5, 7)) + '月' + (+d.slice(8, 10)) + '日';
const enc = s => encodeURIComponent(s).replace(/[()!'*]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());   // 括弧も符号にする（𝕏がURLの終わりの「)」を切り離さないように）
// 𝕏の文字数（日本語などは2、URLは23として、280まで）
const xlen = s => [...s.replace(/https?:\/\/\S+/g, 'x'.repeat(23))].reduce((n, c) => n + (c.codePointAt(0) < 0x1100 ? 1 : 2), 0);
if (!yd) { console.error('きのうの一戦の結果を出せませんでした'); process.exit(1); }
const url = SITE + '/?a=' + enc(yd.a) + '&b=' + enc(yd.b);
const lines = [`【きのうの結果】百科拳典 今日の一戦 ${md(yd.day)}`, `${yd.a} vs ${yd.b} → ${yd.w ? yd.w + 'の勝ち' : '引き分け'}`, '', 'この結果、予想どおり？', `試合を見る → ${url}`, '#百科拳典', DISC];
if (xlen(lines.join('\n')) > 280) lines.pop();   // 長すぎるときは、ことわり書きを外す（ページにも書いてある）
const msg = lines.join('\n');
console.log(`（${xlen(msg)}/280）`);
console.log(msg);
if (!NTFY) { console.log('NTFY_TOPIC がないので、通知は送りません'); process.exit(0); }
const intent = 'https://x.com/intent/post?text=' + encodeURIComponent(msg);
const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
  topic: NTFY, title: `きのうの一戦の結果：${yd.a} vs ${yd.b}`, message: msg, tags: ['crossed_swords'],
  click: intent, attach: SITE + '/og/t/' + yd.day + '.jpg', filename: 'hyakkakenten-today-' + yd.day + '.jpg',
  actions: [{ action: 'view', label: '𝕏を開く（本文入り）', url: intent, clear: true }, { action: 'view', label: '試合を見る', url }] }) });
console.log('通知', r.status);
if (!r.ok) process.exitCode = 1;
