// 能力値を「記事そのもの」で決め、事実の珍しさを測って、配布データの記事に書き込む（2026-12-30 試作。2027-01-02 から本番も使う）
//   node tools/stat_build.mjs <data の置き場所> <quote_build.py の出力> <quote_build.py count の出力（なくてもよい）>    例：node tools/stat_build.mjs worker/public/data /tmp/quote/quote.json.gz /tmp/hcount/h.json.gz
//   f[3] … 能力値。体力＝本文の長さ、攻撃＝1年の閲覧数、防御＝記事の古さ（作成の年月）、速さ＝名前の短さ（音の数）
//          それぞれを順位（0〜1）に直し、合計をどの記事も同じ（モノは8段階ぶん、ほかは7.6段階ぶん）にそろえて配る。だから、書かれている量が多いだけでは強くならない
//          順位は、撮れるモノ（tools/shelf.txt・fine.txt）はモノどうし、ほかの記事は相手になる記事（tools/fields.txt と大物）の中で測る
//   sr … 事実の技の強さ {技の名前: 段階}。同じことが書かれた記事が10倍に増えるごとに1段階下がる（5−log10(記事の数)。1記事だけなら5）
//   sk … 必殺技 [技の名前, 強さ, 言葉が出てくる記事の数, 言葉]。sq … もとになった本文の一文 {t 一文, k 目立たせる言葉}
//          tools/quote_build.py が、自分の本文に出てくる事実の言葉から、Wikipedia全体でいちばん少ない記事にしか出てこないものを選ぶ。強さは 5−log10(記事の数)
//          一文がない記事だけは [技の名前, 強さ]。いちばん珍しい事実の技で、同じ珍しさなら、中身を語る事実（用途・特徴など）、呼び出す相手、数の順。強さは控えめにする
//   sb … 必殺技を除く3つの技の段階の合計
//   事実のないモノは、記事の本文から作った必殺技の表（tools/hissatsu.txt）を使う。技は f[7] に足し、sk を [技の名前, 珍しさ, 0, 事実] にして、本文の一文を sq {t 一文, k 目立たせる言葉} と sn（脚注）に入れる
//   om … 勝ちすぎる記事の重り（攻撃から引く数）。表は tools/omori.txt
//   自分と同じ名前のものを呼び出す事実（桃太郎の出演作「桃太郎」など）は外す
//   meta.json の build も変える（ブラウザに残っている古いデータと混ざらないように）
import fs from 'fs'; import zlib from 'zlib'; import path from 'path'; import { fileURLToPath } from 'url';
import { Worker, isMainThread, parentPort, workerData } from 'worker_threads';
const here = path.dirname(fileURLToPath(import.meta.url)), MARK = 's7', W = 4;
// 技の名前 → 種類は、画面の元（page_src.html）の MAP から読む
const MAPN = {}, KIND = {}; for (const m of fs.readFileSync(path.join(here, 'page_src.html'), 'utf8').matchAll(/^ (P\d+):\['([A-Z])','([^']+)'/gm)) { MAPN[m[1]] = m[3]; KIND[m[3]] = m[2]; }
const BOSS = ['富士山', '国際宇宙ステーション', '太陽の塔', '太平洋', 'アポロ計画', 'スペースシャトル', '明石海峡大橋', 'バチカン宮殿', '太陽', 'ストーンヘンジ', 'サターンV', '東京都', 'ギザの大ピラミッド', '木星', 'サハラ砂漠', 'コロッセオ', '東京ドーム', '青函トンネル', 'アンコール・ワット', 'ノイシュヴァンシュタイン城', '名古屋城', '桜島', '万里の長城', '月', 'ナイアガラの滝', '琵琶湖', 'タージ・マハル', '摩周湖'];
const rows = f => fs.readFileSync(path.join(here, f), 'utf8').split('\n').filter(l => l && l[0] !== '#').map(l => l.split('\t'));
const MONO = new Set([...rows('shelf.txt').flatMap(r => r[2].split('|')), ...rows('fine.txt').flatMap(r => r[1].split('|'))]);
const FOE = new Set([...rows('fields.txt').flatMap(r => r[3].split('|')), ...BOSS].filter(t => !MONO.has(t)));
const HW = new Map(rows('hissatsu.txt').map(r => [r[0], r])), HWR = +(process.env.HWR || 3);   // HWR：本文から作った必殺技の強さ。数える言葉がなければ一律。あれば、ほかの記事と同じ 5−log10(記事の数)。画面に出る記事の数と強さがずれると、勝った理由が読めなくなるので、手で作ったものだけ縮めたりしない
const OM = new Map(rows('omori.txt').map(r => [r[0], +r[1]]));   // 勝ちすぎる記事の重り
const read = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(f)).toString());
const qk = x => Array.isArray(x) ? x[2] || x[0] : x;
const bare = t => String(t).replace(/\s*[（(][^（）()]*[）)]$/, ''), lab = x => bare(Array.isArray(x) ? x[0] : x);
// 自分と同じ名前のものを指す事実を外す
function noSelf(r) { const me = bare(r.f[1]); if (r.ext) r.ext = r.ext.map(e => e[0] === '_m' ? e : [e[0], e[1], e[2].filter(x => lab(x) !== me)]).filter(e => e[0] === '_m' || e[2].length);
  r.f[7] = r.f[7].filter(m => !Array.isArray(m[7]) || !m[7].some(x => lab(x) === me)); }
