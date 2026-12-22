// 特集（Wikipedia M-1・Wikipedia紅白など）の、その日の試合の投稿を ntfy でスマホに送る（半自動。投稿ボタンを押すのは本人）
//   日程と勝敗は data/sp.json（サイトの特集ページと同じもの）から読む。勝者は今日の試合の投稿に書かない（予想してから観戦してもらうため）
//   紅白は 2026-12-23 の試合から、投票（①②③）を大トリの日だけにし、ほかの日は前回の試合の結果の投稿だけを送る（𝕏では投票より結果の投稿のほうが、サイトへのリンクを押されていたため）
//   1試合につき、次の通知を送る（iPhone の ntfy は長押しで通知の文を丸ごと写せるので、写すものを1通知に1つずつ分ける）
//     ① 投票の本文（「𝕏を開く」で本文とURLが入った投稿画面が開く。𝕏の作成リンクでは投票は付けられないので、投票は手で付ける）
//     ② 選択肢1　③ 選択肢2（期間は1日）
//     ④ 前回の試合の結果の投稿（「𝕏を開く」ひと押しで本文とURLが入る。URL（&res=1）の共有カードに結果の画像が出るので、画像を保存して付ける手間は要らない。
//        結果の画面の画像も添えるので、付けたいときだけ使う）。その特集の最初の試合と、前回が不戦勝のときは送らない
//        投票のない日は、この1通だけなので題名に④を付けない。投票を出した試合の結果は、その投票の投稿を引用して出せる
//        決め手（結果の欄の「決め手：」）・名場面（共有の文の一文）・画像（結果の欄の上の部分）は、実際のページ（?nostat=1 で数えない）を開いて試合を最後まで進めて取る
//   投票の本文は、最初の1行を問いかけにする（タイムラインで最初に目に入る行なので）。回戦名は2行目
//   勝ち抜き戦で回戦が変わる最初の日は、前の回戦の勝ち上がりを知らせる投稿も送る。勝ち抜き戦の最終日の翌日は、決勝の結果と総まとめを送る
//   紅白の最終日は、夜に出す振り返りの下書きも送る
//   環境変数: SITE（既定 https://hyakkakenten.com）, NTFY_TOPIC（なければ文をログに出すだけ）, DAY（試すときの日付 YYYY-MM-DD）, SP_FILE（試すとき、手元の sp.json を読む）,
//   NOSHOT（1 ならページを開かない＝決め手の一文と画像なし）, CHROME（省略時はインストール済みの Chrome）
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

// その試合の投票を出す（出した）か。紅白は 2026-12-23 の試合から、大トリ（最後の試合）だけ
const hasPoll = (L, i) => L.kind !== 'kh' || i === L.m.length - 1 || L.m[i].d < '2026-12-23';

