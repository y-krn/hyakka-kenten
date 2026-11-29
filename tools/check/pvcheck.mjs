// 調査用：記事データの「閲覧数」（検索用ダンプの人気度 popularity_score × 1.3e10。画面では「1年間の閲覧数」として出す）が、実際の1年間の閲覧数とどれだけ合っているかを確かめる
//   1) 全記事の分布：閲覧数の上位3000（おまかせ用の人気記事の一覧のもと）のうち、日本語版でリンクされている数（500で頭打ち）が少ない記事
//   2) 見本の記事について、Wikimedia の閲覧数 API（人が見た分、月ごと12か月）の合計と比べる
//   見本：閲覧数の上位から N_TOP 件、全体からくじで N_RND 件（閲覧数の桁ごとに均す）
//   問い合わせは1件ずつ順番に、連絡先つき。何も書き換えない
import { readFileSync, readdirSync, appendFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
const N_TOP = +(process.env.N || 80), N_RND = +(process.env.OFFSET || 120);   // 調査の流れの入力（n・offset）を、見本の数に使う
const UA = 'hyakka-kenten check (https://github.com/y-krn)';
const A = [];
for (const f of readdirSync('data/a')) { const B = JSON.parse(gunzipSync(readFileSync('data/a/' + f)));
  for (const [t, r] of Object.entries(B)) { const m = (r.ext || []).find(e => e[0] === '_m'); if (!m) continue;
    A.push({ t, pv: m[5] || 0, inl: m[3] || 0, sl: m[1] || 0, hold: !!r.hold, p: !!r.p, c: (r.gen || {}).c || '' }); } }
A.sort((x, y) => y.pv - x.pv || (x.t < y.t ? -1 : 1));
const out = [`# 閲覧数の調査`, '', `記事 ${A.length}、閲覧数が0の記事 ${A.filter(x => !x.pv).length}`];
const top = A.filter(x => !x.hold).slice(0, 3000), weak = top.filter(x => x.inl < 50);
out.push(`閲覧数の上位3000（おまかせ用の人気記事のもと）のうち、リンクされている数が50未満：${weak.length}件`, '');
out.push('例（閲覧数／リンクされている数／言語版の数）：' + weak.slice(0, 40).map(x => `${x.t}（${Math.round(x.pv / 1e4)}万／${x.inl}／${x.sl}）`).join('、'), '');
// 見本
const h = s => parseInt(createHash('sha1').update(s).digest('hex').slice(0, 8), 16);
const pos = A.filter(x => x.pv > 0), bins = {};
for (const x of pos) (bins[Math.floor(Math.log10(x.pv))] ||= []).push(x);
const keys = Object.keys(bins).sort(), per = Math.ceil(N_RND / keys.length), S = new Map();
for (const x of A.slice(0, N_TOP)) S.set(x.t, { ...x, why: '上位' });
for (const k of keys) [...bins[k]].sort((a, b) => h('pv/' + a.t) - h('pv/' + b.t)).slice(0, per).forEach(x => S.has(x.t) || S.set(x.t, { ...x, why: '桁' + k }));
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function real(t) {
  const u = `https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/ja.wikipedia/all-access/user/${encodeURIComponent(t.replace(/ /g, '_'))}/monthly/2025110100/2026103100`;
  for (let k = 0; k < 3; k++) { try { const r = await fetch(u, { headers: { 'User-Agent': UA } }); if (r.status === 404) return 0; if (r.ok) return (await r.json()).items.reduce((s, i) => s + i.views, 0); } catch (_) {} await sleep(2000); }
  return null; }
const R = [];
for (const x of S.values()) { const v = await real(x.t); if (v !== null) R.push({ ...x, real: v, r: v > 0 ? x.pv / v : Infinity }); await sleep(150); }
const fmt = n => n >= 1e4 ? Math.round(n / 1e4) + '万' : String(n);
const med = a => { const b = [...a].sort((x, y) => x - y); return b.length ? b[Math.floor(b.length / 2)] : null; };
const rank = a => { const o = a.map((v, i) => [v, i]).sort((x, y) => x[0] - y[0]), r = []; o.forEach(([, i], k) => r[i] = k); return r; };
const sp = (a, b) => { const ra = rank(a), rb = rank(b), n = a.length, d = ra.reduce((s, v, i) => s + (v - rb[i]) ** 2, 0); return 1 - 6 * d / (n * (n * n - 1)); };
for (const g of ['上位', 'くじ']) { const L = R.filter(x => (g === '上位') === (x.why === '上位') && x.real > 0);
  out.push(`## 見本（${g}）${L.length}件`, `記事データの値 ÷ 実際の1年間の閲覧数：中央値 ${med(L.map(x => x.r))?.toFixed(2)}、0.5〜2倍に入る割合 ${Math.round(100 * L.filter(x => x.r >= .5 && x.r <= 2).length / (L.length || 1))}%、3倍以上 ${L.filter(x => x.r >= 3).length}件、順位の相関 ${L.length > 2 ? sp(L.map(x => x.pv), L.map(x => x.real)).toFixed(2) : '-'}`, ''); }
out.push('## ずれの大きい記事（記事データの値 ÷ 実際）', '', '| 記事 | 記事データ | 実際（12か月） | 倍 | リンクされている数 |', '|---|---|---|---|---|');
for (const x of [...R].filter(x => x.real > 0).sort((a, b) => b.r - a.r).slice(0, 30)) out.push(`| ${x.t} | ${fmt(x.pv)} | ${fmt(x.real)} | ${x.r.toFixed(1)} | ${x.inl} |`);
out.push('', '## 小さく出ている記事（実際のほうが多い）', '', '| 記事 | 記事データ | 実際（12か月） | 倍 |', '|---|---|---|---|');
for (const x of [...R].filter(x => x.real > 0).sort((a, b) => a.r - b.r).slice(0, 15)) out.push(`| ${x.t} | ${fmt(x.pv)} | ${fmt(x.real)} | ${x.r.toFixed(2)} |`);
const txt = out.join('\n'); console.log(txt); if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, txt + '\n');
for (const x of R) console.log('PV\t' + JSON.stringify(x));
