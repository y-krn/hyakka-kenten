/* 分野の王座（2026-12-30 試作）：戦国武将・合戦と乱・恐竜などの分野ごとに、王者を1つ置く。最初の王者だけは記事（fields.mjs。元は tools/fields.txt）
   ・撮ったモノなら、どの分野の王座にも挑める。勝てば「包丁が合戦と乱の王者」になる
   ・王者が替わるのは、だれかが撮ったモノで挑んで勝ったときだけ。作者「（挑戦者は）他の遊んでる誰かであって、機械的に自動的に出てくるものではない」。自動の試合や入れ替えは足さない
   ・勝敗の計算は、今までの王座戦と同じ（engine.mjs の verdict）。1つのモノが同じ王者に挑めるのは1回
   ・誰の挑戦かは持たない。自分のモノのその後は、端末が覚えた王者の番号で聞きに来る。変換したIPとブラウザの番号は、回数の上限のためだけで、25時間で消す
   ・今までの1つの王座（reigns・challenges）とは表も番号も別。試合の番号は、頭に f を付けて区別する（?c=f12） */
/* 今日の王者（2026-12-31 試作）：王座は1日に1つ。上の分野の代わりに「d日付」を印にして、同じ表と同じ決まりで動かす
   ・その日の最初の王者は、日替わりの記事（daily.mjs。元は tools/daily.txt）。かざした言葉やモノで挑み、勝てば王者になる
   ・王者は守るたびに傷を負い、次の試合は体力が減った状態で始まる。強い言葉が座っても、いろいろなもので挑めば崩せる。使った防衛の回数は field_challenges.df に残し、あとで試合を見直すときも同じ体力から始める
   ・日付（日本時間）が替わると、前の日の王座は閉じ、最後の王者が「その日の王者」として残る。前の日の王座には挑めない */
/* 必殺技を打つ瞬間を遊び手が決める（2026-12-31 試作）：試合は2段階
   ・始める（challenge）：記録を result='open' で置く。同じモノが同じ王者に挑めるのは1回なので、ここで先に使い切る（読み込み直してやり直すことはできない）
   ・打つ（strike）：何回目の行動で打ったか（strike 列。1〜4）を受け取り、settle が同じ計算で勝敗を決める。二度送っても、最初の結果を返す
   ・打たずに閉じた試合は、3分たったあとの最初の読み込みで、自動で打ったものとして決める（sweep）。strike が空の記録は、この仕組みより前の試合 */
import { FIELDS } from './fields.mjs';
import { DAILY } from './daily.mjs';
import { WEAR } from './engine.mjs';   // 防衛の回数 → 王者の始まりの体力
const FD = new Map(FIELDS.map(([k, name, seed]) => [k, { name, seed }]));
export const KEYS = [...FD.keys()];
const DAY0 = '2026-12-31';   // 今日の王者を始めた日（daily.mjs の1行目）
const today = () => new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10), dkey = () => 'd' + today();
const isDay = k => /^d\d{4}-\d{2}-\d{2}$/.test(k), seedOf = k => { if (!isDay(k)) return FD.get(k).seed; const n = DAILY.length, d = Math.round((Date.parse(k.slice(1)) - Date.parse(DAY0)) / 86400000); return DAILY[(d % n + n) % n]; };
const has = k => FD.has(k) || isDay(k) && k.slice(1) >= DAY0 && k <= dkey();
const M10 = 30, DAY = 200, IP10 = 150, IPDAY = 1000;   // 挑戦の回数の上限（ブラウザごと・回線ごと）
const LATE = 180000;   // 始めた試合の勝敗を、遊び手の操作なしで決めるまでの時間（3分）
const show = t => t.replace(/ \(.*\)$/, '');

