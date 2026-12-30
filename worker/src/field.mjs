/* 分野の王座（2026-12-30 試作）：戦国武将・合戦と乱・恐竜などの分野ごとに、王者を1つ置く。顔ぶれは fields.mjs（元は tools/fields.txt）
   ・撮ったモノなら、どの分野の王座にも挑める。勝てば「やかんが戦国武将の王者」になる
   ・モノが王者になると、翌日から毎日0時（日本時間）に、その分野の記事が1つずつ王座を取り返しに来る。だんだん手ごわい順。負けたら、その記事が王者に戻る。全員をしりぞけたら制覇で、王座は分野の記事に戻る
   ・取り返しの試合は、だれかが画面を開いたときに、たまっている分を1回の呼び出しで1試合ずつ計算する（tick）。試合の日時は、来るはずだった日の0時にする。勝敗は記事のデータで決まるので、いつ計算しても同じ
   ・勝敗の計算は、今までの王座戦と同じ（engine.mjs の verdict）。モノが同じ王者に挑めるのは、同じ分野で7日に1回
   ・誰の挑戦かは持たない。自分のモノのその後は、端末が覚えた王者の番号で聞きに来る。変換したIPとブラウザの番号は、回数の上限のためだけで、25時間で消す
   ・今までの1つの王座（reigns・challenges）とは表も番号も別。試合の番号は、頭に f を付けて区別する（?c=f12） */
