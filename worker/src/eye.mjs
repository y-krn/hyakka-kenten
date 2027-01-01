/* 軽い目：写真と、身近なモノの記事名（tools/shelf.txt の約1,500）の近さで、モノを見分ける（EmbeddingGemma 2。1枚およそ0.04ニューロンで、Gemma の約100分の1）
   ・自信があるときだけ答え、少しでも迷ったら null を返して Gemma に任せる
   ・文字が写った写真には必ず迷う。軽い目は、紙に「バナナ」と書くとバナナに見えてしまうため（2026-12-28 に確かめた）。FW・FB は、文字の写った写真を見つける重み
   ・記事名のベクトルは、サーバーが100件ずつ作ってDB（see_vec）に置く。そろうまでは Gemma だけで動く。shelf.txt の記事を変えると作り直す */
import { TITLES, SHELVES, FINE } from './mono.mjs';
export const EYE = '@cf/google/embeddinggemma-2';
const D = 256, N = TITLES.length, STEP = 100, PARTS = Math.ceil(N / STEP);
const GAP = 0.025, SAME = 0.9, NEAR = 0.02, TEXT = -2;   // 2番目との差・同じ仲間とみなす近さ・仲間も答えに添える差・文字らしさの上限（実写511枚と文字の写真532枚で決めた）
const FW = [-309,88,593,-5,-327,1,263,-185,373,-824,-177,-116,118,-412,453,-43,740,-266,-431,110,-175,-1,-790,269,-77,65,-229,25,452,-323,-397,-452,29,-339,488,-320,-40,79,191,307,359,-972,138,43,-245,-204,-417,226,-340,-644,310,-419,-713,-310,187,-205,755,-386,786,-309,-316,288,31,-88,-595,244,185,194,-888,-692,446,-97,185,84,-107,-693,272,244,-118,-191,-319,223,50,-388,157,-420,-299,342,83,522,-365,407,-231,-257,-232,1041,233,-214,-218,10,-157,24,-180,60,213,313,140,108,-709,-282,-73,-71,-526,-280,57,295,27,-249,-182,-138,-65,353,463,-497,-235,142,-452,702,-303,578,173,392,-229,327,-534,384,422,-94,347,365,219,-77,-64,-397,-566,-311,316,-133,-45,-380,-263,441,-671,-78,119,-322,-267,130,-56,145,-704,-16,-547,-161,475,716,474,408,35,-473,-58,-211,363,40,-530,-153,-631,16,-427,-451,-278,-270,-198,138,-194,225,-2,268,148,77,164,-34,-147,158,-212,379,523,-258,-600,264,-157,-208,204,-93,86,-637,-126,-222,-101,-465,-505,77,204,-17,-682,-43,217,-107,-187,-56,-39,363,436,200,539,183,271,-50,275,-627,-52,-430,525,61,67,223,-440,538,-114,314,166,-624,351,-295,147,-250,-285,719,-278,-538,-408,112,628,-31,452,194], FB = -3.8813;   // 文字らしさ（×100）
const MID = [-179,-110,-13,-230,-150,44,17,75,-63,-994,-178,-170,-102,-18,-21,-59,227,-26,126,211,-192,-129,186,254,-95,-36,275,-23,-291,1641,-158,28,182,15,232,39,49,104,-21,-159,-118,27,0,101,45,145,113,-111,119,-34,187,-37,-56,-3,135,207,-223,49,-183,214,256,32,-64,178,-315,-86,161,-86,301,-104,93,7,17,178,-25,-157,-636,98,-67,28,-187,-110,21,-27,0,-247,-22,156,-120,125,324,109,32,32,122,-301,-288,98,-46,-12,-6,204,-33,13,-109,-96,-147,41,77,-325,-51,-1874,-141,161,-77,2123,-51,-54,266,114,-140,191,-130,73,-64,21,199,-103,0,13,-27,35,112,-13,117,-286,-206,-106,344,-211,-143,-98,65,27,-207,210,-157,-139,-49,80,-71,-64,-176,-39,-167,71,226,-11,-160,40,-107,28,6,135,-64,-122,15,-157,-87,284,-25,90,-225,242,217,180,-102,-80,50,32,-81,-62,4,39,150,123,-182,-218,-285,38,113,-175,213,-125,-24,-85,-94,-73,-137,102,-54,107,7,78,-97,124,25,249,34,196,241,-265,-261,-224,-53,143,115,456,-107,-141,72,76,436,-4,-225,-121,298,98,-54,405,11,114,284,-205,174,29,-184,45,120,196,-322,147,41,-196,40,-67,-81,-100,96,-73,32,-21,-57,-27,67,27];   // 写真の平均の半分（×10,000）。どの写真にも近くなりがちな記事名を差し引く
const unit = v => { let s = 0; for (let d = 0; d < D; d++) s += v[d] * v[d]; s = Math.sqrt(s) || 1; return Float64Array.from({ length: D }, (_, d) => v[d] / s); };
const VER = (() => { let a = 0x811c9dc5; for (const c of TITLES.join('|')) a = Math.imul(a ^ c.codePointAt(0), 0x01000193) >>> 0; return 'a' + a.toString(36); })();
const shelfOf = i => { for (const [k, n] of SHELVES) { if (i < n) return k; i -= n; } return ''; };
// 記事名 → 棚／端末の目が答えてよい記事か。端末の目だけが知っている細かい種類（柴犬に対するパグなど。tools/fine.txt）は、大きな名前の棚に入れる。軽い目の記事名には足さない
const UP = new Map(FINE.flatMap(([b, l]) => l.split('|').map(t => [t, b])));
export const shelfT = t => shelfOf(TITLES.indexOf(UP.get(t) || t)), eyeHas = t => UP.has(t) || TITLES.includes(t);
// 写真のベクトル → { i, gap, text, near }
export function look(v, B) {
  const u = unit(v); let text = FB; for (let d = 0; d < D; d++) text += u[d] * FW[d] / 100;
  const a = u.map((x, d) => (x - MID[d] / 10000) / 200), top = [];   // 上から12件
  for (let i = 0, p = 0; i < N; i++) { let s = 0; for (let d = 0; d < D; d++) s += a[d] * B[p++]; if (top.length < 12 || s > top[11][0]) { let k = top.length; while (k && top[k - 1][0] < s) k--; top.splice(k, 0, [s, i]); if (top.length > 12) top.pop(); } }
  const i = top[0][1], sim = j => { let s = 0; for (let d = 0; d < D; d++) s += B[i * D + d] * B[j * D + d]; return s / 40000; };
  let k = 1; while (k < 11 && sim(top[k][1]) >= SAME) k++;
  return { i, gap: top[0][0] - top[k][0], text, near: top.slice(1, k).filter(x => top[0][0] - x[0] <= NEAR).slice(0, 2).map(x => x[1]) };
}
let MEM = null, MAKE = false;
async function table(env) { await env.DB.prepare('CREATE TABLE IF NOT EXISTS see_vec (k TEXT PRIMARY KEY, b TEXT NOT NULL)').run(); }
// 記事名のベクトル。そろっていなければ null を返し、足りない1つ分（100件）を裏で作る
async function labels(env, ctx, used) {
  if (MEM) return MEM;
  const key = new Request('https://hyakkakenten.com/__see_vec/' + VER);
  try { const h = await caches.default.match(key); if (h) { const b = new Int8Array(await h.arrayBuffer()); if (b.length === N * D) return MEM = b; } } catch (_) {}
  let R; try { R = (await env.DB.prepare('SELECT k, b FROM see_vec WHERE k LIKE ?').bind(VER + '/%').all()).results; } catch (_) { await table(env); R = []; }
  const M = new Map(R.map(r => [+r.k.split('/')[1], r.b])), miss = [...Array(PARTS).keys()].filter(i => !M.has(i));
  if (miss.length) { if (!MAKE) { MAKE = true; ctx.waitUntil(make(env, miss[Math.floor(Math.random() * miss.length)], used).catch(() => {}).finally(() => { MAKE = false; })); } return null; }
  const B = new Int8Array(N * D);
  for (const [i, b] of M) { const s = atob(b), o = i * STEP * D; for (let j = 0; j < s.length; j++) B[o + j] = s.charCodeAt(j); }
  ctx.waitUntil(caches.default.put(key, new Response(B.slice().buffer, { headers: { 'Content-Type': 'application/octet-stream', 'Cache-Control': 'public, max-age=604800' } })).catch(() => {}));
  return MEM = B;
}
async function make(env, i, used) {
  const T = TITLES.slice(i * STEP, i * STEP + STEP), A = await env.AI.run(EYE, { input: [...T.map(t => 'task: search result | query: ' + t), ...T.map(t => t + 'の写真')], dimensions: D });
  await used(cost(A)); if (!A || !A.data || A.data.length !== T.length * 2) return;
  let s = ''; for (let j = 0; j < T.length; j++) { const p = unit(A.data[j].embedding), q = unit(A.data[j + T.length].embedding); for (const x of unit(p.map((y, d) => y + q[d]))) s += String.fromCharCode(Math.max(-127, Math.min(127, Math.round(x * 200))) & 255); }
  await env.DB.batch([env.DB.prepare('DELETE FROM see_vec WHERE k NOT LIKE ?').bind(VER + '/%'), env.DB.prepare('INSERT OR REPLACE INTO see_vec (k, b) VALUES (?,?)').bind(VER + '/' + i, btoa(s))]);
}
const cost = a => { const u = a && a.usage || {}; return Number(u.neurons) || (Number(u.total_tokens) || 300) * 154 / 1e6; };
// 写真 → { sure, titles, shelf }。軽い目が使えないときは null。used(ニューロン) は使った分を数える（待たない）
export async function eye(env, ctx, img, used) {
  const B = await labels(env, ctx, used); if (!B) return null;
  // ふだんは1〜2秒。遅いときは待たずに Gemma へ（画面は7秒で一度頼み直すので、それより十分短くする）
  const a = await Promise.race([env.AI.run(EYE, { messages: [[{ role: 'user', content: [{ type: 'image_url', image_url: { url: 'data:image/jpeg;base64,' + img } }] }]], dimensions: D }), new Promise((_, no) => setTimeout(() => no(new Error('slow')), 3000))]);
  used(cost(a)); const v = a && a.data && a.data[0] && a.data[0].embedding; if (!v || v.length < D) return null;
  const r = look(v, B); return { sure: r.gap >= GAP && r.text < TEXT, titles: [r.i, ...r.near].map(i => TITLES[i]), shelf: shelfOf(r.i) };
}
