// 勝ちすぎる記事を測って、重り（攻撃から引く数）の表を作る（2027-01-02）
//   node tools/omori.mjs <stat_build.mjs と scan_names.py を済ませた data の置き場所> <番号> <出力先>   番号は 0〜31（1つ約1分。4つずつ並べて動かす）
//   node tools/omori.mjs join <出力先>   … 32個そろったら、tools/omori.txt にまとめる
//   測り方：スキャンの辞書にある記事と撮れるモノを、王者の候補（tools/daily.txt）の全部と、王座戦と同じ計算で戦わせる
//   決め方：9割を超えて勝つ記事だけ、8割5分以下になるまで攻撃を1ずつ下げる。ほかの記事は何も変えない
//   能力値・必殺技・王者の候補・試合の計算を変えたら、作り直す
import fs from 'fs'; import zlib from 'zlib'; import path from 'path'; import { fileURLToPath, pathToFileURL } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), [, , D, no, OUT] = process.argv, N = 32, HI = .9, TO = .85, ST = 6;
const rows = f => fs.readFileSync(path.join(here, f), 'utf8').split('\n').filter(l => l && l[0] !== '#').map(l => l.split('\t'));
if (D === 'join') { const m = new Map(), dir = no; let n = 0;
  for (let k = 0; k < N; k++) { const o = JSON.parse(fs.readFileSync(path.join(dir, k + '.json'))); n += o.n; for (const [t, om] of o.out) m.set(t, om); }
  fs.writeFileSync(path.join(here, 'omori.txt'), '# 勝ちすぎる記事の重り（記事名・攻撃から引く数）。tools/omori.mjs が測って作る。手では直さない\n' + [...m].sort((a, b) => a[0] < b[0] ? -1 : 1).map(x => x.join('\t')).join('\n') + '\n');
  console.log('測った記事（別名の重なりを含む）', n, '重りが付く記事', m.size); process.exit(0); }
// engine.mjs の中の部品を使うため、出口を足した写しを読む
const src = fs.readFileSync(path.join(here, '../worker/src/engine.mjs'), 'utf8').replace(/^export \{[^}]*\};?/m, 'export {setup, loadOne, simC, F, OM, BLOCK, PICK};'), tmp = path.join(OUT, 'eng-' + no + '.mjs');
fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(tmp, src); const E = await import(pathToFileURL(path.resolve(tmp)));
const J = f => JSON.parse(fs.readFileSync(path.join(D, f))), ex = J('exclude.json');
E.setup({ base: 'data/', ver: '1', nb: J('meta.json').nb, excl: Array.isArray(ex) ? ex : Object.keys(ex), fetch: async u => { try { return new Response(fs.readFileSync(path.join(D, u.split('?')[0].replace(/^data\//, '')))); } catch (_) { return new Response('', { status: 404 }); } } });
const load = async l => { const o = new Set(); for (const t of l) { const i = await E.loadOne(t); if (i >= 0 && !E.BLOCK.has(i)) o.add(i); } return [...o]; };
const T = new Set(); for (let k = +no; k < 1024; k += N) for (const [w, t] of Object.entries(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(D, 'sn', k + '.json.gz')))))) T.add(Array.isArray(t) ? t[0] : t || w);
if (+no === 0) for (const t of [...rows('shelf.txt').flatMap(r => r[2].split('|')), ...rows('fine.txt').flatMap(r => r[1].split('|')), ...rows('daily.txt').map(r => r[0])]) T.add(t);
const O0 = await load(rows('daily.txt').map(r => r[0])), O = O0.map((_, k) => O0[k * 89 % O0.length]), L = await load([...T]), out = []; if (new Set(O).size !== O0.length) throw new Error('王者の並べ替えが重なりました');
const STOP = [[10, 3], [20, 5], [40, 8], [80, 12]];   // ここまでにこれより多く勝てなければ、9割には届かないとみなす
let c = 0; const fight = (i, full) => { let w = 0, n = 0; for (const o of O) { if (o === i) continue; n++; w += E.simC(i, o, { st: { i, n: ST } }).w === i; if (!full && STOP.some(([a, b]) => n === a && n - w > b)) return 0; if (n - w > O.length * (full ? 1 : 1 - HI)) return 0; } return w / n; };
for (const i of L) { if (++c % 500 === 0) for (const k in E.PICK) delete E.PICK[k]; E.OM[i] = 0; const w0 = fight(i); if (w0 <= HI) continue; let w = w0; while (w > TO && E.OM[i] < 20) { E.OM[i]++; w = fight(i, true); } out.push([E.F[i][1], E.OM[i], +w0.toFixed(3), +w.toFixed(3)]); }
fs.writeFileSync(path.join(OUT, no + '.json'), JSON.stringify({ n: L.length, out })); fs.unlinkSync(tmp); console.log(no, '記事', L.length, '王者', O.length, '重り', out.length);
