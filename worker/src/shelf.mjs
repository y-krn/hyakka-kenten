/* 棚ごとの王座（2026-12-30 試作）：モノ図鑑の12の棚それぞれに、王者を1つ置く
   ・日本時間の月曜0時に、どの棚も新しい初代の王者に入れ替わる。ほかに遊ぶ人がいなくても、毎週新しい相手がいるようにするため。週の終わりまで王座にいたモノは「守りきった」ことになる
   ・初代の王者（SEEDS）は、同じ棚の身近なモノの4〜7割が勝てる、中くらいの強さのモノ（2026-12-30 に全部の組み合わせを計算して選んだ）。8週で一回りする
   ・勝敗の計算は、今までの王座戦と同じ（engine.mjs の verdict）。同じ組み合わせは、同じ棚では週に1回だけ
   ・誰の挑戦かは持たない。自分のモノのその後は、端末が覚えた王者の番号で聞きに来る。名前と結果のほかに残す、変換したIPとブラウザの番号は、回数の上限のためだけで、25時間で消す
   ・今までの1つの王座（reigns・challenges）とは表も番号も別。試合の番号は、頭に s を付けて区別する（?c=s12） */
import { SHELVES } from './mono.mjs';
import { shelfT } from './eye.mjs';
const SEEDS = {
  f: 'ピザ|寿司|アイスクリーム|餃子|リンゴ|チョコレート|カレーライス|おにぎり',
  k: 'フライパン|マグカップ|鍋|急須|ワイングラス|コップ|泡立て器|圧力鍋',
  h: '枕|石鹸|タオル|花瓶|鏡|絨毯|掛時計|南京錠',
  e: '冷蔵庫|懐中電灯|カメラ|扇風機|電球|ヘッドフォン|ストーブ|顕微鏡',
  s: 'はさみ|鉛筆|消しゴム|万年筆|地図|文庫本|折り紙|ボールペン',
  w: '帽子|スニーカー|ネクタイ|サングラス|指輪|エプロン|革靴|ジーンズ',
  p: 'ぬいぐるみ|けん玉|チェス|レゴ|サッカーボール|スケートボード|アコースティック・ギター|花火',
  v: 'タクシー|ヘリコプター|救急車|車椅子|潜水艦|スポーツカー|トラクター|ヨット',
  b: '灯台|郵便ポスト|噴水|街灯|トンネル|城|鳥居|銀行',
  a: 'ジャイアントパンダ|ライオン|カブトムシ|イルカ|アルパカ|シマウマ|トンボ|ウサギ',
  g: 'ヒマワリ|サクラ|アジサイ|チューリップ|イチョウ|紅葉|ススキ|ヒガンバナ',
  n: '雷|火山|夕焼け|雲|川|海岸|満月|天の川',
};
export const KEYS = SHELVES.map(x => x[0]);
export const seedOf = (week, k) => { const L = SEEDS[k].split('|'); return L[(Math.round(Date.parse(week + 'T00:00:00Z') / 6048e5) + KEYS.indexOf(k) * 3) % L.length]; };
const M10 = 30, DAY = 200, IP10 = 150, IPDAY = 1000;   // 回数の上限（ブラウザごと・回線ごと）。棚が12あるので、1つの王座のときより多い

let OK = false;
export async function tables(env) {   // 表がなければ作る（同じものを schema.sql にも書く）
  if (OK) return;
  await env.DB.batch([
    'CREATE TABLE IF NOT EXISTS shelf_reigns (id INTEGER PRIMARY KEY AUTOINCREMENT, week TEXT NOT NULL, shelf TEXT NOT NULL, no INTEGER NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, holder TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT, ended_by TEXT, ended_ch INTEGER, defenses INTEGER NOT NULL DEFAULT 0, UNIQUE(week, shelf, no))',
    'CREATE TABLE IF NOT EXISTS shelf_challenges (id INTEGER PRIMARY KEY AUTOINCREMENT, reign_id INTEGER NOT NULL, week TEXT NOT NULL, shelf TEXT NOT NULL, title TEXT NOT NULL, display TEXT NOT NULL, name TEXT NOT NULL, result TEXT NOT NULL, how TEXT, at TEXT NOT NULL, iphash TEXT NOT NULL, client TEXT, UNIQUE(reign_id, title))',
    'CREATE INDEX IF NOT EXISTS shc_week ON shelf_challenges(week, shelf, id)',
    'CREATE INDEX IF NOT EXISTS shc_ip ON shelf_challenges(iphash, at)',
    'CREATE INDEX IF NOT EXISTS shc_cl ON shelf_challenges(client, at)',
  ].map(q => env.DB.prepare(q)));
  OK = true;
}
const seedRow = (week, k) => { const t = seedOf(week, k); return { id: 0, shelf: k, no: 1, title: t, display: t.replace(/ \(.*\)$/, ''), holder: '', defenses: 0 }; };
const pub = r => ({ id: r.id, k: r.shelf, no: r.no, title: r.title, display: r.display, holder: r.holder, defenses: r.defenses });
const COLS = 'id, week, shelf, no, title, display, holder, started_at, ended_at, defenses';
const open = (env, week, k) => env.DB.prepare('SELECT ' + COLS + ' FROM shelf_reigns WHERE week = ? AND shelf = ? AND ended_at IS NULL ORDER BY no DESC LIMIT 1').bind(week, k).first();