import { FIELDS } from './fields.mjs';
const FD = new Map(FIELDS.map(([k, name, seed, l]) => [k, { name, seed, list: l.split('|') }]));
export const KEYS = [...FD.keys()];
const M10 = 30, DAY = 200, IP10 = 150, IPDAY = 1000;   // 挑戦の回数の上限（ブラウザごと・回線ごと）
const DM = 864e5, jday = t => Math.floor((Date.parse(t) + 9 * 36e5) / DM), show = t => t.replace(/ \(.*\)$/, '');
const hash = t => { let a = 0x811c9dc5; for (const c of t) a = Math.imul(a ^ c.codePointAt(0), 0x01000193) >>> 0; a ^= a >>> 15; a = Math.imul(a, 0x2c1b3c6d) >>> 0; return (a ^ a >>> 12) >>> 0; };
// 取り返しに来る順：勝ちやすい順の表を、前後3つほど入れ替える。王座を奪った相手（from）と、同じ記事は来ない
export const queue = (k, id, title, from) => FD.get(k).list.filter(t => t !== title && t !== from).map((t, i) => [i + hash(id + '/' + t) % 7000 / 1000, t]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
export const due = r => r.own && !r.ended_at ? Math.max(0, Math.min(jday(new Date().toISOString()) - jday(r.started_at), queue(r.field, r.id, r.title, r.from_t).length) - r.n) : 0;

let OK = false;
export async function tables(env) {   // 表がなければ作る（同じものを schema.sql にも書く）
  if (OK) return;
  await env.DB.batch([
    'CREATE TABLE IF NOT EXISTS field_reigns (id INTEGER PRIMARY KEY AUTOINCREMENT, field TEXT NOT NULL, no INTEGER NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, holder TEXT NOT NULL, own INTEGER NOT NULL DEFAULT 0, from_t TEXT, n INTEGER NOT NULL DEFAULT 0, started_at TEXT NOT NULL, ended_at TEXT, ended_by TEXT, ended_ch INTEGER, defenses INTEGER NOT NULL DEFAULT 0, UNIQUE(field, no))',
    'CREATE TABLE IF NOT EXISTS field_challenges (id INTEGER PRIMARY KEY AUTOINCREMENT, reign_id INTEGER NOT NULL, field TEXT NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, name TEXT NOT NULL, own INTEGER NOT NULL DEFAULT 0, result TEXT NOT NULL, how TEXT, at TEXT NOT NULL, iphash TEXT NOT NULL, client TEXT, UNIQUE(reign_id, title, own))',
    'CREATE INDEX IF NOT EXISTS fdr_open ON field_reigns(ended_at, field)',
    'CREATE INDEX IF NOT EXISTS fdc_field ON field_challenges(field, id)',
    'CREATE INDEX IF NOT EXISTS fdc_at ON field_challenges(field, at)',
    'CREATE INDEX IF NOT EXISTS fdc_ip ON field_challenges(iphash, at)',
    'CREATE INDEX IF NOT EXISTS fdc_cl ON field_challenges(client, at)',
  ].map(q => env.DB.prepare(q)));
  OK = true;
}
const seedRow = k => { const t = FD.get(k).seed; return { id: 0, field: k, no: 1, title: t, display: show(t), holder: '', own: 0, defenses: 0, n: 0 }; };
const pub = r => ({ id: r.id, k: r.field, no: r.no, title: r.title, display: r.display, holder: r.holder, own: r.own, defenses: r.defenses, due: r.id ? due(r) : 0 });
const COLS = 'id, field, no, title, display, holder, own, from_t, n, started_at, ended_at, defenses';
const open = (env, k) => env.DB.prepare('SELECT ' + COLS + ' FROM field_reigns WHERE ended_at IS NULL AND field = ? ORDER BY no DESC LIMIT 1').bind(k).first();

// GET /api/field … すべての分野の、いまの王者。15秒だけ使い回す（日付が変わったら作り直す）
const KEY = () => 'https://hyakkakenten.com/__cache/field/' + jday(new Date().toISOString());
export async function all(X, env, req, ctx) {
  try { const h = await caches.default.match(KEY()); if (h) return X.json(env, req, await h.json()); } catch (_) {}
  await tables(env);
  const by = new Map((await env.DB.prepare('SELECT ' + COLS + ' FROM field_reigns WHERE ended_at IS NULL').all()).results.map(r => [r.field, r]));
  const body = { list: KEYS.map(k => pub(by.get(k) || seedRow(k))) };
  try { const p = caches.default.put(KEY(), new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=15' } })); if (ctx) ctx.waitUntil(p); } catch (_) {}
  return X.json(env, req, body);
}
// POST /api/field/tick {k} … たまっている取り返しの試合を1つだけ計算し、いまの王者を返す（due が残っていれば、画面がもう一度呼ぶ）
export async function tick(X, env, req) {
  let k = ''; try { k = String((await req.json()).k); } catch (_) {}
  if (!FD.has(k)) return X.json(env, req, { error: 'bad' }, 400);
  await tables(env); const c = await open(env, k);
  if (c && due(c)) { await fight(X, env, c); try { await caches.default.delete(KEY()); } catch (_) {} }
  return X.json(env, req, { champ: pub(await open(env, k) || seedRow(k)) });
}
// 同時に呼ばれても1回だけ進むように、どの書き込みも「n がまだ進んでいないとき」に限る。1つのまとまりで行い、途中では止まらない
async function fight(X, env, c) {
  const E = X.E, Q = queue(c.field, c.id, c.title, c.from_t), who = Q[c.n], at = new Date((jday(c.started_at) + 1 + c.n) * DM - 9 * 36e5).toISOString(), last = c.n + 1 >= Q.length;
  await X.meta(env);
  const [ai, bi] = [await E.loadOne(c.title), await E.loadOne(who)], bad = i => i < 0 || E.info(i).blocked;
  const live = 'SELECT 1 FROM field_reigns WHERE id = ?1 AND n = ?2 AND ended_at IS NULL';
  if (bad(bi) && !bad(ai)) {   // 相手が収録から外れていた：その日は来なかったことにして進む
    await env.DB.prepare('UPDATE field_reigns SET n = n + 1 WHERE id = ? AND n = ? AND ended_at IS NULL').bind(c.id, c.n).run(); return; }
  const nm = bad(bi) ? show(who) : E.info(bi).name, v = bad(ai) ? { w: who, how: '王者が収録から外れていたため不戦勝' } : E.verdict(ai, bi), win = !bad(ai) && v.w !== null && v.w !== E.info(ai).title || bad(ai);
  const L = [env.DB.prepare("INSERT OR IGNORE INTO field_challenges (reign_id, field, title, display, name, own, result, how, at, iphash) SELECT ?1, ?3, ?4, ?5, '', 0, ?6, ?7, ?8, '' WHERE EXISTS (" + live + ')').bind(c.id, c.n, c.field, who, nm, win ? 'win' : v.w === null ? 'draw' : 'lose', v.how, at)];
  const put = (t, d) => env.DB.prepare("INSERT INTO field_reigns (field, no, title, display, holder, started_at) SELECT ?3, ?4, ?5, ?6, '', ?7 WHERE EXISTS (" + live + ')').bind(c.id, c.n, c.field, c.no + 1, t, d, at);
  const end = by => env.DB.prepare('UPDATE field_reigns SET n = n + 1, defenses = defenses + ?4, ended_at = ?3, ended_by = ?5, ended_ch = (SELECT id FROM field_challenges WHERE reign_id = ?1 AND title = ?6 AND own = 0) WHERE id = ?1 AND n = ?2 AND ended_at IS NULL').bind(c.id, c.n, at, by ? 0 : 1, by, who);
  if (win) L.push(put(who, nm), end(nm));
  else if (last) { const t = queue(c.field, c.id + 'x', c.title, '')[0]; L.push(put(t, show(t)), end(null)); }   // 制覇：王座は分野の記事に戻る
  else L.push(env.DB.prepare('UPDATE field_reigns SET n = n + 1, defenses = defenses + 1 WHERE id = ? AND n = ? AND ended_at IS NULL').bind(c.id, c.n));
  try { await env.DB.batch(L); } catch (e) { const x = await open(env, c.field); if (x && x.id === c.id && x.n === c.n) throw e; }   // 同時に進んでいたときの重なりは、もう済んでいるので構わない
}
// GET /api/field/one?k=分野 … その分野の王者・最近の試合・いまの王者と7日のうちに戦ったモノ
export async function one(X, env, req, k) {
  if (!FD.has(k)) return X.json(env, req, { error: 'bad' }, 400);
  await tables(env);
  const c = await open(env, k) || seedRow(k), t7 = new Date(Date.now() - 7 * DM).toISOString();
  const [rec, met] = await env.DB.batch([
    env.DB.prepare('SELECT c.id, c.display, c.name, c.result, c.at, r.display AS cdisplay FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE c.field = ? ORDER BY c.id DESC LIMIT 8').bind(k),
    env.DB.prepare(MET('CASE WHEN c.title = ?2 THEN r.title ELSE c.title END AS t') + ' AND (c.title = ?2 OR r.title = ?2)').bind(k, c.title, t7, c.id),
  ]);
  return X.json(env, req, { champ: pub(c), recent: rec.results.map(x => ({ ...x, id: 'f' + x.id })), met: met.results.map(x => x.t) });
}
const MET = col => 'SELECT ' + col + ' FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE c.field = ?1 AND (c.at > ?3 OR c.reign_id = ?4)'   /* 7日のうち、または、いまの王者になってから */;
// GET /api/field/reigns?ids=1,2 … 王者だったモノのその後（端末が、自分のモノの番号で聞く。聞かれたことは残さない）
export async function reigns(X, env, req, ids) {
  const L = [...new Set(String(ids || '').split(',').filter(x => /^\d{1,9}$/.test(x)).map(Number))].slice(0, 24);
  if (!L.length) return X.json(env, req, { list: [] });
  await tables(env);
  const IN = L.map(() => '?').join(','), [a, b] = await env.DB.batch([
    env.DB.prepare('SELECT ' + COLS + ', ended_by, ended_ch FROM field_reigns WHERE id IN (' + IN + ')').bind(...L),
    env.DB.prepare("SELECT id, reign_id, display FROM field_challenges WHERE result IN ('lose','draw') AND reign_id IN (" + IN + ') ORDER BY id DESC LIMIT 300').bind(...L)]);
  return X.json(env, req, { list: a.results.map(r => { const w = b.results.filter(x => x.reign_id === r.id).slice(0, 3).map(x => ({ id: 'f' + x.id, n: x.display })); return { ...pub(r), by: r.ended_by || '', ch: r.ended_ch ? 'f' + r.ended_ch : '', beat: w, st: !r.ended_at ? 'on' : r.ended_by ? 'lost' : 'all' }; }) });
}
// GET /api/challenge/f番号 … 試合の記録
export const row = async (env, id) => { await tables(env); return env.DB.prepare('SELECT c.id, c.reign_id, c.field, c.title, c.display, c.name, c.result, c.how, c.at, r.no, r.title AS ctitle, r.display AS cdisplay FROM field_challenges c JOIN field_reigns r ON r.id = c.reign_id WHERE c.id = ?').bind(id).first(); };
export async function get(X, env, req, id) {
  const x = await row(env, id); if (!x) return X.json(env, req, { error: 'その挑戦の記録はありません' }, 404);
  const d = await env.DB.prepare("SELECT COUNT(*) AS n FROM field_challenges WHERE reign_id = ? AND id <= ? AND result IN ('lose','draw')").bind(x.reign_id, x.id).first();
  return X.json(env, req, { id: 'f' + x.id, field: x.field, reignNo: x.no, result: x.result, how: x.how, at: x.at, name: x.name, champ: { title: x.ctitle, display: x.cdisplay, defenses: d.n }, challenger: { title: x.title, display: x.display } });
}
// POST /api/field/challenge … {title, field, champ:{no,title}, name, client, proof} で、その分野の王者に挑む
export async function challenge(X, env, req, ctx) {
  const E = X.E, out = (b, s) => X.json(env, req, b, s);
  let body; try { body = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const title = String(body && body.title || '').trim().slice(0, 200), k = String(body && body.field || '');
  if (!title || !FD.has(k)) return out({ error: '挑むモノを選んでください' }, 400);
  if (env.AI && !await X.proofOk(env, title, body.client, body.proof)) return out({ error: '王座に挑めるのは、撮ったモノだけです' }, 403);
  const nm = X.cleanName(body.name); if (nm.error) return out({ error: nm.error }, 400);
  await tables(env);
  const ih = await X.ipHash(env, req), cl = await X.clHash(env, body.client);
  const t10 = new Date(Date.now() - 600000).toISOString(), t24 = new Date(Date.now() - 86400000).toISOString();
  const cnt = (col, v) => env.DB.prepare('SELECT SUM(CASE WHEN at > ? THEN 1 ELSE 0 END) AS m, COUNT(*) AS d FROM field_challenges WHERE ' + col + ' = ? AND at > ?').bind(t10, v, t24);
  const [a, b] = (await env.DB.batch([cnt('iphash', ih), cnt('client', cl || '-')])).map(r => r.results[0]);
  if ((cl ? b.m : a.m) >= M10) return out({ error: '挑戦が続いています。10分ほど待ってから、また挑んでください' }, 429);
  if ((cl ? b.d : a.d) >= DAY) return out({ error: '今日の挑戦回数の上限に達しました。また明日どうぞ' }, 429);
  if (a.m >= IP10 || a.d >= IPDAY) return out({ error: 'この回線からの挑戦が集中しています。しばらく待ってから挑んでください' }, 429);

  await X.meta(env);
  const t = X.now(); let c = await open(env, k);
  if (!c) {   // はじめての挑戦：最初の王者を置く
    const s = seedRow(k);
    await env.DB.prepare("INSERT OR IGNORE INTO field_reigns (field, no, title, display, holder, started_at) VALUES (?,1,?,?,'',?)").bind(k, s.title, s.display, t).run();
    c = await open(env, k); if (!c) return out({ error: '王座の準備ができませんでした。もう一度挑んでください' }, 503);
  }
  if (due(c)) return out({ error: '王座の試合を進めています。もう一度挑んでください', changed: true, champ: pub(c) }, 409);   // 取り返しの試合が先
  const want = body.champ || {}; if (want.no !== c.no || want.title !== c.title) return out({ error: '王者が「' + c.display + '」に変わりました', changed: true, champ: pub(c) }, 409);
  const bi = await E.loadOne(title); if (bi < 0) return out({ error: '「' + title + '」は収録していません' }, 404);
  const B = E.info(bi); if (B.blocked) return out({ error: '「' + B.name + '」は、いま使えません' }, 400);
  if (B.title === c.title) return out({ error: 'それはいまの王者です' }, 400);
  const met = await env.DB.prepare(MET('c.id') + ' AND ((c.title = ?2 AND r.title = ?5) OR (c.title = ?5 AND r.title = ?2)) ORDER BY c.id DESC LIMIT 1').bind(k, B.title, new Date(Date.now() - 7 * DM).toISOString(), c.id, c.title).first();
  const again = id => out({ error: '「' + B.name + '」は、もう「' + c.display + '」と戦いました', known: id ? { id: 'f' + id } : null }, 409);
  if (met) return again(met.id);
  const ai = await E.loadOne(c.title), v = ai < 0 || E.info(ai).blocked ? { w: B.title, kind: '不戦勝', how: '王者が収録から外れていたため不戦勝' } : E.verdict(ai, bi);
  let result = v.w === B.title ? 'win' : v.w === null ? 'draw' : 'lose';
  const ins = await env.DB.prepare('INSERT OR IGNORE INTO field_challenges (reign_id, field, title, display, name, own, result, how, at, iphash, client) VALUES (?,?,?,?,?,1,?,?,?,?,?)')
    .bind(c.id, k, B.title, B.name, nm.name, result, v.how, t, ih, cl).run();
  if (!ins.meta.changes) { const s = await env.DB.prepare('SELECT id FROM field_challenges WHERE reign_id = ? AND title = ? AND own = 1').bind(c.id, B.title).first(); return again(s && s.id); }
  const cid = ins.meta.last_row_id; let gone = false, mine = 0;   // gone：勝敗を決めているあいだに、王者が別の挑戦者に倒されていた
  if (result === 'win') {   // 前の王者を降ろすのと、新しい王者を置くのは、必ず一緒に行う（ended_ch が自分の試合のときだけ置く）
    const [up] = await env.DB.batch([
      env.DB.prepare('UPDATE field_reigns SET ended_at = ?, ended_by = ?, ended_ch = ? WHERE id = ? AND ended_at IS NULL').bind(t, B.name, cid, c.id),
      env.DB.prepare('INSERT INTO field_reigns (field, no, title, display, holder, own, from_t, started_at) SELECT field, no + 1, ?, ?, ?, 1, title, ? FROM field_reigns WHERE id = ? AND ended_ch = ?').bind(B.title, B.name, nm.name, t, c.id, cid),
    ]);
    if (up.meta.changes) { const n = await env.DB.prepare('SELECT id FROM field_reigns WHERE field = ? AND no = ?').bind(k, c.no + 1).first(); mine = n ? n.id : 0; }
    else { result = 'late'; await env.DB.prepare("UPDATE field_challenges SET result = 'late' WHERE id = ?").bind(cid).run(); }
  } else { const df = await env.DB.prepare('UPDATE field_reigns SET defenses = defenses + 1 WHERE id = ? AND ended_at IS NULL').bind(c.id).run(); gone = !df.meta.changes; }
  try { await caches.default.delete(KEY()); } catch (_) {}
  await X.count(env, result, body);
  const [q1, q2] = await env.DB.batch([env.DB.prepare('SELECT defenses FROM field_reigns WHERE id = ?').bind(c.id), env.DB.prepare('SELECT ' + COLS + ' FROM field_reigns WHERE ended_at IS NULL AND field = ?').bind(k)]);
  const cur = q2.results[0] ? pub(q2.results[0]) : null;
  return out({ id: 'f' + cid, field: k, reignNo: c.no, reign: mine, result, gone, now: result === 'late' || gone ? cur : null, cur, champ: { id: c.id, title: c.title, display: c.display, defenses: q1.results[0] ? q1.results[0].defenses : c.defenses }, challenger: { title: B.title, display: B.name }, how: v.how, kind: v.kind, name: nm.name });
}
// 1時間ごとの片付け：回数の上限のための番号を25時間で消す
export async function clean(env, before) { await tables(env); await env.DB.prepare("UPDATE field_challenges SET iphash = '', client = NULL WHERE at < ? AND (iphash <> '' OR client IS NOT NULL)").bind(before).run(); }
// 不適切な名前を非表示にする：{field_challenge: 番号} / {field_reign: 番号}
export async function hide(env, b) {
  if (b.field_challenge) await env.DB.prepare("UPDATE field_challenges SET name = '（非表示）' WHERE id = ?").bind(+String(b.field_challenge).replace(/^f/, '')).run();
  if (b.field_reign) await env.DB.prepare("UPDATE field_reigns SET holder = '（非表示）' WHERE id = ?").bind(b.field_reign).run();
}
