// 百科ダンジョンのお題から、決戦で勝てる相棒がいない道を外す（配布データを作るときに、tools/links_build.py か links_reuse.py のあとで）
//   使い方: node tools/dg_win.mjs worker/src/engine.mjs data
//   残す道：入口の記事は目的地に負け、最短の道の途中の記事のどれかは目的地に勝つ（ページの dg2Puzzle と同じ条件）
//     試合は毎回同じ結果になるので、ここで勝てた記事を相棒に選べば、遊ぶ人も必ず勝てる
//   ページは各入口の候補を前から試して、最初に条件に合う道を使う。前もって外しておけば、ページは1本目で決まる（記事の読み込みが減る）
//   今日までのお題は変えない（遊んでいる途中の人がいる）。明日からのお題だけ外す
//   外した結果、その日のお題が1本も残らないときは、その日を外す前のままにして知らせる（ページは「今日のお題を用意できませんでした」になる）
import fs from 'fs';
import path from 'path';
const [, , ENG, DATA] = process.argv;
const E = await import(path.resolve(ENG));
const J = f => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf8'));
const meta = J('meta.json');
// ページと同じ読み方で、配布データのファイルを手元から読む
const local = async u => {
  const p = path.join(DATA, u.replace(/^.*?\/data\//, '').replace(/\?.*$/, ''));
  try { return new Response(fs.readFileSync(p)); } catch (_) { return new Response('', { status: 404 }); }
};
E.setup({ base: 'https://local/data/', fetch: local, nb: meta.nb, ver: meta.build || meta.asof, excl: J('exclude.json') });
const NOR = new Set(J('norand.json'));
const day0 = new Date(Date.now() + 9 * 3600e3);
const tomorrow = new Date(day0.getTime() + 86400e3).toISOString().slice(0, 10);
const IDS = new Map();
const id = async t => { if (!IDS.has(t)) IDS.set(t, await E.loadOne(t).catch(() => -1)); return IDS.get(t); };
const usable = async t => { const i = await id(t); return i >= 0 && !E.info(i).blocked ? i : -1; };
const wins = (i, g) => E.verdict(i, g).w === E.info(i).title;
let days = 0, paths = 0, kept = 0, empty = [];
const first = [];
for (const f of fs.readdirSync(path.join(DATA, 'dg')).sort()) {
  const m = J('dg/' + f);
  for (const d of Object.keys(m).sort()) {
    if (d < tomorrow) continue;
    days++;
    const out = [];
    for (const o of m[d]) {
      const i0 = await usable(o.s);
      if (i0 < 0 || NOR.has(o.s)) { paths += o.g.length; continue; }
      const g = [];
      for (const p of o.g) {
        paths++;
        const xs = []; for (const t of p) xs.push(await usable(t));
        if (xs.some(x => x < 0)) continue;
        const gi = xs.at(-1);
        if (wins(i0, gi)) continue;   // 入口のままで勝ててしまう
        const w = xs.slice(1, -1).filter(i => wins(i, gi));
        if (!w.length) continue;      // 道の途中に勝てる記事がない
        g.push(p); kept++;
        if (out.length === 0 && g.length === 1) first.push([d, p, w.map(i => E.info(i).title)]);
      }
      if (g.length) out.push({ ...o, g });
    }
    if (out.length) m[d] = out; else empty.push(d);
  }
  fs.writeFileSync(path.join(DATA, 'dg', f), JSON.stringify(m));
}
console.log(`明日（${tomorrow}）からの ${days} 日、道 ${paths} 本のうち、勝てる相棒がいる道 ${kept} 本を残した（${(kept / Math.max(1, paths) * 100).toFixed(1)}%）`);
if (empty.length) console.log(`::warning::勝てる相棒がいる道が1本もない日（外す前のまま。ページではお題が出ない）: ${empty.join(' ')}`);
console.log('## 向こう30日分のお題（入口 → 目的地。かっこは勝てる相棒）');
for (const [d, p, w] of first.slice(0, 30)) console.log(d, p[0], '→', p.at(-1), `（${w.join('・')}）`);
