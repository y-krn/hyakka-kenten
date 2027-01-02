// 週1回のアクセスレポート
//   ゲームの記録（D1）と、Cloudflare Web Analytics の訪問数を、先週と比べてまとめる。
//   遊ばれ方は日ごとの合計（daily_stats。誰のものかは持たない）から読む。実行結果のページは誰でも見られるので、報告のひとことと出典は出さない
//   結果は GitHub Actions の実行結果ページ（Summary）に書き、ntfy に短い通知を送る。
// 必要な環境変数: CF_TOKEN, CF_ACCOUNT, D1_ID
// 任意: NTFY_TOPIC（通知先）, RUN_URL（通知をタップしたときに開くページ）, GITHUB_STEP_SUMMARY
import { appendFileSync } from 'node:fs';

const { CF_TOKEN, CF_ACCOUNT, D1_ID, NTFY_TOPIC, RUN_URL, GITHUB_STEP_SUMMARY } = process.env;
const RUM_TOKEN = '92aaad9660e1433f8d518c17a8ac2512';   // ページに埋め込んでいる Web Analytics の番号（公開されているもの）
const API = 'https://api.cloudflare.com/client/v4';
const H = { Authorization: 'Bearer ' + CF_TOKEN, 'Content-Type': 'application/json', 'User-Agent': 'hyakka-kenten-report (+https://github.com/y-krn)' };

// ---------- 期間：日本時間で「きょうの0時」までの7日間と、その前の7日間 ----------
const DAY = 864e5, JST = 9 * 36e5;
const end = new Date(Math.floor((Date.now() + JST) / DAY) * DAY - JST);
const start = new Date(end - 7 * DAY), pstart = new Date(start - 7 * DAY);
const iso = d => d.toISOString();
const md = d => { const j = new Date(+d + JST); return (j.getUTCMonth() + 1) + '/' + j.getUTCDate(); };
const range = md(start) + '〜' + md(new Date(end - DAY));

// ---------- D1 ----------
async function q(sql, params = []) {
  const r = await fetch(`${API}/accounts/${CF_ACCOUNT}/d1/database/${D1_ID}/query`, { method: 'POST', headers: H, body: JSON.stringify({ sql, params }) });
  const j = await r.json(); if (!j.success) throw new Error('D1: ' + JSON.stringify(j.errors));
  return j.result[0].results;
}
const jd = d => new Date(+d + JST).toISOString().slice(0, 10), DW = [jd(start), jd(end)], DP = [jd(pstart), jd(start)];   // 日ごとの合計は日本時間の日付
const FROM = '2027-01-02';   // カメラ・青いリンク・挑戦した人などを数え始めた日（この日より前の週とは比べられない）
const one = async (sql, p) => (await q(sql, p))[0] || {};
// 日ごとの合計を、種類ごと・来た元ごとに足す。m[種類/内訳] と s[来た元][種類/内訳]
async function sums(p) {
  const m = {}, s = {};
  for (const r of await q("SELECT ev, k, src, dev, SUM(n) AS n FROM daily_stats WHERE ev IN ('visit', 'play', 'step', 'field') AND day >= ? AND day < ? GROUP BY ev, k, src, dev", p)) {
    const o = s[r.src] = s[r.src] || {};
    for (const key of [r.ev, r.ev + '/' + r.k, ...(r.ev === 'visit' && r.dev === 'm' ? ['mob'] : [])]) { m[key] = (m[key] || 0) + r.n; o[key] = (o[key] || 0) + r.n; }
  }
  return { m, s };
}
const SITES = [['plicy', 'PLiCy'], ['mugen', 'フリーゲーム夢現'], ['waiwai', 'わいわいタウン'], ['tsukuge', 'つくゲー'], ['gameyard', 'GAMEYARD'], ['aipicks', 'AI PICKS'], ['tsukutta', 'Tsukutta'], ['protopedia', 'ProtoPedia'], ['x', '𝕏'], ['yt', 'YouTube'], ['search', '検索'], ['other', 'ほかのサイト'], ['direct', '直接・不明']];
const DK = [DW, DP].map(p => p.map(d => 'd' + d));   // 今日の王者の印（d日付）
const [now_, pre_, prevDay, daily, crowns, topCh, refs, tot] = await Promise.all([
  sums(DW), sums(DP),
  one("SELECT COALESCE(SUM(n), 0) AS n FROM daily_stats WHERE ev = 'visit' AND day >= ? AND day < ?", [jd(new Date(start - DAY)), jd(new Date(end - DAY))]),   // 次の日にも来た割合の元になる人数（1日前にずらした7日間）
  q("SELECT day AS d, SUM(CASE WHEN ev = 'visit' THEN n ELSE 0 END) AS v, SUM(CASE WHEN ev = 'step' AND k = 'fight' THEN n ELSE 0 END) AS f, SUM(CASE WHEN ev = 'field' AND k <> 'late' THEN n ELSE 0 END) AS c FROM daily_stats WHERE day >= ? AND day < ? GROUP BY day ORDER BY day", DW),
  q("SELECT r.field, r.no, r.display, r.holder, r.defenses, (SELECT display FROM field_reigns s WHERE s.field = r.field AND s.no = 1) AS seed FROM field_reigns r JOIN (SELECT field, MAX(no) AS no FROM field_reigns WHERE field >= ? AND field < ? GROUP BY field) m ON m.field = r.field AND m.no = r.no ORDER BY r.field", DK[0]),
  q("SELECT display, COUNT(*) AS n, SUM(result = 'win') AS w FROM field_challenges WHERE field >= ? AND field < ? AND result IN ('win', 'lose', 'draw') GROUP BY title ORDER BY n DESC, MIN(id) LIMIT 5", DK[0]),
  q("SELECT k AS ref, SUM(n) AS u FROM daily_stats WHERE ev = 'ref' AND src = 'other' AND day >= ? AND day < ? GROUP BY k ORDER BY u DESC LIMIT 8", DW),
  one("SELECT (SELECT n FROM stats WHERE k = 'plays') AS plays, (SELECT COUNT(*) FROM field_challenges WHERE field LIKE 'd20%' AND result IN ('win', 'lose', 'draw')) AS ch"),
]);

