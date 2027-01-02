// 今日の王者を公式Xに投稿するための通知（半自動）：毎朝、投稿文を作って ntfy でスマホに送る（today-post.yml）
//   通知をタップすると、Xの投稿画面が文とリンクの入った状態で開く。投稿ボタンを押すのは本人（自動では投稿しない）
//   王者は /api/day、昨日の最後の王者は /api/day/past から読む。王者を取った人の名前は、投稿文に入れない
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC（空なら、文をログに出すだけ）
//   王者を読めない・通知を送れないときは失敗で終わる（取りこぼし用の予定実行が、もう一度送る）
const SITE = process.env.SITE || 'https://hyakkakenten.com', NTFY = process.env.NTFY_TOPIC;
const DISC = '※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';
const jst = ago => new Date(Date.now() + 9 * 3600e3 - ago * 86400e3).toISOString().slice(0, 10);
const get = async p => {
  const r = await fetch(SITE + p, { headers: { 'User-Agent': 'hyakka-kenten champ-post (https://github.com/y-krn)' }, signal: AbortSignal.timeout(20000) });
  if (!r.ok) throw new Error(p + ' ' + r.status); return r.json();
};
const [now, past] = await Promise.all([get('/api/day'), get('/api/day/past')]);
if (!now.champ || now.champ.k !== 'd' + jst(0)) throw new Error('今日の王者を読めませんでした');
const last = (past.list || []).find(x => x.k === 'd' + jst(1));   // 始めた日（2027-01-02）には、昨日の王者がいない
const line = (last ? `昨日の最後の王者は「${last.display}」。\n` : '') + `今日の王者は「${now.champ.display}」です。`;
const md = jst(0).slice(5).split('-').map(Number).join('/'), url = SITE + '/';
const text = `【百科拳典 今日の王者 ${md}】\n${line}\n#百科拳典\n${DISC}`;
const intent = 'https://x.com/intent/post?text=' + encodeURIComponent(text) + '&url=' + encodeURIComponent(url);
console.log(text + '\n' + url);
if (NTFY) {
  const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
    topic: NTFY, title: `今日の王者を投稿（${md}）`, message: `${line}\nタップするとXの投稿画面が開きます。`, tags: ['crown'], click: intent,
    actions: [{ action: 'view', label: 'Xで投稿する', url: intent }, { action: 'view', label: 'サイトを見る', url }] }) });
  if (!r.ok) throw new Error('通知を送れませんでした ' + r.status);
  console.log('通知しました');
}
