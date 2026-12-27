// 利用者からの「内容の報告」を、ntfy で管理者のスマホに届ける（.github/workflows/bad-report.yml から）
//   サーバーから渡されるのは報告の番号だけ。中身はここで D1 から読む
//   実行の記録は誰でも見られるので、記事名・理由・ひとことは、エラーのときも含めて画面に出さない
// 必要な環境変数: CF_TOKEN, CF_ACCOUNT, D1_ID, NTFY_TOPIC, P（{id, held, pre}。空なら試験の通知）
const { CF_TOKEN, CF_ACCOUNT, D1_ID, NTFY_TOPIC, DRY } = process.env;
const P = JSON.parse(process.env.P || 'null') || null;
const PREVIEW_DB = '4ad2e00e-41a9-4c25-926e-e068a61c78a3';   // プレビュー用のデータベース（preview.yml と同じ）
const REASON = { fact: '数字や事実が違う', dis: '差別的・攻撃的', subj: '扱いがふさわしくない題材', other: 'その他' };   // worker/src/index.js と同じ
const die = m => { console.log(m); process.exit(1); };
let r = { a: '富士山', b: '琵琶湖', target: 'a', title: '富士山', reason: 'other', memo: 0 }, people = 1;
const held = !!(P && P.held), pre = !!(P && P.pre);
if (P) {
  const id = Number(P.id); if (!Number.isInteger(id) || id < 1) die('番号が正しくありません');
  const q = async (sql, params) => {
    const x = await fetch(`https://api.cloudflare.com/client/v4/accounts/${CF_ACCOUNT}/d1/database/${pre ? PREVIEW_DB : D1_ID}/query`, { method: 'POST', headers: { Authorization: 'Bearer ' + CF_TOKEN, 'Content-Type': 'application/json' }, body: JSON.stringify({ sql, params }) }).catch(() => null);
    const j = x && await x.json().catch(() => null); if (!j || !j.success) die('データベースを読めませんでした（' + (x ? x.status : '通信') + '）');
    return j.result[0].results;
  };
  r = (await q("SELECT a, b, target, title, reason, rkey, (text <> '') AS memo FROM reports WHERE id = ? AND kind = 'bad'", [id]))[0]; if (!r) die('報告が見つかりません');
  people = (await q("SELECT COUNT(DISTINCT iphash) AS n FROM reports WHERE rkey = ? AND status = 'new'", [r.rkey]))[0].n;
}
const who = r.target === 'text' ? '実況の文面（' + r.a + ' 対 ' + r.b + '）' : r.title;
const body = {
  topic: NTFY_TOPIC, tags: [held ? 'no_entry' : 'warning'], click: 'https://hyakkakenten.com/?a=' + encodeURIComponent(r.a) + '&b=' + encodeURIComponent(r.b),
  title: (P ? '' : '【試験】') + (pre ? '（プレビュー）' : '') + (held ? '一時的に外しました：' : '内容の報告：') + who,
  message: (held ? `違う回線の${people}人から報告があったため、今日の一戦とランダムに出さないようにしました（検索では選べます）。確かめて、問題がなければ戻してください\n` : '')
    + `理由：${REASON[r.reason] || 'その他'}\n対戦：${r.a} 対 ${r.b}${r.memo ? '\nひとことあり（管理画面で見る）' : ''}`,   // 利用者が書いた文は、外部の通知サービスに送らない
};
if (DRY) { console.log(JSON.stringify(body, null, 1)); process.exit(0); }   // 手元で確かめる用
if (!NTFY_TOPIC) die('NTFY_TOPIC がありません');
let st = 0;
for (let k = 0; k < 3 && st !== 200; k++) { if (k) await new Promise(f => setTimeout(f, 5000 * k)); st = await fetch('https://ntfy.sh/', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(x => x.status, () => 0); }
console.log('通知の結果 ' + st); if (st !== 200) process.exit(1);
