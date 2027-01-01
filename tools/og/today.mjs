// 今日の一戦の「投票の形」を ntfy に知らせる。GitHub Actions（today.yml）から手動で動かす（毎朝の通知は 12/24 の分からやめた。毎朝の投稿は today_post.mjs）
//   12/6 から「投票」の形：通知に、投票の本文・選択肢2つ・期間を出す（𝕏の投票は投稿画面の作成リンクでは作れないので、本文を写して手で作る）
//   投票を投稿したら、その投稿の返信に「観戦はこちら＋URL」を貼る（URLの共有カードに今日の画像が出る。作成リンクでは返信先を指定できないので、文を写して貼る）
//   ボタン：①𝕏を開く（投票を作る） ②ページを見る ③これまでの形（画像つき1投稿）で出す
//   きのうの一戦の結果の文も添える（きのうの投票の投稿に返信する用）
//   組み合わせはページと同じ計算で決めたいので、実際のページをブラウザで開いて、ページの todayPair() を呼ぶ
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC, CHROME（省略時はインストール済みの Chrome）
//   ページに「今日の一戦」がまだないとき（公開前）は、何もしない
import { chromium } from 'playwright-core';

const SITE = process.env.SITE || 'https://hyakkakenten.com';
const NTFY = process.env.NTFY_TOPIC;
const DISC = '※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';

const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' });
const page = await browser.newPage();
await page.goto(SITE + '/?today=1', { waitUntil: 'domcontentloaded' });
// 「今日の一戦」の枠は、組み合わせが決まる前から「準備中」として出ているので、枠ではなく組み合わせ（TD）が決まるのを待つ
if (!(await page.$('#today'))) { console.log('このページには「今日の一戦」がありません（公開前？）。何もしません'); await browser.close(); process.exit(0); }
const ok = await page.waitForFunction(() => typeof TD !== 'undefined' && TD && TD.day, null, { timeout: 60000 }).then(() => true).catch(() => false);
if (!ok) { console.error('今日の一戦の組み合わせが決まりませんでした（ページの読み込みに失敗？）'); await browser.close(); process.exit(1); }
const td = await page.evaluate(() => ({ day: TD.day, a: F[TD.a][0], b: F[TD.b][0] }));
// きのうの一戦（ページと同じ計算で組み合わせを出し、勝敗を出す）
const yd = await page.evaluate(async day => { try { const p = await todayPair(day); if (!p) return null; const r = analyze(p.a, p.b, true).r;
  return { day, a: F[p.a][0], b: F[p.b][0], w: r.w === null ? null : F[r.w][0] }; } catch (_) { return null; } },
  new Date(Date.parse(td.day + 'T00:00:00+09:00') - 864e5 + 9 * 3600e3).toISOString().slice(0, 10));
await browser.close();

const md = d => (+d.slice(5, 7)) + '月' + (+d.slice(8, 10)) + '日';
const url = SITE + '/?today=1&d=' + td.day;   // 日付つき（共有カードの画像が日付ごとなので）
const xlen = s => [...s].reduce((n, c) => n + (c.codePointAt(0) < 0x1100 ? 1 : 2), 0);   // Xの文字数の数え方（URLは別に23）
let lines = [`【百科拳典 今日の一戦 ${md(td.day)}】`, `${td.a} vs ${td.b}`, '人気の記事に、ランダムに選ばれた記事が挑む。どっちが勝つ？ 予想してから観戦しよう', '#百科拳典', DISC];
if (xlen(lines.join('\n')) > 280 - 24) lines.splice(2, 1);   // 長すぎるときは、説明の行を削る
const text = lines.join('\n');
// 投票の形
const cut = t => [...t].length > 25 ? [...t].slice(0, 24).join('') + '…' : t;   // 選択肢は25字まで
const poll = [`【百科拳典 今日の一戦 ${md(td.day)}】`, `${td.a} vs ${td.b}`, '', 'Wikipediaの記事どうしが事実だけで殴り合ったら、勝つのはどっち？', '#百科拳典'].join('\n');
const reply = '観戦はこちら（押すと結果が出ます）\n' + url + '\n' + DISC;
const yres = yd ? `きのう（${md(yd.day)}）の結果：${yd.w ? yd.w + 'の勝ち' : '引き分け'}（${yd.a} vs ${yd.b}）。予想は当たりましたか？` : '';
const msg = ['■投票の本文', poll, '', '■選択肢（期間 1日）', '1. ' + cut(td.a), '2. ' + cut(td.b), '', '■投票の投稿への返信', reply, ...(yres ? ['', '■きのうの投票の投稿への返信', yres] : [])].join('\n');
console.log(msg);
if (!NTFY) { console.log('NTFY_TOPIC がないので、通知は送りません'); process.exit(0); }
const intent = 'https://x.com/intent/post?text=' + encodeURIComponent(text) + '&url=' + encodeURIComponent(url);
const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
  topic: NTFY, title: `今日の一戦（投票）：${td.a} vs ${td.b}`, message: msg, tags: ['crossed_swords'],
  click: 'https://x.com/compose/post', attach: SITE + '/og/t/' + td.day + '.jpg', filename: 'hyakkakenten-today-' + td.day + '.jpg',
  actions: [{ action: 'view', label: '𝕏を開く（投票）', url: 'https://x.com/compose/post' }, { action: 'view', label: 'ページを見る', url }, { action: 'view', label: '画像つき1投稿', url: intent, clear: true }] }) });
console.log('通知', r.status);