// GET /api/shelf … 12の棚の、いまの王者。15秒だけ使い回す
const KEY = 'https://hyakkakenten.com/__cache/shelf/';
export async function all(X, env, req, ctx) {
  const week = X.week();
  try { const h = await caches.default.match(KEY + week); if (h) return X.json(env, req, await h.json()); } catch (_) {}
  await tables(env);
  const R = (await env.DB.prepare('SELECT ' + COLS + ' FROM shelf_reigns WHERE week = ? AND ended_at IS NULL').bind(week).all()).results, by = new Map(R.map(r => [r.shelf, r]));
  const body = { week, list: KEYS.map(k => pub(by.get(k) || seedRow(week, k))) };
  try { const p = caches.default.put(KEY + week, new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=15' } })); if (ctx) ctx.waitUntil(p); } catch (_) {}
  return X.json(env, req, body);
}
// GET /api/shelf/one?k=棚 … その棚の王者・今週の最近の挑戦・いまの王者ともう戦ったモノ
export async function one(X, env, req, k) {
  if (!KEYS.includes(k)) return X.json(env, req, { error: 'bad' }, 400);
  await tables(env);
  const week = X.week(), c = await open(env, week, k) || seedRow(week, k);
  const [rec, met] = await env.DB.batch([
    env.DB.prepare('SELECT c.id, c.display, c.name, c.result, c.at, r.display AS cdisplay FROM shelf_challenges c JOIN shelf_reigns r ON r.id = c.reign_id WHERE c.week = ? AND c.shelf = ? ORDER BY c.id DESC LIMIT 8').bind(week, k),
    env.DB.prepare('SELECT CASE WHEN c.title = ?3 THEN r.title ELSE c.title END AS t FROM shelf_challenges c JOIN shelf_reigns r ON r.id = c.reign_id WHERE c.week = ?1 AND c.shelf = ?2 AND (c.title = ?3 OR r.title = ?3)').bind(week, k, c.title),
  ]);
  return X.json(env, req, { week, champ: pub(c), recent: rec.results.map(x => ({ ...x, id: 's' + x.id })), met: met.results.map(x => x.t) });
}
// GET /api/shelf/reigns?ids=1,2 … 王者だったモノのその後（端末が、自分のモノの番号で聞く。聞かれたことは残さない）
export async function reigns(X, env, req, ids) {
  const L = [...new Set(String(ids || '').split(',').filter(x => /^\d{1,9}$/.test(x)).map(Number))].slice(0, 24);
  if (!L.length) return X.json(env, req, { list: [] });
  await tables(env);
  const week = X.week(), R = (await env.DB.prepare('SELECT ' + COLS + ', ended_by, ended_ch FROM shelf_reigns WHERE id IN (' + L.map(() => '?').join(',') + ')').bind(...L).all()).results;
  return X.json(env, req, { list: R.map(r => ({ ...pub(r), by: r.ended_by || '', ch: r.ended_ch ? 's' + r.ended_ch : '', st: r.ended_at ? 'lost' : r.week === week ? 'on' : 'kept' })) });
}
// GET /api/challenge/s番号 … 試合の記録
export const row = async (env, id) => { await tables(env); return env.DB.prepare('SELECT c.id, c.reign_id, c.shelf, c.title, c.display, c.name, c.result, c.how, c.at, r.no, r.title AS ctitle, r.display AS cdisplay FROM shelf_challenges c JOIN shelf_reigns r ON r.id = c.reign_id WHERE c.id = ?').bind(id).first(); };
export async function get(X, env, req, id) {
  const x = await row(env, id); if (!x) return X.json(env, req, { error: 'その挑戦の記録はありません' }, 404);
  const d = await env.DB.prepare("SELECT COUNT(*) AS n FROM shelf_challenges WHERE reign_id = ? AND id <= ? AND result IN ('lose','draw')").bind(x.reign_id, x.id).first();
  return X.json(env, req, { id: 's' + x.id, shelf: x.shelf, reignNo: x.no, result: x.result, how: x.how, at: x.at, name: x.name, champ: { title: x.ctitle, display: x.cdisplay, defenses: d.n }, challenger: { title: x.title, display: x.display } });
}
// POST /api/shelf/challenge … {title, shelf, champ:{no,title}, name, client, proof} で、その棚の王者に挑む
export async function challenge(X, env, req, ctx) {
  const E = X.E, out = (b, s) => X.json(env, req, b, s);
  let body; try { body = await req.json(); } catch (_) { return out({ error: '送信内容を読めませんでした' }, 400); }
  const title = String(body && body.title || '').trim().slice(0, 200), claim = String(body && body.shelf || '');
  if (!title || !KEYS.includes(claim)) return out({ error: '挑むモノを選んでください' }, 400);
  if (env.AI && !await X.proofOk(env, title, body.client, body.proof)) return out({ error: '王座に挑めるのは、撮ったモノだけです' }, 403);
  // 棚：表にあるモノは必ず表の棚。表にないモノは、端末の図鑑に入っている棚
  const k = shelfT(title) || claim; if (k !== claim) return out({ error: 'このモノは、別の棚に入っています', shelf: k }, 409);
  const nm = X.cleanName(body.name); if (nm.error) return out({ error: nm.error }, 400);
  await tables(env);
  const ih = await X.ipHash(env, req), cl = await X.clHash(env, body.client);
  const t10 = new Date(Date.now() - 600000).toISOString(), t24 = new Date(Date.now() - 86400000).toISOString();
  const cnt = (col, v) => env.DB.prepare('SELECT SUM(CASE WHEN at > ? THEN 1 ELSE 0 END) AS m, COUNT(*) AS d FROM shelf_challenges WHERE ' + col + ' = ? AND at > ?').bind(t10, v, t24);
  const [a, b] = (await env.DB.batch([cnt('iphash', ih), cnt('client', cl || '-')])).map(r => r.results[0]);
  if ((cl ? b.m : a.m) >= M10) return out({ error: '挑戦が続いています。10分ほど待ってから、また挑んでください' }, 429);
  if ((cl ? b.d : a.d) >= DAY) return out({ error: '今日の挑戦回数の上限に達しました。また明日どうぞ' }, 429);
  if (a.m >= IP10 || a.d >= IPDAY) return out({ error: 'この回線からの挑戦が集中しています。しばらく待ってから挑んでください' }, 429);

  await X.meta(env);
  const week = X.week(), t = X.now(); let c = await open(env, week, k);
  if (!c) {   // 今週はじめての挑戦：初代の王者を置く
    const s = seedRow(week, k);
    await env.DB.prepare('INSERT OR IGNORE INTO shelf_reigns (week, shelf, no, title, display, holder, started_at) VALUES (?,?,1,?,?,?,?)').bind(week, k, s.title, s.display, '', t).run();
    c = await open(env, week, k); if (!c) return out({ error: '王座の準備ができませんでした。もう一度挑んでください' }, 503);
  }
  const want = body.champ || {}; if (want.no !== c.no || want.title !== c.title) return out({ error: '王者が「' + c.display + '」に変わりました', changed: true, champ: pub(c) }, 409);
  const bi = await E.loadOne(title); if (bi < 0) return out({ error: '「' + title + '」は収録していません' }, 404);
  const B = E.info(bi); if (B.blocked) return out({ error: '「' + B.name + '」は、いま使えません' }, 400);
  if (B.title === c.title) return out({ error: 'それはいまの王者です' }, 400);
  const met = await env.DB.prepare('SELECT c.id FROM shelf_challenges c JOIN shelf_reigns r ON r.id = c.reign_id WHERE c.week = ?1 AND c.shelf = ?2 AND ((c.title = ?3 AND r.title = ?4) OR (c.title = ?4 AND r.title = ?3)) ORDER BY c.id DESC LIMIT 1').bind(week, k, B.title, c.title).first();
  const again = id => out({ error: '「' + B.name + '」は、今週もう「' + c.display + '」と戦いました', known: id ? { id: 's' + id } : null }, 409);
  if (met) return again(met.id);
  const ai = await E.loadOne(c.title), v = ai < 0 || E.info(ai).blocked ? { w: B.title, kind: '不戦勝', how: '王者が収録から外れていたため不戦勝' } : E.verdict(ai, bi);
  let result = v.w === B.title ? 'win' : v.w === null ? 'draw' : 'lose';
  const ins = await env.DB.prepare('INSERT OR IGNORE INTO shelf_challenges (reign_id, week, shelf, title, display, name, result, how, at, iphash, client) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
    .bind(c.id, week, k, B.title, B.name, nm.name, result, v.how, t, ih, cl).run();
  if (!ins.meta.changes) { const s = await env.DB.prepare('SELECT id FROM shelf_challenges WHERE reign_id = ? AND title = ?').bind(c.id, B.title).first(); return again(s && s.id); }
  const cid = ins.meta.last_row_id; let gone = false, mine = 0;   // gone：勝敗を決めているあいだに、王者が別の挑戦者に倒されていた
  if (result === 'win') {   // 前の王者を降ろすのと、新しい王者を置くのは、必ず一緒に行う（ended_ch が自分の試合のときだけ置く）
    const [up] = await env.DB.batch([
      env.DB.prepare('UPDATE shelf_reigns SET ended_at = ?, ended_by = ?, ended_ch = ? WHERE id = ? AND ended_at IS NULL').bind(t, B.name, cid, c.id),
      env.DB.prepare('INSERT INTO shelf_reigns (week, shelf, no, title, display, holder, started_at) SELECT week, shelf, no + 1, ?, ?, ?, ? FROM shelf_reigns WHERE id = ? AND ended_ch = ?').bind(B.title, B.name, nm.name, t, c.id, cid),
    ]);
    if (up.meta.changes) { const n = await env.DB.prepare('SELECT id FROM shelf_reigns WHERE week = ? AND shelf = ? AND no = ?').bind(week, k, c.no + 1).first(); mine = n ? n.id : 0; }
    else { result = 'late'; await env.DB.prepare("UPDATE shelf_challenges SET result = 'late' WHERE id = ?").bind(cid).run(); }
  } else { const df = await env.DB.prepare('UPDATE shelf_reigns SET defenses = defenses + 1 WHERE id = ? AND ended_at IS NULL').bind(c.id).run(); gone = !df.meta.changes; }
  try { await caches.default.delete(KEY + week); } catch (_) {}
  await X.count(env, result, body);
  const [q1, q2] = await env.DB.batch([env.DB.prepare('SELECT defenses FROM shelf_reigns WHERE id = ?').bind(c.id), env.DB.prepare('SELECT ' + COLS + ' FROM shelf_reigns WHERE week = ? AND shelf = ? AND ended_at IS NULL').bind(week, k)]);
  const cur = q2.results[0] ? pub(q2.results[0]) : null;
  return out({ id: 's' + cid, shelf: k, reignNo: c.no, reign: mine, result, gone, now: result === 'late' || gone ? cur : null, cur, champ: { id: c.id, title: c.title, display: c.display, defenses: q1.results[0] ? q1.results[0].defenses : c.defenses }, challenger: { title: B.title, display: B.name }, how: v.how, kind: v.kind, name: nm.name });
}
// 1時間ごとの片付け：回数の上限のための番号を25時間で消す
export async function clean(env, before) { await tables(env); await env.DB.prepare("UPDATE shelf_challenges SET iphash = '', client = NULL WHERE at < ? AND (iphash <> '' OR client IS NOT NULL)").bind(before).run(); }
// 不適切な名前を非表示にする：{shelf_challenge: 番号} / {shelf_reign: 番号}
export async function hide(env, b) {
  if (b.shelf_challenge) await env.DB.prepare("UPDATE shelf_challenges SET name = '（非表示）' WHERE id = ?").bind(+String(b.shelf_challenge).replace(/^s/, '')).run();
  if (b.shelf_reign) await env.DB.prepare("UPDATE shelf_reigns SET holder = '（非表示）' WHERE id = ?").bind(b.shelf_reign).run();
}
