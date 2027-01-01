/* 勝ち抜き戦（2027-01-01 試作）：撮ったもの1つで、日替わりの相手に1人ずつ挑む。何人に勝ったかを競い、その日の1位が「今日の王者」
   ・相手の並びは data/r/番号.json.gz（tools/rush_build.mjs）。その日は全員同じ。計算は engine.mjs の rush で、画面とサーバーで同じ結果になる
   ・始める（start）：記録を n=NULL で置く。1つのブラウザが同じものを使えるのは1日1回で、ここで使い切る
   ・終える（end）：必殺技を打った所（何人目の、何手目のあとか）だけを受け取り、何連勝かはサーバーが計算し直す
   ・その日の1位は rush_best に1行で持つ。同じ連勝なら、先に出した人のまま
   ・変換したIPとブラウザの番号は、回数の上限と名前を刻むためだけで、25時間で消す
   ・「今日の王者に挑む」形（field.mjs）は、そのまま残してある。画面は tools/mk_site.py の HK_RUSH=0 で元に戻る */
const DAY0 = '2027-01-01', LINES = 120;   // tools/rush_build.mjs と合わせる
const M10 = 40, DAY = 250, IP10 = 200, IPDAY = 1500, LATE = 1800000;   // 回数の上限（ブラウザごと・回線ごと）と、始めてから結果を受け取るまでの時間（30分）
const jst = (off = 0) => new Date(Date.now() + 9 * 3600000 - off * 86400000).toISOString().slice(0, 10);
export const lineNo = d => { const n = Math.round((Date.parse(d) - Date.parse(DAY0)) / 86400000); return (n % LINES + LINES) % LINES; };

let OK = false;
export async function tables(env) {   // 表がなければ作る（同じものを schema.sql にも書く）
  if (OK) return;
  await env.DB.batch([
    'CREATE TABLE IF NOT EXISTS rush_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, name TEXT NOT NULL, n INTEGER, foe TEXT, hk INTEGER, hh INTEGER, at TEXT NOT NULL, iphash TEXT NOT NULL, client TEXT)',
    'CREATE TABLE IF NOT EXISTS rush_best (day TEXT PRIMARY KEY, run INTEGER NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, name TEXT NOT NULL, n INTEGER NOT NULL, foe TEXT)',
    'CREATE INDEX IF NOT EXISTS rsr_cl ON rush_runs(client, at)',
    'CREATE INDEX IF NOT EXISTS rsr_ip ON rush_runs(iphash, at)',
  ].map(q => env.DB.prepare(q)));
  OK = true;
}
const pub = r => r ? { id: r.run, k: 'd' + r.day, title: r.title, display: r.display, holder: r.name, n: r.n, foe: r.foe || '' } : null;
const best = (env, d) => env.DB.prepare('SELECT * FROM rush_best WHERE day = ?').bind(d).first();

