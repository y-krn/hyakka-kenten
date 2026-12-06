// 県の代表（data/pref/roster.json）の「事実の誤り」を探す。GitHub Actions の流れ「県の代表を確かめる」から動かす
//   代表は Wikidata の出生地（人物）・所在地（ほか）から県を決めている。その県が、Wikipedia の記事の冒頭に出てくるかを突き合わせ、出てこないものを一覧にする
//   出てくるかの判定：記事の冒頭（導入部の文）に、県名（「県」を除いた形も）か、Wikidata の出生地・所在地の名前（市町村など）があれば「合っている」とみなす
//   調べる数：各県・各種類の上位 TOP 件（既定 6。ダービーの相手は上位3、自分の候補は上位6から出すため）
//   環境変数: SITE（roster.json を読むサイト。既定 https://hyakkakenten.com）, TOP
//   出力: 食い違いの一覧（GitHub の実行結果の「Summary」にも出す）。data/pref/fix.json の drop に入れる候補
const SITE = process.env.SITE || 'https://hyakkakenten.com', TOP = +(process.env.TOP || 6);
const UA = { 'User-Agent': 'hyakka-kenten pref-check (+https://github.com/y-krn/hyakka-kenten)' };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function get(u) { for (let k = 0; k < 5; k++) { const r = await fetch(u, { headers: UA }); if (r.ok) return r.json(); await sleep(2000 * (k + 1)); } throw new Error('読めない ' + u); }
const R = await get(SITE + '/data/pref/roster.json?v=' + Date.now());
const items = [];   // [県, 種類, 順位, 記事名]
for (const [p, cats] of Object.entries(R)) for (const [c, L] of Object.entries(cats)) L.slice(0, TOP).forEach((t, i) => items.push([p, c, i + 1, t]));
console.error('調べる代表', items.length);
const titles = [...new Set(items.map(x => x[3]))];
// 1) Wikipedia：導入部の文（20件ずつ）と Wikidata の番号
const W = {};
for (let i = 0; i < titles.length; i += 20) {
  const ch = titles.slice(i, i + 20);
  const j = await get('https://ja.wikipedia.org/w/api.php?action=query&format=json&formatversion=2&redirects=1&prop=extracts|pageprops&exintro=1&explaintext=1&exlimit=20&ppprop=wikibase_item&titles=' + encodeURIComponent(ch.join('|')));
  const back = {}; for (const r of (j.query.redirects || [])) back[r.to] = r.from; for (const r of (j.query.normalized || [])) back[r.to] = r.from;
  for (const pg of j.query.pages || []) { let t = pg.title; while (back[t] && !ch.includes(t)) t = back[t]; W[t] = { ex: (pg.extract || '').slice(0, 1500), q: pg.pageprops && pg.pageprops.wikibase_item }; }
  await sleep(300);
}
// 2) Wikidata：出生地（P19）・所在地（P131・P276）の項目と、その名前
const Q = [...new Set(Object.values(W).map(w => w.q).filter(Boolean))], C = {}, need = new Set();
for (let i = 0; i < Q.length; i += 50) {
  const j = await get('https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=claims&ids=' + Q.slice(i, i + 50).join('|'));
  for (const [q, e] of Object.entries(j.entities || {})) { const ids = p => ((e.claims || {})[p] || []).map(s => s.mainsnak && s.mainsnak.datavalue && s.mainsnak.datavalue.value && s.mainsnak.datavalue.value.id).filter(Boolean);
    C[q] = { p19: ids('P19'), loc: [...ids('P131'), ...ids('P276')] }; [...C[q].p19, ...C[q].loc].forEach(x => need.add(x)); }
  await sleep(300);
}
const L = {}, NQ = [...need];
for (let i = 0; i < NQ.length; i += 50) {
  const j = await get('https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=labels&languages=ja&ids=' + NQ.slice(i, i + 50).join('|'));
  for (const [q, e] of Object.entries(j.entities || {})) L[q] = ((e.labels || {}).ja || {}).value || '';
  await sleep(300);
}
// 3) 突き合わせ
const short = p => p === '北海道' ? '北海道' : p.replace(/[都府県]$/, '');
const bad = [];
for (const [p, c, rk, t] of items) {
  const w = W[t]; if (!w) { bad.push([p, c, rk, t, '記事が見つからない', '']); continue; }
  const cl = C[w.q] || { p19: [], loc: [] }, src = (c === '人物' ? cl.p19 : cl.loc).map(x => L[x]).filter(Boolean);
  const keys = [p, short(p), ...src.map(s => s.replace(/\s*\(.*\)$/, ''))].filter(s => s && s.length >= 2);
  if (keys.some(k => w.ex.includes(k))) continue;
  const lead = w.ex.replace(/\s+/g, ' ').slice(0, 90);
  bad.push([p, c, rk, t, (c === '人物' ? '出生地' : '所在地') + '：' + (src.join('・') || 'なし'), lead]);
}
const out = [`# 県の代表の食い違い（${bad.length} 件 ／ 調べた ${items.length} 件、各県・各種類の上位 ${TOP}）`, '',
  '記事の冒頭に、県名も Wikidata の出生地・所在地の名前も出てこないもの。外すなら data/pref/fix.json の drop に入れる', '',
  '| 県 | 種類 | 順位 | 代表 | Wikidata | 記事の冒頭 |', '|---|---|---|---|---|---|',
  ...bad.map(b => '| ' + b.map(x => String(x).replace(/\|/g, '／')).join(' | ') + ' |')].join('\n');
console.log(out);
if (process.env.GITHUB_STEP_SUMMARY) (await import('node:fs')).appendFileSync(process.env.GITHUB_STEP_SUMMARY, out + '\n');
