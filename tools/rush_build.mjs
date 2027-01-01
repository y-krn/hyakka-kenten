// 勝ち抜き戦（2027-01-01 試作）の、日替わりの相手の並びを作る。stat_build.mjs のあとに動かす
//   node tools/rush_build.mjs <data の置き場所>
//   出すもの：data/r/<0〜119>.json.gz  {l:[[記事名, 一言, ジャンル, 出す名前（記事名と違うときだけ）], …], rec:{記事名:配布データの記事}, fx:{記事名:直し}}
//     1日ぶんの相手（50記事）を1つのファイルにまとめる。画面もサーバーも、これを1回読むだけで全部の試合を計算できる
//     番号は 2027-01-01 からの日数を120で割った余り。だから、その日は全員が同じ並びになる
//   並べ方：ジャンルごとの山札を順に配り、身近なもの → 生きもの・乗りもの → 人・城・山 → 天体 と、だんだん大きな相手が多くなるようにする（きっちりではなく、ばらつかせる）。同じジャンルは続けない
import fs from 'fs'; import zlib from 'zlib'; import path from 'path'; import { fileURLToPath } from 'url';
const DAYS = 120, N = 50, dir = process.argv[2]; if (!dir) throw new Error('data の置き場所を指定してください');
const here = path.dirname(fileURLToPath(import.meta.url)), J = f => JSON.parse(fs.readFileSync(path.join(dir, f))), gz = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir, f))));
const TIER = { 体: 0, 言: 0, 食: 0, 道: 0, 草: 0, 遊: .1, 珍: .3, 生: .35, 作: .4, 乗: .45, 美: .5, 土: .5, 数: .5, 空: .5, 元: .6, 人: .7, 城: .7, 水: .7, 怪: .7, 山: .75, 戦: .75, 建: .8, 天: 1 };
const fnv = s => { let a = 0x811c9dc5; for (let k = 0; k < s.length; k++) a = Math.imul(a ^ s.charCodeAt(k), 0x01000193) >>> 0; return a; };   // 画面と同じ計算
const rnd = s => { let a = s >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const nb = J('meta.json').nb, ex0 = J('exclude.json'), ex = new Set(Array.isArray(ex0) ? ex0 : Object.keys(ex0)), B = {}, rec = {}, fx = {}, by = {}, no = [], seen = new Set();
for (const l of fs.readFileSync(path.join(here, 'rush.txt'), 'utf8').split('\n')) { if (!l || l[0] === '#') continue; const [g, w, x] = l.split('\t'); if (!(g in TIER)) throw new Error('知らないジャンル：' + g);
  for (const a of x.split('|')) { const [t, d] = a.split('='), k = fnv(t) % nb, r = (B[k] = B[k] || gz('a/' + k + '.json.gz'))[t]; if (seen.has(t)) throw new Error('重複：' + t); seen.add(t); if (!r || r.hold || ex.has(t)) { no.push(t); continue; }
    const c = { ...r }; delete c.rv; rec[t] = c; const f = J('fixa/' + fnv(t) % 256 + '.json')[t]; if (f) fx[t] = f; (by[g] = by[g] || []).push([t, w, g, ...(d ? [d] : [])]); } }
if (no.length) console.log('使えない記事', no.slice(0, 50).join('・')); if (no.length > 40) throw new Error('使えない記事が多すぎます');
const r = rnd(20270101), mix = L => L.map(x => [r(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]), gs = Object.keys(by), deck = {}, draw = (g, out) => { for (;;) { if (!deck[g] || !deck[g].length) deck[g] = mix(by[g]); const f = deck[g].pop(); if (!out.includes(f)) return f; } };
fs.mkdirSync(path.join(dir, 'r'), { recursive: true }); let bag = [], sz = 0;
for (let d = 0; d < DAYS; d++) { const out = []; while (out.length < N) { if (!bag.length) bag = mix(gs); out.push(draw(bag.pop(), out)); }
  const s = out.map(f => [TIER[f[2]] * .6 + r(), f]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
  for (let k = 1; k < N; k++) if (s[k][2] === s[k - 1][2]) { const j = s.findIndex((f, q) => q > k && f[2] !== s[k][2]); if (j > 0) [s[k], s[j]] = [s[j], s[k]]; }
  const b = zlib.gzipSync(JSON.stringify({ l: s, rec: Object.fromEntries(s.map(f => [f[0], rec[f[0]]])), fx: Object.fromEntries(s.filter(f => fx[f[0]]).map(f => [f[0], fx[f[0]]])) }), { level: 9 }); sz += b.length; fs.writeFileSync(path.join(dir, 'r', d + '.json.gz'), b); }
console.log('勝ち抜き戦の相手', seen.size - no.length, '記事', gs.length, 'ジャンル', DAYS, '日ぶん、1日平均', Math.round(sz / DAYS / 1024), 'KB');
