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
//   A：記事の冒頭が「別の県の出身・所在」と書いている（事実の誤りの見込みが高い）
//   B：人物以外で、冒頭に県名も所在地の名前も出てこない（どこにでもある題材の見込み。例：落雁・香典）
//   C：人物で、冒頭に出身の記述がない（確かめようがないので、数だけ出す）
const PREFS = Object.keys(R), short = p => p === '北海道' ? '北海道' : p.replace(/[都府県]$/, '');
const PRE = new RegExp('(' + PREFS.join('|') + ')[^。、]{0,14}?(出身|生まれ|に生まれ|出生)', 'g');
const A = [], B = [], Cn = { n: 0 };
const lead = w => w.ex.replace(/\s+/g, ' ').slice(0, 100);
for (const [p, c, rk, t] of items) {
  const w = W[t]; if (!w) { A.push([p, c, rk, t, '記事が見つからない', '']); continue; }
  const cl = C[w.q] || { p19: [], loc: [] }, src = (c === '人物' ? cl.p19 : cl.loc).map(x => L[x]).filter(Boolean).map(s => s.replace(/\s*\(.*\)$/, ''));
  const has = [p, short(p), ...src].filter(s => s && s.length >= 2).some(k => w.ex.includes(k));
  if (c === '人物') {
    const born = [...w.ex.matchAll(PRE)].map(m => m[1]);
    if (born.length && !born.includes(p)) A.push([p, c, rk, t, '冒頭では「' + [...new Set(born)].join('・') + '」の出身。Wikidataの出生地：' + (src.join('・') || 'なし'), lead(w)]);
    else if (!has) Cn.n++;
    continue;
  }
  if (has) continue;
  const other = PREFS.filter(x => x !== p && (w.ex.includes(x)));
  if (other.length) A.push([p, c, rk, t, '冒頭では「' + other.join('・') + '」。Wikidataの所在地：' + (src.join('・') || 'なし'), lead(w)]);
  else B.push([p, c, rk, t, 'Wikidataの所在地：' + (src.join('・') || 'なし'), lead(w)]);
}
const tbl = X => ['| 県 | 種類 | 順位 | 代表 | 食い違い | 記事の冒頭 |', '|---|---|---|---|---|---|', ...X.map(b => '| ' + b.map(x => String(x).replace(/\|/g, '／')).join(' | ') + ' |')].join('\n');
const out = [`# 県の代表の確認（調べた ${items.length} 件、各県・各種類の上位 ${TOP}）`, '',
  `## A. 別の県と書かれている（${A.length} 件）：事実の誤りの見込みが高い。外す候補`, '', tbl(A), '',
  `## B. 県と結び付かない題材（${B.length} 件）：どこにでもある料理・妖怪・生き物など。代表らしくないものを外す候補`, '', tbl(B), '',
  `## C. 人物で、冒頭に出身の記述がないもの：${Cn.n} 件（出身はWikidataのとおりとみなす）`].join('\n');
console.log(out);
if (process.env.GITHUB_STEP_SUMMARY) (await import('node:fs')).appendFileSync(process.env.GITHUB_STEP_SUMMARY, out + '\n');
if (W['和田毅']) console.log('\n（確認用）和田毅：', lead(W['和田毅']), C[W['和田毅'].q] && C[W['和田毅'].q].p19.map(x => L[x]));