// 記事に書かれた事実（技の名前と、同じ事実かどうかを見分ける鍵）
function facts(r) { const o = [], g = r.gen || {};
  for (const e of r.ext || []) if (e[0] !== '_m' && MAPN[e[0]]) o.push([MAPN[e[0]], e[2].map(x => e[0] + ':' + qk(x))]);
  for (const m of r.f[7]) if (Array.isArray(m[7])) o.push([m[1], m[7].map(x => 'R:' + x[2])]);
  if (g.c) o.push(['正体開示', ['C:' + g.c]]); if (g.job) o.push(['本業', ['J:' + g.job]]); if (g.loc) o.push(['地元召喚', ['L:' + g.loc[2]]]);
  return o; }
const NOAVG = new Set(['正体開示', '本業', '百科事典の権威']);   // 珍しさの平均には数えない（ほとんどの記事にあるもの・中身の事実ではないもの）
const FLAT = ['総力戦', '同族召喚', '百科事典の権威'];   // 数の多さだけの技は、どれも中くらいの強さにする
const dims = r => { const m = (r.ext || []).find(e => e[0] === '_m') || [], ct = (r.gen || {}).ct; return [Math.round((m[2] || 0) / 3), m[5] || 0, -(ct ? +ct.slice(0, 4) + (+ct.slice(5, 7) - 1) / 12 : 2015), -r.f[4]]; };
const pct = (a, v) => { let l = 0, h = a.length; while (l < h) { const m = l + h >> 1; if (a[m] < v) l = m + 1; else h = m; } let u = l; h = a.length; while (u < h) { const m = u + h >> 1; if (a[m] <= v) u = m + 1; else h = m; } return (l + u) / 2 / a.length; };
// 合計を保って配る。1つの上限は5で、あふれたぶんはほかへ回す
function deal(w, sum) { const t = w.map(() => 0); let left = sum, act = w.map((_, k) => k);
  while (act.length && left > 1e-6) { const s = act.reduce((a, k) => a + w[k], 0), over = act.filter(k => left * w[k] / s >= 5); if (!over.length) { act.forEach(k => t[k] = left * w[k] / s); break; } over.forEach(k => { t[k] = 5; left -= 5; }); act = act.filter(k => !over.includes(k)); }
  return t; }
const SBN = 9, RK = { K: 0, S: 1, H: 1, C: 2, L: 3, G: 3 }, rank = n => RK[KIND[n]] ?? 1, h = s => { let a = 0x811c9dc5; for (const c of s) a = Math.imul(a ^ c.codePointAt(0), 0x01000193) >>> 0; return a; };
const cl = x => Math.max(0, Math.min(5, x)), r2 = x => +x.toFixed(2);

