/* 「スキャン」：カメラに写った文字を読み、Wikipediaの記事になる言葉を見つける（画面とは別の働き手＝Worker で動かす）
   ・文字の読み取りは、全部この端末の中で計算する。画像も読んだ文字もどこにも送らない（言葉を確かめるときに、辞書の小箱を1つ取りに行くだけ）
   ・部品：onnxruntime-web 1.31.1（MIT）、PP-OCRv6 small（PaddleOCR、Apache-2.0。tools/ocr_model.py で小さくしたもの）、辞書 data/sn/（tools/scan_names.py）
   ・流れ：文字のある所を探す（det）→ 狙っている行だけを切り出す → 読む（rec）→ 記事になる言葉に切り分ける（seg） */
import * as ort from './ort.wasm.bundle.min.mjs';
let det, rec, CH, F, SN, ready = null;
const V = '?v=' + (new URL(import.meta.url).searchParams.get('v') || '');   // このファイルの版（&w=）は付けない。重い部品まで読み直さないように
/* ---------- 部品の読み込み ---------- */
async function bytes(u, wt, tick, gz) {
  const r = await fetch(u); if (!r.ok) throw new Error(u + ' ' + r.status);
  const rd = r.body.getReader(); let n = 0;
  const s = new ReadableStream({ async pull(c) { const { done, value } = await rd.read(); if (done) { tick(wt, true); c.close(); return; } n += value.length; tick(wt, false, value.length); c.enqueue(value); } });
  return new Uint8Array(await new Response(gz ? s.pipeThrough(new DecompressionStream('gzip')) : s).arrayBuffer());
}
function load(base) {
  SN = base + 'data/sn/';
  return ready || (ready = (async () => {
    const W = { w: [14.8, .25], d: [1.8, 1], r: [3.5, 1], f: [2.3, 1] }, got = { w: 0, d: 0, r: 0, f: 0 }, all = Object.values(W).reduce((a, [m, k]) => a + m * k, 0);   // 計算の部品（w）は縮めて送られるので、4分の1に数える
    let last = -1; const tick = (k, done, n) => { got[k] = done ? W[k][0] : Math.min(W[k][0], got[k] + n / 1048576); const p = Math.floor(Object.keys(W).reduce((a, x) => a + got[x] * W[x][1], 0) / all * 100); if (p !== last) { last = p; postMessage({ type: 'progress', p: Math.min(99, p) }); } };
    const L = n => new URL('./' + n + V, import.meta.url).href;
    const [w, d, r, f, c] = await Promise.all([bytes(L('ort-wasm-simd-threaded.wasm'), 'w', tick), bytes(L('det.onnx.gz'), 'd', tick, true), bytes(L('rec.onnx.gz'), 'r', tick, true), bytes(SN + 'f.bin' + V, 'f', tick), fetch(L('chars.txt')).then(x => x.text())]);
    ort.env.wasm.numThreads = 1; ort.env.wasm.wasmBinary = w.buffer; ort.env.logLevel = 'error';
    const o = { executionProviders: ['wasm'], graphOptimizationLevel: 'all' };
    det = await ort.InferenceSession.create(d, o); rec = await ort.InferenceSession.create(r, o); CH = [...c]; F = filter(f);
  })().catch(e => { ready = null; throw e; }));
}
/* ---------- 辞書（data/sn/。tools/scan_names.py と同じそろえ方・同じ計算） ---------- */
const FROM = 'ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ口二力夕卜八工三へべぺり一―—‐−-–〜~' + '步值內戶黃綠產强眞曾吳每說硏德靑淸敎變單發氣處國學會來萬圓寶龍髙﨑濱邊邉澤櫻齋齊嶋藏冨惠榮廣鐵驛縣區圖讀賣醫藥體聲豐壽麥麵鹽醬燒雞鷄黑點檢險顯應廳關觀歡權齒號歲當黨傳轉團彈戰獸禪稻穗穩隱遙搖謠祿錄緣歷曆增屬觸獨濕濟劑齡舊壞懷繪擴殼覺樂寬卷圈僞戲據擧虛峽狹曉薰徑莖溪經繼輕缺儉劍獻效恆鑛碎雜慘絲實寫釋收從澁縱肅敍奬將稱證乘剩疊淨讓釀囑寢愼盡粹醉隨髓數靜攝專淺潛纖踐錢搜插爭莊裝騷臟墮對帶滯擇擔膽癡晝蟲鑄聽遞燈盜屆貳惱腦霸廢拜拂佛竝餠寳彌默譯與豫餘樣賴亂覽兩獵壘勵禮靈爐勞灣',   // うしろは旧字体→新字体
  TO = 'あいうえおつやゆよわアイウエオツヤユヨワカケロニカタトハエミヘベペリーーーーーーーーー' + '歩値内戸黄緑産強真曽呉毎説研徳青清教変単発気処国学会来万円宝竜高崎浜辺辺沢桜斎斉島蔵富恵栄広鉄駅県区図読売医薬体声豊寿麦麺塩醤焼鶏鶏黒点検険顕応庁関観歓権歯号歳当党伝転団弾戦獣禅稲穂穏隠遥揺謡禄録縁歴暦増属触独湿済剤齢旧壊懐絵拡殻覚楽寛巻圏偽戯拠挙虚峡狭暁薫径茎渓経継軽欠倹剣献効恒鉱砕雑惨糸実写釈収従渋縦粛叙奨将称証乗剰畳浄譲醸嘱寝慎尽粋酔随髄数静摂専浅潜繊践銭捜挿争荘装騒臓堕対帯滞択担胆痴昼虫鋳聴逓灯盗届弐悩脳覇廃拝払仏並餅宝弥黙訳与予余様頼乱覧両猟塁励礼霊炉労湾';