// ---------- Web Analytics（権限がなければ、その旨だけ書いて続ける） ----------
let rum = null, rumNote = '';
try {
  const s = await fetch(`${API}/accounts/${CF_ACCOUNT}/rum/site_info/list?per_page=50`, { headers: H }).then(r => r.json());
  if (!s.success) throw new Error((s.errors || []).map(e => e.message).join(' / ') || 'site list');
  const site = (s.result || []).find(x => x.site_token === RUM_TOKEN || x.site_tag === RUM_TOKEN);
  if (!site) throw new Error('サイトが見つかりません');
  const f = (a, b) => `{siteTag: "${site.site_tag}", datetime_geq: "${a}", datetime_lt: "${b}", bot: 0}`;
  const g = (name, fl, dim, lim, ord = 'sum_visits_DESC') => `${name}: rumPageloadEventsAdaptiveGroups(limit: ${lim}, filter: ${fl}${ord ? ', orderBy: [' + ord + ']' : ''}) { count sum { visits }${dim ? ' dimensions { ' + dim + ' }' : ''} }`;
  const fw = f(iso(start), iso(end)), fp = f(iso(pstart), iso(start));
  const query = `{ viewer { accounts(filter: {accountTag: "${CF_ACCOUNT}"}) {
    ${g('tw', fw, '', 1, '')} ${g('tp', fp, '', 1, '')}
    ${g('ctry', fw, 'countryName', 6)} ${g('ref', fw, 'refererHost', 8)} ${g('path', fw, 'requestPath', 5)} ${g('dev', fw, 'deviceType', 4)} } } }`;
  const j = await fetch(API + '/graphql', { method: 'POST', headers: H, body: JSON.stringify({ query }) }).then(r => r.json());
  if (j.errors && j.errors.length) throw new Error(j.errors.map(e => e.message).join(' / '));
  rum = j.data.viewer.accounts[0];
} catch (e) { rumNote = String(e.message || e); }