let OK = false;
export async function tables(env) {   // 表がなければ作る（同じものを schema.sql にも書く）
  if (OK) return;
  await env.DB.batch([
    'CREATE TABLE IF NOT EXISTS field_reigns (id INTEGER PRIMARY KEY AUTOINCREMENT, field TEXT NOT NULL, no INTEGER NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, holder TEXT NOT NULL, own INTEGER NOT NULL DEFAULT 0, started_at TEXT NOT NULL, ended_at TEXT, ended_by TEXT, ended_ch INTEGER, defenses INTEGER NOT NULL DEFAULT 0, UNIQUE(field, no))',
    'CREATE TABLE IF NOT EXISTS field_challenges (id INTEGER PRIMARY KEY AUTOINCREMENT, reign_id INTEGER NOT NULL, field TEXT NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, name TEXT NOT NULL, result TEXT NOT NULL, how TEXT, at TEXT NOT NULL, iphash TEXT NOT NULL, client TEXT, strike INTEGER, df INTEGER, UNIQUE(reign_id, title))',
    'CREATE INDEX IF NOT EXISTS fdr_open ON field_reigns(ended_at, field)',
    'CREATE INDEX IF NOT EXISTS fdc_field ON field_challenges(field, id)',
    'CREATE INDEX IF NOT EXISTS fdc_ip ON field_challenges(iphash, at)',
    'CREATE INDEX IF NOT EXISTS fdc_cl ON field_challenges(client, at)',
  ].map(q => env.DB.prepare(q)));
  const cols = (await env.DB.prepare('PRAGMA table_info(field_challenges)').all()).results.map(c => c.name);   // あとから足した列。古い記録は空
  for (const c of ['strike', 'df']) if (!cols.includes(c)) await env.DB.prepare('ALTER TABLE field_challenges ADD COLUMN ' + c + ' INTEGER').run().catch(e => { if (!/duplicate/i.test(String(e))) throw e; });
  await env.DB.prepare("CREATE INDEX IF NOT EXISTS fdc_open ON field_challenges(at) WHERE result = 'open'").run();
  OK = true;
}
const seedRow = k => { const t = seedOf(k); return { id: 0, field: k, no: 1, title: t, display: show(t), holder: '', own: 0, defenses: 0 }; };
const pub = r => ({ id: r.id, k: r.field, no: r.no, title: r.title, display: r.display, holder: r.holder, own: r.own, defenses: r.defenses });
const COLS = 'id, field, no, title, display, holder, own, started_at, ended_at, defenses';
const open = (env, k) => env.DB.prepare('SELECT ' + COLS + ' FROM field_reigns WHERE ended_at IS NULL AND field = ? ORDER BY no DESC LIMIT 1').bind(k).first();