// GET /api/rush … 今日の相手の番号・今日の王者・最近の挑戦。10秒だけ使い回す
const CK = 'https://hyakkakenten.com/__cache/rush/';
export async function day(X, env, req, ctx) {
  const d = jst();
  try { const h = await caches.default.match(CK + d); if (h) return X.json(env, req, await h.json()); } catch (_) {}
  await tables(env);
  const [b, r] = await env.DB.batch([env.DB.prepare('SELECT * FROM rush_best WHERE day = ?').bind(d), env.DB.prepare('SELECT id, day, display, name, n, foe, at FROM rush_runs ORDER BY id DESC LIMIT 12')]);
  const body = { k: 'd' + d, no: lineNo(d), champ: pub(b.results[0]), recent: r.results.filter(x => x.day === d && x.n !== null).slice(0, 5).map(x => ({ id: x.id, display: x.display, name: x.name, n: x.n, foe: x.foe || '', at: x.at })) };
  try { const p = caches.default.put(CK + d, new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=10' } })); if (ctx) ctx.waitUntil(p); } catch (_) {}
  return X.json(env, req, body);
}
// GET /api/rush/past … きのうまでの1位（新しい順に60日ぶん。だれも挑まなかった日は出さない）
export async function past(X, env, req) {
  await tables(env); const q = await env.DB.prepare('SELECT * FROM rush_best WHERE day < ? ORDER BY day DESC LIMIT 60').bind(jst()).all();
  return X.json(env, req, { list: q.results.map(pub) });
}
// POST /api/rush/start … {title, name, client, proof}
export async function start(X, env, req) {
  const E = X.E, out = (b, s) => X.json(env, req, b, s);
  let b; try { b = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const title = String(b && b.title || '').trim().slice(0, 200); if (!title) return out({ error: '挑むものを選んでください' }, 400);
  if (env.AI && !await X.proofOk(env, title, b.client, b.proof)) return out({ error: '挑めるのは、カメラにかざしたものだけです' }, 403);
  const nm = X.cleanName(b.name), name = nm.error ? '名無しの挑戦者' : nm.name; await tables(env);
  const ih = await X.ipHash(env, req), cl = await X.clHash(env, b.client), d = jst();
  const t10 = new Date(Date.now() - 600000).toISOString(), t24 = new Date(Date.now() - 86400000).toISOString();
  const cnt = (col, v) => env.DB.prepare('SELECT SUM(CASE WHEN at > ? THEN 1 ELSE 0 END) AS m, COUNT(*) AS d FROM rush_runs WHERE ' + col + ' = ? AND at > ?').bind(t10, v, t24);
  const [qa, qb, qc] = await env.DB.batch([cnt('iphash', ih), cnt('client', cl || '-'), env.DB.prepare('SELECT 1 AS x FROM rush_runs WHERE ' + (cl ? 'client' : 'iphash') + ' = ? AND at > ? AND day = ? AND title = ? LIMIT 1').bind(cl || ih, t24, d, title)]), a = qa.results[0], c = cl ? qb.results[0] : a;
  if (qc.results[0]) return out({ error: '今日はもう挑みました', known: true }, 409);
  if (c.m >= M10 || a.m >= IP10) return out({ error: '挑戦が続いています。10分ほど待ってから、また挑んでください' }, 429);
  if (c.d >= DAY || a.d >= IPDAY) return out({ error: '今日の挑戦回数の上限に達しました。また明日どうぞ' }, 429);
  await X.meta(env); const i = await E.loadOne(title); if (i < 0) return out({ error: '「' + title + '」は収録していません' }, 404);
  const B = E.info(i); if (B.blocked) return out({ error: '「' + B.name + '」は、いま使えません' }, 400);
  const r = await env.DB.prepare('INSERT INTO rush_runs (day, title, display, name, at, iphash, client) VALUES (?,?,?,?,?,?,?)').bind(d, B.title, B.name, name, X.now(), ih, cl).run();
  return out({ id: r.meta.last_row_id, k: 'd' + d, no: lineNo(d), name });
}
const mine = async (X, env, req, x, b) => { const cl = await X.clHash(env, b.client); return x.client ? x.client === cl : !!x.iphash && x.iphash === await X.ipHash(env, req); };   // 始めたブラウザだけ
// POST /api/rush/end … {id, hit:[何人目, 何手目のあと] か null, client}。二度送っても、最初の結果を返す
export async function end(X, env, req) {
  const E = X.E, out = (b, s) => X.json(env, req, b, s); let b; try { b = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  await tables(env); const get = () => env.DB.prepare('SELECT * FROM rush_runs WHERE id = ?').bind(+(b && b.id) || 0).first(); let x = await get();
  if (!x || !await mine(X, env, req, x, b)) return out({ error: 'その挑戦はありません' }, 404);
  if (x.n === null) {
    if (Date.now() - Date.parse(x.at) > LATE) return out({ error: '時間が空いたため、記録できませんでした' }, 410);
    const h = Array.isArray(b.hit) && b.hit.length === 2 && b.hit.every(v => Number.isInteger(v) && v >= 0 && v < 200) ? b.hit : null;
    await X.meta(env); const L = await E.loadDay(lineNo(x.day)), i = await E.loadOne(x.title); if (i < 0 || E.info(i).blocked) return out({ error: 'いま使えない記事です' }, 400);
    const r = E.rush(i, L, h), foe = r.foe ? r.foe.d : '';
    const up = await env.DB.prepare('UPDATE rush_runs SET n = ?, foe = ?, hk = ?, hh = ? WHERE id = ? AND n IS NULL').bind(r.n, foe, h ? h[0] : null, h ? h[1] : null, x.id).run();
    if (up.meta.changes) {
      if (r.n > 0) await env.DB.prepare('INSERT INTO rush_best (day, run, title, display, name, n, foe) VALUES (?,?,?,?,?,?,?) ON CONFLICT(day) DO UPDATE SET run = excluded.run, title = excluded.title, display = excluded.display, name = excluded.name, n = excluded.n, foe = excluded.foe WHERE excluded.n > rush_best.n').bind(x.day, x.id, x.title, x.display, x.name, r.n, foe).run();
      try { await caches.default.delete(CK + x.day); } catch (_) {}
      await X.count(env, r.n > 0 ? 'win' : 'lose', b);
    }
    x = await get();
  }
  const c = await best(env, x.day); return out({ id: x.id, n: x.n, foe: x.foe || '', top: !!c && c.run === x.id, champ: pub(c) });
}
// POST /api/rush/name … {id, name, client} で、自分が出したその日の1位に名前を刻む
export async function name(X, env, req) {
  const out = (b, s) => X.json(env, req, b, s); let b; try { b = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const nm = X.cleanName(b && b.name); if (nm.error) return out({ error: nm.error }, 400); await tables(env);
  const x = await env.DB.prepare('SELECT * FROM rush_runs WHERE id = ?').bind(+b.id || 0).first(); if (!x || x.n === null || !await mine(X, env, req, x, b)) return out({ error: '名前を刻めませんでした' }, 403);
  await env.DB.batch([env.DB.prepare('UPDATE rush_runs SET name = ? WHERE id = ?').bind(nm.name, x.id), env.DB.prepare('UPDATE rush_best SET name = ? WHERE day = ? AND run = ?').bind(nm.name, x.day, x.id)]);
  try { await caches.default.delete(CK + x.day); } catch (_) {}
  return out({ name: nm.name });
}
// 1時間ごとの片付け：回数の上限のための番号を25時間で消す
export async function clean(env, before) { await tables(env); await env.DB.prepare("UPDATE rush_runs SET iphash = '', client = NULL WHERE at < ? AND (iphash <> '' OR client IS NOT NULL)").bind(before).run(); }
// 不適切な名前を非表示にする：{rush: 挑戦の番号}
export async function hide(env, b) { if (!b.rush) return; await tables(env); await env.DB.batch(["UPDATE rush_runs SET name = '（非表示）' WHERE id = ?", "UPDATE rush_best SET name = '（非表示）' WHERE run = ?"].map(q => env.DB.prepare(q).bind(+b.rush))); }