// ---------- まとめる ----------
const n = x => Number(x || 0).toLocaleString('ja-JP');
const diff = (a, b) => { a = +a || 0; b = +b || 0; if (!b) return a ? '（先週 0）' : ''; const p = Math.round((a - b) / b * 100); return `（先週 ${n(b)}、${p >= 0 ? '+' : ''}${p}%）`; };
const v = o => o && o[0] ? { visits: o[0].sum.visits, views: o[0].count } : { visits: 0, views: 0 };
const who = h => h && h !== '名無しの挑戦者' ? `（${h}）` : '';   // 名前を入れずに挑んだ人は書かない
const CTRY = { JP: '日本', US: 'アメリカ', CN: '中国', FR: 'フランス', NL: 'オランダ', IE: 'アイルランド', DE: 'ドイツ', GB: 'イギリス', SG: 'シンガポール', KR: '韓国', TW: '台湾', HK: '香港', CA: 'カナダ', IN: 'インド', AU: 'オーストラリア' };
const L = [];
L.push(`# 百科拳典 週間レポート ${range}`, '');
L.push('## 訪問（Cloudflare Web Analytics）');
if (rum) {
  const a = v(rum.tw), b = v(rum.tp);
  L.push(`- 訪問 ${n(a.visits)} ${diff(a.visits, b.visits)}`, `- ページ表示 ${n(a.views)} ${diff(a.views, b.views)}`);
  const list = (title, rows, key, fmt = x => x || '（不明）') => { if (rows.length) L.push(`- ${title}：` + rows.map(r => `${fmt(r.dimensions[key])} ${n(r.sum.visits)}`).join('、')); };
  list('国・地域', rum.ctry, 'countryName', x => CTRY[x] || x || '（不明）');
  list('どこから来たか', rum.ref, 'refererHost', x => x || '直接・不明');
  list('よく開かれたページ', rum.path, 'requestPath');
  list('端末', rum.dev, 'deviceType');
} else L.push(`- 取得できませんでした：${rumNote}`, '  - APIトークンに「Account Analytics：読み取り」の権限があるか確認してください');
// ---------- 開いた人から挑んだ人まで（日ごとの合計から。同じ人が2日来れば2と数える） ----------
const M = now_.m, PM = pre_.m, g = k => M[k] || 0, pct = (a, b) => b ? Math.round(a / b * 100) + '%' : '—';
const old = DP[0] < FROM;   // 前の週に、まだ数えていない日がある
const d1 = (a, b) => diff(a, b), d2 = (a, b) => old ? '' : diff(a, b);
L.push('', '## 来た人（ゲームの記録。人数は、ブラウザごとに1日1回数えた延べ）');
L.push(`- 開いた人 ${n(g('visit'))} ${d1(g('visit'), PM.visit)}（初めて ${n(g('visit/new'))}・スマホ ${n(g('mob'))}）`);
L.push(`- 次の日にも来た人 ${n(g('visit/d1'))} ${d1(g('visit/d1'), PM['visit/d1'])}（前の日に来た人の ${pct(g('visit/d1'), prevDay.n)}）、2〜7日ぶりに来た人 ${n(g('visit/w'))}`);
L.push('', '## どこまで遊んだか');
if (DW[1] <= FROM) L.push('- この週は、まだ数えていません（1月2日から）');
else {
  const O = g('step/open'), row = (t, k) => L.push(`| ${t} | ${n(g(k))} | ${pct(g(k), O)} |${old ? '' : ` ${n(PM[k])} |`}`);
  if (DW[0] < FROM) L.push('- 1月2日の途中から数えた分です', '');
  L.push(`| | 人数 | 開いた人のうち |${old ? '' : ' 先週 |'}`, `|---|---:|---:|${old ? '' : '---:|'}`);
  row('開いた', 'step/open'); row('カメラの入口を押した', 'step/try'); row('カメラが映った', 'step/cam'); row('青いリンクを押した', 'step/link'); row('「撮る」を押した', 'step/shot'); row('写真を選んだ', 'step/photo');
  row('**今日の王者に挑んだ**', 'step/fight'); row('2回以上挑んだ', 'step/fight2'); row('5回以上挑んだ', 'step/fight5');
  const wo = Math.max(0, g('step/watch') - g('step/wf'));
  L.push('', `- 「まず1戦観る」を観た人 ${n(g('step/watch'))}${d2(g('step/watch'), PM['step/watch'])}、そのうち王者に挑まずに帰った人 ${n(wo)}（${pct(wo, g('step/watch'))}）`);
}
const FW = g('field/win'), FN = FW + g('field/lose') + g('field/draw'), PN = ['win', 'lose', 'draw'].reduce((a, k) => a + (PM['field/' + k] || 0), 0);
L.push('', '## 今日の王者');
L.push(`- 挑戦 ${n(FN)}回${d2(FN, PN)}、勝ち ${n(FW)}回（勝った割合 ${pct(FW, FN)}）`);
if (topCh.length) L.push('- よく挑んだもの：' + topCh.map(r => `${r.display} ${r.n}回${r.w ? `（${r.w}勝）` : ''}`).join('、'));
for (const r of crowns) L.push(`- ${+r.field.slice(6, 8)}/${+r.field.slice(9)}：` + (r.no > 1 ? `${r.seed} → ${r.display}${who(r.holder)}、${r.no}代目` : `${r.display}のまま`) + `、防衛${r.defenses}回`);
L.push('', '## どこから来たか');
L.push('| 来た元 | 開いた人 | カメラが映った | 王者に挑んだ |', '|---|---:|---:|---:|');
for (const [k, name] of SITES) { const o = now_.s[k] || {}; L.push(`| ${name} | ${n(o.visit)} | ${n(o['step/cam'])} | ${n(o['step/fight'])} |`); }
if (refs.length) L.push('', '- ほかのサイトの内訳：' + refs.map(r => `${r.ref} ${n(r.u)}`).join('、'));
L.push('- 来た元を伝えないサイトから開いた分は「直接・不明」に入ります');
L.push('', '## ほかの対戦（今日の王者以外）');
const PW = g('play'), ot = PW - g('play/w') - g('play/t');
L.push(`- 合わせて ${n(PW)}戦 ${d1(PW, PM.play)}：まず1戦観る ${n(g('play/w'))}、今日の一戦 ${n(g('play/t'))}、自由対戦など ${n(ot)}`);
if (daily.length) L.push('', '## 日ごと', '| 日 | 開いた人 | 王者に挑んだ人 | 挑戦の回数 |', '|---|---:|---:|---:|', ...daily.map(r => `| ${+r.d.slice(5, 7)}/${+r.d.slice(8)} | ${n(r.v)} | ${n(r.f)} | ${n(r.c)} |`));
// ---------- 未対応の報告（数字や事実の誤りは、ここにまとめて載せる。不適切の報告は届いたときにも通知済み） ----------
let reps = null;
try {
  reps = await q("SELECT kind, reason, title, a, b, target, fk, fv, GROUP_CONCAT(DISTINCT NULLIF(fix, '')) AS fix, GROUP_CONCAT(DISTINCT NULLIF(url, '')) AS url, GROUP_CONCAT(DISTINCT NULLIF(text, '')) AS text, COUNT(DISTINCT iphash) AS people, MIN(at) AS first FROM reports WHERE status = 'new' GROUP BY rkey ORDER BY kind DESC, people DESC, first");
} catch (_) {}   // 報告の表がまだない
const RS = { fact: '数字や事実', dis: '差別的・攻撃的', subj: '扱いがふさわしくない題材', other: 'その他' };
if (reps && reps.length) {
  L.push('', `## 未対応の報告 ${reps.length}件`);
  for (const r of reps) {
    const who = r.target === 'text' ? `実況の文面（${r.a} 対 ${r.b}）` : r.title || r.a;
    const ppl = r.people > 1 ? `（${r.people}人）` : '';
    if (r.kind === 'num') L.push(`- 数字：${who}｜${r.fk || '—'}｜${r.fv || '—'} → ${r.fix || '（正しい値の記入なし）'}${ppl}${r.url ? '｜出典あり' : ''}${r.text ? '｜ひとことあり' : ''}`);
    else L.push(`- 内容：${who}｜${RS[r.reason] || 'その他'}${ppl}${r.people >= 2 && r.target !== 'text' ? '｜一時的に外し中' : ''}${r.text ? '｜ひとことあり' : ''}`);
  }
  L.push('', '出典・ひとことは、Cloudflare の管理画面の D1（hyakka-kenten）のコンソールで見られます（ここは誰でも見られるので出しません）。', '直すときは「報告を反映して」と頼めば、出典を確かめて訂正表（data/fix.json）に足します。問題がなかったものは status を ok に');
}
L.push('', `累計：今日の王者への挑戦 ${n(tot.ch)}回・ほかの対戦 ${n(tot.plays)}戦`);
const md_ = L.join('\n');
console.log(md_);
if (GITHUB_STEP_SUMMARY) appendFileSync(GITHUB_STEP_SUMMARY, md_ + '\n');

// ---------- 通知（短く） ----------
if (NTFY_TOPIC) {
  const a = rum ? v(rum.tw) : null, b = rum ? v(rum.tp) : null;
  const msg = [
    a ? `訪問 ${n(a.visits)} ${diff(a.visits, b.visits)}` : '訪問数は取得できませんでした',
    `開いた人 ${n(g('visit'))} ${d1(g('visit'), PM.visit)}、次の日にも来た人 ${n(g('visit/d1'))}`,
    g('step/open') ? `カメラ ${n(g('step/cam'))}人・青いリンク ${n(g('step/link'))}人・王者に挑んだ ${n(g('step/fight'))}人` : '',
    `王者への挑戦 ${n(FN)}回（勝ち ${pct(FW, FN)}）`,
    reps && reps.length ? `未対応の報告 ${reps.length}件` : '',
  ].filter(Boolean).join('\n') + (RUN_URL ? '\n\nタップすると詳しいレポートが開きます' : '');
  const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
    topic: NTFY_TOPIC, title: `百科拳典 週間レポート ${range}`, message: msg, tags: ['bar_chart'], ...(RUN_URL ? { click: RUN_URL } : {}) }) });
  console.log('通知', r.status);
}