if (isMainThread) {
  const dir = process.argv[2], qf = process.argv[3], hf = process.argv[4]; if (!dir || !qf) throw new Error('data の置き場所と、必殺技の一文のファイルを指定してください');
  const mf = path.join(dir, 'meta.json'), meta = JSON.parse(fs.readFileSync(mf)); if (String(meta.build).endsWith(MARK)) { console.log('書き込み済み'); process.exit(0); }
  const run = (mode, extra) => Promise.all(Array.from({ length: W }, (_, w) => new Promise((ok, ng) => { const k = new Worker(new URL(import.meta.url), { workerData: { mode, w, dir, nb: meta.nb, ...extra }, resourceLimits: { maxOldGenerationSizeMb: 3000 } }); k.on('message', ok); k.on('error', ng); })));
  const cnt = new Map(), ref = { mono: [[], [], [], []], foe: [[], [], [], []] };
  for (const m of await run('count')) { for (const [k, v] of m.c) cnt.set(k, (cnt.get(k) || 0) + v); for (const g of ['mono', 'foe']) for (const d of m[g]) d.forEach((v, j) => ref[g][j].push(v)); }
  for (const g of ['mono', 'foe']) ref[g].forEach(a => a.sort((x, y) => x - y));
  if (ref.mono[0].length < 1000 || ref.foe[0].length < 150) throw new Error('順位のもとになる記事が足りません：' + ref.mono[0].length + '・' + ref.foe[0].length);
  const n = (await run('write', { rare: new Map([...cnt].filter(x => x[1] > 1)), ref, qf, hf })).reduce((a, b) => a + b, 0);
  meta.build = meta.build + MARK; fs.writeFileSync(mf, JSON.stringify(meta));
  console.log('能力値と珍しさを書き込んだ記事', n, 'モノ', ref.mono[0].length, '相手', ref.foe[0].length, '事実の種類', cnt.size, 'build', meta.build);
} else {
  const { mode, w, dir, nb, rare, ref, qf, hf } = workerData, quote = mode === 'write' ? read(qf).q : {}, hc = mode === 'write' && hf ? read(hf) : {}; const c = new Map(), mono = [], foe = []; let n = 0;
  for (let b = w; b < nb; b += W) { const file = path.join(dir, 'a', b + '.json.gz'), o = read(file);
    for (const t in o) { const r = o[t]; n++; noSelf(r);
      if (mode === 'count') { for (const [, ks] of facts(r)) for (const k of ks) c.set(k, (c.get(k) || 0) + 1); if (MONO.has(t)) mono.push(dims(r)); else if (FOE.has(t)) foe.push(dims(r)); continue; }
      const R = MONO.has(t) ? ref.mono : ref.foe, g = deal(dims(r).map((v, j) => (.12 + pct(R[j], v)) ** 1.8), MONO.has(t) ? 8 : 7.6);
      r.f[3] = [86 + 7 * g[0], 24 + 2 * g[1], 7 + 3.3 * g[2], 10 + 4 * g[3]].map(Math.round);
      const sr = {}, av = {}; for (const [name, ks] of facts(r)) { const v = Math.max(...ks.map(k => cl(5 - Math.log10(rare.get(k) || 1)))); sr[name] = Math.max(sr[name] || 1.5, r2(v)); if (!NOAVG.has(name)) av[name] = Math.max(av[name] || 0, v); }
      for (const name of FLAT) if (name in sr || r.f[7].some(m => m[1] === name)) sr[name] = 2.5;
      if (Object.keys(sr).length) r.sr = sr; r.sb = SBN;
      const top = Object.keys(av).sort((a, b) => av[b] - av[a] || rank(a) - rank(b) || (h(t + a) - h(t + b)))[0]; const alt = top ? null : ['正体開示', '本業'].find(k => k in sr);
      if (top) r.sk = [top, r2(Math.min(3, av[top] * .7))]; else if (alt) r.sk = [alt, r2(Math.min(3, sr[alt] * .7))];
      const qt = quote[t]; if (qt) { const [mv, n, w, q] = qt, v = r2(cl(5 - Math.log10(n))), name = mv || w;   // mv が空のものは、本文の言葉をそのまま技の名前にする
        if (!mv) { const d = '記事の本文：' + w; r.f[7].push(['STRIKE', name, w, d, 3, 0, 0]); r.sr = { ...r.sr, [name]: v }; r.sn = { ...r.sn, [d]: q }; } else r.sn = { ...r.sn, ['n:' + w]: q };
        r.sk = [name, v, n, w]; r.sq = { t: q, k: w }; }
      if (OM.has(t)) r.om = OM.get(t);
      const hw = HW.get(t); if (hw) { const [, name, fact, line, q, k, w] = hw, d = '記事の本文：' + fact, n = w && q.includes(w) && hc[w] || 0, v = n ? r2(cl(5 - Math.log10(n))) : HWR;   // w：数える言葉（7列目）
        r.f[7].push(['STRIKE', name, fact, d, 3, 0, '{A}の【{N}】！ ' + line]); r.sr = { ...r.sr, [name]: v }; r.sk = [name, v, n, n ? w : fact]; r.sq = { t: q, k: n ? w : k }; r.sn = { ...r.sn, [d]: q, ...(n ? { ['n:' + w]: q } : {}) }; } }
    if (mode === 'write') fs.writeFileSync(file, zlib.gzipSync(JSON.stringify(o), { level: 6 })); }
  parentPort.postMessage(mode === 'count' ? { c: [...c], mono, foe } : n);
}