// 試合の画面を開いて、決め手の一文（共有の文の2行目）と、結果の欄の画像を取る
let browser = null;
async function shot(m) {
  if (process.env.NOSHOT === '1') return { line: '', kime: '', png: null };
  try {
    if (!browser) { const { chromium } = await import('playwright-core'); browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: 'chrome' }); }
    const page = await browser.newPage({ viewport: { width: 420, height: 900 }, deviceScaleFactor: 2 });
    await page.goto(url(m) + '&nostat=1', { waitUntil: 'domcontentloaded' });
    await page.waitForSelector('#skip', { timeout: 60000 }); await page.click('#skip');
    await page.waitForSelector('#share', { timeout: 30000 }); await page.waitForTimeout(800);
    const line = await page.$eval('#share', e => (e.textContent.split('\n')[1] || '').trim()).catch(() => '');   // 共有の文の名場面（決め手とは限らない）
    const kime = await page.$eval('.result', e => { const x = [...e.querySelectorAll('p,div,span')].find(x => /^決め手：/.test(x.textContent.trim()) && x.textContent.length < 120); return x ? x.textContent.trim().replace(/^決め手：\s*/, '') : ''; }).catch(() => '');   // 結果の欄の「決め手：…」
    const el = await page.$('.result'); let png = null;
    if (el) { const b = await el.boundingBox(); png = await page.screenshot({ clip: { x: b.x, y: b.y, width: b.width, height: Math.min(b.height, 620) } }); }
    await page.close(); return { line, kime, png };
  } catch (e) { console.log('試合の画面を開けませんでした', String(e).slice(0, 200)); return { line: '', kime: '', png: null }; }
}
// 前回の試合の結果の投稿（投票を出した試合なら、その投票の投稿を引用して出せる）。num は題名に付ける番号（投票と並ぶ日だけ「④」）
async function resultPost(L, i, short, head, num = '④') {
  const m = L.m[i], { line, kime, png } = await shot(m);
  const lines = [`【きのうの結果】${head} ${m.r}`, `${nm(m, 'a')} vs ${nm(m, 'b')} → ${resLab(m)}`];
  if (L.kind === 'kh' && !isSpecial(m)) { const [r, w] = score(L, i + 1); lines.push(`ここまで 紅${r}勝・白${w}勝`); }
  if (kime && m.w) lines.push('決め手：' + kime);
  if (line) lines.push('名場面：' + line);
  lines.push('', hasPoll(L, i) ? '予想、当たった人いる？' : 'この結果、予想どおり？', `試合を見る → ${url(m)}&res=1`, `${L.tag} #百科拳典`);   // &res=1：共有カードに結果の画像が出る（worker の cardFor）
  let t = lines.join('\n');
  if (xlen(t) > 280) t = t.replace(/\n名場面：[^\n]*/, '');   // 長すぎるときは名場面を外し、それでも長ければ決め手も外す
  if (xlen(t) > 280) t = t.replace(/\n決め手：[^\n]*/, '');
  return [`${short}${num}：${md(m.d)}の結果の投稿`, t, intent(t), png];
}
const posts = [];   // [title, message, actions, 画像]
const intent = text => [{ action: 'view', label: '𝕏を開く（本文入り）', url: 'https://x.com/intent/post?text=' + encodeURIComponent(text), clear: true }];
for (const L of sp.list || []) {
  const after = new Date(Date.parse(L.end + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10);   // 最終日の翌日
  if (day < L.start || (day > L.end && !(L.kind === 'ko' && day === after))) continue;
  const short = L.kind === 'kh' ? '紅白' : 'M-1', head = L.kind === 'kh' ? 'Wikipedia紅白' : (L.title || '').replace(/^Wikipedia\s*/, 'Wikipedia ');
  for (let i = 0; i < L.m.length; i++) { const m = L.m[i];
    if (m.d !== day || m.bye) continue;
    const prev = L.m[i - 1];
    // 回戦が変わる最初の日：前の回戦の勝ち上がり
    if (L.kind === 'ko' && prev && prev.r !== m.r && L.m.some(x => x.r === prev.r && !x.bye)) {   // 不戦勝だけの回（最後の1枠など）は知らせない
      const W = L.m.filter(x => x.r === prev.r).map(won).filter(Boolean);
      const t = `【${head} ${prev.r}の結果】\n${m.r}に進むのは ${W.join('・')}\n${L.tag} #百科拳典`;
      posts.push([`${short}：${prev.r}の勝ち上がり（先に投稿）`, t, intent(t)]);
    }
    if (hasPoll(L, i)) {
      // ① 投票の本文
      let body;
      if (L.kind === 'kh') {
        const [r, w] = score(L, i), first = i === 0;
        const vs = isSpecial(m) ? `特別企画 ${nm(m, 'a')} ／ 白組 ${nm(m, 'b')}（勝ち負けに数えない）` : `紅組 ${nm(m, 'a')} ／ 白組 ${nm(m, 'b')}`;
        const last = i === L.m.length - 1;
        const mk = ask => `${nm(m, 'a')}と${nm(m, 'b')}、Wikipediaの記事だけで殴り合ったら勝つのはどっち？\n【${head} ${m.r}】\n${vs}\n${first ? '' : `ここまで 紅${r}勝・白${w}勝\n`}${last ? '今夜の本家の前に、Wikipedia紅白の大トリ。\n' : ''}\n${ask}観戦（押すと結果が出ます）→ ${url(m)}\n${L.tag} #百科拳典`;
        body = mk('予想の理由もリプで教えて\n'); if (xlen(body) > 280) body = mk('');
      } else {
        const fin = m.r === '決勝';
        const mk = ask => `${nm(m, 'a')}と${nm(m, 'b')}、Wikipediaの記事だけで殴り合ったら勝つのはどっち？\n【${head} ${m.r}】\n${fin ? '今夜の本家の決勝の前に、Wikipedia M-1 の王者が決まる\n' : ''}\n${ask}観戦（押すと結果が出ます）→ ${url(m)}\n${L.tag} #百科拳典`;
        body = mk('予想の理由もリプで教えて\n'); if (xlen(body) > 280) body = mk('');
      }
      posts.push([`${short}①：投票の本文（${nm(m, 'a')} vs ${nm(m, 'b')}）`, body, intent(body)]);
      // ②③ 選択肢（25字まで）
      const ch = s => nm(m, s);   // 選択肢は名前だけ（紅白も「紅」「白」は付けない）
      posts.push([`${short}②：選択肢1（期間 1日）`, [...ch('a')].slice(0, 25).join(''), []]);
      posts.push([`${short}③：選択肢2（期間 1日）`, [...ch('b')].slice(0, 25).join(''), []]);
    }
    // ④ 前回の試合の結果の投稿（投票のない日は、これだけ）
    if (prev && !prev.bye) posts.push(await resultPost(L, i - 1, short, head, hasPoll(L, i) ? '④' : ''));
    // 紅白の最終日：夜に出す振り返りの下書き（大トリの結果が出たあと）
    if (L.kind === 'kh' && i === L.m.length - 1 && m.w) {
      const [r, w] = score(L, i + 1), dr = L.m.filter(x => !x.bye && !isSpecial(x) && !x.w).length;
      const t = `【${head} 結果】\n紅組${r}勝・白組${w}勝${dr ? '・' + dr + '分' : ''}で、${r > w ? '紅組' : r < w ? '白組' : '引き分け'}${r === w ? '' : 'の優勝'}！\n大トリは ${resLab(m)}\n全試合の結果 → ${SITE}/?sp=${L.id}\n${L.tag} #百科拳典`;
      posts.push([`${short}：最終結果の振り返り（夜に投稿）`, t, intent(t)]);
    }
  }
  // 勝ち抜き戦の最終日の翌日：決勝の結果と総まとめ
  if (L.kind === 'ko' && day === after) {
    const fi = L.m.length - 1, f = L.m[fi];
    if (f && f.w) {
      posts.push(await resultPost(L, fi, short, head));
      const t = `【${head} 結果】王者は ${won(f)}！\n記事の事実だけで、準々決勝から決勝まで勝ち抜いた\n決勝 ${nm(f, 'a')} vs ${nm(f, 'b')}（${f.lab}）\n全試合の結果 → ${SITE}/?sp=${L.id}\n${L.tag} #百科拳典`;
      posts.push([`${short}：総まとめ（結果の投稿のあとに）`, t, intent(t)]);
    }
  }
}
if (!posts.length) { console.log(day, '特集の試合はありません'); process.exit(0); }
// ntfy は新しいものが上に並ぶので、最後の通知から送る（一覧で上から①②③④の順に見えるように）
const only = process.env.ONLY_RESULT === '1';   // 結果の投稿だけ送り直すとき
for (const [title, message, actions, png] of posts.slice().reverse()) {
  if (only && !/の結果の投稿$/.test(title)) continue;
  console.log('----', title, '(' + xlen(message) + '/280)' + (png ? ' 画像 ' + png.length + 'B' : '') + '\n' + message);
  if (!NTFY) continue;
  let r;
  if (png) {   // 画像つき：本体に画像を載せ、題名・本文・ボタンは URL の引数で渡す（ヘッダーには日本語を入れられないため）
    const q = new URLSearchParams({ title: '百科拳典 ' + title, message, tags: 'microphone', filename: 'hyakkakenten-result.png',
      actions: actions.map(a => `view, ${a.label.replace(/[,;]/g, ' ')}, ${a.url}`).join('; ') });
    r = await fetch('https://ntfy.sh/' + NTFY + '?' + q, { method: 'PUT', body: png });
  } else r = await fetch('https://ntfy.sh/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ topic: NTFY, title: '百科拳典 ' + title, message, tags: ['microphone'], actions }) });
  if (!r.ok) { console.log('ntfy', r.status, await r.text()); process.exitCode = 1; }
  await new Promise(r => setTimeout(r, 1200));
}
if (browser) await browser.close();
