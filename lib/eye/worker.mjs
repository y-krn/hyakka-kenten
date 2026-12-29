/* 端末の目：撮った写真を、この端末の中で見分ける（画面とは別の働き手＝Worker で動かす。2026-12-29）
   ・よくあるモノで自信があるときだけ答える。迷ったときと、文字が写っているときは、画面がサーバーの画像AIに聞く
   ・ここで決まった写真は、どこにも送らない。Cloudflare の画像AIの無料枠も使わない
   ・部品：onnxruntime-web（MIT）、eye.onnx.gz（作り方と利用条件は NOTICE.txt）、eye.json（記事名と、自信の境目） */
import * as ort from './ort.wasm.bundle.min.mjs';
const V = new URL(import.meta.url).search, at = n => new URL('./' + n + V, import.meta.url).href, get = async n => { const r = await fetch(at(n)); if (!r.ok) throw new Error(n + ' ' + r.status); return r; };
const ready = (async () => {
  const [w, m, j] = await Promise.all([get('ort-wasm-simd-threaded.wasm').then(r => r.arrayBuffer()), get('eye.onnx.gz').then(r => new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()), get('eye.json').then(r => r.json())]);
  ort.env.wasm.numThreads = 1; ort.env.wasm.wasmBinary = w; ort.env.logLevel = 'error';
  const s = await ort.InferenceSession.create(new Uint8Array(m), { executionProviders: ['wasm'], graphOptimizationLevel: 'all' });
  await s.run({ x: new ort.Tensor('float32', new Float32Array(3 * 224 * 224), [1, 3, 224, 224]) });   // 1回目は遅いので、先に空の絵で動かしておく
  return { s, j };
})();
ready.then(() => postMessage({ ready: true }), e => postMessage({ dead: String(e) }));
// 写真（224×224 の RGBA）→ { sure, loose, titles }。同じ仲間（近い記事名）の確率は足して数える
export function pick(p, t, j) {
  let a = 0; for (let i = 1; i < p.length; i++) if (p[i] > p[a]) a = i;
  if (a >= j.titles.length) return { sure: false, loose: false, titles: [] };   // 最後の枠は「人」
  const N = j.near[a] || [], c = N.reduce((x, i) => x + p[i], p[a]), ok = t < j.text;
  return { sure: ok && c >= j.sure, loose: ok && c >= j.loose, titles: [a, ...N.filter(i => p[i] >= .15).sort((x, y) => p[y] - p[x]).slice(0, 2)].map(i => j.titles[i]) };
}
onmessage = async e => {
  const { id, px } = e.data; try {
    const { s, j } = await ready, n = 224 * 224, x = new Float32Array(3 * n); for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) x[k * n + i] = px[i * 4 + k] / 127.5 - 1;
    const r = await s.run({ x: new ort.Tensor('float32', x, [1, 3, 224, 224]) }); postMessage({ id, r: pick(r.p.data, r.t.data[0], j) });
  } catch (_) { postMessage({ id, r: null }); }
};