// GET /api/field … すべての分野の、いまの王者。15秒だけ使い回す
const KEY = 'https://hyakkakenten.com/__cache/field2/';
export async function all(X, env, req, ctx) {
  try { const h = await caches.default.match(KEY); if (h) return X.json(env, req, await h.json()); } catch (_) {}
  await tables(env);
  const by = new Map((await env.DB.prepare("SELECT " + COLS + " FROM field_reigns WHERE ended_at IS NULL AND field NOT LIKE 'd20%'").all()).results.map(r => [r.field, r]));
  const body = { list: KEYS.map(k => pub(by.get(k) || seedRow(k))) };
  try { const p = caches.default.put(KEY, new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=15' } })); if (ctx) ctx.waitUntil(p); } catch (_) {}
  return X.json(env, req, body);
}
// GET /api/field/one?k=分野 … その分野の王者・最近の試合・いまの王者ともう戦ったモノ（挑んだモノと、王座を奪われた前の王者）
export async function one(X, env, req, k) {
  if (!has(k)) return X.json(env, req, { error: 'bad' }, 400);
  return X.json(env, req, await oneBody(env, k));
}
async function oneBody(env, k) {
  await tables(env);
  const c = await open(env, k) || seedRow(k);
  const [rec, met] = await env.DB.batch([
    env.DB.prepare("SELECT c.id, c.display, c.name, c.result, c.at, r.display AS cdisplay FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE c.field = ? AND c.result <> 'open' ORDER BY c.id DESC LIMIT 8").bind(k),
    env.DB.prepare('SELECT title AS t FROM field_challenges WHERE reign_id = ? UNION SELECT title FROM field_reigns WHERE field = ? AND no = ?').bind(c.id, k, c.no - 1),
  ]);
  return { champ: pub(c), recent: rec.results.map(x => ({ ...x, id: 'f' + x.id })), met: met.results.map(x => x.t) };
}
// GET /api/day … 今日の王者・最近の試合・いまの王者ともう戦ったもの。10秒だけ使い回す
const DK = 'https://hyakkakenten.com/__cache/day/';
export async function day(X, env, req, ctx) {
  const k = dkey();
  try { const h = await caches.default.match(DK + k); if (h) return X.json(env, req, await h.json()); } catch (_) {}
  await sweep(X, env);
  const body = { k, seed: seedOf(k), ...await oneBody(env, k) };
  try { const p = caches.default.put(DK + k, new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=10' } })); if (ctx) ctx.waitUntil(p); } catch (_) {}
  return X.json(env, req, body);
}
// GET /api/day/past … きのうまでの「その日の王者」（新しい順に60日ぶん）。だれも挑まなかった日は、最初の王者がそのまま残る
export async function past(X, env, req) {
  await tables(env);
  const t = Date.parse(today()), L = []; for (let i = 1; i <= 60; i++) { const d = new Date(t - i * 86400000).toISOString().slice(0, 10); if (d < DAY0) break; L.push('d' + d); }
  if (!L.length) return X.json(env, req, { list: [] });
  const q = await env.DB.prepare('SELECT r.id, r.field, r.no, r.title, r.display, r.holder, r.own, r.defenses FROM field_reigns r JOIN (SELECT field, MAX(no) AS no FROM field_reigns WHERE field >= ? AND field <= ? GROUP BY field) m ON m.field = r.field AND m.no = r.no').bind(L[L.length - 1], L[0]).all();
  const by = new Map(q.results.map(r => [r.field, r])); return X.json(env, req, { list: L.map(k => ({ ...pub(by.get(k) || seedRow(k)), seed: show(seedOf(k)) })) });
}
// POST /api/field/name … {reign, name, client} で、自分が取った王座に名前を刻む。挑んだブラウザの番号が合うときだけ（番号は25時間で消えるので、そのあとは変えられない）
export async function name(X, env, req) {
  let b; try { b = await req.json(); } catch (_) { return X.json(env, req, { error: '送信内容を読めませんでした' }, 400); }
  const nm = X.cleanName(b && b.name); if (nm.error) return X.json(env, req, { error: nm.error }, 400);
  await tables(env); const cl = await X.clHash(env, b.client);
  const r = cl && await env.DB.prepare('SELECT r.id, r.field, c.id AS cid FROM field_reigns r JOIN field_reigns p ON p.field = r.field AND p.no = r.no - 1 JOIN field_challenges c ON c.id = p.ended_ch WHERE r.id = ? AND r.own = 1 AND c.client = ?').bind(+b.reign || 0, cl).first();
  if (!r) return X.json(env, req, { error: '名前を刻めませんでした' }, 403);
  await env.DB.batch([env.DB.prepare('UPDATE field_reigns SET holder = ? WHERE id = ?').bind(nm.name, r.id), env.DB.prepare('UPDATE field_challenges SET name = ? WHERE id = ?').bind(nm.name, r.cid)]);
  try { await caches.default.delete(DK + r.field); } catch (_) {}
  return X.json(env, req, { name: nm.name });
}
// GET /api/field/reigns?ids=1,2 … 王者だったモノのその後（端末が、自分のモノの番号で聞く。聞かれたことは残さない）
export async function reigns(X, env, req, ids) {
  const L = [...new Set(String(ids || '').split(',').filter(x => /^\d{1,9}$/.test(x)).map(Number))].slice(0, 24);
  if (!L.length) return X.json(env, req, { list: [] });
  await tables(env);
  const IN = L.map(() => '?').join(','), [a, b] = await env.DB.batch([
    env.DB.prepare('SELECT ' + COLS + ', ended_by, ended_ch FROM field_reigns WHERE id IN (' + IN + ')').bind(...L),
    env.DB.prepare("SELECT id, reign_id, display FROM field_challenges WHERE result IN ('lose','draw') AND reign_id IN (" + IN + ') ORDER BY id DESC LIMIT 300').bind(...L)]);
  return X.json(env, req, { list: a.results.map(r => { const w = b.results.filter(x => x.reign_id === r.id).slice(0, 3).map(x => ({ id: 'f' + x.id, n: x.display })); return { ...pub(r), by: r.ended_by || '', ch: r.ended_ch ? 'f' + r.ended_ch : '', beat: w, st: r.ended_at ? 'lost' : 'on' }; }) });
}
// GET /api/challenge/f番号 … 試合の記録
export const row = async (env, id) => { await tables(env); return env.DB.prepare('SELECT c.id, c.reign_id, c.field, c.title, c.display, c.name, c.result, c.how, c.at, c.strike, c.df, r.no, r.title AS ctitle, r.display AS cdisplay FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE c.id = ?').bind(id).first(); };
export async function get(X, env, req, id) {
  const x = await row(env, id); if (!x || x.result === 'open') return X.json(env, req, { error: 'その挑戦の記録はありません' }, 404);
  const d = await env.DB.prepare("SELECT COUNT(*) AS n FROM field_challenges WHERE reign_id = ? AND id <= ? AND result IN ('lose','draw')").bind(x.reign_id, x.id).first();
  return X.json(env, req, { id: 'f' + x.id, field: x.field, reignNo: x.no, df: x.df || 0, result: x.result, how: x.how, at: x.at, name: x.name, strike: x.strike || 0, champ: { title: x.ctitle, display: x.cdisplay, defenses: d.n }, challenger: { title: x.title, display: x.display } });
}
// POST /api/field/challenge … {title, field, champ:{no,title}, name, client, proof} で、その分野の王者に挑む
export async function challenge(X, env, req, ctx) {
  const E = X.E, out = (b, s) => X.json(env, req, b, s);
  let body; try { body = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const title = String(body && body.title || '').trim().slice(0, 200), k = String(body && body.field || '');
  if (!title || !has(k)) return out({ error: '挑むモノを選んでください' }, 400);
  if (env.AI && !await X.proofOk(env, title, body.client, body.proof)) return out({ error: '王座に挑めるのは、カメラにかざしたものだけです' }, 403);
  const nm = X.cleanName(body.name); if (nm.error) return out({ error: nm.error }, 400);
  await tables(env);
  const ih = await X.ipHash(env, req), cl = await X.clHash(env, body.client);
  const t10 = new Date(Date.now() - 600000).toISOString(), t24 = new Date(Date.now() - 86400000).toISOString();
  const cnt = (col, v) => env.DB.prepare('SELECT SUM(CASE WHEN at > ? THEN 1 ELSE 0 END) AS m, COUNT(*) AS d FROM field_challenges WHERE ' + col + ' = ? AND at > ?').bind(t10, v, t24);
  const [a, b] = (await env.DB.batch([cnt('iphash', ih), cnt('client', cl || '-')])).map(r => r.results[0]);
  if ((cl ? b.m : a.m) >= M10) return out({ error: '挑戦が続いています。10分ほど待ってから、また挑んでください' }, 429);
  if ((cl ? b.d : a.d) >= DAY) return out({ error: '今日の挑戦回数の上限に達しました。また明日どうぞ' }, 429);
  if (a.m >= IP10 || a.d >= IPDAY) return out({ error: 'この回線からの挑戦が集中しています。しばらく待ってから挑んでください' }, 429);

  await X.meta(env); await sweep(X, env);
  if (isDay(k) && k !== dkey()) { const n = await open(env, dkey()) || seedRow(dkey()); return out({ error: '日付が替わり、王者が「' + n.display + '」になりました', changed: true, champ: pub(n) }, 409); }
  const t = X.now(); let c = await open(env, k);
  if (!c) {   // はじめての挑戦：最初の王者を置く
    const s = seedRow(k);
    await env.DB.prepare("INSERT OR IGNORE INTO field_reigns (field, no, title, display, holder, started_at) VALUES (?,1,?,?,'',?)").bind(k, s.title, s.display, t).run();
    c = await open(env, k); if (!c) return out({ error: '王座の準備ができませんでした。もう一度挑んでください' }, 503);
  }
  const want = body.champ || {}; if (want.no !== c.no || want.title !== c.title) return out({ error: '王者が「' + c.display + '」に変わりました', changed: true, champ: pub(c) }, 409);
  const bi = await E.loadOne(title); if (bi < 0) return out({ error: '「' + title + '」は収録していません' }, 404);
  const B = E.info(bi); if (B.blocked) return out({ error: '「' + B.name + '」は、いま使えません' }, 400);
  if (B.title === c.title) return out({ error: 'それはいまの王者です' }, 400);
  const met = await env.DB.prepare('SELECT id FROM field_challenges WHERE reign_id = ?1 AND title = ?2 UNION SELECT ended_ch FROM field_reigns WHERE field = ?3 AND no = ?4 AND title = ?2 LIMIT 1').bind(c.id, B.title, k, c.no - 1).first();
  const again = id => out({ error: '「' + B.name + '」は、もう「' + c.display + '」と戦いました', known: id ? { id: 'f' + id } : null }, 409);
  if (met) return again(met.id);
  const ins = await env.DB.prepare("INSERT OR IGNORE INTO field_challenges (reign_id, field, title, display, name, result, at, iphash, client, df) VALUES (?,?,?,?,?,'open',?,?,?,?)")
    .bind(c.id, k, B.title, B.name, nm.name, t, ih, cl, c.defenses).run();
  if (!ins.meta.changes) { const s = await env.DB.prepare('SELECT id FROM field_challenges WHERE reign_id = ? AND title = ?').bind(c.id, B.title).first(); return again(s && s.id); }
  return out({ id: 'f' + ins.meta.last_row_id, field: k, reignNo: c.no, df: c.defenses, open: true, champ: { id: c.id, title: c.title, display: c.display, defenses: c.defenses }, challenger: { title: B.title, display: B.name }, name: nm.name });
}
const OPEN = 'SELECT c.id, c.reign_id, c.field, c.title, c.display, c.name, c.result, c.how, c.at, c.iphash, c.client, c.strike, c.df, r.no, r.title AS ctitle, r.display AS cdisplay FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE ';
// 始めた試合の勝敗を決める。n：何回目の行動で打ったか（0 は打たずに終わった。自動で打つ回になる）
async function settle(X, env, x, n, b) {
  const E = X.E, t = X.now(); await X.meta(env);
  const ai = await E.loadOne(x.ctitle), bi = await E.loadOne(x.title), v = bi < 0 || E.info(bi).blocked ? { w: x.ctitle, kind: '不戦敗', how: '挑戦者が収録から外れていたため不戦敗' }
    : ai < 0 || E.info(ai).blocked ? { w: x.title, kind: '不戦勝', how: '王者が収録から外れていたため不戦勝' } : E.verdict(ai, bi, { i: bi, n }, { [ai]: WEAR(x.df) });
  let result = v.w === x.title ? 'win' : v.w === null ? 'draw' : 'lose';
  const up0 = await env.DB.prepare("UPDATE field_challenges SET result = ?, how = ?, strike = ? WHERE id = ? AND result = 'open'").bind(result, v.how, n || 4, x.id).run();
  if (!up0.meta.changes) return false;   // ほかの読み込みが先に決めた
  if (result === 'win') {   // 前の王者を降ろすのと、新しい王者を置くのは、必ず一緒に行う（ended_ch が自分の試合のときだけ置く）
    const [up] = await env.DB.batch([
      env.DB.prepare('UPDATE field_reigns SET ended_at = ?, ended_by = ?, ended_ch = ? WHERE id = ? AND ended_at IS NULL').bind(t, x.display, x.id, x.reign_id),
      env.DB.prepare('INSERT INTO field_reigns (field, no, title, display, holder, own, started_at) SELECT field, no + 1, ?, ?, ?, 1, ? FROM field_reigns WHERE id = ? AND ended_ch = ?').bind(x.title, x.display, x.name, t, x.reign_id, x.id),
    ]);
    if (!up.meta.changes) { result = 'late'; await env.DB.prepare("UPDATE field_challenges SET result = 'late' WHERE id = ?").bind(x.id).run(); }
  } else await env.DB.prepare('UPDATE field_reigns SET defenses = defenses + 1 WHERE id = ? AND ended_at IS NULL').bind(x.reign_id).run();
  try { await caches.default.delete(isDay(x.field) ? DK + x.field : KEY); } catch (_) {}
  if (b) await X.count(env, result, b);
  return true;
}
// 打たずに閉じた試合を片付ける。1回の読み込みで2試合まで
async function sweep(X, env) {
  await tables(env);
  const q = await env.DB.prepare(OPEN + "c.result = 'open' AND c.at < ? ORDER BY c.at LIMIT 2").bind(new Date(Date.now() - LATE).toISOString()).all();
  for (const x of q.results) await settle(X, env, x, 0, null);
}
// POST /api/field/strike … {id, n, client} で、必殺技を打った回を送る。勝敗が返る
export async function strike(X, env, req) {
  const out = (b, s) => X.json(env, req, b, s); let body; try { body = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const id = +String(body && body.id || '').replace(/^f/, ''), n = Number.isInteger(body && body.n) && body.n >= 1 && body.n <= 4 ? body.n : 0; if (!Number.isInteger(id) || id < 1) return out({ error: 'その試合はありません' }, 404);
  await tables(env); const get1 = () => env.DB.prepare(OPEN + 'c.id = ?').bind(id).first(); let x = await get1(); if (!x) return out({ error: 'その試合はありません' }, 404);
  const cl = await X.clHash(env, body.client); if (x.client ? x.client !== cl : x.iphash !== await X.ipHash(env, req)) return out({ error: 'その試合はありません' }, 404);   // 始めたブラウザだけが打てる
  if (x.result === 'open') { await settle(X, env, x, Date.now() - Date.parse(x.at) > LATE ? 0 : n, body); x = await get1(); }
  const [q1, q2, q3] = await env.DB.batch([env.DB.prepare('SELECT defenses, ended_ch FROM field_reigns WHERE id = ?').bind(x.reign_id), env.DB.prepare('SELECT ' + COLS + ' FROM field_reigns WHERE ended_at IS NULL AND field = ?').bind(x.field), env.DB.prepare('SELECT id FROM field_reigns WHERE field = ? AND no = ?').bind(x.field, x.no + 1)]);
  const r = q1.results[0], cur = q2.results[0] ? pub(q2.results[0]) : null, win = x.result === 'win', gone = !win && x.result !== 'late' && !!r.ended_ch;   // gone：試合のあいだに、王者が別の挑戦者に倒されていた
  return out({ id: 'f' + x.id, field: x.field, reignNo: x.no, df: x.df || 0, reign: win && q3.results[0] ? q3.results[0].id : 0, result: x.result, gone, now: x.result === 'late' || gone ? cur : null, cur, champ: { id: x.reign_id, title: x.ctitle, display: x.cdisplay, defenses: r.defenses }, challenger: { title: x.title, display: x.display }, how: x.how, strike: x.strike, name: x.name });
}
// 1時間ごとの片付け：回数の上限のための番号を25時間で消す
export async function clean(env, before) { await tables(env); await env.DB.prepare("UPDATE field_challenges SET iphash = '', client = NULL WHERE at < ? AND (iphash <> '' OR client IS NOT NULL)").bind(before).run(); }
// 不適切な名前を非表示にする：{field_challenge: 番号} / {field_reign: 番号}
export async function hide(env, b) {
  if (b.field_challenge) await env.DB.prepare("UPDATE field_challenges SET name = '（非表示）' WHERE id = ?").bind(+String(b.field_challenge).replace(/^f/, '')).run();
  if (b.field_reign) await env.DB.prepare("UPDATE field_reigns SET holder = '（非表示）' WHERE id = ?").bind(b.field_reign).run();
}
