// 「全記事の中での順位」の表を作る：対戦に出せる記事すべての戦闘力を、画面と同じ計算で出して数える
//   使い方（リポジトリの一番上で。mk_site.py で組み立てたあと）: node tools/rank_build.mjs <配布データの data> lib/rank/rank.json.gz
//   ・記事の読み込みは worker/src/engine.mjs、戦闘力の計算（scPw・SC_W）は game.js から取り出して使う。別に書き写さない
//   ・対戦に出せない記事（保留・除外）は数えない
//   ・出力：{n:記事の数, v:[戦闘力。大きい順の差分], c:[その戦闘力の記事の数]}。順位 = 自分より戦闘力が高い記事の数 + 1
//   記事データの束（data.lock）か戦闘力の計算を変えたら、作り直して mk_site.py の RK_V を増やす
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
const me = fileURLToPath(import.meta.url), root = path.dirname(path.dirname(me)), NB = 4096, STEP = 128;
const [DATA, OUT, FROM, MOD] = process.argv.slice(2);
if (FROM === undefined) {   // 親：128区画ずつ、CPU の数だけ並べて計算する
  const g = fs.readFileSync(root + '/game.js', 'utf8'), pick = re => { const m = g.match(re); if (!m) throw new Error('game.js に見つからない ' + re); return m[0]; };
  const dir = fs.mkdtempSync(os.tmpdir() + '/rank-'), mod = dir + '/e.mjs';
  fs.writeFileSync(mod, fs.readFileSync(root + '/worker/src/engine.mjs', 'utf8') + '\n' + pick(/^const SC_W=.*$/m) + '\n' + pick(/^function scPw\(i\)\{.*$/m)
    + '\nexport const rank={fixLoad,fixAuto,register,scPw,BLOCK,EXCL:()=>EXCL,F};\n');
  const Q = []; for (let k = 0; k < NB; k += STEP) Q.push(k);
  const C = new Map(), top = [];
  const run = async () => { for (let k; (k = Q.shift()) !== undefined;) { const o = dir + '/' + k + '.json';
    await new Promise((ok, ng) => spawn(process.execPath, [me, DATA, o, String(k), mod], { stdio: 'inherit' }).on('exit', c => c ? ng(new Error('区画 ' + k + ' で失敗')) : ok()));
    const r = JSON.parse(fs.readFileSync(o, 'utf8')); for (const [p, n] of r.c) C.set(p, (C.get(p) || 0) + n); top.push(...r.top); } };
  await Promise.all(Array.from({ length: os.cpus().length }, run));
  const V = [...C].sort((a, b) => b[0] - a[0]), n = V.reduce((a, x) => a + x[1], 0);
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, zlib.gzipSync(JSON.stringify({ n, v: V.map((x, i) => i ? V[i - 1][0] - x[0] : x[0]), c: V.map(x => x[1]) }), { level: 9 }));
  console.log('記事', n, '戦闘力の種類', V.length, '大きさ', fs.statSync(OUT).size);
  console.log('上位', top.sort((a, b) => b[1] - a[1]).slice(0, 20).map(x => x.join(' ')).join('、'));
} else {   // 子：FROM からの区画
  const { rank: R, setup } = await import(pathToFileURL(MOD));
  setup({ base: '', nb: NB, ver: 'rank', excl: JSON.parse(fs.readFileSync(DATA + '/exclude.json', 'utf8')),
    fetch: async u => { const f = DATA + '/' + String(u).split('?')[0]; return fs.existsSync(f) ? new Response(fs.readFileSync(f)) : new Response('', { status: 404 }); } });
  await R.fixLoad();
  const C = new Map(), top = [];
  for (let k = +FROM; k < Math.min(NB, +FROM + STEP); k++) {
    const D = JSON.parse(zlib.gunzipSync(fs.readFileSync(`${DATA}/a/${k}.json.gz`)).toString().replace(/"所属先：/g, '"〜の一部：'));
    for (const t in D) { await R.fixAuto(t); const i = R.register(D[t]); if (R.BLOCK.has(i) || R.EXCL().has(t)) continue; const p = R.scPw(i); if (!Number.isFinite(p)) throw new Error('戦闘力が出ない ' + t); C.set(p, (C.get(p) || 0) + 1); top.push([t, p]); }
    top.sort((a, b) => b[1] - a[1]).length = Math.min(top.length, 20);
  }
  fs.writeFileSync(OUT, JSON.stringify({ c: [...C], top }));
}
