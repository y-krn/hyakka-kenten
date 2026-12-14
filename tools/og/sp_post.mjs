// 特集（Wikipedia M-1・Wikipedia紅白など）の、その日の試合の投稿を ntfy でスマホに送る（半自動。投稿ボタンを押すのは本人）
//   日程と勝敗は data/sp.json（サイトの特集ページと同じもの）から読む。勝者は今日の試合の投稿に書かない（予想してから観戦してもらうため）
//   1試合につき、次の通知を送る（iPhone の ntfy は長押しで通知の文を丸ごと写せるので、写すものを1通知に1つずつ分ける）
//     ① 投票の本文（「𝕏を開く」で本文とURLが入った投稿画面が開く。𝕏の作成リンクでは投票は付けられないので、投票は手で付ける）
//     ② 選択肢1　③ 選択肢2（期間は1日）
//     ④ 前回の試合の投票の投稿への返信（結果）。その特集の最初の試合と、前回が不戦勝のときは送らない
//   勝ち抜き戦で回戦が変わる最初の日は、前の回戦の勝ち上がりを知らせる投稿も送る。紅白の最終日は、夜に出す振り返りの下書きも送る
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC（なければ文をログに出すだけ）, DAY（試すときの日付 YYYY-MM-DD）, SP_FILE（試すとき、手元の sp.json を読む）
const SITE = process.env.SITE || 'https://hyakkakenten.com', NTFY = process.env.NTFY_TOPIC;
const day = process.env.DAY || new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const sp = process.env.SP_FILE ? JSON.parse((await import('node:fs')).readFileSync(process.env.SP_FILE, 'utf8'))   // 試すとき：手元の data/sp.json
  : await fetch(SITE + '/data/sp.json?t=' + Date.now(), { headers: { 'User-Agent': 'hyakka-kenten sp-post (https://github.com/y-krn)' } }).then(r => r.json());
