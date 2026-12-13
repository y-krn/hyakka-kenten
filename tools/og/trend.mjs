// きのう日本語版Wikipediaでよく読まれた記事どうしの対戦を、毎晩 ntfy に知らせる（話題に乗る投稿の下書き）
//   よく読まれた記事は Wikimedia の閲覧数ランキング（前日・日本時間の前日がまだなければその前の日）から取る
//   選ぶ記事は百科拳典に収録されているものだけ。除外の表・保留・ランダムに出さない記事・扱わない分類（NGc：事件・災害・病など）は使わない
//   訃報を避けるため、Wikidata に1年以内の死去の日付（P570）がある記事は使わない
//   話題になった理由は自動では分からないので、通知には「投稿する前に理由を確かめる」ための記事へのリンクを付ける（事件・炎上がらみなら見送る）
//   上位2つを対戦にし、ほかの候補も3つ添える。勝敗は書かない（予想させてから観戦してもらうため）
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC, CHROME（省略時はインストール済みの Chrome）
import { chromium } from 'playwright-core';

const SITE = process.env.SITE || 'https://hyakkakenten.com';
const NTFY = process.env.NTFY_TOPIC;
const UA = 'hyakkakenten-trend/1.0 (https://github.com/y-krn/hyakka-kenten)';
const DISC = '※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';
const jst = back => new Date(Date.now() + 9 * 3600e3 - back * 864e5).toISOString().slice(0, 10);

// 閲覧数ランキング（前日。まだ出ていなければ2日前）
let top = null;
for (const back of [1, 2]) {
  const day = jst(back);
  const r = await fetch(`https://wikimedia.org/api/rest_v1/metrics/pageviews/top/ja.wikipedia.org/all-access/${day.replace(/-/g, '/')}`, { headers: { 'User-Agent': UA } });
  if (r.ok) { top = { day, arts: (await r.json()).items[0].articles }; break; }
}
if (!top) { console.error('閲覧数ランキングが取れませんでした'); process.exit(1); }
const titles = top.arts.map(a => ({ t: a.article.replace(/_/g, ' '), v: a.views }))
  .filter(a => !/^(特別|Special|Wikipedia|ファイル|File|Category|カテゴリ|Portal|プロジェクト|Help|ヘルプ|ノート|利用者|Template):/.test(a.t) && a.t !== 'メインページ' && a.t !== '-').slice(0, 120);

// 百科拳典のページで、収録されているか・使ってよいかをページと同じ判定で見る
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' });
const page = await browser.newPage();
await page.goto(SITE + '/?nostat=1', { waitUntil: 'domcontentloaded' });
await page.waitForFunction(() => typeof loadTitle === 'function' && typeof VER !== 'undefined' && VER, null, { timeout: 60000 });
const ok = await page.evaluate(async list => {
  // 扱わない分類（ページのランダム選びの NGc と同じ中身。ページの中の定数は外から読めないので写す）
  const NG = /宗教|民族|人種|性的|犯罪|事件|戦争|紛争|兵器|武器|テロ|災害|病|死刑/;
  const get = async f => { try { return typeof f === 'function' ? (await f()) || [] : []; } catch (_) { return []; } };
  const ng = new Set([...(await get(typeof norandGet === 'function' ? norandGet : null)), ...(await get(typeof holdsGet === 'function' ? holdsGet : null))]);
  const blocked = i => (typeof BLOCK !== 'undefined' && BLOCK.has(i)) || (typeof NORAND !== 'undefined' && NORAND.has(F[i][1]));
  const out = [];
  for (const a of list) {
    let i = -1; try { i = await loadTitle(a.t); } catch (_) {}
    if (i < 0 || blocked(i) || ng.has(F[i][1])) continue;
    const c = ((typeof GEN !== 'undefined' && GEN[i]) || {}).c || ''; if (NG.test(c) || NG.test(F[i][1])) continue;
    out.push({ ...a, i, name: F[i][0], title: F[i][1], q: F[i][2], c });
  }
  return out;
}, titles);
await browser.close();

// 訃報を避ける：Wikidata に1年以内の死去の日付がある記事は使わない
const recentDeath = async q => {
  try { const j = await (await fetch(`https://www.wikidata.org/wiki/Special:EntityData/${q}.json`, { headers: { 'User-Agent': UA } })).json();
    const cl = (j.entities[q] || Object.values(j.entities)[0]).claims.P570 || [];
    return cl.some(s => { const t = s.mainsnak?.datavalue?.value?.time; if (!t) return false; const d = Date.parse(t.replace(/^\+/, '').replace(/-00/g, '-01')); return !isNaN(d) && Date.now() - d < 400 * 864e5; });
  } catch (_) { return true; }   // 確かめられないときは使わない
};
const picks = [];
for (const a of ok) { if (picks.length >= 5) break; if (await recentDeath(a.q)) { console.log('死去が新しいので外す:', a.title); continue; } picks.push(a); }
if (picks.length < 2) { console.log('使える記事が2つそろいませんでした。何もしません'); process.exit(0); }

const md = d => (+d.slice(5, 7)) + '月' + (+d.slice(8, 10)) + '日';
const [A, B] = picks;
const url = SITE + '/?a=' + encodeURIComponent(A.title) + '&b=' + encodeURIComponent(B.title);
const xlen = s => [...s].reduce((n, c) => n + (c.codePointAt(0) < 0x1100 ? 1 : 2), 0);
let lines = [`【百科拳典 きのうの話題の記事 ${md(top.day)}】`, `${A.name} vs ${B.name}`, '', 'きのうWikipediaでよく読まれた2つの記事が、事実だけで殴り合ったら？', '観戦（押すと結果が出ます）→ ' + url, '#百科拳典', DISC];
if (xlen(lines.join('\n').replace(url, '')) + 23 > 280) lines.splice(lines.length - 1, 1);   // 長すぎるときは注意書きを削る
const text = lines.join('\n');
const wp = t => 'https://ja.wikipedia.org/wiki/' + encodeURIComponent(t.replace(/ /g, '_'));
const msg = ['■投稿の本文', text, '',
  '■投稿する前に：2つの記事がなぜ話題か確かめてください（事件・訃報・炎上がらみなら見送る）',
  `・${A.title}（${A.views.toLocaleString()}回）${wp(A.title)}`, `・${B.title}（${B.views.toLocaleString()}回）${wp(B.title)}`, '',
  '■ほかの候補（入れ替えるとき用）', ...picks.slice(2).map(p => `・${p.title}（${p.views.toLocaleString()}回）`)].join('\n');
console.log(msg);
if (!NTFY) { console.log('NTFY_TOPIC がないので、通知は送りません'); process.exit(0); }
const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
  topic: NTFY, title: `話題の記事対決：${A.name} vs ${B.name}`, message: msg, tags: ['fire'],
  actions: [{ action: 'view', label: '𝕏で投稿', url: 'https://x.com/intent/post?text=' + encodeURIComponent(text) },
    { action: 'view', label: A.name.slice(0, 12) + 'の記事', url: wp(A.title) }, { action: 'view', label: B.name.slice(0, 12) + 'の記事', url: wp(B.title) }] }) });
console.log('通知', r.status);