const FM = new Map([...FROM].map((c, i) => [c, TO[i]])), PUN = /[\s・･=!?'’‘"“”.,、。☆★♪♡♥*:;/|_()\[\]「」『』【】〈〉《》<>…‥]/;
const foldc = c => PUN.test(c) ? '' : FM.get(c) || c;   // 1文字ずつ（NFKC と小文字化のあと）
function filter(u8) { const h = new DataView(u8.buffer, u8.byteOffset, 16); return { S: h.getUint32(8, true), seed: h.getUint32(12, true), A: new Uint16Array(u8.buffer.slice(u8.byteOffset + 16)) }; }
function look(a, b) {   // 辞書にあれば、よく読まれている度合い（0〜7）。なければ -1
  const { S, A } = F, x = Math.imul(b ^ a >>> 9, 0x85ebca6b) >>> 0, m = (Math.imul(a ^ b >>> 7, 0x9e3779b1) ^ b) >>> 0;
  const v = A[a % S] ^ A[S + b % S] ^ A[2 * S + x % S]; return (v & 0x1fff) === (m >>> 11 & 0x1fff) ? v >>> 13 : -1;
}
const BOX = {};
async function title(k) {   // 言葉 → 記事名（なければ null）
  let a = (0x811c9dc5 ^ F.seed) >>> 0; for (let i = 0; i < k.length; i++) a = Math.imul(a ^ k.charCodeAt(i), 0x01000193) >>> 0;
  const n = a % 1024; if (!BOX[n]) BOX[n] = fetch(SN + n + '.json.gz' + V).then(async r => { if (!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(e => { delete BOX[n]; throw e; });
  const o = await BOX[n]; return Object.prototype.hasOwnProperty.call(o, k) ? o[k] || k : null;
}
/* ---------- 文字のある所を探す ---------- */
function rect(xs, ys) {   // 点の集まりを囲む、いちばん小さい長方形
  const p = xs.map((x, i) => [x, ys[i]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]), cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = q => { const h = []; for (const c of q) { while (h.length > 1 && cr(h[h.length - 2], h[h.length - 1], c) <= 0) h.pop(); h.push(c); } h.pop(); return h; };
  const H = half(p).concat(half(p.reverse())); if (H.length < 3) return null; let best = null;
  for (let i = 0; i < H.length; i++) { const [x0, y0] = H[i], [x1, y1] = H[(i + 1) % H.length], l = Math.hypot(x1 - x0, y1 - y0); if (!l) continue; const c = (x1 - x0) / l, s = (y1 - y0) / l;
    let a = 1e9, b = -1e9, d = 1e9, e = -1e9; for (const [x, y] of H) { const u = x * c + y * s, v = -x * s + y * c; if (u < a) a = u; if (u > b) b = u; if (v < d) d = v; if (v > e) e = v; }
    const ar = (b - a) * (e - d); if (!best || ar < best.ar) { const u = (a + b) / 2, v = (d + e) / 2; best = { ar, cx: u * c - v * s, cy: u * s + v * c, w: b - a, h: e - d, t: Math.atan2(s, c) }; } }
  return best;
}
function boxes(P, w, h) {
  const seen = new Uint8Array(w * h), st = new Int32Array(w * h), out = [];
  for (let s0 = 0; s0 < w * h; s0++) { if (seen[s0] || P[s0] <= .3) continue; let n = 1, area = 0, sum = 0; st[0] = s0; seen[s0] = 1; const lo = new Map(), hi = new Map();
    while (n) { const q = st[--n], x = q % w, y = q / w | 0; area++; sum += P[q]; if (!(lo.get(y) <= x)) lo.set(y, x); if (!(hi.get(y) >= x)) hi.set(y, x);
      for (let dy = -1; dy < 2; dy++) for (let dx = -1; dx < 2; dx++) { const X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; const k = Y * w + X; if (!seen[k] && P[k] > .3) { seen[k] = 1; st[n++] = k; } } }
    if (area < 16 || sum / area < .5) continue; const xs = [], ys = []; for (const [y, x] of lo) { xs.push(x, hi.get(y)); ys.push(y, y); }
    const r = rect(xs, ys); if (!r || Math.min(r.w, r.h) < 3) continue; const d = r.w * r.h * 1.6 / (2 * (r.w + r.h)); r.w += 2 * d; r.h += 2 * d;
    let t = r.t; while (t > Math.PI / 4) { t -= Math.PI / 2; [r.w, r.h] = [r.h, r.w]; } while (t <= -Math.PI / 4) { t += Math.PI / 2; [r.w, r.h] = [r.h, r.w]; }   // 横に近い辺を w にそろえる
    r.v = r.h > r.w * 1.5; if (r.v) { t += Math.PI / 2;[r.w, r.h] = [r.h, r.w]; }   // 縦書き：上から下を、左から右に回して読む
    r.t = t; out.push(r); }
  return out;
}
async function find(rgba, w, h) {
  const x = new Float32Array(3 * w * h), M = [.485, .456, .406], S = [.229, .224, .225];
  for (let i = 0, n = w * h; i < n; i++) for (let c = 0; c < 3; c++) x[c * n + i] = (rgba[i * 4 + 2 - c] / 255 - M[c]) / S[c];
  const o = await det.run({ [det.inputNames[0]]: new ort.Tensor('float32', x, [1, 3, h, w]) }); return boxes(o[det.outputNames[0]].data, w, h);
}
/* ---------- 1行を切り出して読む ---------- */
async function line(img, W, H, b) {
  const HH = 48, ow = Math.max(16, Math.round(b.w * HH / b.h)), pw = Math.max(320, Math.ceil(ow / 32) * 32), x = new Float32Array(3 * HH * pw), n = HH * pw, c = Math.cos(b.t), s = Math.sin(b.t), st = b.h / HH, k = Math.max(1, Math.min(4, Math.round(st)));
  for (let j = 0; j < HH; j++) for (let i = 0; i < ow; i++) { let B = 0, G = 0, R = 0;
    for (let q = 0; q < k * k; q++) { const u = (i + (q % k + .5) / k) * st - b.w / 2, v = (j + ((q / k | 0) + .5) / k) * st - b.h / 2;
      const X = Math.max(0, Math.min(W - 1.001, b.cx + u * c - v * s - .5)), Y = Math.max(0, Math.min(H - 1.001, b.cy + u * s + v * c - .5)), x0 = X | 0, y0 = Y | 0, fx = X - x0, fy = Y - y0, p = (y0 * W + x0) * 4, r = p + W * 4;
      const a0 = (1 - fx) * (1 - fy), a1 = fx * (1 - fy), a2 = (1 - fx) * fy, a3 = fx * fy; R += img[p] * a0 + img[p + 4] * a1 + img[r] * a2 + img[r + 4] * a3; G += img[p + 1] * a0 + img[p + 5] * a1 + img[r + 1] * a2 + img[r + 5] * a3; B += img[p + 2] * a0 + img[p + 6] * a1 + img[r + 2] * a2 + img[r + 6] * a3; }
    const z = j * pw + i, f = 1 / (k * k * 127.5); x[z] = B * f - 1; x[n + z] = G * f - 1; x[2 * n + z] = R * f - 1; }
  const o = (await rec.run({ [rec.inputNames[0]]: new ort.Tensor('float32', x, [1, 3, HH, pw]) }))[rec.outputNames[0]], T = o.dims[1], C = o.dims[2], d = o.data, out = []; let last = -1;
  for (let t = 0; t < T; t++) { let m = 0, v = -1; for (let q = t * C, z = 0; z < C; z++) if (d[q + z] > v) { v = d[q + z]; m = z; } if (m !== last && m) { const g = m <= CH.length ? CH[m - 1] : ' ', a = (t + .5) / T * pw / ow; for (const e of g.normalize('NFKC')) out.push({ c: e, p: v, x: a }); } last = m; }
  for (let i = 0; i < out.length; i++) { const k = LOOKS[out[i].c]; if (!k) continue; const a = i ? out[i - 1].c : '', b = i + 1 < out.length ? out[i + 1].c : '', K = c => c && (kind(c) === 'K' || LOOKS[c]), C = c => c && kind(c) === 'C' && !LOOKS[c]; if ((kind(a) === 'K' || kind(b) === 'K') && !C(a) && !C(b) && (k !== 'ー' || K(a))) out[i].c = k; }
  return out;
}
const LOOKS = { '工': 'エ', '力': 'カ', '口': 'ロ', '二': 'ニ', '夕': 'タ', '卜': 'ト', '八': 'ハ', '三': 'ミ', '一': 'ー', '-': 'ー', '—': 'ー', '―': 'ー' };   // カタカナの中で読み違えやすい、そっくりな字
/* ---------- 記事になる言葉に切り分ける ---------- */
const kind = c => c === '・' ? 'P' : c >= 'ァ' && c <= 'ヿ' || c === 'ー' ? 'K' : c >= 'ぁ' && c <= 'ゟ' ? 'H' : /[a-zA-Z]/.test(c) ? 'A' : /[0-9]/.test(c) ? 'D' : c >= '\u3400' && c <= '\u9fff' || c === '々' || c === '〆' ? 'C' : 'P', MID = new Set("・-–&'’.＆ ー");
function seg(L) {
  const n = L.length, ty = L.map(o => kind(o.c)), fo = L.map(o => [...o.c.toLowerCase()].map(foldc).join('')), best = new Float64Array(n + 1), bk = new Array(n + 1), P = i => i < 0 || i >= n || ty[i] === 'P', cand = Array.from({ length: n + 1 }, () => []);
  for (let i = 0; i < n; i++) { if (P(i)) continue; let a = (0x811c9dc5 ^ F.seed) >>> 0, b = (0x9747b28c ^ F.seed) >>> 0, k = '', set = 0;
    for (let j = i + 1; j <= Math.min(n, i + 24); j++) { const y = ty[j - 1]; if (y === 'P' && !MID.has(L[j - 1].c)) break; set |= { K: 1, H: 2, A: 4, D: 8, C: 16, P: 32 }[y];
      for (const e of fo[j - 1]) { const u = e.charCodeAt(0); a = Math.imul(a ^ u, 0x01000193) >>> 0; b = Math.imul(b + u, 0x5bd1e995) >>> 0; b = (b ^ b >>> 15) >>> 0; k += e; }
      if (y === 'P' || !k || !(set & ~40)) continue; const m = k.length, l = P(i - 1), r = P(j);
      if (m === 1 && !(ty[i] === 'C' && l && r && L[i].p > .9)) continue;                                                     // 1文字は、前後が切れている漢字だけ（塩、水 など）
      if ((ty[i] === 'K' || ty[i] === 'A') && ty[i - 1] === ty[i] || (y === 'K' || y === 'A') && ty[j] === y) continue;   // カタカナ・英字の途中では切らない
      if (set === 2 && m <= 3 && !(l && r) || !(set & ~12) && m <= 2 && !(l && r)) continue;                   // 短いひらがな・英字は、助詞や単位のことが多い
      const v = look(a, b); if (v >= 0) cand[j].push({ i, j, k, v, s: m * m + .12 * v + (l ? .5 : 0) + (r ? .5 : 0) }); } }
  for (let j = 1; j <= n; j++) { best[j] = best[j - 1]; bk[j] = null; for (const c of cand[j]) if (best[c.i] + c.s > best[j]) { best[j] = best[c.i] + c.s; bk[j] = c; } }
  const out = []; for (let j = n; j > 0;) if (bk[j]) { out.push(bk[j]); j = bk[j].i; } else j--; out.reverse(); out.s = best[n]; return out;
}
/* 「パック」が「バック」と読まれたとき：記事にならなかったカタカナの続きだけ、濁点と半濁点を入れ替えて引き直す */
const PB = new Map([...'バビブベボパピプペポ'].map((c, i, a) => [c, a[(i + 5) % 10]]));
function segPB(L) {
  let R = seg(L); const n = L.length, on = new Uint8Array(n); for (const o of R) on.fill(1, o.i, o.j);
  for (let i = 0; i < n; i++) { if (kind(L[i].c) !== 'K') continue; let j = i, free = true; while (j < n && kind(L[j].c) === 'K') { if (on[j]) free = false; j++; }
    if (free && j - i > 2) { const at = []; for (let k = i; k < j; k++) if (PB.has(L[k].c)) at.push(k); let b = null; for (let m = 1; at.length && m < 1 << Math.min(3, at.length); m++) { const M = L.slice(); at.slice(0, 3).forEach((k, z) => { if (m >> z & 1) M[k] = { ...L[k], c: PB.get(L[k].c) }; }); const r = seg(M); if (r.s > (b ? b.r.s : R.s) + 4) b = { r, M }; } if (b) { R = b.r; for (let k = i; k < j; k++) L[k] = b.M[k]; } }
    i = j; }
  for (const o of R) for (let k = o.i; k < o.j; k++) { const c = PB.get(L[k].c); if (!c || L[k].p > .93) continue; const M = L.slice(); M[k] = { ...L[k], c }; const q = seg(M).find(x => x.i === o.i && x.j === o.j); if (q && q.v >= o.v + 2) { L[k] = M[k]; Object.assign(o, q); } }
  return R;
}
/* 1行ぶんの結果：文字、言葉（位置は画像の中の4すみ）、狙いの上にある言葉 */
function words(L, b, ax, cutL, cutR) {
  const n = L.length; if (!n) return { text: '', words: [], pick: -1 }; const cw = n > 1 ? (L[n - 1].x - L[0].x) / (n - 1) : b.h / b.w, c = Math.cos(b.t), s = Math.sin(b.t), pt = (u, v) => [b.cx + u * c - v * s, b.cy + u * s + v * c];
  let pick = -1, bd = 1e9; const W = segPB(L).filter(o => !(cutL && o.i === 0) && !(cutR && o.j === n)).map((o, q) => { const l = L[o.i].x - cw / 2, r = L[o.j - 1].x + cw / 2, d = Math.max(0, l - ax, ax - r); if (d <= cw * .6 && d < bd) { bd = d; pick = q; }
    const u0 = (l - .5) * b.w, u1 = (r - .5) * b.w, h = b.h / 2; let p = 1; for (let z = o.i; z < o.j; z++) p = Math.min(p, L[z].p); return { i: o.i, j: o.j, w: L.slice(o.i, o.j).map(x => x.c).join(''), k: o.k, p, q: [pt(u0, -h), pt(u1, -h), pt(u1, h), pt(u0, h)] }; });
  return { text: L.map(x => x.c).join(''), words: W, pick };
}
async function read(m) {   // m：full（W×H）と small（w×h）の RGBA、狙い（0〜1）。all のときは全部の行を読む
  const t0 = performance.now(), B = await find(m.small, m.w, m.h), fx = m.W / m.w, fy = m.H / m.h, t1 = performance.now(); for (const b of B) { b.cx = (b.cx + .5) * fx; b.cy = (b.cy + .5) * fy; b.w *= (fx + fy) / 2; b.h *= (fx + fy) / 2; }
  if (m.all) { const out = []; for (const b of B.filter(b => b.h > 9).sort((p, q) => q.h * Math.min(q.w, q.h * 12) - p.h * Math.min(p.w, p.h * 12)).slice(0, 24)) { const r = words(await line(m.full, m.W, m.H, b), b, -9); if (r.words.length) out.push(r); } return { all: out, n: B.length }; }
  const X = m.ax * m.W, Y = m.ay * m.H; let hit = null, bd = .6;
  for (const b of B) { const c = Math.cos(b.t), s = Math.sin(b.t), dx = X - b.cx, dy = Y - b.cy, u = dx * c + dy * s, v = -dx * s + dy * c, d = Math.hypot(Math.max(0, Math.abs(u) - b.w / 2), Math.max(0, Math.abs(v) - b.h / 2)) / b.h; if (d < bd) { bd = d; hit = { b, u }; } }
  if (!hit) return { n: B.length, t: [t1 - t0, 0] }; const b = hit.b; let cl = false, cr = false;
  if (b.w > b.h * 22) { const h = b.h * 11, u = Math.max(-b.w / 2 + h, Math.min(b.w / 2 - h, hit.u)), c = Math.cos(b.t), s = Math.sin(b.t); cl = u - h > -b.w / 2 + 1; cr = u + h < b.w / 2 - 1; b.cx += u * c; b.cy += u * s; hit.u -= u; b.w = 2 * h; }   // 長い行は、狙いのまわりだけ読む
  const L = await line(m.full, m.W, m.H, b); return { n: B.length, t: [t1 - t0, performance.now() - t1], ...words(L, b, hit.u / b.w + .5, cl, cr), h: b.h };
}
/* ---------- モノの名前 → 記事（文字の読み取りの部品は使わず、辞書の小箱だけを引く） ---------- */
async function names(L, base) {   // 前から順に、記事になる最初の名前を返す
  SN = base + 'data/sn/'; if (!F) { const r = await fetch(SN + 'm.json' + V); if (!r.ok) throw new Error('m ' + r.status); const o = await r.json(); F = F || { seed: o.seed }; }
  const kata = x => x.replace(/[ぁ-ゖ]/g, c => String.fromCharCode(c.charCodeAt(0) + 96)), hira = x => x.replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 96));   // 「ヤカン」でも「やかん」でも引けるように
  for (const w of L) for (const x of new Set([w, hira(w), kata(w)])) { const k = [...x.normalize('NFKC').toLowerCase()].map(foldc).join(''); if (!k) continue; const t = await title(k); if (t !== null && !/[。!！?？☆★♪]/.test(t)) return { w, k, title: t }; }   // 「ティッシュ。」のような作品名は、モノではないので飛ばす
  return { title: null };
}
onmessage = async e => { const m = e.data; try { let r; if (m.type === 'load') { await load(m.base); r = {}; } else if (m.type === 'read') r = await read(m); else if (m.type === 'title') r = { title: await title(m.k) }; else if (m.type === 'names') r = await names(m.names, m.base); postMessage({ id: m.id, ok: true, ...r }); } catch (x) { postMessage({ id: m.id, ok: false, err: String(x && x.message || x) }); } };