const md = d => (+d.slice(5, 7)) + '/' + (+d.slice(8, 10));
const nm = (m, s) => m['n' + s] || m[s];
const enc = s => encodeURIComponent(s).replace(/[()!'*]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());   // 括弧も符号にする（𝕏がURLの終わりの「)」を切り離さないように）
const url = m => SITE + '/?a=' + enc(m.a) + '&b=' + enc(m.b);
// 𝕏の文字数（日本語などは2、URLは23として、280まで）
const xlen = s => [...s.replace(/https?:\/\/\S+/g, 'x'.repeat(23))].reduce((n, c) => n + (c.codePointAt(0) < 0x1100 ? 1 : 2), 0);
const isSpecial = m => /特別/.test(m.r || '');
const won = m => m.w === 'a' || m.w === 'b' ? nm(m, m.w) : null;
const resLab = m => won(m) ? `${won(m)}の勝ち（${m.lab}）` : `引き分け（${m.lab}）`;
// 紅白：その試合より前の成績（特別試合と引き分けは数えない）
const score = (L, i) => { let r = 0, w = 0; for (const m of L.m.slice(0, i)) { if (isSpecial(m) || m.bye) continue; if (m.w === 'a') r++; else if (m.w === 'b') w++; } return [r, w]; };

const posts = [];   // [title, message, actions]
const intent = text => [{ action: 'view', label: '𝕏を開く（本文入り）', url: 'https://x.com/intent/post?text=' + encodeURIComponent(text), clear: true }];
for (const L of sp.list || []) {
  if (day < L.start || day > L.end) continue;
  const short = L.kind === 'kh' ? '紅白' : 'M-1', head = L.kind === 'kh' ? 'Wikipedia紅白' : (L.title || '').replace(/^Wikipedia\s*/, 'Wikipedia ');
  L.m.forEach((m, i) => {
    if (m.d !== day || m.bye) return;
    const prev = L.m[i - 1];
    // 回戦が変わる最初の日：前の回戦の勝ち上がり
    if (L.kind === 'ko' && prev && prev.r !== m.r && L.m.some(x => x.r === prev.r && !x.bye)) {   // 不戦勝だけの回（最後の1枠など）は知らせない
      const W = L.m.filter(x => x.r === prev.r).map(won).filter(Boolean);
      const t = `【${head} ${prev.r}の結果】\n${m.r}に進むのは ${W.join('・')}\n${L.tag} #百科拳典`;
      posts.push([`${short}：${prev.r}の勝ち上がり（先に投稿）`, t, intent(t)]);
    }
    // ① 投票の本文
    let body;
    if (L.kind === 'kh') {
      const [r, w] = score(L, i), first = i === 0;
      const vs = isSpecial(m) ? `特別企画 ${nm(m, 'a')} vs 白組 ${nm(m, 'b')}（勝ち負けに数えない）` : `紅組 ${nm(m, 'a')} vs 白組 ${nm(m, 'b')}`;
      const last = i === L.m.length - 1;
      body = `【${head} ${m.r}】\n${vs}\n${first ? '' : `ここまで 紅${r}勝・白${w}勝\n`}\n${last ? '今夜の本家の前に、Wikipedia紅白の大トリ。優勝の行方は？\n' : ''}事実だけで殴り合ったら、勝つのはどっち？\n観戦（押すと結果が出ます）→ ${url(m)}\n${L.tag} #百科拳典`;
    } else {
      const fin = m.r === '決勝';
      const mk = lead => `【${head} ${m.r}】\n${nm(m, 'a')} vs ${nm(m, 'b')}\n\n${fin ? '今夜の本家の決勝の前に、Wikipedia M-1 の王者が決まる\n' : ''}${lead}事実だけで殴り合ったら、勝つのはどっち？\n観戦（押すと結果が出ます）→ ${url(m)}\n${L.tag} #百科拳典`;
      body = mk('Wikipediaの記事どうしが'); if (xlen(body) > 280) body = mk('');
    }
    posts.push([`${short}①：投票の本文（${nm(m, 'a')} vs ${nm(m, 'b')}）`, body, intent(body)]);
    // ②③ 選択肢（25字まで）
    const ch = s => isSpecial(m) ? nm(m, s) : L.kind === 'kh' ? (s === 'a' ? '紅 ' : '白 ') + nm(m, s) : nm(m, s);
    posts.push([`${short}②：選択肢1（期間 1日）`, [...ch('a')].slice(0, 25).join(''), []]);
    posts.push([`${short}③：選択肢2（期間 1日）`, [...ch('b')].slice(0, 25).join(''), []]);
    // ④ 前回の投票への返信（結果）
    if (prev && !prev.bye) {
      let t = `結果：${resLab(prev)}。予想は当たりましたか？`;
      if (L.kind === 'kh' && !isSpecial(prev)) { const [r, w] = score(L, i); t += `\nここまで 紅${r}勝・白${w}勝`; }
      posts.push([`${short}④：前回（${md(prev.d)}）の投票への返信`, t, [{ action: 'view', label: '公式Xを開く', url: 'https://x.com/hyakkakenten' }]]);
    }
    // 紅白の最終日：夜に出す振り返りの下書き（大トリの結果が出たあと）
    if (L.kind === 'kh' && i === L.m.length - 1 && m.w) {
      const [r, w] = score(L, i + 1), dr = L.m.filter(x => !x.bye && !isSpecial(x) && !x.w).length;
      const t = `【${head} 結果】\n紅組${r}勝・白組${w}勝${dr ? '・' + dr + '分' : ''}で、${r > w ? '紅組' : r < w ? '白組' : '引き分け'}${r === w ? '' : 'の優勝'}！\n大トリは ${resLab(m)}\n全試合の結果 → ${SITE}/?sp=${L.id}\n${L.tag} #百科拳典`;
      posts.push([`${short}：最終結果の振り返り（夜に投稿）`, t, intent(t)]);
    }
  });
}
if (!posts.length) { console.log(day, '特集の試合はありません'); process.exit(0); }
// ntfy は新しいものが上に並ぶので、最後の通知から送る（一覧で上から①②③④の順に見えるように）
for (const [title, message, actions] of posts.slice().reverse()) {
  console.log('----', title, '(' + xlen(message) + '/280)\n' + message);
  if (!NTFY) continue;
  const r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ topic: NTFY, title: '百科拳典 ' + title, message, tags: ['microphone'], actions }) });
  if (!r.ok) { console.log('ntfy', r.status, await r.text()); process.exitCode = 1; }
  await new Promise(r => setTimeout(r, 1200));
}
