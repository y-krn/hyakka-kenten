# 試作の page.html から、公開用（記事データを必要なときだけ読む版）の index.html を作る
# python3 mk_site.py <page.html> <out/index.html>
import sys, re, os
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()
def rep(a, b, cnt=1):
    global s
    n = s.count(a)
    assert n == cnt, (n, a[:80])
    s = s.replace(a, b)
def rep_span(start, end, b):
    """start から end（end を含む）までを置き換える"""
    global s
    i = s.index(start); j = s.index(end, i) + len(end)
    s = s[:i] + b + s[j:]

REPO = 'https://github.com/y-krn/hyakka-kenten'

# ---- 1. データの入れ物：最初は空で、記事を読み込むたびに足す ----
rep("const DATA=/*__DATA__*/null;\nconst F=DATA.F, RV=DATA.RV, N=F.length;\nconst NAMES=F.map(f=>f[0]);\ntry{ document.getElementById('eyebrow').textContent='ひゃっかけんてん ／ 試作 ／ '+N+'記事収録'; }catch(_){}\n",
"""/* ---------- 記事データ：必要になった記事だけを読み込む ---------- */
const F=[], RV={}; let VER='', N=0, NB=4096, POPULAR=[], EXCL=new Set();
const fnv=t=>{ let h=0x811c9dc5; for(let k=0;k<t.length;k++){ h^=t.charCodeAt(k); h=Math.imul(h,0x01000193)>>>0; } return h>>>0; };
const BUCKET={};   // 読み込んだ振り分けファイル {番号: {記事名: レコード}}
const TIX={};      // 記事名 → 番号
// 振り分けファイルは gzip のまま置いてあるので、ブラウザで展開して読む
async function bucket(k){ if(!BUCKET[k]) BUCKET[k]=fetch('data/a/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    const ds=new DecompressionStream('gzip'); return JSON.parse(await new Response(r.body.pipeThrough(ds)).text()); }).catch(e=>{ delete BUCKET[k]; throw e; }); return BUCKET[k]; }
async function loadTitle(t){ t=String(t||'').trim(); if(!t) return -1; if(TIX[t]!==undefined) return TIX[t];
  const b=await bucket(fnv(t)%NB); const rec=b[t]; if(!rec) return -1; return register(rec); }
""")
rep("const EX=DATA.EX||{}, QT=DATA.QT||{};", "const EX={}, QT={};")
rep("const EXT=DATA.EXT||{};", "const EXT={}, SN={};   /* SN：脚注に添える本文の1文（作り直しで入る） */")
rep("const WP=DATA.WP||{};", "const WP={};")
rep("const GEN=DATA.GEN||{};", "const GEN={};")
rep("const CL=DATA.CL||{};", "const CL={};")
# META/CNT/POOL を記事ごとに作る関数へ
rep("const META=[], CNT=[];\nF.forEach((f,i)=>{ META[i]=null; CNT[i]={};\n  for(const e of (EXT[i]||[])){ if(e[0]==='_m'){ META[i]={sl:e[1],ch:Math.round(e[2]/3),lh:e[3],lhp:e[4],pv:e[5]}; continue; } CNT[i][e[0]]=e[1]; } });",
"const META=[], CNT=[];\nfunction prepMeta(i){ META[i]=null; CNT[i]={};\n  for(const e of (EXT[i]||[])){ if(e[0]==='_m'){ META[i]={sl:e[1],ch:Math.round(e[2]/3),lh:e[3],lhp:e[4],pv:e[5]}; continue; } CNT[i][e[0]]=e[1]; } }")
rep("const POOL=F.map((f,i)=>{ const out=[...f[7]];", "const POOL=[];\nfunction makePool(i){ const f=F[i]; const out=[...f[7]];")
i = s.index("function makePool(i)"); j = s.index("  return out; });", i)
s = s[:j] + "  return out; }" + s[j + len("  return out; });"):]
# 登録：記事レコードを番号に割り当て、技の候補まで作る
rep("const HOLD=DATA.HOLD||{};", "const HOLD={};")
rep("const QIX={}; F.forEach((f,i)=>QIX[f[2]]=i);", """const QIX={};
function register(rec){ const t=rec.f[1]; /* 振り分けは正式な記事名で（表示名は同名の別記事と重なることがある） */ if(TIX[t]!==undefined) return TIX[t]; const i=F.length;
  F.push(rec.f); TIX[t]=i; QIX[rec.f[2]]=i; EXT[i]=(rec.ext||[]).map(e=>e[0]!=='_m'&&Array.isArray(e[2])&&e[2].length>2?[e[0],e[1],e[2].slice(0,2),e[2].slice(2)]:e); if(rec.qt) QT[i]=rec.qt; if(rec.wp) WP[i]=rec.wp; if(rec.sn) SN[i]=rec.sn; if(rec.gen){ const g={...rec.gen}; if(Array.isArray(g.r)&&g.r.length>3){ g.ra=g.r.slice(3); g.r=g.r.slice(0,3); } GEN[i]=g; }   /* 一覧の事実・別名は先頭2件を本文に使い、残り（e[3]・ra）は脚注で見せる */ if(rec.hold) HOLD[i]=rec.hold;
  for(const [q,txt] of Object.entries(rec.rv||{})){ const j=QIX[q]; if(j!==undefined&&j!==i) RV[Math.min(i,j)+','+Math.max(i,j)]=txt; }
  prepMeta(i); POOL[i]=makePool(i); if(rec.hold||EXCL.has(t)) BLOCK.add(i); return i; }""")

# ---- 2. 保留・通報：確認画面はなくし、保留と除外リストの記事は選べないだけにする ----
rep_span("let DEC={}, REPS=[], isAdmin=false, dbRef=null;", "}catch(_){} })();",
"""const BLOCK=new Set();
function setCount(){ try{ document.getElementById('eyebrow').textContent='ひゃっかけんてん ／ '+N.toLocaleString('ja-JP')+'記事収録'; }catch(_){} }""")

# ---- 3. 選手選び：記事名で読み込む。候補は人気記事＋Wikipediaの検索候補 ----
rep("const rnd=(ex)=>{ let i; do{ i=Math.floor(Math.random()*N); }while(ex.includes(i)||BLOCK.has(i)); return i; };",
"""// ランダム：半分は人気記事から、半分は全記事から（振り分けファイルを1つ引いて、その中から選ぶ）
async function rnd(ex){ for(let k=0;k<12;k++){ let t;
    if(Math.random()<0.5&&POPULAR.length) t=POPULAR[Math.floor(Math.random()*POPULAR.length)];
    else { const b=await bucket(Math.floor(Math.random()*NB)); const ks=Object.keys(b); if(!ks.length) continue; t=ks[Math.floor(Math.random()*ks.length)]; }
    const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)) return i; }
  return ex.includes(0)?1:0; }""")
rep("""<input id="in${side}" list="names" placeholder="記事名を入力（例：富士山）" value="${i===null?'':esc(F[i][0])}" aria-label="${side===0?'青コーナー':'赤コーナー'}の記事">""",
    """<input id="in${side}" list="names${side}" placeholder="記事名を入力（例：富士山）" value="${i===null?'':esc(F[i][0])}" aria-label="${side===0?'青コーナー':'赤コーナー'}の記事" autocomplete="off"><datalist id="names${side}"></datalist>""")
rep("${i===null?'<div class=\"empty\">'+N+'記事から選べます。候補は入力すると出てきます。</div>':fighterCard(i)}`;",
    "${i===null?'<div class=\"empty\">'+N.toLocaleString('ja-JP')+'記事から選べます。日本語版Wikipediaの記事名を入れてください。</div>':fighterCard(i)}`;")
rep("""  el.querySelector('input').addEventListener('change',e=>{ const k=NAMES.indexOf(e.target.value.trim()); if(k>=0&&BLOCK.has(k)){ e.target.value=''; e.target.placeholder='「'+NAMES[k]+'」は確認中のため選べません'; return; } if(k>=0){ sel[side]=k; streak={idx:null,n:0}; renderPick(side); updateFight(); } });
  el.querySelector('[data-rnd]').onclick=()=>{ sel[side]=rnd([sel[1-side]]); streak={idx:null,n:0}; renderPick(side); updateFight(); };""",
"""  const inp=el.querySelector('input'), dl=el.querySelector('datalist'); let tm=null, seq=0;
  inp.addEventListener('input',()=>{ clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++seq;
    try{ const r=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=10&search='+encodeURIComponent(v)); const j=await r.json(); if(my!==seq) return;
      dl.innerHTML=(j[1]||[]).map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });
  inp.addEventListener('change',async e=>{ const v=e.target.value.trim(); if(!v) return; const note=el.querySelector('.empty');
    if(note) note.textContent='「'+v+'」を探しています…';
    let k=-1; try{ k=await loadTitle(v); }catch(_){ if(note) note.textContent='読み込めませんでした。通信状態を確かめて、もう一度入れてください。'; return; }
    if(k<0){ e.target.value=''; e.target.placeholder='「'+v+'」は収録していません'; if(note) note.textContent='「'+v+'」は収録していません。記事名が正確か確かめてください。一覧・曖昧さ回避のページや、事件・事故・災害など扱わない題材は入っていません。'; return; }
    if(BLOCK.has(k)){ e.target.value=''; e.target.placeholder='「'+v+'」は確認中のため選べません'; if(note) note.textContent='「'+v+'」は内容を確認中のため、いまは選べません。'; return; }
    sel[side]=k; streak={idx:null,n:0}; renderPick(side); updateFight(); });
  el.querySelector('[data-rnd]').onclick=async()=>{ sel[side]=await rnd([sel[1-side]]); streak={idx:null,n:0}; renderPick(side); updateFight(); };""")
rep("$('#omakase').onclick=()=>{ sel[0]=rnd([]); sel[1]=rnd([sel[0]]);", "$('#omakase').onclick=async()=>{ sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);")
rep("if($('#cont')) $('#cont').onclick=()=>{ const keep=w; const side=keep===ai?0:1; sel[side]=keep; sel[1-side]=rnd([keep]);",
    "if($('#cont')) $('#cont').onclick=async()=>{ const keep=w; const side=keep===ai?0:1; sel[side]=keep; sel[1-side]=await rnd([keep]);")
rep("$('#again').onclick=()=>{ streak={idx:null,n:0}; sel[0]=rnd([]); sel[1]=rnd([sel[0]]);",
    "$('#again').onclick=async()=>{ streak={idx:null,n:0}; sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);")

# ---- 4. 通報：GitHubのIssueを、記事名と理由が入った状態で開く ----
i = s.index("  document.querySelectorAll('[data-rep]').forEach(btn=>btn.onclick=async()=>{"); j = s.index("document.querySelectorAll('[data-rep]').forEach(x=>x.disabled=false); } });", i)
j += len("document.querySelectorAll('[data-rep]').forEach(x=>x.disabled=false); } });")
s = s[:i] + """  document.querySelectorAll('[data-rep]').forEach(btn=>btn.onclick=()=>{ const kind=btn.dataset.rep;
    const tgt=kind==='a'?F[ai][0]:kind==='b'?F[bi][0]:F[ai][0]+' 対 '+F[bi][0];
    const title=(kind==='text'?'【文面】':'【記事】')+tgt;
    const body='対戦：'+F[ai][0]+' 対 '+F[bi][0]+'\\n対象：'+(kind==='text'?'実況の文面':tgt+'の記事')+'\\n\\n気になった点（任意）：\\n';
    window.open('""" + REPO + """/issues/new?labels=report&title='+encodeURIComponent(title)+'&body='+encodeURIComponent(body),'_blank','noopener');
    $('#repmsg').textContent='GitHubの報告ページを開きました（GitHubのアカウントが必要です）。確認して、必要なら収録から外します。'; });""" + s[j:]

# ---- 5. 初期表示 ----
rep("""sel=[NAMES.indexOf('東京タワー'),NAMES.indexOf('エッフェル塔')]; if(sel[0]<0||sel[1]<0||BLOCK.has(sel[0])||BLOCK.has(sel[1])){ sel[0]=rnd([]); sel[1]=rnd([sel[0]]); }
renderPick(0); renderPick(1); updateFight(); renderRec(); recompute();""",
"""renderRec();
(async()=>{ try{
  const [m,ex]=await Promise.all([fetch('data/meta.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.json()), fetch('data/exclude.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():[]).catch(()=>[])]);
  N=m.n-(m.hold||0); NB=m.nb; VER=m.build||m.asof; POPULAR=m.popular||[]; EXCL=new Set(ex); setCount();
  sel=[await loadTitle('東京タワー'),await loadTitle('エッフェル塔')];
  if(sel[0]<0||sel[1]<0||BLOCK.has(sel[0])||BLOCK.has(sel[1])){ sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]); }
}catch(e){ $('#pickA').innerHTML='<div class="empty">記事データを読み込めませんでした。ページを再読み込みしてください。</div>'; return; }
  renderPick(0); renderPick(1); updateFight(); })();""")


# ---- 6. 結果を記事の読み込み順に左右されないようにする（番号ではなくQIDで順序・乱数を決める） ----
rep("const rival=(i,j)=>RV[Math.min(i,j)+','+Math.max(i,j)]||null;",
    "const rival=(i,j)=>RV[Math.min(i,j)+','+Math.max(i,j)]||null;\nconst QN=i=>+String(F[i][2]).slice(1), lt=(i,j)=>QN(i)<QN(j)||(QN(i)===QN(j)&&i<j), QK=(i,j)=>lt(i,j)?F[i][2]+'/'+F[j][2]:F[j][2]+'/'+F[i][2];")
rep("hash(Math.min(i,j)+'/'+Math.max(i,j)+'/'+i+c.m[1])", "hash(QK(i,j)+'/'+F[i][2]+c.m[1])")
rep("hash('kb'+Math.min(ai,bi)+'/'+Math.max(ai,bi))", "hash('kb'+QK(ai,bi))")
rep("  if(ai<bi) return simulate(ai,bi,opt);", "  if(lt(ai,bi)) return simulate(ai,bi,opt);")
rep("const K0=ai+'/'+bi;", "const K0=F[ai][2]+'/'+F[bi][2];")
# 分類（同じ種類どうしの比べ合いに使う）
rep("prepMeta(i); POOL[i]=makePool(i);", "CL[i]=rec.p?['Q5','ヒト']:(rec.gen&&rec.gen.c?[rec.gen.c,rec.gen.c]:undefined); prepMeta(i); POOL[i]=makePool(i);")


# ---- 7. 単独のページとして公開するための頭の部分 ----
rep('<title>百科拳典</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n',
"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>百科拳典（ひゃっかけんてん）</title>
<meta name="description" content="Wikipediaの記事が、事実だけで殴り合う。身の回りのモノや言葉にカメラをかざすと、その記事が今日の王者に挑みます。日本語版Wikipediaの約140万記事が、書かれている事実だけで真面目に戦うブラウザゲーム。">
<meta property="og:title" content="百科拳典（ひゃっかけんてん）">
<meta property="og:description" content="Wikipediaの記事が、事実だけで殴り合う。">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
""")
rep('</style>\n', '</style>\n</head>\n<body>\n', 1)
s = s.rstrip() + '\n</body>\n</html>\n'


# ---- 8. 王座戦：いまの王者に挑み、勝てば王座を奪う（勝敗はサーバーが計算し直して決める） ----
API = os.environ.get('HK_API', '')
rep('.card{background:var(--paper);border:1px solid var(--line);border-radius:6px}',
""".card{background:var(--paper);border:1px solid var(--line);border-radius:6px}
#throne{padding:16px;display:flex;flex-direction:column;gap:12px;border-top:4px solid var(--hl)}
#throne .crown{font-size:12px;letter-spacing:.12em;color:var(--muted)}
#throne .champ{font-family:var(--f-display);font-weight:400;font-size:clamp(22px,5vw,30px);line-height:1.2;overflow-wrap:anywhere}
#throne .champ a{font-family:var(--f-body);font-size:12px;margin-left:8px}
#throne .meta{font-size:13px;color:var(--muted)}
#throne .meta b{color:var(--ink)}
#throne form{display:flex;flex-wrap:wrap;gap:8px;align-items:stretch}
#throne input{flex:1 1 200px;min-width:0;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--ink)}
#throne input.nm{flex:0 1 150px}
#throne .msg{font-size:14px;min-height:1.4em}
#throne .msg.win{font-weight:700;color:var(--ok)}
#throne .msg.err{color:var(--b)}
#throne details{border-top:1px solid var(--line);padding-top:8px}
#throne summary{cursor:pointer;font-size:13px;color:var(--muted)}
#throne ol{margin:8px 0 0;padding-left:1.4em;font-size:13px;display:flex;flex-direction:column;gap:4px}
#throne ol .who{color:var(--muted)}
#throne .r-win{color:var(--ok);font-weight:700}
""")
rep('  <section id="setup" class="card"', """  <section id="throne" class="card" hidden aria-live="polite"></section>

  <section id="setup" class="card\"""")
rep("renderRec();\n(async()=>{ try{", """/* ---------- 王座戦 ---------- */
const API=""" + ("(location.hostname.endsWith('github.io')?'https://hyakka-kenten-api.y-krn.workers.dev':location.origin)" if API=='same' else "'"+API+"'") + """;
let THRONE=null;
const dt=s=>{ try{ const d=new Date(s); return (d.getMonth()+1)+'/'+d.getDate()+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }catch(_){ return ''; } };
const RES={win:'<span class="r-win">王座奪取</span>',lose:'防衛',draw:'引き分け（防衛）',late:'ひと足遅れ'};
function renderThrone(d,msg){ const el=$('#throne'); if(!d){ el.hidden=true; return; } THRONE=d; const c=d.champ; el.hidden=false;
  let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  el.innerHTML=`<div class="crown">王座戦 ／ 第${d.reignNo}代王者</div>
  <div class="champ">${esc(c.display)}<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(c.title)}" target="_blank" rel="noopener">記事 ↗</a></div>
  <div class="meta">防衛 <b>${c.defenses}</b>回 ／ 王座を取った人：<b>${esc(c.holder)}</b> ／ ${esc(dt(c.started_at))}から在位</div>
  <div class="meta">この王者を倒せる記事を、約140万記事の中から探してください。勝てば王座はあなたの記事のもの。結果は何度やっても同じなので、一度王座戦で戦った組み合わせは、もう戦えません。</div>
  <form id="chf"><input id="chT" list="chL" placeholder="挑戦する記事名" autocomplete="off" aria-label="挑戦する記事名"><datalist id="chL"></datalist>
    <input id="chN" class="nm" maxlength="16" placeholder="名前（任意）" value="${esc(nm)}" aria-label="名前"><button type="submit" class="btn">挑戦する</button></form>
  <div class="msg" id="chM">${msg||''}</div>
  <details><summary>最近の挑戦</summary><ol>${d.recent.map(x=>`<li>${esc(x.display)} <span class="who">（${esc(x.name)}・${esc(dt(x.at))}）</span> … ${RES[x.result]||''}</li>`).join('')||'<li>まだ挑戦はありません</li>'}</ol></details>
  <details><summary>最長防衛ランキング</summary><ol>${d.best.map(x=>`<li><b>${esc(x.display)}</b> 防衛${x.defenses}回 <span class="who">（${esc(x.holder)}${x.ended_at?'':'・在位中'}）</span></li>`).join('')}</ol></details>
  <details><summary>歴代王者</summary><ol reversed>${d.history.map(x=>`<li><b>${esc(x.display)}</b> 防衛${x.defenses}回 <span class="who">（${esc(x.holder)}・${esc(dt(x.started_at))}〜${x.ended_by?'、'+esc(x.ended_by)+'に敗れる':'在位中'}）</span></li>`).join('')}</ol></details>`;
  const inp=$('#chT'), dl=$('#chL'); let tm=null, sq=0;
  inp.addEventListener('input',()=>{ clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++sq;
    try{ const j=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=10&search='+encodeURIComponent(v)).then(r=>r.json()); if(my!==sq) return;
      dl.innerHTML=(j[1]||[]).map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });
  $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); }; }
async function loadThrone(msg){ if(!API) return; try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); if(d&&d.champ) renderThrone(d,msg); }catch(_){} }
async function doChallenge(){ const t=$('#chT').value.trim(), name=$('#chN').value.trim(), m=$('#chM'), btn=$('#chf button');
  if(!t){ m.className='msg err'; m.textContent='挑戦する記事名を入れてください'; return; }
  try{ localStorage.setItem('hk-name',name); }catch(_){}
  btn.disabled=true; m.className='msg'; m.textContent='「'+t+'」で挑戦しています…';
  let d; try{ const r=await fetch(API+'/api/challenge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,name})}); d=await r.json(); }
  catch(_){ btn.disabled=false; m.className='msg err'; m.textContent='送れませんでした。通信状態を確かめてください。'; return; }
  btn.disabled=false;
  if(d.error){ m.className='msg err'; m.textContent=d.error; return; }
  const msg=d.result==='win'?`<span class="msg win">${esc(d.challenger.display)}が${esc(d.champ.display)}を倒し、新王者になりました！（${esc(d.how||'')}）</span>`:
    d.result==='late'?`${esc(d.challenger.display)}は勝ちましたが、ひと足先に別の挑戦者が王者を倒していました。新しい王者に挑み直してください。`:
    d.result==='draw'?`${esc(d.challenger.display)}は引き分け。王者${esc(d.champ.display)}の防衛です。`:`${esc(d.champ.display)}の防衛（${d.champ.defenses}回目）。${esc(d.challenger.display)}は敗れました。`;
  // 対戦の中身をリングで見せる（同じ計算なので、サーバーと同じ結果になる）
  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ sel=[a,b]; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); } }catch(_){}
  await loadThrone(msg); }

renderRec();
(async()=>{ try{""")
rep("  renderPick(0); renderPick(1); updateFight(); })();", "  renderPick(0); renderPick(1); updateFight(); loadThrone(); })();")


# ---- 9. スマホ：入力欄に触れたときの自動拡大と、横方向のぐらつきを防ぐ ----
rep('</style>\n</head>', """html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
html,body{overflow-x:clip;max-width:100%}
input,select,textarea{font-size:16px!important}   /* iPhoneは16px未満の入力欄に触れると画面を拡大し、横にずれる */
</style>
</head>""")


# ---- 10. 対戦カード：技の一覧は畳んでおき、誰と誰の対戦かを先に見せる ----
rep("""<div class="empty">技の候補（相手に合わせて4つ選び、数字で勝っている相手には比べ技も出す）</div><ul class="moves">${POOL[i].map(m=>`<li><span class="mn">${esc(m[1])}</span><span class="mf">${esc(m[3])}</span></li>`).join('')}</ul>`; }""",
"""<details class="mvs"${WIDE()?' open':''}><summary>技の候補 ${POOL[i].length}個<span class="mvp">（${esc(POOL[i].slice(0,3).map(m=>m[1]).join('・'))}${POOL[i].length>3?' など':''}）</span></summary>
  <div class="empty">相手に合わせて4つ選び、数字で勝っている相手には比べ技も出す</div><ul class="moves">${POOL[i].map(m=>`<li><span class="mn">${esc(m[1])}</span><span class="mf">${esc(m[3])}</span></li>`).join('')}</ul></details>`; }
const WIDE=()=>{ try{ return matchMedia('(min-width: 720px)').matches; }catch(_){ return false; } };""")
rep('.fname a{font-size:12px;color:var(--muted)}', """.fname a{font-size:12px;color:var(--muted)}
.mvs{border-top:1px solid var(--line);padding-top:6px}
.mvs summary{cursor:pointer;font-size:13px;color:var(--muted);list-style-position:inside}
.mvs .mvp{font-size:12px}
.mvs[open] .mvp{display:none}
.mvs .empty{margin:6px 0}
.matchup{font-family:var(--f-display);font-weight:400;font-size:18px;line-height:1.35;text-align:center;overflow-wrap:anywhere}
.matchup .a{color:var(--a)} .matchup .b{color:var(--b)} .matchup .vs{color:var(--muted);font-size:14px;margin:0 .5em}""")
rep('<div class="go">', '<div class="matchup" id="mu" aria-live="polite"></div>\n    <div class="go">')
rep("function updateFight(){ $('#fight').disabled=!(sel[0]!==null&&sel[1]!==null&&sel[0]!==sel[1]); }",
    "function updateFight(){ $('#fight').disabled=!(sel[0]!==null&&sel[1]!==null&&sel[0]!==sel[1]);\n  const n=k=>sel[k]===null?'？':esc(F[sel[k]][0]); $('#mu').innerHTML=`<span class=\"a\">${n(0)}</span><span class=\"vs\">VS</span><span class=\"b\">${n(1)}</span>`; }")


# ---- 11. 足もとのルール説明（計算式）は公開しない ----
s = re.sub(r'\n    <span>ルール：[^\n]*</span>', '', s, count=1)
assert 'ルール：' not in s


# ---- 12. 「王座戦」と「自由対戦」を見出しで分ける ----
rep('<section id="setup" class="card" style="padding:16px;display:flex;flex-direction:column;gap:14px">',
    '<section id="setup" class="card" style="padding:16px;display:flex;flex-direction:column;gap:14px">\n    <div class="sechead"><h2>自由対戦</h2><span>好きな2記事を選んで戦わせる。結果は記録に残りません</span></div>')
rep('<div class="crown">王座戦 ／ 第${d.reignNo}代王者</div>',
    '<div class="sechead"><h2>王座戦</h2><span>いまの王者に挑み、勝てば王座を奪う</span></div>\n  <div class="crown">第${d.reignNo}代王者</div>')
rep('#throne{padding:16px;display:flex;flex-direction:column;gap:12px;border-top:4px solid var(--hl)}',
    """#throne{padding:16px;display:flex;flex-direction:column;gap:12px;border-top:4px solid var(--hl);background:color-mix(in srgb,var(--hl) 9%,var(--paper))}
#setup{border-top:4px solid var(--line)}
.sechead{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.sechead h2{margin:0;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3}
.sechead span{font-size:12px;color:var(--muted)}""")


# ---- 13. 王座戦の試合は、自由対戦と見た目・置き場所・結果の札を分ける ----
rep("let timer=null, current=null;", """let timer=null, current=null, MODE=null;   // MODE：王座戦の挑戦なら {res, no}
function ringHead(m){ if(!m) return '<div class="ringhead">自由対戦</div>';
  return `<div class="ringhead th">王座戦 ／ 第${m.no}代王者 ${esc(m.res.champ.display)} に ${esc(m.res.challenger.display)} が挑む</div>`; }""")
rep("const an=analyze(ai,bi); current={ai,bi,an};", """const an=analyze(ai,bi); current={ai,bi,an,mode:MODE}; MODE=null;""")
rep("const {r}=an; const ring=$('#ring'); ring.hidden=false;", """const {r}=an; const ring=$('#ring'); ring.hidden=false;
  (current.mode?$('#throne'):$('#setup')).after(ring); ring.classList.toggle('thmode',!!current.mode);""")
rep("""  ring.innerHTML=`
  <div class="mtype">""", """  ring.innerHTML=`
  ${ringHead(current.mode)}<div class="mtype">""")
rep("""  if(w!==null){ if(streak.idx===w) streak.n++; else streak={idx:w,n:1}; rec.best=Math.max(rec.best,streak.n); } else streak={idx:null,n:0};""",
"""  const M=current.mode;
  if(M) streak={idx:null,n:0};
  else if(w!==null){ if(streak.idx===w) streak.n++; else streak={idx:w,n:1}; rec.best=Math.max(rec.best,streak.n); } else streak={idx:null,n:0};""")
rep("""  const title=w===null?'引き分け':`${F[w][0]}の勝ち`;""",
"""  let title=w===null?'引き分け':`${F[w][0]}の勝ち`;
  if(M){ const x=M.res; title=x.result==='win'?`新王者誕生！ 第${M.no+1}代王者 ${x.challenger.display}`:x.result==='late'?`${x.challenger.display}の勝ち。ただし王座はすでに別の記事へ`:x.result==='draw'?`引き分け。王者${x.champ.display}の防衛`:`王者${x.champ.display}、${x.champ.defenses}度目の防衛`; }""")
rep("""  const share=w===null?`【百科拳典】""", """  let share=w===null?`【百科拳典】""")
rep("""  const seen=new Map(); r.summoned.forEach(t=>seen.set(t[2],t));""",
"""  if(M){ const x=M.res; share=share.replace('【百科拳典】','【百科拳典 王座戦】')+(x.result==='win'?`第${M.no+1}代王者に。`:x.result==='lose'||x.result==='draw'?`王者は${x.champ.defenses}度目の防衛。`:''); }
  const seen=new Map(); r.summoned.forEach(t=>seen.set(t[2],t));""")
rep("""    <div class="next">
      ${w!==null?`<button type="button" class="btn big" id="cont">${esc(F[w][0])}に次の挑戦者</button>`:''}
      <button type="button" class="btn" id="again">別の組み合わせ</button>
      <button type="button" class="btn" id="back">選び直す</button>
    </div>""", """    <div class="next">${M?`
      <button type="button" class="btn big" id="thr">${M.res.result==='win'?'新王者に挑む':'別の記事で挑む'}</button>
      <button type="button" class="btn" id="tofree">自由対戦へ</button>`:`
      ${w!==null?`<button type="button" class="btn big" id="cont">${esc(F[w][0])}に次の挑戦者</button>`:''}
      <button type="button" class="btn" id="again">別の組み合わせ</button>
      <button type="button" class="btn" id="back">選び直す</button>`}
    </div>""")
rep("""  $('#again').onclick=async()=>{""", """  if(M){ $('#thr').onclick=()=>{ $('#throne').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const t=$('#chT'); if(t) t.focus({preventScroll:true}); },400); };
    $('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }; }
  if($('#again')) $('#again').onclick=async()=>{""")
rep("""  $('#back').onclick=()=>{ $('#setup').scrollIntoView""", """  if($('#back')) $('#back').onclick=()=>{ $('#setup').scrollIntoView""")
# 挑戦したときは王座戦の試合として再生する
rep("if(a>=0&&b>=0){ sel=[a,b]; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); }",
    "if(a>=0&&b>=0){ MODE={res:d,no:THRONE?THRONE.reignNo:1}; startBattle([a,b]); }")   # 自由対戦のカードは書き換えない
rep("function startBattle(){\n  clearInterval(timer);\n  const [ai,bi]=sel;", "function startBattle(pair){\n  clearInterval(timer);\n  const [ai,bi]=pair||sel;")
rep('#setup{border-top:4px solid var(--line)}', """#setup{border-top:4px solid var(--line)}
.ringhead{font-size:13px;font-weight:700;color:var(--muted);letter-spacing:.06em;padding:4px 0 6px;border-bottom:1px solid var(--line);margin-bottom:6px}
.ringhead.th{color:var(--ink);background:color-mix(in srgb,var(--hl) 35%,var(--paper));border:none;border-radius:4px;padding:6px 10px}
.thmode .result{box-shadow:0 0 0 4px var(--hl) inset}
.thmode .result .win{color:var(--hl)}""")


# ---- 14. 自由対戦では、いまの王者を選べないようにする（王者との勝負は王座戦だけ） ----
rep("let THRONE=null;", """let THRONE=null;
const isChamp=i=>!!(THRONE&&i!==null&&i>=0&&F[i]&&F[i][1]===THRONE.champ.title);
async function fixChamp(){ for(const s of [0,1]){ if(isChamp(sel[s])){ sel[s]=await rnd([sel[1-s]]); renderPick(s); const n=$(s===0?'#pickA':'#pickB').querySelector('.empty'); if(n) n.textContent='いまの王者は自由対戦に出せないので、入れ替えました'; } } updateFight(); }""")
rep("const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)) return i; }",
    "const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)&&!isChamp(i)) return i; }")
rep("if(note) note.textContent='「'+v+'」は内容を確認中のため、いまは選べません。'; return; }",
    "if(note) note.textContent='「'+v+'」は内容を確認中のため、いまは選べません。'; return; }\n    if(isChamp(k)){ e.target.value=''; e.target.placeholder='「'+v+'」はいまの王者です'; if(note) note.textContent='「'+v+'」はいまの王者なので、自由対戦には出せません。戦わせたいときは、上の王座戦から挑んでください。'; return; }")
rep("const [ai,bi]=pair||sel; if(ai===null||bi===null||BLOCK.has(ai)||BLOCK.has(bi)) return;",
    "const [ai,bi]=pair||sel; if(ai===null||bi===null||BLOCK.has(ai)||BLOCK.has(bi)) return;\n  if(!pair&&(isChamp(ai)||isChamp(bi))){ fixChamp(); return; }")
rep("if(d&&d.champ) renderThrone(d,msg);", "if(d&&d.champ){ renderThrone(d,msg); fixChamp(); }")


# ---- 15. 記事選びのお知らせは、技一覧（畳まれている）ではなく入力欄のすぐ下に出す ----
rep('data-rnd="${side}">ランダム</button></div>', 'data-rnd="${side}">ランダム</button></div>\n  <div class="pmsg" aria-live="polite"></div>')
rep("const note=el.querySelector('.empty');", "const note=el.querySelector('.pmsg');")
rep("querySelector('.empty'); if(n) n.textContent='いまの王者", "querySelector('.pmsg'); if(n) n.textContent='いまの王者")
rep('.matchup{', '.pmsg{font-size:13px;color:var(--b)}\n.pmsg:empty{display:none}\n.matchup{')


# ---- 16. 自由対戦の初期表示は、毎回ランダムな組み合わせにする ----
rep("""  sel=[await loadTitle('東京タワー'),await loadTitle('エッフェル塔')];
  if(sel[0]<0||sel[1]<0||BLOCK.has(sel[0])||BLOCK.has(sel[1])){ sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]); }""",
"""  sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);""")


# ---- 17. Google Search Console の所有権確認 ----
# （GitHub Pages時代の Search Console 確認用タグは、hyakkakenten.com への引っ越しで不要になったので外した）
# rep('<meta name="twitter:card" content="summary">\n', '<meta name="twitter:card" content="summary">\n<meta name="google-site-verification" content="3es2dab9K6v41F4ald_9FXt0Djnh8pU9qI8MPVjV5f0" />\n')


# ---- 18. 対戦URLで共有：?a=記事&b=記事（自由対戦）／?c=挑戦の番号（王座戦の記録） ----
rep("current={ai,bi,an,mode:MODE}; MODE=null;", "current={ai,bi,an,mode:MODE}; MODE=null; try{ history.replaceState(null,'',battleURL()); }catch(_){}")
rep("  const seen=new Map(); r.summoned.forEach(t=>seen.set(t[2],t));", "  const SHAREURL=battleURL();\n  const seen=new Map(); r.summoned.forEach(t=>seen.set(t[2],t));")
rep('<div class="share"><output id="share">${esc(share)}</output><button type="button" class="btn small" id="copy">コピー</button></div>',
    """<div class="share"><output id="share">${esc(share)}</output><button type="button" class="btn small" id="copy">コピー</button></div>
    <div class="share2"><a class="btn small" id="tw" target="_blank" rel="noopener" href="https://x.com/intent/tweet?text=${encodeURIComponent(share)}&url=${encodeURIComponent(SHAREURL)}">Xに投稿</a>${navigator.share?'<button type="button" class="btn small" id="nshare">共有</button>':''}<a class="url" href="${esc(SHAREURL)}">この試合のURL</a></div>""")
rep("const t=$('#share').textContent;", "const t=$('#share').textContent+'\\n'+SHAREURL;")
rep("  $('#copy').onclick=async", "  if($('#nshare')) $('#nshare').onclick=()=>{ navigator.share({title:'百科拳典',text:$('#share').textContent,url:SHAREURL}).catch(()=>{}); };\n  $('#copy').onclick=async")
rep('.share{display:flex', '.share2{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}\n.share2 .url{font-size:12px;color:inherit;opacity:.8}\n.share{display:flex')
rep('return `<div class="ringhead th">王座戦 ／ 第${m.no}代王者', 'return `<div class="ringhead th">${m.replay?\'王座戦の記録（\'+esc(dt(m.res.at))+\'）\':\'王座戦\'} ／ 第${m.no}代王者')
rep("MODE={res:d,no:THRONE?THRONE.reignNo:1}", "MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}")
rep("let THRONE=null;", """let THRONE=null;
function battleURL(){ const base=location.origin+location.pathname; if(!current) return base;
  if(current.mode&&current.mode.res&&current.mode.res.id) return base+'?c='+current.mode.res.id;
  return base+'?a='+encodeURIComponent(F[current.ai][1])+'&b='+encodeURIComponent(F[current.bi][1]); }
// 共有URLから開いたとき：その試合を再生する。うまくいかなければ false
async function openShared(){ const q=new URLSearchParams(location.search);
  if(q.get('c')&&API){ try{ await loadThrone(); const x=await fetch(API+'/api/challenge/'+encodeURIComponent(q.get('c'))).then(r=>r.json()); if(x.error) return false;
      const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return false;
      sel[0]=await rnd([a,b]); sel[1]=await rnd([a,b,sel[0]]); renderPick(0); renderPick(1); updateFight();
      MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); return true; }catch(_){ return false; } }
  const ta=q.get('a'), tb=q.get('b'); if(!ta||!tb) return false;
  await loadThrone();
  const ids=[await loadTitle(ta).catch(()=>-1), await loadTitle(tb).catch(()=>-1)]; const why=[];
  for(const s of [0,1]){ const i=ids[s], t=[ta,tb][s];
    if(i<0) why[s]='「'+t+'」は収録していないので、別の記事にしました';
    else if(BLOCK.has(i)) why[s]='「'+t+'」は確認中なので、別の記事にしました';
    else if(isChamp(i)) why[s]='「'+t+'」はいまの王者なので自由対戦に出せません。別の記事にしました';
    else sel[s]=i; }
  for(const s of [0,1]) if(why[s]) sel[s]=await rnd([sel[1-s]]);
  renderPick(0); renderPick(1); updateFight();
  for(const s of [0,1]) if(why[s]){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n) n.textContent=why[s]; }
  if(!why[0]&&!why[1]) startBattle(); return true; }""")
rep("  sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);", "  if(await openShared()) return; sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);")


# ---- 19. ファビコン・ホーム画面のアイコン・共有カードの画像 ----
rep('<meta name="twitter:card" content="summary">\n', """<meta name="twitter:card" content="summary">
<meta property="og:image" content="https://hyakkakenten.com/og.png">
<meta property="og:url" content="https://hyakkakenten.com/">
<link rel="canonical" href="https://hyakkakenten.com/">
<link rel="icon" href="favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="32x32" href="favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="favicon-16.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#0e288c">
""")


# ---- 20. 共有ボタンが使える端末（スマホ）ではコピーボタンを出さない。パソコンなど共有できない端末だけに残す ----
rep('<output id="share">${esc(share)}</output><button type="button" class="btn small" id="copy">コピー</button>',
    '<output id="share">${esc(share)}</output>${navigator.share?\'\':\'<button type="button" class="btn small" id="copy">コピー</button>\'}')
rep("  $('#copy').onclick=async e=>", "  if($('#copy')) $('#copy').onclick=async e=>")


# ---- 21. 「言語版の数」は使わない（日本の記事が不利になり、不公平感が強いため） ----
n0 = len(s)
s = re.sub(r"\n    out\.push\(\['MULTI','多言語包囲'[^\n]*", '', s, count=1)
s = re.sub(r"\n  _sl:\{lab:'言語版の数'[^\n]*", '', s, count=1)
assert len(s) < n0 and '多言語包囲' not in s.split('const MID=')[0].split('function extMoves')[1][:3000] if 'function extMoves' in s else True
rep("const v=k==='_sl'?m.sl:", "if(k==='_sl') return null; const v=")
rep("['_sl','言語版の数','多くの言語で書かれているほう'],", "")


# 瞬殺のきっかけは、言語版の数の代わりに「1年間の閲覧数」で5000倍以上の差（どちらも日本語版の数字なので公平）
rep("R.filter(x=>PHYS.includes(x.k)||x.k==='_sl').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_sl'?40:1e4))",
    "R.filter(x=>PHYS.includes(x.k)||x.k==='_pv').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_pv'?5000:1e4))", 2)
rep("""      if(gap.k==='_sl'){
        log.push(sys(P(['{L}、礼儀正しく日本語で名乗る。','{L}、深く一礼して名乗りを上げる。日本語で。'],o)));
        log.push(sys(P(['{W}、{n}の言語で一斉に名乗り返す。{L}は最初の3言語までは聞き取れた。','{W}の名乗りが{n}の言語に翻訳されて会場に響く。{L}の名乗りは、日本語版にしか載っていない。','{W}、{n}言語分の名乗りを同時に上げる。通訳が足りず、会場は混乱した。'],o)));""",
"""      if(gap.k==='_pv'){
        log.push(sys(P(['{L}、名乗りを上げる。客席の反応は控えめだった。','{L}、深く一礼して入場する。拍手は、まばらだった。','{L}、入場。会場の何人かが、記事名を検索し始めた。'],o)));
        log.push(sys(P(['{W}が入場すると、{vw}読まれてきた視線が一斉に{L}へ向いた。','{W}は名乗る必要がない。{vw}読まれているので、全員もう知っている。','{L}の記事は{vl}、{W}は{vw}。読まれた回数の差が、そのまま圧になった。'],o)));""")


# ---- 22. 記事名は「候補から選ぶ」だけにする。候補はWikipediaの検索候補のうち、収録している記事だけ ----
rep("const TIX={};      // 記事名 → 番号", """const TIX={};      // 記事名 → 番号
const TIDX={};     // 記事名だけの索引（data/t/）：候補を収録記事に絞るため
async function tindex(k){ if(!TIDX[k]) TIDX[k]=fetch('data/t/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    return new Set(JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text())); }).catch(()=>{ delete TIDX[k]; return new Set(); }); return TIDX[k]; }
async function inData(t){ return (await tindex(fnv(t)%NB)).has(t); }
// 入力に合う候補：Wikipediaの検索候補（読み・転送ページにも強い）から、収録している記事だけを残す
async function suggest(v,exclude){ const j=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=20&search='+encodeURIComponent(v)).then(r=>r.json());
  const c=[...new Set(j[1]||[])]; const ok=await Promise.all(c.map(t=>inData(t))); return c.filter((t,i)=>ok[i]&&!(exclude&&exclude(t))).slice(0,10); }
const champTitle=()=>THRONE&&THRONE.champ?THRONE.champ.title:null;""")
# 自由対戦の入力欄
rep("""    try{ const r=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=10&search='+encodeURIComponent(v)); const j=await r.json(); if(my!==seq) return;
      dl.innerHTML=(j[1]||[]).map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });""",
"""    try{ const list=await suggest(v,t=>t===champTitle()); if(my!==seq) return; OPT=new Set(list);
      dl.innerHTML=list.map(n=>`<option value="${esc(n)}"></option>`).join('');
      const note=el.querySelector('.pmsg'); if(note){ if(!list.length) note.textContent='「'+v+'」に合う収録記事が見つかりません'; else if(/見つかりません$/.test(note.textContent)) note.textContent=''; } }catch(_){} },250); });""")
rep("const inp=el.querySelector('input'), dl=el.querySelector('datalist'); let tm=null, seq=0;",
    "const inp=el.querySelector('input'), dl=el.querySelector('datalist'); let tm=null, seq=0, OPT=new Set();")
rep("""  inp.addEventListener('change',async e=>{ const v=e.target.value.trim(); if(!v) return; const note=el.querySelector('.pmsg');""",
"""  inp.addEventListener('change',async e=>{ const v=e.target.value.trim(); if(!v) return; const note=el.querySelector('.pmsg');
    if(!OPT.has(v)){ if(note) note.textContent='入力すると出てくる候補の中から選んでください（収録している記事だけが候補に出ます）'; return; }""")
# 王座戦の入力欄
rep("""    try{ const j=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=10&search='+encodeURIComponent(v)).then(r=>r.json()); if(my!==sq) return;
      dl.innerHTML=(j[1]||[]).map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });""",
"""    try{ const list=await suggest(v,t=>t===champTitle()); if(my!==sq) return; CHOPT=new Set(list);
      dl.innerHTML=list.map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });""")
rep("let THRONE=null;", "let THRONE=null, CHOPT=new Set();")
rep("""  if(!t){ m.className='msg err'; m.textContent='挑戦する記事名を入れてください'; return; }""",
"""  if(!t){ m.className='msg err'; m.textContent='挑戦する記事名を入れてください'; return; }
  if(!CHOPT.has(t)){ m.className='msg err'; m.textContent='入力すると出てくる候補の中から選んでください（収録している記事だけが候補に出ます）'; return; }""")

# ---- 23. 決め手は短くまとめる：勝者の決め手／裏目に出た技／因縁、を各1行に ----
rep("""  const lines=dec.map(d=>d.who===-1?`因縁の初撃1.5倍がなければ、${esc(nm(d.alt))}${d.alt===null?'':'の勝ち'}だった`:
    d.who===d.alt?`${esc(F[d.who][0])}が【${esc(d.move)}】を使わなければ、${esc(F[d.who][0])}の勝ちだった（自滅）`:
    `${esc(F[d.who][0])}の【${esc(d.move)}】がなければ、${esc(nm(d.alt))}${d.alt===null?'':'の勝ち'}だった`);""",
"""  const mv=(arr)=>arr.slice(0,3).map(d=>'【'+esc(d.move)+'】').join('')+(arr.length>3?'ほか'+(arr.length-3)+'つ':'');
  const byWho=i=>dec.filter(d=>d.who===i&&d.who!==d.alt);
  const lines=[];
  for(const i of (w===null?[ai,bi]:[w,l])){ const k=byWho(i); if(k.length) lines.push(`<b>${i===w?'決め手':'惜しかった'}</b>：${esc(F[i][0])}の${mv(k)}`); }
  for(const i of [ai,bi]){ const k=dec.filter(d=>d.who===i&&d.who===d.alt); if(k.length) lines.push(`<b>自滅</b>：${esc(F[i][0])}の${mv(k)}（使わなければ勝っていた）`); }
  if(dec.some(d=>d.who===-1)) lines.push('<b>因縁</b>：初撃の1.5倍がなければ、結果は違っていた');""")
rep("""lines.length?`<div><div class="sub">決め手（外して再試合すると結果が変わるもの）</div><ul>${lines.map(x=>`<li>${x}</li>`).join('')}</ul></div>`""",
    """lines.length?`<div class="keys">${lines.map(x=>`<div>${x}</div>`).join('')}</div>`""")
rep('.share2{display:flex', '.keys{display:flex;flex-direction:column;gap:2px;font-size:14px}\n.share2{display:flex')


rep('能力値だけなら${esc(nm(an.baseW))}が勝つ組み合わせ', '能力値だけなら${an.baseW===null?\'引き分けの\':esc(nm(an.baseW))+\'が勝つ\'}組み合わせ')


# ---- 24. 候補から選ぶまでは、対戦開始・挑戦のボタンを押せないようにする ----
rep("function updateFight(){ $('#fight').disabled=!(sel[0]!==null&&sel[1]!==null&&sel[0]!==sel[1]);",
    """const pickOK=s=>{ const i=sel[s]; if(i===null) return false; const e=$('#in'+s); if(!e) return true; const v=e.value.trim(); return v===F[i][0]||v===F[i][1]; };   // 入力欄を書き換え中（選び直す途中）は未確定
function updateFight(){ $('#fight').disabled=!(sel[0]!==null&&sel[1]!==null&&sel[0]!==sel[1]&&pickOK(0)&&pickOK(1));""")
rep("  inp.addEventListener('input',()=>{ clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++seq;",
    "  inp.addEventListener('input',()=>{ updateFight(); clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++seq;")
rep('<button type="submit" class="btn">挑戦する</button>', '<button type="submit" class="btn" disabled>挑戦する</button>')
rep("  inp.addEventListener('input',()=>{ clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++sq;",
    "  const chk=()=>{ $('#chf button').disabled=!CHOPT.has(inp.value.trim()); };\n  inp.addEventListener('change',chk);\n  inp.addEventListener('input',()=>{ chk(); clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++sq;")
rep("if(my!==sq) return; CHOPT=new Set(list);", "if(my!==sq) return; CHOPT=new Set(list); chk();")


# ---- 25. 記事名の検索を部分一致に。候補はブラウザ任せの datalist をやめ、自前の候補リストで出す ----
rep("""async function suggest(v,exclude){ const j=await fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=20&search='+encodeURIComponent(v)).then(r=>r.json());
  const c=[...new Set(j[1]||[])]; const ok=await Promise.all(c.map(t=>inData(t))); return c.filter((t,i)=>ok[i]&&!(exclude&&exclude(t))).slice(0,10); }""",
"""// 部分一致：記事名を2文字ずつに切った索引（data/g/）から、いちばん絞り込める2文字の一覧を取り、全体を含むものだけ残す
const GIDX={};
async function gindex(k){ if(!GIDX[k]) GIDX[k]=fetch('data/g/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(()=>{ delete GIDX[k]; return {}; }); return GIDX[k]; }
const normQ=s=>s.normalize('NFKC').toLowerCase().replace(/[ぁ-ゖ]/g,c=>String.fromCharCode(c.charCodeAt(0)+0x60));   // ひらがなはカタカナにそろえる
async function partial(v){ const n=normQ(v); if(n.length<2) return [];
  let gs=[...new Set(Array.from({length:n.length-1},(_,i)=>n.slice(i,i+2)))];
  if(gs.length>6){ const st=(gs.length-1)/5; gs=[0,1,2,3,4,5].map(i=>gs[Math.round(i*st)]); }
  const lists=await Promise.all(gs.map(async g=>(await gindex(fnv(g)%NB))[g]||[0,[]]));
  lists.sort((a,b)=>a[0]-b[0]); if(!lists[0][0]) return [];
  return lists[0][1].filter(t=>normQ(t).includes(n)); }
// Wikipediaの前方一致（転送ページの名前にも強い）と、自前の部分一致を合わせる。完全一致→部分一致（よく読まれている順）→Wikipediaだけが拾えたもの
async function suggest(v,exclude){
  const pre=fetch('https://ja.wikipedia.org/w/api.php?action=opensearch&format=json&origin=*&namespace=0&redirects=resolve&limit=15&search='+encodeURIComponent(v)).then(r=>r.json()).then(async j=>{ const c=[...new Set(j[1]||[])]; const ok=await Promise.all(c.map(t=>inData(t))); return c.filter((t,i)=>ok[i]); }).catch(()=>[]);
  const [a,b]=await Promise.all([pre,partial(v).catch(()=>[])]); const n=normQ(v);
  const all=[...new Set([...b.filter(t=>normQ(t)===n),...a.filter(t=>normQ(t)===n),...b,...a])];   // 完全一致のあとは、よく読まれている順
  return all.filter(t=>!(exclude&&exclude(t))).slice(0,12); }
// 候補リスト：ブラウザごとの絞り込みに左右されないよう自前で出す（タップ・↑↓・Enterで選べる）
function showSugg(inp,ul,list){ ul.innerHTML=list.map((t,i)=>`<li role="option" data-i="${i}">${esc(t)}</li>`).join(''); ul.hidden=!list.length||document.activeElement!==inp; ul._list=list; ul._on=-1;
  if(inp._sg) return; inp._sg=1;
  const pick=t=>{ inp.value=t; ul.hidden=true; inp.dispatchEvent(new Event('change')); };
  ul.addEventListener('mousedown',e=>{ const li=e.target.closest('li'); if(!li) return; e.preventDefault(); pick(ul._list[+li.dataset.i]); });
  inp.addEventListener('blur',()=>setTimeout(()=>{ ul.hidden=true; },150));
  inp.addEventListener('change',()=>{ if(ul._list&&ul._list.includes(inp.value.trim())) ul.hidden=true; });
  inp.addEventListener('focus',()=>{ if(ul._list&&ul._list.length&&inp.value.trim()) ul.hidden=false; });
  inp.addEventListener('keydown',e=>{ if(ul.hidden||!ul._list||!ul._list.length) return; const L=ul.querySelectorAll('li');
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){ e.preventDefault(); ul._on=(ul._on+(e.key==='ArrowDown'?1:-1)+L.length)%L.length; L.forEach((x,i)=>x.classList.toggle('on',i===ul._on)); L[ul._on].scrollIntoView({block:'nearest'}); }
    else if(e.key==='Enter'&&ul._on>=0){ e.preventDefault(); pick(ul._list[ul._on]); }
    else if(e.key==='Escape'){ ul.hidden=true; } }); }""")
rep('<input id="in${side}" list="names${side}" placeholder="記事名を入力（例：富士山）" value="${i===null?\'\':esc(F[i][0])}" aria-label="${side===0?\'青コーナー\':\'赤コーナー\'}の記事" autocomplete="off"><datalist id="names${side}"></datalist>',
    '<span class="sgw"><input id="in${side}" placeholder="記事名の一部を入力（例：富士）" value="${i===null?\'\':esc(F[i][0])}" aria-label="${side===0?\'青コーナー\':\'赤コーナー\'}の記事" autocomplete="off"><ul class="sg" role="listbox" hidden></ul></span>')
rep('<input id="chT" list="chL" placeholder="挑戦する記事名" autocomplete="off" aria-label="挑戦する記事名"><datalist id="chL"></datalist>',
    '<span class="sgw"><input id="chT" placeholder="挑戦する記事名（一部でも可）" autocomplete="off" aria-label="挑戦する記事名"><ul class="sg" id="sgT" role="listbox" hidden></ul></span>')
rep("const inp=el.querySelector('input'), dl=el.querySelector('datalist');", "const inp=el.querySelector('input'), dl=el.querySelector('.sg');")
rep("const inp=$('#chT'), dl=$('#chL');", "const inp=$('#chT'), dl=$('#sgT');")
rep("""      dl.innerHTML=list.map(n=>`<option value="${esc(n)}"></option>`).join('');
      const note=el.querySelector('.pmsg');""", """      showSugg(inp,dl,list);
      const note=el.querySelector('.pmsg');""")
rep("""      dl.innerHTML=list.map(n=>`<option value="${esc(n)}"></option>`).join(''); }catch(_){} },250); });
  $('#chf').onsubmit""", """      showSugg(inp,dl,list); }catch(_){} },250); });
  $('#chf').onsubmit""")
rep('    <datalist id="names"></datalist>\n', '')
rep('.share2{display:flex', """.sgw{position:relative;flex:1;min-width:0;display:flex}
.sgw input{flex:1;min-width:0}
#throne .sgw{flex:1 1 200px}
.sg{position:absolute;left:0;right:0;top:100%;z-index:30;margin:2px 0 0;padding:4px 0;list-style:none;background:var(--paper);border:1px solid var(--line);border-radius:6px;box-shadow:0 6px 18px rgba(0,0,0,.15);max-height:min(60vh,360px);overflow:auto}
.sg li{padding:9px 12px;cursor:pointer;font-size:15px;line-height:1.35;overflow-wrap:anywhere}
.sg li:hover,.sg li.on{background:var(--a-soft)}
.share2{display:flex""")


# ---- 26. スマホ：候補リストがキーボードに隠れないよう、入力欄を画面上部へ寄せ、リストの高さを見えている範囲に合わせる ----
rep("function showSugg(inp,ul,list){ ul.innerHTML=", """const TOUCH=(()=>{ try{ return matchMedia('(pointer: coarse)').matches; }catch(_){ return false; } })();
function fitSugg(inp,ul){ if(ul.hidden) return; const vv=window.visualViewport; const r=inp.getBoundingClientRect();
  const bottom=vv?vv.offsetTop+vv.height:innerHeight; ul.style.maxHeight=Math.max(140,Math.floor(bottom-r.bottom-16))+'px'; }
function liftInput(inp){ if(!TOUCH) return; setTimeout(()=>{ const r=inp.getBoundingClientRect(); const top=window.visualViewport?window.visualViewport.offsetTop:0; if(r.top-top>70) window.scrollBy({top:r.top-top-12,behavior:'smooth'}); },350); }
if(typeof window!=='undefined'&&window.visualViewport){ const re=()=>document.querySelectorAll('.sg').forEach(ul=>{ const i=ul.parentNode.querySelector('input'); if(i) fitSugg(i,ul); }); visualViewport.addEventListener('resize',re); visualViewport.addEventListener('scroll',re); }
function showSugg(inp,ul,list){ ul.innerHTML=""")
rep("ul.hidden=!list.length||document.activeElement!==inp; ul._list=list; ul._on=-1;", "ul.hidden=!list.length||document.activeElement!==inp; ul._list=list; ul._on=-1; fitSugg(inp,ul);")
rep("  inp.addEventListener('focus',()=>{ if(ul._list&&ul._list.length&&inp.value.trim()) ul.hidden=false; });",
    "  inp.addEventListener('focus',()=>{ if(ul._list&&ul._list.length&&inp.value.trim()){ ul.hidden=false; fitSugg(inp,ul); } });")


rep("const inp=el.querySelector('input'), dl=el.querySelector('.sg');", "const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));")
rep("const inp=$('#chT'), dl=$('#sgT');", "const inp=$('#chT'), dl=$('#sgT'); inp.addEventListener('focus',()=>liftInput(inp));")


# ---- 27. 王座戦：挑む相手（王者）を送って取り違えを防ぐ／王座戦欄を30秒ごと・タブに戻ったときに更新（入力中の内容は残す） ----
rep("body:JSON.stringify({title:t,name})", "body:JSON.stringify({title:t,name,reign:THRONE&&THRONE.champ?THRONE.champ.id:0})")
rep("  if(d.error){ m.className='msg err'; m.textContent=d.error; return; }",
    "  if(d.error&&d.changed){ await loadThrone(null,true); const m2=$('#chM'); m2.className='msg err'; m2.textContent=d.error; return; }\n  if(d.error){ m.className='msg err'; m.textContent=d.error; return; }")
rep("async function loadThrone(msg){ if(!API) return; try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); if(d&&d.champ){ renderThrone(d,msg); fixChamp(); } }catch(_){} }",
"""// keep=true なら、入力中の記事名・名前・カーソル位置を残したまま描き直す
function renderKeep(d,msg){ const t=$('#chT'), n=$('#chN'); const prev={t:t?t.value:'',n:n?n.value:'',f:document.activeElement&&document.activeElement.id};
  renderThrone(d,msg); const t2=$('#chT'), n2=$('#chN'); if(t2){ t2.value=prev.t; t2.dispatchEvent(new Event('change')); } if(n2&&prev.n) n2.value=prev.n;
  if(prev.f==='chT'&&t2) t2.focus({preventScroll:true}); else if(prev.f==='chN'&&n2) n2.focus({preventScroll:true}); }
async function loadThrone(msg,keep){ if(!API) return; try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); if(d&&d.champ){ keep?renderKeep(d,msg):renderThrone(d,msg); fixChamp(); } }catch(_){} }
// 王者が変わっていたら、王座戦欄を新しくする（30秒ごと・タブに戻ったとき）
async function refreshThrone(){ if(!API||document.hidden||!THRONE) return; try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); if(!d||!d.champ) return;
  const o=THRONE.champ; if(d.champ.id===o.id&&d.champ.defenses===o.defenses) return;
  const busy=$('#chf button')&&$('#chf button').disabled&&$('#chM')&&/挑戦しています/.test($('#chM').textContent); if(busy) return;
  renderKeep(d,d.champ.id!==o.id?'王者が「'+esc(d.champ.display)+'」に変わりました':($('#chM')?$('#chM').innerHTML:'')); fixChamp(); }catch(_){} }
setInterval(refreshThrone,30000); document.addEventListener('visibilitychange',()=>{ if(!document.hidden) refreshThrone(); });""")


# ---- 28. 結果の札に、戦った2記事のWikipediaへのリンクを置く（王座戦・自由対戦の共通） ----
rep('    <div class="share"><output id="share">', """    <div class="reads"><span>記事を読む</span>${[ai,bi].map(i=>`<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[i][1])}" target="_blank" rel="noopener">${esc(F[i][0])} ↗</a>`).join('')}</div>
    <div class="share"><output id="share">""")
rep('.share2{display:flex', """.reads{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;font-size:13px}
.reads span{opacity:.75;margin-right:2px}
.reads a{color:inherit;border:1px solid currentColor;border-radius:999px;padding:4px 12px;text-decoration:none;font-weight:700;overflow-wrap:anywhere}
.reads a:hover{background:rgba(255,255,255,.12)}
.share2{display:flex""")


# ---- 29. アクセス解析（Cloudflare Web Analytics：Cookieを使わない） ----
rep('</body>', '<!-- Cloudflare Web Analytics --><script type=\'module\' src=\'https://static.cloudflareinsights.com/beacon.min.js\' data-cf-beacon=\'{"token": "92aaad9660e1433f8d518c17a8ac2512"}\'></script><!-- End Cloudflare Web Analytics -->\n</body>')


# ---- 30. 試合の終わりを分かりやすく：比べ合いは取った本数を●で表示／決着したら得点板に「決着」と勝者を出す ----
rep('<span class="hpbar"><i id="hpA" style="width:100%"></i></span><span class="hpn" id="hpnA">${r.max[0]} / ${r.max[0]}</span>',
    '${an.type===\'kurabe\'?`<span class="pips" id="pipA">${\'<i></i>\'.repeat(r.tick)}</span><span class="hpn" id="hpnA">0本</span>`:`<span class="hpbar"><i id="hpA" style="width:100%"></i></span><span class="hpn" id="hpnA">${r.max[0]} / ${r.max[0]}</span>`}')
rep('<span class="hpbar"><i id="hpB" style="width:100%"></i></span><span class="hpn" id="hpnB">${r.max[1]} / ${r.max[1]}</span>',
    '${an.type===\'kurabe\'?`<span class="pips" id="pipB">${\'<i></i>\'.repeat(r.tick)}</span><span class="hpn" id="hpnB">0本</span>`:`<span class="hpbar"><i id="hpB" style="width:100%"></i></span><span class="hpn" id="hpnB">${r.max[1]} / ${r.max[1]}</span>`}')
rep("  const setHP=idx=>{ const l=r.log[idx]; if(!l) return; $('#hpA').style.width=",
    """  const setHP=idx=>{ const l=r.log[idx]; if(!l) return;
    if(an.type==='kurabe'){ const w=[0,0]; for(let k=0;k<=idx;k++){ const x=r.log[k]; if(x&&x.side>=0&&!x.kai) w[x.side]++; }
      ['A','B'].forEach((s,j)=>{ const ps=$('#pip'+s).children; for(let k=0;k<ps.length;k++) ps[k].classList.toggle('on',k<w[j]); $('#hpn'+s).textContent=w[j]+'本'; }); $('#tk').textContent=l.t; return; }
    $('#hpA').style.width=""")
rep("${an.type==='kurabe'?'（バーは取られた本数）':''}", "${an.type==='kurabe'?'（●は取った本数）':''}")
rep("function showResult(){\n  if(!current||current.shown) return; current.shown=true;",
    """function showResult(){
  if(!current||current.shown) return; current.shown=true;
  { const sb=$('#sb'), ww=current.an.r.w; if(sb){ sb.classList.add('done'); const tk=$('#tk'); if(tk) tk.textContent=ww===null?'引分':'決着';
      const A=sb.querySelector('.sb.A'), B=sb.querySelector('.sb.B'); if(ww!==null){ (ww===current.ai?A:B).classList.add('won'); (ww===current.ai?B:A).classList.add('lost'); } } }""")
rep('.tick{font-family:var(--f-display);font-size:13px;color:var(--muted);text-align:center}',
    """.tick{font-family:var(--f-display);font-size:13px;color:var(--muted);text-align:center}
.pips{display:flex;gap:4px;height:12px;align-items:center}
.sb.B .pips{justify-content:flex-end}
.pips i{width:12px;height:12px;border-radius:50%;border:2px solid var(--line);box-sizing:border-box}
.sb.A .pips i.on{background:var(--a);border-color:var(--a)}
.sb.B .pips i.on{background:var(--b);border-color:var(--b)}
.scoreboard.done .tick{background:var(--hl);color:var(--hl-ink);border-radius:4px;padding:2px 8px;font-size:15px;animation:pop .35s ease-out}
.sb.won .nm::after{content:" 勝ち";color:var(--hl-ink);background:var(--hl);border-radius:3px;padding:0 4px;margin-left:4px;font-size:11px;vertical-align:1px}
.sb.B.won .nm::after{content:"";padding:0;margin:0}
.sb.B.won .nm::before{content:"勝ち ";color:var(--hl-ink);background:var(--hl);border-radius:3px;padding:0 4px;margin-right:4px;font-size:11px;vertical-align:1px}
.sb.lost{opacity:.45}
@keyframes pop{0%{transform:scale(.6)}70%{transform:scale(1.15)}100%{transform:scale(1)}}
@media (prefers-reduced-motion:reduce){.scoreboard.done .tick{animation:none}}""")


# ---- 31. 王座戦の一覧（最近の挑戦・最長防衛・歴代王者）から、その試合を再生できるように ----
rep("<details><summary>最近の挑戦</summary><ol>${d.recent.map(x=>`<li>${esc(x.display)} <span class=\"who\">",
    "<details><summary>最近の挑戦</summary><ol>${d.recent.map(x=>`<li><a class=\"rp\" href=\"?c=${x.id}\" data-c=\"${x.id}\">${esc(x.display)}${x.cdisplay?' 対 '+esc(x.cdisplay):''}</a> <span class=\"who\">")
rep("<details><summary>最長防衛ランキング</summary><ol>${d.best.map(x=>`<li><b>${esc(x.display)}</b>",
    "<details><summary>最長防衛ランキング</summary><ol>${d.best.map(x=>`<li>${x.cid?`<a class=\"rp\" href=\"?c=${x.cid}\" data-c=\"${x.cid}\"><b>${esc(x.display)}</b></a>`:`<b>${esc(x.display)}</b>`}")
rep("<details><summary>歴代王者</summary><ol reversed>${d.history.map(x=>`<li><b>${esc(x.display)}</b> 防衛${x.defenses}回 <span class=\"who\">（${esc(x.holder)}・${esc(dt(x.started_at))}〜${x.ended_by?'、'+esc(x.ended_by)+'に敗れる':'在位中'}）</span></li>`).join('')}",
    "<details><summary>歴代王者</summary><ol reversed>${d.history.map(x=>`<li>${x.cid?`<a class=\"rp\" href=\"?c=${x.cid}\" data-c=\"${x.cid}\"><b>${esc(x.display)}</b></a>`:`<b>${esc(x.display)}</b>`} 防衛${x.defenses}回 <span class=\"who\">（${esc(x.holder)}・${esc(dt(x.started_at))}〜${x.ended_by?'、'+(x.lostcid?`<a class=\"rp\" href=\"?c=${x.lostcid}\" data-c=\"${x.lostcid}\">${esc(x.ended_by)}に敗れる</a>`:esc(x.ended_by)+'に敗れる'):'在位中'}）</span></li>`).join('')}")
rep("  $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); }; }",
    "  $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); };\n  el.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); replayChallenge(+a.dataset.c); }); }\n// 記録された挑戦を、その場で再生する\nasync function replayChallenge(id){ try{ const x=await fetch(API+'/api/challenge/'+id).then(r=>r.json()); if(x.error) return;\n  const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return; MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); }catch(_){} }")
rep('#throne .r-win{color:var(--ok);font-weight:700}', '#throne .r-win{color:var(--ok);font-weight:700}\n#throne a.rp{color:inherit;text-decoration:underline;text-decoration-color:var(--muted);text-underline-offset:3px}')


# ---- 32. 王座戦の挑戦回数を「ブラウザごと」に数えるため、端末に乱数の番号を持たせて一緒に送る ----
rep("body:JSON.stringify({title:t,name,reign:THRONE&&THRONE.champ?THRONE.champ.id:0})",
    "body:JSON.stringify({title:t,name,reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId()})")
rep("let THRONE=null, CHOPT=new Set();", """let THRONE=null, CHOPT=new Set();
// ブラウザごとの番号（個人を表すものではない乱数。挑戦回数の上限を、同じ回線の他人と分けて数えるためだけに使う）
function clientId(){ try{ let c=localStorage.getItem('hk-cid'); if(!/^[a-z0-9]{16,40}$/.test(c||'')){ const a=new Uint8Array(12); crypto.getRandomValues(a); c=[...a].map(x=>x.toString(16).padStart(2,'0')).join(''); localStorage.setItem('hk-cid',c); } return c; }catch(_){ return ''; } }""")


# ---- 33. 試合の型（比べ合いなど）も左右の並び順に左右されないように：常にQIDの小さい側を左として計算し、表示側に合わせて反転する ----
rep("function analyze(ai,bi){", """function analyze(ai,bi){ if(lt(ai,bi)) return analyze0(ai,bi);
  const an=analyze0(bi,ai), r=an.r;   // 並びを入れ替えて計算した結果を、左右反転して返す（勝者・決め手は記事の番号なので、そのまま）
  return {...an, r:{...r, log:r.log.map(l=>({...l,side:l.side<0?-1:1-l.side,hp:l.hp?[l.hp[1],l.hp[0]]:l.hp})), hp:[r.hp[1],r.hp[0]], max:[r.max[1],r.max[0]]}}; }
function analyze0(ai,bi){""")


# 過去の記録を再生して、いまの計算と勝者が違うときは、そのことを書き添える（計算の修正前の記録）
rep('    <div class="reads"><span>記事を読む</span>', """    ${(()=>{ if(!M||!M.replay) return ''; const x=M.res; const recW=x.result==='win'||x.result==='late'?x.challenger.title:x.result==='lose'?x.champ.title:null; const calcW=w===null?null:F[w][1];
      return recW===calcW?'':`<div class="sub">※この挑戦は、判定の計算を直す前に記録されたものです。記録上は「${esc(recW?(recW===x.challenger.title?x.challenger.display:x.champ.display):'引き分け')}」の勝ちとして扱われていますが、いまの計算で再生すると結果が異なります。</div>`; })()}
    <div class="reads"><span>記事を読む</span>""")

# ---- 34. 過去の王座戦を再生したときは「記録」だと分かるようにし、ボタンはいまの王者への挑戦にする ----
rep("x.champ.defenses}度目の防衛`; }", "x.champ.defenses}度目の防衛`; if(M.replay) title='【記録】'+title; }")
rep("""<button type="button" class="btn big" id="thr">${M.res.result==='win'?'新王者に挑む':'別の記事で挑む'}</button>""",
    """${M.replay?`<div class="sub" style="flex-basis:100%">${esc(dt(M.res.at))}の試合の再生です。${THRONE&&THRONE.champ?'いまの王者は'+esc(THRONE.champ.display)+'。':''}</div>`:''}
      <button type="button" class="btn big" id="thr">${M.replay?'いまの王者に挑む':M.res.result==='win'?'新王者に挑む':'別の記事で挑む'}</button>""")

# ---- 35. みんなの対戦数：自由対戦の数をブラウザでまとめて数え、ときどきサーバーに送る。フッタに全体の数を出す ----
rep("rec.battles++; if(upset) rec.upsets++;", "rec.battles++; if(upset) rec.upsets++; if(!current.mode) addPlay();")
rep("const d=await fetch(API+'/api/throne').then(r=>r.json()); if(d&&d.champ){ keep?", "const d=await fetch(API+'/api/throne').then(r=>r.json()); setAll(d); if(d&&d.champ){ keep?")
rep("const d=await fetch(API+'/api/throne').then(r=>r.json()); if(!d||!d.champ)", "const d=await fetch(API+'/api/throne').then(r=>r.json()); setAll(d); if(!d||!d.champ)")
rep("let THRONE=null, CHOPT=new Set();", """let THRONE=null, CHOPT=new Set();
// みんなの対戦数。自由対戦は1戦ごとに送らず、この端末で数えておいて、数分おきとページを離れるときにまとめて送る
var ALL=null; const PEND_KEY='hk-plays';
function pend(){ try{ return Math.max(0,parseInt(localStorage.getItem(PEND_KEY)||'0',10)||0); }catch(_){ return 0; } }
function setPend(n){ try{ localStorage.setItem(PEND_KEY,String(Math.max(0,n))); }catch(_){} }
function addPlay(){ setPend(pend()+1); if(ALL){ ALL.plays++; renderRec(); } }
function setAll(d){ if(d&&d.count){ ALL={plays:d.count.plays+pend(),throne:d.count.throne}; renderRec(); } }
function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API) return; const body=JSON.stringify({n,client:clientId()}); let ok=false;
  try{ if(beacon&&navigator.sendBeacon) ok=navigator.sendBeacon(API+'/api/plays',new Blob([body],{type:'text/plain'}));
    else { fetch(API+'/api/plays',{method:'POST',headers:{'Content-Type':'text/plain'},body,keepalive:true}).catch(()=>{}); ok=true; } }catch(_){}
  if(ok) setPend(pend()-n); }
setInterval(()=>flushPlays(false),120000);
addEventListener('visibilitychange',()=>{ if(document.visibilityState==='hidden') flushPlays(true); });
addEventListener('pagehide',()=>flushPlays(true));""")
rep("function renderRec(){ $('#record').innerHTML=`<span><b>${rec.battles}</b>戦観戦</span>",
    "function renderRec(){ const A=(typeof ALL!=='undefined'&&ALL)?`<div class=\"all\">みんなで <b>${(ALL.plays+ALL.throne).toLocaleString()}</b>試合 <span>（うち王座戦 ${ALL.throne.toLocaleString()}）</span></div>`:'';\n  $('#record').innerHTML=A+`<div class=\"mine\"><span class=\"you\">あなた</span><span><b>${rec.battles}</b>戦観戦</span>")
rep("<span>勝ち抜き最高 <b>${rec.best}</b>連勝</span>`; }", "<span>勝ち抜き最高 <b>${rec.best}</b>連勝</span></div>`; }")
rep(".record{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;color:var(--muted)}",
    ".record{display:flex;flex-direction:column;gap:6px;font-size:13px;color:var(--muted)}\n.record .mine{display:flex;gap:18px;flex-wrap:wrap;align-items:baseline}\n.record .all{font-size:14px;color:var(--ink)}\n.record .all b{font-size:24px}\n.record .you{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:0 8px}")

# ---- 36. 共有文に「架空の試合」の断り書きを付ける（実在の国・団体・人物どうしの試合が、切り取られたり自動翻訳されたりしても誤解されないように） ----
rep("  const SHAREURL=battleURL();", """  share=fitPost(share)+'\\n'+DISC;
  const SHAREURL=battleURL();""")
rep("let THRONE=null, CHOPT=new Set();", """let THRONE=null, CHOPT=new Set();
const DISC='※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';
// Xの文字数（日本語などは2、英数字は1。URLは23として数える）に収まるよう、本文を切り詰める
const xlen=s=>[...s].reduce((n,c)=>n+(c.codePointAt(0)<0x1100?1:2),0);
function fitPost(s){ const room=280-24-xlen(DISC)-1; if(xlen(s)<=room) return s; let o=''; for(const c of s){ if(xlen(o+c)>room-2) break; o+=c; } return o+'…'; }""")

# ---- 37. 「試合の型」は特別な型（比べ合い・瞬殺・泥仕合・因縁の対決）のときだけ出す ----
rep("""<div class="mtype">試合の型：<b>${esc(an.tlabel||'')}</b>${an.type==='kurabe'?'（●は取った本数）':''}</div>""",
    """${an.type&&an.type!=='normal'?`<div class="mtype">試合の型：<b>${esc(an.tlabel||'')}</b>${an.type==='kurabe'?'（●は取った本数）':''}</div>`:''}""")

# ---- 38. 王座戦で挑んだあと、試合の始まりまで確実にスクロールする（iPhone対策） ----
#  ・キーボードを先に閉じる ・王座戦欄の描き直しを試合の前に済ませる ・キーボードが閉じてからスクロール
#  ・スクロールが途中で止まったら位置を直す（自分で触ったときは直さない）
#  ・王座戦欄を描き直して高さが変わったら、そのぶん見ている位置を戻す（Safariは自動でやってくれない）
rep("""  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}; startBattle([a,b]); } }catch(_){}
  await loadThrone(msg); }""", """  try{ const ae=document.activeElement; if(ae&&ae.blur) ae.blur(); }catch(_){}
  await loadThrone(msg);
  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}; await kbClosed(); startBattle([a,b]); } }catch(_){} }
// スマホのキーボードが閉じきるのを待つ（最大0.7秒）
function kbClosed(){ const vv=window.visualViewport; if(!TOUCH||!vv) return Promise.resolve();
  return new Promise(res=>{ const t0=Date.now(); const ck=()=>{ if(vv.height>innerHeight-80||Date.now()-t0>700) res(); else setTimeout(ck,60); }; ck(); }); }
// なめらかなスクロールが途中で止まったときに、位置を直す
function settleTo(el){ let touched=false; const mark=()=>{ touched=true; }; ['touchstart','wheel','keydown'].forEach(e=>addEventListener(e,mark,{once:true,passive:true}));
  setTimeout(()=>{ ['touchstart','wheel','keydown'].forEach(e=>removeEventListener(e,mark)); if(touched||!el.isConnected||el.hidden) return;
    const want=parseFloat(getComputedStyle(el).scrollMarginTop)||0; if(Math.abs(el.getBoundingClientRect().top-want)>40) el.scrollIntoView({block:'start'}); },1000); }""")
rep("  ring.scrollIntoView({behavior:'smooth',block:'start'});", "  ring.scrollIntoView({behavior:'smooth',block:'start'}); settleTo(ring);")
rep("async function loadThrone(msg,keep){", """{ const base=renderThrone; renderThrone=function(d,msg){ const el=$('#throne'), ring=$('#ring');
    const below=ring&&!ring.hidden&&(el.compareDocumentPosition(ring)&Node.DOCUMENT_POSITION_FOLLOWING); const r0=below?ring.getBoundingClientRect().top:null;
    base(d,msg);
    if(r0!==null&&r0<innerHeight&&r0>-ring.offsetHeight){ const dy=ring.getBoundingClientRect().top-r0; if(Math.abs(dy)>1) scrollBy(0,dy); } }; }
async function loadThrone(msg,keep){""")

# ---- 39. 決め手・惜しかった・自滅・因縁は「外すと勝者が変わる」ものだけにする（勝ち方だけが変わるものは数えない。勝者に「自滅」が付く誤りの修正） ----
rep("const byWho=i=>dec.filter(d=>d.who===i&&d.who!==d.alt);", "const decW=dec.filter(d=>d.alt!==w);   // 外すと勝者が変わるものだけ\n  const byWho=i=>decW.filter(d=>d.who===i&&d.who!==d.alt);")
rep("const k=dec.filter(d=>d.who===i&&d.who===d.alt);", "const k=decW.filter(d=>d.who===i&&d.who===d.alt);")
rep("if(dec.some(d=>d.who===-1)) lines.push(", "if(decW.some(d=>d.who===-1)) lines.push(")
rep("const key=dec.find(d=>d.who===w);", "const key=decW.find(d=>d.who===w);")

# ---- 40. 仲間図鑑：記事の「召喚」のつながり（所属先・生みの親・名前の由来・シリーズ・戦争の両陣営）を逆にたどった「一門」を見せ、そこから選んで戦わせる ----
rep("""  <details class="mvs"${WIDE()?' open':''}>""", """  <div class="fams" data-fi="${i}"></div>
  <details class="mvs"${WIDE()?' open':''}>""")
rep("const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));",
    "famFill(el); const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));")
rep("EXCL=new Set(ex); setCount();", "EXCL=new Set(ex); setCount(); famToday();")
rep('<div class="record card" style="padding:10px 14px" id="record"></div>', '<section id="zukan" class="card" hidden></section>\n  <div class="record card" style="padding:10px 14px" id="record"></div>\n  <dialog id="famdlg" aria-label="仲間図鑑"></dialog>')
rep("let THRONE=null, CHOPT=new Set();", """let THRONE=null, CHOPT=new Set();
/* ---------- 仲間図鑑 ---------- */
const FAMK={p:n=>n+'の一門',c:n=>n+'が生んだもの',o:n=>n+'から名前をもらったもの',s:n=>/シリーズ$/.test(n)?n:n+'シリーズ',w:n=>n+'が戦った戦い'};
const FKIND={'親分召喚':'p','生みの親召喚':'c','本家召喚':'o','シリーズ召喚':'s','両陣営召喚':'w'};
let FAMNB=512, FEAT=[]; const FAMB={};
function famShard(key){ const k=fnv(key)%FAMNB; if(!FAMB[k]) FAMB[k]=fetch('data/fam/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw 0; return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(()=>{ delete FAMB[k]; return {}; }); return FAMB[k]; }
async function famGet(key){ return (await famShard(key))[key]||null; }
function famKeys(i){ const out=[]; for(const m of F[i][7]||[]){ if(m[0]==='SUMMON'&&FKIND[m[1]]&&Array.isArray(m[7])) for(const t of m[7]) if(t[2]) out.push(FKIND[m[1]]+t[2]); } return [...new Set(out)]; }
const famChip=(g,big)=>`<button type="button" class="famchip${big?' big':''}" data-fam="${g.k}${esc(g.q)}">${esc(FAMK[g.k](g.n))}<b>${g.c}</b></button>`;
async function famFill(el){ const box=el.querySelector('.fams'); if(!box) return; const i=+box.dataset.fi; const keys=famKeys(i); if(!keys.length) return;
  const gs=(await Promise.all(keys.map(famGet))).filter(g=>g&&g.c>=2); if(!gs.length||!box.isConnected) return;
  box.innerHTML='<span class="fl">仲間</span>'+gs.map(g=>famChip(g)).join('');
  box.querySelectorAll('[data-fam]').forEach(b=>b.onclick=()=>openFam(b.dataset.fam,F[i][1])); }
const jpv=v=>v>=1e8?(Math.round(v/1e7)/10)+'億':v>=1e4?(Math.round(v/1e3)/10)+'万':v.toLocaleString('ja-JP');
async function openFam(key,cur){ const g=await famGet(key); const dlg=$('#famdlg'); if(!g||!dlg) return;
  dlg.innerHTML=`<div class="fhead"><div><div class="fk">仲間図鑑</div><h3>${esc(FAMK[g.k](g.n))}</h3>${g.d?`<div class="fd">${esc(g.n)}：${esc(g.d)}</div>`:''}<div class="fc">${g.c}記事${g.c>g.m.length?`（よく読まれている${g.m.length}件を表示）`:'（よく読まれている順）'}</div>
  <div class="fsh"><a class="btn small" id="famtw" target="_blank" rel="noopener" href="https://x.com/intent/tweet?text=${encodeURIComponent(famText(g))}&url=${encodeURIComponent(famURL(key))}">Xに投稿</a>${navigator.share?'<button type="button" class="btn small" id="famshare">共有</button>':'<button type="button" class="btn small" id="famcopy">URLをコピー</button>'}</div></div><button type="button" class="btn small" id="famx" autofocus>閉じる</button></div>
  <ol class="flist">${g.m.map(m=>`<li${m[0]===cur?' class="cur"':''}><div class="fn"><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(m[0])}" target="_blank" rel="noopener">${esc(m[1])}</a>${m[2]?`<span class="fpv">年${jpv(m[2])}回</span>`:''}</div><div class="fb">${m[0]===champTitle()?'<span class="fch">王者（自由対戦には出せません）</span>':`<button type="button" class="btn small fa" data-t="${esc(m[0])}" data-n="${esc(m[1])}" data-s="0" aria-pressed="false">青へ</button><button type="button" class="btn small fbb" data-t="${esc(m[0])}" data-n="${esc(m[1])}" data-s="1" aria-pressed="false">赤へ</button>`}</div></li>`).join('')}</ol>
  <div class="fnote">Wikipedia（Wikidata）に書かれたつながりから見つけた仲間です。すべてを網羅しているわけではありません。</div>
  <div class="ffoot"><div class="fpair"><span class="pa"></span><span class="pv">vs</span><span class="pb"></span></div><div class="fgo"><button type="button" class="btn" id="famset">選んで閉じる</button><button type="button" class="btn big" id="famgo">この2つで対戦</button></div></div>`;
  // 選んでいる途中の組み合わせ（はじめは、いま自由対戦に入っている2記事）
  FP=[0,1].map(s=>sel[s]!==null&&sel[s]>=0&&!isChamp(sel[s])?{t:F[sel[s]][1],n:F[sel[s]][0]}:null);
  $('#famx').onclick=()=>dlg.close();
  if($('#famshare')) $('#famshare').onclick=()=>{ navigator.share({title:'百科拳典 仲間図鑑',text:famText(g),url:famURL(key)}).catch(()=>{}); };
  if($('#famcopy')) $('#famcopy').onclick=async e=>{ try{ await navigator.clipboard.writeText(famURL(key)); e.target.textContent='コピーしました'; }catch(_){ e.target.textContent=famURL(key); } };
  dlg.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{ const s=+b.dataset.s, x={t:b.dataset.t,n:b.dataset.n};
    if(FP[1-s]&&FP[1-s].t===x.t) FP[1-s]=FP[s];   // 反対側に入っている記事なら、入れ替える
    FP[s]=x; famMark(); });
  $('#famset').onclick=()=>famApply(false); $('#famgo').onclick=()=>famApply(true);
  famMark(); if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }
let FP=[null,null];
const famURL=key=>location.origin+'/?fam='+encodeURIComponent(key);
function famText(g){ const top=g.m.slice(0,3).map(m=>m[1]); return `【百科拳典 仲間図鑑】${FAMK[g.k](g.n)}は${g.c}記事。${top.join('、')}${g.c>top.length?'…':''}\nWikipediaのつながりから見つけた仲間たち`; }
function famMark(){ const dlg=$('#famdlg'); if(!dlg) return;
  dlg.querySelectorAll('.flist li').forEach(li=>{ const b=li.querySelectorAll('[data-t]'); const t=b[0]?b[0].dataset.t:null;
    const a=!!(t&&FP[0]&&FP[0].t===t), r=!!(t&&FP[1]&&FP[1].t===t); li.classList.toggle('sa',a); li.classList.toggle('sb',r);
    b.forEach(x=>{ const on=+x.dataset.s===0?a:r; x.classList.toggle('on',on); x.setAttribute('aria-pressed',on); x.textContent=(+x.dataset.s===0?'青':'赤')+(on?'に決定':'へ'); }); });
  dlg.querySelector('.ffoot .pa').textContent='青：'+(FP[0]?FP[0].n:'未選択'); dlg.querySelector('.ffoot .pb').textContent='赤：'+(FP[1]?FP[1].n:'未選択');
  $('#famgo').disabled=!(FP[0]&&FP[1]); }
async function famApply(go){ const dlg=$('#famdlg');
  for(const s of [0,1]) if(FP[s]){ const i=await loadTitle(FP[s].t); if(i>=0) sel[s]=i; }
  if(dlg.open) dlg.close(); renderPick(0); renderPick(1); updateFight(); await fixChamp();
  if(go&&sel[0]!==null&&sel[1]!==null) startBattle(); else $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }
async function famToday(){ try{ const d=await fetch('data/fam/featured.json?v='+VER).then(r=>r.json()); FAMNB=d.nb||512; FEAT=d.featured||[]; }catch(_){ return; }
  const z=$('#zukan'); if(z&&FEAT.length){ const day=Math.floor((Date.now()+9*3600e3)/86400e3); const pickF=n=>FEAT[(n%FEAT.length+FEAT.length)%FEAT.length];
    let k=hash('fam'+day); const draw=()=>{ const f=pickF(k); z.querySelector('.today').innerHTML=famChip({k:f[0][0],q:f[0].slice(1),n:f[1],c:f[2]},true); z.querySelector('[data-fam]').onclick=()=>openFam(f[0]); };
    z.innerHTML=`<div class="sechead"><h2>仲間図鑑</h2><span>Wikipediaのつながりから、埋もれた仲間を探す。記事カードの「仲間」からも開けます</span></div><div class="trow"><span class="tl">今日の一門</span><span class="today"></span><button type="button" class="btn small" id="famrnd">ほかの一門</button></div>`;
    z.hidden=false; draw(); $('#famrnd').onclick=()=>{ k=Math.floor(Math.random()*1e9); draw(); }; }
  const dlg=$('#famdlg'); if(dlg) dlg.addEventListener('click',e=>{ if(e.target===dlg) dlg.close(); });
  const q=new URLSearchParams(location.search).get('fam'); if(q&&/^[pcosw]Q\\d+$/.test(q)) openFam(q); }""")
rep(".mtype{", """.fams{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.fams .fl{font-size:11px;color:var(--muted);margin-right:2px}
.famchip{font:inherit;font-size:12px;line-height:1.4;padding:3px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer;text-align:left}
.famchip:hover{border-color:var(--ink)}
.famchip b{margin-left:6px;font-family:var(--f-display);font-weight:400;color:var(--muted)}
.famchip.big{font-size:15px;font-weight:700;padding:6px 14px;border-color:var(--ink)}
#zukan{padding:16px;display:flex;flex-direction:column;gap:12px}
#zukan .trow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
#zukan .tl{font-size:12px;color:var(--muted)}
#famdlg{border:none;border-radius:14px;padding:0;width:min(600px,94vw);max-height:84vh;overflow:auto;background:var(--paper);color:var(--ink);box-shadow:0 20px 60px rgba(0,0,0,.35)}
#famdlg::backdrop{background:rgba(10,14,24,.5)}
@media (max-width:640px){#famdlg{width:100vw;max-width:100vw;margin:auto 0 0;border-radius:16px 16px 0 0;max-height:88vh}}
.fhead{position:sticky;top:0;z-index:1;background:var(--paper);display:flex;justify-content:space-between;align-items:flex-start;gap:10px;padding:14px 16px 10px;border-bottom:1px solid var(--line)}
.fhead h3{margin:2px 0 4px;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}
.fk{font-size:11px;letter-spacing:.12em;color:var(--muted)} .fd,.fc{font-size:12px;color:var(--muted)}
.flist{list-style:none;margin:0;padding:4px 16px 8px}
.flist li{display:grid;grid-template-columns:1fr auto;gap:2px 10px;padding:10px 0;border-bottom:1px solid var(--line);align-items:center}
.flist li.cur{background:color-mix(in srgb,var(--hl) 25%,transparent);margin:0 -16px;padding:10px 16px}
.fn{font-weight:700;overflow-wrap:anywhere} .fn a{color:inherit;text-decoration-color:var(--line);text-underline-offset:3px}
.fpv{font-size:11px;color:var(--muted);margin-left:8px;font-weight:400;white-space:nowrap}
.fb{grid-column:2;display:flex;gap:6px}
.fb .fa{border-color:var(--a);color:var(--a)} .fb .fbb{border-color:var(--b);color:var(--b)}
.fnote{font-size:11px;color:var(--muted);padding:4px 16px 18px}
.fsh{display:flex;gap:6px;margin-top:8px}
.flist li.sa{box-shadow:inset 4px 0 0 var(--a);background:var(--a-soft);margin:0 -16px;padding:10px 16px}
.flist li.sb{box-shadow:inset 4px 0 0 var(--b);background:var(--b-soft);margin:0 -16px;padding:10px 16px}
.fb .fa.on{background:var(--a);color:#fff} .fb .fbb.on{background:var(--b);color:#fff}
.fch{font-size:11px;color:var(--muted)}
.ffoot{position:sticky;bottom:0;background:var(--paper);border-top:1px solid var(--line);padding:10px 16px calc(12px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:8px;box-shadow:0 -6px 16px rgba(0,0,0,.08)}
.fpair{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px;font-weight:700;font-size:14px}
.fpair .pa{color:var(--a)} .fpair .pb{color:var(--b)} .fpair .pv{font-family:var(--f-display);font-weight:400;color:var(--muted);font-size:12px}
.fgo{display:flex;gap:8px;justify-content:flex-end}
.mtype{""")

# ---- 41. ランダム（初期表示・ランダムボタン・別の組み合わせ）に、性的な内容の記事を出さない（自分で名前を入れれば選べる） ----
rep("""    const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)&&!isChamp(i)) return i; }""",
    """    if(NORAND.has(t)) continue;
    const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)&&!isChamp(i)&&!NORAND.has(F[i][1])) return i; }""")
rep("async function rnd(ex){", "let NORAND=new Set();   // ランダムに出さない記事（tools/norand.py で作る）\nasync function rnd(ex){")
rep("EXCL=new Set(ex); setCount(); famToday();", "EXCL=new Set(ex); setCount(); famToday();\n  try{ NORAND=new Set(await fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[])); }catch(_){}")

# ---- 42. 王座戦欄の更新を控えめにする（無料枠を守る）：2分ごと。欄が画面に見えていない・10分以上操作がない・タブが裏にあるときは確認しない ----
rep("""setInterval(refreshThrone,30000); document.addEventListener('visibilitychange',()=>{ if(!document.hidden) refreshThrone(); });""",
"""let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true;
function thTick(force){ if(document.hidden||(!TH_SEEN&&!force)||Date.now()-TH_ACT>600000) return; if(!force&&Date.now()-TH_LAST<120000) return; TH_LAST=Date.now(); refreshThrone(); }
['pointerdown','keydown','scroll','touchstart'].forEach(e=>addEventListener(e,()=>{ const idle=Date.now()-TH_ACT>600000; TH_ACT=Date.now(); if(idle) thTick(true); },{passive:true}));
try{ new IntersectionObserver(es=>{ TH_SEEN=es.some(e=>e.isIntersecting); if(TH_SEEN) thTick(); }).observe($('#throne')); }catch(_){}
setInterval(()=>thTick(),15000);
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) thTick(); });""")

# ---- 43. 表示を速くする：フォントの読み込みで画面を止めない・記事データをまとめて同時に読む・試合の再生を先に始める ----
rep("""<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=Zen+Old+Mincho:wght@600&display=swap">""",
    """<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=Zen+Old+Mincho:wght@600&display=swap" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Dela+Gothic+One&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=Zen+Old+Mincho:wght@600&display=swap"></noscript>""")
rep("""  try{ NORAND=new Set(await fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[])); }catch(_){}
  if(await openShared()) return; sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);""",
"""  const nrP=fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).then(a=>{ NORAND=new Set(a); }).catch(()=>{});
  if(await openShared()) return;
  const [x,y]=await Promise.all([rnd([]),rnd([])]); await nrP;   // 2記事を同時に読む。ランダムに出さない記事に当たっていたら引き直す
  sel[0]=NORAND.has(F[x][1])?await rnd([y]):x; sel[1]=(y===sel[0]||NORAND.has(F[y][1]))?await rnd([sel[0]]):y;""")
rep("""  if(q.get('c')&&API){ try{ await loadThrone(); const x=await fetch(API+'/api/challenge/'+encodeURIComponent(q.get('c'))).then(r=>r.json()); if(x.error) return false;
      const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return false;
      sel[0]=await rnd([a,b]); sel[1]=await rnd([a,b,sel[0]]); renderPick(0); renderPick(1); updateFight();
      MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); return true; }catch(_){ return false; } }""",
"""  if(q.get('c')&&API){ try{ const [,x]=await Promise.all([loadThrone(), fetch(API+'/api/challenge/'+encodeURIComponent(q.get('c'))).then(r=>r.json())]); if(x.error) return false;
      const [a,b]=await Promise.all([loadTitle(x.challenger.title), loadTitle(x.champ.title)]); if(a<0||b<0) return false;
      MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]);   // 再生を先に始めて、自由対戦の欄はあとから埋める
      const [c,d]=await Promise.all([rnd([a,b]),rnd([a,b])]); sel[0]=c; sel[1]=d===c?await rnd([a,b,c]):d; renderPick(0); renderPick(1); updateFight(); return true; }catch(_){ return false; } }""")
rep("""  await loadThrone();
  const ids=[await loadTitle(ta).catch(()=>-1), await loadTitle(tb).catch(()=>-1)]; const why=[];""",
"""  const [,ia,ib]=await Promise.all([loadThrone(), loadTitle(ta).catch(()=>-1), loadTitle(tb).catch(()=>-1)]);
  const ids=[ia,ib]; const why=[];""")

# ---- 44. 同じ組み合わせの王座戦は一度きり：断られたときは、その試合の再生リンクを添える ----
rep("  if(d.error){ m.className='msg err'; m.textContent=d.error; return; }",
    "  if(d.error){ m.className='msg err'; m.textContent=d.error;\n    if(d.known&&d.known.id){ const a=document.createElement('a'); a.href='?c='+d.known.id; a.textContent=' その試合を見る'; a.className='rp'; a.onclick=e=>{ e.preventDefault(); replayChallenge(d.known.id); }; m.appendChild(a); }\n    return; }")

# ---- 45. 「自滅」に、使わなかったら何が起きたかを1行で添える（代わりに出した技と、勝ち方） ----
rep("const c=simC(ai,bi,{disable:{[i]:m}}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:i,move:m,alt:c.w}); }",
    "const c=simC(ai,bi,{disable:{[i]:m}}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:i,move:m,alt:c.w,ak:c.kind,at:c.tick,rep:repMove(r,c,i===ai?0:1,m)}); }")
rep("function analyze0(ai,bi){", """// 技を1つ外してやり直した試合で、その技の代わりに最初に出した技（[技名, 種類]）
function repMove(r,c,sd,m){ let k=0; while(k<r.log.length&&k<c.log.length&&r.log[k].s===c.log[k].s) k++;
  for(let j=k;j<c.log.length;j++){ const e=c.log[j]; if(e.side===sd&&e.mv&&e.mv[1]!==m) return [e.mv[1],e.mv[0]]; } return null; }
function analyze0(ai,bi){""")
rep("for(const i of [ai,bi]){ const k=decW.filter(d=>d.who===i&&d.who===d.alt); if(k.length) lines.push(`<b>自滅</b>：${esc(F[i][0])}の${mv(k)}（使わなければ勝っていた）`); }",
    """for(const i of [ai,bi]){ const k=decW.filter(d=>d.who===i&&d.who===d.alt); if(!k.length) continue;
    const d=k[0], op=F[i===ai?bi:ai][0];
    if(k.length===1&&d.rep){ const eff=d.rep[1]==='BIND'?`で${esc(op)}の動きを鈍らせ`:d.rep[1]==='HASTE'?'で次の行動を早め':'を出し';
      const how=d.ak==='KO'?`${d.at}カウントでKO勝ちしていた`:d.ak==='判定'?'判定で勝っていた':'勝っていた';
      lines.push(`<b>自滅</b>：${esc(F[i][0])}の【${esc(d.move)}】。使わなければ代わりに【${esc(d.rep[0])}】${eff}、${how}`); }
    else lines.push(`<b>自滅</b>：${esc(F[i][0])}の${mv(k)}（使わなければ勝っていた）`); }""")

# ---- 46. サーバーで勝敗を決めるときは、表示用の計算（技を外したやり直し・番狂わせの判定）を省く（勝敗には使っていない） ----
rep("function analyze(ai,bi){ if(lt(ai,bi)) return analyze0(ai,bi);\n  const an=analyze0(bi,ai), r=an.r;",
    "function analyze(ai,bi,lite){ if(lt(ai,bi)) return analyze0(ai,bi,lite);\n  const an=analyze0(bi,ai,lite), r=an.r;")
rep("function analyze0(ai,bi){\n  const r=simC(ai,bi); const base=simC(ai,bi,{noMoves:true,noRiv:true});\n  const dec=[];",
    "function analyze0(ai,bi,lite){   // lite：勝敗だけ分かればよいとき（サーバー）。決め手・番狂わせの計算をしない\n  const r=simC(ai,bi); const base=lite?{w:null}:simC(ai,bi,{noMoves:true,noRiv:true});\n  const dec=[]; if(!lite){")
rep("if(r.riv){ const c=simC(ai,bi,{noRiv:true}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:-1,move:'因縁',alt:c.w}); }\n  return stage(ai,bi,{r,upset:r.w!==null&&base.w!==r.w,baseW:base.w,dec});",
    "if(r.riv){ const c=simC(ai,bi,{noRiv:true}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:-1,move:'因縁',alt:c.w}); } }\n  return stage(ai,bi,{r,upset:!lite&&r.w!==null&&base.w!==r.w,baseW:base.w,dec});")

# ---- 47. 実況の言い回しを増やす（勝敗・ダメージは変えない。同じ試合なら同じ文になる） ----
# 技の文（mv[6]）を配列でも持てるようにし、試合ごと・行動ごとに選ぶ
rep("const tp=mv[6]||null;", "const tp=Array.isArray(mv[6])?pickT(mv[6],k+'|'+mv[1]):(mv[6]||null);")
rep("const line=d.line.replace('{R}',ratioTxt(r)).replace('{C}',countTxt(r));",
    "const line=[].concat(d.line).map(L=>L.replace('{R}',ratioTxt(r)).replace('{C}',countTxt(r)));")
rep("const line=tpl.replace(/\\{F\\}/g,shown.join('・')).replace(/\\{n\\}/g,fmt(n));",
    "const line=[].concat(tpl).map(t=>t.replace(/\\{F\\}/g,shown.join('・')).replace(/\\{n\\}/g,fmt(n)));")
DL = {
 "line:'{A}の【{N}】！ {B}の{R}の文字数を誇る記事の重みでのしかかる。'":
  ["{A}の【{N}】！ {B}の{R}の本文を一冊に綴じて、その角で殴る。","{A}の【{N}】！ 「続きを読む」が終わらない。{B}の{R}の文字数で押しつぶす。","{A}の【{N}】！ {B}の{R}の加筆の積み重ねを、そのまま重みにして叩きつける。"],
 "line:'{A}の【{N}】！ {B}の{R}の被リンクで張り巡らせた網で縛る。{B}の動きが鈍った。'":
  ["{A}の【{N}】！ {B}の{R}の記事から名前を呼ばれる人脈で、{B}を取り囲む。{B}の動きが鈍った。","{A}の【{N}】！ 「リンク元」を開けば{B}の{R}。その顔の広さで{B}を縛る。{B}の動きが鈍った。"],
 "line:'{A}の【{N}】！ {B}の{R}読まれている人気で押し寄せ、{H}連撃。'":
  ["{A}の【{N}】！ {B}の{R}の閲覧数。読者の視線が束になって、{H}連撃。","{A}の【{N}】！ 「{B}より{R}読まれています」——アクセス数を背負って{H}連撃。","{A}の【{N}】。{B}の{R}の読者が一斉にページを開き、{H}連撃。"],
 "line:'{A}の【{N}】！ {B}の{R}のカテゴリに顔を出している顔の広さで殴る。'":
  ["{A}の【{N}】！ {B}の{R}のカテゴリに名を連ねる顔の広さで、正面から殴る。","{A}の【{N}】！ 「どの分類にも顔が利く」——{B}の{R}のカテゴリを背負って殴る。","{A}の【{N}】！ {B}の{R}のカテゴリから知り合いを総動員する勢いで殴る。"],
 "line:'{A}の【{N}】。{B}の{R}のリンクで道案内して迷わせ、そこを殴る。'":
  ["{A}の【{N}】。{B}の{R}のリンクで作った迷路に{B}を誘い込み、行動が遅れたところを殴る。","{A}の【{N}】。「詳しくはこちら」「関連項目も参照」——{B}の{R}のリンクで寄り道させ、そこを殴る。","{A}の【{N}】。{B}の{R}のリンクを次々に踏ませて記事の外へ連れ出し、戻ってきたところを殴る。"],
 "line:'{A}の【{N}】！ {B}の{R}の高さから見下ろし、そのまま踏みつける。'":
  ["{A}の【{N}】！ {B}の{R}の高さ。見上げる{B}の首が痛くなったところを踏みつける。","{A}の【{N}】！ {B}の{R}の高さから、文字どおり上から目線で殴る。"],
 "line:'{A}の【{N}】！ {B}の{R}の人数で押し寄せ、{H}連撃。'":
  ["{A}の【{N}】！ {B}の{R}の人口が一斉に動き出し、{H}連撃。","{A}の【{N}】！ 住民を数えれば{B}の{R}。その全員で{H}連撃。"],
}
for a, extra in DL.items():
    orig = a[len("line:"):]
    rep(a, "line:[" + orig + "," + ",".join("'" + x + "'" for x in extra) + "]")

# 記事データ系の技
rep("cntT(m.ch,[3000,10000,30000,60000,100000]),0,'{A}の【{N}】！ 約'+jn(m.ch)+'文字の記事本文を丸ごと{B}に叩きつける。','meta']",
    "cntT(m.ch,[3000,10000,30000,60000,100000]),0,['{A}の【{N}】！ 約'+jn(m.ch)+'文字の記事本文を丸ごと{B}に叩きつける。','{A}の【{N}】！ 約'+jn(m.ch)+'文字の本文を、冒頭から脚注まで一気に{B}へぶつける。','{A}の【{N}】！ 約'+jn(m.ch)+'文字。{B}が読み終わる前に殴り終わっている。'],'meta']")
rep("0,pickT(['{A}の【{N}】！ '+m.lh+'本'+(m.lhp?'以上':'')+'の被リンクで{B}を縛り上げる。{B}の動きが鈍った。','{A}の【{N}】！ 自分を指す'+m.lh+'本'+(m.lhp?'以上':'')+'のリンクを投げ縄にして{B}を捕まえる。{B}の動きが鈍った。'],String(i)),'meta']",
    "0,['{A}の【{N}】！ '+m.lh+'本'+(m.lhp?'以上':'')+'の被リンクで{B}を縛り上げる。{B}の動きが鈍った。','{A}の【{N}】！ 自分を指す'+m.lh+'本'+(m.lhp?'以上':'')+'のリンクを投げ縄にして{B}を捕まえる。{B}の動きが鈍った。','{A}の【{N}】！ '+m.lh+'本'+(m.lhp?'以上':'')+'のリンク元から一斉に糸が伸び、{B}に絡みつく。{B}の動きが鈍った。'],'meta']")
rep("0,'{A}の【{N}】！ 年間'+jn(m.pv)+'回読まれた視線が{B}に突き刺さり、{H}連撃。','meta']",
    "0,['{A}の【{N}】！ 年間'+jn(m.pv)+'回読まれた視線が{B}に突き刺さり、{H}連撃。','{A}の【{N}】！ 1年で'+jn(m.pv)+'回開かれたページから、読者の視線が{B}へ。{H}連撃。','{A}の【{N}】！ 年間'+jn(m.pv)+'回の閲覧。その視線がすべて{B}に向き、{H}連撃。'],'meta']")
rep("0,g0.cc?'{A}の【{N}】！ 「'+g0.cc[0]+'」「'+g0.cc[1]+'」など'+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。':'{A}の【{N}】！ '+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。','wp']",
    "0,g0.cc?['{A}の【{N}】！ 「'+g0.cc[0]+'」「'+g0.cc[1]+'」など'+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。','{A}の【{N}】！ 「'+g0.cc[0]+'」にも「'+g0.cc[1]+'」にも属する顔の広さで、'+ca+'方向から{B}を囲む。{B}の動きが鈍った。']:['{A}の【{N}】！ '+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。','{A}の【{N}】！ '+ca+'個のカテゴリが四方から{B}を囲む。{B}の動きが鈍った。'],'wp']")
rep("0,g0.h?'{A}の【{N}】！ 「'+g0.h.join('」「')+'」……記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。':'{A}の【{N}】！ 記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。','wp']",
    "0,g0.h?['{A}の【{N}】！ 「'+g0.h.join('」「')+'」……記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。','{A}の【{N}】！ 目次を開くと「'+g0.h.join('」「')+'」……見出し'+se+'個が順番に飛んでくる。{H}連撃。']:['{A}の【{N}】！ 記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。','{A}の【{N}】！ 目次に並ぶ見出し'+se+'個が順番に飛んでくる。{H}連撃。'],'wp']")
rep("0,'{A}の【{N}】。記事から伸びる'+ln+(lc?'本以上':'本')+'のリンクで{B}を迷子にさせ、そこを殴る。','wp']",
    "0,['{A}の【{N}】。記事から伸びる'+ln+(lc?'本以上':'本')+'のリンクで{B}を迷子にさせ、そこを殴る。','{A}の【{N}】。'+ln+(lc?'本以上':'本')+'のリンクを次々に踏ませて{B}を寄り道させ、行動が遅れたところを殴る。'],'wp']")

# 汎用技
rep("0,pickT(['{A}の【{N}】！ その正体は「'+g.c+'」。意表を突かれた{B}に一撃。','{A}の【{N}】。「実は、'+g.c+'なんです」——{B}が戸惑った隙に殴る。'],String(i)),'gen']",
    "0,['{A}の【{N}】！ その正体は「'+g.c+'」。意表を突かれた{B}に一撃。','{A}の【{N}】。「実は、'+g.c+'なんです」——{B}が戸惑った隙に殴る。','{A}の【{N}】！ Wikidataが告げる。{A}は「'+g.c+'」である、と。返す言葉のない{B}に一撃。','{A}の【{N}】。名札に「'+g.c+'」と書いてある。それを見せつけながら{B}を殴る。'],'gen']")
rep("0,'{A}の【{N}】！ '+al+(g.r[0]>g.r.length-1?'など':'')+g.r[0]+'個の別名に分身して、{H}連撃。','gen']",
    "0,['{A}の【{N}】！ '+al+(g.r[0]>g.r.length-1?'など':'')+g.r[0]+'個の別名に分身して、{H}連撃。','{A}の【{N}】！ '+al+(g.r[0]>g.r.length-1?'など':'')+'——転送ページ'+g.r[0]+'個ぶんの{A}が現れ、{H}連撃。','{A}の【{N}】！ どの名前で検索しても{A}にたどり着く。'+al+(g.r[0]>g.r.length-1?'など':'')+g.r[0]+'個の別名で{H}連撃。'],'gen']")
rep("0,'{A}の【{N}】。記事から張られた外部リンク'+g.x+'本を飛び石にして{B}の背後へ回り込み、一撃。勢いで次の行動が早まる。','gen']",
    "0,['{A}の【{N}】。記事から張られた外部リンク'+g.x+'本を飛び石にして{B}の背後へ回り込み、一撃。勢いで次の行動が早まる。','{A}の【{N}】。外部リンク'+g.x+'本を次々にたどって会場の外を一周し、{B}の背後から一撃。勢いで次の行動が早まる。','{A}の【{N}】。外部リンク'+g.x+'本を踏み台に跳び上がり、{B}の頭上から一撃。勢いで次の行動が早まる。','{A}の【{N}】。記事の外へ出ていく'+g.x+'本のリンクを渡り歩き、思わぬ方向から{B}に一撃。勢いで次の行動が早まる。'],'gen']")
rep("2.5,0,'{A}の【{N}】！ '+g.job+'としての本領を発揮して{B}に挑む。','gen']",
    "2.5,0,['{A}の【{N}】！ '+g.job+'としての本領を発揮して{B}に挑む。','{A}の【{N}】！ 職業欄には「'+g.job+'」。その肩書きのまま{B}を殴る。','{A}の【{N}】！ '+g.job+'として磨いた腕を、なぜか{B}を殴ることに使う。'],'gen']")
rep("3,0,'{A}の【{N}】！ {B}の記事に貼られた「出典が不足している」の札を指さした。{B}の動きが止まった。']",
    "3,0,['{A}の【{N}】！ {B}の記事に貼られた「出典が不足している」の札を指さした。{B}の動きが止まった。','{A}の【{N}】！ 「その話、出典はありますか」。{B}の記事に貼られた札を読み上げる。{B}の動きが止まった。','{A}の【{N}】！ {B}の記事に掲げられた「出典が不足している」の札。{B}は言い返せず、動きが止まった。']]")
rep("2,0,'{A}の【{N}】。{B}の記事がまだ書きかけだと指摘する。加筆に気を取られた{B}を殴る。']",
    "2,0,['{A}の【{N}】。{B}の記事がまだ書きかけだと指摘する。加筆に気を取られた{B}を殴る。','{A}の【{N}】。「{B}さん、記事がまだ書きかけですよ」。加筆に気を取られた{B}を殴る。','{A}の【{N}】。{B}の記事の「書きかけ」の札を指でつつく。{B}が加筆に走ったところを殴る。']]")
rep("0,'{A}は【{N}】。'+ym(ga.ct)+'からWikipediaにいる古株として、'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構え。ついでに小突く。']",
    "0,['{A}は【{N}】。'+ym(ga.ct)+'からWikipediaにいる古株として、'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構え。ついでに小突く。','{A}は【{N}】。'+ym(ga.ct)+'の初版から書き継がれてきた記事として、'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構え。ついでに小突く。','{A}は【{N}】。「私がWikipediaに来たのは'+ym(ga.ct)+'です」。'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構えで、ついでに小突く。']]")

# 名前で殴る・年功序列（その場で文を作る技）
rep("line='{A}の【{N}】！ '+(ma<=2?'たった':'')+ma+'音の名前を全力で叩きつける'+(r>=1?'。':'が、'+mb+'音の{B}には効きが薄い。'); }",
    "line=pickT(['{A}の【{N}】！ '+(ma<=2?'たった':'')+ma+'音の名前を全力で叩きつける','{A}の【{N}】！ 名前を一音ずつ区切って、'+(ma<=2?'たった':'')+ma+'音ぶん叩きつける','{A}の【{N}】！ 自分の名前を'+(ma<=2?'たった':'')+ma+'音、大声で名乗りながら殴る'],k+'|nm')+(r>=1?'。':'が、'+mb+'音の{B}には効きが薄い。'); }")
rep("line='{A}は【{N}】を主張した（{F}）。しかし{B}は年齢不詳。先輩風は空を切った。'; }",
    "line=pickT(['{A}は【{N}】を主張した（{F}）。しかし{B}は年齢不詳。先輩風は空を切った。','{A}は【{N}】を主張した（{F}）。しかし{B}の記事には年が書かれていない。先輩風は空を切った。'],k+'|sn'); }")
rep("line='{A}の【{N}】。{F}の{A}が、'+ys(y.year)+'の{B}に先輩風を吹かせて小突く。'+fmt(y.year-x.year)+'年の差で攻撃力が上がった。'; }",
    "line=pickT(['{A}の【{N}】。{F}の{A}が、'+ys(y.year)+'の{B}に先輩風を吹かせて小突く。'+fmt(y.year-x.year)+'年の差で攻撃力が上がった。','{A}の【{N}】。{F}の{A}が、'+fmt(y.year-x.year)+'年後輩の{B}に「昔はね」と語りかけながら小突く。攻撃力が上がった。','{A}の【{N}】。「'+ys(y.year)+'？ まだ若いですね」——{F}の{A}が先輩の顔で小突く。'+fmt(y.year-x.year)+'年の差で攻撃力が上がった。'],k+'|sn'); }")
rep("line='{A}は【{N}】を主張した（{F}）。しかし{B}のほうが'+fmt(x.year-y.year)+'年先輩だった。何も起きない。'; } }",
    "line=pickT(['{A}は【{N}】を主張した（{F}）。しかし{B}のほうが'+fmt(x.year-y.year)+'年先輩だった。何も起きない。','{A}は【{N}】を主張した（{F}）。ところが{B}は'+fmt(x.year-y.year)+'年も先輩だった。何も起きない。'],k+'|sn'); } }")

# MAP の技
rep("'{A}の【{N}】！ {F}など記録上{n}個の肩書きを次々に名乗り、{H}連撃。']",
    "['{A}の【{N}】！ {F}など記録上{n}個の肩書きを次々に名乗り、{H}連撃。','{A}の【{N}】！ 名刺を{n}枚。{F}などの肩書きを一枚ずつ差し出しながら、{H}連撃。']]")
rep("'{A}の【{N}】！ {F}の作法で{B}を殴る。']",
    "['{A}の【{N}】！ {F}の作法で{B}を殴る。','{A}の【{N}】！ ジャンルは{F}。その流儀のまま{B}に殴りかかる。']]")

# 解説の一言を増やす（既存の行の末尾に足すだけ。喋るかどうかの判定は変えない）
MX = [
 ("'外部サイトを経由して回り込む。セキュリティ的には推奨されません' ]]", ["外部リンクは、本来は出典や公式サイトを示すためのものです","リンク先のサイトにとっては、知らないうちに試合会場になっています","飛び石が一つでもリンク切れなら、いまごろ池の中です"]),
 ("'古株の構え。初版の頃の苦労がにじみます' ]]", ["記事の作成日で守りを固める。編集履歴は、こういう時に読み返されます","古い記事には、古い記事なりの重みがあります","初版を書いた人も、まさか盾にされるとは思わなかったでしょう"]),
 ("'別名の数だけ自分がいる。少し怖いですね' ]]", ["転送ページも、数が集まれば軍勢になります","どの名前で呼んでも本人。相手からすれば、悪夢です"]),
 ("'本業で勝負する。ここが職場かどうかは、議論の余地があります' ]]", ["本職の技です。職務経歴書に書けるかは分かりません","職業欄が、ここでは武器になります"]),
 ("'節の見出しが飛んでくる。本文は置いてきたようです' ]]", ["見出しだけ読んで分かった気になる。ネットではよくあることです","章立てが整っていると、殴る順番にも迷いがありません"]),
 ("'カテゴリで囲む。整理整頓が攻撃になる瞬間です' ]]", ["カテゴリの数は、その記事がどれだけ多くの棚に並んでいるかを示します","分類されると、逃げ場がなくなります"]),
 ("'分類されただけで殴られる。理不尽ですが、事実です' ]]", ["自己紹介が、そのまま攻撃になっています","Wikidataの分類に、反論の余地はありません"]),
 ("'反論するにも、まず出典が要ります' ]]", ["この札が貼られた記事は、実はかなり多いんです","札を外すには、出典を足すしかありません"]),
 ("'書きかけでも、戦わなければならない時があります' ]]", ["書きかけの記事は、伸びしろの塊でもあります","加筆を待っている記事は、日本語版だけでも膨大な数です"]),
 ("'生まれた年で殴る。本人の努力とは一切関係ありません' ]]", ["年上というだけで強い。理屈ではありません"]),
 ("'リンクの先にも記事があります。全員、巻き込まれています' ]]", ["リンクの数は、記事どうしのつながりの数でもあります","青い文字の一つ一つが、縄の一本になっています"]),
 ("'文字数は、積み重なると鈍器になります' ]]", ["この文字数を書いたのは、名もなき編集者の皆さんです","長い記事ほど、殴られたときに痛い。当然です"]),
 ("'閲覧数の多さは、時に物理的な質量を持ちます' ]]", ["読者の数だけ拳がある。そう考えると、恐ろしい技です","今日この試合を見ている人も、閲覧数に数えられるのでしょうか"]),
 ("'比べられた側には、反論の機会が与えられていません' ]]", ["数字は嘘をつきません。ただ、容赦もしません","比べ方を選んだ時点で、勝負はついていたのかもしれません"]),
 ("'全部読んだ人は、この会場にはいないでしょう' ]]", ["作品が多いということは、それだけ語られてきたということです"]),
 ("'これは効いた。記事が一段落削られたような衝撃です','大きい。いまの一撃で、要約欄が書き換わったかもしれません','重い一撃です。脚注まで響いています','いまのは痛い。版の差分で見ても、かなりの削除量です','効いています。カテゴリがいくつか外れたかもしれません' ]]", ["いまの一撃は、ノートページで議論になるレベルです","効いた。差し戻しが必要かもしれません"]),
]
rep("'音の数で殴る。言語学者が見たら泣くでしょう' ]; }]", "'音の数で殴る。言語学者が見たら泣くでしょう','長い名前は、名乗るだけで一仕事です','名付けた人も、まさか殴るのに使われるとは' ]; }]")
for a, extra in MX:
    rep(a, a[:-len(" ]]")] + "," + ",".join("'" + x + "'" for x in extra) + " ]]")

# ---- 48. あなたの代表戦：誕生日・生まれた年・出身地。入れたい項目だけで「あなたの代表」を探し、きょう生まれの代表と戦わせる ----
#   誕生日が同じ人：日本語版Wikipediaの日付の記事（「6月18日」など）の「誕生日」の節。直近30日の閲覧数順
#   同い年：data/bd/years.json.gz（tools/build_bd.py で収録データから作る）。1年間の閲覧数順
#   同郷：日本語版Wikipediaの「Category:◯◯出身の人物」。直近30日の閲覧数順
#   入力はこの端末の中だけで使う。覚えておくかどうかも選べる。共有文に何を書くかも選べる
rep('  <section id="zukan" class="card" hidden></section>\n',
    '  <section id="zukan" class="card" hidden></section>\n  <section id="mine" class="card"><div class="sechead"><h2>あなたの代表戦</h2><span>誕生日・生まれた年・出身地。入れたい項目だけで、あなたの代表を探して戦わせる</span></div><div class="trow"><button type="button" class="btn" id="mineopen">自分の代表を探す</button></div></section>\n')
rep("#zukan{padding:16px;display:flex;flex-direction:column;gap:12px}",
    "#zukan,#mine{padding:16px;display:flex;flex-direction:column;gap:12px}\n#mine .trow{display:flex;gap:8px}\n"
    "#famdlg [hidden]{display:none!important}\n"
    ".mform{display:grid;grid-template-columns:auto 1fr;gap:10px 12px;align-items:center;padding:14px 16px}\n"
    ".mform label{font-size:13px;color:var(--muted);white-space:nowrap}\n"
    ".mform .mrow{display:flex;gap:6px;align-items:center;flex-wrap:wrap}\n"
    ".mform input,.mform select{box-sizing:border-box;font:inherit;font-size:16px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--paper);color:var(--ink);min-width:0}\n"
    ".mform input[type=text]{width:100%}.mform input[type=number]{width:7em}\n"
    ".mform .mtip{grid-column:1/-1;font-size:13px;color:var(--muted)}\n"
    ".mform .mkeep{grid-column:1/-1;font-size:12px;color:var(--muted);display:flex;gap:6px;align-items:center}\n"
    ".mform .mkeep input{width:auto}\n"
    ".mform .mgo{grid-column:1/-1;display:flex;gap:8px;align-items:center;margin-top:4px}\n"
    ".mform .mgo .btn.big{flex:1}\n"
    ".mst{font-size:12px;color:var(--muted);padding:0 16px}\n"
    ".msum{display:flex;gap:8px;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid var(--line);font-size:13px;color:var(--muted)}\n"
    ".msum span{overflow-wrap:anywhere}\n"
    ".mcard{margin:14px 16px;padding:14px;border:1px solid var(--line);border-radius:12px;display:flex;flex-direction:column;gap:12px}\n"
    ".mcard .mpick{display:flex;flex-wrap:wrap;gap:6px}\n"
    ".mcard .mpick button{font:inherit;font-size:12px;border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:4px 10px;cursor:pointer}\n"
    ".mcard .mpick button[aria-pressed=true]{border-color:var(--a);background:var(--a);color:#fff}\n"
    ".mduel{display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:start}\n"
    ".mduel>div{display:flex;flex-direction:column;gap:2px;min-width:0}.mduel>div:last-child{text-align:right;align-items:flex-end}\n"
    ".mduel small{font-size:11px;color:var(--muted)}.mduel b{font-size:18px;overflow-wrap:anywhere;line-height:1.3}\n"
    ".mduel .ma b{color:var(--a)}.mduel .mb b{color:var(--b)}.mduel .mvx{font-size:12px;color:var(--muted);padding-top:18px}\n"
    ".mlink{font:inherit;font-size:12px;background:none;border:none;padding:2px 0;color:var(--muted);text-decoration:underline;text-underline-offset:3px;cursor:pointer}\n"
    ".mact{display:flex;gap:8px;align-items:center}.mact .btn.big{flex:1}\n"
    ".mshare{border-top:1px dashed var(--line);padding-top:12px;display:flex;flex-direction:column;gap:8px}\n"
    ".mshare .mpv{font-size:12px;white-space:pre-wrap;border:1px solid var(--line);border-radius:8px;padding:8px 10px;overflow-wrap:anywhere;color:var(--muted)}\n"
    ".mshare label{font-size:13px;display:flex;gap:6px;align-items:center}\n"
    ".mwarn{font-size:11px;color:var(--muted)}\n"
    ".mmore{margin:0 16px 8px}.mmore summary{font-size:13px;color:var(--muted);cursor:pointer;padding:8px 0}\n"
    ".mmore .flist{padding:0}\n"
    ".flist li.mh{display:block;border:none;padding:14px 0 2px;font-size:12px;color:var(--muted);font-weight:700}\n"
    ".mwho{display:block;font-size:11px;color:var(--muted);font-weight:400;margin-top:1px}\n"
    ".flist li.mon .fn{color:var(--a)}\n"
    ".mmiss{font-size:12px;color:var(--muted);font-weight:400}\n#famx{white-space:nowrap;flex-shrink:0}")
rep("async function famToday(){", r"""/* ---------- あなたの代表戦（入力はこの端末の中だけで使う） ---------- */
const MINE_K='hk_mine';
const mineLoad=()=>{ try{ return JSON.parse(localStorage.getItem(MINE_K)||'null'); }catch(_){ return null; } };
const mineSave=o=>{ try{ if(o) localStorage.setItem(MINE_K,JSON.stringify(o)); else localStorage.removeItem(MINE_K); }catch(_){} };
function todayJ(){ const d=new Date(Date.now()+9*3600e3); return {m:d.getUTCMonth()+1,d:d.getUTCDate()}; }
async function mineFind(v){ v=String(v||'').trim(); if(!v) return null; if(await inData(v)) return v;
  try{ const c=await suggest(v,null); return c[0]||null; }catch(_){ return null; } }
// 誕生日・出身地・同い年は、百科拳典に置いた索引（tools/build_bd.py で作る）から探す。外には問い合わせない
const gzj=u=>fetch(u).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); });
const BDF={}; const bdFile=p=>BDF[p]||(BDF[p]=gzj('data/bd/'+p+'.json.gz?v='+VER).catch(e=>{ delete BDF[p]; throw e; }));
let BDM=null; const bdMeta=()=>BDM||(BDM=fetch('data/bd/meta.json?v='+VER).then(r=>{ if(!r.ok) throw new Error(r.status); return r.json(); }).catch(e=>{ BDM=null; throw e; }));
const births=(m,d)=>bdFile('d/'+m).then(o=>(o[m+'/'+d]||[]).map(a=>({t:a[0],n:a[1],y:a[2]})));
async function placeKey(v){ const M=await bdMeta(); const get=async k=>{ const o=await bdFile('p/'+(fnv(k)%M.nbp)); return o[k]?k:null; };
  if(/[都道府県市区町村]$/.test(v)&&await get(v)) return v;   // 「岡山市」「岡山県」のように書いてあれば、そのまま
  const C=[]; for(const k of [v+'県',v+'都',v+'府',v,v+'市',v+'区',v+'町',v+'村']){ if(await get(k)) C.push(k); }   // 「岡山」→ 広いほう（岡山県）を先に。狭いほう（岡山市）は案内だけ
  if(C.length){ PALT[v]=C.slice(1).filter(k=>k===v+'市'); return C[0]; }
  const t=await mineFind(v); return t?get(t):null; }   // 一覧にない書き方のときだけ、Wikipediaの検索で正式な記事名を探す
const PALT={};
const natives=k=>bdMeta().then(M=>bdFile('p/'+(fnv(k)%M.nbp))).then(o=>(o[k]||[]).map(a=>({t:a[0],n:a[1],y:a[2]})));
const years=()=>bdFile('years');
const sameDay=(y,m,d)=>bdFile('ymd/'+y).then(o=>(o[m+'/'+d]||[]).map(a=>({t:a[0],n:a[1],y}))).catch(e=>{ if(/404/.test(e.message)) return []; throw e; });
const bdTop=(list,n,skip)=>list.filter(x=>!(skip&&skip(x))).slice(0,n);
const ysJ=y=>y<0?'紀元前'+(-y)+'年':y+'年';
// 代表の「根拠」と、共有したときに推測されうること
const MB={ymd:{lab:'生年月日が同じ',why:v=>v.y+'年'+v.m+'月'+v.d+'日生まれ',warn:'あなたの生年月日'},bd:{lab:'誕生日が同じ',why:v=>v.m+'月'+v.d+'日生まれ',warn:'あなたの誕生日'},yr:{lab:'同い年',why:v=>v.y+'年生まれ',warn:'あなたの年齢'},pl:{lab:'同郷',why:v=>v.pt+'出身',warn:'あなたの出身地'}};
function openMine(){ const dlg=$('#famdlg'); if(!dlg) return; const sv=mineLoad(); const o=sv||{}; const td=todayJ();
  const opt=(n,cur)=>Array.from({length:n},(_,k)=>`<option value="${k+1}"${+cur===k+1?' selected':''}>${k+1}</option>`).join('');
  dlg.setAttribute('aria-label','あなたの代表戦');
  dlg.innerHTML=`<div class="fhead"><div><h3>あなたの代表戦</h3></div><button type="button" class="btn small" id="famx" autofocus>閉じる</button></div>
  <form class="mform" id="mform">
    <div class="mtip">あなたにゆかりのある記事を、代表として戦わせます。入れたい項目だけで大丈夫です。</div>
    <label>誕生日</label><div class="mrow"><select id="mm" aria-label="誕生日の月"><option value="">－</option>${opt(12,o.m)}</select>月<select id="md" aria-label="誕生日の日"><option value="">－</option>${opt(31,o.d)}</select>日</div>
    <label for="my">生まれた年</label><div class="mrow"><input id="my" type="number" inputmode="numeric" min="1900" max="${new Date().getFullYear()}" placeholder="例：1990" value="${esc(o.y||'')}">年</div>
    <label for="mp">出身地</label><input id="mp" type="text" placeholder="例：札幌市" value="${esc(o.p||'')}" autocomplete="off">
    <label class="mkeep"><input type="checkbox" id="mkeep"${sv?' checked':''}>この端末に入力を覚えておく</label>
    <div class="mgo"><button type="submit" class="btn big" id="mfind">代表を探す</button><button type="button" class="btn small" id="mclr">入力を消す</button></div>
  </form>
  <div class="mst" id="mst"></div>
  <div id="mres" hidden></div>
  <div class="fnote">入力は記事を探すためだけに使い、サーバーには送りません。誕生日・生まれた年・出身地は、百科拳典に置いた一覧（Wikidataの生年月日・出生地と、1年間の閲覧数から作成）からこの端末の中で探します。</div>`;
  $('#famx').onclick=()=>dlg.close();
  const notCh=x=>x.t===champTitle();   // いまの王者は自由対戦に出せない（開いたあとに王座の情報が届くこともあるので、毎回たしかめる）
  let seq=0, ST=null;
  function cur(){ return {m:$('#mm').value,d:$('#md').value,y:$('#my').value.trim(),p:$('#mp').value.trim(),f:''}; }
  function keep(){ const v=cur(); mineSave($('#mkeep').checked&&(v.m||v.d||v.y||v.p||v.f)?v:null); }
  const bsub=x=>typeof x.y==='number'?ysJ(x.y)+'生まれ':'';
  function shareText(){ const r=ST.reps[ST.pick], why=$('#mwhy')&&$('#mwhy').checked;
    return fitPost(`【百科拳典】私の代表は${r.x.n}${why?'（'+MB[r.k].why(ST.v)+'）':''}。きょう${td.m}月${td.d}日生まれの${ST.opp.n}と対決！ あなたの代表は？`)+'\n'+DISC; }
  function draw(){ const {reps,pick,v,groups}=ST; const box=$('#mres');
    if(!reps.length){ box.innerHTML=''; return; }
    const r=reps[pick], opp=ST.opp; const sumL=[v.m&&v.d?v.m+'月'+v.d+'日':'',v.y?v.y+'年':'',v.p,v.f].filter(Boolean).join('・');
    box.innerHTML=`<div class="msum"><span>${esc(sumL)}</span><button type="button" class="btn small" id="medit">条件を変える</button></div>
    <div class="mcard">
      ${reps.length>1?`<div class="mpick" role="group" aria-label="代表を選ぶ">${reps.map((x,k)=>`<button type="button" data-k="${k}" aria-pressed="${k===pick}">${esc(MB[x.k].lab)}</button>`).join('')}</div>`:''}
      <div class="mduel"><div class="ma"><small>あなたの代表・${esc(MB[r.k].lab)}</small><b>${esc(r.x.n)}</b><small>${esc(bsub(r.x))}</small></div><span class="mvx">vs</span>
        <div class="mb"><small>きょう${td.m}月${td.d}日生まれ</small>${opp?`<b>${esc(opp.n)}</b><small>${esc(bsub(opp))}</small>${ST.opps.length>1?'<button type="button" class="mlink" id="mopp">相手を変える</button>':''}`:'<small>読み込めませんでした</small>'}</div></div>
      <div class="mact"><button type="button" class="btn big" id="mrepgo"${opp?'':' disabled'}>この対戦を見る</button><button type="button" class="btn small" id="mshr" aria-expanded="false"${opp?'':' disabled'}>共有</button></div>
      <div class="mshare" id="mshp" hidden>
        <label><input type="checkbox" id="mwhy">選ばれた理由（${esc(MB[r.k].why(v))}）も書く</label>
        <div class="mpv" id="mpv"></div>
        ${MB[r.k].warn?`<div class="mwarn">理由を書かなくても、代表の名前から${MB[r.k].warn}が推測されることがあります。</div>`:''}
        <div><a class="btn small" id="mtw" target="_blank" rel="noopener">Xで投稿</a></div></div>
    </div>
    <details class="mmore"><summary>ほかの候補から代表を選ぶ</summary><ol class="flist">${groups.map((g,gi)=>`<li class="mh">${esc(g.h)}</li>`+g.L.map((x,i)=>`<li${x.t===(reps.find(q=>q.k===g.k)||{x:{}}).x.t?' class="mon"':''}><div class="fn">${esc(x.n)}${bsub(x)?`<span class="mwho">${esc(bsub(x))}</span>`:''}</div><div class="fb"><button type="button" class="btn small" data-g="${gi}" data-i="${i}">代表にする</button></div></li>`).join('')).join('')}</ol></details>`;
    box.hidden=false; $('#mform').hidden=true;
    $('#medit').onclick=()=>{ box.hidden=true; $('#mform').hidden=false; $('#mst').textContent=''; dlg.scrollTop=0; };
    box.querySelectorAll('.mpick button').forEach(b=>b.onclick=()=>{ ST.pick=+b.dataset.k; draw(); });
    if($('#mopp')) $('#mopp').onclick=()=>{ ST.oi=(ST.oi+1)%ST.opps.length; ST.opp=ST.opps[ST.oi]; draw(); };
    box.querySelectorAll('[data-g]').forEach(b=>b.onclick=()=>{ const g=groups[+b.dataset.g]; const x=g.L[+b.dataset.i]; const k=reps.findIndex(q=>q.k===g.k);
      if(k>=0){ reps[k]={k:g.k,x}; ST.pick=k; } draw(); dlg.scrollTo({top:0,behavior:'smooth'}); });
    const upd=()=>{ const t=shareText(); $('#mpv').textContent=t+'\n'+location.origin+'/?me=1'; $('#mtw').href='https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(location.origin+'/?me=1'); };
    $('#mshr').onclick=()=>{ const p=$('#mshp'); p.hidden=!p.hidden; $('#mshr').setAttribute('aria-expanded',!p.hidden); if(!p.hidden) upd(); };
    $('#mwhy').onchange=upd;
    $('#mrepgo').onclick=()=>{ if(!opp) return; const c=[r.x,opp].find(x=>notCh(x));   // 開いている間に王座が替わっていたら、探し直して知らせる
      if(c){ run().then(()=>{ const m=$('#mst'); m.textContent='「'+c.n+'」はいま王者になったので、自由対戦に出せません。王座戦で挑めます'; }); return; }
      FP=[{t:r.x.t,n:r.x.n},{t:opp.t,n:opp.n}]; famApply(true); }; }
  async function run(){ const my=++seq; const v=cur(); keep();
    if(!(v.m&&v.d)&&!v.y&&!v.p&&!v.f){ $('#mst').textContent='どれか1つ入れてください'; return; }
    $('#mst').textContent='探しています…';
    const errs=[]; const safe=(p,lab)=>p.catch(()=>{ errs.push(lab); return null; });
    const yi=/^\d{4}$/.test(v.y)?+v.y:null;
    const both=!!(v.m&&v.d&&yi);   // 誕生日と生まれた年の両方があるときは、両方が同じ人（生年月日が同じ人）を探す
    const chT=champTitle(), CH={};   // いまの王者が、本来なら一覧に出るはずだったか（出るはずだったら、外したことを知らせる）
    const top=(L,n,key)=>{ if(chT&&L.slice(0,n+1).some(x=>x.t===chT)) CH[key]=1; return bdTop(L,n,notCh); };
    const [ymdl,bdl,todl,yrd,plt,fvt]=await Promise.all([
      both?safe(sameDay(yi,+v.m,+v.d).then(L=>top(L,10,'ymd')),'生年月日'):null,
      v.m&&v.d?safe(births(+v.m,+v.d).then(L=>top(L,10,'bd')),'誕生日'):null,
      safe(births(td.m,td.d).then(L=>top(L,6,'td')),'きょう'),
      yi?safe(years().then(Y=>Y[yi]||{p:[],o:[]}),'生まれた年'):null,
      v.p?safe(placeKey(v.p),'出身地'):null,
      null ]);
    let pll=null; if(plt) pll=await safe(natives(plt).then(L=>top(L,10,'pl')),'出身地');
    const fvg=[];
    if(my!==seq) return;
    if(yrd&&chT){ if(yrd.p.slice(0,11).some(a=>a[0]===chT)) CH.yr=yi+'年生まれ'; else if(yrd.o.slice(0,7).some(a=>a[0]===chT)) CH.yr=yi+'年にできたもの'; }
    const yp=yrd?yrd.p.map(a=>({t:a[0],n:a[1],y:yi})).filter(x=>!notCh(x)).slice(0,10):[], yo=yrd?yrd.o.map(a=>({t:a[0],n:a[1]})).filter(x=>!notCh(x)).slice(0,6):[];
    const reps=[], groups=[...fvg];
    const and=both&&ymdl&&ymdl.length;
    if(and){ reps.push({k:'ymd',x:ymdl[0]}); groups.push({k:'ymd',h:`生年月日が同じ人（${yi}年${v.m}月${v.d}日生まれ）`,L:ymdl}); }
    else if(bdl&&bdl.length){ reps.push({k:'bd',x:bdl[0]}); groups.push({k:'bd',h:`誕生日が同じ人（${v.m}月${v.d}日生まれ）`,L:bdl}); }
    if(!and&&(yp.length||yo.length)){ reps.push({k:'yr',x:yp[0]||yo[0]}); groups.push({k:'yr',h:`同い年（${yi}年生まれ・${yi}年にできたもの）`,L:[...yp,...yo]}); }
    if(pll&&pll.length){ reps.push({k:'pl',x:pll[0]}); groups.push({k:'pl',h:`同郷の人（${plt}出身）`,L:pll}); }
    const used=new Set(reps.map(r=>r.x.t)); const opps=(todl||[]).filter(x=>!used.has(x.t));
    v.pt=plt||v.p; ST={reps,pick:0,opps,oi:0,opp:opps[0]||null,v,groups};
    const miss=[]; if(v.p&&!(pll&&pll.length)) miss.push('出身地「'+v.p+'」');  if(yi&&!(yp.length||yo.length)) miss.push(yi+'年'); const note=[both&&!and&&!errs.length?yi+'年'+v.m+'月'+v.d+'日生まれの人は見つからなかったので、誕生日と生まれた年で別々に探しました':'',
      (()=>{ const L=[and&&CH.ymd?yi+'年'+v.m+'月'+v.d+'日生まれ':'',!and&&CH.bd&&bdl?v.m+'月'+v.d+'日生まれ':'',!and&&CH.yr?CH.yr:'',CH.pl&&pll?plt+'出身':'',CH.td?'きょう'+td.m+'月'+td.d+'日生まれ':''].filter(Boolean);
        return L.length?'いまの王者「'+((THRONE&&THRONE.champ&&THRONE.champ.display)||chT)+'」（'+L.join('・')+'）は自由対戦に出せないので外しました。王座戦で挑めます':''; })(),
      plt&&plt!==v.p?'出身地は「'+plt+'」で探しました'+((PALT[v.p]||[]).length?'（'+PALT[v.p].map(x=>'「'+x+'」').join('や')+'で探すときは、そのとおり入力してください）':''):''].filter(Boolean).join('。');
    $('#mst').textContent=errs.length?errs.join('・')+'は読み込めませんでした。少し待って、もう一度試してください':!reps.length?'代表が見つかりませんでした'+(miss.length?'（'+miss.join('、')+'）':''):[miss.length?miss.join('、')+'は見つかりませんでした':'',note].filter(Boolean).join('。');
    draw(); dlg.scrollTop=0; }
  $('#mform').onsubmit=e=>{ e.preventDefault(); run(); };
  $('#mkeep').onchange=keep;
  $('#mclr').onclick=()=>{ mineSave(null); $('#mkeep').checked=false; ['mm','md','my','mp'].forEach(k=>$('#'+k).value=''); $('#mst').textContent=''; };
  if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; if(sv) run(); }
function mineInit(){ const b=$('#mineopen'); if(b) b.onclick=openMine; if(new URLSearchParams(location.search).has('me')) openMine();
  const dlg=$('#famdlg'); if(dlg) dlg.addEventListener('close',()=>dlg.setAttribute('aria-label','仲間図鑑')); }
async function famToday(){""")
rep("setCount(); famToday();", "setCount(); famToday(); mineInit();")

# ---- 49. 今日の一戦：日本時間の日付ごとに、全員に同じ対戦（人気の記事 vs 埋もれた記事）を出す。観戦の前に勝敗を予想できる ----
#   組み合わせは日付から決まる（サーバーには何も記録しない）。予想と的中はこの端末にだけ覚える
rep('  <section id="setup" class="card"', '  <section id="today" class="card" hidden></section>\n\n  <section id="setup" class="card"')
rep("#zukan,#mine{padding:16px;display:flex;flex-direction:column;gap:12px}",
    "#zukan,#mine,#today{padding:16px;display:flex;flex-direction:column;gap:12px}\n"
    "#today .tdvs{display:grid;grid-template-columns:1fr auto 1fr;gap:8px;align-items:center}\n"
    "#today .tdvs>div{display:flex;flex-direction:column;gap:2px;min-width:0}#today .tdvs>div:last-child{text-align:right;align-items:flex-end}\n"
    "#today .tdvs small{font-size:11px;color:var(--muted)}#today .tdvs b{font-size:20px;line-height:1.3;overflow-wrap:anywhere}\n"
    "#today .tdvs .tA b{color:var(--a)}#today .tdvs .tB b{color:var(--b)}#today .tdvs .tvx{font-family:var(--f-display);font-size:18px;color:var(--muted)}\n"
    "#today .tdq{font-size:13px;color:var(--muted);text-align:center}\n"
    "#today .tdbtn{display:grid;grid-template-columns:1fr 1fr;gap:8px}\n"
    "#today .tdbtn .pa{border-color:var(--a);color:var(--a)}#today .tdbtn .pb{border-color:var(--b);color:var(--b)}\n"
    "#today .tdrow{display:flex;gap:8px;align-items:center;justify-content:center;flex-wrap:wrap;font-size:14px}\n"
    "#today .tdres{font-size:15px;text-align:center;line-height:1.6}#today .tdres b.hit{color:var(--a)}\n"
    "#today .mlink{font:inherit;font-size:12px;background:none;border:none;padding:2px 0;color:var(--muted);text-decoration:underline;text-underline-offset:3px;cursor:pointer}\n"
    "#today .tdttl{display:inline-block;margin-top:4px;padding:2px 10px;border-radius:999px;background:var(--hl);font-size:13px;font-weight:700}\n"
    "#today .tdtmr{font-size:13px;text-align:center;padding:8px 10px;border:1px dashed var(--line);border-radius:10px}\n"
    "#today .tdcal summary{font-size:13px;color:var(--muted);cursor:pointer}\n"
    "#today .hoshi{position:relative;margin-top:8px;border:3px double var(--ink);padding:12px 10px 10px;font-family:'Hiragino Mincho ProN','Yu Mincho','Noto Serif JP',serif;background:var(--paper)}\n"
    "#today .hh{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid var(--ink);padding-bottom:6px;margin-bottom:8px}\n"
    "#today .ht{font-size:12px;line-height:1.4}#today .ht b{font-size:22px;letter-spacing:.15em}\n"
    "#today .hr{font-size:11px;text-align:right;display:flex;flex-direction:column}#today .hr b{font-size:24px;letter-spacing:.1em}\n"
    "#today .hg{display:grid;grid-template-columns:repeat(10,1fr);gap:0;border-top:1px solid var(--ink);border-left:1px solid var(--ink)}\n"
    "#today .hd{border-right:1px solid var(--ink);border-bottom:1px solid var(--ink);display:flex;flex-direction:column;align-items:center;padding:2px 0 4px;min-width:0}\n"
    "#today .hd.now{background:color-mix(in srgb,var(--hl) 45%,transparent)}\n"
    "#today .hd .dn{font-size:9px;color:var(--muted);line-height:1.3;white-space:nowrap}\n"
    "#today .hd .mk{font-size:20px;line-height:1.1;height:1.1em}#today .mk.y{font-size:13px;color:var(--muted)}#today .mk.kk{color:var(--muted)}\n"
    "#today .hf{display:flex;gap:12px;align-items:baseline;justify-content:center;margin-top:10px}#today .hf b{font-size:24px;letter-spacing:.1em}#today .hf span{font-size:13px;color:var(--muted)}\n"
    "#today .hk{font-size:10px;color:var(--muted);text-align:center;margin-top:6px;line-height:1.6}\n"
    "#today .seal{position:absolute;right:10px;bottom:34px;color:#c0392b;border:3px solid #c0392b;border-radius:50%;width:70px;height:70px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:15px;line-height:1.15;font-weight:700;transform:rotate(-14deg);opacity:.85;background:color-mix(in srgb,var(--paper) 70%,transparent)}\n"
    ".tdnote{margin:0 0 10px;padding:8px 12px;border-radius:10px;background:color-mix(in srgb,var(--hl) 25%,transparent);font-size:14px;text-align:center}")
rep("current={ai,bi,an,mode:MODE}; MODE=null;", "current={ai,bi,an,mode:MODE,today:TODAYF}; MODE=null; TODAYF=null;")
rep("(current.mode?$('#throne'):$('#setup')).after(ring);", "(current.mode?$('#throne'):current.today?$('#today'):$('#setup')).after(ring);")
rep("if(!current||current.shown) return; current.shown=true;", "if(!current||current.shown) return; current.shown=true; if(current.today) setTimeout(()=>todayDone(current),0);")
rep("async function famToday(){", r"""/* ---------- 今日の一戦 ---------- */
var TODAYF=null, TD=null;
const TD_K='hk_today';
const tdLoad=()=>{ try{ return JSON.parse(localStorage.getItem(TD_K)||'{}')||{}; }catch(_){ return {}; } };
const tdSave=o=>{ try{ const ks=Object.keys(o).sort(); while(ks.length>60) delete o[ks.shift()]; localStorage.setItem(TD_K,JSON.stringify(o)); }catch(_){} };
const jstDay=(off=0)=>new Date(Date.now()+9*3600e3-off*864e5).toISOString().slice(0,10);
const mdJ=d=>(+d.slice(5,7))+'月'+(+d.slice(8,10))+'日';
function tdStreak(o){ let n=0; for(let k=0;k<400;k++){ const x=o[jstDay(k)]; if(x&&x.hit) n++; else if(k===0&&!(x&&x.done)) continue; else break; } return n; }
// 組み合わせ：日付から決める。人気の記事（POPULAR）と、収録記事からくじ引きした「埋もれた記事」
async function todayPair(day){ const nr=await fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).then(a=>new Set(a)).catch(()=>new Set());
  for(let k=0;k<30&&!THRONE;k++) await new Promise(r=>setTimeout(r,100));   // 王者は出さないので、王座の情報を少し待つ
  // みんなに同じものを出して𝕏にも流れるので、政治家や、宗教・民族・事件などの題材は避ける
  const NGc=/宗教|民族|人種|性的|犯罪|事件|戦争|紛争|兵器|武器|テロ|災害|病|死刑/;
  const POL=/政治家|活動家|議員|大臣|知事|市長|町長|村長|首相|大統領|政党/;
  const pol=i=>{ const g=GEN[i]||{}; return POL.test([g.job||'',...(g.cc||[]),...(g.h||[])].join(' '))||(EXT[i]||[]).some(e=>(e[0]==='P106'||e[0]==='P102')&&(e[2]||[]).some(x=>POL.test(Array.isArray(x)?x[0]:x))); };
  const ok=i=>i>=0&&!BLOCK.has(i)&&!isChamp(i)&&!nr.has(F[i][1])&&!NORAND.has(F[i][1])&&!NGc.test(((GEN[i]||{}).c||'')+' '+F[i][1])&&!pol(i);
  let a=-1; for(let k=0;k<30&&a<0;k++){ const t=POPULAR[hash('today-a/'+day+'/'+k)%POPULAR.length]; if(!t||nr.has(t)) continue; const i=await loadTitle(t); if(ok(i)) a=i; }
  let b=-1; for(let k=0;k<30&&b<0;k++){ const B=await bucket(hash('today-b/'+day+'/'+k)%NB); const ks=Object.keys(B).sort(); if(!ks.length) continue;
    const t=ks[hash('today-t/'+day+'/'+k)%ks.length]; if(nr.has(t)) continue; const i=await loadTitle(t); if(ok(i)&&i!==a&&(F[i][7]||[]).length) b=i; }
  return a>=0&&b>=0?{day,a,b}:null; }
async function todayInit(){ const box=$('#today'); if(!box||!POPULAR.length) return; const day=jstDay();
  try{ TD=await todayPair(day); }catch(_){ TD=null; } if(!TD) return; todayDraw();
  if(new URLSearchParams(location.search).has('today')) box.scrollIntoView({behavior:'smooth',block:'start'}); }
const TITLES=[[30,'生ける出典'],[14,'歩く百科事典'],[7,'百科の予言者'],[3,'目利き']];   // 連続的中の日数と称号
const tdTitle=n=>(TITLES.find(t=>n>=t[0])||[])[1]||'';
// 的中の記録は、大相撲の星取表にならう（当たり○・外れ●・予想なしの観戦は□・来なかった日は「や」）。番付は今月の勝ち星で決まる
const KANJI=n=>{ const d='〇一二三四五六七八九'; if(n<10) return d[n]; if(n<20) return '十'+(n%10?d[n%10]:''); return d[Math.floor(n/10)]+'十'+(n%10?d[n%10]:''); };
const MON=['','一','二','三','四','五','六','七','八','九','十','十一','十二'];
const BANZUKE=[[27,'横綱'],[24,'大関'],[21,'関脇'],[18,'小結'],[15,'前頭'],[12,'十両'],[9,'幕下'],[6,'三段目'],[3,'序二段'],[0,'序ノ口']];
function tdCal(o){ const now=jstDay(), y=+now.slice(0,4), m=+now.slice(5,7), today=+now.slice(8,10), days=new Date(Date.UTC(y,m,0)).getUTCDate();
  let W=0,L=0,K=0,Y=0; const first=Object.keys(o).filter(k=>k.slice(0,7)===now.slice(0,7)&&o[k].done).sort()[0]; const d0=first?+first.slice(8,10):today;
  const cells=[]; for(let d=1;d<=days;d++){ const k=now.slice(0,8)+String(d).padStart(2,'0'), x=o[k];
    let mk='', c='';
    if(x&&x.done){ if(x.p===null||x.p===undefined){ mk='□'; c='kk'; K++; } else if(x.hit){ mk='○'; c='w'; W++; } else { mk='●'; c='l'; L++; } }
    else if(d<today&&d>=d0){ mk='や'; c='y'; Y++; }   // 初めて来た日より前は数えない
    cells.push(`<div class="hd${d===today?' now':''}"><span class="dn">${KANJI(d)}</span><span class="mk ${c}">${mk}</span></div>`); }
  const rank=(BANZUKE.find(b=>W>=b[0])||[])[1];
  const kachi=W>L&&W+L>=8;
  return `<details class="tdcal"><summary>星取表　${MON[m]}月場所 ${KANJI(W)}勝${KANJI(L)}敗・${rank}</summary><div class="hoshi">
    <div class="hh"><div class="ht">百科拳典<br><b>${MON[m]}月場所</b></div><div class="hr">今場所の番付<b>${rank}</b></div></div>
    <div class="hg">${cells.join('')}</div>
    <div class="hf"><b>${KANJI(W)}勝${KANJI(L)}敗</b>${Y?`<span>${KANJI(Y)}休</span>`:''}${K?`<span>観戦のみ ${KANJI(K)}</span>`:''}</div>
    ${kachi?'<div class="seal">勝ち<br>越し</div>':''}
    <div class="hk">○当たり　●外れ　□予想なしで観戦　や休場（来なかった日）　番付は今月の当たりの数で上がります</div></div></details>`; }
let TMR=null;   // 当てた人だけに見せる、明日の人気の記事
async function tdTomorrow(){ if(TMR) return TMR; const d=jstDay(-1); try{ const x=await todayPair(d); TMR=x?{day:d,a:F[x.a][0]}:null; }catch(_){ TMR=null; } return TMR; }
function todayDraw(){ const box=$('#today'); if(!box||!TD) return; const {day,a,b}=TD; const o=tdLoad(), me=o[day]||{};
  const kind=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; }; const nm=i=>F[i][0];
  let act;
  if(me.done){ const w=me.w; const res=w===null?'引き分け':esc(w===0?nm(a):nm(b))+'の勝ち';
    const st=tdStreak(o);
    const ttl=me.hit?tdTitle(st):'';
    act=`<div class="tdres">結果：${res}${me.p!==undefined&&me.p!==null?`<br>あなたの予想は<b class="${me.hit?'hit':''}">${me.hit?'当たり！':'外れ'}</b>${me.hit&&st>1?`（${st}日連続）`:''}`:''}${ttl?`<br><span class="tdttl">称号「${esc(ttl)}」</span>`:''}</div>
      ${me.hit?'<div class="tdtmr" id="tdtmr">明日の一戦を少しだけ…</div>':''}
      <div class="tdrow"><button type="button" class="btn small" id="tdre">もう一度見る</button><a class="btn small" id="tdsh" target="_blank" rel="noopener">Xで共有</a></div>`; }
  else if(me.p===0||me.p===1||me.p===null) act=`<div class="tdrow">あなたの予想：<b>${me.p===null?'なし':esc(me.p===0?nm(a):nm(b))}</b><button type="button" class="btn" id="tdgo">観戦する</button></div>`;
  else act=`<div class="tdq">どっちが勝つ？ 予想してから観戦しよう</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${esc(nm(a))}</button><button type="button" class="btn pb" data-p="1">${esc(nm(b))}</button></div><div class="tdrow"><button type="button" class="mlink" id="tdno">予想せずに観戦する</button></div>`;
  box.innerHTML=`<div class="sechead"><h2>今日の一戦</h2><span>${mdJ(day)}の対戦。みんな同じ組み合わせで、毎日0時に入れ替わります</span></div>
    <div class="tdvs"><div class="tA"><small>人気の記事</small><b>${esc(nm(a))}</b><small>${esc(kind(a))}</small></div><span class="tvx">vs</span><div class="tB"><small>埋もれた記事</small><b>${esc(nm(b))}</b><small>${esc(kind(b))}</small></div></div>${act}${Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`;
  if($('#tdtmr')) tdTomorrow().then(x=>{ const e=$('#tdtmr'); if(!e) return; e.innerHTML=x?`当てたあなたに、明日の一戦を少しだけ：<b>${esc(x.a)}</b> が登場予定。相手は明日のお楽しみ`:''; if(!x) e.remove(); });
  box.hidden=false;
  const go=()=>{ if(isChamp(a)||isChamp(b)){ todayDraw(); return; } TODAYF={day}; startBattle([a,b]); };
  box.querySelectorAll('[data-p]').forEach(x=>x.onclick=()=>{ const o=tdLoad(); o[day]={p:+x.dataset.p}; tdSave(o); todayDraw(); go(); });
  if($('#tdno')) $('#tdno').onclick=()=>{ const o=tdLoad(); o[day]={p:null}; tdSave(o); todayDraw(); go(); };
  if($('#tdgo')) $('#tdgo').onclick=go;
  if($('#tdre')) $('#tdre').onclick=go;
  if($('#tdsh')){ const st=tdStreak(o); const t=fitPost(`【百科拳典 今日の一戦 ${mdJ(day)}】${nm(a)} vs ${nm(b)}`+(me.p!==null&&me.p!==undefined?`\n予想は${me.hit?'当たり！'+(st>1?`（${tdTitle(st)?tdTitle(st)+'・':''}${st}日連続）`:''):'外れ…'}`:'')+'\nあなたはどっちが勝つと思う？')+'\n'+DISC;
    $('#tdsh').href='https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(location.origin+'/?today=1'); } }
function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return; const o=tdLoad(), me=o[TD.day]||{p:null}; const w=cur.an.r.w;
  const wi=w===null?null:(w===TD.a?0:1); if(!me.done){ me.done=1; me.w=wi; me.hit=me.p!==null&&me.p!==undefined&&me.p===wi; o[TD.day]=me; tdSave(o); }
  todayDraw();
  const res=$('#res'); if(res&&me.p!==null&&me.p!==undefined){ const st=tdStreak(o); const n=document.createElement('div'); n.className='tdnote';
    n.textContent='今日の一戦の予想は'+(me.hit?'当たり！'+(st>1?'（'+(tdTitle(st)?'称号「'+tdTitle(st)+'」・':'')+st+'日連続）':''):'外れでした'); res.prepend(n); } }
async function famToday(){""")
rep("setCount(); famToday(); mineInit();", "setCount(); famToday(); mineInit(); todayInit();")

# ---- 50. トップページの整理：今日の一戦を入口に。王座戦は王者だけ見せて、挑戦の欄と記録は畳む。仲間図鑑と代表戦は「見つける」にまとめる ----
# 今日の一戦を一番上へ（読み込むまでは枠だけ出して、あとから下の枠がずれないようにする）
rep('  <section id="today" class="card" hidden></section>\n\n  <section id="setup" class="card"', '  <section id="setup" class="card"')
rep('  <section id="throne" class="card" hidden aria-live="polite"></section>',
    '  <section id="today" class="card tdload"><div class="sechead"><h2>今日の一戦</h2><span>きょうの組み合わせを準備しています…</span></div></section>\n\n  <section id="throne" class="card" hidden aria-live="polite"></section>')
rep("async function todayInit(){ const box=$('#today'); if(!box||!POPULAR.length) return; const day=jstDay();\n  try{ TD=await todayPair(day); }catch(_){ TD=null; } if(!TD) return; todayDraw();",
    "async function todayInit(){ const box=$('#today'); if(!box) return; if(!POPULAR.length){ box.hidden=true; return; } const day=jstDay();\n  try{ TD=await todayPair(day); }catch(_){ TD=null; } if(!TD){ box.hidden=true; return; } box.classList.remove('tdload'); todayDraw();")
# 王座戦：王者の行だけ見せ、挑戦の欄と記録は「この王者に挑む」で開く
rep("  <div class=\"meta\">この王者を倒せる記事を、",
    "  <details class=\"thx\" id=\"thx\"${THOPEN||msg?' open':''}><summary>この王者に挑む・王座戦の記録</summary>\n  <div class=\"meta\">この王者を倒せる記事を、")
rep("在位中'}）</span></li>`).join('')}</ol></details>`;", "在位中'}）</span></li>`).join('')}</ol></details></details>`;")
rep("  const inp=$('#chT'), dl=$('#sgT');", "  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; });\n  const inp=$('#chT'), dl=$('#sgT');")
rep("if(M){ $('#thr').onclick=()=>{ $('#throne').scrollIntoView", "if(M){ $('#thr').onclick=()=>{ THOPEN=true; if($('#thx')) $('#thx').open=true; $('#throne').scrollIntoView")
rep("var TODAYF=null, TD=null;", "var TODAYF=null, TD=null, THOPEN=false;")
# 見つける：仲間図鑑と代表戦を1つの枠に
rep('<section id="zukan" class="card" hidden></section>\n  <section id="mine" class="card"><div class="sechead"><h2>あなたの代表戦</h2><span>誕生日・生まれた年・出身地。入れたい項目だけで、あなたの代表を探して戦わせる</span></div><div class="trow"><button type="button" class="btn" id="mineopen">自分の代表を探す</button></div></section>\n',
    '<section id="find" class="card"><div class="sechead"><h2>見つける</h2><span>Wikipediaに埋もれた記事を探して、戦わせる</span></div>\n    <div class="fgrid"><div id="zukan" hidden></div>\n    <div id="mine"><h3>あなたの代表戦</h3><p class="fsub">誕生日・生まれた年・出身地から、ゆかりのある人を代表に</p><div class="trow"><button type="button" class="btn" id="mineopen">自分の代表を探す</button></div></div></div></section>\n')
rep('z.innerHTML=`<div class="sechead"><h2>仲間図鑑</h2><span>Wikipediaのつながりから、埋もれた仲間を探す。記事カードの「仲間」からも開けます</span></div><div class="trow">',
    'z.innerHTML=`<h3>仲間図鑑</h3><p class="fsub">Wikipediaのつながりから、埋もれた仲間を探す。記事カードの「仲間」からも開けます</p><div class="trow">')
rep("#zukan,#mine,#today{padding:16px;display:flex;flex-direction:column;gap:12px}",
    "#today{padding:16px;display:flex;flex-direction:column;gap:12px}\n#today.tdload{min-height:240px}\n"
    "#find{padding:16px;display:flex;flex-direction:column;gap:12px}\n"
    "#find .fgrid{display:grid;grid-template-columns:1fr 1fr;gap:12px 24px}\n"
    "@media (max-width:640px){#find .fgrid{grid-template-columns:1fr}}\n"
    "#zukan,#mine{display:flex;flex-direction:column;gap:8px;min-width:0}\n"
    "#zukan h3,#mine h3{margin:0;font-size:16px}#find .fsub{margin:0;font-size:12px;color:var(--muted)}\n"
    "#zukan .trow,#mine .trow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}\n"
    "#throne .thx>summary{display:inline-block;margin-top:10px;padding:8px 14px;border:1px solid var(--ink);border-radius:10px;font-size:14px;font-weight:700;cursor:pointer;list-style:none}\n"
    "#throne .thx>summary::-webkit-details-marker{display:none}\n"
    "#throne .thx>summary::after{content:' ▼';font-size:11px}#throne .thx[open]>summary::after{content:' ▲'}\n"
    "#throne .thx[open]>summary{margin-bottom:10px}")

# ---- 51. トップページの整理（続き）：自由対戦の能力値を2列に、VSを小さく、記録は一番下の注意書きとまとめる、説明文を短く ----
rep('<p class="lede">記事を2つ選ぶと、Wikidataに載っている事実だけで戦います。技の下の小さな文字が、その技の元になった事実です。</p>',
    '<p class="lede">勝敗も技も、記事に書かれた事実だけで決まります。まずは「今日の一戦」からどうぞ。</p>')
rep('  <div class="record card" style="padding:10px 14px" id="record"></div>\n', '')
rep('  <footer>\n', '  <footer>\n    <div class="record" id="record"></div>\n')
rep(".setup{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:start}",
    ".setup{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:start}\n"
    "@media (max-width:640px){.stats{grid-template-columns:auto 1fr auto auto 1fr auto!important;column-gap:8px!important}.vsmark{font-size:18px!important;margin:-6px 0}.matchup{display:none}}\n"   # スマホ：能力値は2つずつ横に、VSは小さく、カードと重なる「A vs B」の行は出さない   # スマホでは上下に並ぶので、VSは小さく、カードと重なる「A vs B」の行は出さない
    "footer .record{border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:6px}")
rep("<details class=\"mvs\"${WIDE()?' open':''}>", "<details class=\"mvs\">")   # 技の候補は、パソコンでも最初は畳む（自由対戦の枠が長くなりすぎるため）

# ---- 52. 仲間図鑑の入口を整える：今日の一門を1枚のカード（押すと開く）にし、「ほかの一門」は控えめな文字リンクに ----
rep('z.innerHTML=`<h3>仲間図鑑</h3><p class="fsub">Wikipediaのつながりから、埋もれた仲間を探す。記事カードの「仲間」からも開けます</p><div class="trow"><span class="tl">今日の一門</span><span class="today"></span><button type="button" class="btn small" id="famrnd">ほかの一門</button></div>`;',
    'z.innerHTML=`<h3>仲間図鑑</h3><p class="fsub">Wikipediaのつながりから、埋もれた仲間を探す</p><div class="today"></div><div class="frow"><button type="button" class="flink" id="famrnd">ほかの一門を見る</button><span class="fhint">記事カードの「仲間」からも開けます</span></div>`;')
rep("let k=hash('fam'+day); const draw=()=>{ const f=pickF(k); z.querySelector('.today').innerHTML=famChip({k:f[0][0],q:f[0].slice(1),n:f[1],c:f[2]},true); z.querySelector('[data-fam]').onclick=()=>openFam(f[0]); };",
    "let k=hash('fam'+day), other=false; const draw=()=>{ const f=pickF(k); const g={k:f[0][0],q:f[0].slice(1),n:f[1],c:f[2]};\n      z.querySelector('.today').innerHTML=`<button type=\"button\" class=\"famcard\" data-fam=\"${g.k}${esc(g.q)}\"><small>${other?'こんな一門も':'今日の一門'}</small><b>${esc(FAMK[g.k](g.n))}</b><span>${g.c}記事 ›</span></button>`; z.querySelector('[data-fam]').onclick=()=>openFam(f[0]); };")
rep("$('#famrnd').onclick=()=>{ k=Math.floor(Math.random()*1e9); draw(); }; }", "$('#famrnd').onclick=()=>{ k=Math.floor(Math.random()*1e9); other=true; draw(); }; }")
rep("#zukan h3,#mine h3{margin:0;font-size:16px}",
    "#zukan h3,#mine h3{margin:0;font-size:16px}\n"
    ".famcard{display:grid;grid-template-columns:1fr auto;grid-template-rows:auto auto;gap:2px 12px;align-items:center;width:100%;text-align:left;font:inherit;color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:10px 14px;cursor:pointer}\n"
    ".famcard:hover{border-color:var(--ink)}\n"
    ".famcard small{grid-column:1;font-size:11px;color:var(--muted)}\n"
    ".famcard b{grid-column:1;font-size:16px;line-height:1.35;overflow-wrap:anywhere}\n"
    ".famcard span{grid-column:2;grid-row:1/3;font-size:13px;color:var(--muted);white-space:nowrap}\n"
    "#zukan .frow{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}\n"
    ".flink{font:inherit;font-size:13px;background:none;border:none;padding:0;color:var(--ink);text-decoration:underline;text-underline-offset:3px;cursor:pointer}\n"
    "#zukan .fhint{font-size:11px;color:var(--muted)}\n"
    "@media (max-width:640px){#mine{border-top:1px solid var(--line);padding-top:14px;margin-top:4px}}")

# ---- 53. 実際に操作して見つけたところを直す ----
#  1. 試合の見出しを、どこから始めた試合かに合わせる（今日の一戦／仲間図鑑から／あなたの代表戦／自由対戦）
#  2. 今日の一戦の結果：共有文に勝者を書かない（見た人のネタバレになるため）。続けるボタンも今日の一戦向けに
#  3. 仲間図鑑・代表戦から始めた試合のあとに、元の画面へ戻るボタン
#  4. 記事名の候補リストが、入力欄から離れても残り、下の部品を押したつもりで候補を選んでしまう
#  5. 小さすぎる押し場所を広げる
rep("var TODAYF=null, TD=null, THOPEN=false;", "var TODAYF=null, TD=null, THOPEN=false, ORIG=null, MINE_LAST=null;")
rep("current={ai,bi,an,mode:MODE,today:TODAYF}; MODE=null; TODAYF=null;", "current={ai,bi,an,mode:MODE,today:TODAYF,orig:ORIG}; MODE=null; TODAYF=null; ORIG=null;")
rep("function ringHead(m){ if(!m) return '<div class=\"ringhead\">自由対戦</div>';",
    "function ringHead(m,c){ if(!m) return '<div class=\"ringhead\">'+(c&&c.today?'今日の一戦':c&&c.orig&&c.orig.k==='fam'?'仲間図鑑から':c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':'自由対戦')+'</div>';")
rep("${ringHead(current.mode)}", "${ringHead(current.mode,current)}")
# 今日の一戦の共有文（勝者は書かない）
rep("  share=fitPost(share)+'\\n'+DISC;\n  const SHAREURL=battleURL();",
    "  const TDY=current.today&&TD&&current.today.day===TD.day;\n"
    "  if(TDY){ const me=tdLoad()[TD.day]||{}; const wi=w===null?null:(w===TD.a?0:1); const hit=(me.p===0||me.p===1)&&me.p===wi; const st=tdStreak({...tdLoad(),[TD.day]:{...me,done:1,hit}});\n"
    "    share=`【百科拳典 今日の一戦 ${mdJ(TD.day)}】${F[TD.a][0]} vs ${F[TD.b][0]}`+(me.p===0||me.p===1?`\\n予想は${hit?'当たり！'+(st>1?`（${tdTitle(st)?tdTitle(st)+'・':''}${st}日連続）`:''):'外れ…'}`:'')+'\\nあなたはどっちが勝つと思う？'; }\n"
    "  share=fitPost(share)+'\\n'+DISC;\n  const SHAREURL=TDY?location.origin+'/?today=1':battleURL();")
rep("""    <div class="next">${M?`""",
    """    <div class="next">${TDY?`
      <button type="button" class="btn big" id="tdback">今日の一戦の星取表へ</button>
      <button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>`:M?`""")
rep("""      <button type="button" class="btn" id="back">選び直す</button>`}""",
    """      <button type="button" class="btn" id="back">選び直す</button>
      ${current.orig&&current.orig.k==='fam'?'<button type="button" class="btn" id="toorig">一門に戻る</button>':current.orig&&current.orig.k==='mine'?'<button type="button" class="btn" id="toorig">代表戦に戻る</button>':''}`}""")
rep("$('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }; }",
    "$('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }; }\n"
    "  if($('#tofree')&&!M) $('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); };\n"
    "  if($('#tdback')) $('#tdback').onclick=()=>{ const c=$('#today .tdcal'); if(c) c.open=true; $('#today').scrollIntoView({behavior:'smooth',block:'start'}); };\n"
    "  { const o=current.orig; if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='fam'?openFam(o.key):openMine(); }")
# 仲間図鑑・代表戦から始めたことを覚える
rep("$('#famset').onclick=()=>famApply(false); $('#famgo').onclick=()=>famApply(true);\n  famMark(); if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }",
    "$('#famset').onclick=()=>famApply(false); $('#famgo').onclick=()=>{ ORIG={k:'fam',key}; famApply(true); };\n  famMark(); if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }")
rep("      FP=[{t:r.x.t,n:r.x.n},{t:opp.t,n:opp.n}]; famApply(true); }; }",
    "      FP=[{t:r.x.t,n:r.x.n},{t:opp.t,n:opp.n}]; ORIG={k:'mine'}; famApply(true); }; }")
rep("if(go&&sel[0]!==null&&sel[1]!==null) startBattle(); else $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }", "if(go&&sel[0]!==null&&sel[1]!==null) startBattle(); else $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); ORIG=null; }")
# 代表戦に戻ったとき、覚えない設定でも直前の入力で結果を出し直す
rep("function openMine(){ const dlg=$('#famdlg'); if(!dlg) return; const sv=mineLoad(); const o=sv||{};",
    "function openMine(){ const dlg=$('#famdlg'); if(!dlg) return; const sv=mineLoad(); const o=sv||MINE_LAST||{};")
rep("if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; if(sv) run();", "if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; if(sv||MINE_LAST) run();")
rep("async function run(){ const my=++seq; const v=cur(); keep();", "async function run(){ const my=++seq; const v=cur(); keep(); MINE_LAST=v;")
# 今日の一戦の当たり外れは、結果の枠の中の一番上に
s = s.replace("res.prepend(n); } }", "(res.querySelector('.result')||res).prepend(n); } }", 1)
# 候補リスト：入力欄が画面から外れたら閉じる。リストと入力欄の外を触ったら閉じる
rep("async function famToday(){", r"""function sgClose(except){ document.querySelectorAll('ul.sg:not([hidden]),ul.msug:not([hidden])').forEach(ul=>{ if(except&&ul.parentElement.contains(except)) return; ul.hidden=true; const i=ul.parentElement.querySelector('input'); if(i) i.setAttribute('aria-expanded','false'); }); }
addEventListener('scroll',()=>{ document.querySelectorAll('ul.sg:not([hidden])').forEach(ul=>{ const i=ul.parentElement.querySelector('input'); if(!i) return; const r=i.getBoundingClientRect(); if(r.bottom<0||r.top>innerHeight) sgClose(); }); },{passive:true});
document.addEventListener('pointerdown',e=>{ if(!e.target.closest('.sgw')) sgClose(); },true);
async function famToday(){""")
# 押し場所を広げる（見た目の大きさはほぼ変えない）
rep(".fname a{font-size:12px;color:var(--muted)}", ".fname a{font-size:12px;color:var(--muted);padding:10px 6px;margin:-10px -6px}")
rep(".result{padding:16px;display:flex;flex-direction:column;gap:10px;background:var(--ink);color:var(--bg);border-radius:6px}",
    ".result{padding:16px;display:flex;flex-direction:column;gap:10px;background:var(--ink);color:var(--bg);border-radius:6px}\n"
    ".result .tdnote{margin:0;background:var(--hl);color:var(--ink);font-weight:700}\n"
    "#res .result{scroll-margin-top:120px}\n"
    "#today .mlink,#today .tdcal>summary,.flink{padding:10px 6px;margin:-4px -6px}\n"
    "#throne details details>summary{padding:8px 0}")

# ---- 54. 王座戦の説明を短くし、入力欄を先に出す（決まりは入力欄の下に1行で） ----
rep('<div class="meta">この王者を倒せる記事を、約140万記事の中から探してください。勝てば王座はあなたの記事のもの。結果は何度やっても同じなので、一度王座戦で戦った組み合わせは、もう戦えません。</div>', '')
rep('<button type="submit" class="btn" disabled>挑戦する</button></form>',
    '<button type="submit" class="btn" disabled>挑戦する</button></form>\n  <div class="meta thn">勝てば、あなたの記事が次の王者。同じ組み合わせで挑めるのは1回だけです。</div>')
rep(".meta{font-size:13px;color:var(--muted)}", ".meta{font-size:13px;color:var(--muted)}\n#throne .thn{font-size:12px;margin-top:6px}")

# ---- 55. 試合後に「この試合で分かったこと」：勝負を決めた事実を2〜3個、出どころと時点を添えて並べる（勝敗は変えない） ----
rep("const n=pick.length%2?pick.length:pick.length-1; const Q=pick.slice(0,n);", "const n=pick.length%2?pick.length:pick.length-1; const Q=pick.slice(0,n); an.kq=Q.map(x=>({...x,ia:ai,ib:bi}));")
rep("const key=decW.find(d=>d.who===w);", r"""const key=decW.find(d=>d.who===w);
  // この試合で分かったこと：試合で実際に使われた事実だけを、記録どおりの書き方で出す（言い換えたり、推し量ったりしない）
  // 記事そのものの数字（文字数・閲覧数・カテゴリやリンクの数・作成日など）は、読んでも知識が増えないので出さない。対象そのものについての事実だけ
  const META_MV=new Set(['文字数マウント','人脈マウント','閲覧数マウント','カテゴリ数マウント','見出し数マウント','画像数マウント','リンク数マウント','長文で殴る','リンク網','注目の視線','カテゴリ包囲','見出し連打','リンク乱打','画像攻撃','外部リンク渡り','要出典','書きかけ指摘','古参の貫禄','分身の術','名前で殴る','百科事典の権威','事典掲載マウント','肩書きマウント']);   // 数だけで中身の分からないもの（載っている事典の数・肩書きの数）も出さない
  const facts=(()=>{ const nm=i=>F[i][0]; const out=[], seen=new Set(), per={};
    const add=(who,t,cap)=>{ t=String(t||'').trim(); if(!t||seen.has(t)) return false; if(who!==null&&(per[who]||0)>=(cap||2)) return false; seen.add(t); out.push({who,t}); if(who!==null) per[who]=(per[who]||0)+1; return true; };
    // 1. 試合で使われた比べ（どちらの数字かを書く）。比べ合いの数字は、計算したときの左右（ia/ib）で名前を付ける。画面の左右と逆のことがあるため
    if(an.kq) an.kq.filter(x=>!['_sl','_pv','_ch','P106','P1343'].includes(x.k)).slice(0,2).forEach(x=>add(null,(RLAB[x.k]||x.k)+'：'+nm(x.ia)+' '+fmtR(x.k,x.a)+' ／ '+nm(x.ib)+' '+fmtR(x.k,x.b)));
    else for(const x of r.log){ if(!x.mv||x.side<0||!(x.d>0)||META_MV.has(x.mv[1])||!x.mv[3]) continue; const me=x.side===0?ai:bi, op=x.side===0?bi:ai; const t=x.mv[3];
      if(/^相手の/.test(t)) continue;
      const c=t.match(/^(.+?)：(.+) 対 (.+)$/); if(c&&out.filter(o=>o.who===null).length<1) add(null,c[1]+'：'+nm(me)+' '+c[2]+' ／ '+nm(op)+' '+c[3]); }
    // 2. それぞれの記事の、対象そのものについての事実（技の候補全体から、中身の分かるものを順番に）
    const pri=m=>{ const t=m[3]||''; if(META_MV.has(m[1])&&m[1]!=='カテゴリ包囲') return 99; if(/^\S*\d[\d,]*件$/.test(t)) return 99;   // 「登録作品13件」のように数だけのものは出さない
      if(/^職業：/.test(t)) return 1; if(/^(生まれた場所|所在地|活動地)：/.test(t)) return 2; if(/^受賞：/.test(t)) return 3; if(/^(主要作品|代表作)/.test(t)) return 4;
      if(/^所属/.test(t)) return 5; if(/^(生みの親|名前の由来|着想を得たもの|元ネタ)：/.test(t)) return 6; if(PLAIN.some(p=>p[1]===m[1])) return 7; if(/^構成要素：/.test(t)) return 8;
      if(m[1]==='カテゴリ包囲') return /（.+など）/.test(t)?9:99; if(m[0]==='SENIORITY') return 10; if(/^Wikidataでの分類：ヒト$/.test(t)) return 99; if(m[0]==='NAME'||/：.*対/.test(t)) return 99; return 8.5; };
    const prof=i=>(POOL[i]||[]).map(m=>({m,p:pri(m)})).filter(o=>o.p<99).sort((x,y)=>x.p-y.p).map(o=>{ const t=o.m[3];
      if(o.m[1]==='カテゴリ包囲'){ const c=t.match(/（(.+?)など）/); return c?'カテゴリ：'+c[1]:''; }
      // 場所は、名前だけだと分かりにくいことがある（「7区」など）。Wikidataの説明文を添える（「日本の都道府県」「〜の国」のように自明なものは省く）
      const pl=t.match(/^(所在地|活動地|生まれた場所)：(.+)$/), tg=Array.isArray(o.m[7])&&o.m[7][0];
      if(pl&&tg&&tg[0]===pl[2]&&tg[1]&&!/[都道府県国]$/.test(pl[2])&&!/^(日本の都道府県|.*の国|国|都市|市)$/.test(tg[1])) return t+'（'+tg[1]+'）'; return t; });
    const A=prof(ai), B=prof(bi); A.slice(0,4).forEach(t=>add(ai,t)); B.slice(0,4).forEach(t=>add(bi,t));   // 1記事2つまで（add の上限）
    return out; })();
  const ASOF=((document.querySelector('footer')||{}).textContent||'').match(/(\d{4}年\d+月\d+日)時点/);""")
rep('<div class="reads"><span>記事を読む</span>',
    """${facts.length?`<div class="facts"><div class="fh">2つの記事から分かること</div>${(()=>{ const cmp=facts.filter(f=>f.who===null), by=[ai,bi].map(i=>({i,L:facts.filter(f=>f.who===i)})).filter(g=>g.L.length);   // 比べは先に、あとは記事ごとにまとめる
      return (cmp.length?`<ul>${cmp.map(f=>`<li>${esc(f.t)}</li>`).join('')}</ul>`:'')+by.map(g=>`<div class="fwho">${esc(F[g.i][0])}</div><ul>${g.L.map(f=>`<li>${esc(f.t)}</li>`).join('')}</ul>`).join(''); })()}<div class="fsrc">Wikidataと日本語版Wikipediaの記録${ASOF?'（'+ASOF[1]+'時点）':''}より。</div></div>`:''}
    <div class="reads"><span>記事を読む</span>""")
rep(".reads{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;font-size:13px}",
    ".reads{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;font-size:13px}\n"
    ".facts{border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:10px 12px}\n"
    ".facts .fh{font-weight:700;font-size:14px}\n"
    ".facts ul{margin:6px 0 0;padding-left:1.2em;font-size:14px;line-height:1.7;overflow-wrap:anywhere}\n"
    ".facts .fwho{font-weight:700;font-size:13px;margin-top:8px}.facts .fwho+ul{margin-top:2px}\n"
    ".facts .fsrc{font-size:11px;opacity:.7;margin-top:6px;line-height:1.5}")

# ---- 56. 数値の訂正表（data/fix.json）：Wikidata の明らかな誤りを、出どころを確かめたうえで百科拳典の側で直す ----
#   書き方：{"記事名": {"標高": 3776.12, "出典": "…", "確認日": "YYYY-MM-DD"}}。数字の項目名は FIXK のもの
#   記事を読み込むとき（register）に、収録データの数字（qt）を上書きする。技の説明文（「標高◯m」）も、この数字から作り直される
rep("function register(rec){ const t=rec.f[1];", r"""const FIXK={'標高':'e','高さ':'h','重さ':'m','面積':'a','人口':'p','長さ':'l','深さ':'d','速さ':'s'};
let FIX=null, FIXP=null;
function fixLoad(){ if(FIX) return Promise.resolve(); return FIXP||(FIXP=fetch('data/fix.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).then(o=>{ FIX=o||{}; }).catch(()=>{ FIX={}; })); }
function register(rec){ const t=rec.f[1];
  { const fx=FIX&&FIX[t]; if(fx){ rec.qt={...(rec.qt||{})}; for(const [k,v] of Object.entries(fx)) if(FIXK[k]&&typeof v==='number') rec.qt[FIXK[k]]=v; } }""")
rep("async function loadTitle(t){ t=String(t||'').trim(); if(!t) return -1;", "async function loadTitle(t){ await fixLoad(); t=String(t||'').trim(); if(!t) return -1;")

# ---- 57. 報告をページの中で受け付ける（GitHubのアカウントがなくても送れる）。送り先は百科拳典のサーバー（/api/report） ----
#   送る人の手間を減らす：
#     数字や事実の誤り … 「2つの記事から分かること」の下の「違う点を知らせる」→ 行を押す。どの記事のどの事実かは自動で入る（正しい値・出典は任意）
#     不適切な内容      … 同じ場所の「不適切な内容を知らせる」→ どれについてか → 理由を押すと送る（ひとことは任意）
#   管理者の手間を減らす：何を何に直すかが分かる形で送る（記事・項目・いまの値・正しい値）
# 1. 事実に、報告用の中身（記事・項目・いまの値）を持たせる
rep("const add=(who,t,cap)=>{ t=String(t||'').trim(); if(!t||seen.has(t)) return false; if(who!==null&&(per[who]||0)>=(cap||2)) return false; seen.add(t); out.push({who,t});",
    "const add=(who,t,cap,rp)=>{ t=String(t||'').trim(); if(!t||seen.has(t)) return false; if(who!==null&&(per[who]||0)>=(cap||2)) return false; seen.add(t); out.push({who,t,rp});")
rep("forEach(x=>add(null,(RLAB[x.k]||x.k)+'：'+nm(x.ia)+' '+fmtR(x.k,x.a)+' ／ '+nm(x.ib)+' '+fmtR(x.k,x.b)));",
    "forEach(x=>add(null,(RLAB[x.k]||x.k)+'：'+nm(x.ia)+' '+fmtR(x.k,x.a)+' ／ '+nm(x.ib)+' '+fmtR(x.k,x.b),0,{k:RLAB[x.k]||x.k,it:[{t:F[x.ia][1],n:nm(x.ia),v:fmtR(x.k,x.a)},{t:F[x.ib][1],n:nm(x.ib),v:fmtR(x.k,x.b)}]}));")
rep("add(null,c[1]+'：'+nm(me)+' '+c[2]+' ／ '+nm(op)+' '+c[3]); }",
    "add(null,c[1]+'：'+nm(me)+' '+c[2]+' ／ '+nm(op)+' '+c[3],0,{k:c[1],it:[{t:F[me][1],n:nm(me),v:c[2]},{t:F[op][1],n:nm(op),v:c[3]}]}); }")
rep("A.slice(0,4).forEach(t=>add(ai,t)); B.slice(0,4).forEach(t=>add(bi,t));",
    "const rp1=(i,t)=>{ const m=t.match(/^(.+?)：(.+)$/); return {k:m?m[1]:'',it:[{t:F[i][1],n:nm(i),v:m?m[2]:t}]}; };\n"
    "    A.slice(0,4).forEach(t=>add(ai,t,2,rp1(ai,t))); B.slice(0,4).forEach(t=>add(bi,t,2,rp1(bi,t)));")
# 2. 行には目印を出さず、押せるようにする目印（data-fi）だけ
rep("  const ASOF=((document.querySelector('footer')", "  const fxa=f=>API&&f.rp?' data-fi=\"'+facts.indexOf(f)+'\"':'';\n  const ASOF=((document.querySelector('footer')")
rep("return (cmp.length?`<ul>${cmp.map(f=>`<li>${esc(f.t)}</li>`).join('')}</ul>`:'')+by.map(g=>`<div class=\"fwho\">${esc(F[g.i][0])}</div><ul>${g.L.map(f=>`<li>${esc(f.t)}</li>`).join('')}</ul>`).join('');",
    "return (cmp.length?`<ul>${cmp.map(f=>`<li${fxa(f)}>${esc(f.t)}</li>`).join('')}</ul>`:'')+by.map(g=>`<div class=\"fwho\">${esc(F[g.i][0])}</div><ul>${g.L.map(f=>`<li${fxa(f)}>${esc(f.t)}</li>`).join('')}</ul>`).join('');")
rep("時点）':''}より。</div></div>", "時点）':''}より。${API&&facts.some(f=>f.rp)?'<button type=\"button\" class=\"fxgo\" aria-pressed=\"false\">違う点を知らせる</button>':''}${API?'<button type=\"button\" class=\"fxbad\">不適切な内容を知らせる</button>':''}</div><div class=\"fxhint\" hidden>違うと思う行を押してください</div><div class=\"fxmsg\" aria-live=\"polite\"></div></div>")
# 事実がひとつもない試合でも、知らせる入口は出す
rep("${facts.length?`<div class=\"facts\"><div class=\"fh\">2つの記事から分かること</div>", "${facts.length||API?`<div class=\"facts\">${facts.length?'<div class=\"fh\">2つの記事から分かること</div>':''}")
# 3. 送る枠（1つの枠を、押した場所の近くに動かして使う）
rep('<div class="report" style="margin-top:10px"><span>この対戦の内容が不適切だと思ったら知らせる：</span><button type="button" data-rep="a">${esc(F[ai][0])}の記事</button><button type="button" data-rep="b">${esc(F[bi][0])}の記事</button><button type="button" data-rep="text">対戦の文面</button><span id="repmsg" aria-live="polite"></span></div>`;',
    '''  <form class="repf" id="repf" hidden novalidate>
    <div class="rhd" id="rphd"></div>
    <div class="rchips" id="rpside" hidden></div>
    <div class="rnum" id="rpnum" hidden>
      <input id="rpfix" maxlength="60" autocomplete="off" placeholder="正しい値（分かれば）" aria-label="正しい値（分かれば）">
      <input id="rpu" type="url" inputmode="url" maxlength="300" autocomplete="off" placeholder="出典のURL（分かれば）" aria-label="出典のURL（分かれば）">
      <div class="rgo"><button type="submit" class="btn small" id="rpgo">送る</button><button type="button" class="btn small rpx">やめる</button></div>
    </div>
    <div class="rbad" id="rpbad" hidden>
      <textarea id="rptx" maxlength="200" rows="2" placeholder="ひとこと（任意）" aria-label="ひとこと（任意）"></textarea>
      <div class="rlab">理由を押すと送ります</div>
      <div class="rchips"><button type="button" data-rr="fact">数字や事実が違う</button><button type="button" data-rr="dis">差別的・攻撃的</button><button type="button" data-rr="subj">扱いがふさわしくない題材</button><button type="button" data-rr="other">その他</button></div>
      <div class="rgo"><button type="button" class="btn small rpx">やめる</button></div>
    </div>
    <input id="rphp" name="website" class="rhp" tabindex="-1" autocomplete="off" aria-hidden="true">
    <div class="rerr" id="rperr" aria-live="polite"></div>
    <div class="rnote">送られるのは、この報告の内容と、続けて送られるのを防ぐための回線・ブラウザの番号（元に戻せない形に変えて保存）です。見るのは管理者だけです。</div>
  </form>`;''')
rep("""  document.querySelectorAll('[data-rep]').forEach(btn=>btn.onclick=()=>{ const kind=btn.dataset.rep;
    const tgt=kind==='a'?F[ai][0]:kind==='b'?F[bi][0]:F[ai][0]+' 対 '+F[bi][0];
    const title=(kind==='text'?'【文面】':'【記事】')+tgt;
    const body='対戦：'+F[ai][0]+' 対 '+F[bi][0]+'\\n対象：'+(kind==='text'?'実況の文面':tgt+'の記事')+'\\n\\n気になった点（任意）：\\n';
    window.open('https://github.com/y-krn/hyakka-kenten/issues/new?labels=report&title='+encodeURIComponent(title)+'&body='+encodeURIComponent(body),'_blank','noopener');
    $('#repmsg').textContent='GitHubの報告ページを開きました（GitHubのアカウントが必要です）。確認して、必要なら収録から外します。'; });""",
    r"""  { const f=$('#repf'), msg=$('#res .fxmsg'), err=$('#rperr'), bad=$('#res .fxbad'); let st=null, t0=0;
    const all=()=>document.querySelectorAll('#res .facts li[data-fi],#res .fxbad'), fb=$('#res .facts'), go=$('#res .fxgo');
    // 「違う点を知らせる」を押すと、事実の行が押せるようになる（ふだんは行に何も出さない）
    const pick=on=>{ if(!fb) return; fb.classList.toggle('pick',on); if(go){ go.textContent=on?'やめる':'違う点を知らせる'; go.setAttribute('aria-pressed',on); } fb.querySelector('.fxhint').hidden=!on;
      fb.querySelectorAll('li[data-fi]').forEach(li=>{ if(on&&!li.dataset.done){ li.tabIndex=0; li.setAttribute('role','button'); } else { li.removeAttribute('tabindex'); li.removeAttribute('role'); } }); };
    const close=()=>{ f.hidden=true; const was=st&&st.mode==='num'; st=null; all().forEach(x=>x.classList.remove('on')); if(was) pick(false); };
    if(go) go.onclick=()=>{ const on=!fb.classList.contains('pick'); if(st){ f.hidden=true; st=null; all().forEach(x=>x.classList.remove('on')); } pick(on); };
    const open=(s,btn,where)=>{ st=s; t0=Date.now(); err.textContent=''; msg.textContent=''; all().forEach(x=>x.classList.toggle('on',x===btn));
      where.after(f); f.hidden=false; $('#rpnum').hidden=s.mode!=='num'; $('#rpbad').hidden=s.mode!=='bad';
      f.querySelector('[data-rr="subj"]').hidden=s.target==='text';   // 実況の文面には「題材」は当てはまらない
      f.scrollIntoView({behavior:'smooth',block:'nearest'}); };
    // 事実の行の「違う？」：どの記事のどの事実かは、こちらで入れる
    const pickLine=btn=>{ if(!fb.classList.contains('pick')||btn.dataset.done) return; const fc=facts[+btn.dataset.fi]; if(!fc||!fc.rp) return; const rp=fc.rp;
      if(st&&st.btn===btn){ f.hidden=true; st=null; btn.classList.remove('on'); return; }
      open({mode:'num',btn,rp,side:rp.it.length===1?0:null},btn,btn.closest('ul'));
      const side=$('#rpside'), hd=$('#rphd');
      const head=()=>{ const it=st.side===null?null:rp.it[st.side]; hd.textContent=it?'「違う」と知らせる：'+it.n+'の'+(rp.k?rp.k+' ':'')+it.v:'どちらの数字が違いますか？'; };
      side.hidden=rp.it.length<2; side.innerHTML=rp.it.length<2?'':rp.it.map((it,k)=>`<button type="button" data-sd="${k}">${esc(it.n)}　${esc(it.v)}</button>`).join('');
      side.querySelectorAll('[data-sd]').forEach(b=>b.onclick=()=>{ st.side=+b.dataset.sd; side.querySelectorAll('[data-sd]').forEach(x=>x.classList.toggle('on',x===b)); err.textContent=''; head(); $('#rpfix').focus({preventScroll:true}); });
      $('#rpfix').value=''; $('#rpu').value=''; head(); };
    document.querySelectorAll('#res .facts li[data-fi]').forEach(li=>{ li.onclick=()=>pickLine(li); li.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); pickLine(li); } }; });
    // 下の「気になる点を知らせる」：どれについてかを選ぶと、理由のボタンが出る（押すと送る）
    if(bad) bad.onclick=()=>{ if(st&&st.mode==='bad'){ close(); return; } if(st) close(); pick(false);
      open({mode:'bad',btn:bad,target:null},bad,fb.querySelector('.fsrc')); const side=$('#rpside'); side.hidden=false;
      side.innerHTML=[['a',F[ai][0]+'の記事'],['b',F[bi][0]+'の記事'],['text','実況の文面']].map(([k,t])=>`<button type="button" data-tg="${k}">${esc(t)}</button>`).join('');
      side.querySelectorAll('[data-tg]').forEach(b=>b.onclick=()=>{ st.target=b.dataset.tg; side.querySelectorAll('[data-tg]').forEach(x=>x.classList.toggle('on',x===b)); f.querySelector('[data-rr="subj"]').hidden=st.target==='text'; err.textContent=''; });
      $('#rphd').textContent='どれについてですか？'; $('#rptx').value=''; };
    f.querySelectorAll('.rpx').forEach(b=>b.onclick=close);
    const send=async body=>{ const bs=f.querySelectorAll('button'); bs.forEach(b=>b.disabled=true); err.textContent='送っています…';
      await new Promise(r=>setTimeout(r,Math.max(0,900-(Date.now()-t0))));   // 開いてすぐ（機械的な送信）と見分けるため、少しだけ待つ
      try{ const r=await fetch(API+'/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,a:F[ai][1],b:F[bi][1],hp:$('#rphp').value,ms:Date.now()-t0,client:clientId()})});
        const d=await r.json().catch(()=>({}));
        if(r.ok&&d.ok){ const b=st.btn, m=st.mode; close(); const ok=d.dup?'同じ報告を受け付け済みです':'受け付けました。ありがとうございます';
          if(m==='num'){ b.dataset.done=1; b.classList.add('done'); b.insertAdjacentHTML('beforeend','<span class="fxok">　'+(d.dup?'受け付け済み':'受け付けました')+'</span>'); } else { msg.textContent=ok+'。確かめたうえで対応します。'; if(bad) bad.disabled=true; } err.textContent=''; }
        else err.textContent=d.error||'送れませんでした。時間をおいてもう一度お願いします。'; }
      catch(_){ err.textContent='送れませんでした。通信の状態を確かめてください。'; }
      bs.forEach(b=>b.disabled=false); };
    f.onsubmit=e=>{ e.preventDefault(); if(!st||st.mode!=='num') return; if(st.side===null){ err.textContent='どちらの数字かを選んでください'; return; }
      const it=st.rp.it[st.side]; send({kind:'num',reason:'fact',target:it.t===F[ai][1]?'a':'b',fact:{n:it.t,k:st.rp.k,v:it.v},fix:$('#rpfix').value,url:$('#rpu').value}); };
    f.querySelectorAll('[data-rr]').forEach(b=>b.onclick=()=>{ if(!st||st.mode!=='bad') return; const rr=b.dataset.rr, tx=$('#rptx').value.trim(); if(!st.target){ err.textContent='どれについてかを選んでください'; return; }
      if(rr==='fact'&&!tx){ err.textContent='どこが違うか、ひとこと書いてから押してください（記事の事実は「2つの記事から分かること」の「違う？」からも送れます）'; $('#rptx').focus(); return; }
      send({kind:rr==='fact'?'num':'bad',reason:rr,target:st.target,text:tx}); }); }""")
rep(".report button{all:unset;cursor:pointer;text-decoration:underline}",
    ".report button{all:unset;cursor:pointer;text-decoration:underline;padding:6px 2px}\n.report button.on{color:var(--ink);font-weight:700}.report button:disabled{opacity:.5;cursor:default}\n"
    ".facts .fxgo,.facts .fxbad{all:unset;cursor:pointer;text-decoration:underline;padding:8px 4px;margin:-8px 0 -8px 4px;white-space:nowrap}.facts .fxbad:disabled{opacity:.5;cursor:default}\n"
    ".facts .fxmsg{font-size:12px;margin-top:6px}.facts .fxmsg:empty{display:none}\n"
    ".facts .fxhint{font-size:12px;font-weight:700;margin-top:6px}\n"
    ".facts.pick li[data-fi]:not([data-done]){cursor:pointer;text-decoration:underline dashed;text-underline-offset:4px}\n"
    ".facts.pick li[data-fi].on{text-decoration:underline solid}\n"
    ".facts li .fxok{font-size:12px;opacity:.7}\n"
    ".repf{margin-top:6px;display:flex;flex-direction:column;gap:8px;padding:12px;border:1px solid var(--line);border-radius:10px;background:var(--paper);color:var(--ink)}\n"
    ".facts .repf{margin:8px 0 4px}.result .repf .btn{border-color:var(--ink);color:var(--ink);background:var(--paper)}.result .repf .btn:hover{background:var(--ink);color:var(--paper)}\n"
    ".repf .rhd{font-size:14px;font-weight:700;overflow-wrap:anywhere}\n"
    ".repf .rnum,.repf .rbad{display:flex;flex-direction:column;gap:8px}\n"
    ".repf textarea,.repf input{font:inherit;font-size:16px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--paper);color:var(--ink);box-sizing:border-box;width:100%}\n"
    ".repf textarea{resize:vertical}\n"
    ".repf .rchips{display:flex;flex-wrap:wrap;gap:8px}\n"
    ".repf .rchips button{font:inherit;font-size:14px;padding:9px 12px;border:1px solid var(--ink);border-radius:999px;background:var(--paper);color:var(--ink);cursor:pointer}\n"
    ".repf .rchips button.on{background:var(--ink);color:var(--paper)}.repf .rchips button:disabled{opacity:.5}\n"
    ".repf .rlab{font-size:12px;color:var(--muted)}\n"
    ".repf .rhp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}\n"
    ".repf .rgo{display:flex;gap:8px;align-items:center;flex-wrap:wrap}\n"
    ".repf .rerr{font-size:13px;color:var(--ink)}.repf .rerr:empty{display:none}\n"
    ".repf .rnote{font-size:11px;color:var(--muted)}\n"
    ".repf[hidden],.repf [hidden]{display:none!important}")
# 4. 違う回線の2人以上から「内容が不適切」と知らされた記事は、確かめるまで今日の一戦とランダムに出さない（サーバーの /api/holds）
rep("async function todayPair(day){ const nr=await fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).then(a=>new Set(a)).catch(()=>new Set());",
    "let HOLDS=null; function holdsGet(){ return HOLDS||(HOLDS=API?fetch(API+'/api/holds').then(r=>r.ok?r.json():{}).then(o=>Array.isArray(o.titles)?o.titles:[]).catch(()=>[]):Promise.resolve([])); }\n"
    "async function todayPair(day){ const nr=await Promise.all([fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).catch(()=>[]),holdsGet()]).then(([a,h])=>new Set([...a,...h]));")
rep("const nrP=fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).then(a=>{ NORAND=new Set(a); }).catch(()=>{});",
    "const nrP=Promise.all([fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).catch(()=>[]),holdsGet()]).then(([a,h])=>{ NORAND=new Set([...a,...h]); }).catch(()=>{});")

# ---- 58. 結果の枠を短く：勝ち方・残りHP・「能力値だけなら」の行はやめる（試合の経過と「番狂わせ」の札で分かる）。連勝中だけ残す ----
rep("""<div class="sub">${w===null?'':esc(how)+(r.kind==='比べ合い'?'':'　／　残りHP '+wHP)}${upset?`　／　能力値だけなら${an.baseW===null?'引き分けの':esc(nm(an.baseW))+'が勝つ'}組み合わせ`:''}${streak.n>=2?`　／　${esc(F[w][0])} ${streak.n}連勝中`:''}</div>""",
    """${w!==null&&streak.n>=2?`<div class="sub">${esc(F[w][0])} ${streak.n}連勝中</div>`:''}""")

# ---- 59. 訂正表で、誤った数字を「消す」こともできるように（値を null にする）。末尾の説明を実際の扱いに合わせる ----
rep("for(const [k,v] of Object.entries(fx)) if(FIXK[k]&&typeof v==='number') rec.qt[FIXK[k]]=v; } }",
    "const PN={e:'標高落とし',h:'急降下',m:'のしかかり',a:'領土拡大',p:'人海戦術',l:'全長包囲',d:'深淵送り'};\n"
    "    for(const [k,v] of Object.entries(fx)){ const q=FIXK[k]; if(!q) continue; if(typeof v==='number'&&v>0) rec.qt[q]=v; else if(v===null||typeof v==='number'){ delete rec.qt[q]; rec.f=rec.f.slice(); rec.f[7]=(rec.f[7]||[]).filter(m=>m[1]!==PN[q]); } } } }")
rep("Wikidataと日本語版の記事で数値が食い違うものは日本語版に合わせています。", "Wikidataの数値に誤りが見つかったものは、日本語版の記事などで確かめて直しています。")

# ---- 60. 自動の訂正表（data/fixa/<番号>.json）：日本語版の情報欄から確実に読めた数字に合わせる（tools/check/numcheck.mjs で作る）。手で書く訂正表（fix.json）のほうが優先 ----
#   記事ごとに必要な分だけ読む（256に分けてある）。書き方は fix.json と同じ {"記事名": {"人口": 32862000}}
rep("function register(rec){ const t=rec.f[1];", """const FXNB=256, FXA={}, FXAP={};
function fixAuto(t){ const k=fnv(t)%FXNB; return FXAP[k]||(FXAP[k]=fetch('data/fixa/'+k+'.json').then(r=>r.ok?r.json():{}).catch(()=>({})).then(o=>{ Object.assign(FXA,o); })); }
function register(rec){ const t=rec.f[1];""")
rep("{ const fx=FIX&&FIX[t]; if(fx){", "{ const fx=(FIX&&FIX[t])||FXA[t]; if(fx){")
rep("async function loadTitle(t){ await fixLoad(); t=String(t||'').trim();", "async function loadTitle(t){ t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]);")

# ---- 61. 「埋もれた」をやめる（記事を書いた人やファンにとって、見下されたように読める）。選ばれ方をそのまま書く ----
rep('<small>埋もれた記事</small>', '<small>ランダムな記事</small>')
rep('<span>Wikipediaに埋もれた記事を探して、戦わせる</span>', '<span>Wikipediaの中から、まだ知らない記事を探して、戦わせる</span>')
rep('<p class="fsub">Wikipediaのつながりから、埋もれた仲間を探す</p>', '<p class="fsub">Wikipediaのつながりから、意外な仲間を探す</p>')
s = s.replace('収録記事からくじ引きした「埋もれた記事」', '収録記事からランダムに選んだ記事')

# ---- 62. みんなの対戦数を、遊び方ごとにも数える（今日の一戦 t・あなたの代表戦 m・仲間図鑑から f。残りが自由対戦）。週間レポートに出す ----
rep("function addPlay(){ setPend(pend()+1);", """const PENDK_KEY='hk-plays-k';
function pendK(){ try{ const o=JSON.parse(localStorage.getItem(PENDK_KEY)||'{}'); return o&&typeof o==='object'?o:{}; }catch(_){ return {}; } }
function setPendK(o){ try{ localStorage.setItem(PENDK_KEY,JSON.stringify(o)); }catch(_){} }
function addPlay(){ setPend(pend()+1); { const c=current||{}, k=c.today?'t':c.orig&&c.orig.k==='mine'?'m':c.orig&&c.orig.k==='fam'?'f':''; if(k){ const o=pendK(); o[k]=(o[k]||0)+1; setPendK(o); } }""")
rep("function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API) return; const body=JSON.stringify({n,client:clientId()}); let ok=false;",
    "function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API) return; const o=pendK(), k={}; let left=n; for(const x of ['t','m','f']){ const v=Math.min(left,Math.max(0,o[x]|0)); if(v){ k[x]=v; left-=v; } }\n  const body=JSON.stringify({n,k,client:clientId()}); let ok=false;")
rep("  if(ok) setPend(pend()-n); }", "  if(ok){ setPend(pend()-n); const o2=pendK(); for(const x in k) o2[x]=Math.max(0,(o2[x]|0)-k[x]); setPendK(o2); } }")

# ---- 63. 訂正表で「職業」も直せるように（文字。null で職業そのものを出さない）。例：NMB48 は Wikidata で職業が「著作家」になっている ----
rep("    for(const [k,v] of Object.entries(fx)){ const q=FIXK[k]; if(!q) continue;",
    "    if('職業' in fx&&rec.gen){ rec.gen={...rec.gen}; if(typeof fx['職業']==='string'&&fx['職業']) rec.gen.job=fx['職業']; else delete rec.gen.job; }\n    for(const [k,v] of Object.entries(fx)){ const q=FIXK[k]; if(!q) continue;")

# ---- 64. 自動の訂正表の「主要作品」：作品の記事がよく読まれている順に選び直した先頭2件で、Wikidata の登録順の2件を置き換える。手の訂正表とは項目ごとに合わせる ----
rep("{ const fx=(FIX&&FIX[t])||FXA[t]; if(fx){", "{ const fx=(FIX&&FIX[t])||FXA[t]?{...(FXA[t]||{}),...((FIX&&FIX[t])||{})}:null; if(fx){")
rep("    if('職業' in fx&&rec.gen){", "    if(Array.isArray(fx['主要作品'])&&fx['主要作品'].length){ rec.ext=(rec.ext||[]).map(e=>e[0]==='P800'?[e[0],e[1],fx['主要作品']]:e); }\n    if('職業' in fx&&rec.gen){")

# ---- 65. 王者の殿堂（防衛5回以上の王者を称える。記録と歴代王者も）----
rep("#throne .champ{", "#throne .hallgo{margin-top:6px}\n.hl-sub{font-size:12px;color:var(--muted);line-height:1.5}\n.hl-sec{padding:12px 16px 4px}.hl-sec h4{margin:0 0 8px;font-size:13px;letter-spacing:.08em;color:var(--muted);font-weight:700}\n.hl-plq{border:1px solid var(--line);border-left:4px solid var(--hl);border-radius:10px;padding:10px 12px;margin:0 0 10px;background:var(--bg)}\n.hl-plq .nm{font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.25;overflow-wrap:anywhere}\n.hl-plq .sub{font-size:12px;color:var(--muted)}\n.hl-plq .lk{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:6px;font-size:13px}\n.hl-rec{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;font-size:14px;margin:0}\n.hl-rec dt{color:var(--muted);font-size:12px;padding-top:2px}.hl-rec dd{margin:0;overflow-wrap:anywhere}\n.hl-his{margin:0;padding-left:2.6em;list-style:decimal;font-size:14px}.hl-his li{margin:2px 0}.hl-his .who{font-size:12px;color:var(--muted)}\n.hl-none{font-size:13px;color:var(--muted);margin:0 0 10px}\n.hl-plq.leg{border:3px solid #c9a227;padding:14px 14px 12px;background:linear-gradient(135deg,rgba(255,215,64,.55),rgba(201,162,39,.22) 60%,rgba(255,236,150,.45));box-shadow:0 0 0 1px rgba(201,162,39,.35),0 6px 22px rgba(201,162,39,.35)}\n.hl-plq.leg .nm{font-size:28px}\n.hl-plq.leg .sub{color:var(--ink)}\n.hl-sec h4.leg{color:#a8841a;font-size:14px}\n.hl-plq .bdg{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;padding:1px 8px;border-radius:99px;margin-right:6px;background:var(--hl);color:var(--hl-ink)}\n#throne .champ{")
rep("""  <details class="thx" id="thx\"""", """  <div class="hallgo"><button type="button" class="btn small" id="hallopen">王者の殿堂 ▶</button></div>
  <details class="thx" id="thx\"""")
rep("  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; });", "  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; }); $('#hallopen').onclick=()=>openHall();")
rep("// 記録された挑戦を、その場で再生する", r"""// 王者の殿堂：防衛5回以上の王者を称える札と、記録、歴代王者
const HALL_MIN=5, HALL_LEG=10;   // 防衛5回で殿堂入り、10回で伝説の王者
const span=(a,b)=>{ const m=Math.max(0,Math.round((new Date(b)-new Date(a))/60000)); if(m<1) return '1分未満'; if(m<60) return m+'分'; const h=Math.floor(m/60); if(h<24) return h+'時間'+(m%60?m%60+'分':''); const d=Math.floor(h/24); return d+'日'+(h%24?h%24+'時間':''); };
const ymd=s=>{ try{ const d=new Date(s); return d.getFullYear()+'/'+(d.getMonth()+1)+'/'+d.getDate(); }catch(_){ return ''; } };
async function openHall(){ const dlg=$('#famdlg'); if(!dlg) return; let d;
  try{ d=await fetch(API+'/api/hall').then(r=>r.json()); }catch(_){ d=null; } if(!d||!d.reigns) return;
  const R=d.reigns, cur=R.find(x=>!x.ended_at), end=x=>x.ended_at||d.now;
  const rp=(id,t)=>id?`<a class="rp" href="?c=${id}" data-c="${id}">${t}</a>`:'';
  const nm=x=>`<b>${esc(x.display)}</b>`;
  const fame=R.filter(x=>x.defenses>=HALL_MIN&&x.defenses<HALL_LEG).sort((a,b)=>b.defenses-a.defenses||a.id-b.id), leg=R.filter(x=>x.defenses>=HALL_LEG).sort((a,b)=>b.defenses-a.defenses||a.id-b.id);
  const plq=x=>`<div class="hl-plq${x.defenses>=HALL_LEG?' leg':''}"><div class="sub">${x.defenses>=HALL_LEG?'<span class="bdg">👑 伝説の王者</span>':''}第${x.id}代王者${x.ended_at?'':'・在位中'}</div><div class="nm">${esc(x.display)}</div>
    <div class="sub">防衛 <b>${x.defenses}</b>回 ／ 在位 ${esc(span(x.started_at,end(x)))}（${esc(ymd(x.started_at))}〜${x.ended_at?esc(ymd(x.ended_at)):''}） ／ 王座を取った人：${esc(x.holder)}</div>
    <div class="lk">${rp(x.cid,'王座を取った試合 ▶')}${x.ended_by?(x.lostcid?rp(x.lostcid,esc(x.ended_by)+'に敗れた試合 ▶'):'<span>'+esc(x.ended_by)+'に敗れる</span>'):''}</div></div>`;
  const best=[...R].sort((a,b)=>b.defenses-a.defenses||a.id-b.id)[0];
  const long=[...R].sort((a,b)=>(new Date(end(b))-new Date(b.started_at))-(new Date(end(a))-new Date(a.started_at))||a.id-b.id)[0];
  const k=d.killer&&d.killer[0], mo=d.most&&d.most[0];
  const rec=[best&&best.defenses>0?['最多防衛',`${nm(best)} ${best.defenses}回`]:null,
    long?['最長在位',`${nm(long)} ${esc(span(long.started_at,end(long)))}${long.ended_at?'':'（在位中）'}`]:null,
    k&&k.n>1?['王者キラー',`<b>${esc(k.display)}</b> ${k.n}代の王者を倒す`]:null,
    mo&&mo.n>0?['最も挑まれた王者',`<b>${esc(mo.display)}</b> ${mo.n}回の挑戦を受ける`]:null].filter(Boolean);
  const left=cur?(cur.defenses<HALL_MIN?HALL_MIN:HALL_LEG)-cur.defenses:0;
  dlg.setAttribute('aria-label','王者の殿堂');
  dlg.innerHTML=`<div class="fhead"><div><h3>王者の殿堂</h3><div class="hl-sub">防衛${HALL_MIN}回で殿堂入り🏛、${HALL_LEG}回で伝説の王者👑</div></div><button type="button" class="btn small" id="famx" autofocus>閉じる</button></div>
  ${leg.length?`<div class="hl-sec"><h4 class="leg">👑 伝説の王者</h4>${leg.map(plq).join('')}</div>`:''}<div class="hl-sec"><h4>🏛 殿堂入り</h4>${fame.map(plq).join('')||`<p class="hl-none">${leg.length?'防衛5〜9回の王者はいません。':'まだ殿堂入りした王者はいません。'}</p>`}
    ${cur&&left>0?`<p class="hl-none">いまの王者 <b>${esc(cur.display)}</b> は、あと${left}回防衛すれば${cur.defenses<HALL_MIN?'殿堂入り':'伝説の王者'}。</p>`:''}</div>
  ${rec.length?`<div class="hl-sec"><h4>記録</h4><dl class="hl-rec">${rec.map(([a,b])=>`<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl></div>`:''}
  <div class="hl-sec"><h4>歴代王者</h4><ol class="hl-his">${R.map(x=>`<li value="${x.id}">${x.cid?rp(x.cid,nm(x)):nm(x)}${x.defenses>=HALL_LEG?' 👑':x.defenses>=HALL_MIN?' 🏛':''} <span class="who">防衛${x.defenses}回・${esc(span(x.started_at,end(x)))}${x.ended_at?'':'・在位中'}${x.ended_by?' ／ '+(x.lostcid?rp(x.lostcid,esc(x.ended_by)+'に敗れる'):esc(x.ended_by)+'に敗れる'):''}</span></li>`).join('')}</ol></div>
  <div class="fnote">試合の名前を押すと、その試合を見られます。🏛は殿堂入り、👑は伝説の王者です。</div>`;
  $('#famx').onclick=()=>dlg.close();
  dlg.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); dlg.close(); replayChallenge(+a.dataset.c); });
  if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }
// 記録された挑戦を、その場で再生する""")
rep("if(new URLSearchParams(location.search).has('me')) openMine();", "if(new URLSearchParams(location.search).has('me')) openMine(); if(new URLSearchParams(location.search).has('hall')) openHall();")

# ---- 66. 王座戦の欄から「最長防衛ランキング」「歴代王者」を外す（王者の殿堂にまとめた）----
rep_span("  <details><summary>最長防衛ランキング</summary>", "</ol></details></details>`;", "</details>`;")

# ---- 67. 対戦に戻す一覧（data/unhold.json）：「確認中」（保留）の記事のうち、確かめて問題ないものを対戦に戻す ----
#   {"記事": {"記事名": "確かめた理由（日付）"}, "理由": {"保留の理由（年の括弧を除く）": "確かめた理由（日付）"}}
rep("let FIX=null, FIXP=null;", "let FIX=null, FIXP=null, UNH=null;")
rep("function fixLoad(){ if(FIX) return Promise.resolve(); return FIXP||(FIXP=fetch('data/fix.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).then(o=>{ FIX=o||{}; }).catch(()=>{ FIX={}; })); }",
    "function fixLoad(){ if(FIX) return Promise.resolve(); return FIXP||(FIXP=Promise.all([fetch('data/fix.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({})),fetch('data/unhold.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({}))]).then(([o,u])=>{ UNH=u||{}; FIX=o||{}; })); }\nconst unheld=(t,why)=>!!UNH&&(!!(UNH['記事']||{})[t]||!!(UNH['理由']||{})[String(why).replace(/（[^（）]*年[^（）]*）$/,'')]);   // 確かめて対戦に戻した記事")
rep("function register(rec){ const t=rec.f[1];", "function register(rec){ const t=rec.f[1]; if(rec.hold&&unheld(t,rec.hold)){ rec={...rec}; delete rec.hold; }")

# ---- 68. 世界観をボクシング・プロレスにそろえる（大相撲・柔道の言葉を言い換える）----
def repall(a, b):
    global s
    assert a in s, a[:60]
    s = s.replace(a, b)
# 今日の一戦の予想成績：星取表 → 戦績表、番付 → ボクサーの格付け
repall("// 的中の記録は、大相撲の星取表にならう（当たり○・外れ●・予想なしの観戦は□・来なかった日は「や」）。番付は今月の勝ち星で決まる",
       "// 的中の記録は、ボクサーの戦績表にならう（当たり○・外れ●・予想なしの観戦は□・来なかった日は「－」）。格付けは今月の当たりの数で決まる")
repall("const BANZUKE=[[27,'横綱'],[24,'大関'],[21,'関脇'],[18,'小結'],[15,'前頭'],[12,'十両'],[9,'幕下'],[6,'三段目'],[3,'序二段'],[0,'序ノ口']];",
       "const BANZUKE=[[27,'世界王者'],[24,'世界ランカー'],[21,'東洋太平洋王者'],[18,'日本王者'],[15,'日本ランカー'],[12,'A級ボクサー'],[9,'B級ボクサー'],[6,'C級ボクサー'],[3,'プロテスト合格'],[0,'練習生']];")
repall("else if(d<today&&d>=d0){ mk='や'; c='y'; Y++; }", "else if(d<today&&d>=d0){ mk='－'; c='y'; Y++; }")
repall('<span class="dn">${KANJI(d)}</span>', '<span class="dn">${d}</span>')
repall("<summary>星取表　${MON[m]}月場所 ${KANJI(W)}勝${KANJI(L)}敗・${rank}</summary>", "<summary>戦績表　${m}月 ${W}勝${L}敗・${rank}</summary>")
repall('<div class="hh"><div class="ht">百科拳典<br><b>${MON[m]}月場所</b></div><div class="hr">今場所の番付<b>${rank}</b></div></div>',
       '<div class="hh"><div class="ht">百科拳典 予想戦績<br><b>${m}月</b></div><div class="hr">今月の格付け<b>${rank}</b></div></div>')
repall('<div class="hf"><b>${KANJI(W)}勝${KANJI(L)}敗</b>${Y?`<span>${KANJI(Y)}休</span>`:\'\'}${K?`<span>観戦のみ ${KANJI(K)}</span>`:\'\'}</div>',
       '<div class="hf"><b>${W}勝${L}敗</b>${Y?`<span>欠場 ${Y}</span>`:\'\'}${K?`<span>観戦のみ ${K}</span>`:\'\'}</div>')
repall("${kachi?'<div class=\"seal\">勝ち<br>越し</div>':''}", "${kachi?'<div class=\"seal\">好調</div>':''}")
repall("○当たり　●外れ　□予想なしで観戦　や休場（来なかった日）　番付は今月の当たりの数で上がります", "○当たり　●外れ　□予想なしで観戦　－欠場（来なかった日）　格付けは今月の当たりの数で上がります")
repall("今日の一戦の星取表へ", "今日の一戦の戦績表へ")
# 戦績表の見た目：明朝体・二重線（番付表ふう）→ ゴシック体・太い枠と黒い見出し帯（試合ポスターふう）
repall("#today .hoshi{position:relative;margin-top:8px;border:3px double var(--ink);padding:12px 10px 10px;font-family:'Hiragino Mincho ProN','Yu Mincho','Noto Serif JP',serif;background:var(--paper)}",
       "#today .hoshi{position:relative;margin-top:8px;border:3px solid var(--ink);border-radius:6px;padding:0 10px 10px;background:var(--paper);overflow:hidden}")
repall("#today .hh{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid var(--ink);padding-bottom:6px;margin-bottom:8px}",
       "#today .hh{display:flex;justify-content:space-between;align-items:flex-end;background:var(--ink);color:var(--paper);margin:0 -10px 10px;padding:8px 12px}")
repall("#today .ht b{font-size:22px;letter-spacing:.15em}", "#today .ht b{font-family:var(--f-display);font-weight:400;font-size:22px;letter-spacing:.05em}")
repall("#today .hr b{font-size:24px;letter-spacing:.1em}", "#today .hr b{font-family:var(--f-display);font-weight:400;font-size:20px;letter-spacing:.02em;color:var(--hl)}")
repall("#today .hf b{font-size:24px;letter-spacing:.1em}", "#today .hf b{font-family:var(--f-display);font-weight:400;font-size:24px;letter-spacing:.05em}")
# 比べ合い（数字勝負）：「全三番勝負・第一番・旗・審判団」→ プロレスの「3本勝負・1本目」と、ボクシングのジャッジ
repall("全{n}番勝負。数字の大きいほうが一本を取る。", "{n}本勝負。数字の大きいほうが1本を取る。")
repall("全{n}番勝負。勝敗は、すでにWikipediaに書いてある。", "{n}本勝負。勝敗は、すでにWikipediaに書いてある。")
repall("第{k}番、", "{k}本目、")
repall("どれだけ読まれたかで殴る、最も現代的な一番。", "どれだけ読まれたかで殴る、最も現代的な1本。")
repall("わずかな差で{W}に旗。", "わずかな差で{W}の手が上がる。")
repall("審判団、協議の末、{W}に旗。", "ジャッジ陣、協議の末、{W}の手を挙げる。")
repall("旗が上がる。{W}。", "レフェリーが{W}の手を挙げる。")
repall("lab:RLAB[x.k],k:KANJI[k]};", "lab:RLAB[x.k],k:k+1};")
repall("{W}の一本。", "{W}の1本。")
repall("{W}、一本。", "{W}、1本。")
repall("{W}、辛くも一本。", "{W}、辛くも1本。")
repall("一本も取れませんでした。", "1本も取れませんでした。")
repall("審判団", "ジャッジ陣")
repall("審判も困っています", "ジャッジも困っています")
repall("決まり手は【{lm}】。", "フィニッシュは【{lm}】。")
repall("両者が同じ土俵に上がる日は来ないはずだった。", "両者が同じリングに上がる日は来ないはずだった。")
# 自由対戦の青・赤は、ボクシングのコーナーの呼び方に
repall("aria-pressed=\"false\">青へ</button>", "aria-pressed=\"false\">青コーナーへ</button>")
repall("aria-pressed=\"false\">赤へ</button>", "aria-pressed=\"false\">赤コーナーへ</button>")
repall("x.textContent=(+x.dataset.s===0?'青':'赤')+(on?'に決定':'へ');", "x.textContent=(+x.dataset.s===0?'青コーナー':'赤コーナー')+(on?'に決定':'へ');")
repall("textContent='青：'+(FP[0]?FP[0].n:'未選択');", "textContent='青コーナー：'+(FP[0]?FP[0].n:'未選択');")
repall("textContent='赤：'+(FP[1]?FP[1].n:'未選択');", "textContent='赤コーナー：'+(FP[1]?FP[1].n:'未選択');")

# ---- 69. 遊びやすさの見直し（2026-11-06 にスマホで遊んで見つけた点）----
# 自由対戦の最初の組み合わせは、よく読まれている記事から（初めての人が知らない記事2つで戸惑わないように）。「おまかせで組む」はこれまでどおり半分は全記事から
repall("async function rnd(ex){ for(let k=0;k<12;k++){ let t;\n    if(Math.random()<0.5&&POPULAR.length)", "async function rnd(ex,pop){ for(let k=0;k<12;k++){ let t;\n    if((pop||Math.random()<0.5)&&POPULAR.length)")
repall("const [x,y]=await Promise.all([rnd([]),rnd([])]);", "const [x,y]=await Promise.all([rnd([],1),rnd([],1)]);")
repall("sel[0]=NORAND.has(F[x][1])?await rnd([y]):x; sel[1]=(y===sel[0]||NORAND.has(F[y][1]))?await rnd([sel[0]]):y;", "sel[0]=NORAND.has(F[x][1])?await rnd([y],1):x; sel[1]=(y===sel[0]||NORAND.has(F[y][1]))?await rnd([sel[0]],1):y;")
# 今日の一戦：記事の名前の下に、何の記事かを1行で（Wikipedia の記事の冒頭から。読み込めないときはカテゴリ）
repall('<b>${esc(nm(a))}</b><small>${esc(kind(a))}</small>', '<b>${esc(nm(a))}</b><small class="tdk" id="tdka">${esc(TDH[F[a][1]]||kind(a)||cats(a))}</small>')
repall('<b>${esc(nm(b))}</b><small>${esc(kind(b))}</small>', '<b>${esc(nm(b))}</b><small class="tdk" id="tdkb">${esc(TDH[F[b][1]]||kind(b)||cats(b))}</small>')
repall("const kind=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; };", "const kind=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; }; const cats=i=>((GEN[i]||{}).cc||[]).slice(0,2).join('・');")
repall("${act}${Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`;\n", "${act}${Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`;\n  tdHint(a,'#tdka'); tdHint(b,'#tdkb');\n")
repall("function tdCal(o){", r"""const TDH={};   // 今日の一戦の記事の、ひとこと説明（記事名 → 文）
async function tdHint(i,sel){ const t=F[i][1]; let h=TDH[t];
  if(!h){ try{ const d=await fetch('https://ja.wikipedia.org/api/rest_v1/page/summary/'+encodeURIComponent(t.replace(/ /g,'_')),{headers:{'Api-User-Agent':'hyakka-kenten (+https://github.com/y-krn)'}}).then(r=>r.ok?r.json():null); if(!d) return;
      h=(d.description||'').trim();   // 短い説明（Wikidata）。なければ記事の冒頭の一文（日本語版Wikipedia・CC BY-SA 4.0。記事へのリンクとページ下の注記で出どころを示す）
      if(!h&&d.extract){ h=d.extract.replace(/（[^（）]*）|\([^()]*\)/g,'').split('。')[0]; h=h.replace(/^.{1,40}?(とは|は)、/,''); }
      h=h.trim(); if(!h) return; if(h.length>42) h=h.slice(0,40)+'…'; TDH[t]=h; }catch(_){ return; } }
  const e=$(sel); if(e) e.innerHTML='<a href="https://ja.wikipedia.org/wiki/'+encodeURIComponent(t.replace(/ /g,'_'))+'" target="_blank" rel="noopener">'+esc(h)+'</a>'; }
function tdCal(o){""")
repall(".tdvs b{font-size:20px;line-height:1.3;overflow-wrap:anywhere}", ".tdvs b{font-size:20px;line-height:1.3;overflow-wrap:anywhere;word-break:auto-phrase;text-wrap:balance}\n.tdvs .tdk{line-height:1.4}\n.tdvs .tdk a{color:inherit;text-decoration:underline dotted;text-underline-offset:2px}\n.tdbtn .btn{word-break:auto-phrase;text-wrap:balance}")
# 観戦中は、新しい実況に合わせて画面を送る（自分でスクロールしたら、それ以降は送らない）
repall("items[k].classList.remove('hide'); items[k].classList.add('pop'); setHP(k); k++;", "items[k].classList.remove('hide'); items[k].classList.add('pop'); setHP(k); if(follow&&k) items[k].scrollIntoView({block:'nearest',behavior:'smooth'}); k++;")
repall("const reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;", "const reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;\n  let follow=true; const unf=()=>{ follow=false; }; ['wheel','touchmove','keydown'].forEach(ev=>addEventListener(ev,unf,{once:true,passive:true}));")
# 決着したら、得点板を画面の上に張り付けない（結果・共有を読むときの邪魔になる）
repall(".sb{display:flex;flex-direction:column;gap:4px;min-width:0}", ".scoreboard.done{position:relative}\n.sb{display:flex;flex-direction:column;gap:4px;min-width:0}")
repall("Wikidataの数値に誤りが見つかったものは、日本語版の記事などで確かめて直しています。</span>", "Wikidataの数値に誤りが見つかったものは、日本語版の記事などで確かめて直しています。今日の一戦の記事のひとこと説明は、日本語版Wikipediaの記事の冒頭などから引いています（CC BY-SA 4.0、説明を押すと元の記事が開きます）。</span>")
# 戦績表の「好調」：和風のはんこ（表に重なる）をやめて、勝敗の横にチャンピオンベルトふうの帯
repall("<div class=\"hf\"><b>${W}勝${L}敗</b>${Y?", "<div class=\"hf\"><b>${W}勝${L}敗</b>${kachi?'<em class=\"belt\">好調</em>':''}${Y?")
repall("\n    ${kachi?'<div class=\"seal\">好調</div>':''}", "")
repall("#today .seal{position:absolute;right:10px;bottom:34px;color:#c0392b;border:3px solid #c0392b;border-radius:50%;width:70px;height:70px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:15px;line-height:1.15;font-weight:700;transform:rotate(-14deg);opacity:.85;background:color-mix(in srgb,var(--paper) 70%,transparent)}",
       "#today .belt{align-self:center;font-style:normal;font-family:var(--f-display);font-weight:400;font-size:14px;letter-spacing:.12em;color:#1b1b1b;background:linear-gradient(180deg,#ffe36b,#f2c230);border:2px solid #1b1b1b;border-radius:4px;padding:3px 14px;box-shadow:inset 0 0 0 2px rgba(255,255,255,.55)}")
# 代表戦：誕生日がきょうなら、相手も同じ誕生日なので、そう書く
repall('<div class="mb"><small>きょう${td.m}月${td.d}日生まれ</small>', '<div class="mb"><small>${+v.m===td.m&&+v.d===td.d?\'もう一人の\':\'きょう\'}${td.m}月${td.d}日生まれ</small>')
repall("。きょう${td.m}月${td.d}日生まれの${ST.opp.n}と対決！", "。${+ST.v.m===td.m&&+ST.v.d===td.d?'同じ':'きょう'}${td.m}月${td.d}日生まれの${ST.opp.n}と対決！")

# ---- 70. 「数えない」印：動作確認に使うブラウザで、アクセス解析と利用回数に数えない ----
#   URL に ?nostat=1 を付けて一度開くと、そのブラウザに印が残る（?nostat=0 で外す）。印があるときは、Cloudflare Web Analytics を読み込まず、利用回数（/api/plays）も送らない
repall("<script>\n/* ---------- 記事データ：必要になった記事だけを読み込む ---------- */", "<script>\nconst NOSTAT=(()=>{ try{ const q=new URLSearchParams(location.search).get('nostat'); if(q==='1') localStorage.setItem('hk-nostat','1'); if(q==='0') localStorage.removeItem('hk-nostat'); return localStorage.getItem('hk-nostat')==='1'; }catch(_){ return false; } })();   // 動作確認に使うブラウザは数えない\n/* ---------- 記事データ：必要になった記事だけを読み込む ---------- */")
repall("function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API) return;", "function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API||NOSTAT) return;")
repall("""<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "92aaad9660e1433f8d518c17a8ac2512"}'></script><!-- End Cloudflare Web Analytics -->""",
       """<!-- Cloudflare Web Analytics（「数えない」印のあるブラウザでは読み込まない） --><script>if(!NOSTAT){ const s=document.createElement('script'); s.type='module'; s.src='https://static.cloudflareinsights.com/beacon.min.js'; s.setAttribute('data-cf-beacon','{"token": "92aaad9660e1433f8d518c17a8ac2512"}'); document.body.appendChild(s); }</script><!-- End Cloudflare Web Analytics -->""")

# ---- 71. 記事カードの「配慮：存命人物」などの札を出さない（遊ぶ人には役に立たず、「配慮」の言葉で誤解を招くため。文面を控えめにする仕組みはそのまま）----
repall("\n  ${f[5]==='配慮'?`<div><span class=\"chip\">配慮：${esc(f[6].replace(/：.*/,''))}</span></div>`:''}", "")

# ---- 72. 同じ表示名どうしの対戦（「冬将軍」と「冬将軍 (曲)」など）は、括弧つきの記事名で見分けられるようにする ----
repall("function simulate(ai,bi,opt={}){\n", "// 表示名が同じ2記事は、記事名（括弧の説明つき）で表示する（この端末で開いている間ずっと）\nfunction disamb(a,b){ if(a!==null&&b!==null&&a!==b&&F[a]&&F[b]&&F[a][0]===F[b][0]){ F[a][0]=F[a][1]; F[b][0]=F[b][1]; } }\nfunction simulate(ai,bi,opt={}){ disamb(ai,bi);\n")
repall("function updateFight(){ ", "function updateFight(){ if(sel[0]!==null&&sel[1]!==null&&F[sel[0]]&&F[sel[1]]&&F[sel[0]][0]===F[sel[1]][0]){ disamb(sel[0],sel[1]); renderPick(0); renderPick(1); }\n  ")

# ---- 73. 王座戦：結果（防衛・新王者など）は、試合を見終わってから出す。試合の途中に王座の欄で結果が分かってしまわないように ----
repall("let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true;", "let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;   // TH_HOLD：試合のあとに出す結果 {msg, at}")
repall("async function refreshThrone(){ if(!API||document.hidden||!THRONE) return;", "async function refreshThrone(){ if(!API||document.hidden||!THRONE) return; if(TH_HOLD&&Date.now()-TH_HOLD.at<300000) return; /* 試合中は王座の欄を変えない（5分たったら戻す） */")
repall("  await loadThrone(msg);\n  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}; await kbClosed(); startBattle([a,b]); } }catch(_){} }",
       "  let shown=false; m.className='msg'; m.textContent='試合開始。結果は、試合のあとでここに出ます。';\n  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ TH_HOLD={msg,at:Date.now()}; MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}; await kbClosed(); startBattle([a,b]); shown=true; } }catch(_){}\n  if(!shown){ TH_HOLD=null; await loadThrone(msg); } }")
repall("  if(!current||current.shown) return; current.shown=true;", "  if(!current||current.shown) return; current.shown=true; if(current.mode&&TH_HOLD){ const h=TH_HOLD.msg; TH_HOLD=null; setTimeout(()=>loadThrone(h),0); } /* 王座戦の結果は、ここで王座の欄に出す */")

# ---- 74. 共有URL（?a=…&b=…）で開いた対戦は、片方がいまの王者でも、そのまま観戦できるようにする（投稿したトーナメントの試合などが、あとで王者になった記事のせいで見られなくなっていた）----
#   王座は動かない観戦だけ。王者を自由対戦の欄で選べないのは、いままでどおり
repall("    else if(isChamp(i)) why[s]='「'+t+'」はいまの王者なので自由対戦に出せません。別の記事にしました';\n", "")
repall("  if(!why[0]&&!why[1]) startBattle(); return true; }",
       "  if(!why[0]&&!why[1]){ const ch=isChamp(sel[0])||isChamp(sel[1]); startBattle(ch?[sel[0],sel[1]]:undefined);   // 王者が出ている共有の対戦も、観戦はできる\n    if(ch) for(const s of [0,1]) if(isChamp(sel[s])){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n) n.textContent='いまの王者です。共有された対戦の観戦だけで、王座は動きません'; } }\n  return true; }")

# ---- 75. 百科ダンジョン。記事のリンクをたどり、扉の先の記事と殴り合って、何階まで潜れるかに挑む ----
#   扉は、いまいる記事のリンク先から3つ（日付とその記事から決まるので、同じ日なら誰でも同じ扉）。勝てば扉の先へ進み、倒した記事に乗り換えることもできる。負けたら終わり
repall('  <section id="setup" class="card" style="padding:16px;display:flex;flex-direction:column;gap:14px">',
  '''  <section id="dg" class="card" style="padding:16px;display:flex;flex-direction:column;gap:12px">
    <div class="sechead"><h2>百科ダンジョン</h2><span>リンクの扉をくぐって、どこまで潜れるか</span></div>
    <div id="dgbox" class="dgbox" aria-live="polite">準備しています…</div>
  </section>

  <section id="setup" class="card" style="padding:16px;display:flex;flex-direction:column;gap:14px">''')
repall("input,select,textarea{font-size:16px!important}", "input,select,textarea{font-size:16px!important}#dg .dgbox{display:flex;flex-direction:column;gap:10px}#dg .dgst{font-size:13px;color:var(--muted);line-height:1.6}#dg .dgst b{color:var(--ink)}#dg .dgq{font-weight:700}#dg .dgn{font-size:11px;font-weight:700;color:var(--muted);margin-right:2px}#dg .dgfl{font-size:22px;font-weight:800;color:var(--ink)}#dg .dgin{width:100%;box-sizing:border-box}#dg .dgpair{display:grid;grid-template-columns:1fr 1fr;gap:8px}#dg .dgpair .btn{box-sizing:border-box}#dg .dgsub{display:flex;gap:8px}#dg .dgres .dgc{display:block;margin-top:2px}#dg .dgdoors{display:flex;flex-direction:column;gap:8px}#dg #dgpin{width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid var(--line);border-radius:8px}#dg .dgd{justify-content:flex-start;text-align:left;white-space:normal;line-height:1.5;padding:10px 12px}#dg .dgc{font-size:12px;font-weight:normal;color:var(--muted)}#dg .dgres{border:1px solid var(--line);border-radius:10px;padding:10px 12px;line-height:1.6}#dg .dgres.lose{border-color:var(--red,#c33)}#dg .dgpath{font-size:13px;line-height:1.7}#dg .dgshare{white-space:pre-wrap;font-size:13px;background:var(--bg);border:1px dashed var(--line);border-radius:8px;padding:8px 10px}")
_dg = r"""
// ---- 百科ダンジョン（試作） ----
let DG=null;   // {day, me（自分の選手）, pos（いまいる記事）, floor, path:[{t, ev}], seen:Set}
// 扉に出さない記事：年・日付・一覧と、どこからでもつながる大きすぎる記事
const DG_NG=/^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国/;
const DGE={start:'🏁',win:'⚔️',switch:'🔁',draw:'🤝',lose:'💀'};
async function dgLinks(t){ const out=[]; let cont={};
  for(let k=0;k<3;k++){ const j=await fetch('https://ja.wikipedia.org/w/api.php?'+new URLSearchParams({format:'json',origin:'*',action:'query',prop:'links',titles:t,plnamespace:0,pllimit:'max',redirects:1,...cont})).then(r=>r.json()).catch(()=>null);
    if(!j){ if(k===0) throw new Error('links'); break; }   // 最初の問い合わせに失敗したら、扉を出せないものとして知らせる
    for(const p of Object.values((j.query||{}).pages||{})) for(const l of (p.links||[])) out.push(l.title);
    if(!j.continue) break; cont=j.continue; }
  return out; }
// 扉：いまいる記事のリンク先から、収録している記事を3つ（順番は日付と記事名で決まる）
// 扉：いまいる記事のリンク先から3つ（並びは日付と記事名で決まる）。必ず勝てる扉（引き分けを含む）を混ぜる
//   1〜3階は3つのうち2つ、4階からは1つが勝てる扉。どれが勝てる扉かは見せない。リンク先に勝てる記事がなければ、そのまま出す
async function dgDoors(){ const here=F[DG.pos][1], me=DG.me, L=[...new Set(await dgLinks(here))].filter(t=>!DG_NG.test(t)&&!DG.seen.has(t));
  const order=L.map(t=>[t,hash('dg/'+DG.day+'/'+here+'/'+t)]).sort((a,b)=>a[1]-b[1]).map(x=>x[0]);
  const wantW=DG.floor<=3?2:1, W=[], X=[], seen=new Set();
  for(let k=0;k<order.length&&k<36&&(W.length<wantW||X.length<3-wantW);k+=12){   // 12件ずつまとめて読み、36件までで打ち切る（待ち時間を抑える）
    const ids=await Promise.all(order.slice(k,k+12).map(t=>loadTitle(t).catch(()=>-1)));
    for(const i of ids){ if(i<0||BLOCK.has(i)||isChamp(i)||i===me||seen.has(i)||NORAND.has(F[i][1])) continue; seen.add(i);   // 性的な内容の記事（data/norand.json）は扉に出さない
      const w=analyze(me,i,true).r.w; if(w!==i){ if(W.length<wantW) W.push(i); } else if(X.length<3-wantW) X.push(i); } }
  let out=[...W,...X]; for(const i of seen){ if(out.length>=3) break; if(!out.includes(i)) out.push(i); }   // 足りなければ、見つかった順に足す
  return out.slice(0,3).sort((a,b)=>hash('dg-door/'+DG.day+'/'+F[a][1])-hash('dg-door/'+DG.day+'/'+F[b][1])); }
// 扉の手がかり：分類と、その記事らしい事実を1つだけ（数値の能力は出さない。知識で読む余地を残す）
const dgClue=i=>{ const c=(CL[i]||[])[1], m=(POOL[i]||[]).find(m=>m[3]&&/：/.test(m[3])&&!/^(Wikidataでの分類|別名)/.test(m[3])&&m[0]!=='NAME'&&m[0]!=='SENIORITY'&&!/マウント|長文|リンク|注目|カテゴリ|見出し|画像|名前/.test(m[1])); const fact=m?m[3]:''; return `<span class="dgc">${[c,fact].filter(Boolean).map(esc).join('｜')}</span>`; };
// 道のり：くぐった扉ごとに階の番号を付ける（🏁入口 → 1階 🤝… → 2階 ⚔️… → 3階 💀…）
const dgPath=path=>path.map((p,k)=>`${k?`<span class="dgn">${k}階</span>`:''}${DGE[p.ev]}${esc(p.t)}`).join(' → ');
// 結果の一言：負けたら「3階で力尽きた」、やめたら「3階で引き返した」（階は、くぐった扉の数で数える）
const dgLine=(path,end)=>{ const n=path.length-1; if(end==='lose'||(!end&&path[n].ev==='lose')) return n+'階で力尽きた'; return (n+1)+'階で'+(end==='dead'?'行き止まり':'引き返した'); };
const dgHead=()=>`<div class="dgfl">${DG.floor}階</div><div>あなた：<b>${esc(F[DG.me][0])}</b>　${dgClue(DG.me)}</div><div class="dgpath">${dgPath(DG.path)}</div>`;
// 今日の挑戦は1日1回。記録は hk-dg {day, deep, path, done}。途中で離れたら、そこまでで終わり
const dgRec=()=>{ try{ const o=JSON.parse(localStorage.getItem('hk-dg')||'{}'); return o.day===jstDay()&&Array.isArray(o.path)&&o.path.length>1?o:null; }catch(_){ return null; } };   // 最初の試作の記録（{day, best}）は読まない
function dgSave(done,end){ if(!DG||DG.practice) return; const deep=DG.path.filter(p=>p.ev==='win'||p.ev==='switch'||p.ev==='draw').length; try{ localStorage.setItem('hk-dg',JSON.stringify({day:DG.day,deep,path:DG.path,done:!!done,end:end||''})); }catch(_){} }
function dgShare(day,path,end){ const md=day.slice(5).replace('-','/').replace(/^0/,''); return `百科ダンジョン ${md}\n${path[0].t}から潜って ${dgLine(path,end)}\n${path.map(p=>DGE[p.ev]).join('')}\n${path.map(p=>p.t).join(' → ')}\n${location.origin}/`; }
function dgStart(i,practice){ DG={day:jstDay(),practice:!!practice,me:i,pos:i,floor:1,path:[{t:F[i][1],ev:'start'}],seen:new Set([F[i][1]])}; dgFloor(); }   // 記録は最初の勝負がついたときから（扉が出る前に止まっても、今日の挑戦は使わない）
async function dgFloor(){ const box=$('#dgbox'); box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgst">扉を探しています…</div>`;
  let doors; try{ doors=await dgDoors(); }catch(_){ doors=null; } if(!DG) return;
  if(!doors){ box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgres">扉を開けませんでした（通信を確かめてください）</div><button type="button" class="btn big dgin" id="dgretry">もう一度</button>`; $('#dgretry').onclick=()=>dgFloor(); return; }
  if(!doors.length){ dgEnd('🧱 この先に扉がない',undefined,'dead'); return; }
  box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgq">どの扉に入る？</div><div class="dgdoors">${doors.map((d,k)=>`<button type="button" class="btn dgd" data-k="${k}"><span>🚪 <b>${esc(F[d][0])}</b><br>${dgClue(d)}</span></button>`).join('')}</div><div class="trow"><button type="button" class="btn small" id="dgquit">引き返す</button></div>`;
  box.querySelectorAll('.dgd').forEach(b=>b.onclick=()=>dgFight(doors[+b.dataset.k]));
  $('#dgquit').onclick=()=>dgEnd('🏳️ 引き返した',undefined,'quit'); }
function dgFight(d){ const me=DG.me, an=analyze(me,d), r=an.r, w=r.w;
  const how=r.how||(r.kind==='KO'?r.tick+'カウントでKO':r.kind==='判定'?'判定':r.kind||''); const dm=(an.dec||[]).find(x=>x.who===w&&x.move);
  const key=dm?`。決め手は【${esc(dm.move)}】`:''; DG.seen.add(F[d][1]); const box=$('#dgbox');
  const watch=`<button type="button" class="btn small" id="dgw">観戦</button>`;
  if(w===me){ DG.path.push({t:F[d][1],ev:'win'}); DG.pos=d; dgSave(false);
    box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgres win">⚔️ <b>${esc(F[d][0])}</b>に勝った<div class="dgc">${esc(how)}${key}</div></div><div class="dgpair"><button type="button" class="btn" id="dgkeep">このまま進む</button><button type="button" class="btn" id="dgsw">乗り換えて進む</button></div><div class="dgsub">${watch}</div>`;
    $('#dgkeep').onclick=()=>{ DG.floor++; dgFloor(); }; $('#dgsw').onclick=()=>{ DG.me=d; DG.path[DG.path.length-1].ev='switch'; dgSave(false); DG.floor++; dgFloor(); }; }
  else if(w===null){ DG.path.push({t:F[d][1],ev:'draw'}); DG.pos=d; dgSave(false);
    box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgres">🤝 <b>${esc(F[d][0])}</b>と引き分け</div><button type="button" class="btn big dgin" id="dgkeep">進む</button><div class="dgsub">${watch}</div>`;
    $('#dgkeep').onclick=()=>{ DG.floor++; dgFloor(); }; }
  else { DG.path.push({t:F[d][1],ev:'lose'}); dgEnd(`💀 <b>${esc(F[d][0])}</b>に負けた<div class="dgc">相手の${esc(how)}${key}</div>`,d,'lose'); }
  const wb=$('#dgw'); if(wb) wb.onclick=()=>{ MODE=null; startBattle([me,d]); }; }
function dgEnd(msg,foe,end){ const box=$('#dgbox'), pr=DG.practice; dgSave(true,end);
  const share=dgShare(DG.day,DG.path,end), me=DG.me;
  box.innerHTML=`<div class="dgfl">${dgLine(DG.path,end)}</div><div class="dgres lose">${msg}</div><div class="dgpath">${dgPath(DG.path)}</div>${pr?'':'<button type="button" class="btn big dgin" id="dgcopy">'+dgShareLab()+'</button>'}<div class="dgsub">${foe!==undefined?`<button type="button" class="btn small" id="dgw">観戦</button>`:''}<button type="button" class="btn small" id="dgagain">閉じる</button></div>`;
  if($('#dgcopy')) $('#dgcopy').onclick=()=>dgCopy(share);
  if($('#dgw')) $('#dgw').onclick=()=>{ MODE=null; startBattle([me,foe]); };
  $('#dgagain').onclick=()=>{ DG=null; dgInit(); }; }
// スマホでは共有の画面を開き、パソコンではコピーする。ボタンの名前もそれに合わせる
const dgShareLab=()=>navigator.share&&TOUCH?'結果を共有':'結果をコピー';
async function dgCopy(share){ try{ if(navigator.share&&TOUCH) await navigator.share({text:share}); else { await navigator.clipboard.writeText(share); const b=$('#dgcopy'); if(b) b.textContent='コピーしました'; } }catch(_){} }
// 入口：今日のお題（1日1回の挑戦）と、練習（何度でも。記録に残らない）
async function dgInit(){ try{ await dgInit0(); }catch(e){ const box=$('#dgbox'); if(box) box.textContent='準備できませんでした。ページを読み込み直してください。'; } }
async function dgInit0(){ const box=$('#dgbox'); if(!box) return; if(!POPULAR.length){ box.textContent='今日のお題を用意できませんでした。'; return; } const day=jstDay();
  let t0=-1; for(let k=0;k<20&&t0<0;k++){ const t=POPULAR[hash('dg-start/'+day+'/'+k)%POPULAR.length]; if(!t) continue; const i=await loadTitle(t).catch(()=>-1); if(i>=0&&!BLOCK.has(i)&&!isChamp(i)&&!NORAND.has(F[i][1])) t0=i; }
  const o=dgRec(); if(o&&!o.done){ o.done=true; try{ localStorage.setItem('hk-dg',JSON.stringify(o)); }catch(_){} }   // 挑戦の途中で離れたら、そこまでの記録で終わり
  const rule='決まりごと：いまいる記事のリンク先が、3つの扉になります。扉には、その記事の分類と、事実がひとつ書いてあります。扉の先の記事と殴り合い、勝てば先へ。倒した記事に乗り換えてもかまいません。負けたら終わり。今日の挑戦は1日1回で、同じ日なら誰が潜っても同じ扉が出ます。';
  if(o){ const share=dgShare(day,o.path,o.end);
    box.innerHTML=`<div class="dgfl">今日は ${dgLine(o.path,o.end)}</div><div class="dgpath">${dgPath(o.path)}</div><button type="button" class="btn big dgin" id="dgcopy">${dgShareLab()}</button><div class="dgst">次のお題は明日</div>`;
    $('#dgcopy').onclick=()=>dgCopy(share); }
  else { box.innerHTML=`<div class="dgst">今日の入口</div>${t0>=0?`<button type="button" class="btn big dgin" id="dgtoday">🚪 ${esc(F[t0][0])}</button>`:''}<div class="dgst">1日1回</div>`;
    if($('#dgtoday')) $('#dgtoday').onclick=()=>dgStart(t0,false); }
  /* 練習（dgPick）は、分かりにくいので入口を外している */ }
// 練習で潜る記事を選ぶ（記事名を入れるか、ランダム）。今日のお題は、挑戦が済むまで練習に使えない
function dgPick(o,t0){ const box=$('#dgbox'), cur=sel[0]!==null&&sel[0]>=0?F[sel[0]][1]:'';
  box.innerHTML=`<div class="dgq">練習で潜る記事を選ぶ</div><div class="dgst">練習は何度でもできます。記録には残りません。</div><input id="dgpin" type="text" placeholder="記事名（例：東京タワー）" value="${esc(cur)}" autocomplete="off" aria-label="練習で潜る記事名"><div class="trow"><button type="button" class="btn" id="dgpgo">この記事で練習</button><button type="button" class="btn small" id="dgprnd">ランダムな記事で練習</button><button type="button" class="btn small" id="dgpback">戻る</button></div><div class="fsub" id="dgpmsg" aria-live="polite"></div>`;
  const msg=t=>{ $('#dgpmsg').textContent=t; };
  const go=async i=>{ if(i<0||BLOCK.has(i)) return msg('その記事は見つかりませんでした。記事名を確かめてください'); if(isChamp(i)) return msg('いまの王者では潜れません'); if(!o&&i===t0) return msg('今日のお題の練習は、今日の挑戦のあとでできます'); dgStart(i,true); };
  $('#dgpgo').onclick=async()=>{ const t=$('#dgpin').value.trim(); if(!t) return msg('記事名を入れてください'); msg('探しています…'); go(await loadTitle(t).catch(()=>-1)); };
  $('#dgpin').onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); $('#dgpgo').click(); } };
  $('#dgprnd').onclick=async()=>{ msg('選んでいます…'); go(await rnd(t0>=0?[t0]:[])); };
  $('#dgpback').onclick=()=>{ DG=null; dgInit(); }; }
"""
repall("\nrenderRec();\n(async()=>{", _dg+"\nrenderRec();\n(async()=>{")
repall("setCount(); famToday(); mineInit(); todayInit();", "setCount(); famToday(); mineInit(); todayInit(); dgInit();")

# ---- 76. 自由対戦の選手カードに、能力の数値（HP・攻撃・防御・速さ）を出さない。強さは記事の事実（技の候補）から読む形にそろえる ----
repall("""  <div class="stats">${f[3].map((v,k)=>`<span>${STAT[k]}</span><span class="bar"><i style="width:${Math.min(100,v/MAX[k]*100)}%"></i></span><span>${v}</span>`).join('')}</div>\n""", "")

# ---- 77. UIの決まり（docs/ui-policy.md）に合わせる：補助のボタンは主・副と別の行に。主と副を並べるときは高さをそろえる ----
repall('<div class="mgo"><button type="submit" class="btn big" id="mfind">代表を探す</button><button type="button" class="btn small" id="mclr">入力を消す</button></div>',
       '<div class="mgo"><button type="submit" class="btn big" id="mfind">代表を探す</button></div><div class="mgo"><button type="button" class="btn small" id="mclr">入力を消す</button></div>')
repall("""<div class="mact"><button type="button" class="btn big" id="mrepgo"${opp?'':' disabled'}>この対戦を見る</button><button type="button" class="btn small" id="mshr" aria-expanded="false"${opp?'':' disabled'}>共有</button></div>""",
       """<div class="mact"><button type="button" class="btn big" id="mrepgo"${opp?'':' disabled'}>この対戦を見る</button></div><div class="mact"><button type="button" class="btn small" id="mshr" aria-expanded="false"${opp?'':' disabled'}>共有</button></div>""")
repall("input,select,textarea{font-size:16px!important}", "input,select,textarea{font-size:16px!important}.go,.fgo{align-items:stretch}.go>.btn,.fgo>.btn{display:inline-flex;align-items:center;justify-content:center}")

# ---- 81. 百科ダンジョンの対戦も、みんなの対戦数に数える（遊び方の内訳 d）。ダンジョンからの観戦は、勝負をつけたときに数えてあるので数えない ----
rep("function addPlay(){ setPend(pend()+1); { const c=current||{},", "function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; setPend(pend()+1); { const c=current||{},")
rep("for(const x of ['t','m','f']){ const v=Math.min(left,Math.max(0,o[x]|0)); if(v){ k[x]=v; left-=v; } }", "for(const x of ['t','m','f','d']){ const v=Math.min(left,Math.max(0,o[x]|0)); if(v){ k[x]=v; left-=v; } }")
rep("function dgFight(d){ const me=DG.me, an=analyze(me,d), r=an.r, w=r.w;",
    "function dgPlay(){ setPend(pend()+1); const o=pendK(); o.d=(o.d||0)+1; setPendK(o); if(ALL){ ALL.plays++; renderRec(); } }   // ダンジョンの1戦を数える\nfunction dgFight(d){ dgPlay(); const me=DG.me, an=analyze(me,d), r=an.r, w=r.w;")
repall("onclick=()=>{ MODE=null; startBattle([me,d]); };", "onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle([me,d]); };")
repall("onclick=()=>{ MODE=null; startBattle([me,foe]); };", "onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle([me,foe]); };")
rep("c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':'自由対戦')", "c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':c&&c.orig&&c.orig.k==='dg'?'百科ダンジョン':'自由対戦')")

# ---- 83. 方針「数値の能力は出さない」に合わせる：試合中の体力の数字（96 / 96・残りN）を消し、「能力値」という言葉を「下馬評」に言い換える ----
repall("<span class=\"hpn\" id=\"hpnA\">${r.max[0]} / ${r.max[0]}</span>", "")
repall("<span class=\"hpn\" id=\"hpnB\">${r.max[1]} / ${r.max[1]}</span>", "")
repall(" $('#hpnA').textContent=l.hp[0]+' / '+r.max[0]; $('#hpnB').textContent=l.hp[1]+' / '+r.max[1];", "")
repall("<b>−${l.d}</b>${esc(tgt)} 残り${rem}</div>", "<b>−${l.d}</b>${esc(tgt)}</div>")
repall("'能力値では{L}が上でした。事実は、能力値より強い'", "'下馬評では{L}が上でした。事実は、下馬評より強い'")
repall("${upset?'能力値では負けていた番狂わせ。':''}", "${upset?'下馬評を覆す番狂わせ。':''}")
repall("'{W}の残りHPは'+r.hp[wS]+'。ほぼ無傷です。{L}にとっては、事実の暴力でした'", "'{W}はほぼ無傷です。{L}にとっては、事実の暴力でした'")
repall("'{W}、残りHPわずか。勝者も満身創痍です'", "'{W}、体力はわずか。勝者も満身創痍です'")
repall("'ジャッジ陣、残りHPの差で'", "'ジャッジ陣、残りの体力の差で'")

# ---- 84. 方針との食い違いを直す：「勝ち抜き最高」は記事の連勝なので、ほかの記録と同じく「見たもの」の言い方にする。「仲間図鑑」は取りやめた図鑑とまぎらわしいので「仲間さがし」に ----
repall("<span>勝ち抜き最高 <b>${rec.best}</b>連勝</span>", "<span>最長 <b>${rec.best}</b>連勝を目撃</span>")
repall("仲間図鑑", "仲間さがし")

# ---- 86. 転送ページの名前でも記事を開けるようにする（例：北野武 → ビートたけし）。見つからなかったときだけ、Wikipediaに転送先を1回問い合わせる ----
repall("async function loadTitle(t){ t=String(t||'').trim();", "const REDIR={};   // 転送ページの名前 → 転送先の記事名（問い合わせた結果を覚えておく）\nfunction redirTo(t){ if(typeof document==='undefined') return Promise.resolve(null);   /* サーバーでは問い合わせない（ブラウザが正式な記事名で送ってくる） */ if(!(t in REDIR)) REDIR[t]=fetch('https://ja.wikipedia.org/w/api.php?'+new URLSearchParams({action:'query',format:'json',origin:'*',redirects:1,titles:t})).then(r=>r.json()).then(j=>{ const q=j.query||{}; const n=((q.normalized||[])[0]||{}).to||t; return ((q.redirects||[]).find(x=>x.from===n)||{}).to||(n!==t?n:null); }).catch(()=>null); return REDIR[t]; }\nasync function loadTitle(t,rd){ t=String(t||'').trim();")
repall("const b=await bucket(fnv(t)%NB); const rec=b[t]; if(!rec) return -1; return register(rec); }", "const b=await bucket(fnv(t)%NB); const rec=b[t]; if(rec) return register(rec); if(rd) return -1; const to=await redirTo(t); return to&&to!==t?loadTitle(to,1):-1; }")

# ---- 85. 人物どうしの比べ合いを、記事の数字ではなくその人の事実で行う ----
#   ・人物どうしでは、記事の文字数・閲覧数・言語版の数・載っている事典の数を比べない（その人の事実ではないため）。比べる事実が足りなければ、比べ合いにせず殴り合いにする
#   ・受賞・代表作・子ども・職業の数には、代表的なもの1つの名前を添える（数だけでは何も分からないため）
#   ・生まれた年は「先輩が1本」として見せる
repall("function rounds(i,j){ const out=[]; const add=k=>{ if(k==='h'&&",
       "const EXL={P166:'受賞',P800:'主要作品',P40:'子',P106:'職業'};\nconst exN=(i,k)=>{ const L=EXL[k]; if(!L) return ''; const m=(POOL[i]||F[i][7]||[]).find(m=>m&&m[3]&&String(m[3]).startsWith(L+'：')); if(!m) return ''; const n=String(m[3]).slice(L.length+1).split(/、| など/)[0].trim(); return n?'（'+n+'など）':''; };   // 数に添える代表例\nconst isH=(i,j)=>!!(CL[i]&&CL[j]&&CL[i][1]==='ヒト'&&CL[j][1]==='ヒト');\nfunction rounds(i,j){ const out=[]; const hh=isH(i,j); const add=k=>{ if(hh&&k==='P1343') return; if(k==='h'&&")
repall("out.push({k:'yr',a:-F[i][8],b:-F[j][8]}); METAD.forEach(add); return out; }",
       "out.push({k:'yr',a:-F[i][8],b:-F[j][8]}); if(!hh) METAD.forEach(add); return out; }")
repall("const va=fmtR(x.k,x.a), vb=fmtR(x.k,x.b);", "const va=fmtR(x.k,x.a)+exN(ai,x.k), vb=fmtR(x.k,x.b)+exN(bi,x.k);")
repall("if(x.k==='yr') intro=P([",
       "if(x.k==='yr'&&isH(ai,bi)) intro=P(['{k}本目、年功序列。{A}は{va}生まれ、{B}は{vb}生まれ。先に生まれたほうが1本。','{k}本目、生まれた年。{A}、{va}。{B}、{vb}。先輩が1本を取る決まりだ。'],o);\n      else if(x.k==='yr') intro=P([")

repall("const ratio=Math.max(x.a,x.b)/Math.min(x.a,x.b);", "const ratio=x.k==='yr'?(Math.abs(x.a-x.b)<=1?1.01:2):Math.max(x.a,x.b)/Math.min(x.a,x.b);")   # 生まれた年は比で測らない（1年差だけ僅差）
repall("'{n}本勝負。数字の大きいほうが1本を取る。それ以上でも以下でもない。'", "'{n}本勝負。上回ったほうが1本を取る。それ以上でも以下でもない。'")

# ---- 87. Wikipediaらしさを少し足す（「分かること」を情報ボックス風に・転送の注記）。書体・ボタン・配置は変えない ----
repall(".facts{border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:10px 12px}", """:root{--ib-bg:#f8f9fa;--ib-hd:#eaecf0;--ib-bd:#a2a9b1;--ib-ink:#202122;--ib-mut:#54595d;--ib-ln:#3366cc}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--ib-bg:#1f2229;--ib-hd:#2c303a;--ib-bd:#54595d;--ib-ink:#eaecf0;--ib-mut:#a2a9b1;--ib-ln:#88a3e8}}
:root[data-theme="dark"]{--ib-bg:#1f2229;--ib-hd:#2c303a;--ib-bd:#54595d;--ib-ink:#eaecf0;--ib-mut:#a2a9b1;--ib-ln:#88a3e8}
.facts{border:1px solid var(--ib-bd);border-radius:2px;padding:0;background:var(--ib-bg);color:var(--ib-ink);overflow:hidden}""")
repall(".facts .fh{font-weight:700;font-size:14px}", ".facts .fh{font-weight:700;font-size:14px;text-align:center;padding:8px 10px 6px}")
repall(".facts ul{margin:6px 0 0;padding-left:1.2em;font-size:14px;line-height:1.7;overflow-wrap:anywhere}", ".facts ul{margin:0;padding:0;list-style:none;font-size:13px;line-height:1.6;overflow-wrap:anywhere}\n.facts li{display:grid;grid-template-columns:minmax(4.5em,30%) 1fr;gap:8px;padding:5px 10px;border-top:1px solid var(--ib-hd)}\n.facts li .ik{font-weight:700}\n.facts li .ik:only-child{grid-column:1/-1}")
repall(".facts .fwho{font-weight:700;font-size:13px;margin-top:8px}.facts .fwho+ul{margin-top:2px}", ".facts .fwho{font-weight:700;font-size:13px;text-align:center;background:var(--ib-hd);padding:4px 10px}.facts .fwho+ul li:first-child{border-top:none}")
repall(".facts .fsrc{font-size:11px;opacity:.7;margin-top:6px;line-height:1.5}", ".facts .fsrc{font-size:11px;color:var(--ib-mut);padding:6px 10px 8px;line-height:1.5;border-top:1px solid var(--ib-hd)}\n.facts .fxgo,.facts .fxbad{color:var(--ib-ln)}\n.facts .fxhint,.facts .fxmsg{padding:0 10px 8px}")
repall("`<li${fxa(f)}>${esc(f.t)}</li>`", "`<li${fxa(f)}>${ibx(f.t)}</li>`")
repall("function fighterCard(i){", "// 情報ボックス風：「所在地：静岡県」を、項目名と中身の2列に分ける\nconst ibx=t=>{ t=String(t); const k=t.indexOf('：'); return k>0&&k<16?'<span class=\"ik\">'+esc(t.slice(0,k))+'</span><span>'+esc(t.slice(k+1))+'</span>':'<span class=\"ik\">'+esc(t)+'</span>'; };\nfunction fighterCard(i){")
repall(".pmsg{font-size:13px;color:var(--b)}", ".pmsg{font-size:13px;color:var(--b)}.pmsg.hat{color:var(--muted)}")
repall("    else sel[s]=i; }\n  for(const s of [0,1]) if(why[s]) sel[s]=await rnd([sel[1-s]]);", "    else { sel[s]=i; if(F[i][1]!==t) hat[s]='（「'+t+'」から転送）'; } }   // Wikipediaと同じ書き方で、転送されたことを添える\n  for(const s of [0,1]) if(why[s]) sel[s]=await rnd([sel[1-s]]);")
repall("  const ids=[ia,ib]; const why=[];", "  const ids=[ia,ib]; const why=[], hat=[];")
repall("  for(const s of [0,1]) if(why[s]){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n) n.textContent=why[s]; }", "  for(const s of [0,1]) if(why[s]||hat[s]){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n){ n.textContent=why[s]||hat[s]; n.classList.toggle('hat',!why[s]); } }")


# ---- 88. 見た目のバランスを整える（「ほかの一門を見る」の左端・カードの角・1文字だけの行・画面下の記録） ----
repall(".flink{padding:10px 6px;margin:-4px -6px}", ".flink{padding:10px 0;margin:-4px 0}")
repall("border:1px solid var(--line);border-radius:12px;padding:10px 14px", "border:1px solid var(--line);border-radius:6px;padding:10px 14px")
repall("<p class=\"fsub\">誕生日・生まれた年・出身地から、ゆかりのある人を代表に</p>", "<p class=\"fsub\">誕生日や出身地から、ゆかりのある人を代表に</p>")
repall("#find .fsub{margin:0;font-size:12px;color:var(--muted)}", "#find .fsub{margin:0;font-size:12px;color:var(--muted);text-wrap:pretty}")
repall(".sechead span{font-size:12px;color:var(--muted)}", ".sechead span{font-size:12px;color:var(--muted);text-wrap:pretty}")   # 見出しの説明も、1〜2文字だけの行を作らない
repall("<div class=\"mine\"><span class=\"you\">あなた</span><span><b>${rec.battles}</b>戦観戦</span><span><b>${rec.upsets}</b>回の番狂わせを目撃</span><span>最長 <b>${rec.best}</b>連勝を目撃</span></div>",
       "<div class=\"mine\"><span class=\"you\">あなた</span><span class=\"st\"><b>${rec.battles}</b><small>観戦した試合</small></span><span class=\"st\"><b>${rec.upsets}</b><small>見た番狂わせ</small></span><span class=\"st\"><b>${rec.best}</b><small>見た最長の連勝</small></span></div>")
repall(".record .mine{display:flex;gap:18px;flex-wrap:wrap;align-items:baseline}", ".record .mine{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 12px;max-width:420px}\n.record .you{grid-column:1/-1;justify-self:start}\n.record .st{display:flex;flex-direction:column;line-height:1.25}\n.record .st b{font-size:22px}\n.record .st small{font-size:11px}")

repall("<span>Wikipediaの中から、まだ知らない記事を探して、戦わせる</span>", "<span>まだ知らない記事を探して、戦わせる</span>")   # スマホで「せる」だけの行にならないよう短く

# ---- 89. 王座戦の「記事 ↗」だけ文字色の指定がなくブラウザ標準の青だったので、ほかの「記事 ↗」と同じ色にそろえる ----
repall("#throne .champ a{font-family:var(--f-body);font-size:12px;margin-left:8px}", "#throne .champ a{font-family:var(--f-body);font-size:12px;margin-left:8px;color:var(--muted)}")

# ---- 91. 結果の札の「記事を読む」のリンクを、ほかのリンクと同じ下線付きの文字にそろえる（丸い枠のボタンのような形は、ボタンの3段階の決まりから外れていたため） ----
repall(".reads{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;font-size:13px}", ".reads{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 16px;font-size:13px}")
repall(".reads a{color:inherit;border:1px solid currentColor;border-radius:999px;padding:4px 12px;text-decoration:none;font-weight:700;overflow-wrap:anywhere}", ".reads a{color:inherit;text-decoration:underline;text-underline-offset:3px;padding:8px 0;margin:-8px 0;overflow-wrap:anywhere}")
repall(".reads a:hover{background:rgba(255,255,255,.12)}", ".reads a:hover{opacity:.8}")

# ---- 92. 結果の札の「コピー」を、共有文の横（縦に伸びていた）から「Xに投稿」の並びへ移す。「共有」が使える端末と同じ位置にそろう ----
repall("<div class=\"share\"><output id=\"share\">${esc(share)}</output>${navigator.share?'':'<button type=\"button\" class=\"btn small\" id=\"copy\">コピー</button>'}</div>", "<div class=\"share\"><output id=\"share\">${esc(share)}</output></div>")
repall("${navigator.share?'<button type=\"button\" class=\"btn small\" id=\"nshare\">共有</button>':''}<a class=\"url\"", "${navigator.share?'<button type=\"button\" class=\"btn small\" id=\"nshare\">共有</button>':'<button type=\"button\" class=\"btn small\" id=\"copy\">コピー</button>'}<a class=\"url\"")

# ---- 93. 対戦から外す記事（data/exclude.json：長い記事から切り出された一部など）は、収録していない扱いにする。入力候補にも出さない ----
repall("t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]); if(!t) return -1;", "t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]); if(!t||EXCL.has(t)) return -1;")
repall("return all.filter(t=>!(exclude&&exclude(t))).slice(0,12); }", "return all.filter(t=>!EXCL.has(t)&&!(exclude&&exclude(t))).slice(0,12); }")

# ---- 94. 訂正表（fix.json）で、事実の一覧（所属グループ・所属チームなど、MAP の見出しの名前）も差し替えられるようにする。
#   例：{"長濱ねる": {"所属グループ": ["欅坂46（現・櫻坂46）", "けやき坂46（現・日向坂46）"]}}。改名したグループが今の名前で出てしまうときに使う
repall("    if(Array.isArray(fx['主要作品'])&&fx['主要作品'].length){", "    for(const [p,d] of Object.entries(MAP)) if(Array.isArray(fx[d[2]])&&fx[d[2]].length) rec.ext=(rec.ext||[]).map(e=>e[0]===p?[e[0],e[1],fx[d[2]]]:e);\n    if(Array.isArray(fx['主要作品'])&&fx['主要作品'].length){")

# ---- 95. ページを開いたブラウザを、1日1回だけ数える（/api/visit）。来た元のサイト名・スマホか・初めてかも添える。確認用（nostat）のブラウザは数えない ----
repall("function clientId(){ try{ let c=localStorage.getItem('hk-cid');", """function sendVisit(){ if(!API||NOSTAT) return; try{ const day=new Date(Date.now()+9*3600000).toISOString().slice(0,10); if(localStorage.getItem('hk-vday')===day) return;
    const fresh=!localStorage.getItem('hk-cid'); let ref=''; try{ const h=document.referrer?new URL(document.referrer).hostname:''; if(h&&h!==location.hostname) ref=h.toLowerCase(); }catch(_){}
    const mob=(()=>{ try{ return matchMedia('(pointer: coarse)').matches; }catch(_){ return false; } })();
    fetch(API+'/api/visit',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({client:clientId(),ref,mob,fresh}),keepalive:true}).then(r=>{ if(r.ok) localStorage.setItem('hk-vday',day); }).catch(()=>{}); }catch(_){} }
setTimeout(sendVisit,1500);
function clientId(){ try{ let c=localStorage.getItem('hk-cid');""")

# ---- 90. 実況の事実に脚注番号を付け、試合の最後に「脚注」として出どころを並べる（Wikipediaの脚注にならう） ----
repall("  const {r}=an; const ring=$('#ring'); ring.hidden=false;", """  const {r}=an; const ring=$('#ring'); ring.hidden=false;
  // 脚注：技の元になった事実ごとに番号を振る（同じ記事の同じ事実は同じ番号）
  // 脚注の注釈：本文に書いていない一つを添える（呼ばれた記事の説明、身近なものとの比べ、記事が作られた年月）
  const fnNum=x=>{ const m=String(x).match(/([0-9][0-9,]*(?:\\.[0-9]+)?)\\s*(億|万)?/); if(!m) return NaN; let v=parseFloat(m[1].replace(/,/g,'')); if(m[2]==='億') v*=1e8; else if(m[2]==='万') v*=1e4; return v; };
  const fnFmt=v=>v>=100?Math.round(v).toLocaleString('ja-JP'):v>=10?String(Math.round(v)):String(Math.round(v*10)/10);
  const fnTimes=(v,ref,unit)=>{ const r=v/ref; return r>=1?unit+'の約'+fnFmt(r)+'倍':unit+'の約'+Math.round(r*100)+'%'; };
  const fnCt=new Set();   // 記事の作成年月は、1試合で記事ごとに1回だけ添える
  const fnNote=(mv,who,body)=>{ const nm=mv[1], d=String(mv[3]||''); let v=fnNum(mv[2]), us=String(mv[2]||''); const out=[];
    if(SN[who]&&SN[who][d]) return '記事には「'+SN[who][d]+'」とある。';   // 本文の1文（日本語版Wikipedia）
    if(SN[who]){ const pat=x=>x.replace(/[0-9][0-9,.]*/,'#'), nv=x=>parseFloat((x.match(/[0-9][0-9,.]*/)||['NaN'])[0].replace(/,/g,''));   // 直しで数字が変わった事実（富士山の標高 3,777→3,776 など）も、ほぼ同じ数なら同じ1文を使う
      for(const key in SN[who]) if(!key.startsWith('n:')&&pat(key)===pat(d)&&Math.abs(nv(key)-nv(d))<=nv(d)*0.005) return '記事には「'+SN[who][key]+'」とある。'; }
    if(SN[who]){ const k0=d.indexOf('：'), tail=k0>0?d.slice(k0+1):d; for(const key in SN[who]) if(key.startsWith('n:')&&tail.includes(key.slice(2))&&!/^#|も参照/.test(SN[who][key])) return '記事には「'+SN[who][key]+'」とある。'; }   // 名前の事実：その名前が出てくる本文の1文
    const tg=Array.isArray(mv[7])&&Array.isArray(mv[7][0])?mv[7]:Array.isArray(mv[6])&&Array.isArray(mv[6][0])?mv[6]:null;   // 呼ばれた記事 [名前, 説明, QID]
    if(tg){ const ds=tg.filter(x=>x[1]&&!/英語の説明のみ/.test(x[1])).slice(0,3).map(x=>x[0]+'は「'+x[1]+'」'); if(ds.length) out.push(ds.join('、')+'。'); }
    else { const k=d.indexOf('：'); if(k>0){ const names=d.slice(k+1).replace(/\\s*など.*$/,'').split(/[、・]/).map(x=>x.trim());   // 一覧の技：同じ事実の記録に説明があれば使う
        for(const e of (EXT[who]||[])) if(Array.isArray(e[2])) for(const x of e[2]) if(Array.isArray(x)&&x[1]&&names.includes(x[0])&&out.length<2) out.push(x[0]+'は「'+x[1]+'」。'); } }
    { const g=GEN[who]||{};   // 作り直し（2026-11）で足した情報：読み・同じ分類の記事数・別名と一覧の残り
      if(nm==='名前で殴る'&&g.y) out.push('読みは「'+g.y+'」。');
      if(nm==='正体開示'&&g.c&&g.cn>1) out.push('日本語版Wikipediaで「'+g.c+'」に分類される記事は約'+fnFmt(g.cn)+'件。');
      if(nm==='分身の術'&&g.ra&&g.ra.length) out.push('ほかの別名に'+g.ra.slice(0,6).map(x=>'「'+x+'」').join('')+'など。');
      const k=d.indexOf('：'); if(k>0&&!out.some(x=>x.startsWith('ほかに'))){ const shown=d.slice(k+1).replace(/\\s*など.*$/,'').split(/[、・]/).map(x=>x.trim());
        const e=(EXT[who]||[]).find(e=>Array.isArray(e[3])&&e[3].length&&(e[2]||[]).some(x=>shown.includes(Array.isArray(x)?x[0]:x)));
        if(e) out.push('ほかに'+e[3].map(x=>Array.isArray(x)?x[0]:x).slice(0,6).join('、')+(e[1]>2+Math.min(6,e[3].length)?'など、全'+e[1]+'件':'')+'。'); } }
    if(!out.length&&nm==='同族召喚'&&isFinite(v)) out.push('Wikidataには、「'+F[who][0]+'」の一つとして登録された項目が'+fnFmt(v)+'件ある。');   // P31＝この記事 の項目数
    if(!out.length&&/ 対 /.test(d)){ const pq=d.slice(d.indexOf('：')+1).split(' 対 ').map(x=>x.trim()), [p,q]=pq.map(fnNum); if(p>0&&q>0){ const r=Math.max(p,q)/Math.min(p,q); if(/倍/.test(body||'')){ v=p; us=pq[0]; } else if(r>=1.05) out.push((p>=q?pq[0]+'は'+pq[1]:pq[1]+'は'+pq[0])+'の約'+fnFmt(r)+'倍。'); } }   // 比べ技：差を倍率で
    if(!out.length&&isFinite(v)){ const me=F[who][0];
      if(/^標高|^高さ/.test(d)&&/m$/.test(us)){ const ref=v>=1000||(v>=100&&me==='東京タワー')?(me==='東京スカイツリー'?['東京タワー（333m）',333]:['東京スカイツリー（634m）',634]):v>=100?['東京タワー（333m）',333]:['大人の身長（約1.7m）',1.7]; out.push(fnTimes(v,ref[1],ref[0])+'。'); }
      else if(/^面積/.test(d)&&/km²/.test(us)) out.push(v>=10000?fnTimes(v,2194,'東京都（約2,194km²）')+'。':'東京ドーム（約0.047km²）'+fnFmt(v/0.0467)+'個ぶん。');
      else if(/^人口/.test(d)) out.push(v>=55000?'満員の東京ドーム（約5万5千人）'+fnFmt(v/55000)+'杯ぶん。':'満員の東京ドーム（約5万5千人）の約'+fnFmt(v/55000*100)+'%。');
      else if(/^体重/.test(d)){ const kg=/t/.test(mv[2])?v*1000:/kg/.test(mv[2])?v:v/1000; out.push('2Lのペットボトル約'+fnFmt(kg/2)+'本ぶん。'); }
      else if(nm==='長文で殴る') out.push('文庫本にすると約'+fnFmt(v/600)+'ページ（1ページ約600字）。');
      else if(nm==='注目の視線'){ const day=v/365; out.push('1日あたり約'+fnFmt(day)+'回。'+(day>=24?'約'+fnFmt(86400/day)+'秒に1回、誰かが開いている。':'')); }
      else if(nm==='年功序列'&&/年/.test(mv[2])){ const y=new Date().getFullYear()-v; if(y>0) out.push('いまから約'+fnFmt(y)+'年前。'); }
      else if(nm==='作品ラッシュ') out.push('1日1作ずつ追っても約'+(v>=60?fnFmt(v/30)+'か月':fnFmt(v)+'日')+'かかる。');
    }
    if(!out.length&&!fnCt.has(who)&&(mv.some(x=>x==='meta'||x==='wp')||fnSrc(d.replace(/^Wikidataでの/,''))!=='Wikidata')&&!/^記事の作成/.test(d)){ fnCt.add(who); const ct=GEN[who]&&GEN[who].ct; const m=ct&&String(ct).match(/^(\\d{4})-(\\d{2})/); if(m) out.push('この記事が日本語版Wikipediaに作られたのは'+m[1]+'年'+(+m[2])+'月。'); }
    return out.join(''); };
  const FN=[], fnOf=l=>{ if(!l.mv||!l.mv[3]) return ''; const who=l.side===0?ai:bi, t=String(l.mv[3]).replace(/^Wikidataでの/,''), key=who+'|'+t; let n=FN.findIndex(x=>x.key===key); if(n<0){ FN.push({key,who,t,nt:fnNote(l.mv,who,l.s)}); n=FN.length-1; return '<sup class="fn" id="fnr'+(n+1)+'"><a href="#fn'+(n+1)+'">['+(n+1)+']</a></sup>'; } return '<sup class="fn"><a href="#fn'+(n+1)+'">['+(n+1)+']</a></sup>'; };
  // 脚注番号を押したら、本物のWikipedia（スマホ版）と同じく、下から「引用」の札を出す
  if(!window.__fnh){ window.__fnh=1;
    // 試合の途中で開いたら、実況を止めておき、閉じたら続きから流す
    let paused=false; const close=()=>{ document.querySelectorAll('.fnov,.fnsh').forEach(e=>e.remove()); if(paused){ paused=false; if(current&&!current.shown&&window.__fnStep){ clearInterval(timer); timer=setInterval(window.__fnStep,window.__fnIv); } } };
    document.addEventListener('keydown',e=>{ if(e.key==='Escape') close(); });
    document.addEventListener('click',e=>{ const a=e.target.closest&&e.target.closest('sup.fn a'); if(!a) return; e.preventDefault(); close(); if(current&&!current.shown&&window.__fnStep){ clearInterval(timer); paused=true; }
      const n=a.getAttribute('href').slice(3), li=document.getElementById('fn'+n); if(!li) return;
      const ov=document.createElement('div'); ov.className='fnov'; ov.onclick=close;
      const sh=document.createElement('div'); sh.className='fnsh'; sh.setAttribute('role','dialog'); sh.setAttribute('aria-label','引用');
      sh.innerHTML='<div class="fnshh"><span>引用</span><button type="button" class="btn small" aria-label="閉じる">×</button></div><div class="fnshb"><span class="fnshn">['+n+']</span> '+li.querySelector('.fnc').innerHTML+'</div>';
      sh.querySelector('button').onclick=close; document.body.append(ov,sh); sh.querySelector('button').focus(); }); }
  const fnAsof=((document.querySelector('footer')||{}).textContent||'').match(/(\\d{4}年\\d+月\\d+日)時点/);   // データの時点（フッターの記載から）
  const fnSrc=t=>/^(記事の|記事から|画像の数|見出し|閲覧|1年間の閲覧|言語版|カテゴリ|属するカテゴリ|リンク|被リンク|この記事へのリンク|外部リンク|相手の記事)/.test(t)?'日本語版Wikipedia':'Wikidata';""")
repall("<div class=\"bub\"><div>${mark(l.s)}</div>${l.d>0?", "<div class=\"bub\"><div>${mark(l.s)}${fnOf(l)}</div>${l.d>0?")
repall("  <div id=\"res\"></div>`;\n  ring.scrollIntoView(", """  <div id="res"></div>${FN.length?`<div class="fnl" id="fnl" hidden><h3>脚注</h3><ol>${FN.map((x,n)=>`<li id="fn${n+1}"><a class="fnb" href="#fnr${n+1}" aria-label="本文に戻る">^</a> <span class="fnc">${x.nt?`<span class="fnn">${esc(x.t)}。${esc(x.nt)}</span> `:''}“<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[x.who][1])}" target="_blank" rel="noopener">${esc(F[x.who][0])}</a>”. ${x.nt?'':esc(x.t)+'. '}${/^記事には/.test(x.nt||'')?'日本語版Wikipedia（CC BY-SA 4.0）':fnSrc(x.t)==='Wikidata'&&F[x.who][2]?`<a href="https://www.wikidata.org/wiki/${esc(F[x.who][2])}" target="_blank" rel="noopener">Wikidata ${esc(F[x.who][2])}</a>`:fnSrc(x.t)}${fnAsof?' ('+fnAsof[1]+'時点)':''}.</span></li>`).join('')}</ol></div>`:''}`;
  ring.scrollIntoView(""")
repall("function showResult(){\n  if(!current||current.shown) return; current.shown=true;", "function showResult(){\n  if(!current||current.shown) return; current.shown=true; { const fl=$('#fnl'); if(fl) fl.hidden=false; }   /* 脚注は決着のあとに出す（同じ行に続きがあるので // は使わない） */")
repall("step(); timer=setInterval(step,reduce?350:1000);", "step(); window.__fnStep=step; window.__fnIv=reduce?350:1000; timer=setInterval(step,window.__fnIv);")   # 脚注の札を開いている間、実況を止めるため
repall(".log li{display:grid;grid-template-columns:34px 1fr;gap:8px;align-items:start}", ".log li{display:grid;grid-template-columns:34px 1fr;gap:8px;align-items:start}\n.log sup.fn{font-size:.72em;line-height:0;margin-left:1px}.log sup.fn a{color:var(--a);text-decoration:none;display:inline-block;padding:10px 6px;margin:-10px -6px}\n.fnov{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:60}\n.fnsh{position:fixed;left:0;right:0;bottom:0;z-index:61;max-width:720px;margin:0 auto;background:var(--paper);color:var(--ink);border-top:1px solid var(--line);box-shadow:0 -4px 16px rgba(0,0,0,.18);padding:12px 16px calc(20px + env(safe-area-inset-bottom));font-size:15px;line-height:1.7}\n.fnshh{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:13px;margin-bottom:10px}\n.fnshb a{color:var(--a)}.fnshn{color:var(--muted);font-size:.8em;vertical-align:super}\n.fnl .fnb{color:var(--a);text-decoration:none;font-weight:700}\n.fnl .fnn{color:var(--ink)}.fnshb .fnn::after{content:'';display:block;height:6px}.fnshb .fnc{color:var(--muted);font-size:13px}.fnshb .fnc .fnn{color:var(--ink);font-size:15px}\n.fnl{margin-top:14px;font-size:12px;color:var(--muted)}.fnl h3{margin:0 0 4px;font-size:13px;color:var(--ink);border-bottom:1px solid var(--line);padding-bottom:4px}.fnl ol{margin:6px 0 0;padding-left:2.2em;line-height:1.6}.fnl li{overflow-wrap:anywhere}.fnl .fnc a{color:var(--a)}.fnl li:target{background:color-mix(in srgb,var(--hl) 35%,transparent)}")

# ---- 96. 最初の1戦のあと、次の遊びへつなぐ（自由対戦の結果の札だけ）
#   ・「次の相手」：試合の中に出てきた記事（召喚された仲間など）を並べ、押すと「勝った記事 対 その記事」がすぐ始まる。記事名はボタンにせず、下線付きの文字にする
repall("""    <div class="share"><output id="share">${esc(share)}</output></div>""", """    ${!TDY&&!M?'<div class="reads nextops" id="nextops" hidden><span>次の相手</span></div>':''}
    <div class="share"><output id="share">${esc(share)}</output></div>""")
repall("  if($('#cont')) $('#cont').onclick=async()=>{", """  // 次の相手：試合に出てきた記事のうち、収録していて対戦に出せるものを4つまで
  { const box=$('#nextops'); if(box){ const me=w!==null?w:ai, seen=new Set([F[ai][1],F[bi][1]]), cand=[];
      const rel=(i,p)=>{ const L=(MAP[p]||[])[2]; if(!L) return ''; return L.includes('{A}')?L.replace('{A}',F[i][0]):F[i][0]+'の'+L; };   // 「富士山を描いた作品」「富士山の材料」
      const put=(t,r)=>{ t=String(Array.isArray(t)?t[0]:t||'').trim(); if(t&&!seen.has(t)&&!EXCL.has(t)&&!(typeof NORAND!=='undefined'&&NORAND.has(t))){ seen.add(t); cand.push({t,r}); } };
      /* 候補の元：各記事の技（POOL）に出てくる記事と、EXT の事実。勝った側を先に */
      const src=[]; for(const i of [me,me===ai?bi:ai]){
        for(const m of ((typeof POOL!=='undefined'&&POOL[i])||[])){ if(m.includes('meta')) continue; const d=String(m[3]||''); const k=d.indexOf('：'); if(k<1) continue; const lab=F[i][0]+'の'+d.slice(0,k);
          const ts=Array.isArray(m[7])&&Array.isArray(m[7][0])?m[7].map(x=>x[0]):d.slice(k+1).replace(/など(全)?[0-9,]+件$/,'').split('・');
          for(const t of ts) src.push([t,lab]); }
        for(const e of (EXT[i]||[])) if(e[0]!=='P1343'&&MAP[e[0]]) for(const t of (Array.isArray(e[2])?e[2]:[])) src.push([t,rel(i,e[0])]);
      }
      const used=new Set(); for(const l of r.log) for(const t of tgtNames(l.mv)) used.add(t);   // 試合で召喚された記事を先に
      for(const [t,r2] of src) if(used.has(String(Array.isArray(t)?t[0]:t).trim())) put(t,r2);
      for(const [t,r2] of src) put(t,r2);   // 2つの記事の事実に出てくる記事（関係を添える）
      (async()=>{ const ok=[]; for(const c of cand.slice(0,16)){ if(ok.length>=4) break; try{ if(await inData(c.t)) ok.push(c); }catch(_){} }
        if(!ok.length||!document.body.contains(box)) return;
        { const h=box.querySelector('span'); if(h) h.textContent=F[me][0]+'の次の相手'; }   // 誰の相手かを見出しに出す
        box.insertAdjacentHTML('beforeend',ok.map(c=>`<div><a href="?a=${encodeURIComponent(F[me][1])}&b=${encodeURIComponent(c.t)}" data-t="${esc(c.t)}">${esc(c.t)}</a>${c.r?`<small>（${esc(c.r)}）</small>`:''}</div>`).join('')); box.hidden=false;
        box.querySelectorAll('a[data-t]').forEach(a=>a.onclick=async e=>{ e.preventDefault(); const j=await loadTitle(a.dataset.t); if(j<0) return; const side=me===ai?0:1; sel[side]=me; sel[1-side]=j; renderPick(0); renderPick(1); updateFight(); startBattle(); }); })(); } }
  if($('#cont')) $('#cont').onclick=async()=>{""")


repall(".result .tdnote{", ".result .nextops{flex-direction:column;align-items:flex-start;gap:6px}.result .nextops small{opacity:.75;margin-left:4px;font-size:12px}\n.result .tdnote{")   # 次の相手は1行に1件（関係を添えるので）

# ---- 97. 遊びの目次（Wikipediaの「目次」風）。試合の結果が出てから（#ring に .result ができてから）、その下に出す
#   外部リンクで試合から入った人にも、ほかの遊びがあると分かるように。押すとその遊びの場所へ移動する
repall("""  <section id="ring" class="ring" hidden></section>
""", """  <section id="ring" class="ring" hidden></section>
  <nav class="toc" aria-label="遊びの目次"><div class="toch">目次</div><ol>
    <li><a href="#today" onclick="event.preventDefault();document.getElementById('today').scrollIntoView()">今日の一戦</a><small>毎日入れ替わる、みんな同じ対戦</small></li>
    <li><a href="#throne" onclick="event.preventDefault();document.getElementById('throne').scrollIntoView()">王座戦</a><small>王者に挑んで王座を奪う</small></li>
    <li><a href="#dg" onclick="event.preventDefault();document.getElementById('dg').scrollIntoView()">百科ダンジョン</a><small>リンクの扉をくぐって潜る</small></li>
    <li><a href="#setup" onclick="event.preventDefault();document.getElementById('setup').scrollIntoView()">自由対戦</a><small>好きな2記事を戦わせる</small></li>
    <li><a href="#find" onclick="event.preventDefault();document.getElementById('find').scrollIntoView()">見つける</a><small>意外な仲間や一門を探す</small></li>
  </ol></nav>
""")
repall(".log li{display:grid;", """#ring[hidden]+.toc,#ring:not(:has(.result))+.toc{display:none}
.toc{display:table;margin:14px 0 4px;padding:8px 14px 10px;background:var(--paper);border:1px solid var(--line);font-size:13px;color:var(--ink)}
.toc .toch{font-weight:700;text-align:center;margin-bottom:4px}
.toc ol{margin:0;padding:0;list-style:none;counter-reset:toc}
.toc li{counter-increment:toc;line-height:1.9}
.toc li::before{content:counter(toc);color:var(--muted);display:inline-block;min-width:1.4em}
.toc a{color:var(--a)}.toc small{color:var(--muted);margin-left:8px;font-size:12px}
.log li{display:grid;""")

# ---- 98. 実況の「最後まで表示」を「結果に移動」に（Wikipediaの「ナビゲーションに移動」に倣う）。押したら結果の札へ移り、決着したらボタンを隠す
repall('id="skip">最後まで表示</button>', 'id="skip">結果に移動</button>')
repall("setHP(items.length-1); showResult(); };", "setHP(items.length-1); showResult(); { const rs=$('#res'); if(rs) rs.scrollIntoView({block:'start'}); } };")
repall(".log li{display:grid;", "#ring:has(.result) #skip{display:none}\n.log li{display:grid;")

# ---- 99. 自由対戦の記事名の入力欄：押したら中身を消して、すぐ別の記事名を入れられるようにする。何も入れずに離れたら元の記事名に戻す
repall("famFill(el); const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));",
"""famFill(el); const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));
  { let keep=''; inp.addEventListener('focus',()=>{ if(sel[side]!==null&&inp.value.trim()===F[sel[side]][0]){ keep=inp.value; inp.value=''; updateFight(); } });
    inp.addEventListener('blur',()=>{ if(keep&&!inp.value.trim()&&sel[side]!==null){ inp.value=keep; updateFight(); } keep=''; }); }""")

# ---- 100. 訂正表（data/fix.json）で「記事の作成」（"YYYY-MM"）も直せるようにする。履歴保存で記事を移動した記事は、作成日が移動の日になってしまうため
repall("function register(rec){ const t=rec.f[1];", "function register(rec){ const t=rec.f[1]; { const fc=FIX&&FIX[t]&&FIX[t]['記事の作成']; if(typeof fc==='string'&&/^\\d{4}-\\d{2}$/.test(fc)&&rec.gen) rec={...rec,gen:{...rec.gen,ct:fc}}; }")

# ---- 101. 遊ぶ人に要らない説明を消す（裏側の事情・豆知識・内訳）
repall("の対戦。みんな同じ組み合わせで、毎日0時に入れ替わります</span>", "の対戦</span>")
repall('<div class="tA"><small>人気の記事</small>', '<div class="tA">')
repall('<div class="tB"><small>ランダムな記事</small>', '<div class="tB">')
repall("<span>好きな2記事を選んで戦わせる。結果は記録に残りません</span>", "<span>好きな2記事を選んで戦わせる</span>")
repall('<span class="fhint">記事カードの「仲間」からも開けます</span>', '')
repall("試合 <span>（うち王座戦 ${ALL.throne.toLocaleString()}）</span></div>", "試合</div>")
# 試合結果の「今日の登場人物・用語」の欄は、呼ばれた記事の説明が脚注に入ったので出さない
repall('${gloss.length?`<section class="card gloss"', '${false&&gloss.length?`<section class="card gloss"')

# ---- 102. 今日の一戦の予想ボタン：記事名が長くても2つを同じ幅にし、カードからはみ出さないようにする（1fr は中身の最小幅より縮まないため）
repall("#today .tdbtn{display:grid;grid-template-columns:1fr 1fr;gap:8px}", "#today .tdbtn{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}\n#today .tdbtn .btn{min-width:0;overflow-wrap:anywhere}")

# ---- 103. 都道府県を応援。ゆかりのある都道府県の記事が、ほかの県の同じ種類の記事と戦う
#   選手の一覧は data/pref/roster.json（{都道府県: {人物|名所|自然|名物・文化: [記事名…]}}）。応援した試合数はこの端末にだけ残す（集計はまだ）
repall('  <section id="setup" class="card"', '  <section id="pref" class="card" style="padding:16px;display:flex;flex-direction:column;gap:12px"></section>\n  <section id="setup" class="card"')
repall("c&&c.orig&&c.orig.k==='dg'?'百科ダンジョン':", "c&&c.orig&&c.orig.k==='dg'?'百科ダンジョン':c&&c.orig&&c.orig.k==='pref'?esc(c.orig.p)+'の応援試合 ／ '+esc(c.orig.c)+'対決（相手は'+esc(c.orig.q)+'）':")
repall("$('#fight').onclick=()=>startBattle();", r"""$('#fight').onclick=()=>startBattle();
/* ---------- 都道府県を応援（試作） ---------- */
const PREFS='北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split(' ');
const PCATS=['人物','名所','自然','名物・文化'];
let PREFR=null; function prefLoad(){ if(PREFR) return PREFR; const p=fetch('data/pref/roster.json?v='+VER,VER?{}:{cache:'no-cache'}).then(r=>r.ok?r.json():{}).catch(()=>{ PREFR=null; return {}; }); if(VER) PREFR=p; return p; }   /* 版（VER）が分かる前は、保存分を確かめてから読む（使い回さない） */
const prefGet=()=>{ try{ return JSON.parse(localStorage.getItem('hk_pref'))||{}; }catch(_){ return {}; } };
const prefSet=o=>{ try{ localStorage.setItem('hk_pref',JSON.stringify(o)); }catch(_){} };
function prefDraw(){ const box=$('#pref'); if(!box) return; const o=prefGet(), n=o.p&&o.c?o.c[o.p]||0:0;
  box.innerHTML=`<div class="sechead"><h2>都道府県を応援</h2><span>ゆかりの県の記事で戦う</span></div>
    <select id="psel" aria-label="応援する都道府県"><option value="">都道府県を選ぶ</option>${PREFS.map(p=>`<option${o.p===p?' selected':''}>${p}</option>`).join('')}</select>
    <div class="trow"><button type="button" class="btn big" id="pgo"${o.p?'':' disabled'}>応援試合</button></div>
    ${o.p?`<div class="fsub">${esc(o.p)}の応援：${n}試合</div>`:''}`;
  $('#psel').onchange=e=>{ const x=prefGet(); x.p=e.target.value||undefined; prefSet(x); prefDraw(); };
  $('#pgo').onclick=prefGo; }
async function prefGo(){ const o=prefGet(); if(!o.p) return; const btn=$('#pgo'); if(btn) btn.disabled=true;
  try{ const R=await prefLoad(); const pick=L=>L[Math.floor(Math.random()*L.length)];
    for(let k=0;k<20;k++){ const c=pick(PCATS), q=pick(PREFS.filter(p=>p!==o.p)); const A=(R[o.p]||{})[c]||[], B=(R[q]||{})[c]||[]; if(!A.length||!B.length) continue;
      const a=await loadTitle(pick(A)), b=await loadTitle(pick(B));
      if(a<0||b<0||a===b||BLOCK.has(a)||BLOCK.has(b)||isChamp(a)||isChamp(b)) continue;
      const x=prefGet(); x.c=x.c||{}; x.c[o.p]=(x.c[o.p]||0)+1; prefSet(x);   // 試作：応援した試合数はこの端末だけ
      ORIG={k:'pref',p:o.p,q,c}; startBattle([a,b]); return; } }
  finally{ prefDraw(); } }
prefDraw();""")
repall("#ring[hidden]+.toc,", "#pref select{font:inherit;font-size:16px;padding:8px 10px;border:1.5px solid var(--ink);border-radius:4px;background:var(--paper);color:var(--ink);width:100%}\n#ring[hidden]+.toc,")
repall("""scrollIntoView()">百科ダンジョン</a><small>リンクの扉をくぐって潜る</small></li>""", """scrollIntoView()">百科ダンジョン</a><small>リンクの扉をくぐって潜る</small></li>
    <li><a href="#pref" onclick="event.preventDefault();document.getElementById('pref').scrollIntoView()">都道府県を応援</a><small>ゆかりのある県の記事で戦う</small></li>""")

# ---- 104. 都道府県の応援試合では、両方の記事の上にどの都道府県の記事かを出す（どちらが自分の県か分かるように）
repall("""    <div class="sb A"><span class="nm">${esc(F[ai][0])}</span>""", """    <div class="sb A">${current.orig&&current.orig.k==='pref'?`<span class="ptag me">${esc(current.orig.p)}を応援中</span>`:''}<span class="nm">${esc(F[ai][0])}</span>""")
repall("""    <div class="sb B"><span class="nm">${esc(F[bi][0])}</span>""", """    <div class="sb B">${current.orig&&current.orig.k==='pref'?`<span class="ptag">${esc(current.orig.q)}</span>`:''}<span class="nm">${esc(F[bi][0])}</span>""")
repall("+'の応援試合 ／ '+esc(c.orig.c)+'対決（相手は'+esc(c.orig.q)+'）':", "+'の応援試合 ／ '+esc(c.orig.c)+'対決':")
repall("#pref select{", ".sb .ptag{font-size:12px;color:var(--muted);font-weight:700}\n.sb .ptag.me{align-self:flex-start;background:var(--a);color:#fff;padding:1px 7px;border-radius:3px}\n#pref select{")

# ---- 105. 都道府県の応援は「県対抗の勝ち抜き戦」。勝てば同じ代表が別の県と戦い、負ければ自分の県の次の代表が勝った相手に挑む（仇を討つ）
#   応援試合の結果では、自由対戦へ移るボタン（次の挑戦者・別の組み合わせ・選び直す）と「次の相手」を出さない
repall("async function prefGo(){", r"""async function prefBattle(o){ o=o||{}; const p=prefGet().p; if(!p) return; const btn=$('#pgo'); if(btn) btn.disabled=true;
  try{ const R=await prefLoad(); const pick=L=>L[Math.floor(Math.random()*L.length)];
    for(let k=0;k<20;k++){ const c=o.c||pick(PCATS), q=o.b!=null?o.q:pick(PREFS.filter(x=>x!==p)); const fx=new Set((o.f||[]).map(i=>F[i]&&F[i][1])), A0=(R[p]||{})[c]||[], A1=A0.filter(t=>!fx.has(t)), A=A1.length?A1:A0, B=(R[q]||{})[c]||[];   // 仇討ちでは、敗れた代表を候補から先に除く
      if((o.a==null&&!A.length)||(o.b==null&&!B.length)) continue;
      // 組み方：一覧は記事の強さ（閲覧数・被リンク・長さ）の順。名物・文化は上位10件から選び、相手は一覧の中で同じくらいの順位から選ぶ（短い記事どうしの泥仕合や、差がありすぎる試合を減らす）
      const near=(L,f)=>L[Math.max(0,Math.min(L.length-1,Math.round(f*(L.length-1))+Math.floor(Math.random()*5)-2))], top=L=>c==='名物・文化'?L.slice(0,10):L;
      const rk=(L,i)=>{ const j=L.indexOf(F[i]&&F[i][1]); return j<0?0.5:j/Math.max(1,L.length-1); };
      let ta, tb;
      if(o.a!=null){ tb=near(top(B),rk(top(R[p][c]||[]),o.a)); }   // 勝ち抜き：勝った代表と同じくらいの相手
      else if(o.b!=null){ ta=near(top(A),rk(top(B),o.b)); }   // 仇討ち：勝った相手と同じくらいの代表
      else { const T=top(A), j=Math.floor(Math.random()*T.length); ta=T[j]; tb=near(top(B),j/Math.max(1,T.length-1)); }
      const a=o.a!=null?o.a:await loadTitle(ta), b=o.b!=null?o.b:await loadTitle(tb);
      if(a<0||b<0||a===b||(o.f||[]).includes(a)||BLOCK.has(a)||BLOCK.has(b)||isChamp(a)||isChamp(b)) continue;
      const x=prefGet(); x.c=x.c||{}; x.c[p]=(x.c[p]||0)+1; prefSet(x);   // 試作：応援した試合数はこの端末だけ
      ORIG={k:'pref',p,q,c,n:o.n||0,rev:o.rev||null,f:o.f||[]}; startBattle([a,b]); return; } }
  finally{ prefDraw(); } }
// 結果の札：県としての流れと、続けるボタン
function prefLine(cur,w){ const O=cur.orig, me=esc(F[cur.ai][0]), P=esc(O.p);
  if(w===null) return `<div class="sub pfl">${P}：引き分け</div>`;
  if(w===cur.ai) return `<div class="sub pfl">${O.rev?((O.f||[]).length>=2?`${P}の${me}が、${(O.f||[]).length+1}人目で仇を討った！ `:`${P}の${me}が、${esc(O.rev)}の仇を討った！ `):''}${O.n+1>=2?`${P} ${O.n+1}連勝中`:`${P}の勝ち`}</div>`;
  return `<div class="sub pfl">${P}の${me}が敗れた。次の代表が仇を討つ</div>`; }
function prefBtns(won){ return won===true?'<button type="button" class="btn big" id="pwin">次の相手と戦う</button><button type="button" class="btn" id="pnew">別の代表で応援</button>'
  :won===false?'<button type="button" class="btn big" id="prev">仇を討つ</button><button type="button" class="btn" id="pnew">別の代表で応援</button>'
  :'<button type="button" class="btn big" id="pnew">別の代表で応援</button>'; }
async function prefGo(){ return prefBattle({}); }
async function prefGoOld(){""")
repall("+'の応援試合 ／ '+esc(c.orig.c)+'対決':", "+'の応援試合 ／ '+esc(c.orig.c)+'対決'+(c.orig.rev?'（仇討ち）':c.orig.n?'（'+(c.orig.n+1)+'戦目）':''):")
repall("""<div class="win">${esc(title)}${upset?'<span class="tagU">番狂わせ</span>':''}</div>""", """<div class="win">${esc(title)}${upset?'<span class="tagU">番狂わせ</span>':''}</div>${current.orig&&current.orig.k==='pref'?prefLine(current,w):''}""")
repall("""${w!==null&&streak.n>=2?`<div class="sub">""", """${w!==null&&streak.n>=2&&!(current.orig&&current.orig.k==='pref')?`<div class="sub">""")
repall("""${!TDY&&!M?'<div class="reads nextops\"""", """${!TDY&&!M&&!(current.orig&&current.orig.k==='pref')?'<div class="reads nextops\"""")
repall("""`:`\n      ${w!==null?`<button type="button" class="btn big" id="cont">""", """`:current.orig&&current.orig.k==='pref'?prefBtns(w===null?null:w===ai):`\n      ${w!==null?`<button type="button" class="btn big" id="cont">""")
repall("if($('#again')) $('#again').onclick=async()=>{", """if(current.orig&&current.orig.k==='pref'){ const O=current.orig;
    if($('#pwin')) $('#pwin').onclick=()=>prefBattle({a:ai,c:O.c,n:O.n+1});
    if($('#prev')) $('#prev').onclick=()=>prefBattle({b:bi,q:O.q,c:O.c,n:0,rev:F[ai][0],f:[...(O.f||[]),ai]});   // f：この相手に敗れた代表（仇討ちに二度は出さない）
    if($('#pnew')) $('#pnew').onclick=()=>prefBattle({}); }
  if($('#again')) $('#again').onclick=async()=>{""")
repall(".sb .ptag{", ".result .pfl{font-weight:700;color:var(--hl)}\n.sb .ptag{")

# ---- 107. 比べ合い（数字勝負）の各1本にも脚注を付ける。どの事実を比べたか（勝った側の記事・両者の数字）と、差の倍率を見せる
repall("log.push({t:k+1,side:aw?0:1,d:0,hp:[hp[0],hp[1]],s:intro+' '+res+'（'+sa+'対'+sb+'）'});", "log.push({t:k+1,side:aw?0:1,d:0,hp:[hp[0],hp[1]],s:intro+' '+res+'（'+sa+'対'+sb+'）',mv:['K',RLAB[x.k],'',RLAB[x.k]+'：'+(aw?va+' 対 '+vb:vb+' 対 '+va)]});")

# ---- 108. 都道府県の応援を「県対抗」にする
#   ・どの遊び方の試合でも、勝った記事・負けた記事を対戦数と一緒に送る。サーバーが選手一覧から県に読み替えて、月ごとに県の勝ち・負けを数える
#   ・応援試合は、応援した県の「応援の数」も数える
#   ・都道府県を応援の欄に「今月の県対抗」を出す（勝率の順。試合の少ない県が1位になりすぎないよう、勝ち5・負け5を足してから割る）
#   ・応援試合の共有文は県が主役。共有するURLは ?pref=県名（開くとその県を選んだ状態で応援の欄へ）
repall("function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return;", r"""const PRES_KEY='hk-pres';   // 送る前の試合結果 [勝った記事, 負けた記事, 応援した県]
function presGet(){ try{ const a=JSON.parse(localStorage.getItem(PRES_KEY)||'[]'); return Array.isArray(a)?a:[]; }catch(_){ return []; } }
function presSet(a){ try{ localStorage.setItem(PRES_KEY,JSON.stringify(a.slice(-30))); }catch(_){} }
function presAdd(){ try{ const c=current; if(!c||!c.an||!c.an.r) return; const w=c.an.r.w, p=c.orig&&c.orig.k==='pref'?c.orig.p:'';
  if(w===null){ if(p) presSet([...presGet(),['','',p]]); return; }
  presSet([...presGet(),[F[w][1],F[w===c.ai?c.bi:c.ai][1],p]]); }catch(_){} }
function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; presAdd();""")
repall("  const body=JSON.stringify({n,k,client:clientId()}); let ok=false;", "  const pr=presGet().slice(0,n); const body=JSON.stringify({n,k,r:pr,client:clientId()}); let ok=false;")
repall("  if(ok){ setPend(pend()-n);", "  if(ok){ presSet(presGet().slice(pr.length)); setPend(pend()-n);")
# 今月の県対抗
repall("""    ${o.p?`<div class="fsub">${esc(o.p)}の応援：${n}試合</div>`:''}`;""", """    ${o.p?`<div class="fsub">${esc(o.p)}の応援：${n}試合</div>`:''}<div id="preps"></div><div id="pboard"></div>`;
  prefBoardLater();""")   # 表は応援の欄が画面に入ってから読む（API は後で定義されるので、どのみち読み込みが終わってから）
repall("async function prefBattle(o){", r"""let PBD=null, PBIO=null;   // 今月の県対抗（読み込みは1回。1分ごとに読み直す）
function prefBoardLater(){ const el=$('#pboard'); if(!el) return; if(PBD){ setTimeout(prefBoard,0); return; }   // 一度読んだら、描き直しのたびにすぐ出す
  if(!('IntersectionObserver' in window)){ setTimeout(prefBoard,0); return; }
  if(PBIO) PBIO.disconnect(); PBIO=new IntersectionObserver(es=>{ if(es.some(e=>e.isIntersecting)){ PBIO.disconnect(); PBIO=null; prefBoard(); } },{rootMargin:'200px'}); PBIO.observe(el); }
function prefReps(){ const el=$('#preps'), me=prefGet().p; if(!el||!me) return;   // 選んだ県の代表（種類ごとに上位3つ）
  prefLoad().then(R=>{ const r=R[me]||{}, el=$('#preps'); if(!el||prefGet().p!==me) return; const nm=t=>t.replace(/\s*\(.*\)$/,'');
    el.innerHTML=`<div class="pbd"><div class="pbh">${esc(me)}の代表</div><dl class="preps">${PCATS.filter(k=>(r[k]||[]).length).map(k=>`<dt>${k}</dt><dd>${r[k].slice(0,3).map(t=>esc(nm(t))).join('、')}</dd>`).join('')}</dl></div>`; }); }
function prefBoard(){ prefReps(); const el=$('#pboard'); if(!el||!API) return;
  if(!PBD||Date.now()-PBD.t>60000) PBD={t:Date.now(),p:fetch(API+'/api/pref').then(r=>r.ok?r.json():null).catch(()=>null)};
  PBD.p.then(j=>{ const el=$('#pboard'); if(!el||!j||!Array.isArray(j.rows)) return; const me=prefGet().p;
    const S=j.rows.map(x=>({...x,s:(x.w+5)/(x.w+x.l+10)})).sort((a,b)=>b.s-a.s||b.w-a.w), rk=S.findIndex(x=>x.p===me);
    const T=S.slice(0,10); if(rk>=10) T.push(S[rk]);
    const mon=+String(j.m||'').slice(5,7);
    el.innerHTML=`<div class="pbd"><div class="pbh">${mon?mon+'月の':'今月の'}県対抗<small class="fsub">（勝率順）</small></div>${S.length?`<ol>${T.map(x=>{ const i=S.indexOf(x); return `<li class="${x.p===me?'me':''}"><i>${i+1}</i><b>${esc(x.p)}</b><span>${x.w}勝${x.l}敗${x.c?'・応援'+x.c:''}</span></li>`; }).join('')}</ol>`:'<p class="fsub">まだ試合がありません</p>'}</div>`; }); }
async function prefBattle(o){""")
repall("#pref select{", ".preps{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;margin:0;font-size:14px}.preps dt{color:var(--muted)}.preps dd{margin:0}\n.pbd{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}.pbd .pbh{font-weight:700;margin-bottom:4px}.pbd ol{margin:0;padding:0;list-style:none}.pbd li{display:flex;align-items:baseline;gap:8px;padding:2px 0}.pbd li i{font-style:normal;min-width:1.6em;text-align:right;color:var(--muted);font-size:13px}.pbd li b{flex:1}.pbd li span{color:var(--muted);font-size:13px}.pbd li.me b{color:var(--a)}\n#pref select{")
# 共有文とURL
repall("  share=fitPost(share)+'\\n'+DISC;\n  const SHAREURL=TDY?location.origin+'/?today=1':battleURL();", r"""  const PRF=current.orig&&current.orig.k==='pref'?current.orig:null;
  if(PRF){ const me=F[ai][0], op=F[bi][0];
    share=w===null?`【百科拳典 都道府県を応援】${PRF.p}代表・${me}と${PRF.q}代表・${op}は引き分け。`
      :w===ai?`【百科拳典 都道府県を応援】${PRF.p}代表・${me}が、${PRF.q}代表・${op}に${PRF.rev?'勝って仇を討った！':'勝った！'}${PRF.n+1>=2?`（${PRF.p} ${PRF.n+1}連勝）`:''}`
      :`【百科拳典 都道府県を応援】${PRF.p}代表・${me}は、${PRF.q}代表・${op}に敗れた…。仇を討つ代表は次の試合で`;
    share+=`\nあなたの県も応援しよう #${PRF.p}を応援`; }
  share=fitPost(share)+'\n'+DISC;
  const SHAREURL=TDY?location.origin+'/?today=1':PRF?location.origin+'/?pref='+encodeURIComponent(PRF.p):battleURL();""")
# ?pref=県名 で開いたら、その県を選んで応援の欄へ
repall("\nprefDraw();", r"""
{ const q=new URLSearchParams(location.search).get('pref'); if(q&&PREFS.includes(q)){ const x=prefGet(); x.p=q; prefSet(x); setTimeout(()=>{ const e=$('#pref'); if(e) e.scrollIntoView({block:'start'}); },300); } }
prefDraw();""")

# ---- 109. 都道府県の応援の効果を測る
#   ・?pref=県名 のURLから来た（1日に県ごと1回）、応援試合の結果を共有した、を県ごと・日ごとにサーバーで数える（応援試合の数はサーバーが集計のときに数える）
#   ・名前や個人を表す情報は送らない。動作確認のブラウザ（nostat）は送らない
repall("let PBD=null, PBIO=null;", r"""function prefEv(k,p){ try{ if(!API||NOSTAT||!PREFS.includes(p)) return; fetch(API+'/api/pref/ev',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({k,p}),keepalive:true}).catch(()=>{}); }catch(_){} }
let PBD=null, PBIO=null;""")
repall("  if($('#nshare')) $('#nshare').onclick=", r"""  if(current.orig&&current.orig.k==='pref'){ const P=current.orig.p; let sent=false; ['tw','nshare','copy'].forEach(id=>{ const e=$('#'+id); if(e) e.addEventListener('click',()=>{ if(!sent){ sent=true; prefEv('sh',P); } }); }); }   // 1試合1回
  if($('#nshare')) $('#nshare').onclick=""")
repall("if(q&&PREFS.includes(q)){ const x=prefGet(); x.p=q; prefSet(x);", r"""if(q&&PREFS.includes(q)){ const x=prefGet(); x.p=q; prefSet(x); setTimeout(()=>{ try{ const day=new Date(Date.now()+9*3600e3).toISOString().slice(0,10), key=day+q; if(localStorage.getItem('hk-pin')!==key){ localStorage.setItem('hk-pin',key); prefEv('in',q); } }catch(_){} },0);""")

# ---- 110. トップを絞る。開いた人の多くが1戦もせずに帰るため（2026-11-21：開いた41人のうち遊んだのは3人）
#   ・正面は「今日の一戦」「都道府県を応援」「自由対戦」の3つ。王座戦・百科ダンジョン・見つけるは「ほかの遊び方」にたたむ（押すと開く）
#   ・見出しの下の説明文はなくす（説明に頼らない）
#   ・今日の一戦を観たあとの次の一手は「県を応援する」（主）と「自由対戦で遊ぶ」（副）。戦績表へは補助
#   ・?pref=県名 のURLから来たら、そのまま応援試合を始める
repall('    <p class="lede">勝敗も技も、記事に書かれた事実だけで決まります。まずは「今日の一戦」からどうぞ。</p>\n', '')
_th = '  <section id="throne" class="card" hidden aria-live="polite"></section>\n'
_a = s.index('  <section id="dg" class="card"'); _b = s.index('</section>', _a) + len('</section>\n')
_dg = s[_a:_b]
repall('\n' + _th, '\n'); repall(_dg, '')
repall('  <section id="find" class="card">', '  <div class="morebox"><h2 class="moreh">ほかの遊び方</h2>\n'
  '  <details class="more"><summary><b>王座戦</b><small>いまの王者に挑み、勝てば王座を奪う</small></summary>\n' + _th + '  </details>\n'
  '  <details class="more"><summary><b>百科ダンジョン</b><small>リンクの扉をくぐって、どこまで潜れるか</small></summary>\n' + _dg + '  </details>\n'
  '  <details class="more"><summary><b>見つける</b><small>仲間さがし・あなたの代表戦</small></summary>\n  <section id="find" class="card">')
repall('\n  <dialog id="famdlg"', '\n  </details></div>\n  <dialog id="famdlg"')
repall("#ring[hidden]+.toc,", """.morebox{margin-top:8px}.morebox .moreh{font-family:var(--f-display);font-weight:400;font-size:20px;margin:0 0 6px}
details.more{border-top:1px solid var(--line)}details.more:last-child{border-bottom:1px solid var(--line)}
details.more>summary{list-style:none;cursor:pointer;padding:12px 2px;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px}
details.more>summary::-webkit-details-marker{display:none}details.more>summary::after{content:'＋';margin-left:auto;color:var(--muted)}details.more[open]>summary::after{content:'−'}
details.more>summary small{color:var(--muted);font-size:13px}details.more>section{margin-bottom:12px}details.more>section>.sechead:first-child{display:none}
#ring[hidden]+.toc,""")
# たたんだ欄の中へ移るときは、先に開く（王座戦の「挑む」、目次など）
repall("/* ---------- 記録（この端末だけ） ---------- */\n", """/* ---------- 記録（この端末だけ） ---------- */
{ const siv=Element.prototype.scrollIntoView; Element.prototype.scrollIntoView=function(...a){ const d=this.closest&&this.closest('details.more'); if(d&&!d.open) d.open=true; return siv.apply(this,a); }; }
""")
# 目次の並びも正面に合わせる
_t = s.index('<nav class="toc"'); _u = s.index('</ol></nav>', _t)
_li = {k: re.search(r'    <li><a href="#' + k + r'".*?</li>\n', s[_t:_u]).group(0) for k in ('today', 'throne', 'dg', 'pref', 'setup', 'find')}
s = s[:_t] + s[_t:_u].replace(''.join(_li[k] for k in ('today', 'throne', 'dg', 'pref', 'setup', 'find')), ''.join(_li[k] for k in ('today', 'pref', 'setup', 'throne', 'dg', 'find'))) + s[_u:]
# 今日の一戦のあと
repall("""      <button type="button" class="btn big" id="tdback">今日の一戦の戦績表へ</button>
      <button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>`""", """      <button type="button" class="btn big" id="topref">県を応援する</button>
      <button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>
      <div style="flex-basis:100%"><button type="button" class="btn small" id="tdback">今日の一戦の戦績表へ</button></div>`""")
repall("  if($('#tdback')) $('#tdback').onclick=", "  if($('#topref')) $('#topref').onclick=()=>{ const p=$('#pref'); if(p) p.scrollIntoView({behavior:'smooth',block:'start'}); };\n  if($('#tdback')) $('#tdback').onclick=")
# ?pref=県名 で来たら応援試合を始める
repall("setTimeout(()=>{ const e=$('#pref'); if(e) e.scrollIntoView({block:'start'}); },300); } }", "setTimeout(()=>{ prefBattle({}); },300); } }")

# ---- 111. 王座戦を「見える目玉」にする
#   ・（見出しの下の王者の帯は、正面の流れがぶれるので試してやめた：2026-11-21）
#   ・自由対戦・県の応援で勝った記事で、そのまま王者に挑める（「勝者で王者に挑む」。挑戦の欄に記事名を入れた状態で開く）
repall("function renderThrone(d,msg){", r"""function goThrone(t){ THOPEN=true; const th=$('#throne'); if(!th) return; th.scrollIntoView({behavior:'smooth',block:'start'}); const x=$('#thx'); if(x) x.open=true;
  const inp=$('#chT'); if(!inp) return; if(t&&t!==champTitle()){ inp.value=t; CHOPT=new Set([t]); inp.dispatchEvent(new Event('change')); }
  setTimeout(()=>{ (t&&$('#chf button')&&!$('#chf button').disabled?$('#chN'):inp).focus({preventScroll:true}); },400); }
function renderThrone(d,msg){""")
repall("    </div>\n  </div>\n  ${false&&gloss.length?", r"""    </div>
    ${!TDY&&!M&&w!==null&&THRONE&&!isChamp(w)&&!(current.orig&&current.orig.k==='dg')?'<div class="next"><button type="button" class="btn" id="tothr">勝者で王者に挑む</button></div>':''}
  </div>
  ${false&&gloss.length?""")
repall("  if($('#topref')) $('#topref').onclick=", "  if($('#tothr')) $('#tothr').onclick=()=>goThrone(F[w][1]);\n  if($('#topref')) $('#topref').onclick=")

# ---- 112. 来訪の数え方を直す（2026-11-22：パソコンの来訪38件が1件も遊んでおらず、検索エンジンの巡回などの機械と見られたため）
#   ・自動操作のブラウザ（navigator.webdriver）と、機械の名前を名乗るブラウザは数えない
#   ・画面を触る・スクロールする・キーを押すまで数えない（巡回する機械は触らない）
#   ・どこから入ったか（top：トップ、today：今日の一戦、pref：県応援の入口、battle：共有された対戦、c：王座戦の記録、hall：殿堂）も送る
repall("setTimeout(sendVisit,1500);", r"""{ const bot=(()=>{ try{ return !!navigator.webdriver||/bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|embedly|python|curl|wget/i.test(navigator.userAgent||''); }catch(_){ return true; } })();
  if(!bot){ const go=()=>{ ['pointerdown','scroll','keydown','touchstart'].forEach(e=>removeEventListener(e,go,true)); sendVisit(); };
    ['pointerdown','scroll','keydown','touchstart'].forEach(e=>addEventListener(e,go,{capture:true,passive:true})); } }""")
repall("body:JSON.stringify({client:clientId(),ref,mob,fresh})", "body:JSON.stringify({client:clientId(),ref,mob,fresh,land:LAND})")
repall("function sendVisit(){", r"""const LAND=(()=>{ try{ const q=new URLSearchParams(location.search); return q.has('pref')?'pref':q.has('today')?'today':q.has('c')?'c':q.has('hall')?'hall':(q.has('a')&&q.has('b'))?'battle':[...q.keys()].filter(k=>!['nostat','v'].includes(k)).length?'other':'top'; }catch(_){ return 'other'; } })();   // 入ってきたときのURLで決める（あとで書き換わる前）
function sendVisit(){""")

# ---- 113. 数えない印（nostat）のブラウザでホーム画面に追加したときも、Webアプリが ?nostat=1 で開くようにする
#   iPhone のホーム画面のWebアプリは Safari と別の保存場所を持ち、manifest の start_url（./）で開くため、Safari の印が引き継がれない
#   印のあるブラウザでは、manifest を start_url が ./?nostat=1 のもの（manifest-nostat.webmanifest）に差し替える
repall("/* ---------- 記録（この端末だけ） ---------- */\n", r"""/* ---------- 記録（この端末だけ） ---------- */
setTimeout(()=>{ try{ if(NOSTAT){ const m=document.querySelector('link[rel="manifest"]'); if(m) m.href='manifest-nostat.webmanifest'; } }catch(_){} },0);
""")

# ---- 114. 数えない印の確認と切り替え：印のあるブラウザでは、見出しの上の小さな文字に「・計測なし」と出す。その文字を5回続けて押すと印を付け外しできる（ホーム画面のWebアプリでも使える）
repall("/* ---------- 記録（この端末だけ） ---------- */\n", r"""/* ---------- 記録（この端末だけ） ---------- */
setTimeout(()=>{ try{ const e=document.getElementById('eyebrow'); if(!e) return; const show=()=>document.documentElement.classList.toggle('nostat',localStorage.getItem('hk-nostat')==='1'); show();
  let n=0, t=0; e.addEventListener('click',()=>{ const now=Date.now(); n=now-t<800?n+1:1; t=now; if(n>=5){ n=0; if(localStorage.getItem('hk-nostat')==='1') localStorage.removeItem('hk-nostat'); else localStorage.setItem('hk-nostat','1'); show(); } }); }catch(_){} },0);
""")
repall(".eyebrow{", ".nostat #eyebrow::after{content:'・計測なし'}\n.eyebrow{")

# ---- 115. 「今日の一戦の戦績表へ」を押しても戦績表が見えないことがある（なめらかなスクロールが途中で止まる）。戦績表そのものへ、すぐに移る
repall("if($('#tdback')) $('#tdback').onclick=()=>{ const c=$('#today .tdcal'); if(c) c.open=true; $('#today').scrollIntoView({behavior:'smooth',block:'start'}); };", "if($('#tdback')) $('#tdback').onclick=()=>{ const c=$('#today .tdcal'); if(c) c.open=true; const t=c||$('#today'); t.scrollIntoView({block:'start'}); settleTo(t); };")

# ---- 116. 試合の演出。技名のカットインと、打撃の手応え
#   ・技が出るたびに、技名の帯を攻撃した側から画面に走らせる（大きな一撃は帯を太く・長く）
#   ・受けた側の札が揺れ、ダメージの数字が飛び出して消える。HPの棒は減った分が一瞬白く残ってから縮む
#   ・大きな一撃（とどめか、相手の最大HPの45%以上）は、画面が一瞬光る
#   ・方針は「真面目にバカに派手に」：大きな一撃には、受けた側に擬音（ドゴォ！など）を大きく出し、帯に「必殺」の札を付ける
#   ・端末で「視差効果を減らす」を選んでいる人には、揺れ・光・帯の動きを出さない（帯は動かさずに短く出す）
repall("  const items=[...ring.querySelectorAll('#log li')]; let k=0;", r"""  const items=[...ring.querySelectorAll('#log li')]; let k=0;
  const trSync=(idx,now)=>{ const l=r.log[idx]; if(!l||!r.max) return; ['A','B'].forEach((s,j)=>{ const tr=$('#hptr'+s); if(!tr) return; const w=(l.hp[j]/r.max[j]*100)+'%';   // 白い残りは、減ったときは少し遅れて、増えたとき・飛ばしたときはすぐに追いつく
      if(now||parseFloat(tr.style.width)<=l.hp[j]/r.max[j]*100){ tr.style.transition='none'; tr.style.width=w; void tr.offsetWidth; tr.style.transition=''; } else setTimeout(()=>{ tr.style.width=w; },450); }); };
  ['A','B'].forEach(s=>{ const h=$('#hp'+s); if(h&&h.parentElement){ h.parentElement.classList.add('fxbar'); const t=document.createElement('b'); t.className='hptr'; t.id='hptr'+s; t.style.width='100%'; h.parentElement.prepend(t); } });
  const fxHit=idx=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai) return; const sb=$('#sb'); if(!sb) return; const atk=l.side===0?'A':'B', def=l.side===0?'B':'A';
    const mv=l.mv&&l.mv[1]; const tgtHp=l.side===0?l.hp[1]:l.hp[0]; const big=l.d>0&&r.max&&(tgtHp<=0||l.d>=r.max[l.side===0?1:0]*0.45);   // 大きな一撃：とどめか、相手の最大HPの45%以上
    if(mv){ sb.querySelectorAll('.cutin').forEach(e=>e.remove()); const c=document.createElement('div'); c.className='cutin '+atk+' k-'+String(l.mv[0]||'STRIKE')+(big?' big':'')+(big&&mv.length>=11?' xlong':big&&mv.length>=8?' long':'')+(reduce?' still':'');   /* 大技は真ん中に出し、長い技名は文字を小さくして見切れないように */ const fact=String(l.mv[2]||'').trim(); c.innerHTML='<span>'+(big?'<small>必殺</small>':'')+esc(mv)+'！'+(fact&&fact!==mv&&fact.length<=24?'<em>'+esc(fact)+'</em>':'')+'</span>';   /* 技の元になった事実を添える（作品ラッシュ！ 登録作品45件 など） */ sb.append(c); setTimeout(()=>c.remove(),big?1100:850); }
    if(l.d>0){ const box=sb.querySelector('.sb.'+def); if(box){ if(!reduce){ box.classList.remove('shake'); void box.offsetWidth; box.classList.add('shake'); }
        const n=document.createElement('span'); n.className='dmgfly'+(big?' big':''); n.textContent='−'+l.d; box.append(n); setTimeout(()=>n.remove(),900); }
      if(big&&!reduce){ ring.classList.remove('flash'); void ring.offsetWidth; ring.classList.add('flash');
        const box2=sb.querySelector('.sb.'+def); if(box2){ const o=document.createElement('span'); o.className='onom'; o.textContent=['ドゴォ！','バキィ！','ズドン！','ドーン！','メキィ！','グシャァ！'][(idx*7+l.d)%6]; box2.append(o); setTimeout(()=>o.remove(),1000); } } } };""")
repall("items[k].classList.remove('hide'); items[k].classList.add('pop'); setHP(k);", "items[k].classList.remove('hide'); items[k].classList.add('pop'); setHP(k); fxHit(k);")
repall(".scoreboard.done{position:relative}", r""".scoreboard.done{position:relative}
.scoreboard{overflow:visible}.scoreboard .sb{position:relative}
.fxbar{position:relative}.fxbar>i{position:relative;z-index:1}.fxbar .hptr{position:absolute;top:0;bottom:0;background:#fff;opacity:.85;transition:width .5s ease-out;z-index:0}.sb.A .hptr{left:0}.sb.B .hptr{right:0}
.cutin{position:absolute;left:0;right:0;top:100%;margin-top:6px;pointer-events:none;overflow:hidden;z-index:6;display:flex}
.cutin span{--cc:#e8202a;--cs:#ffd400;position:relative;display:inline-block;padding:8px 18px 9px;font-family:var(--f-display);font-size:24px;line-height:1.1;color:var(--cs);-webkit-text-stroke:.8px #111;paint-order:stroke fill;text-shadow:2px 2px 0 #111,-1px -1px 0 #111,1px -1px 0 #111,-1px 1px 0 #111;white-space:nowrap;border:3px solid #111;border-radius:2px;box-shadow:5px 5px 0 #111;background:radial-gradient(circle,rgba(0,0,0,.28) 1.3px,transparent 1.7px) 0 0/7px 7px,var(--cc)}
.cutin.A span{border-left:10px solid var(--a);animation:cutL .85s cubic-bezier(.2,.8,.2,1) both}.cutin.B{justify-content:flex-end}.cutin.B span{border-right:10px solid var(--b);animation:cutR .85s cubic-bezier(.2,.8,.2,1) both}
.cutin.k-SUMMON span{--cc:#7b2ff2;--cs:#fff}.cutin.k-HEAL span{--cc:#18a558;--cs:#fff}.cutin.k-GUARD span{--cc:#1f6feb;--cs:#fff}.cutin.k-MULTI span{--cc:#ff7a00;--cs:#fff}.cutin.k-BIND span,.cutin.k-SLOW span{--cc:#9b30d9;--cs:#fff}.cutin.k-K span{--cc:#111;--cs:var(--hl)}
.cutin span::after{content:'';position:absolute;top:-3px;bottom:-3px;width:46px;background:repeating-linear-gradient(90deg,#111 0 3px,transparent 3px 9px);opacity:.55}.cutin.A span::after{right:100%;margin-right:12px}.cutin.B span::after{left:100%;margin-left:12px}
.cutin.big{margin-top:16px;overflow:visible;justify-content:center!important;padding:0 26px}.cutin.big span{animation:burstIn 1.1s cubic-bezier(.2,1.5,.4,1) both!important;white-space:nowrap;text-align:center}.cutin.big.still span{animation:none!important;transform:rotate(-5deg)}.cutin.big.long span{font-size:22px;padding:14px 24px 16px}.cutin.big.xlong span{font-size:17px;padding:12px 20px 14px}
@keyframes burstIn{0%{transform:scale(.2) rotate(-12deg);opacity:0}18%{transform:scale(1.12) rotate(-4deg);opacity:1}30%{transform:scale(1) rotate(-5deg)}82%{transform:scale(1) rotate(-5deg);opacity:1}100%{transform:scale(1.15) rotate(-5deg);opacity:0}}
.cutin.big span{font-size:30px;padding:16px 30px 18px;border:none;box-shadow:none;background:none;color:#fff;text-shadow:4px 4px 0 #111;animation-duration:1.1s}
.cutin.big span::before{content:'';position:absolute;inset:-14px -22px;z-index:-1;background:radial-gradient(circle,rgba(0,0,0,.3) 1.5px,transparent 2px) 0 0/8px 8px,var(--cc);filter:drop-shadow(5px 5px 0 #111);clip-path:polygon(50% 0,58% 18%,75% 4%,72% 26%,96% 18%,82% 38%,100% 50%,82% 60%,96% 82%,72% 74%,75% 96%,58% 82%,50% 100%,42% 82%,25% 96%,28% 74%,4% 82%,18% 60%,0 50%,18% 38%,4% 18%,28% 26%,25% 4%,42% 18%)}
.cutin span em{display:block;font-style:normal;font-family:inherit;font-size:13px;line-height:1.3;margin-top:3px;color:#fff;-webkit-text-stroke:0;text-shadow:1px 1px 0 #111;letter-spacing:.02em}.cutin.big span em{font-size:14px}
.cutin.big span::after{display:none}.cutin.big small{background:var(--hl);color:#111;-webkit-text-stroke:0;text-shadow:none;border:2px solid #111}
.cutin.still span{animation:none}.cutin small{font-size:.55em;background:#fff;color:#111;border-radius:3px;padding:1px 5px;margin-right:8px;vertical-align:middle;letter-spacing:.1em}
.onom{position:absolute;top:14px;font-family:var(--f-display);font-size:34px;color:var(--hl);-webkit-text-stroke:2px #111;paint-order:stroke fill;white-space:nowrap;pointer-events:none;z-index:7;animation:onom 1s ease-out both}.sb.A .onom{left:4px}.sb.B .onom{right:4px}
@keyframes onom{0%{transform:rotate(-14deg) scale(.3);opacity:0}15%{transform:rotate(-8deg) scale(1.35);opacity:1}30%{transform:rotate(-10deg) scale(1)}80%{opacity:1}100%{transform:translateY(-14px) rotate(-10deg) scale(1.05);opacity:0}}
@keyframes cutL{0%{transform:translateX(-110%) skewX(-12deg)}18%{transform:translateX(0) skewX(-12deg)}80%{transform:translateX(0) skewX(-12deg);opacity:1}100%{transform:translateX(30%) skewX(-12deg);opacity:0}}
@keyframes cutR{0%{transform:translateX(110%) skewX(12deg)}18%{transform:translateX(0) skewX(12deg)}80%{transform:translateX(0) skewX(12deg);opacity:1}100%{transform:translateX(-30%) skewX(12deg);opacity:0}}
.sb.shake{animation:shake .35s ease-out}
@keyframes shake{0%,100%{transform:translateX(0)}20%{transform:translateX(-6px)}40%{transform:translateX(5px)}60%{transform:translateX(-3px)}80%{transform:translateX(2px)}}
.dmgfly{position:absolute;top:-4px;font-family:var(--f-display);font-size:18px;color:var(--hl-ink);background:var(--hl);border-radius:4px;padding:0 6px;pointer-events:none;animation:dfly .9s ease-out both}.sb.A .dmgfly{left:0}.sb.B .dmgfly{right:0}.dmgfly.big{font-size:24px}
@keyframes dfly{0%{transform:translateY(6px) scale(.7);opacity:0}20%{transform:translateY(-6px) scale(1.15);opacity:1}100%{transform:translateY(-26px) scale(1);opacity:0}}
.ring.flash::after{content:'';position:fixed;inset:0;background:#fff;pointer-events:none;z-index:50;animation:flash .25s ease-out both}
@keyframes flash{0%{opacity:.7}100%{opacity:0}}""")

# ---- 117. 試合の演出。選手入場とVS、決着の溜め
#   ・始まりに、画面いっぱいの入場：青と赤の斜めの幕が左右から入り、稲妻の線が走って、巨大な「VS」が衝撃波と閃光・画面の揺れと共に落ちてくる（約1.9秒。ダンジョンと「視差効果を減らす」では出さない）
#   ・とどめの一撃の前に一拍置いて（約0.9秒）、点数板を赤く脈打たせる
#   ・決着したら「決着！」（番狂わせなら「番狂わせ！」、引き分けなら「引き分け」）の判を押す
repall("  step(); window.__fnStep=step; window.__fnIv=reduce?350:1000; timer=setInterval(step,window.__fnIv);", r"""  const noIntro=reduce||(current.orig&&current.orig.k==='dg');
  const subOf=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; };
  let introT=null; const begin=()=>{ introT=null; document.querySelectorAll('.intro').forEach(o=>o.remove()); step(); window.__fnStep=step; window.__fnIv=reduce?350:1000; timer=setInterval(step,window.__fnIv); };
  if(noIntro) begin();
  else { const o=document.createElement('div'); o.className='intro';
    o.innerHTML=`<div class="inwrap"><div class="inbg"></div><div class="inA"><span class="cn">青コーナー</span><b>${esc(F[ai][0])}</b>${subOf(ai)?`<small>${esc(subOf(ai))}</small>`:''}</div><div class="inB"><span class="cn">赤コーナー</span><b>${esc(F[bi][0])}</b>${subOf(bi)?`<small>${esc(subOf(bi))}</small>`:''}</div><div class="inslash"></div><div class="inring"></div><div class="invs">VS</div><div class="inflash"></div></div>`;
    document.body.append(o); introT=setTimeout(begin,1900); }""")
repall("  $('#skip').onclick=()=>{ clearInterval(timer);", "  $('#skip').onclick=()=>{ if(introT){ clearTimeout(introT); introT=null; document.querySelectorAll('.intro').forEach(o=>o.remove()); } clearInterval(timer);")
# とどめの前の溜めと、決着の判
repall("  const step=()=>{ if(k>=items.length){ clearInterval(timer); showResult(); return; }", r"""  const finIdx=(()=>{ let f=-1; r.log.forEach((l,i)=>{ if(l.side>=0&&!l.kai&&l.d>0) f=i; }); return f; })(); let held=false;
  const stamp=()=>{ const sb=$('#sb'); if(!sb||sb.querySelector('.kostamp')) return; const s=document.createElement('div'); const up=an.upset||/番狂わせ/.test(an.tlabel||'');
    s.className='kostamp'+(r.w===null?' draw':up?' up':''); s.textContent=r.w===null?'引き分け':up?'番狂わせ！':'決着！'; sb.append(s); };
  const step=()=>{ if(k===finIdx&&!held&&!reduce&&timer){ held=true; clearInterval(timer); ring.classList.add('tension'); setTimeout(()=>{ ring.classList.remove('tension'); step(); timer=setInterval(step,window.__fnIv); },900); return; }
    if(k>=items.length){ clearInterval(timer); stamp(); showResult(); if(follow) setTimeout(()=>{ const rs=$('#res'); if(rs) rs.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start'}); },700); return; }   /* 最後まで自動で追っていたら、決着の判を見せてから結果へ送る */""")
repall("while(k<items.length){ items[k].classList.remove('hide'); k++; } setHP(items.length-1); showResult();", "while(k<items.length){ items[k].classList.remove('hide'); k++; } setHP(items.length-1); trSync(items.length-1,true); stamp(); showResult();")
repall(".cutin{position:absolute;", r""".ring{position:relative}
.intro{position:fixed;inset:0;z-index:60;overflow:hidden;pointer-events:none;background:#05081a;animation:inOut 1.9s ease both}
.inwrap{position:absolute;inset:0;animation:inShake .4s .62s ease-out both}
.inbg{position:absolute;inset:-60%;background:repeating-conic-gradient(from 0deg,rgba(255,255,255,.09) 0 3deg,transparent 3deg 11deg);animation:inSpin 5s linear infinite}
.inA,.inB{position:absolute;left:0;right:0;display:flex;flex-direction:column;justify-content:center;gap:6px;padding:0 22px;color:#fff}
.inA{top:0;height:55%;padding-bottom:9%;background:linear-gradient(135deg,#0a1f7a 0%,#2357ff 70%,#6f9bff 100%);clip-path:polygon(0 0,100% 0,100% 64%,0 100%);animation:inL .5s cubic-bezier(.2,.9,.2,1.15) both}
.inB{bottom:0;height:55%;padding-top:9%;align-items:flex-end;text-align:right;background:linear-gradient(315deg,#7a0a16 0%,#ff2d47 70%,#ff8a99 100%);clip-path:polygon(0 36%,100% 0,100% 100%,0 100%);animation:inR .5s .12s cubic-bezier(.2,.9,.2,1.15) both}
.intro .cn{display:inline-block;align-self:flex-start;font-weight:900;font-size:13px;letter-spacing:.25em;padding:3px 12px;background:#fff;color:#0a1f7a;transform:skewX(-14deg)}.inB .cn{align-self:flex-end;color:#7a0a16}
.intro b{display:block;font-family:var(--f-display);font-weight:400;font-size:clamp(30px,10.5vw,64px);line-height:1.05;word-break:break-all;transform:skewX(-8deg);text-shadow:0 5px 0 rgba(0,0,0,.45),0 0 28px rgba(255,255,255,.55)}
.intro small{font-size:13px;letter-spacing:.12em;opacity:.9}
.inslash{position:absolute;left:-20%;right:-20%;top:50%;height:8px;margin-top:-4px;background:#fff;transform:rotate(-17deg) scaleX(0);box-shadow:0 0 18px 6px rgba(255,255,255,.8),0 0 60px 20px rgba(255,220,0,.45);animation:inSlash .25s .45s ease-out forwards}
.invs{position:absolute;left:50%;top:50%;font-family:var(--f-display);font-size:clamp(90px,34vw,180px);line-height:1;color:var(--hl);-webkit-text-stroke:5px #111;paint-order:stroke fill;text-shadow:0 0 40px rgba(255,212,0,.9),0 8px 0 rgba(0,0,0,.5);transform:translate(-50%,-50%) scale(4) rotate(-14deg);opacity:0;animation:inVS .42s .55s cubic-bezier(.2,1.7,.4,1) forwards}
.inring{position:absolute;left:50%;top:50%;width:60px;height:60px;margin:-30px 0 0 -30px;border:8px solid #fff;border-radius:50%;opacity:0;animation:inRing .7s .62s ease-out forwards}
.inflash{position:absolute;inset:0;background:#fff;opacity:0;animation:inFlash .35s .6s ease-out forwards}
@keyframes inL{from{transform:translateX(-110%)}to{transform:none}}@keyframes inR{from{transform:translateX(110%)}to{transform:none}}
@keyframes inSpin{to{transform:rotate(360deg)}}
@keyframes inSlash{to{transform:rotate(-17deg) scaleX(1)}}
@keyframes inVS{0%{transform:translate(-50%,-50%) scale(4) rotate(-14deg);opacity:0}100%{transform:translate(-50%,-50%) scale(1) rotate(-8deg);opacity:1}}
@keyframes inRing{0%{transform:scale(.5);opacity:1}100%{transform:scale(12);opacity:0}}
@keyframes inFlash{0%{opacity:.85}100%{opacity:0}}
@keyframes inShake{0%,100%{transform:none}15%{transform:translate(-10px,6px)}30%{transform:translate(9px,-7px)}45%{transform:translate(-7px,-4px)}60%{transform:translate(6px,5px)}80%{transform:translate(-3px,2px)}}
@keyframes inOut{0%{opacity:0}5%{opacity:1}88%{opacity:1}100%{opacity:0}}
.ring.tension #sb .tick{animation:tens .3s ease-in-out infinite alternate;background:var(--b);color:#fff;border-radius:4px}
@keyframes tens{from{transform:scale(1)}to{transform:scale(1.35)}}
.kostamp{position:absolute;left:50%;top:100%;margin-top:4px;z-index:8;font-family:var(--f-display);font-size:30px;color:#fff;background:var(--b);padding:4px 16px;border:3px solid #fff;border-radius:6px;box-shadow:0 4px 0 rgba(0,0,0,.3);pointer-events:none;white-space:nowrap;animation:stampIn .45s cubic-bezier(.3,1.6,.5,1) both,stampOut .4s 1.8s ease-in forwards}
.kostamp.up{background:var(--hl);color:var(--hl-ink)}.kostamp.draw{background:#555}
@keyframes stampIn{from{transform:translateX(-50%) scale(2.6) rotate(-14deg);opacity:0}to{transform:translateX(-50%) scale(1) rotate(-6deg);opacity:1}}
@keyframes stampOut{to{opacity:0;transform:translateX(-50%) scale(1.1) rotate(-6deg)}}
.cutin{position:absolute;""")

# ---- 118. 試合の演出。技ごとの専用演出と、解説の吹き出し
#   ・召喚：呼ばれた記事の札が上から降ってきて「加勢」の判が付く
#   ・連撃：受けた側に小さな打撃が続けて入る（数は実況の「N連撃」から）
#   ・守り：攻めた側に「受け流し」の盾が光る
#   ・回復：攻めた側に緑の「＋N」が浮かぶ
#   ・鈍らせる：受けた側に「鈍った…」の札がぐるぐる回る
#   ・比べ合い：両者の数字を並べ、勝った側の数字を大きく出す
#   ・解説は、解説者の札から出る吹き出しにする（「解説「…」」の囲みは外す）
repall("  const step=()=>{ if(k===finIdx", r"""  ring.querySelectorAll('#log li.kai .bub').forEach(b=>{ b.innerHTML=b.innerHTML.replace(/^解説「([\s\S]*)」$/,'$1'); });
  const fxKind=idx=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai||!l.mv) return; const sb=$('#sb'); if(!sb) return; const atk=l.side===0?'A':'B', def=l.side===0?'B':'A';
    const A=sb.querySelector('.sb.'+atk), D=sb.querySelector('.sb.'+def); const kd=l.mv[0], desc=String(l.mv[3]||''), add=(box,cls,html,ms)=>{ if(!box) return; const e=document.createElement('span'); e.className=cls; e.innerHTML=html; box.append(e); setTimeout(()=>e.remove(),ms||1100); };
    const hl=String(l.s||'').match(/HPを(\d+)回復/); if(hl) add(A,'fxheal','＋'+hl[1]);
    if(kd==='SUMMON'){ const nm=(Array.isArray(l.mv[7])&&l.mv[7][0]&&l.mv[7][0][0])||String(l.mv[2]||'').split(/[と、,]/)[0].trim(); if(nm) add(A,'fxsum','<b>'+esc(nm)+'</b><i>加勢</i>',1300); }
    else if(kd==='MULTI'&&!reduce){ const n=Math.min(6,+((String(l.s||'').match(/(\d+)連撃/)||[])[1])||3); for(let j=1;j<n;j++) setTimeout(()=>{ if(D){ D.classList.remove('shake'); void D.offsetWidth; D.classList.add('shake'); } add(D,'fxjab','ドッ',500); },120*j); }
    else if(kd==='GUARD') add(A,'fxguard','受け流し',1000);
    else if(kd==='SLOW'||kd==='BIND') add(D,'fxslow','鈍った…',1200);
    else if(an.type==='kurabe'&&kd==='K'){ const m=desc.match(/：(.+?) 対 (.+)$/); if(m){ const c=document.createElement('div'); c.className='fxcmp '+atk; c.innerHTML='<span class="w">'+esc(m[1])+'</span><span class="v">対</span><span class="l">'+esc(m[2])+'</span>'; sb.querySelectorAll('.fxcmp').forEach(e=>e.remove()); sb.append(c); setTimeout(()=>c.remove(),900); } } };
  const step=()=>{ if(k===finIdx""")
repall("setHP(k); fxHit(k);", "setHP(k); trSync(k); fxHit(k); fxKind(k);")
repall(".cutin{position:absolute;", r""".fxheal{position:absolute;top:-6px;font-family:var(--f-display);font-size:22px;color:#1a9b4b;-webkit-text-stroke:1px #fff;paint-order:stroke fill;pointer-events:none;animation:dfly 1.1s ease-out both}.sb.A .fxheal{left:30%}.sb.B .fxheal{right:30%}
.fxsum{position:absolute;top:-58px;display:flex;align-items:center;gap:6px;background:var(--card,#fff);border:2px solid #111;border-radius:6px;padding:4px 8px;box-shadow:0 3px 0 rgba(0,0,0,.25);white-space:nowrap;max-width:80vw;pointer-events:none;z-index:7;animation:sumDrop 1.3s cubic-bezier(.3,1.4,.5,1) both}.sb.A .fxsum{left:0}.sb.B .fxsum{right:0}
.fxsum b{font-size:14px;overflow:hidden;text-overflow:ellipsis}.fxsum i{font-style:normal;font-family:var(--f-display);font-size:13px;color:#fff;background:var(--b);border-radius:3px;padding:1px 6px;transform:rotate(-8deg)}
@keyframes sumDrop{0%{transform:translateY(-60px);opacity:0}25%{transform:translateY(0);opacity:1}80%{opacity:1}100%{opacity:0}}
.fxjab{position:absolute;top:2px;font-family:var(--f-display);font-size:16px;color:var(--hl-ink);background:var(--hl);border-radius:3px;padding:0 4px;pointer-events:none;animation:dfly .5s ease-out both}.sb.A .fxjab{left:40%}.sb.B .fxjab{right:40%}
.fxguard{position:absolute;top:-8px;font-size:13px;font-weight:700;color:#fff;background:#2b6cb0;border:2px solid #fff;border-radius:12px 12px 12px 2px;padding:2px 8px;pointer-events:none;box-shadow:0 0 0 3px rgba(43,108,176,.35);animation:guard 1s ease-out both}.sb.A .fxguard{left:20%}.sb.B .fxguard{right:20%}
@keyframes guard{0%{transform:scale(.4);opacity:0}25%{transform:scale(1.1);opacity:1;box-shadow:0 0 0 10px rgba(43,108,176,.15)}80%{opacity:1}100%{opacity:0}}
.fxslow{position:absolute;top:-6px;font-size:13px;font-weight:700;color:#6b4bb0;background:#efe8ff;border-radius:10px;padding:2px 8px;pointer-events:none;animation:slow 1.2s ease-in-out both}.sb.A .fxslow{left:20%}.sb.B .fxslow{right:20%}
@keyframes slow{0%{transform:rotate(0) scale(.5);opacity:0}20%{opacity:1;transform:rotate(-8deg) scale(1)}50%{transform:rotate(8deg)}80%{opacity:1;transform:rotate(-6deg)}100%{opacity:0}}
.fxcmp{position:absolute;left:0;right:0;top:100%;margin-top:54px;display:flex;justify-content:center;align-items:baseline;gap:10px;pointer-events:none;z-index:6;font-family:var(--f-display);animation:cmp .9s ease-out both}
.fxcmp .w{font-size:26px;color:var(--hl-ink);background:var(--hl);padding:2px 8px;border-radius:4px}.fxcmp .v{font-size:14px;color:var(--muted)}.fxcmp .l{font-size:15px;color:var(--muted)}.fxcmp.B{flex-direction:row-reverse}
@keyframes cmp{0%{transform:scale(.6);opacity:0}20%{transform:scale(1.1);opacity:1}80%{opacity:1}100%{opacity:0}}
.log li.kai{display:flex;align-items:flex-start;gap:8px}.log li.kai .t{display:none}.log li.kai::before{content:'解説';flex:none;font-size:11px;font-weight:700;color:#fff;background:#555;border-radius:50%;width:38px;height:38px;display:flex;align-items:center;justify-content:center}
.ring .log li.kai .bub{position:relative;background:var(--card,#fff);border:1px solid var(--line);border-radius:12px;padding:8px 12px;color:var(--ink,#222);font-weight:500;box-shadow:none}.ring .log li.kai .bub::before{content:'';position:absolute;left:-7px;top:12px;border:7px solid transparent;border-right-color:var(--line);border-left:0}
.cutin{position:absolute;""")

# ---- 119. 解説を「百科審判員」として擬人化する
#   ・名前に Wikipedia は使わない（公式の人物と誤解されないように。サービス名と同じ考え方）
#   ・アイコンは手描きのSVG（白黒の審判服・笛・丸めがね）。表情は5つ（ふつう・驚き・したり顔・冷や汗・興奮）で、解説の言葉から選ぶ
#   ・吹き出しは漫画の吹き出しのように、太い縁取りと、本体からなめらかにつながる尻尾にする
repall("  const fxKind=idx=>{", r"""  const judgeSvg=f=>{ const eye={calm:'<circle cx="19" cy="25" r="2"/><circle cx="29" cy="25" r="2"/>',shock:'<circle cx="19" cy="25" r="3.6" fill="#fff" stroke="#111" stroke-width="1.6"/><circle cx="29" cy="25" r="3.6" fill="#fff" stroke="#111" stroke-width="1.6"/><circle cx="19" cy="25" r="1.3"/><circle cx="29" cy="25" r="1.3"/>',smug:'<path d="M15.5 25.5q3.5-2.5 7 0M25.5 25.5q3.5-2.5 7 0" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',sweat:'<circle cx="19" cy="25.5" r="1.7"/><circle cx="29" cy="25.5" r="1.7"/>',hype:'<path d="M16 23l4 2.5-4 2.5M32 23l-4 2.5 4 2.5" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'}[f];
    const brow={calm:'M15 19.5h7M26 19.5h7',shock:'M15 17q3.5-2.5 7-.5M26 16.5q3.5-2 7 .5',smug:'M15 20.5l7-1.5M26 18.5l7 2',sweat:'M15 18.5l7 1.5M26 20l7-1.5',hype:'M15 18q3.5-2 7 0M26 18q3.5-2 7 0'}[f];
    const mouth={calm:'<path d="M20 33q4 3 8 0" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',shock:'<ellipse cx="24" cy="34" rx="3" ry="3.6" fill="#7a1f2b"/>',smug:'<path d="M19.5 33.5q5 2.5 9-1.5" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',sweat:'<path d="M19 34q1.7-1.6 3.4 0t3.4 0 3.4 0" stroke="#111" stroke-width="1.8" fill="none" stroke-linecap="round"/>',hype:'<path d="M18 31.5h12q0 7-6 7t-6-7z" fill="#7a1f2b" stroke="#111" stroke-width="1.5" stroke-linejoin="round"/>'}[f];
    const extra={sweat:'<path d="M36 17q2.5 3.5 0 5.5-2.5-2 0-5.5z" fill="#6cc4ff" stroke="#2a7ab8" stroke-width=".8"/>',hype:'<path d="M5 12l1.2 3 3 1.2-3 1.2L5 20.4l-1.2-3-3-1.2 3-1.2zM42 8l.9 2.2 2.2.9-2.2.9-.9 2.2-.9-2.2-2.2-.9 2.2-.9z" fill="#ffd400" stroke="#b38f00" stroke-width=".6"/>',shock:'<path d="M38 12l3-4M41 16l4-1M36 9l0-5" stroke="#111" stroke-width="1.6" stroke-linecap="round"/>'}[f]||'';
    return `<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="9" y="38" width="30" height="12" rx="4" fill="#fff" stroke="#111" stroke-width="1.5"/><path d="M14 38v10M19 38v10M24 38v10M29 38v10M34 38v10" stroke="#111" stroke-width="2.4"/><circle cx="24" cy="26" r="13" fill="#ffe0bd" stroke="#111" stroke-width="1.6"/><path d="M11.5 23q1-12 12.5-12.5Q36 11 36.5 23q-3-6-12.5-6.5Q14.5 17 11.5 23z" fill="#2b2b2b"/><circle cx="19" cy="25" r="4.6" fill="none" stroke="#8a6d3b" stroke-width="1.3"/><circle cx="29" cy="25" r="4.6" fill="none" stroke="#8a6d3b" stroke-width="1.3"/><path d="M23.6 25h.8" stroke="#8a6d3b" stroke-width="1.3"/><g fill="#111">${eye}</g><path d="${brow}" stroke="#111" stroke-width="1.8" stroke-linecap="round"/>${mouth}<circle cx="15.5" cy="31" r="2" fill="#ffb3b3" opacity=".7"/><circle cx="32.5" cy="31" r="2" fill="#ffb3b3" opacity=".7"/><path d="M27 42l6 3" stroke="#555" stroke-width="1.2"/><rect x="32" y="43" width="6" height="3.6" rx="1.8" fill="#c8c8c8" stroke="#111" stroke-width="1"/>${extra}</svg>`; };
  const judgeFace=(t,i)=>/[！!]{1}.*$|^[^。]*！/.test(t)&&/[！!]/.test(t)?'hype':/[？?]/.test(t)?'shock':/…|・・|ません。?$|かも/.test(t)?'sweat':/でしょう|です。?$|ます。?$|私/.test(t)?'smug':['calm','smug','calm','sweat'][i%4];
  ring.querySelectorAll('#log li.kai').forEach((li,i)=>{ const b=li.querySelector('.bub'); const t=b?b.textContent:''; const f=judgeFace(t,i);
    const j=document.createElement('span'); j.className='judge f-'+f; j.innerHTML=judgeSvg(f); li.prepend(j);
    if(b) b.insertAdjacentHTML('afterbegin','<span class="jname">百科審判員</span>'); });
  const fxKind=idx=>{""")
repall(".log li.kai{display:flex;align-items:flex-start;gap:8px}.log li.kai .t{display:none}.log li.kai::before{content:'解説';flex:none;font-size:11px;font-weight:700;color:#fff;background:#555;border-radius:50%;width:38px;height:38px;display:flex;align-items:center;justify-content:center}", r""".log li.kai{display:flex;align-items:flex-start;gap:12px;padding-left:2px}.log li.kai .t{display:none}
.judge{flex:none;width:52px;height:52px;border-radius:50%;background:#fff6d6;border:2px solid #111;box-shadow:0 3px 0 rgba(0,0,0,.2);display:flex;align-items:center;justify-content:center;overflow:hidden}.judge svg{width:48px;height:48px;display:block;margin-top:4px}
.log li.kai.pop .judge{animation:jpop .4s cubic-bezier(.3,1.6,.5,1)}.log li.kai.pop .judge.f-shock,.log li.kai.pop .judge.f-hype{animation:jjump .5s cubic-bezier(.3,1.6,.5,1)}
@keyframes jpop{from{transform:scale(.4) rotate(-20deg)}to{transform:none}}@keyframes jjump{0%{transform:translateY(10px) scale(.6)}50%{transform:translateY(-8px) scale(1.12)}100%{transform:none}}
.jname{display:block;font-size:11px;font-weight:700;letter-spacing:.08em;color:#8a6d3b;margin-bottom:2px}""")
repall(".ring .log li.kai .bub{position:relative;background:var(--card,#fff);border:1px solid var(--line);border-radius:12px;padding:8px 12px;color:var(--ink,#222);font-weight:500;box-shadow:none}.ring .log li.kai .bub::before{content:'';position:absolute;left:-7px;top:12px;border:7px solid transparent;border-right-color:var(--line);border-left:0}", r""".ring .log li.kai .bub{position:relative;flex:1;min-width:0;background:#fff;border:2.5px solid #111;border-radius:22px;padding:10px 16px 12px;color:#111;font-weight:700;font-size:15px;line-height:1.6;box-shadow:3px 4px 0 rgba(0,0,0,.18)}
.ring .log li.kai .bub::before{content:'';position:absolute;left:-11px;top:16px;width:18px;height:18px;background:#fff;border-left:2.5px solid #111;border-bottom:2.5px solid #111;border-radius:0 0 0 14px;transform:skewY(-28deg) rotate(10deg)}
.ring .log li.kai .bub::after{content:'';position:absolute;left:2px;top:14px;width:14px;height:24px;background:#fff}""")

# ---- 120. 実況の左のカウントの数字を出さない（ラウンドと誤解されやすく、今のカウントは点数板の真ん中に出ているため）
repall(".morebox{margin-top:8px}", ".ring .log li:not(.kai){grid-template-columns:1fr}.ring .log li:not(.kai) .t{display:none}\n.morebox{margin-top:8px}")

# ---- 121. 職業・分類ごとの技の名前（「本業」「正体開示」を、職業・分類に合った名前で出す。強さは変えない）
#   例：野球選手→フルスイング、歌手→熱唱、ゴルファー→ドライバーショット、活火山→噴火、日本の城→籠城、テレビ番組シリーズ→最終回
#   名前は技の9番目（m[8]）に入れ、実況の【】とカットインに使う。技の見分け（m[1]）はそのままなので、解説・脚注・選び方は変わらない
#   宗教・病気・政党・戦争・成人向けなど、茶化すと差し障りのある職業・分類には付けない
repall("POOL[i]=makePool(i);", r"""POOL[i]=mvName(makePool(i));""")
repall("function pickMoves(i,j){", r"""const MVN={"job":{"サッカー選手":"ボレーシュート","政治家":"所信表明演説","野球選手":"フルスイング","プロ野球選手":"フルスイング","俳優":"迫真の演技","舞台俳優":"迫真の演技","実業家":"敵対的買収","武将":"鬨の声","アナウンサー":"滑舌アタック","軍人":"突撃命令","ラグビーユニオン選手":"タックル","日本の漫画家":"集中線","日本の声優":"イケボ","バスケットボール選手":"ダンクシュート","画家":"一筆入魂","歌手":"熱唱","小説家":"伏線回収","ボクサー":"右ストレート","歴史家":"史料批判","バレーボール選手":"スパイク","フィギュアスケート選手":"4回転ジャンプ","プロレスラー":"ラリアット","柔道家":"一本背負い","教員":"チョーク投げ","作曲家":"転調","経済学者":"見えざる手","貴種":"家柄マウント","力士":"突っ張り","ジャーナリスト":"スクープ","陸上競技選手":"スタートダッシュ","短距離走選手":"スタートダッシュ","外交官":"遺憾の意","武士":"居合斬り","侍":"抜刀","著作家":"書き下ろし","作家":"書き下ろし","官僚":"前例主義","統治者":"勅令","国王":"勅令","君主":"御前会議","建築家":"構造計算","自転車競技選手":"ペダリング","お笑いタレント":"ツッコミ","落語家":"オチ","シンガーソングライター":"弾き語り","経営者":"経営判断","音楽家":"フォルテッシモ","アメリカンフットボール選手":"ブリッツ","詩人":"韻律","騎手":"ムチ一閃","総合格闘家":"パウンド","格闘家":"必殺の拳","イラストレーター":"線画","医師":"診断","テニス選手":"サービスエース","哲学者":"問い直し","写真家":"シャッターチャンス","タレント":"営業スマイル","研究者":"査読","翻訳家":"超訳","アイドル":"ファンサ","映画監督":"カット！","子役":"天才子役の涙","弁護士":"異議あり","顧問弁護士":"契約条項","政治学者":"世論調査","脚本家":"どんでん返し","ファッションモデル":"ランウェイ","モデル":"決めポーズ","グラビアアイドル":"表紙飾り","言語学者":"品詞分解","競泳選手":"バタフライ","エンジニア":"デバッグ","士官":"号令","社会学者":"フィールドワーク","心理学者":"心理分析","教育者":"説教","ハンドボール選手":"ジャンプシュート","ゴルファー":"ドライバーショット","プロゴルファー":"ドライバーショット","物理学者":"相対性理論","化学者":"化学反応","競艇選手":"ターン","芸術家":"アート爆発","軍事指導者":"作戦指揮","テレビプロデューサー":"視聴率","俳人":"五七五","ラジオパーソナリティ":"深夜トーク","科学者":"仮説検証","彫刻家":"削り出し","カーレーサー":"ドリフト","レーシングドライバー":"オーバーテイク","数学者":"証明終わり","オートバイレーサー":"ウィリー","ピアニスト":"超絶技巧","歌人":"三十一文字","評論家":"辛口批評","文芸評論家":"辛口批評","音楽評論家":"辛口批評","指揮者":"タクト","競輪選手":"まくり","卓球選手":"スマッシュ","バドミントン選手":"スマッシュ","棋士":"王手","プロ囲碁棋士":"神の一手","囲碁棋士":"神の一手","天文学者":"天体観測","キックボクサー":"ハイキック","裁判官":"判決","映画プロデューサー":"製作総指揮","書家":"一筆","法学者":"条文解釈","アイスホッケー選手":"スラップショット","オペラ歌手":"アリア","アマチュアレスラー":"タックル","ギタリスト":"速弾き","スキージャンプ選手":"K点越え","銀行家":"貸し剥がし","公卿":"和歌","ヴァイオリニスト":"ビブラート","空手家":"正拳突き","歌舞伎役者":"見得を切る","飛行士":"急上昇","ドラマー":"ドラムロール","起業家":"ピボット","音楽プロデューサー":"ミリオンヒット","作詞家":"サビ","編集者":"赤入れ","ゲームデザイナー":"難易度調整","ダンサー":"ターン","随筆家":"つれづれ","アニメーター":"作画","デザイナー":"レイアウト","グラフィックデザイナー":"レイアウト","陶芸家":"ろくろ","演出家":"ダメ出し","器械体操選手":"月面宙返り","放送作家":"ネタ出し","スピードスケート選手":"インコース","ラッパー":"韻","浮世絵師":"大首絵","探検家":"未踏到達","調教師":"仕上げ","手品師":"種明かし","行司":"軍配","天気キャスター":"晴れ予報","ディスクジョッキー":"スクラッチ","考古学者":"発掘","植物学者":"新種記載","生物学者":"観察記録","医学者":"臨床試験","サッカー指導者":"戦術ボード","コーチ":"檄","撮影監督":"長回し","計算機科学者":"アルゴリズム","機械工学者":"歯車","土木技師":"護岸工事","歯科医師":"抜歯","レースクイーン":"パラソル","公務員":"窓口対応","地方公務員":"窓口対応","ファッションデザイナー":"コレクション","ノンフィクション作家":"取材","ライトノベル作家":"長いタイトル","映像作家":"長回し","地理学者":"地図","農学者":"品種改良","経営理論家":"フレームワーク","大学教員":"休講","編集技師":"カット割り"},"cls":{"企業":"株式公開","シングル":"サビの連打","アルバム":"全曲再生","映画":"クライマックス","テレビ番組":"視聴率","タクソン":"学名詠唱","道路":"渋滞","日本の廃止市区町村":"合併","鉄道駅":"駆け込み乗車","コンピュータゲーム":"コンティニュー","日本の連載漫画":"次号予告","日本の小学校":"チャイム","音楽グループ":"ユニゾン","ラジオ番組":"はがき職人","文学作品":"名文","町丁":"回覧板","仏教寺院":"鐘の音","テレビ番組シリーズ":"最終回","スポーツシーズン":"優勝争い","化学的実体の種類":"化学反応","音楽作品/楽曲":"サビ","歌":"大合唱","日本の中学校":"校内放送","神社":"柏手","ウマ":"末脚","日本の高等学校":"甲子園","集落":"寄り合い","地下鉄・都市高速鉄道の駅":"ラッシュアワー","絵画作品":"額縁","川":"氾濫","山":"落石","活火山":"噴火","火山":"噴火","成層火山":"噴火","サッカークラブ":"サポーターの声援","組織":"根回し","鉄道車両の形式":"警笛","小惑星":"衝突","大字":"境界線","車種":"アクセル全開","オリンピック選手団":"入場行進","インターチェンジ":"合流","架空の人":"設定盛り","雑誌":"袋とじ","ビデオアルバム":"特典映像","化石タクソン":"発掘","島":"孤島の守り","郵便局":"速達","病院":"ナースコール","都市":"再開発","鉄道路線":"ダイヤ改正","日本の城":"籠城","城":"籠城","公園":"噴水","お笑いコンビ":"漫才","温泉":"湯けむり","大学":"単位認定","橋":"渡り切り","テレビアニメシリーズ":"変身シーン","アニメーションテレビシリーズ":"変身シーン","法律":"条文","ショッピングセンター":"タイムセール","会社":"定時退社","定期スポーツイベント":"開会宣言","中継局":"電波","アメリカ合衆国の市":"ダウンタウン","古墳":"前方後円","かつての鉄道駅":"廃線の記憶","野球チームのシーズン":"マジック点灯","競馬 (広義)":"叩き合い","道の駅":"ご当地ソフト","ライトノベルシリーズ":"長いタイトル","ウェブサイト":"アクセス集中","遺跡":"発掘","航空会社":"機内アナウンス","スポーツ競技大会":"決勝戦","航空機ファミリー":"離陸","航空機の型式":"離陸","町":"町内会","日本の町":"町内会","正の整数":"素因数分解","美術館":"特別展","博物館":"特別展","賞":"受賞スピーチ","空港":"ターミナル","国際空港":"ターミナル","ホテル":"モーニングコール","野球チーム":"応援歌","都市の地区":"路地裏","元号":"改元","超高層建築物":"展望台","機関車の型式":"汽笛","音楽劇":"カーテンコール","舞台作品":"カーテンコール","スタジアム":"満員の歓声","サッカースタジアム":"満員の歓声","野球場施設":"満員の歓声","街路":"並木道","言語":"文法攻撃","自然言語":"文法攻撃","恒星":"超新星爆発","ブランド":"ロゴマーク","携帯電話の機種":"着信音","スマートフォンの機種":"着信音","定理":"証明","路面電車停留場":"チンチン","コンピュータゲームシリーズ":"シリーズ最新作","アニメーション映画":"エンドロール","アニメ映画":"エンドロール","テレビ映画":"エンドロール","日本の市":"ご当地キャラ","犬種":"お手","峠":"つづら折り","ロック・バンド":"ギターソロ","マスコット・キャラクター":"ゆるキャラ突進","フィギュアスケート競技会":"採点","図書館":"返却期限","大型船舶":"接岸","劇団":"旗揚げ公演","ダム":"放流","湖":"湖畔の霧","劇場":"開演ブザー","新聞":"号外","遺伝子":"突然変異","藩":"参勤交代","パチンコ":"確変","鉱物種":"結晶","山脈":"連峰","女性アイドルグループ":"センター争い","潜水艦":"急速潜航","ソフトウェア":"アップデート","自由ソフトウェア":"アップデート","レコードレーベル":"新譜","音楽のジャンル":"ジャンル分け","建築物":"定礎","都市公園":"噴水","商品の型式":"新製品発表","専門学校":"実技試験","短期大学":"単位認定","特別支援学校":"チャイム","日本の中高一貫校":"校内放送","叢書":"全巻揃い","コミュニティバス":"ワンマン運転","テレビ放送枠":"視聴率","総合格闘技大会":"ゴング","表彰式":"受賞スピーチ","レーシングカーの型式":"ピットイン","コンパクト盤":"A面B面"}};
function mvName(p){ for(const m of p){ const n=m[1]==='本業'?MVN.job[m[2]]:m[1]==='正体開示'?MVN.cls[m[2]]:null; if(n) m[8]=n; } return p; }
function pickMoves(i,j){""")
repall(".replace(/\\{N\\}/g,mv?mv[1]:'')", ".replace(/\\{N\\}/g,mv?(mv[8]||mv[1]):'')")
repall("return [e.mv[1],e.mv[0]];", "return [e.mv[8]||e.mv[1],e.mv[0]];")
repall("const mv=l.mv&&l.mv[1];", "const mv=l.mv&&(l.mv[8]||l.mv[1]);")

# ---- 122. 技の選び方：記事固有の技を優先する（2026-11-22。過去の王座戦の記録とずれてよいと決めた）
#   ・ページの数字の技（閲覧数・リンク数・文字数・画像数・カテゴリ数・見出し数・外部リンクなど）は、まず1人1つまで。記事固有の技で4つ埋まらないときだけ足す
#   ・職業・分類の名前が付いた技（フルスイング・噴火など）は、汎用の技として下げずに少し上げる
repall("    const isG=GENN.has(m[1]); if(isG) s-=m[1]==='外部リンク渡り'?1.5:0.6;\n    cand.push({m,s,meta:m[7]==='meta',wp:m[7]==='wp',gen:isG}); }", "    const isG=GENN.has(m[1])&&!m[8]; if(isG) s-=m[1]==='外部リンク渡り'?1.5:0.6; if(m[8]) s+=1;\n    cand.push({m,s,meta:m[7]==='meta',wp:m[7]==='wp',gen:isG}); }")
repall("  for(const c of cand){ const g=c.meta?'meta':c.wp?'wp':c.gen?'gen':c.m[0]; if(cap[g]!==undefined){ if((used[g]||0)>=cap[g]) continue; used[g]=(used[g]||0)+1; } out.push(c.m); if(out.length>=4) break; }", r"""  const isPage=c=>c.meta||c.wp||c.m[1]==='外部リンク渡り'; let pg=0; const rest=[];
  const take=c=>{ const g=c.meta?'meta':c.wp?'wp':c.gen?'gen':c.m[0]; if(cap[g]!==undefined){ if((used[g]||0)>=cap[g]) return false; used[g]=(used[g]||0)+1; } out.push(c.m); return true; };
  for(const c of cand){ if(out.length>=4) break; if(isPage(c)&&pg>=1){ rest.push(c); continue; } if(take(c)&&isPage(c)) pg++; }
  for(const c of rest){ if(out.length>=4) break; take(c); }""")

# ---- 123. 試合前の技の一覧・技の候補にも、職業・分類の技の名前を出す
repall("pickMoves(ai,bi).map(m=>`<span>${esc(m[1])", "pickMoves(ai,bi).map(m=>`<span>${esc(m[8]||m[1])")
repall("pickMoves(bi,ai).map(m=>`<span>${esc(m[1])", "pickMoves(bi,ai).map(m=>`<span>${esc(m[8]||m[1])")
repall("POOL[i].map(m=>`<li><span class=\"mn\">${esc(m[1])", "POOL[i].map(m=>`<li><span class=\"mn\">${esc(m[8]||m[1])")
repall("POOL[i].slice(0,3).map(m=>m[1])", "POOL[i].slice(0,3).map(m=>m[8]||m[1])")

# ---- 124. 技図鑑。試合で見た技が図鑑に載っていく
#   ・目録は data/movedex.json（[技名, 種類, 出やすさ 0ふつう・1めずらしい・2激レア]。記事14万件の見本から作った381種類）
#   ・見た技はこの端末に記録する（サーバーには送らない）。初めて見た技は、カットインと実況に「はじめて！」を出す
#   ・自分の記録の下に「技図鑑を見る」と集まり具合。図鑑は種類ごとに並べ、まだ見ていない技は「？？？」（出やすさで枠の色を変える）
repall("const fxHit=idx=>{", r"""const dexRec=idx=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai||!l.mv) return false; if(an.type==='kurabe'&&l.mv[0]==='K') return false; return dexSee(l.mv[8]||l.mv[1]); };
  const fxHit=(idx,isNew)=>{""")
repall("setHP(k); trSync(k); fxHit(k); fxKind(k);", "setHP(k); trSync(k); { const nw=dexRec(k); if(nw){ const b=items[k].querySelector('.bub'); if(b) b.insertAdjacentHTML('afterbegin','<span class=\"dexnewl\">はじめて見た技</span>'); } fxHit(k,nw); } fxKind(k);")
repall("c.innerHTML='<span>'+(big?'<small>必殺</small>':'')+esc(mv)+'！'", "c.innerHTML='<span>'+(isNew?'<i class=\"dexnew\">はじめて！</i>':'')+(big?'<small>必殺</small>':'')+esc(mv)+'！'")
repall("while(k<items.length){ items[k].classList.remove('hide'); k++; } setHP(items.length-1); trSync(items.length-1,true);", "while(k<items.length){ items[k].classList.remove('hide'); dexRec(k); k++; } setHP(items.length-1); trSync(items.length-1,true);")
repall("<span class=\"st\"><b>${rec.best}</b><small>見た最長の連勝</small></span></div>`; }", r"""<span class="st"><b>${rec.best}</b><small>見た最長の連勝</small></span></div><div class="dexrow"><button type="button" class="btn small" id="dexbtn">技図鑑を見る</button><span class="dexp" id="dexp"></span></div>`; dexBind(); }
const DEX_KEY='hk-mvdex';
function dexGet(){ try{ const d=JSON.parse(localStorage.getItem(DEX_KEY)||'{}'); return d&&typeof d==='object'?d:{}; }catch(_){ return {}; } }
function dexSee(nm){ if(!nm) return false; const d=dexGet(); const nw=!d[nm]; d[nm]=(d[nm]||0)+1; try{ localStorage.setItem(DEX_KEY,JSON.stringify(d)); }catch(_){} if(nw) setTimeout(dexBind,0); return nw; }
let DEXCAT=null; const dexCat=()=>DEXCAT||(DEXCAT=fetch('data/movedex.json?v=1').then(r=>r.ok?r.json():[]).catch(()=>[]));
function dexBind(){ const b=$('#dexbtn'); if(!b) return; b.onclick=dexOpen; dexCat().then(c=>{ const d=dexGet(), n=c.filter(x=>d[x[0]]).length, p=$('#dexp'); if(p) p.textContent=n+'／'+c.length+'種類'; }); }
function dexOpen(){ dexCat().then(c=>{ const d=dexGet(); let dl=$('#dexdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='dexdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','技図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
    const K=[['STRIKE','打撃'],['SUMMON','召喚'],['MULTI','連撃'],['GUARD','守り'],['HEAL','回復'],['BIND','縛る'],['SLOW','鈍らせる'],['HASTE','速さ'],['*','そのほか']], T=['ふつう','めずらしい','激レア'];
    const kOf=x=>K.some(y=>y[0]===x[1])?x[1]:'*';
    let F={k:'',s:'got'}; try{ F={...F,...JSON.parse(localStorage.getItem('hk-dexf')||'{}')}; }catch(_){}   /* 絞り込み（この端末で覚える）。最初は「見た技」だけ */
    const got=c.filter(x=>d[x[0]]).length, rare=c.filter(x=>x[2]===2&&d[x[0]]).length, rareAll=c.filter(x=>x[2]===2).length;
    const chip=(grp,v,lab,n)=>`<button type="button" class="btn small dexf${F[grp]===v?' on':''}" data-g="${grp}" data-v="${v}" aria-pressed="${F[grp]===v}">${lab}${n!==undefined?`<small>${n}</small>`:''}</button>`;
    const pass=x=>(!F.k||kOf(x)===F.k)&&(F.s==='all'||(F.s==='got'&&d[x[0]])||(F.s==='not'&&!d[x[0]])||(F.s==='rare'&&x[2]===2));
    const L=c.filter(pass).sort((a,b)=>(d[b[0]]?1:0)-(d[a[0]]?1:0));
    const item=x=>d[x[0]]?`<li class="t${x[2]} got" title="${T[x[2]]}"><b>${esc(x[0])}</b><small>${d[x[0]]}回・${T[x[2]]}</small></li>`:`<li class="t${x[2]}" title="${T[x[2]]}"><b>？？？</b><small>${(K.find(y=>y[0]===kOf(x))||[])[1]||''}・${T[x[2]]}</small></li>`;
    const body=!L.length?`<p class="fsub">${F.s==='got'?'まだ見た技がありません。試合を観戦すると、ここに載っていきます':'該当する技はありません'}</p>`
      :F.k?`<ul>${L.map(item).join('')}</ul>`:K.map(([k,lab])=>{ const M=L.filter(x=>kOf(x)===k); return M.length?`<h3>${lab}<small>${M.length}</small></h3><ul>${M.map(item).join('')}</ul>`:''; }).join('');
    dl.innerHTML=`<div class="dexh"><h2>技図鑑</h2><button type="button" class="btn small" id="dexclose">閉じる</button></div>
      <div class="dexsum"><b>${got}</b>／${c.length}種類<span>激レア ${rare}／${rareAll}</span></div><div class="dexbar"><i style="width:${(got/Math.max(1,c.length)*100).toFixed(1)}%"></i></div>
      <div class="dexfl">${chip('s','got','見た技',got)}${chip('s','not','まだ',c.length-got)}${chip('s','rare','激レア',rareAll)}${chip('s','all','すべて',c.length)}</div>
      <div class="dexfl dexk">${chip('k','','全系統')}${K.map(([k,lab])=>{ const A=c.filter(x=>kOf(x)===k); return chip('k',k,lab,A.filter(x=>d[x[0]]).length+'／'+A.length); }).join('')}</div>
      <div class="dexlist">${body}</div>`;
    dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>{ F[b.dataset.g]=b.dataset.v; try{ localStorage.setItem('hk-dexf',JSON.stringify(F)); }catch(_){} dexOpen(); });
    $('#dexclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); dl.scrollTop=0; } }); }""")
repall(".morebox{margin-top:8px}", r""".dexrow{display:flex;align-items:center;gap:10px;margin-top:10px}.dexp{font-size:13px;color:var(--muted)}
.dexdlg{width:min(560px,calc(100% - 24px));max-height:86vh;border:none;border-radius:12px;padding:16px;background:var(--bg);color:inherit}.dexdlg::backdrop{background:rgba(0,0,0,.55)}
.dexh{display:flex;align-items:center;justify-content:space-between;gap:10px}.dexh h2{margin:0;font-family:var(--f-display);font-weight:400;font-size:24px}
.dexsum{margin-top:8px;font-size:14px}.dexsum b{font-family:var(--f-display);font-size:26px;font-weight:400}.dexsum span{margin-left:12px;color:#b38f00;font-weight:700}
.dexbar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin:6px 0 4px}.dexbar i{display:block;height:100%;background:var(--hl)}
.dexfl{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}.dexfl.dexk{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:thin}.dexfl .btn{flex:none;opacity:.6}.dexfl .btn.on{opacity:1;background:#111;color:#fff}.dexfl .btn small{margin-left:5px;font-size:11px;opacity:.8}
.dexlist{margin-top:4px}
.dexdlg h3{display:flex;align-items:baseline;gap:8px;margin:16px 0 6px;font-size:15px}.dexdlg h3 small{color:var(--muted);font-weight:400}
.dexdlg ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:6px}
.dexdlg li{border:2px dashed var(--line);border-radius:8px;padding:6px 8px;display:flex;flex-direction:column;gap:1px;min-height:44px;justify-content:center}
.dexdlg li b{font-size:13px;line-height:1.3}.dexdlg li small{font-size:11px;color:var(--muted)}
.dexdlg li.got{border-style:solid;border-color:#111;background:#fff;box-shadow:2px 2px 0 rgba(0,0,0,.15)}.dexdlg li.t1{border-color:#7b9be0}.dexdlg li.t1.got{border-color:#2357ff}.dexdlg li.t2{border-color:#e0c25a}.dexdlg li.t2.got{border-color:#b38f00;background:linear-gradient(135deg,#fff8d6,#fff)}
.dexnew{display:block;font-style:normal;font-family:var(--f-display);font-size:12px;color:#111;background:#7dff7a;border:2px solid #111;border-radius:3px;padding:0 6px;margin:0 0 4px;-webkit-text-stroke:0;text-shadow:none;width:max-content}
.dexnewl{display:inline-block;font-size:11px;font-weight:700;color:#0a5c0a;background:#d9ffd6;border:1px solid #0a5c0a;border-radius:3px;padding:0 5px;margin-bottom:4px}
.morebox{margin-top:8px}""")

# ---- 125. 称号。遊んだ記録から称号がもらえる（30種類。この端末に記録し、サーバーには送らない）
#   ・観戦数・番狂わせ・連勝・技図鑑・今日の一戦の的中・県の応援・必殺技・引き分け・深夜の観戦など
#   ・試合が終わるたびに調べ、新しく取ったら画面の下に「称号ゲット！」を出す。開いたときに条件を満たしていたものは、黙って付ける
#   ・自分の記録の下に「称号を見る」と取った数。一覧では、取っていない称号も名前と条件を出す（目標が見えるように）
repall("<div class=\"dexrow\"><button type=\"button\" class=\"btn small\" id=\"dexbtn\">技図鑑を見る</button><span class=\"dexp\" id=\"dexp\"></span></div>`; dexBind(); }", r"""<div class="dexrow"><button type="button" class="btn small" id="dexbtn">技図鑑を見る</button><span class="dexp" id="dexp"></span></div><div class="dexrow"><button type="button" class="btn small" id="achbtn">称号を見る</button><span class="dexp" id="achp"></span></div>`; dexBind(); achBind(); }
const ACH_KEY='hk-ach';
function achGet(){ try{ const a=JSON.parse(localStorage.getItem(ACH_KEY)||'{}'); return {got:{},fl:{},...(a&&typeof a==='object'?a:{})}; }catch(_){ return {got:{},fl:{}}; } }
function achPut(a){ try{ localStorage.setItem(ACH_KEY,JSON.stringify(a)); }catch(_){} }
function achFlag(k){ const a=achGet(); if(!a.fl[k]){ a.fl[k]=1; achPut(a); } }
const ACHS=[
 ['b1','初観戦','試合を1つ観戦した',s=>s.b>=1],['b10','常連客','試合を10観戦した',s=>s.b>=10],['b50','かぶりつき','試合を50観戦した',s=>s.b>=50],['b100','百科の虫','試合を100観戦した',s=>s.b>=100],['b500','生き字引','試合を500観戦した',s=>s.b>=500],
 ['u1','波乱の目撃者','番狂わせを1回見た',s=>s.u>=1],['u10','荒れる会場','番狂わせを10回見た',s=>s.u>=10],['u50','下馬評クラッシャー','番狂わせを50回見た',s=>s.u>=50],
 ['s5','連勝街道','5連勝を見た',s=>s.best>=5],['s10','無敵の目撃者','10連勝を見た',s=>s.best>=10],
 ['d10','技マニア見習い','技図鑑を10種類集めた',s=>s.dex>=10],['d50','技マニア','技図鑑を50種類集めた',s=>s.dex>=50],['d100','技博士','技図鑑を100種類集めた',s=>s.dex>=100],['d200','技の生き字引','技図鑑を200種類集めた',s=>s.dex>=200],
 ['r1','激レアハンター','激レアの技を1つ見た',s=>s.rare>=1],['r10','激レア収集家','激レアの技を10種類見た',s=>s.rare>=10],['r30','激レア王','激レアの技を30種類見た',s=>s.rare>=30],
 ['kd','全系統制覇','打撃・召喚・連撃・守り・回復・縛る・鈍らせる・速さの技を、それぞれ1つ以上見た',s=>s.kinds>=8],
 ['big','ド派手好き','とどめの必殺技を見た',s=>s.fl.big],['draw','痛み分け','引き分けを見た',s=>s.fl.draw],['night','深夜の観戦者','夜中の0時から4時に観戦した',s=>s.fl.night],
 ['t1','予想屋デビュー','今日の一戦の予想を1回当てた',s=>s.th>=1],['t10','予想屋','今日の一戦の予想を10回当てた',s=>s.th>=10],['ts3','三連単','今日の一戦の予想を3日続けて当てた',s=>s.ts>=3],['ts7','千里眼','今日の一戦の予想を7日続けて当てた',s=>s.ts>=7],
 ['p1','応援団入団','県の応援試合を1回した',s=>s.pt>=1],['p10','応援団長','県の応援試合を10回した',s=>s.pt>=10],['p50','名誉県民','県の応援試合を50回した',s=>s.pt>=50],['pk5','全国行脚','5つの都道府県を応援した',s=>s.pn>=5],['pk47','47都道府県制覇','47都道府県すべてを応援した',s=>s.pn>=47]];
async function achState(){ const c=await dexCat(), d=dexGet(), a=achGet(); const seen=c.filter(x=>d[x[0]]);
  let th=0, ts=0; try{ const o=JSON.parse(localStorage.getItem('hk_today')||'{}')||{}; const days=Object.keys(o).filter(k=>o[k]&&o[k].hit).sort(); th=days.length; let run=0, prev=null; for(const k of days){ const t=Date.parse(k); run=prev!==null&&t-prev===864e5?run+1:1; prev=t; ts=Math.max(ts,run); } }catch(_){}
  const pc=(prefGet().c)||{}; return {b:rec.battles,u:rec.upsets,best:rec.best,dex:seen.length,rare:seen.filter(x=>x[2]===2).length,kinds:new Set(seen.map(x=>x[1]).filter(k=>['STRIKE','SUMMON','MULTI','GUARD','HEAL','BIND','SLOW','HASTE'].includes(k))).size,fl:a.fl,th,ts,pt:Object.values(pc).reduce((x,y)=>x+(+y||0),0),pn:Object.keys(pc).filter(k=>pc[k]>0).length}; }
async function achCheck(loud){ const st=await achState(), a=achGet(), now=new Date().toISOString().slice(0,10), nw=[];
  for(const [id,nm,,t] of ACHS) if(!a.got[id]&&t(st)){ a.got[id]=now; nw.push(nm); }
  if(nw.length){ achPut(a); if(loud) achToast(nw); } achBind(); }
function achToast(L){ const t=document.createElement('div'); t.className='achtoast'; t.innerHTML='<small>称号ゲット！</small>'+L.map(n=>'<b>「'+esc(n)+'」</b>').join(''); document.body.append(t); setTimeout(()=>t.remove(),3800); }
function achBind(){ const b=$('#achbtn'); if(!b) return; b.onclick=achOpen; const a=achGet(), p=$('#achp'); if(p) p.textContent=Object.keys(a.got).filter(k=>ACHS.some(x=>x[0]===k)).length+'／'+ACHS.length; }
function achOpen(){ const a=achGet(); let dl=$('#achdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='achdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','称号'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const got=ACHS.filter(x=>a.got[x[0]]).length;
  dl.innerHTML=`<div class="dexh"><h2>称号</h2><button type="button" class="btn small" id="achclose">閉じる</button></div><div class="dexsum"><b>${got}</b>／${ACHS.length}</div><div class="dexbar"><i style="width:${(got/ACHS.length*100).toFixed(1)}%"></i></div>
    <ul class="achl">${ACHS.map(([id,nm,cd])=>`<li class="${a.got[id]?'got':''}"><b>${esc(nm)}</b><small>${esc(cd)}${a.got[id]?'（'+esc(a.got[id].slice(5).replace('-','/'))+'）':''}</small></li>`).join('')}</ul>`;
  $('#achclose').onclick=()=>dl.close(); if(!dl.open) dl.showModal(); dl.scrollTop=0; }
setTimeout(()=>achCheck(false),1500);""")
repall("function showResult(){", r"""function showResult(){ try{ const h=new Date().getHours(); if(h<4) achFlag('night'); if(current&&current.an&&current.an.r&&current.an.r.w===null) achFlag('draw'); setTimeout(()=>achCheck(true),1800); }catch(_){}""")
repall("if(big&&!reduce){ ring.classList.remove('flash');", "if(big&&tgtHp<=0) achFlag('big'); if(big&&!reduce){ ring.classList.remove('flash');")
repall(".morebox{margin-top:8px}", r""".achl{list-style:none;margin:12px 0 0;padding:0;display:grid;gap:6px}.achl li{display:flex;flex-direction:column;gap:2px;padding:8px 12px;border:2px dashed var(--line);border-radius:8px;opacity:.75}.achl li b{font-size:14px}.achl li small{font-size:12px;color:var(--muted)}
.achl li.got{opacity:1;border-style:solid;border-color:#111;background:linear-gradient(135deg,#fff8d6,#fff);box-shadow:2px 2px 0 rgba(0,0,0,.15)}.achl li.got b::before{content:'★ ';color:#b38f00}
.achtoast{position:fixed;left:50%;bottom:22px;z-index:70;transform:translateX(-50%);display:flex;flex-direction:column;align-items:center;gap:2px;padding:10px 20px;background:var(--hl);color:#111;border:3px solid #111;border-radius:10px;box-shadow:4px 4px 0 #111;font-family:var(--f-display);pointer-events:none;animation:achIn 3.8s cubic-bezier(.3,1.5,.5,1) both;max-width:calc(100% - 32px);text-align:center}
.achtoast small{font-size:12px;letter-spacing:.1em}.achtoast b{font-weight:400;font-size:18px}
@keyframes achIn{0%{transform:translate(-50%,30px) scale(.6);opacity:0}8%{transform:translate(-50%,0) scale(1.08);opacity:1}14%{transform:translate(-50%,0) scale(1)}88%{opacity:1}100%{opacity:0;transform:translate(-50%,10px)}}
.morebox{margin-top:8px}""")

# ---- 126. 縛る・鈍らせるの演出を、ほかの技と同じアメコミ調にする（「鈍った…」の小さな薄紫の札が地味で見づらかったため）
#   ・札は太い黒枠・影つきの大きな文字。縛る＝「縛った！」、鈍らせる＝「鈍った…」。上から重く落ちてきて、ずしりと沈む
#   ・受けた側の点数板に、縛る＝鎖の網、鈍らせる＝紫のもやを重ね、少しのあいだ色を抜く
repall("else if(kd==='SLOW'||kd==='BIND') add(D,'fxslow','鈍った…',1200);", "else if(kd==='SLOW'||kd==='BIND'){ const bd=kd==='BIND'; add(D,'fxslow'+(bd?' bind':''),bd?'<i>ギチッ</i>縛った！':'<i>ズーン…</i>鈍った…',1500); if(D){ const c=bd?'fxbound':'fxslowed'; D.classList.remove('fxbound','fxslowed'); void D.offsetWidth; D.classList.add(c); setTimeout(()=>D.classList.remove(c),1500); } }")
repall(".fxslow{position:absolute;top:-6px;font-size:13px;font-weight:700;color:#6b4bb0;background:#efe8ff;border-radius:10px;padding:2px 8px;pointer-events:none;animation:slow 1.2s ease-in-out both}.sb.A .fxslow{left:20%}.sb.B .fxslow{right:20%}\n@keyframes slow{0%{transform:rotate(0) scale(.5);opacity:0}20%{opacity:1;transform:rotate(-8deg) scale(1)}50%{transform:rotate(8deg)}80%{opacity:1;transform:rotate(-6deg)}100%{opacity:0}}",
r""".fxslow{position:absolute;top:-26px;z-index:8;display:flex;flex-direction:column;align-items:center;font-family:var(--f-display);font-size:22px;line-height:1.1;color:#fff;background:#5b3aa8;border:3px solid #111;border-radius:6px;padding:3px 12px;box-shadow:4px 4px 0 #111;white-space:nowrap;pointer-events:none;-webkit-text-stroke:1px #111;paint-order:stroke fill;animation:slowIn 1.5s cubic-bezier(.2,1.3,.4,1) both}
.fxslow i{font-style:normal;font-size:12px;letter-spacing:.15em;color:#e3d6ff;-webkit-text-stroke:0}.fxslow.bind{background:#3a3a46;transform-origin:center}.fxslow.bind i{color:#ffd84d}
.sb.A .fxslow{left:10%}.sb.B .fxslow{right:10%}
@keyframes slowIn{0%{transform:translateY(-40px) scale(1.4) rotate(-6deg);opacity:0}18%{transform:translateY(4px) scale(1,.85) rotate(-3deg);opacity:1}30%{transform:translateY(0) scale(1) rotate(-3deg)}80%{transform:translateY(10px) rotate(-3deg);opacity:1}100%{transform:translateY(18px) rotate(-3deg);opacity:0}}
.fxslow.bind{animation-name:bindIn}
@keyframes bindIn{0%{transform:scale(1.6);opacity:0}15%{transform:scale(.92,1.08);opacity:1}22%{transform:scale(1.04,.96) rotate(2deg)}28%,34%{transform:scale(1) rotate(-2deg)}31%,37%{transform:scale(1) rotate(2deg)}42%,80%{transform:scale(1) rotate(0);opacity:1}100%{transform:scale(.96);opacity:0}}
.sb.fxslowed>:not(.fxslow),.sb.fxbound>:not(.fxslow){animation:sbDim 1.5s ease both}.sb.fxslowed::after,.sb.fxbound::after{content:'';position:absolute;inset:-4px -6px;border-radius:8px;pointer-events:none;z-index:5;animation:sbVeil 1.5s ease both}
.sb.fxslowed::after{background:radial-gradient(ellipse at 50% 60%,rgba(91,58,168,.45),rgba(91,58,168,.12) 70%,transparent)}
.sb.fxbound::after{background:repeating-linear-gradient(45deg,transparent 0 9px,rgba(40,40,52,.55) 12px 14px),repeating-linear-gradient(-45deg,transparent 0 12px,rgba(40,40,52,.55) 12px 14px)}
@keyframes sbDim{0%,100%{filter:none}15%,75%{filter:grayscale(.7) brightness(.92)}}
@keyframes sbVeil{0%{opacity:0;transform:scale(1.15)}15%{opacity:1;transform:scale(1)}75%{opacity:1}100%{opacity:0}}
@media (prefers-reduced-motion: reduce){.fxslow,.fxslow.bind,.sb.fxslowed>:not(.fxslow),.sb.fxbound>:not(.fxslow),.sb.fxslowed::after,.sb.fxbound::after{animation:none}}""")

# ---- 127. 職業・分類の技に、名前に合った種類を付ける（2026-11-22。技図鑑の381種類のうち303種類が打撃で、どれも同じ動きだったため）
#   ・121 で名前だけ付けた技（もとは「本業」「正体開示」の打撃）のうち、約4割を連撃・守り・回復・縛る・鈍らせる・速さに振り分ける
#     例：籠城→守り、診断→回復、契約条項→縛る、渋滞→鈍らせる、スタートダッシュ→速さ、速弾き→連撃
#   ・打撃より1回の痛手が小さいぶん、効き目の元（m[4]）を種類ごとに足す（手元で2500試合を回し、振り分けた技を持つ側の勝率が大きく下がらない量にした）
#   ・技の見分け（m[1]）は変えないので、解説・脚注・選び方の仕組みは同じ
_MVK = {
 'MULTI': '突っ張り パウンド 速弾き ドラムロール 超絶技巧 サビの連打 全曲再生 スクラッチ ユニゾン 大合唱 満員の歓声 サポーターの声援 応援歌 漫才 ツッコミ 韻 五七五 三十一文字 韻律 叩き合い ギターソロ 全巻揃い 特典映像 A面B面 アクセス集中 連峰 落石 ファンサ センター争い 号外 ラリアット',
 'GUARD': '籠城 孤島の守り 前例主義 遺憾の意 護岸工事 定礎 異議あり 前方後円 結晶 営業スマイル 柏手 査読 休講 構造計算 急速潜航 パラソル 鐘の音 歯車 展望台 家柄マウント',
 'HEAL': '診断 臨床試験 ナースコール 湯けむり ピットイン コンティニュー 品種改良 ご当地ソフト 再開発 アップデート デバッグ 赤入れ 寄り合い 噴水 定時退社 抜歯',
 'BIND': '契約条項 条文 条文解釈 根回し 判決 説教 返却期限 王手 号令 勅令 境界線 学名詠唱 品詞分解 ジャンル分け 機内アナウンス チャイム 町内会 回覧板 一本背負い',
 'SLOW': '渋滞 長回し 深夜トーク つれづれ 湖畔の霧 窓口対応 御前会議 参勤交代 つづら折り 路地裏 ダイヤ改正 ワンマン運転 合流 心理分析 史料批判 問い直し ラッシュアワー 世論調査 並木道',
 'HASTE': 'スタートダッシュ ペダリング まくり ドリフト オーバーテイク アクセル全開 急上昇 離陸 速達 インコース 末脚 バタフライ ターン 確変 駆け込み乗車 タイムセール ピボット ブリッツ 抜刀 スマッシュ'}
import json
_MVKJ = {n: k for k, v in _MVK.items() for n in v.split()}
_mvn_names = set(json.loads(re.search(r'const MVN=(\{"job".*?\}\})', s, re.S).group(1))['job'].values()) | set(json.loads(re.search(r'const MVN=(\{"job".*?\}\})', s, re.S).group(1))['cls'].values())
assert set(_MVKJ) <= _mvn_names, set(_MVKJ) - _mvn_names
repall("function mvName(p){ for(const m of p){ const n=m[1]==='本業'?MVN.job[m[2]]:m[1]==='正体開示'?MVN.cls[m[2]]:null; if(n) m[8]=n; } return p; }",
  "const MVK=" + json.dumps(_MVKJ, ensure_ascii=False, separators=(',', ':')) + r""";
const MVKL={MULTI:'{A}の【{N}】！ {F}の本領で畳みかけ、{B}に{H}連撃。',GUARD:'{A}は【{N}】。{F}の本領で身を固め、次の攻撃を{P}%軽減しつつ{B}に軽く一撃。',HEAL:'{A}の【{N}】。{F}の本領でHPを{R}回復し、ついでに{B}を小突く。',
  BIND:'{A}の【{N}】！ {F}の本領で{B}を締め上げる。{B}の動きが鈍った。',SLOW:'{A}の【{N}】。{F}の本領に{B}が振り回され、行動が遅れる。そこへ一撃。',HASTE:'{A}、【{N}】！ {F}の本領で駆け抜けながら{B}に一撃。勢いで次の行動が早まる。'};
const MVKB={MULTI:2,GUARD:3,HEAL:5,BIND:8,SLOW:6,HASTE:1};   /* 打撃より1回の痛手が小さいぶん、効き目の元を足す */
function mvName(p){ for(const m of p){ const n=m[1]==='本業'?MVN.job[m[2]]:m[1]==='正体開示'?MVN.cls[m[2]]:null; if(n){ m[8]=n; const k=MVK[n]; if(k){ m[0]=k; m[6]=MVKL[k]; m[4]=+(m[4]+(MVKB[k]||0)).toFixed(2); } } } return p; }""")
repall("fetch('data/movedex.json?v=1')", "fetch('data/movedex.json?v=2')")

# ---- 128. 技図鑑の並びを「ふつう → めずらしい → 激レア」にそろえ、区分ごとに小見出しを付ける（2026-11-22）
#   それまでは「出せる記事が多い順」で、見本に一度も出なかった激レアと比べ合いの技が最後にまとまり、並びが崩れて見えた
#   区分の中は、見た技を先に、そのあとは出せる記事が多い順
repall("""      :F.k?`<ul>${L.map(item).join('')}</ul>`:K.map(([k,lab])=>{ const M=L.filter(x=>kOf(x)===k); return M.length?`<h3>${lab}<small>${M.length}</small></h3><ul>${M.map(item).join('')}</ul>`:''; }).join('');""",
"""      :F.k?byTier(L):K.map(([k,lab])=>{ const M=L.filter(x=>kOf(x)===k); return M.length?`<h3>${lab}<small>${M.length}</small></h3>${byTier(M)}`:''; }).join('');""")
repall("""    const body=!L.length?""", """    const byTier=M=>[0,1,2].map(t=>{ const Q=M.filter(x=>x[2]===t); return Q.length?`<h4 class="dext t${t}">${T[t]}<small>${Q.length}</small></h4><ul>${Q.map(item).join('')}</ul>`:''; }).join('');
    const body=!L.length?""")
repall(".dexlist{margin-top:4px}", ".dexlist{margin-top:4px}\n.dexdlg h4.dext{display:flex;align-items:baseline;gap:6px;margin:10px 0 5px;font-size:12px;font-weight:700;letter-spacing:.08em;color:var(--muted)}.dexdlg h4.dext small{font-weight:400}.dexdlg h4.dext.t1{color:#2357ff}.dexdlg h4.dext.t2{color:#b38f00}")

# ---- 129. 今日の一戦を共有するURLに日付を付ける（?today=1&d=日付）
#   共有カード（OGP）の画像を日付ごとに作るので、昨日の共有に今日の画像が出ないように。ページ側は d を見ない
repall("location.origin+'/?today=1'", "location.origin+'/?today=1'+(TD&&TD.day?'&d='+TD.day:'')")

# ---- 130. 技図鑑の仕上げ：速さの技にも専用の演出を付ける。審判員の吹き出しのしっぽを、継ぎ目のない三角にする
#   ・速さ＝水色の札「ビュン！ 加速！」が横に走り抜け、使った側の点数板に速さの線が流れる（縛る・鈍らせると同じアメコミ調）
#   ・しっぽは、黒い三角の上に一回り小さい白い三角を重ねて縁取りにする（以前は丸めた角と白い当て布で、継ぎ目が見えていた）
repall("    else if(kd==='GUARD') add(A,'fxguard','受け流し',1000);", "    else if(kd==='GUARD') add(A,'fxguard','受け流し',1000);\n    else if(kd==='HASTE'){ add(A,'fxhaste','<i>ビュン！</i>加速！',1300); if(A){ A.classList.remove('fxfast'); void A.offsetWidth; A.classList.add('fxfast'); setTimeout(()=>A.classList.remove('fxfast'),1300); } }")
repall(".ring .log li.kai .bub::before{content:'';position:absolute;left:-11px;top:16px;width:18px;height:18px;background:#fff;border-left:2.5px solid #111;border-bottom:2.5px solid #111;border-radius:0 0 0 14px;transform:skewY(-28deg) rotate(10deg)}\n.ring .log li.kai .bub::after{content:'';position:absolute;left:2px;top:14px;width:14px;height:24px;background:#fff}",
 ".ring .log li.kai .bub::before{content:'';position:absolute;left:-17px;top:14px;width:20px;height:24px;background:#111;clip-path:polygon(100% 0,0 78%,100% 100%)}\n.ring .log li.kai .bub::after{content:'';position:absolute;left:-11.5px;top:17.5px;width:15px;height:15.5px;background:#fff;clip-path:polygon(100% 0,0 84%,100% 100%)}")
repall("</style>", r""".fxhaste{position:absolute;top:-26px;z-index:8;display:flex;flex-direction:column;align-items:center;font-family:var(--f-display);font-size:22px;line-height:1.1;color:#fff;background:#00a6c8;border:3px solid #111;border-radius:6px;padding:3px 12px;box-shadow:4px 4px 0 #111;white-space:nowrap;pointer-events:none;-webkit-text-stroke:1px #111;paint-order:stroke fill;animation:hasteIn 1.3s cubic-bezier(.2,1.2,.4,1) both}
.fxhaste i{font-style:normal;font-size:12px;letter-spacing:.15em;color:#d8f8ff;-webkit-text-stroke:0}.sb.A .fxhaste{left:10%}.sb.B .fxhaste{right:10%;animation-name:hasteInB}
@keyframes hasteIn{0%{transform:translateX(-60px) skewX(-25deg);opacity:0}20%{transform:translateX(6px) skewX(-12deg);opacity:1}32%,78%{transform:translateX(0) skewX(-8deg);opacity:1}100%{transform:translateX(70px) skewX(-25deg);opacity:0}}
@keyframes hasteInB{0%{transform:translateX(60px) skewX(25deg);opacity:0}20%{transform:translateX(-6px) skewX(12deg);opacity:1}32%,78%{transform:translateX(0) skewX(8deg);opacity:1}100%{transform:translateX(-70px) skewX(25deg);opacity:0}}
.sb.fxfast::after{content:'';position:absolute;inset:-2px -10px;pointer-events:none;z-index:5;background:repeating-linear-gradient(180deg,transparent 0 7px,rgba(0,166,200,.55) 7px 9px,transparent 9px 15px);-webkit-mask:linear-gradient(90deg,transparent,#000 30%,#000 70%,transparent);mask:linear-gradient(90deg,transparent,#000 30%,#000 70%,transparent);animation:fastLines 1.3s linear both}
.sb.B.fxfast::after{animation-name:fastLinesB}
@keyframes fastLines{0%{opacity:0;transform:translateX(-30px)}15%,75%{opacity:1}100%{opacity:0;transform:translateX(30px)}}@keyframes fastLinesB{0%{opacity:0;transform:translateX(30px)}15%,75%{opacity:1}100%{opacity:0;transform:translateX(-30px)}}
@media (prefers-reduced-motion: reduce){.fxhaste,.sb.fxfast::after{animation:none}}
</style>""",)

# ---- 131. 選手図鑑：試合に出た記事を、職業（人物）・分類（もの・こと）ごとに集める（2026-11-23）
#   ・目録は data/playerdex.json（[種類（j:職業／c:分類）, その種類の技の名前, 出やすさ 0ふつう・1めずらしい・2激レア]。職業170・分類148の318種類）
#     出やすさは記事14万件の見本で、その種類の記事の割合：0.2%以上＝ふつう、0.02%以上＝めずらしい、それ未満＝激レア
#   ・試合が終わったら、両方の記事の種類を記録する（この端末だけ。サーバーには送らない）。初めての種類は結果の上に「選手図鑑に初登録」
#   ・図鑑は技図鑑と同じ作り：見た／まだ／激レア／すべて、人物／もの・こと で絞り込み、区分ごとに「ふつう→めずらしい→激レア」
repall('<div class="dexrow"><button type="button" class="btn small" id="achbtn">', '<div class="dexrow"><button type="button" class="btn small" id="plbtn">選手図鑑を見る</button><span class="dexp" id="plp"></span></div><div class="dexrow"><button type="button" class="btn small" id="achbtn">')
repall("dexBind(); achBind(); }", r"""dexBind(); plBind(); achBind(); }
const PL_KEY='hk-pldex';
function plGet(){ try{ const d=JSON.parse(localStorage.getItem(PL_KEY)||'{}'); return d&&typeof d==='object'?d:{}; }catch(_){ return {}; } }
let PLCAT=null; const plCat=()=>PLCAT||(PLCAT=fetch('data/playerdex.json?v=1').then(r=>r.ok?r.json():[]).catch(()=>[]));
const plKey=i=>{ const P=POOL[i]||[]; const j=P.find(m=>m[1]==='本業'), c=P.find(m=>m[1]==='正体開示'); return j?'j:'+j[2]:c?'c:'+c[2]:null; };
async function plRec(list){ const cat=await plCat(), has=new Set(cat.map(x=>x[0])), d=plGet(), nw=[];
  for(const i of list){ if(i==null||i<0||!F[i]) continue; const k=plKey(i); if(!k||!has.has(k)) continue; const x=d[k]||(d[k]={n:0,f:F[i][0]}); if(!x.n) nw.push([k.slice(2),F[i][0]]); x.n++; x.l=F[i][0]; }
  try{ localStorage.setItem(PL_KEY,JSON.stringify(d)); }catch(_){} plBind(); return nw; }
function plBind(){ const b=$('#plbtn'); if(!b) return; b.onclick=plOpen; plCat().then(c=>{ const d=plGet(), p=$('#plp'); if(p) p.textContent=c.filter(x=>d[x[0]]).length+'／'+c.length+'種類'; }); }
function plOpen(){ plCat().then(c=>{ const d=plGet(); let dl=$('#pldlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='pldlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','選手図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
    const G=[['j','人物（職業）'],['c','もの・こと（分類）']], T=['ふつう','めずらしい','激レア'];
    let Fl={g:'',s:'got'}; try{ Fl={...Fl,...JSON.parse(localStorage.getItem('hk-plf')||'{}')}; }catch(_){}
    const got=c.filter(x=>d[x[0]]).length, rare=c.filter(x=>x[2]===2&&d[x[0]]).length, rareAll=c.filter(x=>x[2]===2).length;
    const chip=(grp,v,lab,n)=>`<button type="button" class="btn small dexf${Fl[grp]===v?' on':''}" data-g="${grp}" data-v="${v}" aria-pressed="${Fl[grp]===v}">${lab}${n!==undefined?`<small>${n}</small>`:''}</button>`;
    const pass=x=>(!Fl.g||x[0][0]===Fl.g)&&(Fl.s==='all'||(Fl.s==='got'&&d[x[0]])||(Fl.s==='not'&&!d[x[0]])||(Fl.s==='rare'&&x[2]===2));
    const L=c.filter(pass).sort((a,b)=>((d[b[0]]?1:0)-(d[a[0]]?1:0)));
    const item=x=>{ const y=d[x[0]]; return y?`<li class="t${x[2]} got" title="${T[x[2]]}"><b>${esc(x[0].slice(2))}</b><small>${y.n}回・${T[x[2]]}</small><small class="plf">${esc(y.f)}${y.l&&y.l!==y.f?'、'+esc(y.l):''}</small></li>`
      :`<li class="t${x[2]}" title="${T[x[2]]}"><b>？？？</b><small>${x[0][0]==='j'?'人物':'もの・こと'}・${T[x[2]]}</small></li>`; };
    const byTier=M=>[0,1,2].map(t=>{ const Q=M.filter(x=>x[2]===t); return Q.length?`<h4 class="dext t${t}">${T[t]}<small>${Q.length}</small></h4><ul>${Q.map(item).join('')}</ul>`:''; }).join('');
    const body=!L.length?`<p class="fsub">${Fl.s==='got'?'まだ登録された選手がいません。試合をすると、出場した記事の職業・分類がここに載っていきます':'該当する選手はいません'}</p>`
      :G.map(([g,lab])=>{ const M=L.filter(x=>x[0][0]===g); return M.length?`<h3>${lab}<small>${M.length}</small></h3>${byTier(M)}`:''; }).join('');
    dl.innerHTML=`<div class="dexh"><h2>選手図鑑</h2><button type="button" class="btn small" id="plclose">閉じる</button></div>
      <div class="dexsum"><b>${got}</b>／${c.length}種類<span>激レア ${rare}／${rareAll}</span></div><div class="dexbar"><i style="width:${(got/Math.max(1,c.length)*100).toFixed(1)}%"></i></div>
      <div class="dexfl">${chip('s','got','登録済み',got)}${chip('s','not','まだ',c.length-got)}${chip('s','rare','激レア',rareAll)}${chip('s','all','すべて',c.length)}</div>
      <div class="dexfl dexk">${chip('g','','全部')}${G.map(([g,lab])=>{ const A=c.filter(x=>x[0][0]===g); return chip('g',g,lab.replace(/（.*）/,''),A.filter(x=>d[x[0]]).length+'／'+A.length); }).join('')}</div>
      <div class="dexlist">${body}</div>`;
    dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>{ Fl[b.dataset.g]=b.dataset.v; try{ localStorage.setItem('hk-plf',JSON.stringify(Fl)); }catch(_){} plOpen(); });
    $('#plclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); dl.scrollTop=0; } }); }""")
repall("function showResult(){", r"""function showResult(){ try{ if(current) plRec([current.ai,current.bi]).then(nw=>{ if(!nw.length) return; const box=$('#ring .result'); if(!box||box.querySelector('.plnew')) return;
    box.insertAdjacentHTML('afterbegin','<div class="plnew"><i>選手図鑑に初登録</i>'+nw.map(([k,n])=>'<b>'+esc(k)+'</b><small>（'+esc(n)+'）</small>').join('')+'</div>'); }).catch(()=>{}); }catch(_){}""")
repall(".morebox{margin-top:8px}", r""".dexdlg li small.plf{font-size:10.5px;color:#666;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.plnew{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px;margin:0 0 10px;padding:6px 10px;border:2px solid #111;border-radius:6px;background:#d9ffd6;box-shadow:2px 2px 0 #111;font-size:14px}.plnew i{font-style:normal;font-size:11px;font-weight:700;color:#0a5c0a;width:100%}#ring .result .plnew,#ring .result .plnew b{color:#111;-webkit-text-stroke:0;text-shadow:none}.plnew b{font-family:var(--f-display);font-weight:400;font-size:17px}.plnew small{font-size:12px;color:#333}
.morebox{margin-top:8px}""")

# ---- 132. 自分の記録の下を整理する：技図鑑・選手図鑑・称号を「コレクション」にまとめ、同じ幅の補助ボタンを縦に積む（2026-11-23）
#   ・ボタンは「技図鑑」「選手図鑑」「称号」。集まり具合（56／381 など）はボタンの右端に、進み具合はボタンの下の細い線で見せる
#   ・UIの決まり：対等な選択肢が3つ以上なので、同じ見た目（btn small）・幅いっぱいで縦に積む
repall('<div class="dexrow"><button type="button" class="btn small" id="dexbtn">技図鑑を見る</button><span class="dexp" id="dexp"></span></div><div class="dexrow"><button type="button" class="btn small" id="plbtn">選手図鑑を見る</button><span class="dexp" id="plp"></span></div><div class="dexrow"><button type="button" class="btn small" id="achbtn">称号を見る</button><span class="dexp" id="achp"></span></div>',
  '<div class="cols"><span class="you">コレクション</span><button type="button" class="btn small colb" id="dexbtn"><span>技図鑑</span><span class="dexp" id="dexp"></span></button><button type="button" class="btn small colb" id="plbtn"><span>選手図鑑</span><span class="dexp" id="plp"></span></button><button type="button" class="btn small colb" id="achbtn"><span>称号</span><span class="dexp" id="achp"></span></button></div>')
repall("p.textContent=n+'／'+c.length+'種類'", "(p.textContent=n+'／'+c.length,colP(p))")
repall("if(p) p.textContent=c.filter(x=>d[x[0]]).length+'／'+c.length+'種類'", "if(p) p.textContent=c.filter(x=>d[x[0]]).length+'／'+c.length, colP(p)")
repall("+'／'+ACHS.length; }", "+'／'+ACHS.length, colP(p); }")
repall("const PL_KEY='hk-pldex';", "const colP=p=>{ const m=String(p.textContent).match(/(\\d+)／(\\d+)/), b=p.closest('.colb'); if(m&&b) b.style.setProperty('--p',(+m[1]/Math.max(1,+m[2])*100).toFixed(1)+'%'); };\nconst PL_KEY='hk-pldex';")
repall(".morebox{margin-top:8px}", r""".cols{display:grid;gap:6px;margin-top:16px;max-width:420px}.cols .you{justify-self:start;margin-bottom:2px}
.colb{width:100%;box-sizing:border-box;display:flex;justify-content:space-between;align-items:center;gap:10px;background-image:linear-gradient(var(--hl),var(--hl));background-repeat:no-repeat;background-size:var(--p,0%) 3px;background-position:0 100%}.colb .dexp{font-size:12px;color:var(--muted);font-weight:400}
.morebox{margin-top:8px}""")

# ---- 133. 王座戦に何人かが同時に挑んだときの知らせを分かりやすくする（2026-11-23）
#   ・ひと足遅れ（勝ったのに王座はもう別の記事へ）：いまの王者の名前を出し、同じ記事のまま「新王者に挑む」を置く
#   ・勝敗を決めているあいだに王者が倒されていた（サーバーが gone を返す）：「防衛」と出さず、事実どおりに知らせる。防衛には数えない
#   ・見ている間に王者が替わったときの知らせに、誰の挑戦かを添える
repall("d.result==='late'?`${esc(d.challenger.display)}は勝ちましたが、ひと足先に別の挑戦者が王者を倒していました。新しい王者に挑み直してください。`:",
  "d.result==='late'?`${esc(d.challenger.display)}は勝ちましたが、ひと足先に別の挑戦者が${esc(d.champ.display)}を倒していました。いまの王者は${esc(d.now?d.now.display:'別の記事')}です。`+reBtn(d):d.gone?`${esc(d.challenger.display)}は${esc(d.champ.display)}${d.result==='draw'?'と引き分け':'に敗れました'}。ただ、この直前に${esc(d.champ.display)}は別の挑戦者に倒されていたため、防衛には数えません。いまの王者は${esc(d.now?d.now.display:'別の記事')}です。`+reBtn(d):")
repall("async function doChallenge(){", r"""const reBtn=d=>d.now&&d.now.title!==d.challenger.title?`<span class="rechal"><button type="button" class="btn small" data-t="${esc(d.challenger.title)}">新王者に挑む</button></span>`:'';
document.addEventListener('click',async e=>{ const b=e.target.closest&&e.target.closest('.rechal button'); if(!b) return; const t=b.dataset.t; b.disabled=true; TH_HOLD=null; await loadThrone(null,true); CHOPT.add(t); const i=$('#chT'); if(i) i.value=t; doChallenge(); });
async function doChallenge(){""")
repall("x.result==='late'?`${x.challenger.display}の勝ち。ただし王座はすでに別の記事へ`:", "x.result==='late'?`${x.challenger.display}の勝ち。ただし王座はすでに${x.now?x.now.display:'別の記事'}へ`:x.gone?`${x.result==='draw'?'引き分け':x.champ.display+'の勝ち'}。ただし王座はすでに${x.now?x.now.display:'別の記事'}へ`:")
repall("x.result==='lose'||x.result==='draw'?`王者は${x.champ.defenses}度目の防衛。`", "(x.result==='lose'||x.result==='draw')&&!x.gone?`王者は${x.champ.defenses}度目の防衛。`")
repall("'王者が「'+esc(d.champ.display)+'」に変わりました'", "'王者が「'+esc(d.champ.display)+'」に変わりました'+(d.champ.holder&&!/^(初代|（非表示）|名無しの挑戦者)$/.test(d.champ.holder)?'（'+esc(d.champ.holder.replace(/(さん|様|さま)$/,''))+'さんの挑戦）':'')")
repall(".morebox{margin-top:8px}", ".rechal{display:block;margin-top:8px}\n.morebox{margin-top:8px}")

#   ・タブを開いたまま時間がたっても、古い王者のまま挑まないように：王座戦を開いたとき（「勝者で王者に挑む」・欄を開く）と、
#     1分以上よそにいてタブに戻ったときは、2分待たずに王者を読み直す（替わっていれば「王者が◯◯に変わりました（誰の挑戦）」）
repall("function goThrone(t){ THOPEN=true;", "function goThrone(t){ THOPEN=true; try{ thTick(true); }catch(_){}")
repall("document.addEventListener('visibilitychange',()=>{ if(!document.hidden) thTick(); })", "let TH_HID=0; document.addEventListener('visibilitychange',()=>{ if(document.hidden){ TH_HID=Date.now(); return; } thTick(TH_HID&&Date.now()-TH_HID>60000); }); document.addEventListener('toggle',e=>{ if(e.target&&e.target.id==='thx'&&e.target.open) thTick(true); },true)")

# ---- 135. フッターに公式Xへのリンクを置く（2026-11-23）
repall("WikipediaはWikimedia Foundationの登録商標です。</span>", "WikipediaはWikimedia Foundationの登録商標です。</span>\n    <span class=\"fsns\">公式X：<a href=\"https://x.com/hyakkakenten\" target=\"_blank\" rel=\"noopener\">@hyakkakenten</a></span>")
repall(".morebox{margin-top:8px}", ".fsns{margin-top:4px}.fsns a{color:inherit;font-weight:700}\n.morebox{margin-top:8px}")

# ---- 136. 試合の計算の小さな不公平を直す（2026-11-23）
#   ・年功序列：両者で1回を奪い合う共有の印（senUsed）をやめ、それぞれが自分の技として1回ずつ使える。
#     年下が先に使って空振りすると、年上の側まで使えなくなっていた
#   ・構え：相手の「残っている技の先頭」ではなく、相手が実際に次に選ぶ技を読んで構える
#   ・同時に動いたとき：その場で構えた分は、同時に飛んできた攻撃には効かせない（記事番号の小さいA側だけ得をしていた）
repall("let senUsed=false; const summoned=[];", "const summoned=[];")
repall("const left=x=>x.moves.filter(m=>!x.used[m[1]]&&!(m[0]==='SENIORITY'&&senUsed));", "const left=x=>x.moves.filter(m=>!x.used[m[1]]);")
repall("if(kind==='SENIORITY'){ senUsed=true;", "if(kind==='SENIORITY'){")
repall("""  const choose=(x,y)=>{ const L=left(x); if(!L.length) return [null,''];
    const heal=L.find(m=>m[0]==='HEAL'); if(heal&&x.hp<=x.maxhp*0.45) return [heal,'（追い込まれて）'];
    const guard=L.find(m=>m[0]==='GUARD'); const yn=left(y)[0]; if(guard&&BIG(yn)&&!y.out) return [guard,'（'+y.name+'の大技の気配を察して）'];
    const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0])); const fin=atk.find(m=>est(x,y,m)>=y.hp);
    if(fin&&fin!==L[0]&&x.n>1) return [fin,'（ここで決めにいく）'];
    return [L[0],''];};""",
"""  /* 構えを考えない場合に選ぶ技（相手の次の一手を読むのにも使う。n は何回目の行動か） */
  const plain=(x,y,n)=>{ const L=left(x); if(!L.length) return [null,''];
    const heal=L.find(m=>m[0]==='HEAL'); if(heal&&x.hp<=x.maxhp*0.45) return [heal,'（追い込まれて）'];
    const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0])); const fin=atk.find(m=>est(x,y,m)>=y.hp);
    if(fin&&fin!==L[0]&&n>1) return [fin,'（ここで決めにいく）'];
    return [L[0],''];};
  const choose=(x,y)=>{ const L=left(x); if(!L.length) return [null,''];
    const guard=L.find(m=>m[0]==='GUARD'); const yn=plain(y,x,y.n+1)[0]; if(guard&&BIG(yn)&&!y.out&&!(x.hp<=x.maxhp*0.45&&L.some(m=>m[0]==='HEAL'))) return [guard,'（'+y.name+'の大技の気配を察して）'];
    return plain(x,y,x.n);};""")
repall("if(kind==='GUARD'){ x.guard=Math.min(0.6,0.1*T+0.1);", "if(kind==='GUARD'){ x.gnew=Math.min(0.6,0.1*T+0.1);")
repall("const pc=Math.round(x.guard*100);", "const pc=Math.round(x.gnew*100);")
repall("if(A.hp===0||B.hp===0) break; const res=g.map(x=>{const y=x===A?B:A; x.g-=100; return [x,y,act(x,y,tick)];});",
       "if(A.hp===0||B.hp===0) break; const res=g.map(x=>{const y=x===A?B:A; x.g-=100; return [x,y,act(x,y,tick)];}); g.forEach(x=>{ if(x.gnew){ x.guard=x.gnew; x.gnew=0; } });")

# ---- 137. 勝敗は殴り合いの計算だけで決める。演出（瞬殺・比べ合い・泥仕合の判定）は、その結果と食い違わないときだけ使う（2026-11-23）
#   これまでは、比べ合いなら数字の勝ち数、泥仕合の判定なら文字数や名前の音の数、桁違いの差なら瞬殺で、
#   殴り合いの結果を書き換えていた（全試合の約4.5%）。技も含めて強さなので、技を使った計算の勝者を勝者にする
repall("""  if(type==='kurabe'){ const R=rounds(ai,bi); const pri=x=>PHYS.includes(x.k)?0:PCNT.includes(x.k)?1:x.k==='yr'?2:3;
    const pick=[...R].sort((x,y)=>pri(x)-pri(y)||(hash(K0+x.k)%7)-(hash(K0+y.k)%7)).slice(0,5);
    const n=pick.length%2?pick.length:pick.length-1; const Q=pick.slice(0,n);""",
"""  if(type==='kurabe'){ const Q=kbQ(ai,bi), n=Q.length;""")
repall("function matchType(ai,bi,an){ const r=an.r;", """/* 比べ合いで比べる項目（奇数本）と、その勝者 */
function kbQ(ai,bi){ const K0=F[ai][2]+'/'+F[bi][2], R=rounds(ai,bi); const pri=x=>PHYS.includes(x.k)?0:PCNT.includes(x.k)?1:x.k==='yr'?2:3;
  const pick=[...R].sort((x,y)=>pri(x)-pri(y)||(hash(K0+x.k)%7)-(hash(K0+y.k)%7)).slice(0,5);
  return pick.slice(0,pick.length%2?pick.length:pick.length-1); }
const kbW=(ai,bi)=>{ const Q=kbQ(ai,bi); const sa=Q.filter(x=>x.a>x.b).length; return sa*2>Q.length?ai:bi; };
/* 桁違いの差（瞬殺の演出に使う）と、その勝者 */
const gapOf=(ai,bi)=>rounds(ai,bi).filter(x=>PHYS.includes(x.k)||x.k==='_pv').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_pv'?5000:1e4)).sort((x,y)=>y.r-x.r)[0];
function matchType(ai,bi,an){ const r=an.r;""")
repall("""  const gap=R.filter(x=>PHYS.includes(x.k)||x.k==='_pv').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_pv'?5000:1e4)).sort((x,y)=>y.r-x.r)[0];
  if(gap) return 'shunsatsu';
  if(R.length>=3&&(""", """  const gap=gapOf(ai,bi);
  if(gap&&r.w===(gap.a>gap.b?ai:bi)) return 'shunsatsu';
  if(R.length>=3&&r.w!==null&&kbW(ai,bi)===r.w&&(""")
repall("if(type==='shunsatsu'){ const R=rounds(ai,bi); const gap=R.filter(x=>PHYS.includes(x.k)||x.k==='_pv').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_pv'?5000:1e4)).sort((x,y)=>y.r-x.r)[0];\n    if(gap){",
       "if(type==='shunsatsu'){ const gap=gapOf(ai,bi);\n    if(gap&&r.w===(gap.a>gap.b?ai:bi)){")
repall("if(va!==null&&vb!==null&&va!==vb){ w=va>vb?ai:bi;", "if(va!==null&&vb!==null&&va!==vb&&(r.w===null||r.w===(va>vb?ai:bi))){ w=va>vb?ai:bi;")

# ---- 138. 計算を直す前の王座戦の記録を再生して勝者が食い違うときは、決め手・自滅・因縁の行を出さない（2026-11-24）
#   見出しは記録どおり（例：新王者誕生）なのに、決め手が相手の技になって、ちぐはぐに見えていた
repall("  if(decW.some(d=>d.who===-1)) lines.push('<b>因縁</b>：初撃の1.5倍がなければ、結果は違っていた');",
       """  if(decW.some(d=>d.who===-1)) lines.push('<b>因縁</b>：初撃の1.5倍がなければ、結果は違っていた');
  const recMis=!!(M&&M.replay&&(()=>{ const x=M.res, recW=x.result==='win'||x.result==='late'?x.challenger.title:x.result==='lose'?x.champ.title:null; return recW!==(w===null?null:F[w][1]); })()); if(recMis) lines.length=0;""")
repall("${an.type==='kurabe'?'':lines.length?", "${an.type==='kurabe'||recMis?'':lines.length?")
repall("の勝ちとして扱われていますが、いまの計算で再生すると結果が異なります。</div>", "の勝ちとして扱われていますが、いまの計算で再生すると結果が異なるため、決め手は出していません。</div>")

# ---- 139. 王座戦：前回来たときからの動きと、自分の挑戦のその後を出す（また来たくなる理由を作る。2026-11-24）
#   ・前回（30分以上前）に王座の欄を見たときから、王座が何回替わったか
#   ・自分の挑戦で王者になった記事（14日以内）が、いまも王者か、誰に倒されたか
#   記録はこのブラウザの中だけ（hk-thseen：前回見た代、hk-mych：自分の挑戦の直近30件）。サーバーには何も足さない
repall("""  const msg=d.result==='win'?`<span class="msg win">""", """  myChAdd(d);
  const msg=d.result==='win'?`<span class="msg win">""")
repall("let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;", """let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;
/* 王座戦：前回からの動きと、自分の挑戦のその後 */
const lsJ=(k,v)=>{ try{ if(v===undefined) return JSON.parse(localStorage.getItem(k)||'null'); localStorage.setItem(k,JSON.stringify(v)); }catch(_){ return null; } };
function myChAdd(d){ if(!d||!d.id||!d.challenger) return; const L=(lsJ('hk-mych')||[]).filter(x=>x.id!==d.id); L.unshift({id:d.id,t:d.challenger.display,r:d.result,at:Date.now()}); lsJ('hk-mych',L.slice(0,30)); }
let THB=null, THB_RUN=false;
async function thBack(d){ if(THB_RUN||!d||!d.reignNo) return; THB_RUN=true;
  const now=Date.now(), seen=lsJ('hk-thseen'), lines=[]; let mineNow=false;
  lsJ('hk-thseen',{no:d.reignNo,at:now});
  if(seen&&seen.no&&now-seen.at>1800000){ const n=d.reignNo-seen.no; lines.push(n>0?`前回のあと、王座は<b>${n}</b>回替わりました。`:'前回のあと、王座は替わっていません。'); }
  const mine=(lsJ('hk-mych')||[]).find(x=>x.r==='win'&&now-x.at<14*864e5);
  if(mine&&API){ try{ const R=(await fetch(API+'/api/hall').then(r=>r.json())).reigns||[]; const g=R.find(x=>x.cid===mine.id);
    if(g&&!g.ended_at){ mineNow=true; lines.push(`あなたが送り出した<b>${esc(g.display)}</b>は、いまも王者です（防衛${g.defenses}回）。`); }
    else if(g){ const nx=R.find(x=>x.cid===g.lostcid); lines.push(`あなたが送り出した<b>${esc(g.display)}</b>は、${nx?'<b>'+esc(nx.display)+'</b>に':''}倒されました（防衛${g.defenses}回）。`); } }catch(_){} }
  if(!lines.length) return; THB={lines,btn:!mineNow}; thBackShow(); }
function thBackShow(){ const el=$('#throne'); if(!THB||!el||el.hidden||el.querySelector('.thback')) return; const h=el.querySelector('.sechead'); if(!h) return;
  const b=document.createElement('div'); b.className='thback'; b.innerHTML=THB.lines.map(x=>'<p>'+x+'</p>').join('')+(THB.btn?'<button type="button" class="btn small">いまの王者に挑む</button>':'');
  h.after(b); const k=b.querySelector('button'); if(k) k.onclick=()=>{ const x=$('#thx'); if(x) x.open=true; const t=$('#chT'); if(t){ t.scrollIntoView({block:'center'}); t.focus({preventScroll:true}); } }; }""")
repall("""  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; }); $('#hallopen').onclick=()=>openHall();""",
       """  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; }); $('#hallopen').onclick=()=>openHall(); thBackShow(); if(!new URLSearchParams(location.search).get('c')) thBack(d);""")
repall("</style>", r""".thback{margin:10px 0 4px;padding:8px 12px;border-left:4px solid var(--ink);background:var(--paper);font-size:14px}
.thback p{margin:0 0 4px}.thback .btn{margin-top:4px}
</style>""")

# ---- 140. 今日の一戦：見終わった人みんなに明日の一戦を少しだけ見せ、毎日の観戦の連続日数を出す（また来たくなる理由を作る。2026-11-24）
#   これまで明日の予告は、予想を当てた人だけだった
repall("function tdStreak(o){", "function tdDays(o){ let n=0; for(let k=0;k<400;k++){ const x=o[jstDay(k)]; if(x&&x.done) n++; else if(k===0) continue; else break; } return n; }   /* 今日の一戦を見た日の連続日数（今日まだなら昨日まで） */\nfunction tdStreak(o){")
repall("""      ${me.hit?'<div class="tdtmr" id="tdtmr">明日の一戦を少しだけ…</div>':''}""",
       """      ${tdDays(o)>1?`<div class="tddays">今日の一戦、<b>${tdDays(o)}</b>日連続で観戦中</div>`:''}<div class="tdtmr" id="tdtmr">明日の一戦を少しだけ…</div>""")
repall("""e.innerHTML=x?`当てたあなたに、明日の一戦を少しだけ：<b>${esc(x.a)}</b> が登場予定。相手は明日のお楽しみ`:'';""",
       """e.innerHTML=x?`${me.hit?'当てたあなたに、':''}明日の一戦を少しだけ：<b>${esc(x.a)}</b> が登場予定。相手は0時に発表`:'';""")
repall("</style>", r""".tddays{font-size:13px;margin-top:6px}
</style>""")

# ---- 141. フッターに「データの扱い」のページ（privacy.html）へのリンクを足す（2026-11-24）
repall("""<span class="fsns">公式X：<a href="https://x.com/hyakkakenten" target="_blank" rel="noopener">@hyakkakenten</a></span>""",
       """<span class="fsns">公式X：<a href="https://x.com/hyakkakenten" target="_blank" rel="noopener">@hyakkakenten</a>　<a href="privacy.html">データの扱い</a></span>""")

# ---- 143. 来訪と対戦数を、ブラウザの番号なしで数える（必要な分だけ残す。2026-11-25）
#   ・来訪：ブラウザの番号を送らず、「初めて／前日も来た／1週間以内／久しぶり」の印だけを送る（前回送った日から、ブラウザの中で判断する）
#   ・対戦数：今日の1・2・4・10試合目に届いたら、その節目を送る（番号なしで「遊んだ人の数」と「何試合遊んだか」を数えるため）
#     ブラウザの番号は、回数の上限を数えるためだけに今までどおり送る（サーバーは25時間で消す）
repall("""    fetch(API+'/api/visit',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({client:clientId(),ref,mob,fresh,land:LAND}),keepalive:true})""",
       """    const prev=localStorage.getItem('hk-vday'), dd=prev?Math.round((Date.parse(day)-Date.parse(prev))/864e5):0, ret=fresh?'new':dd===1?'d1':dd>=2&&dd<=7?'w':'long';
    fetch(API+'/api/visit',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({ref,mob,fresh,ret,land:LAND}),keepalive:true})""")
repall("""  const pr=presGet().slice(0,n); const body=JSON.stringify({n,k,r:pr,client:clientId()}); let ok=false;""",
       """  const pr=presGet().slice(0,n), today=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
  let dn={d:today,n:0}; try{ const x=JSON.parse(localStorage.getItem('hk-dayn')||'null'); if(x&&x.d===today) dn=x; }catch(_){}
  const rs=[1,2,4,10].filter(v=>dn.n<v&&dn.n+n>=v), mob=(()=>{ try{ return matchMedia('(pointer: coarse)').matches?1:0; }catch(_){ return 0; } })();
  let src='other'; try{ src=sessionStorage.getItem('hk-src')||'other'; }catch(_){}
  const body=JSON.stringify({n,k,r:pr,client:clientId(),rs,mob,s:src}); let ok=false;""")
repall("""  if(ok){ presSet(presGet().slice(pr.length)); setPend(pend()-n);""",
       """  if(ok){ try{ localStorage.setItem('hk-dayn',JSON.stringify({d:today,n:dn.n+n})); }catch(_){} presSet(presGet().slice(pr.length)); setPend(pend()-n);""")
repall("""const LAND=(()=>{""", """/* 来た元の種類（このタブで最初に開いたときの来た元。対戦数を送るときに使う。タブを閉じると消える） */
try{ if(!sessionStorage.getItem('hk-src')){ let h=''; try{ h=document.referrer?new URL(document.referrer).hostname.toLowerCase():''; }catch(_){} if(h===location.hostname) h='';
  sessionStorage.setItem('hk-src',!h?'direct':/freegame-mugen\\.jp$/.test(h)?'mugen':/(^|\\.)(t\\.co|x\\.com|twitter\\.com)$/.test(h)?'x':/(google|bing|yahoo|duckduckgo)\\./.test(h)?'search':'other'); } }catch(_){}
const LAND=(()=>{""")

# ---- 144. 「所属先」を「〜の一部」に変える（2026-11-25）
#   元は Wikidata の「〜の一部である（part of）」。組織への所属に限らず、戦争の中の戦い・神話・法律の条文・百名山・株価指数の構成銘柄なども入るため
#   記事データの文字（「所属先：〇〇」）は、読み込んだときに置き換える（事実の表・脚注・共有の文がまとめて変わる）
repall("""return JSON.parse(await new Response(r.body.pipeThrough(ds)).text()); }).catch(e=>{ delete BUCKET[k];""",
       """return JSON.parse((await new Response(r.body.pipeThrough(ds)).text()).replace(/"所属先：/g,'"〜の一部：')); }).catch(e=>{ delete BUCKET[k];""")
repall("""  '親分召喚':'{A}の【{N}】！ 所属先の{F}が丸ごと駆けつけた。',""",
       """  '親分召喚':'{A}の【{N}】！ {F}が丸ごと駆けつけた。',""")
repall("""      if(/^所属/.test(t)) return 5;""", """      if(/^(所属|〜の一部)/.test(t)) return 5;""")

# ---- 145. アルバムなどの「〜の一部」の召喚相手を、アルバム一覧から歌手本人に差し替えた分の実況と表（データは tools/artist_summon.py で差し替え。2026-11-25）
#   「◯◯の時系列順のアルバムが丸ごと駆けつけた」→「◯◯本人が駆けつけた」。同じ歌手の別の作品と戦うときは「相手も◯◯の作品」と添える
repall("""line=tp||SUMMON_LINE[mv[1]]||'{A}の【{N}】！ {F}が駆けつけた。';""",
       """const art=mv[1]==='親分召喚'&&/^アーティスト：/.test(mv[3]||''); line=tp||(art?'{A}の【{N}】！ {F}本人が駆けつけた。':SUMMON_LINE[mv[1]])||'{A}の【{N}】！ {F}が駆けつけた。';""")
repall("""        else if(mv[1]==='親分召喚'&&tg.some(t=>F[y.i][9].includes(t[2]))) line+='……が、{B}もその一員なので、半分くらいは相手側に立っている。'; }""",
       """        else if(mv[1]==='親分召喚'&&tg.some(t=>F[y.i][9].includes(t[2]))) line+=art?'……が、{B}も{F}の作品なので、半分くらいは相手側に立っている。':'……が、{B}もその一員なので、半分くらいは相手側に立っている。'; }""")
repall("""      if(/^(所属|〜の一部)/.test(t)) return 5;""", """      if(/^(所属|〜の一部|アーティスト：)/.test(t)) return 5;""")

# ---- 146. 重さの呼び方を、ふつうの使い分けに合わせる（2026-11-25）
#   人・動物・キャラクターは「体重」、それ以外（星・乗り物・機械・道具など）は「質量」。技【のしかかり】の言い回しはそのまま
#   事実の表では、「高さ333m」などの数値の行も「項目名｜中身」の2列に分ける
#   対戦の計算（エンジン）は変えない。技の候補を作ったあとで、文字だけ置き換える
repall("""let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;""",
       """// 重さの呼び方：生き物とキャラクターは「体重」、それ以外は「質量」
const LIVE_RE=/^ヒト$|^架空の人$|タクソン|^犬種$|^猫種$|^(馬|ヒツジ|牛)の品種$|^イヌ$|動物の個体|宇宙犬|サーカスの象|ポケモン|ウルトラビースト|ヒスイのすがた|キャラクター|登場人物|ゆるキャラ|^架空の人型|ミュータント|ウーキー|サーヴァント|ホムンクルス|プロレス/;
const massFix=i=>{ if(!POOL[i]||(CL[i]&&LIVE_RE.test(CL[i][1]||''))) return; POOL[i]=POOL[i].map(m=>m&&m[1]==='のしかかり'&&/^体重/.test(String(m[3]||''))?m.map((x,k)=>(k===2||k===3)&&typeof x==='string'?x.replace(/^体重/,'質量'):x):m); };
for(let i=0;i<F.length;i++) massFix(i);
{ const reg0=register; register=function(rec){ const i=reg0(rec); if(i>=0) massFix(i); return i; }; }
let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;""")
repall("""      else if(/^体重/.test(d)){""", """      else if(/^(体重|質量)/.test(d)){""")
repall("""const ibx=t=>{ t=String(t); const k=t.indexOf('：'); return k>0&&k<16?""",
       """const ibx=t=>{ t=String(t); { const m=t.indexOf('：')<0&&t.match(/^(高さ|標高|体重|質量|面積|人口|全長|最大水深)(?=[約0-9０-９])/); if(m) t=m[1]+'：'+t.slice(m[1].length); else if(/^時速[約0-9]/.test(t)) t='速さ：'+t; } const k=t.indexOf('：'); return k>0&&k<16?""")

# ---- 147. 共有の文に「名場面の1行」を入れる。共有リンクから来た人に「好きな記事で挑む」入口を出す（2026-11-26）
#   名場面：実況の行に点を付け、いちばん点の高い1行だけを選ぶ（選び直しはしない。一期一会の1行にする）
#   Xの文字数に収まらないときは、技の行を「【技名】中身」に縮め、結果も「◯◯の勝ち。」に縮める。今日の一戦は予想の文のまま
#   入口：自由対戦の共有リンク（?a=&b=）で来た最初の試合だけ、主のボタンを「記事を選ぶ」にし、勝った記事を残して相手の入力欄を開く
repall("""const LAND=(()=>{""",
       """// 名場面：実況の行に点を付けて、いちばん点の高い1行（同じ点なら早い行）。t は共有にそのまま使う形、s は縮めた形
//   その試合でしか出ない中身（第三の記事の名前・数字）がある行を優先し、決まり文句の審判員の一言は、ほかにないときだけ使う
function scenes(r,ai,bi){ const L=[], nm=[F[ai][0],F[bi][0]], third=[...new Set(((r&&r.summoned)||[]).map(t=>String(t[0]||'').replace(/\\s*\\(.*\\)$/,'')).filter(x=>x&&!nm.includes(x)))];
  ((r&&r.log)||[]).forEach((l,k)=>{ const s=String(l.s||'').replace(/\\s+[^。]*の構えで[0-9]+軽減。$/,'').trim(); if(!s) return; let t=s, sh=s, sc=2;
    if(l.kai){ t=sh='審判員「'+s.replace(/^解説「([\\s\\S]*)」$/,'$1')+'」'; sc=1; }
    else if(l.side<0){ if(/^【|倍$/.test(s)) return; t=sh='「'+s+'」'; }
    else { if(l.mv&&l.mv[0]==='SUMMON') sc+=2; const m=s.match(/^.+?の(【[^】]+】)[！。]\\s*([\\s\\S]+)$/); t='「'+s+'」'; sh=m?m[1]+m[2]:t; }
    if(!l.kai){ if(third.some(n=>s.includes(n))) sc+=3; if(/[0-9０-９]/.test(s)) sc+=1; if(/桁/.test(s)) sc+=2;
      if(/……が、|気まずい|なかった|以上である|勝手に|気づかなかった|編集合戦|所要時間|まばら/.test(s)) sc+=3; }
    const n=[...sh].length; if(n>60) sc-=5; else if(n>50) sc-=1; if(n<14) sc-=3;
    L.push({t,s:sh,sc,k}); });
  return L.filter(x=>x.sc>0).sort((a,b)=>b.sc-a.sc||a.k-b.k).slice(0,1); }
let SH1_DONE=false;   // 共有リンクから来た最初の試合の入口は1回だけ
const LAND=(()=>{""")
repall("""  share=fitPost(share)+'\\n'+DISC;""",
       """  // 名場面の1行を入れる（今日の一戦は予想の文のまま）
  const SC=TDY?[]:scenes(r,ai,bi); let scI=0; const base=share;
  const mkShare=()=>{ if(!SC.length) return fitPost(base)+'\\n'+DISC; const hd=(base.match(/^【[^】]+】/)||['【百科拳典】'])[0], body=base.slice(hd.length), vs=hd+F[ai][0]+' vs '+F[bi][0], room=280-24-xlen(DISC)-1;
    const tl=(base.match(/(第\\d+代王者に。|王者は\\d+度目の防衛。)$/)||[''])[0], short=(w===null?'引き分け。':F[w][0]+'の勝ち。')+tl, x=SC[scI];
    for(const ln of [x.t,x.s]) for(const tail of [body,short]){ const t=vs+'\\n'+ln+'\\n'+tail; if(xlen(t)<=room) return t+'\\n'+DISC; }
    return fitPost(vs+'\\n'+x.s+'\\n'+short)+'\\n'+DISC; };
  share=mkShare();
  const sh1=!TDY&&!M&&!current.orig&&LAND==='battle'&&!SH1_DONE; if(sh1) SH1_DONE=true;""")
repall("""<a class="url" href="${esc(SHAREURL)}">この試合のURL</a></div>""",
       """<a class="url" href="${esc(SHAREURL)}">この試合のURL</a></div>""")
repall("""  if($('#nshare')) $('#nshare').onclick=""",
       """  if($('#mychal')) $('#mychal').onclick=()=>{ const tg=w!==null?w:bi, sd=tg===ai?0:1; sel[sd]=tg; sel[1-sd]=null; renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const x=$('#in'+(1-sd)); if(x) x.focus({preventScroll:true}); },450); };
  if($('#nshare')) $('#nshare').onclick=""")
repall("""${w!==null?`<button type="button" class="btn big" id="cont">${esc(F[w][0])}に次の挑戦者</button>`:''}""",
       """${sh1?`<div class="sub" style="flex-basis:100%">${esc(F[w!==null?w:bi][0])}に、好きな記事で挑もう</div><button type="button" class="btn big" id="mychal">記事を選ぶ</button>`:w!==null?`<button type="button" class="btn big" id="cont">${esc(F[w][0])}に次の挑戦者</button>`:''}""")
repall("""<button type="button" class="btn" id="back">選び直す</button>""",
       """${sh1?'':'<button type="button" class="btn" id="back">選び直す</button>'}""")

repall(""".share output{flex:1;min-width:0;""", """.share output{white-space:pre-line;flex:1;min-width:0;""")   # 共有の文の改行を、画面でもそのまま見せる

# ---- 148. 共有の画面でXなどを選ぶと、本文が落ちてURLだけになる問題を直す（2026-11-26）
#   iPhoneのXアプリなどは、共有の画面に本文とURLを別々に渡すとURLしか受け取らない。URLを本文の末尾に入れて、本文だけで渡す
repall("""navigator.share({title:'百科拳典',text:$('#share').textContent,url:SHAREURL})""",
       """navigator.share({text:$('#share').textContent+'\\n'+SHAREURL})""")
repall("""navigator.share({title:'百科拳典 仲間さがし',text:famText(g),url:famURL(key)})""",
       """navigator.share({text:famText(g)+'\\n'+famURL(key)})""")# ---- 150. 都道府県の応援：共有の文に県の名前とその月の成績・順位を入れる。月の初めの空の表を呼びかけにする（2026-11-27）
#   名場面を入れる形（patch 147）にしたとき、文が長いと「◯◯の勝ち。」に縮めていて、どの県を応援したかが消えていた
#   県の成績は、県対抗の表と同じ読み込み（1分ごと）を使い、この試合の分を足して出す（サーバーにはあとでまとめて届くため）
repall("""let PBD=null, PBIO=null;""",
       """let PBD=null, PBIO=null, PBDJ=null;
function prefFetch(){ if(!API) return null; if(!PBD||Date.now()-PBD.t>60000){ PBD={t:Date.now(),p:fetch(API+'/api/pref').then(r=>r.ok?r.json():null).catch(()=>null)}; PBD.p.then(j=>{ if(j) PBDJ=j; }); } return PBD.p; }
// 共有の文の最後：県の勝ち負けと、その月の成績・順位（3県以上が試合をしていれば）
function prefTail(O,won){ const p=O.p; let t=won===null?`${p}は引き分け。`:won?`${p}の勝ち！`:`${p}、惜しくも敗れた。`;
  try{ const j=PBDJ; if(j&&Array.isArray(j.rows)){ const rows=j.rows.map(x=>({...x})); let me=rows.find(x=>x.p===p); if(!me){ me={p,w:0,l:0,c:0}; rows.push(me); } if(won===true) me.w++; else if(won===false) me.l++;
    const S=rows.map(x=>({...x,s:(x.w+5)/(x.w+x.l+10)})).sort((a,b)=>b.s-a.s||b.w-a.w), rk=S.findIndex(x=>x.p===p)+1, mon=+String(j.m||'').slice(5,7);
    t+=`${mon?mon+'月':'今月'}は${me.w}勝${me.l}敗`+(S.length>=3?`（${rk}位）`:'')+'。'; } }catch(_){}
  return t; }""")
repall("""  if(!PBD||Date.now()-PBD.t>60000) PBD={t:Date.now(),p:fetch(API+'/api/pref').then(r=>r.ok?r.json():null).catch(()=>null)};""",
       """  prefFetch();""")
repall("""async function prefBattle(o){ o=o||{};""", """async function prefBattle(o){ o=o||{}; prefFetch(); /* 共有の文に県の成績を入れるため、試合のあいだに読んでおく */""")
repall("""const SC=TDY?[]:scenes(r,ai,bi);""", """const PRT=PRF?prefTail(PRF,w===null?null:w===ai):''; const SC=TDY?[]:scenes(r,ai,bi);""")
repall("""const hd=(base.match(/^【[^】]+】/)||['【百科拳典】'])[0], body=base.slice(hd.length),""",
       """const hd=PRF?'【百科拳典 '+PRF.p+'を応援】':(base.match(/^【[^】]+】/)||['【百科拳典】'])[0], body=PRF?PRT+'\\n#'+PRF.p+'を応援':base.slice(hd.length),""")
repall("""short=(w===null?'引き分け。':F[w][0]+'の勝ち。')+tl, x=SC[scI];""", """short=PRF?PRT:(w===null?'引き分け。':F[w][0]+'の勝ち。')+tl, x=SC[scI];""")
repall("""この試合のURL</a>""", """${PRF?'応援のURL':'この試合のURL'}</a>""")
repall("""'<p class="fsub">まだ試合がありません</p>'""", """`<p class="fsub">${mon?mon+'月の':'今月の'}県対抗が始まりました。最初に勝ち星をあげた県が1位になります。</p>`""")

repall("""    for(const ln of [x.t,x.s]) for(const tail of [body,short]){""",
       """    const LN=[x.t,x.s], TL=[body,short], ORD=PRF?TL.flatMap(tl=>LN.map(ln=>[ln,tl])):LN.flatMap(ln=>TL.map(tl=>[ln,tl]));   /* 県の応援は、県の名前と #◯◯を応援 を名場面の長さより優先する */
    for(const [ln,tail] of ORD){""")
repall("""t+=`${mon?mon+'月':'今月'}は${me.w}勝${me.l}敗`+(S.length>=3?`（${rk}位）`:'')+'。'; } }catch(_){}""",
       """if(me.w+me.l) t+=`${mon?mon+'月':'今月'}は${me.w}勝${me.l}敗`+(S.length>=3?`（${rk}位）`:'')+'。'; } }catch(_){}""")

# ---- 151. 機械の来訪を数えない（2026-11-28）
#   これまでは「スクロール」でも来訪として数えていた。ページが自分で試合の位置へスクロールするので、巡回する機械も数えていた
#   人の操作（押す・キー・触る・ホイール）があり、画面に出ているときだけ数える
#   （11/28〜12/2 は比べるため「開かれた」（画面に4秒出た）も別に数えた。開かれただけの多くは機械の読み込みと分かったのでやめた）
repall("""  if(!bot){ const go=()=>{ ['pointerdown','scroll','keydown','touchstart'].forEach(e=>removeEventListener(e,go,true)); sendVisit(); };
    ['pointerdown','scroll','keydown','touchstart'].forEach(e=>addEventListener(e,go,{capture:true,passive:true})); } }""",
       """  if(!bot){ const EV=['pointerdown','keydown','touchstart','wheel']; const go=e=>{ if(e&&e.isTrusted===false) return; if(document.visibilityState!=='visible') return; EV.forEach(x=>removeEventListener(x,go,true)); sendVisit(); };
    EV.forEach(e=>addEventListener(e,go,{capture:true,passive:true})); } }""")

# ---- 152. 検索に載る道を整える：トップのページの題名に、何のゲームかを入れる（2026-11-28）
repall("""<title>百科拳典（ひゃっかけんてん）</title>""", """<title>百科拳典（ひゃっかけんてん）｜Wikipediaの記事どうしが事実で戦うブラウザゲーム</title>""")

# ---- 153. 百科ダンジョンを「目的地へのリンクたどり＋目的地で決戦」にする（試作。2026-11-28）
#   毎日、入口と目的地をお題にする（同じ日なら誰でも同じ）。お題とリンクのつながりは前もって作ってある（tools/links_build.py。Releases から配る）。遊ぶときに Wikipedia には問い合わせない
#   道中は戦わない。いまいる記事のリンク先から扉を6つ出す（目的地がリンク先にあれば必ず入れる）。扉は全部のリンク先からくじで選ぶ（日・記事ごとに決まる）
#   （2026-11-30：🔭（目的地にリンクしている扉の目印）は外した。扉ごとにリンクのつながりを読むので重く、答えが見えすぎる）
#   くぐった記事を「相棒」にできる（何度でも替えられる。決戦の下馬評を優勢／互角／劣勢で見せる）。目的地に着いたら、相棒と目的地の記事で1回だけ試合をする
#   お題は、入口のままでは勝てず、道中のどれかの記事が目的地に勝てるものだけにする。道のりの扉（助け舟）は3リンク目から、扉の中に道のりの記事がなければ足す
#   10手で着けなければ終わり。記録は hk-dg2（この端末だけ）
repall("""async function dgInit0(){ const box=$('#dgbox'); if(!box) return;""",
       """/* ---- 目的地へのリンクたどり ---- */
const DG2_MAX=10, DG2_DOORS=6;
let DG2=null;   // {day, s（入口の記事名）, goal, gi, walk, near:Set（目的地にリンクしている記事）, pos, me, path:[{t,ev}], seen:Set}
const dg2Rec=()=>{ try{ const o=JSON.parse(localStorage.getItem('hk-dg2')||'{}'); return o.day===jstDay()?o:null; }catch(_){ return null; } };
const dg2Save=(end)=>{ if(!DG2) return; try{ localStorage.setItem('hk-dg2',JSON.stringify({day:DG2.day,s:DG2.s,goal:DG2.goal,path:DG2.path,me:F[DG2.me][1],end:end||''})); }catch(_){} };
const dg2Hops=path=>path.filter(p=>p.ev==='step'||p.ev==='goal').length;
const DG2E={start:'🏁',step:'🚪',goal:'🏆'};
const dg2Path=path=>path.map((p,k)=>`${k?`<span class="dgn">${k}</span>`:''}${DG2E[p.ev]||'🚪'}${esc(p.t)}`).join(' → ');
const dg2Line=o=>{ const n=dg2Hops(o.path); return o.end==='win'?`${n}リンクで到着、決戦に勝利`:o.end==='lose'?`${n}リンクで到着、決戦に敗れた`:o.end==='draw'?`${n}リンクで到着、決戦は引き分け`:o.end==='over'?`${DG2_MAX}リンクで届かず`:`${n}リンクで引き返した`; };
function dg2Share(o){ const md=o.day.slice(5).replace('-','/').replace(/^0/,''); return `百科ダンジョン ${md}\n${o.s} から ${o.goal} へ：${dg2Line(o)}${o.me&&o.end&&o.end!=='quit'&&o.end!=='over'?`（相棒：${o.me}）`:''}\n${o.path.map(p=>DG2E[p.ev]||'🚪').join('')}\n${o.path.map(p=>p.t).join(' → ')}\n${location.origin}/`; }
/* リンクのつながり（data/l。Releases から配る）：1ファイルに振り分け4つ分。記事の番号 = 振り分け番号×1024 + data/t の並び順 */
const TLIST={}, LFILE={};
function tlist(k){ if(!TLIST[k]) TLIST[k]=fetch('data/t/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(e=>{ delete TLIST[k]; throw e; }); return TLIST[k]; }
function lfile(j){ if(!LFILE[j]) LFILE[j]=fetch('data/l/'+j+'.bin?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); const b=new Uint8Array(await r.arrayBuffer()); let p=0;
    const rd=()=>{ let x=0, s=1, c; do{ c=b[p++]; x+=(c&0x7f)*s; s*=128; }while(c&0x80); return x; };
    const out=[]; for(let q=0;q<4;q++){ const n=rd(), rows=new Array(n); for(let i=0;i<n;i++){ const m=rd(), L=new Array(m); let prev=-1; for(let z=0;z<m;z++){ prev=prev+1+rd(); L[z]=prev; } rows[i]=L; } out.push(rows); } return out; }).catch(e=>{ delete LFILE[j]; throw e; }); return LFILE[j]; }
async function tid(t){ const k=fnv(t)%NB, T=await tlist(k), i=T.indexOf(t); return i<0?-1:(k<<10)|i; }
async function linkIds(t){ const k=fnv(t)%NB, T=await tlist(k), i=T.indexOf(t); if(i<0) return []; const f=await lfile(k>>2); return (f[k&3]||[])[i]||[]; }
async function idTitle(id){ const T=await tlist(id>>10); return T[id&1023]; }
/* 今日のお題（data/dg/YYYY-MM.json。つながりと一緒に前もって作ってある）：入口の候補と、目的地までの最短の道の候補。
   ここでは「入口のままでは目的地に勝てず、道中のどれかの記事なら勝てる」最初のものを選ぶ（誰が開いても同じになる） */
async function dg2Puzzle(day){ const j=await fetch('data/dg/'+day.slice(0,7)+'.json?v='+VER).then(r=>r.ok?r.json():null).catch(()=>null); const opts=j&&j[day]; if(!opts) return null;
  for(const o of opts){ const i0=await loadTitle(o.s).catch(()=>-1); if(i0<0||BLOCK.has(i0)||isChamp(i0)||NORAND.has(F[i0][1])) continue;
    for(const p of o.g){ const ids=await Promise.all(p.map(t=>loadTitle(t).catch(()=>-1))); if(ids.some(x=>x<0)) continue; const gi=ids[ids.length-1]; if(BLOCK.has(gi)||isChamp(gi)) continue;
      const wins=i=>analyze(i,gi,true).r.w===i; if(!wins(i0)&&ids.slice(1,-1).some(wins)) return {i0,gi,walk:p}; } }
  return null; }
async function dg2Doors(){ const here=F[DG2.pos][1], ids=await linkIds(here), S=new Set(ids);
  const must=[]; if(S.has(DG2.gid)) must.push(DG2.goal); let help=null; if(!must.length&&dg2Hops(DG2.path)>=2){ for(let j=DG2.wid.length-2;j>=1;j--) if(S.has(DG2.wid[j])){ help=DG2.walk[j]; break; } }   /* 道のりの扉（助け舟）は3リンク目から。扉の中になければ足す */
  const key=new Map(ids.map(x=>[x,hash('dg2/'+DG2.day+'/'+here+'/'+x)])), cand=ids.filter(x=>x!==DG2.gid).sort((a,b)=>key.get(a)-key.get(b)).slice(0,60);
  const ts=(await Promise.all(cand.map(x=>idTitle(x).catch(()=>null)))).filter(t=>t&&!DG_NG.test(t)&&!DG2.seen.has(t));
  const P=new Set(POPULAR), A=ts.filter(t=>P.has(t)), B=ts.filter(t=>!P.has(t)), order=[];
  for(let k=0;k<Math.max(A.length,B.length);k++){ if(k<A.length) order.push(A[k]); if(k<B.length) order.push(B[k]); }   /* よく読まれている記事と、そうでない記事を交互に（扉が似たものばかりにならないように） */
  const out=[]; for(const t of must){ const i=await loadTitle(t).catch(()=>-1); if(i>=0&&!BLOCK.has(i)) out.push(i); }
  for(let k=0;k<order.length&&k<36&&out.length<DG2_DOORS;k+=12){ const L=await Promise.all(order.slice(k,k+12).map(t=>loadTitle(t).catch(()=>-1)));
    for(const i of L){ if(out.length>=DG2_DOORS) break; if(i<0||BLOCK.has(i)||isChamp(i)||NORAND.has(F[i][1])||out.includes(i)) continue; out.push(i); } }
  if(help&&!out.some(i=>F[i][1]===help)){ const hi=await loadTitle(help).catch(()=>-1); if(hi>=0&&!BLOCK.has(hi)){ if(out.length>=DG2_DOORS) out[out.length-1]=hi; else out.push(hi); } }
  return out.sort((a,b)=>hash('dg2-door/'+DG2.day+'/'+F[a][1])-hash('dg2-door/'+DG2.day+'/'+F[b][1])); }
/* 決戦の下馬評（試合前の見込み。番狂わせはありうる）：優勢／互角／劣勢 */
const dg2Odds=i=>{ try{ const b=analyze(i,DG2.gi).baseW; return b===i?'優勢':b===null||b===undefined?'互角':'劣勢'; }catch(_){ return ''; } };
const dg2Head=()=>`<div class="dgfl">${dg2Hops(DG2.path)}／${DG2_MAX}リンク</div><div>目的地：<b>${esc(F[DG2.gi][0])}</b>　${dgClue(DG2.gi)}</div><div>いまいる記事：<b>${esc(F[DG2.pos][0])}</b>　${dgClue(DG2.pos)}${DG2.pos!==DG2.me?`<br><span class="dgc">相棒にしたときの決戦の下馬評：${dg2Odds(DG2.pos)}</span>`:''}</div><div>相棒：<b>${esc(F[DG2.me][0])}</b>　<span class="dgc">決戦の下馬評：${dg2Odds(DG2.me)}</span></div><div class="dgpath">${dg2Path(DG2.path)}</div>`;
async function dg2Start(i0,walk,near){ const wid=await Promise.all(walk.map(t=>tid(t))); DG2={day:jstDay(),s:F[i0][1],goal:walk[walk.length-1],gi:TIX[walk[walk.length-1]],gid:wid[wid.length-1],walk,wid,near,pos:i0,me:i0,path:[{t:F[i0][1],ev:'start'}],seen:new Set([F[i0][1]])}; dg2Save(''); dg2Floor(); }
async function dg2Floor(){ const box=$('#dgbox'); box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgst">扉を探しています…</div>`;
  if(dg2Hops(DG2.path)>=DG2_MAX){ dg2End('over'); return; }
  let doors; try{ doors=await dg2Doors(); }catch(_){ doors=null; } if(!DG2) return;
  if(!doors){ box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgres">扉を開けませんでした（通信を確かめてください）</div><button type="button" class="btn big dgin" id="dgretry">もう一度</button>`; $('#dgretry').onclick=()=>dg2Floor(); return; }
  if(!doors.length){ dg2End('quit','🧱 この先に扉がない'); return; }
  const canTake=DG2.pos!==DG2.me;
  box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgq">どの扉に進む？</div><div class="dgdoors">${doors.map((d,k)=>`<button type="button" class="btn dgd" data-k="${k}"><span>${F[d][1]===DG2.goal?'🏆':'🚪'} <b>${esc(F[d][0])}</b><br>${dgClue(d)}</span></button>`).join('')}</div><div class="trow">${canTake?`<button type="button" class="btn small" id="dgtake">相棒にする</button>`:''}<button type="button" class="btn small" id="dgquit">引き返す</button></div>`;
  box.querySelectorAll('.dgd').forEach(b=>b.onclick=()=>dg2Go(doors[+b.dataset.k]));
  if($('#dgtake')) $('#dgtake').onclick=()=>{ DG2.me=DG2.pos; dg2Save(''); dg2Floor(); };
  $('#dgquit').onclick=()=>dg2End('quit','🏳️ 引き返した'); }
function dg2Go(d){ DG2.seen.add(F[d][1]);
  if(F[d][1]===DG2.goal){ DG2.path.push({t:F[d][1],ev:'goal'}); dg2Final(d); return; }
  DG2.path.push({t:F[d][1],ev:'step'}); DG2.pos=d; dg2Save(''); dg2Floor(); }
/* 目的地での決戦：連れてきた選手と、目的地の記事で1回だけ */
function dg2Final(g){ dgPlay(); const me=DG2.me, an=analyze(me,g), r=an.r, w=r.w; const how=r.how||(r.kind==='KO'?r.tick+'カウントでKO':r.kind==='判定'?'判定':r.kind||''); const dm=(an.dec||[]).find(x=>x.who===w&&x.move); const key=dm?`。決め手は【${esc(dm.move)}】`:'';
  const end=w===me?'win':w===null?'draw':'lose';
  dg2End(end, end==='win'?`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦で相棒の<b>${esc(F[me][0])}</b>が勝った！<div class="dgc">${esc(how)}${key}</div>`:end==='draw'?`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦は引き分け`:`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦で相棒の<b>${esc(F[me][0])}</b>が敗れた…<div class="dgc">相手の${esc(how)}${key}</div>`, [me,g]); }
function dg2End(end,msg,pair){ dg2Save(end); const o=dg2Rec()||{day:DG2.day,s:DG2.s,goal:DG2.goal,path:DG2.path,me:F[DG2.me][1],end}; const share=dg2Share(o), box=$('#dgbox');
  box.innerHTML=`<div class="dgfl">${esc(dg2Line(o))}</div>${msg?`<div class="dgres${end==='lose'?' lose':''}">${msg}</div>`:end==='over'?`<div class="dgres lose">⌛ ${DG2_MAX}リンクで目的地に届かなかった</div>`:''}<div class="dgpath">${dg2Path(o.path)}</div><button type="button" class="btn big dgin" id="dgcopy">${dgShareLab()}</button><div class="dgsub">${pair?`<button type="button" class="btn small" id="dgw">決戦を観戦</button>`:''}<button type="button" class="btn small" id="dgagain">閉じる</button></div>`;
  $('#dgcopy').onclick=()=>dgCopy(share);
  if($('#dgw')) $('#dgw').onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle(pair); };
  $('#dgagain').onclick=()=>{ DG2=null; dgInit(); }; }
async function dgInit0(){ const box=$('#dgbox'); if(!box) return; return dg2Init(); }
async function dg2Init(){ const box=$('#dgbox'); if(!POPULAR.length){ box.textContent='今日のお題を用意できませんでした。'; return; } const day=jstDay();
  const o=dg2Rec(); if(o&&o.end){ box.innerHTML=`<div class="dgfl">今日は ${esc(dg2Line(o))}</div><div class="dgst">${esc(o.s)} から ${esc(o.goal)} へ</div><div class="dgpath">${dg2Path(o.path)}</div><button type="button" class="btn big dgin" id="dgcopy">${dgShareLab()}</button><div class="dgst">次のお題は明日</div>`; $('#dgcopy').onclick=()=>dgCopy(dg2Share(o)); return; }
  if(o&&!o.end){ o.end='quit'; try{ localStorage.setItem('hk-dg2',JSON.stringify(o)); }catch(_){} return dg2Init(); }   /* 途中で離れたら、そこまでで引き返した扱い */
  box.innerHTML='<div class="dgst">今日のお題を用意しています…</div>';
  const pz=await dg2Puzzle(day).catch(()=>null); const t0=pz?pz.i0:-1, gi=pz?pz.gi:-1, walk=pz?pz.walk:null;
  if(gi<0){ box.innerHTML='<div class="dgst">今日のお題を用意できませんでした。少しあとで開き直してください。</div>'; return; }
  box.innerHTML=`<div class="dgst">今日のお題</div><div class="dgq">${esc(F[t0][0])} から ${esc(F[gi][0])} へ</div><div class="dgst">目的地：${dgClue(gi)}</div><button type="button" class="btn big dgin" id="dgtoday">出発する</button><div class="dgst">リンクの扉をたどって、${DG2_MAX}リンク以内に目的地へ。途中の記事を相棒にして、目的地の記事と1回だけ決戦する。1日1回</div>`;
  $('#dgtoday').onclick=()=>dg2Start(t0,walk,new Set()); }
async function dgInit0_old(){ const box=$('#dgbox'); if(!box) return;""")
repall("""<span>リンクの扉をくぐって、どこまで潜れるか</span>""", """<span>リンクの扉をたどって、目的地へ</span>""")
repall("""<small>リンクの扉をくぐって潜る</small>""", """<small>リンクをたどって目的地へ</small>""")

# ---- 154. 今日の一戦の組み合わせを、一度出したら変えない（2026-11-28）
#   組み合わせは人気記事の一覧から計算するので、記事データを作り直すと過去の日（共有済みのリンク）も替わってしまう
#   共有画像を作ったとき（毎日0時すぎ）にサーバーへ預けた組み合わせ（表 today_og）があれば、それを使う。預けたものがない日（未来・預ける前）だけ計算する
repall("""async function todayPair(day){ const nr=await Promise.all(""",
       """async function todaySaved(day){ if(!API||day>jstDay()) return null;
  try{ const j=await fetch(API+'/api/today?d='+day).then(r=>r.ok?r.json():null); if(!j||!j.a||!j.b) return null;
    const one=async x=>{ const i=await loadTitle(x.title||x.name).catch(()=>-1); return i>=0&&(x.title?F[i][1]===x.title:F[i][0]===x.name)?i:-1; };   /* 記事名がない古い記録は、表示名が同じときだけ使う */
    const a=await one(j.a), b=await one(j.b); return a>=0&&b>=0&&a!==b?{day,a,b}:null; }catch(_){ return null; } }
async function todayPair(day){ const sv=await todaySaved(day); if(sv) return sv; const nr=await Promise.all(""")

# ---- 155. 王者の殿堂：歴代王者は直近20代だけ出し、残りは「すべて見る」で開く（2026-11-29）
#   王者が200代を超え、一覧が長くなりすぎたため。殿堂入り・伝説の条件は変えない
rep(".hl-his{margin:0;", ".hl-all{margin:6px 0 10px}\n.hl-his{margin:0;")
rep("""${R.map(x=>`<li value="${x.id}">""", """${R.map((x,i)=>`<li value="${x.id}"${i>=HIS_N?' hidden':''}>""")
rep("""</ol></div>
  <div class="fnote">試合の名前を押すと、その試合を見られます。🏛""", """</ol>${R.length>HIS_N?`<div class="hl-all"><button type="button" class="btn small" id="hlall">すべて見る（${R.length}代）</button></div>`:''}</div>
  <div class="fnote">試合の名前を押すと、その試合を見られます。🏛""")
rep("""dlg.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); dlg.close(); replayChallenge(+a.dataset.c); });""",
    """dlg.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); dlg.close(); replayChallenge(+a.dataset.c); });
  const ha=dlg.querySelector('#hlall'); if(ha) ha.onclick=()=>{ dlg.querySelectorAll('.hl-his li[hidden]').forEach(li=>li.hidden=false); ha.parentNode.remove(); };""")
rep("const HALL_MIN=5, HALL_LEG=10;", "const HALL_MIN=5, HALL_LEG=10, HIS_N=20;   /* 歴代王者は直近20代だけ最初に出す */")
#   殿堂入り（防衛5〜9回）は札をやめ、1行ずつ（記事名と防衛回数）に並べる。押すと在位・王座を取った試合などを開く。伝説の王者は札のまま
rep(".hl-none{font-size:13px;", ".hl-row{border-bottom:1px solid var(--line);padding:7px 0}\n.hl-row summary{display:flex;align-items:baseline;gap:10px;cursor:pointer;font-size:15px}\n.hl-row summary .nm{flex:1;font-weight:700;overflow-wrap:anywhere}\n.hl-row summary .dn{font-size:13px;color:var(--muted);white-space:nowrap}\n.hl-row summary{list-style:none}.hl-row summary::-webkit-details-marker{display:none}.hl-row summary .dn::after{content:' ▸'}.hl-row[open] summary .dn::after{content:' ▾'}\n.hl-row .sub{font-size:12px;color:var(--muted);margin:4px 0 0}\n.hl-row .lk{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:4px;font-size:13px}\n.hl-none{font-size:13px;")
rep("""  const best=[...R].sort((a,b)=>b.defenses-a.defenses||a.id-b.id)[0];""", """  const row=x=>`<details class="hl-row"><summary><span class="nm">${esc(x.display)}</span><span class="dn">防衛 <b>${x.defenses}</b>回</span></summary>
    <div class="sub">第${x.id}代王者${x.ended_at?'':'・在位中'} ／ 在位 ${esc(span(x.started_at,end(x)))}（${esc(ymd(x.started_at))}〜${x.ended_at?esc(ymd(x.ended_at)):''}） ／ 王座を取った人：${esc(x.holder)}</div>
    <div class="lk">${rp(x.cid,'王座を取った試合 ▶')}${x.ended_by?(x.lostcid?rp(x.lostcid,esc(x.ended_by)+'に敗れた試合 ▶'):'<span>'+esc(x.ended_by)+'に敗れる</span>'):''}</div></details>`;
  const best=[...R].sort((a,b)=>b.defenses-a.defenses||a.id-b.id)[0];""")
rep("${fame.map(plq).join('')", "${fame.map(row).join('')")

# ---- 156. 百科ダンジョン：扉に出さない記事に「◯◯年の…」と元号（昭和・平成など）も足す（2026-11-29）
#   お題を作る tools/links_build.py の HUB と同じ決まり。お題の道筋も、扉に出る記事だけで作る
rep(r"""const DG_NG=/^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国/;""", r"""const DG_NG=/^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国|^\d+年の|^(昭和|平成|令和|大正|明治)$/;   /* tools/links_build.py の HUB と同じ */""")

# 確認画面の枠と、使わなくなった表示を消す
rep('  <section id="review" class="card" hidden></section>\n', '')
# ---- 県対抗の順位を「勝ち越し数（勝ち−負け）」の順にする。同じなら勝ち数の多い順（2026-11-30）
#   これまでの均した勝率（(勝ち+5)÷(試合+10)）は表に出ない数字で、勝ち数の多い県が下に見えて分かりにくかった。表と共有の文の順位を同じ決まりにする
#   表は上位10県と自分の県。間が空くときは「…」の行を入れる
repall(".map(x=>({...x,s:(x.w+5)/(x.w+x.l+10)})).sort((a,b)=>b.s-a.s||b.w-a.w)", ".map(x=>({...x,s:x.w-x.l})).sort((a,b)=>b.s-a.s||b.w-a.w||(a.p<b.p?-1:a.p>b.p?1:0))")
rep('<small class="fsub">（勝率順）</small>', '<small class="fsub">（勝ち越し順）</small>')
rep("const T=S.slice(0,10); if(rk>=10) T.push(S[rk]);", "const T=S.slice(0,10); if(rk>=10){ if(rk>10) T.push(null); T.push(S[rk]); }   /* 間が空くときは「…」 */")
rep("T.map(x=>{ const i=S.indexOf(x);", "T.map(x=>{ if(!x) return '<li class=\"pgap\" aria-hidden=\"true\">…</li>'; const i=S.indexOf(x);")
rep("<span>${x.w}勝${x.l}敗${x.c?'・応援'+x.c:''}</span>", "<em>${x.s>0?'+'+x.s:x.s<0?'−'+(-x.s):'±0'}</em><span>${x.w}勝${x.l}敗${x.c?'・応援'+x.c:''}</span>")
rep(".pbd li.me b{color:var(--a)}", ".pbd li.me b{color:var(--a)}.pbd li em{font-style:normal;font-weight:700;font-size:14px;min-width:2.6em;text-align:right}.pbd li.pgap{justify-content:center;color:var(--muted);padding:0;line-height:1.2}")
# ---- 県の応援の共有の文：名場面の1行が長いときは、名場面を縮めて「#◯◯を応援」を必ず残す（2026-12-01）
#   これまでは名場面が長いと、文字数に収めるため #◯◯を応援 のほうを落としていた
rep("    return fitPost(vs+'\\n'+x.s+'\\n'+short)+'\\n'+DISC; };", """    if(PRF){ const fx=vs+'\\n\\n'+body; let s=x.s; if(xlen(fx+s)>room){ while(s.length>2&&xlen(fx+s+'…」')>room) s=s.slice(0,-1); s=s.length>2?s+'…」':''; }   /* 名場面を縮める。入らなければ名場面なし */
      return (s?vs+'\\n'+s+'\\n'+body:vs+'\\n'+body)+'\\n'+DISC; }
    return fitPost(vs+'\\n'+x.s+'\\n'+short)+'\\n'+DISC; };""")
#   名場面の2つの長さ（短い言い方・長い言い方）で収まらないときは、#◯◯を応援 を落とした形を使わず、名場面を縮める
rep("ORD=PRF?TL.flatMap(tl=>LN.map(ln=>[ln,tl])):", "ORD=PRF?LN.map(ln=>[ln,body]):")
# ---- 入場の演出：入力欄にカーソルが残ったまま試合が始まると（王座戦の挑戦のあとなど）、スマホのキーボードのせいで全面の演出が画面の一部にしか出ない。始める前にカーソルを外す（2026-12-02）
rep("  if(noIntro) begin();\n  else { const o=document.createElement('div'); o.className='intro';", "  try{ const ae=document.activeElement; if(ae&&ae!==document.body&&ae.blur) ae.blur(); }catch(_){}\n  if(noIntro) begin();\n  else { const o=document.createElement('div'); o.className='intro';")
# ---- 泥仕合：技が5つより多いときも、決着の一撃（最後の技）は必ず実況に出す。間を省いたことも1行で書く（2026-12-02）
#   これまでは最初の4つだけを出していたので、決め手が出ず、体力が急に0になったように見えた
rep("midKai(moves.slice(0,4),K0,ai,bi).forEach(m=>log.push(m));", """if(moves.length>5){ midKai(moves.slice(0,4),K0,ai,bi).forEach(m=>log.push(m)); const pre=moves[moves.length-2], n=moves.length-5;
      log.push(sys('（このあとも技の応酬が'+n+'手続いた）',pre.hp)); log.push(moves[moves.length-1]); }   /* 決着の一撃 */
    else midKai(moves,K0,ai,bi).forEach(m=>log.push(m));""")
# ---- 157. 百科ダンジョン：目的地に着いたら、到着を祝う場面を出してから、相棒を選んで決戦を観戦する（試作。2026-12-02）
#   これまでは着いた瞬間に決戦の結果まで1枚の札で出て、着いた喜びより「敗れた」が先に目に入った。決戦も自動で済み、観戦は押したときだけだった
#   1) 到着の場面：🏆 到着！ 目的地の名前、リンク数（最短の道と比べる）、たどった道
#   2) 決戦：通ってきた記事から相棒を選ぶと、入場の演出から決戦が始まる（試合の結果の札に「ダンジョンに戻る」）
#   3) 結果の札と共有の文は2段：先に到着（リンク数・道のり）、後に決戦の勝ち負け。決戦に負けても赤い枠にしない
repall("if(F[d][1]===DG2.goal){ DG2.path.push({t:F[d][1],ev:'goal'}); dg2Final(d); return; }",
       "if(F[d][1]===DG2.goal){ DG2.path.push({t:F[d][1],ev:'goal'}); dg2Arrive(d); return; }")
repall("function dg2Final(g){", """/* 到着の場面：着いたことを祝ってから、決戦の相棒を選ぶ */
async function dg2Arrive(g){ dg2Save(''); const box=$('#dgbox'), n=dg2Hops(DG2.path), best=Math.max(1,DG2.walk.length-1);
  const names=[...new Set(DG2.path.filter(p=>p.ev!=='goal').map(p=>p.t))], ids=[];
  for(const t of names){ const i=await loadTitle(t).catch(()=>-1); if(i>=0&&!BLOCK.has(i)&&!ids.includes(i)) ids.push(i); }
  if(!ids.includes(DG2.me)) ids.unshift(DG2.me);
  box.innerHTML=`<div class="dgarr"><div class="dgtro" aria-hidden="true">🏆</div><div class="dgfl">到着！</div><div class="dgq">${esc(F[g][0])}</div><div class="dgst">${n<=best?'<b>最短ルート！</b> ':''}${n}リンクで到着${n>best?`（最短は${best}リンク）`:''}</div></div><div class="dgpath">${dg2Path(DG2.path)}</div><div class="dgq">決戦の相棒を選ぶ</div><div class="dgdoors">${ids.map(i=>`<button type="button" class="btn dgd dgme" data-i="${i}"><span><b>${esc(F[i][0])}</b>${i===DG2.me?'（いまの相棒）':''}<br><span class="dgc">決戦の下馬評：${dg2Odds(i)}</span></span></button>`).join('')}</div>`;
  box.querySelectorAll('.dgme').forEach(b=>b.onclick=()=>{ DG2.me=+b.dataset.i; dg2Final(g); });
  try{ box.scrollIntoView({block:'start',behavior:'smooth'}); }catch(_){} }
function dg2Final(g){""")
# 決戦は結果を先に記録してから、入場の演出つきで観戦する
repall("""  dg2End(end, end==='win'?`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦で相棒の<b>${esc(F[me][0])}</b>が勝った！<div class="dgc">${esc(how)}${key}</div>`:end==='draw'?`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦は引き分け`:`🏆 目的地の<b>${esc(F[g][0])}</b>に到着。決戦で相棒の<b>${esc(F[me][0])}</b>が敗れた…<div class="dgc">相手の${esc(how)}${key}</div>`, [me,g]); }""",
       """  const n=dg2Hops(DG2.path), arr=`<div class="dgres1">🏆 <b>${esc(F[g][0])}</b>に到着（${n}リンク）</div>`;
  dg2End(end, arr+(end==='win'?`<div>決戦：相棒の<b>${esc(F[me][0])}</b>が勝利！<div class="dgc">${esc(how)}${key}</div></div>`:end==='draw'?`<div>決戦：引き分け</div>`:`<div>決戦：相棒の<b>${esc(F[me][0])}</b>は惜しくも敗れた<div class="dgc">相手の${esc(how)}${key}</div></div>`), [me,g]);
  MODE=null; ORIG={k:'dg',live:1}; startBattle([me,g]); }""")
repall("""const dg2Line=o=>{ const n=dg2Hops(o.path); return o.end==='win'?`${n}リンクで到着、決戦に勝利`:o.end==='lose'?`${n}リンクで到着、決戦に敗れた`:o.end==='draw'?`${n}リンクで到着、決戦は引き分け`:""",
       """const dg2Line=o=>{ const n=dg2Hops(o.path); return o.end==='win'?`${n}リンクで到着！ 決戦も勝利`:o.end==='lose'?`${n}リンクで到着！ 決戦は惜しくも敗れた`:o.end==='draw'?`${n}リンクで到着！ 決戦は引き分け`:""")
# 共有の文：先に到着と道のり、後に決戦
repall("""function dg2Share(o){ const md=o.day.slice(5).replace('-','/').replace(/^0/,''); return `百科ダンジョン ${md}\n${o.s} から ${o.goal} へ：${dg2Line(o)}${o.me&&o.end&&o.end!=='quit'&&o.end!=='over'?`（相棒：${o.me}）`:''}\n${o.path.map(p=>DG2E[p.ev]||'🚪').join('')}\n${o.path.map(p=>p.t).join(' → ')}\n${location.origin}/`; }""",
       """function dg2Share(o){ const md=o.day.slice(5).replace('-','/').replace(/^0/,''), n=dg2Hops(o.path), arr=['win','lose','draw'].includes(o.end);
  const head=arr?`${o.s} から ${o.goal} へ：${n}リンクで到着！`:`${o.s} から ${o.goal} へ：${dg2Line(o)}`;
  const fin=arr?`\n決戦：${o.end==='win'?'勝利':o.end==='draw'?'引き分け':'惜しくも敗れた'}（相棒：${o.me}）`:'';
  return `百科ダンジョン ${md}\n${head}\n${o.path.map(p=>DG2E[p.ev]||'🚪').join('')}\n${o.path.map(p=>p.t).join(' → ')}${fin}\n${location.origin}/`; }""")
repall("""${msg?`<div class="dgres${end==='lose'?' lose':''}">${msg}</div>`""", """${msg?`<div class="dgres${end==='over'||end==='quit'?' lose':''}">${msg}</div>`""")
repall("const noIntro=reduce||(current.orig&&current.orig.k==='dg');", "const noIntro=reduce||(current.orig&&current.orig.k==='dg'&&!current.orig.live);   /* ダンジョンの決戦は、着いてすぐの1回目だけ入場の演出から */")
repall("current.orig&&current.orig.k==='pref'?prefBtns(w===null?null:w===ai):", """current.orig&&current.orig.k==='pref'?prefBtns(w===null?null:w===ai):current.orig&&current.orig.k==='dg'?'<button type="button" class="btn big" id="todg">ダンジョンに戻る</button>':""")
repall("{ const o=current.orig; if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='fam'?openFam(o.key):openMine(); }",
       "{ const o=current.orig; if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='fam'?openFam(o.key):openMine(); }\n  if($('#todg')) $('#todg').onclick=()=>{ const d=$('#dg'); if(!d) return; const m=d.closest('details'); if(m) m.open=true; d.scrollIntoView({block:'start'}); };")
repall(".dgres.lose{border-color:var(--red,#c33)}", """.dgres.lose{border-color:var(--red,#c33)}
.dgres1{font-weight:700;margin-bottom:4px}
.dgarr{text-align:center;padding:4px 0 2px}
.dgarr .dgfl{font-size:28px}
.dgtro{font-size:52px;line-height:1.1;animation:dgpop .7s cubic-bezier(.2,1.6,.4,1) both}
.dgarr .dgfl,.dgarr .dgq,.dgarr .dgst{animation:dgup .5s ease-out both}
.dgarr .dgq{animation-delay:.15s;font-size:18px}.dgarr .dgst{animation-delay:.3s}
@keyframes dgpop{0%{transform:scale(.2) rotate(-12deg);opacity:0}100%{transform:none;opacity:1}}
@keyframes dgup{0%{transform:translateY(8px);opacity:0}100%{transform:none;opacity:1}}
@media (prefers-reduced-motion:reduce){.dgtro,.dgarr .dgfl,.dgarr .dgq,.dgarr .dgst{animation:none}}""")
# ---- 158. 入場の演出：画面を押したら演出を飛ばして試合を始める（2026-12-02）
#   これまでは演出が押した指を素通しにしていたので、押すと下の画面（前の画面のボタンや何もない所）に当たり、
#   （押した指が離れたとき＝click で進める。押した瞬間に消すと、離したときの click が下の画面に当たるため）
#   「何も出ずに元の画面に戻った」「何もない所を押した」ように感じた。演出が押した指を受け止め、すぐ試合に進める
repall(".intro{position:fixed;inset:0;z-index:60;overflow:hidden;pointer-events:none;", ".intro{position:fixed;inset:0;z-index:60;overflow:hidden;cursor:pointer;touch-action:none;")
repall("document.body.append(o); introT=setTimeout(begin,1900); }", "o.addEventListener('click',e=>{ e.preventDefault(); e.stopPropagation(); if(introT){ clearTimeout(introT); begin(); } }); document.body.append(o); introT=setTimeout(begin,1900); }")
# ---- 159. 百科ダンジョン：決戦の下馬評を出さない（2026-12-03）
#   下馬評は技を使わない基本の強さだけの見込みで、「優勢」でも負けることがあり紛らわしかった。
#   お題は「道の途中に勝てる相棒がいる」ものだけになった（tools/dg_win.mjs）ので、誰が勝てるかは遊ぶ人が見抜く
repall("${DG2.pos!==DG2.me?`<br><span class=\"dgc\">相棒にしたときの決戦の下馬評：${dg2Odds(DG2.pos)}</span>`:''}", "")
repall("<b>${esc(F[DG2.me][0])}</b>　<span class=\"dgc\">決戦の下馬評：${dg2Odds(DG2.me)}</span></div>", "<b>${esc(F[DG2.me][0])}</b></div>")
repall("${i===DG2.me?'（いまの相棒）':''}<br><span class=\"dgc\">決戦の下馬評：${dg2Odds(i)}</span></span>", "${i===DG2.me?'（いまの相棒）':''}</span>")
# ---- 160. 百科ダンジョン：「引き返す」をやめて「1つ戻る」にする（2026-12-03）
#   新しい版は途中で戦わないので、引き返して守るものがなく、押しても決戦なしで終わるだけだった（離れれば同じ扱いになる）
#   代わりに、1つ前の記事に戻れるようにする。戻るのにも1リンク使う（遠回りしてでも戻るかを考える）。行き止まりでも戻れる
#   途中でページを離れたときの終わり方（quit）は「中断」と書く
repall("const DG2E={start:'🏁',step:'🚪',goal:'🏆'};", "const DG2E={start:'🏁',step:'🚪',goal:'🏆',back:'↩️'};")
repall("const dg2Hops=path=>path.filter(p=>p.ev==='step'||p.ev==='goal').length;", "const dg2Hops=path=>path.filter(p=>p.ev==='step'||p.ev==='goal'||p.ev==='back').length;")
repall(":`${n}リンクで引き返した`; };", ":`${n}リンクで中断`; };")
repall("path:[{t:F[i0][1],ev:'start'}],seen:new Set([F[i0][1]])};", "path:[{t:F[i0][1],ev:'start'}],seen:new Set([F[i0][1]]),trail:[]};")
repall("""  if(!doors.length){ dg2End('quit','🧱 この先に扉がない'); return; }
  const canTake=DG2.pos!==DG2.me;""", """  const canBack=DG2.trail.length>0, backB=canBack?`<button type="button" class="btn small" id="dgback">1つ戻る（${esc(F[DG2.trail[DG2.trail.length-1]][0])}・1リンク使う）</button>`:'';
  if(!doors.length){ if(!canBack){ dg2End('quit','🧱 この先に扉がない'); return; }
    box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgres">🧱 この先に扉がない</div><div class="trow">${backB}</div>`; $('#dgback').onclick=dg2Back; return; }
  const canTake=DG2.pos!==DG2.me;""")
repall("""<button type="button" class="btn small" id="dgtake">相棒にする</button>`:''}<button type="button" class="btn small" id="dgquit">引き返す</button></div>`;""", """<button type="button" class="btn small" id="dgtake">相棒にする</button>`:''}${backB}</div>`;""")
repall("""  $('#dgquit').onclick=()=>dg2End('quit','🏳️ 引き返した'); }""", """  if($('#dgback')) $('#dgback').onclick=dg2Back; }
/* 1つ前の記事に戻る（1リンク使う） */
function dg2Back(){ if(!DG2||!DG2.trail.length) return; const p=DG2.trail.pop(); DG2.path.push({t:F[p][1],ev:'back'}); DG2.pos=p; dg2Save(''); dg2Floor(); }""")
repall("DG2.path.push({t:F[d][1],ev:'step'}); DG2.pos=d; dg2Save(''); dg2Floor(); }", "DG2.trail.push(DG2.pos); DG2.path.push({t:F[d][1],ev:'step'}); DG2.pos=d; dg2Save(''); dg2Floor(); }")
# ---- 161. 百科ダンジョン：途中の「相棒にする」をやめる（2026-12-03）
#   相棒は目的地に着いたときに、通ってきた記事から選ぶようになった（157）ので、途中で決める意味がなくなった
#   扉の下は「1つ戻る」だけにし、上の「相棒：」の行と、到着の場面の「（いまの相棒）」も出さない
repall("""</b>　${dgClue(DG2.pos)}</div><div>相棒：<b>${esc(F[DG2.me][0])}</b></div><div class="dgpath">""", """</b>　${dgClue(DG2.pos)}</div><div class="dgpath">""")
repall("""  const canTake=DG2.pos!==DG2.me;\n""", "")
repall("""${canTake?`<button type="button" class="btn small" id="dgtake">相棒にする</button>`:''}${backB}</div>`;""", """${backB}</div>`;""")
repall("""  if($('#dgtake')) $('#dgtake').onclick=()=>{ DG2.me=DG2.pos; dg2Save(''); dg2Floor(); };\n""", "")
repall("""</b>${i===DG2.me?'（いまの相棒）':''}</span></button>`""", """</b></span></button>`""")
# ---- 162. 百科ダンジョン：途中で読み込み直しても、続きから遊べるようにする（2026-12-03）
#   これまでは途中で離れる・読み込み直すと「中断」で終わっていた。途中の道のり（hk-dg2 の path）は保存しているので、
#   開き直したら同じお題を出し直し、道のりをたどり直して（戻る・相棒・見た扉も）その場所から続ける。目的地に着いて相棒を選ぶ前なら、到着の場面から
#   お題が変わっていた（配布データが替わったなど）・記事が読めないときだけ、これまでどおり「中断」で終わる
repall("""  if(o&&!o.end){ o.end='quit'; try{ localStorage.setItem('hk-dg2',JSON.stringify(o)); }catch(_){} return dg2Init(); }   /* 途中で離れたら、そこまでで引き返した扱い */""",
"""  if(o&&!o.end){ box.innerHTML='<div class="dgst">続きを用意しています…</div>';   /* 途中で離れていたら、続きから */
    const pz=await dg2Puzzle(day).catch(()=>null);
    if(pz&&F[pz.i0][1]===o.s&&pz.walk[pz.walk.length-1]===o.goal&&Array.isArray(o.path)&&o.path.length&&o.path[0].t===o.s&&await dg2Start(pz.i0,pz.walk,new Set(),o).catch(()=>false)) return;
    o.end='quit'; try{ localStorage.setItem('hk-dg2',JSON.stringify(o)); }catch(_){} return dg2Init(); }""")
repall("""async function dg2Start(i0,walk,near){""", """async function dg2Start(i0,walk,near,o){""")
repall("""seen:new Set([F[i0][1]]),trail:[]}; dg2Save(''); dg2Floor(); }""", """seen:new Set([F[i0][1]]),trail:[]};
  if(o){ const D=DG2; DG2=null;   /* 保存した道のりを、手元でたどり直してから置き換える（読み込みの途中で、ほかの呼び出しと混ざらないように） */
    for(const p of o.path.slice(1)){ if(p.ev==='goal') break; const i=await loadTitle(p.t).catch(()=>-1); if(i<0) return false;
      if(p.ev==='back') D.trail.pop(); else D.trail.push(D.pos); D.pos=i; D.seen.add(p.t); }
    D.path=o.path; const me=o.me?await loadTitle(o.me).catch(()=>-1):-1; if(me>=0) D.me=me; DG2=D;
    if(o.path[o.path.length-1].ev==='goal'){ dg2Save(''); dg2Arrive(DG2.gi); return true; } }
  dg2Save(''); dg2Floor(); return true; }""")
# ---- 163. 技図鑑：出やすさの区分を、実際の試合で数え直した値に付け直す（2026-12-03）
#   技の種類を付け直したあと区分がずれ、「めずらしい」なのに半分の試合で出る技（作品ラッシュ）などがあった
#   よく読まれている記事どうしの2万試合で、1試合で見かける割合を数え、2%以上＝ふつう・0.2%以上＝めずらしい・それ未満＝激レアにした（data/movedex.json）
#   取った称号は記録に残っているので、付け直しで消えない
repall("fetch('data/movedex.json?v=2')", "fetch('data/movedex.json?v=3')")
# ---- 164. 特集：𝕏で1日1試合ずつ投稿する企画（流行語・M-1・紅白など）の試合と結果を一覧で見るページ（2026-12-04）
#   試合の日程と結果は data/sp.json（Git の手で直す表）。ページでは計算し直さない（あとで試合の計算を変えても、載せた結果は変わらない）
#   ネタばれしないよう、投稿日を過ぎた試合だけ載せる。その日の試合は結果を隠し、「結果を見る」で出す
#   新しい回戦・新しい試合を上に並べる（その日の試合がいちばん上）
#   入口：トップの一番上の1行（開催中・開幕前・終わったばかりの特集があるときだけ）と、?sp=<特集の名前>
rep('  <section id="today" class="card tdload">', '  <p class="spbar" id="spbar" hidden></p>\n  <section id="today" class="card tdload">')
repall("</style>", r""".spbar{margin:0 0 10px;font-size:14px}.spbar a{color:inherit;font-weight:700;text-decoration:underline;text-underline-offset:3px}.spbar small{margin-left:6px;color:var(--muted);font-weight:400}
.spdlg .fsub{margin:4px 0 0}.spdlg h3.sph{margin:14px 0 0;font-size:18px}
.spbox{margin-top:12px;padding:10px 12px;border:2px solid var(--ink);border-radius:8px;background:var(--paper);font-size:14px;line-height:1.6}.spbox b{font-size:16px}.spdlg .spbox ul{display:block;margin:6px 0 0;padding:0;list-style:none}.spdlg .spbox li{display:flex;flex-wrap:wrap;justify-content:space-between;column-gap:10px;border:0;border-top:1px dashed #bbb;border-radius:0;background:none;padding:4px 0;min-height:0;box-shadow:none}.spdlg .spbox li span:last-child{color:var(--muted);margin-left:auto;font-size:13px}
.spsc{display:flex;justify-content:center;align-items:center;gap:12px;margin-top:12px;font-weight:700}.spsc b{font-family:var(--f-display);font-weight:400;font-size:34px;line-height:1}.spsc .r b{color:#d1283a}.spsc .w b{color:#fff;-webkit-text-stroke:2px #111;paint-order:stroke fill}
.kb{display:inline-block;padding:0 6px;border:2px solid #111;border-radius:4px;font-size:12px;line-height:1.5;font-weight:700;vertical-align:1px;margin-right:4px}.kb.r{background:#d1283a;border-color:#d1283a;color:#fff}.kb.w{background:#fff;color:#111}
.spdlg ol.spm{list-style:none;margin:6px 0 0;padding:0;display:flex;flex-direction:column;gap:6px}.spm li{display:grid;grid-template-columns:1fr auto;align-items:center;column-gap:8px;border:2px solid var(--ink);border-radius:8px;padding:6px 10px;background:var(--paper)}.spm li>small{grid-column:1/-1;color:var(--muted)}.spm li>.trow{grid-column:2;grid-row:2/span 2;margin:0;display:flex;flex-direction:column;gap:4px}
.spvs{font-weight:700}.spvs .win{text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:3px}.spres{font-size:13px;grid-column:1}
.spnext{margin-top:10px;font-size:13px;color:var(--muted)}
</style>""")
rep("/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */", r"""/* ---------- 特集（𝕏で1日1試合ずつ投稿する企画の一覧。data/sp.json） ---------- */
let SPP=null;
const spLoad=()=>SPP||(SPP=fetch('data/sp.json?v='+(VER||Date.now())).then(r=>r.ok?r.json():{list:[]}).catch(()=>({list:[]})));
const spNm=(m,s)=>esc(m['n'+s]||m[s].replace(/ \([^)]*\)$/,''));
const spMD=d=>d.slice(5).replace('-','/').replace(/^0/,'').replace('/0','/');
const spState=(x,t)=>t<x.start?'pre':t>x.end?'done':'live';
async function spInit(){ const o=await spLoad(), t=jstDay(), L=o.list||[], b=$('#spbar'); if(!b) return;
  const live=L.filter(x=>spState(x,t)==='live'), pre=L.filter(x=>spState(x,t)==='pre'&&Date.parse(x.start)-Date.parse(t)<=7*864e5), done=L.filter(x=>spState(x,t)==='done'&&Date.parse(t)-Date.parse(x.end)<=30*864e5);
  const top=live[0]||pre[0]||done[0];
  if(top){ const S=live.length?live:[top];   /* 開催中が2つ以上なら、名前ごとに別のリンク（1つのリンクに行き先を2つ入れない） */
    b.innerHTML='特集：'+S.map(x=>'<a href="?sp='+encodeURIComponent(x.id)+'" data-id="'+esc(x.id)+'">'+esc(x.title)+'</a>').join('・')+'<small>'+spWhen(top,t)+(live.length?'':'　'+spMD(top.start)+'〜'+spMD(top.end))+'</small>';
    b.hidden=false; b.querySelectorAll('a').forEach(a=>a.onclick=e=>{ e.preventDefault(); spOpen(a.dataset.id); }); }
  const q=new URLSearchParams(location.search).get('sp'); if(q&&L.some(x=>x.id===q)) spOpen(q); }
async function spOpen(id){ const o=await spLoad(), t=jstDay(), L=o.list||[], x=L.find(y=>y.id===id)||L[0]; if(!x) return;
  let dl=$('#spdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='spdlg'; dl.className='dexdlg spdlg'; dl.setAttribute('aria-label','特集'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const M=x.m.filter(m=>m.d<=t), next=x.m.find(m=>m.d>t), kh=x.kind==='kh';
  const res=m=>(m.w?(m.w==='a'?spNm(m,'a'):spNm(m,'b'))+'の勝ち':'引き分け')+'（'+esc(m.lab)+'）';
  const row=m=>{ const hide=m.d===t, side=s=>kh&&!m.ex?(s==='a'?'r':'w'):'';
    const nm=s=>'<span class="'+side(s)+(!hide&&m.w===s?' win':'')+'">'+(kh&&!m.ex?(s==='a'?'<span class="kb r">紅</span>':'<span class="kb w">白</span>'):'')+spNm(m,s)+'</span>';
    return '<li><small>'+spMD(m.d)+(kh?'　'+esc(m.r):'')+(hide?'　きょうの試合':'')+'</small><div class="spvs">'+nm('a')+' vs '+nm('b')+'</div>'
      +'<div class="spres"'+(hide?' hidden':'')+'>'+res(m)+'</div><div class="trow"><a class="btn small" href="?a='+encodeURIComponent(m.a)+'&b='+encodeURIComponent(m.b)+'">観戦</a>'+(hide?'<button type="button" class="btn small spshow">結果を見る</button>':'')+'</div></li>'; };
  let head='';
  if(kh&&M.length){ const P=x.m.filter(m=>!m.ex&&(m.d<t||(spState(x,t)==='done'))); const r=P.filter(m=>m.w==='a').length, w=P.filter(m=>m.w==='b').length, dr=P.filter(m=>!m.w).length;
    head='<div class="spsc"><span class="r"><span class="kb r">紅組</span> <b>'+r+'</b></span><span>−</span><span class="w"><b>'+w+'</b> <span class="kb w">白組</span></span></div><p class="fsub" style="text-align:center">'+(spState(x,t)==='done'?(r===w?'引き分け':(r>w?'紅組':'白組')+'の優勝')+(dr?'（引き分け'+dr+'）':''):'きのうまでの成績')+'</p>'; }
  else { const f=x.m.find(m=>m.r==='決勝'); if(f&&f.d<t&&f.w){ const ch=spNm(f,f.w), op=spNm(f,f.w==='a'?'b':'a'); head='<div class="spbox">🏆 優勝：<b>'+ch+'</b><br>決勝　'+op+'に'+esc(f.lab)+'</div>'; } }
  if(x.cmp&&t>=(x.cmpFrom||'2026-12-01')){ const c=x.cmp; head+='<div class="spbox">📢 '+esc(c.head)+'：<b>'+esc(c.main)+'</b><ul>'+c.rows.map(r=>'<li><span>'+esc(r[0])+'</span><span>'+esc(r[1])+'</span></li>').join('')+'</ul>'+(c.foot?'<p class="fsub">'+esc(c.foot)+'</p>':'')+'</div>'; }
  const groups=[]; for(const m of M){ const k=kh?'':m.r; let g=groups.find(y=>y[0]===k); if(!g) groups.push(g=[k,[]]); g[1].push(m); }
  const list=M.length?groups.reverse().map(([k,A])=>(k?'<h3>'+esc(k)+'</h3>':'')+'<ol class="spm">'+A.slice().reverse().map(row).join('')+'</ol>').join(''):'';
  dl.innerHTML='<div class="dexh"><h2>特集</h2><button type="button" class="btn small" id="spclose">閉じる</button></div>'
    +(L.length>1?'<div class="dexfl">'+L.map(y=>'<button type="button" class="btn small dexf'+(y===x?' on':'')+'" data-id="'+esc(y.id)+'" aria-pressed="'+(y===x)+'">'+esc(y.title)+'</button>').join('')+'</div>':'')
    +'<h3 class="sph">'+esc(x.title)+'</h3><p class="fsub">'+esc(x.sub)+'</p>'+head+'<div class="dexlist">'+list+'</div>'
    +(next?'<p class="spnext">次の試合：'+spMD(next.d)+'（'+esc(x.tag)+' で毎日1試合）</p>':'');
  dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>spOpen(b.dataset.id));
  dl.querySelectorAll('.spshow').forEach(b=>b.onclick=()=>{ const li=b.closest('li'); li.querySelector('.spres').hidden=false; const m=M.find(y=>y.d===t);   /* 1つの特集で、1日の試合は1つ */ li.querySelectorAll('.spvs span').forEach((s,k)=>{ if(m&&m.w===(k?'b':'a')) s.classList.add('win'); }); b.remove(); });
  $('#spclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); } dl.scrollTop=0; }
setTimeout(spInit,0);

/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */""")
# ---- 165. 特集：勝ち抜き戦をトーナメント表（図）で見せる（2026-12-04）
#   左に出場した記事、右へ線をつなぎ、勝ち上がった線を赤く太くする。図は載っている試合（投稿日を過ぎたもの）だけで組む（ネタばれしない）
#   形は試合の表から組み立てる（ある試合の両者が、それより前の試合の勝者なら、その試合につなぐ）。1回戦の数がそろわない形（最後の1枠など）でも描ける
repall("</style>", r""".sptree{margin-top:12px;overflow-x:auto}.sptree svg{display:block;width:100%;height:auto;max-width:520px;font-family:inherit}
</style>""")
rep("/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */", r"""/* 勝ち抜き戦の図。M：載せる試合、t：今日（今日の試合は勝ち負けを伏せる） */
function spTree(x,M,t){ if(x.kind!=='ko'||!M.length) return '';
  const used=new Set(), seen=m=>m.d<t;
  const nmOf=title=>spNm({a:title,na:(M.find(y=>y.a===title&&y.na)||{}).na||(M.find(y=>y.b===title&&y.nb)||{}).nb},'a');
  const node=(title,before)=>{ const m=M.filter(y=>y.d<before&&(y.a===title||y.b===title)&&!used.has(y)).sort((p,q)=>q.d<p.d?-1:1)[0];
    if(!m) return {leaf:1,nm:nmOf(title)};
    used.add(m); return {m,kids:[node(m.a,m.d),node(m.b,m.d)]}; };
  let roots=[]; for(const m of M.slice().sort((p,q)=>q.d<p.d?-1:1)){ if(used.has(m)) continue; used.add(m); roots.push({m,kids:[node(m.a,m.d),node(m.b,m.d)]}); }
  roots.reverse();
  /* 次の回戦の相手がまだ決まっていない試合は、「？」の枠につなぐ（図が途中で行き止まりに見えないように。結果のネタばれにはならない） */
  const NX={'1回戦':'準々決勝','2回戦':'準々決勝','最後の1枠':'準々決勝','準々決勝':'準決勝','準決勝':'決勝'};
  roots=roots.map(r=>NX[r.m.r]?{m:{r:NX[r.m.r]},ph:1,kids:[r,{leaf:1,nm:'？',ph:1}]}:r);
  /* 列は回戦ごとにそろえる（1回戦・準々決勝…）。知らない回戦名だけ、葉からの段数で置く */
  const ORD=['1回戦','2回戦','最後の1枠','準々決勝','準決勝','決勝'], seenR=new Set(), walk=n=>{ if(!n.leaf){ seenR.add(n.m.r); n.kids.forEach(walk); } }; roots.forEach(walk);
  const R=ORD.filter(r=>seenR.has(r)), ht=n=>n.leaf?0:1+Math.max(...n.kids.map(ht)), col=n=>R.includes(n.m.r)?R.indexOf(n.m.r)+1:ht(n);
  const D=Math.max(...roots.map(col)), RH=22, NW=128, CW=Math.max(30,Math.min(52,Math.floor(190/D))), W=NW+D*CW+16; let row=0, out='', labs={};
  const lay=n=>{ if(n.leaf){ n.y=row++*RH+RH; n.x=NW; const s=n.nm.length>9?n.nm.slice(0,8)+'…':n.nm; out+='<text x="0" y="'+(n.y+4)+'" font-size="12"'+(n.ph?' fill="#999"':'')+'>'+s+'</text>'; return; }
    n.kids.forEach(lay); n.y=(n.kids[0].y+n.kids[1].y)/2; n.x=NW+col(n)*CW; labs[n.x]=n.m.r; };
  roots.forEach(r=>{ lay(r); row+=.6; });
  const draw=n=>{ if(n.leaf) return; n.kids.forEach(draw); const w=!n.ph&&seen(n.m)?n.m.w:null;
    n.kids.forEach((k,i)=>{ const win=n.ph?(!k.leaf&&!k.ph&&seen(k.m)&&!!k.m.w):w===(i?'b':'a');
      out+='<path d="M'+k.x+' '+k.y+'H'+n.x+'V'+n.y+'" fill="none" stroke="'+(win?'#d1283a':'#999')+'" stroke-width="'+(win?3:1.5)+'"'+(k.ph?' stroke-dasharray="3 3"':'')+'/>'; });
    if(n.m.r==='決勝'&&w) out+='<path d="M'+n.x+' '+n.y+'h12" stroke="#d1283a" stroke-width="3"/>'; };
  roots.forEach(draw);
  const H=row*RH+8; let head=''; for(const [xx,r] of Object.entries(labs)) head+='<text x="'+xx+'" y="10" font-size="10" text-anchor="middle" fill="#777">'+esc(r.replace('準々決勝','準々').replace('準決勝','準決').replace('最後の1枠','1枠'))+'</text>';
  return '<div class="sptree"><svg viewBox="0 0 '+W+' '+(H+6)+'" role="img" aria-label="トーナメント表">'+head+'<g transform="translate(0,6)">'+out+'</g></svg></div>'; }

/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */""")
rep("""+'<h3 class="sph">'+esc(x.title)+'</h3><p class="fsub">'+esc(x.sub)+'</p>'+head+'<div class="dexlist">'+list+'</div>'""", """+'<h3 class="sph">'+esc(x.title)+'</h3><p class="fsub">'+esc(x.sub)+'</p>'+head+spTree(x,M,t)+'<div class="dexlist">'+list+'</div>'""")
# ---- 166. 特集：Wikipediaの記事を開けるようにする（2026-12-04）
#   試合の札には、結果の札と同じ「記事を読む　名前 ↗」の行を足す（.reads。名前そのものはリンクにしない：勝ちの太い下線と重なって読めない）
#   トーナメント表の名前はリンクにしない（図の中の文字は押せると分からず、読み上げでも1枚の絵として扱われる）
repall("</style>", r""".spm li>.reads{grid-column:1/-1;margin-top:4px;font-size:12px;color:var(--muted)}.spm li>.reads a{white-space:nowrap}
</style>""")
rep("const spState=(x,t)=>", """const spA=(t,h)=>'<a href="https://ja.wikipedia.org/wiki/'+encodeURIComponent(t.replace(/ /g,'_'))+'" target="_blank" rel="noopener">'+h+'</a>';\nconst spState=(x,t)=>""")
rep("""+res(m)+'</div><div class="trow">""", """+res(m)+'</div><div class="reads"><span>記事を読む</span>'+spA(m.a,spNm(m,'a')+' ↗')+spA(m.b,spNm(m,'b')+' ↗')+'</div><div class="trow">""")
#   「結果を見る」で勝った側に下線を付けるとき、紅白の札（.kb）を数えに入れない
rep("li.querySelectorAll('.spvs span').forEach(", "li.querySelectorAll('.spvs>span').forEach(")
# ---- 167. 特集：トップの「特集：」の行を、いつでも出す（2026-12-04）
#   開催中 → これから始まる（いちばん近いもの） → 終わったもの（いちばん新しいもの）の順に1つ選ぶ。前は開幕7日前から終わって30日までだけ出していた
rep("pre=L.filter(x=>spState(x,t)==='pre'&&Date.parse(x.start)-Date.parse(t)<=7*864e5), done=L.filter(x=>spState(x,t)==='done'&&Date.parse(t)-Date.parse(x.end)<=30*864e5);",
    "pre=L.filter(x=>spState(x,t)==='pre').sort((p,q)=>p.start<q.start?-1:1), done=L.filter(x=>spState(x,t)==='done').sort((p,q)=>p.end<q.end?1:-1);")
# ---- 168. 特集：終わったのか、これからか（いつからか）を、切り替えボタンと見出しの下に出す（2026-12-04）
#   切り替えボタン：名前の後ろに小さく「開催前」「開催中」「終了」。見出しの下：「開催前　2026/12/6〜2026/12/20」のように期間を出す
#   状態の言葉は、トップの行・切り替えボタン・見出しの下のどこでも同じ3つ（開催前・開催中・終了）にそろえる
repall("</style>", r""".spdlg .dexf small{margin-left:6px;font-weight:400;opacity:.75}.spst{margin:4px 0 0;font-size:13px;color:var(--muted)}.spst b{color:var(--ink);margin-right:8px}
</style>""")
rep("const spState=(x,t)=>", "const spWhen=(x,t)=>({pre:'開催前',live:'開催中',done:'終了'})[spState(x,t)];\nconst spState=(x,t)=>")
rep("""'" aria-pressed="'+(y===x)+'">'+esc(y.title)+'</button>'""", """'" aria-pressed="'+(y===x)+'">'+esc(y.title)+'<small>'+spWhen(y,t)+'</small></button>'""")
rep("""+esc(x.title)+'</h3><p class="fsub">'""", """+esc(x.title)+'</h3><p class="spst"><b>'+spWhen(x,t)+'</b>'+spMD(x.start)+'〜'+spMD(x.end)+'</p><p class="fsub">'""")
# ---- 169. 特集から観戦したら、結果の下の「特集に戻る」で同じ特集を開き直す（2026-12-04）
#   一門・代表戦の「〜に戻る」と同じ仕組み（ORIG）。観戦はページを読み直さずにその場で始める（記事を読めなければ、これまでどおりURLで開く）
repall("""current.orig&&current.orig.k==='mine'?'<button type="button" class="btn" id="toorig">代表戦に戻る</button>':''""",
       """current.orig&&current.orig.k==='mine'?'<button type="button" class="btn" id="toorig">代表戦に戻る</button>':current.orig&&current.orig.k==='sp'?'<button type="button" class="btn" id="toorig">特集に戻る</button>':''""")
repall("if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='fam'?openFam(o.key):openMine();",
       "if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='fam'?openFam(o.key):o.k==='sp'?spOpen(o.id):openMine();")
rep("dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>spOpen(b.dataset.id));",
    """dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>spOpen(b.dataset.id));
  dl.querySelectorAll('.spgo').forEach(b=>b.onclick=async e=>{ e.preventDefault(); const q=new URLSearchParams(b.getAttribute('href').slice(1));
    const a=await loadTitle(q.get('a')).catch(()=>-1), c=await loadTitle(q.get('b')).catch(()=>-1);
    if(a<0||c<0||BLOCK.has(a)||BLOCK.has(c)){ location.href=b.href; return; }
    dl.close(); sel[0]=a; sel[1]=c; renderPick(0); renderPick(1); updateFight(); ORIG={k:'sp',id:x.id}; startBattle([a,c]); });""")
rep("""<div class="trow"><a class="btn small" href="?a='+encodeURIComponent(m.a)""", """<div class="trow"><a class="btn small spgo" href="?a='+encodeURIComponent(m.a)""")
# ---- 170. 特集の日付を西暦つきにする（2026/12/6）。年をまたいでも、いつの試合か分かるように（2026-12-04）
rep("const spMD=d=>d.slice(5).replace('-','/').replace(/^0/,'').replace('/0','/');", "const spMD=d=>d.replace(/-0?/g,'/');")
# ---- 171. 特集の見直し（2026-12-04）
#   ・特集から観戦した対戦は、アドレスに &from=sp:<特集> を付ける。読み込み直しても「特集に戻る」が出る（共有の文・URLには付けない）
repall("try{ history.replaceState(null,'',battleURL()); }catch(_){}", "try{ history.replaceState(null,'',battleURL()+(current.orig&&current.orig.k==='sp'?'&from=sp:'+encodeURIComponent(current.orig.id):'')); }catch(_){}")
rep("const ch=isChamp(sel[0])||isChamp(sel[1]); startBattle(ch?[sel[0],sel[1]]:undefined);", "const ch=isChamp(sel[0])||isChamp(sel[1]); { const f=q.get('from')||''; if(f.startsWith('sp:')) ORIG={k:'sp',id:f.slice(3)}; } startBattle(ch?[sel[0],sel[1]]:undefined);")
#   ・勝ち抜き戦は、決勝が表に載るまで「終了」にしない（表を足し忘れたまま期間が過ぎても、優勝の欄がない「終了」にならない）
rep("const spState=(x,t)=>t<x.start?'pre':t>x.end?'done':'live';", "const spState=(x,t)=>t<x.start?'pre':t>x.end&&(x.kind!=='ko'||x.m.some(m=>m.r==='決勝'))?'done':'live';")
# ---- 172. 技図鑑に、相手しだいで出る技4つを足す（古参の貫禄・要出典・書きかけ指摘・北から目線。目録を作ったときの見本に入っていなかった）（2026-12-04）
#   出やすさは、よく読まれている記事どうしの2万試合で数えた：古参の貫禄 17.7%・要出典 10.1%（ふつう）、書きかけ指摘 0.5%（めずらしい）、北から目線 0%（激レア）
repall("fetch('data/movedex.json?v=3')", "fetch('data/movedex.json?v=4')")
# ---- 173. 読み込み中に表示がずれる（CLS）のを減らす（2026-12-05）
#   測ると、スマホでトップを開いた直後に2回ずれていた（合計およそ0.15）
#   ・特集の行：特集の表を読んでから出していたので、今日の一戦から下が約1行ぶん下がった → 行の場所を最初から空けておく
#   ・今日の一戦の説明：「ヒト」などの短い説明を、あとからWikipediaの説明（2〜3行）に差し替えるので、下が1行ぶん下がった
#     → 説明の欄を最初から2行ぶん（スマホは3行ぶん）空けておき、3行で打ち切る
rep('<p class="spbar" id="spbar" hidden></p>', '<p class="spbar" id="spbar"></p>')
repall("</style>", r""".spbar{min-height:24px}
.tdvs .tdk{min-height:calc(1.4em*2);display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
@media (max-width:480px){.tdvs .tdk{min-height:calc(1.4em*3)}}
#today.tdload.tdl2{min-height:287px}
</style>""")
#   ・今日の一戦の枠：遊んだことのある人は、できあがった枠に戦績表が加わるので、準備中の高さ（240px＋上下の余白）より約50px高く、下が下がった
#     → 記録がある人だけ、準備中の高さを戦績表のぶん高くしておく（初めての人は今の240pxでちょうど同じ）
#     戦績表（遊んだことのある人だけに出る）のぶんは、ページのスクリプトの最初のほう（記録の節の頭）で、記録があるときだけ足す
#     （別の <script> を足すと、エンジンを取り出す処理が最初の <script> を読んでしまうので、記録の節に入れる）
repall("/* ---------- 記録（この端末だけ） ---------- */\n", """/* ---------- 記録（この端末だけ） ---------- */
try{ if(Object.values(JSON.parse(localStorage.getItem('hk_today')||'{}')||{}).some(x=>x&&x.done)) document.getElementById('today')?.classList.add('tdl2'); }catch(_){}
""")
# ---- 174. 応援試合のあと、県の応援の欄（応援した試合数・県対抗の表）を最新にする（2026-12-05）
#   これまで：試合の結果は数分おきにまとめて送り、県対抗の表は1分覚えておくので、試合のあとも古い表のままだった
#   いま：応援試合が終わったら、その場で結果を送り（flushPlays）、少し待ってから表を読み直して描き直す（途中の CDN の覚えを避けるため ?t= を付ける）
#   送ってから読むので、この端末の分を足し算で上乗せはしない（二重に数えない）。数えない印（?nostat=1）のときは送らないので、表は変わらない
rep("function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; presAdd();",
    """function prefRefresh(){ if(!API) return; flushPlays(false); const go=()=>{ PBD={t:Date.now(),p:fetch(API+'/api/pref?t='+Date.now()).then(r=>r.ok?r.json():null).catch(()=>null)}; PBD.p.then(j=>{ if(j) PBDJ=j; }); prefDraw(); }; setTimeout(go,1500); setTimeout(go,6000); }   /* 送った結果の書き込みが遅れたときのため、少しあとにもう一度 */
function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; presAdd(); if(current&&current.orig&&current.orig.k==='pref') setTimeout(prefRefresh,0);""")
# ---- 175. 今日の県ダービー（2026-12-05）
#   県の応援に「工夫の余地」と「ライバル」を足す。毎日、隣どうしの2県を全員共通の組み合わせにし（組み合わせはサーバー /api/derby が決める）、
#   遊ぶ人はどちらかの県につき、種類（人物・名所・自然・名物・文化）と代表を自分で選んで、相手の県の代表（その日は決まった1つ）と1日1回戦う
#   勝ち負けは、ダービーの日ごとの合計（「秋田県 3 − 1 山形県」）に足す。誰が出陣したかは持たない。出陣したかどうかはこの端末にだけ覚える（hk_derby）
#   主のボタンは「出陣する」1つにし、これまでの「応援試合」は副（btn）にする
#   見た目は今日の一戦と同じ部品（対戦の表示 .tdvs・問いかけ .tdq・2択のボタン .tdbtn）を使う。今日の一戦だけに効いていた決まりを、ダービーの欄にも効かせる
for _sel in ['#today .tdvs', '#today .tdq', '#today .tdbtn', '#today .mlink']:
    repall(_sel, ':is(#today,.pdby) ' + _sel.split(' ', 1)[1])
repall("</style>", r""".pdby .tdvs{margin:4px 0 8px}.pdby .tdvs .off{opacity:.4}.pdby .tdq{margin-bottom:8px}.pdby select{margin:6px 0}.pdby .pdop{margin:8px 0 4px}
</style>""")
rep("""<div class="sechead"><h2>都道府県を応援</h2><span>ゆかりの県の記事で戦う</span></div>
    <select id="psel\"""", """<div class="sechead"><h2>都道府県を応援</h2><span>ゆかりの県の記事で戦う</span></div><div id="pdby"></div><div class="pbd"><div class="pbh">いつもの応援試合</div></div>
    <select id="psel\"""")
rep("""<div class="trow"><button type="button" class="btn big" id="pgo"${o.p?'':' disabled'}>応援試合</button></div>""",
    """<div class="trow"><button type="button" class="btn" id="pgo"${o.p?'':' disabled'}>応援試合</button></div>""")
rep("""  prefBoardLater();
  $('#psel').onchange=""", """  prefBoardLater(); derbyDraw();
  $('#psel').onchange=""")
rep("function prefBoard(){ prefReps();", "function prefBoard(){ prefReps(); derbyDraw();")
rep("c&&c.orig&&c.orig.k==='pref'?esc(c.orig.p)+'の応援試合 ／ '", "c&&c.orig&&c.orig.k==='pref'&&c.orig.derby?'今日の県ダービー ／ '+esc(c.orig.p)+' 対 '+esc(c.orig.q)+' ／ '+esc(c.orig.c)+'対決':c&&c.orig&&c.orig.k==='pref'?esc(c.orig.p)+'の応援試合 ／ '")   # 表を読むとき（API が使えるようになってから）にもダービーを描く
rep("function prefEv(k,p){", r"""let DBY=null, DBYJ=null, DSIDE=null, DCAT=null;
const derbyGet=()=>{ try{ return JSON.parse(localStorage.getItem('hk_derby'))||{}; }catch(_){ return {}; } };
function derbyFetch(fresh){ try{ if(!API) return Promise.resolve(null); }catch(_){ return Promise.resolve(null); }   /* ページの最初の描画では API がまだ決まっていない（あとで県対抗の表を読むときに描き直す） */ if(!DBY||fresh){ DBY=fetch(API+'/api/derby'+(fresh?'?t='+Date.now():'')).then(r=>r.ok?r.json():null).catch(()=>null); DBY.then(x=>{ if(x) DBYJ=x; }); } return DBY; }
const derbyOp=(R,q,c,day)=>{ const L=((R[q]||{})[c]||[]).slice(0,3); return L.length?L[hash('derby/'+day+'/'+c)%L.length]:null; };   /* 相手の県の代表は、その日・その種類で1つに決まる */
async function derbyDraw(){ const el=$('#pdby'); if(!el) return; let j=await derbyFetch(); if(j&&j.day!==jstDay()){ DSIDE=null; DCAT=null; j=await derbyFetch(true); }   /* 開いたまま日付が変わったら、その日の組み合わせを読み直す */ const el2=$('#pdby'); if(!el2||!j||!j.a) return;
  const R=await prefLoad(), me=prefGet().p, dn=derbyGet(), done=dn.day===j.day, nm=t=>t.replace(/\s*\(.*\)$/,'');
  if(!DSIDE&&[j.a,j.b].includes(me)) DSIDE=me;
  const sd=done?dn.side:DSIDE, off=x=>sd&&sd!==x?' off':'';   /* 今日の一戦と同じ部品（.tdvs・.tdbtn）。左が青、右が赤。ついた側でないほうを薄くする */
  const head=`<div class="pbh">今日の県ダービー</div><div class="tdvs"><div class="tA${off(j.a)}"><b>${esc(j.a)}</b><small>${j.wa}勝</small></div><span class="tvx">vs</span><div class="tB${off(j.b)}"><b>${esc(j.b)}</b><small>${j.wb}勝</small></div></div>${j.d?`<div class="tdq">引き分け ${j.d}</div>`:''}`;
  let body='';
  if(done) body=`<p class="fsub">今日は出陣済み：${esc(dn.side)}の${esc(dn.me)}が、${esc(dn.side===j.a?j.b:j.a)}の${esc(dn.op)}${dn.r==='w'?'に勝った':dn.r==='l'?'に敗れた':'と引き分け'}</p>${j.next?`<p class="fsub">明日は ${esc(j.next[0])} 対 ${esc(j.next[1])}</p>`:''}`;
  else if(!DSIDE) body=`<div class="tdq">どっちにつく？ 代表を選んで出陣しよう（1日1回）</div><div class="tdbtn"><button type="button" class="btn pa" data-side="${esc(j.a)}">${esc(j.a)}</button><button type="button" class="btn pb" data-side="${esc(j.b)}">${esc(j.b)}</button></div>`;
  else { const q=DSIDE===j.a?j.b:j.a, cats=PCATS.filter(c=>((R[DSIDE]||{})[c]||[]).length&&derbyOp(R,q,c,j.day)); if(!DCAT||!cats.includes(DCAT)) DCAT=cats[0];
    const op=DCAT?derbyOp(R,q,DCAT,j.day):null, mine=((R[DSIDE]||{})[DCAT]||[]).filter(t=>t!==op).slice(0,6);
    body=`<div class="dexfl">${cats.map(c=>`<button type="button" class="btn small${c===DCAT?' on':''}" data-cat="${esc(c)}" aria-pressed="${c===DCAT}">${esc(c)}</button>`).join('')}</div>
      <div class="pdop">相手：${esc(q)}の<b>${esc(nm(op||''))}</b></div>
      <select id="pdsel" aria-label="出陣する代表">${mine.map(t=>`<option value="${esc(t)}">${esc(nm(t))}</option>`).join('')}</select>
      <div class="trow"><button type="button" class="btn big" id="pdgo"${mine.length&&op?'':' disabled'}>出陣する</button></div>${[j.a,j.b].includes(me)?'':'<div class="tdrow"><button type="button" class="mlink" id="pdre">県を選び直す</button></div>'}`; }
  el2.innerHTML=`<div class="pbd pdby">${head}${body}</div>`;
  el2.querySelectorAll('[data-side]').forEach(b=>b.onclick=()=>{ DSIDE=b.dataset.side; derbyDraw(); }); if($('#pdre')) $('#pdre').onclick=()=>{ DSIDE=null; DCAT=null; derbyDraw(); };
  el2.querySelectorAll('[data-cat]').forEach(b=>b.onclick=()=>{ DCAT=b.dataset.cat; derbyDraw(); });
  const go=$('#pdgo'); if(go) go.onclick=async()=>{ go.disabled=true; const q=DSIDE===j.a?j.b:j.a, op=derbyOp(R,q,DCAT,j.day), t=$('#pdsel').value;
    const a=await loadTitle(t), b=await loadTitle(op); if(a<0||b<0||a===b){ go.disabled=false; return; }
    ORIG={k:'pref',p:DSIDE,q,c:DCAT,n:0,rev:null,f:[],derby:j.day}; startBattle([a,b]); }; }
function derbyDone(c){ try{ const O=c.orig, w=c.an.r.w, r=w===null?'d':w===c.ai?'w':'l'; if(derbyGet().day===O.derby) return; O.fresh=API&&!NOSTAT;
  try{ localStorage.setItem('hk_derby',JSON.stringify({day:O.derby,side:O.p,r,me:F[c.ai][0],op:F[c.bi][0]})); }catch(_){}
  if(API&&!NOSTAT) fetch(API+'/api/derby',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({day:O.derby,side:O.p,r}),keepalive:true}).catch(()=>{}); }catch(_){} }
function prefEv(k,p){""")
rep("if(current&&current.orig&&current.orig.k==='pref') setTimeout(prefRefresh,0);",
    "if(current&&current.orig&&current.orig.k==='pref'){ if(current.orig.derby) derbyDone(current); setTimeout(prefRefresh,0); }")
rep("const go=()=>{ PBD={t:Date.now(),", "const go=()=>{ derbyFetch(true); PBD={t:Date.now(),")
repall("current.orig&&current.orig.k==='pref'?prefBtns(w===null?null:w===ai)", "current.orig&&current.orig.k==='pref'?(current.orig.derby?'<button type=\"button\" class=\"btn big\" id=\"todby\">ダービーに戻る</button>':prefBtns(w===null?null:w===ai))")
rep("  if($('#todg')) $('#todg').onclick=", "  if($('#todby')) $('#todby').onclick=()=>{ const d=$('#pref'); if(d) d.scrollIntoView({block:'start'}); };\n  if($('#todg')) $('#todg').onclick=")
# ---- 176. 県ダービーの見直し（UIの決まりとの突き合わせ。2026-12-06）
#   ・読み込み直しても戻る道を残す：ダービーの試合はアドレスに &from=derby:日付:県:相手の県:種類 を付ける（特集の from=sp と同じ）。その日のうちなら、読み込み直しても「ダービーに戻る」が出て、結果も数える（1日1回はこの端末の記録で止める）
#   ・共有の文：見出しを【百科拳典 今日の県ダービー】にし、ダービーの合計（この試合を足したもの）と #県ダービー を入れる
#   ・ダービーの欄が遅れて出て下がずれないよう、場所を先に空けておく
repall("history.replaceState(null,'',battleURL()+(current.orig&&current.orig.k==='sp'?'&from=sp:'+encodeURIComponent(current.orig.id):''));",
       "history.replaceState(null,'',battleURL()+(current.orig&&current.orig.k==='sp'?'&from=sp:'+encodeURIComponent(current.orig.id):current.orig&&current.orig.derby?'&from=derby:'+[current.orig.derby,current.orig.p,current.orig.q,current.orig.c].map(encodeURIComponent).join(':'):''));")
rep("{ const f=q.get('from')||''; if(f.startsWith('sp:')) ORIG={k:'sp',id:f.slice(3)}; }",
    "{ const f=q.get('from')||''; if(f.startsWith('sp:')) ORIG={k:'sp',id:f.slice(3)}; else if(f.startsWith('derby:')){ const [d,p,qq,c]=f.slice(6).split(':').map(x=>{ try{ return decodeURIComponent(x); }catch(_){ return ''; } }); if(d===jstDay()&&PREFS.includes(p)&&PREFS.includes(qq)&&PCATS.includes(c)){ ORIG={k:'pref',p,q:qq,c,n:0,rev:null,f:[],derby:d}; derbyFetch(); } } }")
rep("    share+=`\\nあなたの県も応援しよう #${PRF.p}を応援`; }",
    "    if(PRF.derby) share=`【百科拳典 今日の県ダービー】${PRF.p}の${me}${w===null?`と${PRF.q}の${op}は引き分け。`:w===ai?`が、${PRF.q}の${op}に勝った！`:`は、${PRF.q}の${op}に敗れた…`}`;\n    share+=PRF.derby?`\\n#県ダービー #${PRF.p}を応援`:`\\nあなたの県も応援しよう #${PRF.p}を応援`; }")
rep("const PRT=PRF?prefTail(PRF,w===null?null:w===ai):'';", "const PRT=PRF?(PRF.derby?derbyTail(PRF,w===null?null:w===ai):prefTail(PRF,w===null?null:w===ai)):'';")
rep("const hd=PRF?'【百科拳典 '+PRF.p+'を応援】'", "const hd=PRF?(PRF.derby?'【百科拳典 今日の県ダービー】':'【百科拳典 '+PRF.p+'を応援】')")
rep("body=PRF?PRT+'\\n#'+PRF.p+'を応援'", "body=PRF?PRT+'\\n'+(PRF.derby?'#県ダービー ':'')+'#'+PRF.p+'を応援'")
rep("function derbyDone(c){", """function derbyTail(O,won){ let t=won===null?`${O.p}は引き分け。`:won?`${O.p}の勝ち！`:`${O.p}、惜しくも敗れた。`; const j=DBYJ;   /* ダービーの合計に、この試合を足して出す（読んだのは試合の前なので） */
  if(j&&j.day===O.derby&&[j.a,j.b].includes(O.p)){ let wa=j.wa, wb=j.wb; if(O.fresh&&won!==null){ if((won===true)===(O.p===j.a)) wa++; else wb++; }   /* fresh：この試合で数えた（読み込み直しの再生では足さない） */ t+=`ダービーは ${j.a} ${wa}－${wb} ${j.b}`; } return t; }
function derbyDone(c){""")
repall("</style>", "#pdby:empty{min-height:150px}\n</style>")
# ---- 177. 泥仕合の「決着の一撃」を、相手の体力を0にした手にする（2026-12-06）
#   これまでは最後に出た技を決着の一撃として出していた。同じ手番の後攻は、体力が0になっていても技を出すので（エンジンの決まり。直すのは年明け）、
#   負けた側の最後の技が決め手のように見え、本当の決め手は「技の応酬が◯手続いた」に隠れていた（湯原温泉 対 浜名湖競艇場）
#   実況に使う記録を、どちらかの体力が0になった手までにする。勝ち負けと試合の中身は変えない
rep("if(type==='doro'){ const moves=[], normal=[]; r.log.forEach(x=>{",
    "if(type==='doro'){ const moves=[], normal=[], ko=r.log.findIndex(x=>x.side>=0&&x.hp&&Math.min(x.hp[0],x.hp[1])<=0), RL=ko>=0?r.log.slice(0,ko+1):r.log; RL.forEach(x=>{")
rep("const last=r.log[r.log.length-1]; const o={A,B,n:normal.length};", "const last=RL[RL.length-1]; const o={A,B,n:normal.length};")
# ---- 178. 特集の観戦で、記録と今の計算が食い違ったら注記する（2026-12-06）
#   特集の結果（data/sp.json の w・lab）は記録として確定。観戦は今の計算で戦い直すので、計算や配布データを見直すと結果が変わることがある
#   王座戦の再生と同じく、食い違ったら記録上の勝者と日付を注記し、決め手は出さない（docs/balance.md「過去の試合の扱い」）
#   「引き分け、閲覧数で勝ち上がり」「相打ち」は、試合としては引き分けとして比べる。発表前（日付が今日より先）の試合は比べない（ネタばれを防ぐ）
rep("const spMD=d=>d.replace(/-0?/g,'/');", """const spMD=d=>d.replace(/-0?/g,'/');
function spRec(x,ta,tb){ const m=x&&(x.m||[]).find(y=>(y.a===ta&&y.b===tb)||(y.a===tb&&y.b===ta)); if(!m||!('w' in m)||m.d>jstDay()) return null;
  const draw=m.w===null||/引き分け|相打ち/.test(m.lab||''); return {w:draw?null:(m.w==='a'?m.a:m.b), nm:draw?'':spNm(m,m.w), d:m.d}; }""")
rep("ORIG={k:'sp',id:x.id}; startBattle([a,c]);", "ORIG={k:'sp',id:x.id,rec:spRec(x,F[a][1],F[c][1])}; startBattle([a,c]);")
rep("if(f.startsWith('sp:')) ORIG={k:'sp',id:f.slice(3)};", "if(f.startsWith('sp:')){ const id=f.slice(3); let rec=null; try{ rec=spRec(((await spLoad()).list||[]).find(y=>y.id===id),F[sel[0]][1],F[sel[1]][1]); }catch(_){} ORIG={k:'sp',id,rec}; }")
rep("const recMis=!!(M&&M.replay&&(()=>{", "const spR=current&&current.orig&&current.orig.k==='sp'&&current.orig.rec, spMis=!!(spR&&spR.w!==(w===null?null:F[w][1]));\n  const recMis=spMis||!!(M&&M.replay&&(()=>{")
rep("""決め手は出していません。</div>`; })()}""", """決め手は出していません。</div>`; })()}${spMis?`<div class="sub">※特集の記録では「${spR.w?spR.nm+'の勝ち':'引き分け'}」（${spMD(spR.d)}）。その後の計算やデータの見直しで、いまは結果が変わっています。決め手は出していません。</div>`:''}""")
# ---- 179. 百科ダンジョンの共有文を、𝕏 の長さの上限に収める（2026-12-07）
#   通った記事の名前を全部「→」でつなぐ行があり、新しいダンジョン（最大10リンク）では 𝕏 の上限（重み280。日本語は1文字2）を超えていた
#   上限を超えるときは、道のりの行を「最初 → … → 最後」に向けて真ん中から縮め、それでも入らなければ外す。URL は 𝕏 では23として数える
rep("function dgShare(day,path,end){", """function xWeight(s){ let n=0; for(const ch of s.replace(/https?:\\/\\/\\S+/g,'x'.repeat(23))){ const c=ch.codePointAt(0); n+=(c<=4351||(c>=8192&&c<=8205)||(c>=8208&&c<=8223)||(c>=8242&&c<=8247))?1:2; } return n; }
function xFit(s,max=280){ if(xWeight(s)<=max) return s; const L=s.split('\\n'), k=L.findIndex(x=>x.includes(' → ')); if(k<0) return s;
  let t=L[k].split(' → '); const head=t[0], tail=t[t.length-1]; let mid=t.slice(1,-1);
  while(mid.length){ mid.splice(Math.floor(mid.length/2),1); L[k]=[head,...mid.slice(0,Math.ceil(mid.length/2)),'…',...mid.slice(Math.ceil(mid.length/2)),tail].join(' → '); if(xWeight(L.join('\\n'))<=max) return L.join('\\n'); }
  L[k]=head+' → … → '+tail; if(xWeight(L.join('\\n'))<=max) return L.join('\\n'); L.splice(k,1); return L.join('\\n'); }
function dgShare(...a){ return xFit(dgShare0(...a)); }
function dgShare0(day,path,end){""")
rep("function dg2Share(o){", "function dg2Share(o){ return xFit(dg2Share0(o)); }\nfunction dg2Share0(o){")
# ---- 180. 百科ダンジョンの共有文の日付を「12/7」の形にする（2026-12-07。日の頭の0が残って「12/07」になっていた）
repall("slice(5).replace('-','/').replace(/^0/,'')", "slice(5).replace(/^0?(\\d+)-0?(\\d+)$/,'$1/$2')")
# ---- 181. 同時に動く手番で決着したとき、倒した側の技を最後に並べる（2026-12-09）
#   2人の行動がちょうど同時のとき、記録は「倒した側の技（相手の体力0）→ 倒れた側の技」の順に並び、負けた側が倒れたあとに攻撃しているように見えた（野々村友紀子 対 バタシー）
#   同時なので順番を入れ替えても事実は変わらない。倒れた側の技を先、決め手を後に並べ、体力の数字をその順に付け直す。勝ち負け・残り体力は変えない
#   決着の解説「最後は【…】」も、勝った側の最後の技を拾う（これまでは最後に当たった技で、負けた側の技を勝者の技として語ることがあった）
rep("function analyze0(ai,bi,lite){", """function koLast(r){ const L=r.log;
  for(let i=0;i+1<L.length;i++){ const e=L[i], f=L[i+1]; if(!(e.side>=0&&f.side>=0&&e.side!==f.side&&e.t===f.t&&e.hp&&f.hp&&e.hp[f.side]<=0&&e.hp[e.side]>0)) continue;
    let k=i-1; while(k>=0&&!L[k].hp) k--; const pre=k>=0?L[k].hp:r.max;
    const h1=pre.map((v,s)=>Math.max(0,v+(f.hp[s]-e.hp[s])));
    L[i]={...f,hp:h1}; L[i+1]={...e,hp:f.hp.slice()}; break; }
  return r; }
function analyze0(ai,bi,lite){""")
rep("const r=simC(ai,bi); const base=lite?", "const r=koLast(simC(ai,bi)); const base=lite?")
rep("""L=r.w===null?'':F[r.w===ai?bi:ai][0];
    const lastHit=[...r.log].reverse().find(x=>x.side>=0&&x.d>0);""", """L=r.w===null?'':F[r.w===ai?bi:ai][0];
    const lastHit=[...r.log].reverse().find(x=>x.side>=0&&x.d>0&&(r.w===null||x.side===(r.w===ai?0:1)));""")
# ---- 182. 特集の不戦勝の行（m.bye）では「観戦」「結果を見る」を出さず、結果をそのまま見せる（2026-12-13）
#   M-1 の「最後の1枠」（12/14）は、しんみの記事のデータがそろわず（Wikidata の項目がない）、ジョックロックの不戦勝にした。しんみは選手として読み込めないので、観戦を押しても開けない
rep("const row=m=>{ const hide=m.d===t,", "const row=m=>{ const hide=m.d===t&&!m.bye,")
rep("""+'</div><div class="trow"><a class="btn small spgo" href="?a='+encodeURIComponent(m.a)+'&b='+encodeURIComponent(m.b)+'">観戦</a>'+(hide?'<button type="button" class="btn small spshow">結果を見る</button>':'')+'</div></li>'; };""",
    """+'</div>'+(m.bye?'':'<div class="trow"><a class="btn small spgo" href="?a='+encodeURIComponent(m.a)+'&b='+encodeURIComponent(m.b)+'">観戦</a>'+(hide?'<button type="button" class="btn small spshow">結果を見る</button>':'')+'</div>')+'</li>'; };""")
# ---- 183. 入場の演出（VS）の連打への備え（2026-12-14）
#   1. 演出の途中で次の対戦が始まると、前の対戦の「演出が終わるのを待つタイマー」が止まらず、実況が2本同時に進んでいた → 対戦を始めるときに前の演出とタイマーも止める
#   2. 演出を1回のタップで消したあと、続くタップが下のページ（見つける・コレクションなど）に当たり、ページが動いていた → 消したあと0.8秒は透明の覆いを残してタップを受け止める
#   3. iPhone の Safari で、アニメの途中の演出を取り除くと古い絵が半分残ることがあった → アニメを止め、中身を空にして透明にしてから取り除く
rep("function startBattle(pair){\n  clearInterval(timer);", """/* 入場の演出を消す。アニメを止めて中身を空にし、0.8秒は透明の覆いとして残して連打を受け止めてから取り除く */
function introGone(){ document.querySelectorAll('.intro').forEach(o=>{ if(o.dataset.gone) return; o.dataset.gone='1'; [o,...o.querySelectorAll('*')].forEach(x=>{ x.style.animation='none'; }); o.innerHTML=''; o.style.opacity='0'; o.style.background='transparent'; setTimeout(()=>o.remove(),800); }); }
function startBattle(pair){
  clearInterval(timer); if(window.__introT){ clearTimeout(window.__introT); window.__introT=null; } document.querySelectorAll('.intro').forEach(o=>o.remove());""")
rep("let introT=null; const begin=()=>{ introT=null; document.querySelectorAll('.intro').forEach(o=>o.remove()); step();",
    "let introT=null; const begin=()=>{ introT=null; window.__introT=null; introGone(); step();")
rep("document.body.append(o); introT=setTimeout(begin,1900); }", "document.body.append(o); introT=setTimeout(begin,1900); window.__introT=introT; }")
rep("if(introT){ clearTimeout(introT); introT=null; document.querySelectorAll('.intro').forEach(o=>o.remove()); }", "if(introT){ clearTimeout(introT); introT=null; window.__introT=null; introGone(); }")
# ---- 184. 今日の一戦の共有を Wordle 型にする（2026-12-14）
#   ここ7日の当たり外れを絵文字の列（🟩🟥⬜⬛）にし、今月の戦績と連続的中を添える。勝った記事は書かない（ネタばれにしない）
#   試合の結果の画面にも「予想を共有」を出す（これまでは上の「今日の一戦」の欄の小さなボタンだけだった）
rep('.tdnote{margin:0 0 10px;padding:8px 12px;', '.tdnsh{margin:-4px 0 12px;text-align:center}\n.tdnote{margin:0 0 10px;padding:8px 12px;')
rep("  if($('#tdsh')){ const st=tdStreak(o); const t=fitPost(`【百科拳典 今日の一戦 ${mdJ(day)}】${nm(a)} vs ${nm(b)}`+(me.p!==null&&me.p!==undefined?`\\n予想は${me.hit?'当たり！'+(st>1?`（${tdTitle(st)?tdTitle(st)+'・':''}${st}日連続）`:''):'外れ…'}`:'')+'\\nあなたはどっちが勝つと思う？')+'\\n'+DISC;\n    $('#tdsh').href='https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(location.origin+'/?today=1'+(TD&&TD.day?'&d='+TD.day:'')); } }\n", "  if($('#tdsh')) $('#tdsh').href=tdShareURL(day,a,b,me,o); }\n")
rep("(res.querySelector('.result')||res).prepend(n); } }", '(res.querySelector(\'.result\')||res).prepend(n); const sh=document.createElement(\'p\'); sh.className=\'tdnsh\'; sh.innerHTML=\'<a class="btn small" target="_blank" rel="noopener" href="\'+tdShareURL(TD.day,TD.a,TD.b,me,o)+\'">予想を共有</a>\'; n.after(sh); } }')
rep('function todayDone(cur){', "/* 今日の一戦の共有（Wordle型）：ここ7日の当たり外れを絵文字の列にし、勝った記事は書かない（ネタばれにしない）。\n   🟩当たり 🟥外れ ⬜予想なしで観戦 ⬛来なかった日（初めて来た日より前は並べない）。記事名は最後に置き、長いときは記事名から切る */\nfunction tdGrid(o){ const first=Object.keys(o).filter(k=>o[k]&&o[k].done).sort()[0]; if(!first) return ''; let s='';\n  for(let k=6;k>=0;k--){ const d=jstDay(k); if(d<first) continue; const x=o[d]; s+=x&&x.done?(x.p===null||x.p===undefined?'⬜':x.hit?'🟩':'🟥'):(k===0?'':'⬛'); } return s; }\nfunction tdShareURL(day,a,b,me,o){ const st=tdStreak(o), md=(+day.slice(5,7))+'/'+(+day.slice(8,10));\n  const mon=day.slice(0,7); let W=0,L=0; for(const [k,x] of Object.entries(o)) if(k.slice(0,7)===mon&&x&&x.done&&x.p!==null&&x.p!==undefined) (x.hit?W++:L++);\n  const pr=me.p===null||me.p===undefined?'予想なしで観戦':'予想 '+(me.hit?'当たり🎯'+(st>1?'（'+st+'日連続）':''):'外れ');\n  const t=fitPost(`百科拳典 今日の一戦 ${md}\\n${tdGrid(o)}\\n${pr}・${+day.slice(5,7)}月 ${W}勝${L}敗\\n${F[a][0]} vs ${F[b][0]}`)+'\\n'+DISC;\n  return 'https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(location.origin+'/?today=1&d='+day); }\nfunction todayDone(cur){")
# ---- 185. 検索から来た人向けに、対戦ページの本文へ試合のはじまりを書き込む（2026-12-14）
#   サーバー（worker/src/index.js の preFor）が #ring に実況の最初の数行を書き込んで返す。再生が始まればそのまま置き換わる
#   再生できなかったとき（記事がない・王座戦の記録が読めない）は、書き込まれた数行を消す
rep('.tdnsh{margin:-4px 0 12px;text-align:center}', '.prelog{margin:0;padding-left:1.4em;display:flex;flex-direction:column;gap:8px;line-height:1.7}\n.tdnsh{margin:-4px 0 12px;text-align:center}')
rep('  if(await openShared()) return;\n  const [x,y]', "  const shared=await openShared(); { const r=$('#ring'); if(r&&r.dataset.pre&&!current){ r.hidden=true; r.innerHTML=''; } } if(shared) return;   // サーバーが書き込んだ試合のはじまりは、再生できなかったときは消す\n  const [x,y]")
# ---- 186. 今日の一戦の共有に「名場面」の一文を足す（2026-12-14）
#   決着の手番より前の技のうち、いちばん効いた一手の実況を「【技】説明」の形で添える（決め手は勝者が分かるので使わない）
#   文字数が足りないときは句読点で切り、それでも短すぎるときは付けない。結果の画面で一度選んだら、その日の記録に残す（上の欄の共有にも使う）
rep(r"""  const t=fitPost(`百科拳典 今日の一戦 ${md}\n${tdGrid(o)}\n${pr}・${+day.slice(5,7)}月 ${W}勝${L}敗\n${F[a][0]} vs ${F[b][0]}`)+'\n'+DISC;""", r"""  const t=tdWithQuote(`百科拳典 今日の一戦 ${md}\n${tdGrid(o)}\n${pr}・${+day.slice(5,7)}月 ${W}勝${L}敗\n${F[a][0]} vs ${F[b][0]}`,me.q)+'\n'+DISC;""")
rep(r"""function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return; const o=tdLoad(), me=o[TD.day]||{p:null}; const w=cur.an.r.w;""", r"""/* 名場面：決着の手番より前で、いちばん効いた一手の実況（「（…）」の前置きと、構えで軽減した後書きは省く） */
function tdQuote(r){ const c=[]; for(const l of (r&&r.log)||[]){ if(!l||!l.s||!l.mv||l.kai||l.side<0||l.t>=r.tick) continue;
    const s=l.s.replace(/^（[^）]*）/,'').replace(/\s*[^\s。！]*の構えで\d+軽減。?\s*$/,'').replace(/^[^【]{1,40}?の【(.+?)】！\s*/,'【$1】').trim(); if(s&&!c.some(x=>x[1]===s)) c.push([l.d||0,s]); }
  return c.sort((x,y)=>y[0]-x[0]).slice(0,5).map(x=>x[1]); }
/* 候補（効いた順）のうち、まるごと入る一文を選ぶ。入らなければ一番の候補を句読点で切る。それも短すぎれば付けない */
function tdWithQuote(base,q){ const room=280-24-xlen(DISC)-1; const L=Array.isArray(q)?q:(q?[q]:[]); if(!L.length||xlen(base)>=room) return fitPost(base); const left=room-xlen(base)-xlen('\n「」'); if(left<24) return base;
  let s=L.find(x=>xlen(x)<=left);
  if(!s){ let o=''; for(const c of L[0]){ if(xlen(o+c)>left-2) break; o+=c; } const k=Math.max(o.lastIndexOf('、'),o.lastIndexOf('！'),o.lastIndexOf('。')); if(k<10) return base; s=o.slice(0,k)+'…'; }
  return base+'\n「'+s+'」'; }
function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return; const o=tdLoad(), me=o[TD.day]||{p:null}; const w=cur.an.r.w;
  if(!Array.isArray(me.q)){ const q=tdQuote(cur.an.r); if(q.length){ me.q=q; o[TD.day]=me; tdSave(o); } }""")
# ---- 187. トップの並びと、少ない数字の出し方（2026-12-14）
#   自由対戦を今日の一戦のすぐ下へ（県を応援はその下）。目次の順も合わせる
#   人がまだ少ないうちは、少なさが見える数字を出さない：県対抗の順位表は今月の試合が合わせて100に届くまで、「みんなで N試合」は1万に届くまで出さない
rep('\n\n\n\n  <section id="pref" class="card" style="padding:16px;display:flex;flex-direction:column;gap:12px"></section>', '\n\n\n')
rep('  <section id="ring" class="ring" hidden></section>\n  <nav class="toc"', '  <section id="ring" class="ring" hidden></section>\n\n  <section id="pref" class="card" style="padding:16px;display:flex;flex-direction:column;gap:12px"></section>\n  <nav class="toc"')
rep("""    <li><a href="#pref" onclick="event.preventDefault();document.getElementById('pref').scrollIntoView()">都道府県を応援</a><small>ゆかりのある県の記事で戦う</small></li>\n    <li><a href="#setup" onclick="event.preventDefault();document.getElementById('setup').scrollIntoView()">自由対戦</a><small>好きな2記事を戦わせる</small></li>\n""", """    <li><a href="#setup" onclick="event.preventDefault();document.getElementById('setup').scrollIntoView()">自由対戦</a><small>好きな2記事を戦わせる</small></li>\n    <li><a href="#pref" onclick="event.preventDefault();document.getElementById('pref').scrollIntoView()">都道府県を応援</a><small>ゆかりのある県の記事で戦う</small></li>\n""")
rep("""    el.innerHTML=`<div class="pbd"><div class="pbh">${mon?mon+'月の':'今月の'}県対抗""", """    if(j.rows.reduce((n,x)=>n+(x.w||0)+(x.l||0),0)<100){ el.innerHTML=''; return; }   /* 試合が少ないうちは順位表を出さない */\n    el.innerHTML=`<div class="pbd"><div class="pbh">${mon?mon+'月の':'今月の'}県対抗""")
rep("function renderRec(){ const A=(typeof ALL!=='undefined'&&ALL)?", "function renderRec(){ const A=(typeof ALL!=='undefined'&&ALL&&ALL.plays+ALL.throne>=10000)?")
# ---- 190. PLiCy に載せた版から来た人を「PLiCy」として数える（2026-12-14）
#   載せた版（window.HK_ORIGIN あり）で遊んだ分と、plicy.net から来た分を、来た元の種類 plicy にする
rep(r"""sessionStorage.setItem('hk-src',!h?'direct':""", r"""sessionStorage.setItem('hk-src',window.HK_ORIGIN||/(^|\.)plicy\.net$/.test(h)?'plicy':!h?'direct':""")
rep(r"""if(h&&h!==location.hostname) ref=h.toLowerCase(); }catch(_){}""", r"""if(h&&h!==location.hostname) ref=h.toLowerCase(); }catch(_){} if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase();""")
# ---- 191. わいわいタウン（waiwai.town）から来た人を「わいわいタウン」として数える（2026-12-15）
#   わいわいタウンは本家のページをそのまま枠で埋め込むので、来た元（document.referrer）が waiwai.town になる
rep(r"""?'plicy':!h?'direct':""", r"""?'plicy':/(^|\.)waiwai\.town$/.test(h)?'waiwai':!h?'direct':""")
# ---- 192. 新しいタブを開けない枠の中（わいわいタウン・PLiCy など）で、記事のリンクと𝕏への共有を生かす（2026-12-15）
#   枠の sandbox に allow-popups がないと、target="_blank" のリンクを押しても何も起きない
#   置き場所は game.js の最後（先頭はサーバーの engine.mjs にも書き出されるので触らない）
#   枠の中のときだけ、押したら自分で新しいタブを開いてみて、開けなかったら投稿文（𝕏の作成リンクなら本文とURL）やリンクをコピーして知らせる
rep(r"""renderPick(0); renderPick(1); updateFight(); loadThrone(); })();""", r"""renderPick(0); renderPick(1); updateFight(); loadThrone(); })();
/* 新しいタブを開けない枠の中（わいわいタウン・PLiCy など）：開けなかったときだけ、投稿文やリンクをコピーして知らせる */
(()=>{ if(window.top===window) return;
  const say=t=>{ let d=document.getElementById('popnote'); if(!d){ d=document.createElement('div'); d.id='popnote'; d.setAttribute('role','status');
      d.style.cssText='position:fixed;left:50%;bottom:16px;transform:translateX(-50%);width:max-content;max-width:min(92vw,420px);background:#fff;color:#1b2130;border:2px solid #1b2130;padding:10px 14px;border-radius:8px;font-size:13px;line-height:1.5;z-index:9999;box-shadow:4px 4px 0 #1b2130'; document.body.appendChild(d); }
    d.textContent=t; d.hidden=false; clearTimeout(d._t); d._t=setTimeout(()=>{ d.hidden=true; },5000); };
  const fallback=t=>{ try{ const a=document.createElement('textarea'); a.value=t; a.setAttribute('readonly',''); a.style.cssText='position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.select(); const ok=document.execCommand('copy'); a.remove(); return ok; }catch(_){ return false; } };
  const copy=t=>{ try{ if(navigator.clipboard&&navigator.clipboard.writeText) return navigator.clipboard.writeText(t).then(()=>true,()=>fallback(t)); }catch(_){} return Promise.resolve(fallback(t)); };
  document.addEventListener('click',e=>{ const a=e.target&&e.target.closest&&e.target.closest('a[target="_blank"]'); if(!a||!a.href||e.defaultPrevented) return;
    let w=null; try{ w=window.open(a.href,'_blank'); }catch(_){}
    e.preventDefault(); if(w){ try{ w.opener=null; }catch(_){} return; }
    let text=a.href, post=false; try{ const u=new URL(a.href); if(/(^|\.)(x|twitter)\.com$/.test(u.hostname)&&/intent/.test(u.pathname)){ text=[u.searchParams.get('text'),u.searchParams.get('url')].filter(Boolean).join('\n'); post=true; } }catch(_){}
    copy(text).then(ok=>say(!ok?'この画面の中では新しいタブを開けません。hyakkakenten.com で遊ぶと開けます。'
      :post?'この画面の中では𝕏を開けないため、投稿文をコピーしました。𝕏に貼り付けて投稿できます。':'この画面の中では新しいタブを開けないため、リンクをコピーしました。ブラウザに貼り付けて開けます。')); },true);
})();""")
# ---- 193. 実況の速さを選べるように。実況が最後まで流れたら「結果を見る」を押して結果を開く（2026-12-16）
#   無料ゲームnet から「実況が速くて追いにくく、最後の結果だけが目立つ」と指摘された
#   速さは「ゆっくり（1.8秒）・ふつう（1秒）・はやい（0.5秒）」を押すたびに切り替え、ブラウザに覚える（動きを減らす設定の人は今までどおり速い）
#   結果の欄は今までどおり作る（記録・今日の一戦の当たり外れなどはそのまま）。自動で流れ切ったときだけ、欄を隠して「結果を見る」を置く。「結果に移動」は今までどおりすぐ出す
rep(r"""window.__fnStep=step; window.__fnIv=reduce?350:1000;""", r"""window.__fnStep=step; window.__fnIv=reduce?350:spdIv();""")
rep(r"""<div style="display:flex;gap:6px"><button type="button" class="btn small" id="skip">結果に移動</button></div>""", r"""<div style="display:flex;gap:6px"><button type="button" class="btn small" id="spd" aria-label="実況の速さを切り替える">速さ：${SPD_LB[spdGet()]}</button><button type="button" class="btn small" id="skip">結果に移動</button></div>""")
rep(r"""$('#skip').onclick=()=>{""", r"""$('#spd').onclick=()=>{ const n=(spdGet()+1)%3; try{ localStorage.setItem('hk-speed',String(n)); }catch(_){} $('#spd').textContent='速さ：'+SPD_LB[n];
    window.__fnIv=reduce?350:spdIv(); if(timer&&current&&!current.shown&&k<items.length){ clearInterval(timer); timer=setInterval(step,window.__fnIv); } };
  $('#skip').onclick=()=>{ { const p=document.querySelector('.reshold'); if(p){ p.remove(); const rs=$('#res'), fl=$('#fnl'); if(rs) rs.hidden=false; if(fl) fl.hidden=false; } }   /* 「結果を見る」が出ていれば、それも開く */""")
rep(r"""if(k>=items.length){ clearInterval(timer); stamp(); showResult(); if(follow) setTimeout(()=>{ const rs=$('#res'); if(rs) rs.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start'}); },700); return; }""", r"""if(k>=items.length){ clearInterval(timer); stamp(); showResult(); resHold(follow); return; }""")
rep(r"""function showResult(){""", r"""/* 実況の速さ（0 ゆっくり・1 ふつう・2 はやい） */
const SPD_LB=['ゆっくり','ふつう','はやい'], SPD_IV=[1800,1000,500];
function spdGet(){ try{ const v=+localStorage.getItem('hk-speed'); return v>=0&&v<=2&&localStorage.getItem('hk-speed')!==null?v:1; }catch(_){ return 1; } }
function spdIv(){ return SPD_IV[spdGet()]; }
/* 実況が最後まで流れたら、結果の欄を隠して「結果を見る」を置く（押すと開く） */
function resHold(follow){ const rs=$('#res'), fl=$('#fnl'); if(!rs||!rs.innerHTML.trim()) return; rs.hidden=true; if(fl) fl.hidden=true;   /* 脚注も結果と一緒に開く */
  const p=document.createElement('p'); p.className='reshold'; p.style.cssText='text-align:center;margin:18px 0';
  p.innerHTML='<button type="button" class="btn big" id="resgo">結果を見る</button>'; rs.before(p);
  p.querySelector('#resgo').onclick=()=>{ p.remove(); rs.hidden=false; if(fl) fl.hidden=false; rs.scrollIntoView({behavior:'smooth',block:'start'}); };
  if(follow) setTimeout(()=>p.scrollIntoView({behavior:'smooth',block:'center'}),400); }
function showResult(){""")
# ---- 194. 図鑑・特集などの窓（dialog.dexdlg）を開いている間、うしろのページが動かないようにする（2026-12-17）
#   iPhone で特集の窓をスクロールしていると、窓の端まで来た勢いがうしろのページに伝わり、そのあと指がうしろのページをつかんで窓が動かなくなることがあった
#   窓の中だけでスクロールを止める（overscroll-behavior: contain）、窓を開いている間はうしろのページのスクロールを止める（:has で、開いた窓があるとき）
rep(".dexdlg::backdrop{background:rgba(0,0,0,.55)}", ".dexdlg::backdrop{background:rgba(0,0,0,.55)}\n.dexdlg{overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch}\n.dexdlg .sptree{overscroll-behavior-x:contain}\nhtml:has(dialog.dexdlg[open]),html:has(dialog.dexdlg[open]) body{overflow:hidden}")
# ---- 195. 𝕏などの共有リンクから来た人が、その試合にすぐ着けるように（2026-12-19）
#   共有リンクで開くと、読み込み中は上に今日の一戦（別の試合）が出て、クリックした試合は自由対戦の下にあった。最初の試合だけ見出しのすぐ下に出す（サーバーも同じ印を付ける）
#   その回の最初の1試合はすぐ送る・pagehide でも送る（アプリの中のブラウザを閉じたときに数え漏れないように）。Android の𝕏アプリから来た人も𝕏として数える
rep(r"""const {r}=an; const ring=$('#ring'); ring.hidden=false;""", r"""const {r}=an; const ring=$('#ring'); ring.hidden=false; { const ld=LAND==='battle'&&LEAD1&&!current.mode&&!current.today; LEAD1=false; ring.classList.toggle('lead',ld); }   /* 共有リンクから来た最初の試合だけ、見出しのすぐ下に出す */""")
rep(r"""let SH1_DONE=false;""", r"""let SH1_DONE=false;
let LEAD1=true;   // 共有リンクから来た最初の試合を、画面の上（見出しのすぐ下）に出すのは1回だけ""")
rep(r"""if(r&&r.dataset.pre&&!current){ r.hidden=true; r.innerHTML=''; }""", r"""if(r&&r.dataset.pre&&!current){ r.hidden=true; r.innerHTML=''; r.classList.remove('lead'); }""")
rep(r"""function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; presAdd();""", r"""let FL1=false;   // その回の最初の1試合は、すぐ送る（𝕏などのアプリの中のブラウザは、閉じたときに送れないことがあるため）
function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return; if(!FL1){ FL1=true; setTimeout(()=>flushPlays(false),1500); } presAdd();""")
rep(r"""addEventListener('visibilitychange',()=>{ if(document.visibilityState==='hidden') flushPlays(true); });""", r"""addEventListener('visibilitychange',()=>{ if(document.visibilityState==='hidden') flushPlays(true); });
addEventListener('pagehide',()=>flushPlays(true));   // 画面を閉じたときも（送った分は差し引くので、二重には数えない）""")
rep(r"""/(^|\.)(t\.co|x\.com|twitter\.com)$/.test(h)?'x'""", r"""/(^|\.)(t\.co|x\.com|twitter\.com)$|^com\.twitter\.android$/.test(h)?'x'""")
rep(r""".ring{position:relative}""", r""".ring{position:relative}
.wrap>header{order:-2}.wrap>#ring.lead{order:-1}   /* 共有リンクから来た試合は、見出しのすぐ下に出す（読み込み中に出す試合のはじまりも） */""")
# ランダムに出さない記事の一覧（data/norand.json、約87KB）は、一度読んだら使い回す（トップ・今日の一戦・王座戦などで何度も読みに行かない）
repall("fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).catch(()=>[])", "norandGet()")
rep("let HOLDS=null; function holdsGet(){", "let NRP=null; function norandGet(){ return NRP||(NRP=fetch('data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).catch(()=>{ NRP=null; return []; })); }\nlet HOLDS=null; function holdsGet(){")
# ---- 197. 今週のダークホース・推し選手（2026-12-19 試作）
#   今週のダークホース：あまり読まれていない記事（年間の閲覧数1万回未満）が、10倍以上読まれている記事に勝つと「大物食い」。週ごとに、記事ごとのいちばん大きな格差（相手の閲覧数÷自分の閲覧数）で並べる（サーバーの /api/dh。勝敗と閲覧数はサーバーで確かめる）
#     見つけた人：その週にその記事で最初に大物食いを送った人の名前（王座戦と同じ名前 hk-name）。名前のほかは送らない
#   推し選手：記事を1つ看板にして、戦績・称号・名勝負をためる。この端末だけに保存（hk-oshi）。選手は強くならない。同じ相手との勝敗は1回だけ数える
#     推しの演出：推しにした瞬間の「専属契約」の場面、記事の事実から作る異名（固定）、入場・得点板の★推し、客席の声援1行、推しの勝ち負けの判定札と紙テープ、結果の推しの欄
rep(r"""<section id="ring" class="ring" hidden></section>""", r"""<section id="ring" class="ring" hidden></section>

  <section id="oshi" class="card" hidden aria-live="polite"></section>""")
rep(r"""  <details class="more"><summary><b>百科ダンジョン</b>""", r"""  <details class="more" id="dhx"><summary><b>今週のダークホース</b><small>あまり読まれていない記事の大物食い</small></summary>
  <section id="dh" class="card"><div class="fsub">読み込んでいます…</div></section>
  </details>
  <details class="more"><summary><b>百科ダンジョン</b>""")
rep(r"""<small>王者に挑んで王座を奪う</small></li>""", r"""<small>王者に挑んで王座を奪う</small></li>
    <li><a href="#dh" onclick="event.preventDefault();document.getElementById('dh').scrollIntoView()">今週のダークホース</a><small>あまり読まれていない記事の大物食い</small></li>""")
rep("\n</style>\n</head>", r"""
#oshi{padding:16px;display:flex;flex-direction:column;gap:10px}
.oshi-nm{font-family:var(--f-display);font-size:22px;line-height:1.3;overflow-wrap:anywhere}
.oshi-rec{font-size:14px}.oshi-rec b{font-size:20px;margin:0 2px}.oshi-rec small{display:block;font-size:12px;color:var(--muted)}
.oshi-tl{display:flex;flex-wrap:wrap;gap:6px}.oshi-tl span{font-size:12px;font-weight:700;padding:2px 8px;border-radius:3px;background:var(--hl);color:var(--hl-ink)}
.oshi-fh,.dh-fh{font-size:12px;color:var(--muted);margin-bottom:2px}
.oshi-b,.dh-row{display:flex;align-items:center;gap:10px;padding:8px 0;border-top:1px solid var(--line)}
.oshi-b>span,.dh-b{flex:1;min-width:0;overflow-wrap:anywhere;font-size:14px}
.oshi-b small{font-size:12px;color:var(--muted);margin-left:6px}
.oshi-msg:empty{display:none}
.oshi-goal{padding:10px 12px;border-radius:8px;border:2px solid var(--hl);background:rgba(255,214,0,.12)}
.og-h{font-size:12px;font-weight:700;color:var(--hl-ink);background:var(--hl);display:inline-block;padding:1px 8px;border-radius:3px}
.og-t{font-size:16px;font-weight:700;margin:6px 0 4px}.og-t small{display:block;font-size:12px;font-weight:400;color:var(--muted)}
.og-bar{position:relative;height:16px;border-radius:8px;background:var(--line);overflow:hidden}.og-bar i{position:absolute;left:0;top:0;bottom:0;background:var(--hl)}
.og-bar span{position:relative;display:block;text-align:center;font-size:11px;line-height:16px;font-weight:700}
.oshi-acts{display:flex;flex-direction:column;gap:8px}.oshi-acts>.btn.big{width:100%;box-sizing:border-box}.oshi-acts .go>.btn{flex:1 1 0}
.oshi-all>summary{cursor:pointer;font-size:13px;padding:4px 0}.oshi-all ul{list-style:none;margin:6px 0 0;padding:0;display:grid;gap:4px}
.oshi-all li{font-size:13px;opacity:.45}.oshi-all li.got{opacity:1}.oshi-all li b{margin-right:8px}.oshi-all li small{color:var(--muted)}
#dh{padding:16px;display:flex;flex-direction:column;gap:10px}
.dh-wk{font-size:12px;color:var(--muted)}
.dh-rk{font-family:var(--f-display);font-size:20px;min-width:1.4em;text-align:center}
.dh-b small{margin-left:6px;font-size:12px;color:var(--muted)}
.dh-b .dh-s{font-size:12px;color:var(--muted)}
.dh-g{font-size:13px;margin:2px 0}.dh-g b{font-family:var(--f-display);font-size:18px;color:var(--hl-ink);background:var(--hl);padding:0 6px;border-radius:3px;margin-right:2px}
.dh-prev{font-size:13px;display:flex;flex-direction:column;gap:2px}
.dh-name{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
.dh-name input{max-width:16em;box-sizing:border-box;padding:10px 12px;border:1px solid var(--line);border-radius:8px}   /* 百科ダンジョンの記事名の欄（#dgpin）と同じ見た目 */
.dh-hit a{color:inherit}
.oshiops{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}
.oshiops .oo{display:flex;flex-direction:column;align-items:flex-start;gap:6px;padding:8px 10px;border-radius:6px;border-left:4px solid var(--a);background:rgba(255,255,255,.06);min-width:0}
.oshiops .oo.B{border-left-color:var(--b)}
.oo-n{font-size:13px;font-weight:700;overflow-wrap:anywhere}
.oo-cur{font-size:12px;font-weight:700;padding:2px 8px;border-radius:3px;background:var(--hl);color:var(--hl-ink)}
.oshi-nn{font-size:13px;color:var(--muted);margin-bottom:-6px}
#oshi .sechead h2::before{content:'★ ';color:var(--hl-ink);background:var(--hl);padding:0 4px;border-radius:3px;margin-right:4px;font-size:16px}
.intro .innn{display:block;font-style:normal;font-size:14px;letter-spacing:.1em;margin-top:6px;opacity:.95}
.oshistar{font-style:normal;color:var(--hl);margin-right:3px;text-shadow:0 0 6px rgba(255,214,0,.7)}
.oshi-cheer{font-size:13px;padding:8px 12px;margin:6px 0;border-radius:6px;background:var(--hl);color:var(--hl-ink);font-weight:700}
.kostamp.oshi{background:var(--hl);color:var(--hl-ink);font-size:26px}
.oshi-res{margin:10px 0;padding:12px 14px;border-radius:8px;border:3px solid var(--hl);background:rgba(255,214,0,.08)}
.oshi-res.lose{border-color:#777}
.or-h{font-size:14px;font-weight:700;display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px}.or-h small{font-weight:400;opacity:.8}
.or-rib{font-size:12px;padding:1px 8px;border-radius:3px;background:var(--hl);color:var(--hl-ink)}
.or-m{font-family:var(--f-display);font-size:26px;line-height:1.3;margin:6px 0 2px}.or-m small{display:block;font-family:var(--f-body);font-size:13px;opacity:.85;margin-top:2px}
.oshi-res.lose .or-m{font-size:22px}
.or-rec{font-size:14px}.or-rec b{font-size:22px;margin:0 2px}
.or-nx{font-size:12px;margin-top:8px;opacity:.85}
.or-go{margin-top:10px}
.or-t{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}.or-t span{font-size:12px;font-weight:700;padding:2px 8px;border-radius:3px;background:var(--hl);color:var(--hl-ink)}
.oshi-cer{position:fixed;inset:0;z-index:70;display:flex;align-items:center;justify-content:center;background:rgba(5,8,26,.82);cursor:pointer;animation:ocIn .25s ease both}
.oc-in{text-align:center;color:#fff;padding:24px 20px;max-width:92vw;animation:ocPop .5s cubic-bezier(.2,1.6,.4,1) both}
.oc-in small{display:inline-block;font-size:14px;font-weight:700;letter-spacing:.2em;background:var(--hl);color:var(--hl-ink);padding:2px 12px;border-radius:3px}
.oc-in b{display:block;font-family:var(--f-display);font-size:34px;line-height:1.25;margin:14px 0 8px;overflow-wrap:anywhere}
.oc-in span{display:block;font-size:16px;letter-spacing:.08em}.oc-in em{display:block;font-style:normal;font-size:12px;opacity:.7;margin-top:14px}
@keyframes ocIn{from{opacity:0}to{opacity:1}}@keyframes ocPop{from{transform:scale(.6) rotate(-4deg);opacity:0}to{transform:none;opacity:1}}
.oshi-tape{position:fixed;inset:0;z-index:65;pointer-events:none;overflow:hidden}
.oshi-tape i{position:absolute;top:-30px;width:8px;height:44px;border-radius:2px;animation:tape 2.2s ease-in forwards}
@keyframes tape{to{transform:translateY(110vh) rotate(540deg)}}
@media (prefers-reduced-motion: reduce){.oc-in,.oshi-cer{animation:none}.oshi-tape{display:none}}
</style>
</head>""")
rep(r"""<span class="cn">青コーナー</span><b>${esc(F[ai][0])}</b>""", r"""<span class="cn">青コーナー${oshiIs(ai)?'　★推し':''}</span><b>${esc(F[ai][0])}</b>${oshiIs(ai)?`<em class="innn">「${esc(oshiNN(ai))}」</em>`:''}""")
rep(r"""<span class="cn">赤コーナー</span><b>${esc(F[bi][0])}</b>""", r"""<span class="cn">赤コーナー${oshiIs(bi)?'　★推し':''}</span><b>${esc(F[bi][0])}</b>${oshiIs(bi)?`<em class="innn">「${esc(oshiNN(bi))}」</em>`:''}""")
rep(r"""<span class="nm">${esc(F[ai][0])}</span>""", r"""<span class="nm">${oshiIs(ai)?'<i class="oshistar">★</i>':''}${esc(F[ai][0])}</span>""")
rep(r"""<span class="nm">${esc(F[bi][0])}</span>""", r"""<span class="nm">${oshiIs(bi)?'<i class="oshistar">★</i>':''}${esc(F[bi][0])}</span>""")
rep("""  <div class="plan"><div><b>${esc(F[ai][0])}</b>の技：""", """  ${oshiCheer(ai,bi,current.mode)}<div class="plan"><div><b>${esc(F[ai][0])}</b>の技：""")
rep("""s.className='kostamp'+(r.w===null?' draw':up?' up':''); s.textContent=r.w===null?'引き分け':up?'番狂わせ！':'決着！'; sb.append(s); };""",
    """s.className='kostamp'+(r.w===null?' draw':up?' up':''); s.textContent=r.w===null?'引き分け':up?'番狂わせ！':'決着！'; { const oi=[ai,bi].find(oshiIs); if(oi!==undefined&&!(current.mode&&current.mode.replay)&&r.w!==null){ s.classList.add('oshi'); s.textContent=r.w===oi?'推し、勝利！':'推し、散る…'; if(r.w===oi) oshiTape(); } } sb.append(s); };""")
rep("  const M=current.mode;\n", "  const M=current.mode; const DHO=dhOshiAfter(current,M);   /* 大物食い（今週のダークホースに送る）と推し選手の戦績 */\n")
rep(r"""<div class="reads"><span>記事を読む</span>${[ai,bi].map(""", r"""${dhLines(DHO)}${oshiOps(ai,bi,M)}<div class="reads"><span>記事を読む</span>${[ai,bi].map(""")
rep("\nrenderRec();\n(async()=>{ try{", r"""
/* ---------- 今週のダークホース・推し選手（2026-12-19 試作） ---------- */
const DH_RATIO=10, DH_MAXPV=10000;   // 相手が10倍以上読まれていて、自分は年間1万回未満のときの勝ちを「大物食い」として数える（サーバーも同じ値）
const pvOf=i=>{ const m=META[i]; return m&&m.pv>0?m.pv:0; };
const gkOf=(w,l)=>{ const a=pvOf(w), b=pvOf(l); return a>0&&b>0&&a<DH_MAXPV&&b>=a*DH_RATIO?b/a:0; };
const mdS=s=>+String(s).slice(5,7)+'/'+ +String(s).slice(8,10);
function dhSend(w,l){ if(!API) return Promise.resolve(null); let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  return fetch(API+'/api/dh',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({w:F[w][1],l:F[l][1],nm}),keepalive:true}).then(r=>r.ok?r.json():null).catch(()=>null); }
const OSHI_KEY='hk-oshi';
const oshiIs=i=>{ try{ return i!==null&&i!==undefined&&!!F[i]&&F[i][1]===oshiGet().cur; }catch(_){ return false; } };
// 異名：記事の事実（分類・職業・場所・閲覧数）から作る。記事ごとに1つに決まる
function oshiNick(i){ const P=POOL[i]||[], j=P.find(m=>m[1]==='本業'), c=P.find(m=>m[1]==='正体開示'), cut=t=>String(t||'').replace(/（.*?）|\(.*?\)/g,'').trim();
  const kind=cut((j||c||[])[2]); let pl=''; for(const m of P){ const x=String(m[3]||'').match(/^(所在地|生まれた場所|活動地)：(.+)$/); if(x){ pl=cut(x[2]); break; } }
  const pv=pvOf(i), L=[];
  if(pl&&kind) L.push(pl+'が生んだ'+kind,pl+'から来た'+kind); if(kind) L.push(kind+'界の暴れん坊',kind+'の皮をかぶった何か','自称・最強の'+kind);
  if(pl) L.push(pl+'の刺客',pl+'の最終兵器'); if(pv) L.push(pv<1e4?'年間'+jn(pv)+'回の伏兵':'年間'+jn(pv)+'回の人気者'); if(!L.length) L.push('百科事典の迷い子');
  return L[hash('oshi-nick/'+F[i][1])%L.length]; }
function oshiNN(i){ const o=oshiGet(), x=o.R[F[i][1]]; if(x&&x.nn) return x.nn; const nn=oshiNick(i); if(x){ x.nn=nn; oshiPut(o); } return nn; }
// 客席の声援（推しが出る試合に1行。組み合わせごとに1つに決まる）
function oshiCheer(ai,bi,M){ if(M&&M.replay) return ''; const i=[ai,bi].find(oshiIs); if(i===undefined) return ''; const n=F[i][0], nn=oshiNN(i);
  const L=['客席の一角で、手作りのうちわが揺れている。「'+n+'」と書いてある','最前列から「'+n+'ーっ！」と声が飛ぶ。声の主はあなたです','花道に紙テープが投げ込まれた。'+n+'の推しは、少なくとも一人いる','応援席に横断幕。「'+nn+'」',n+'の入場。客席の拍手は、ほぼあなた一人ぶん'];
  return '<div class="oshi-cheer">📣 '+esc(L[hash('cheer/'+F[ai][1]+'/'+F[bi][1])%L.length])+'</div>'; }
function oshiTape(){ try{ if(matchMedia('(prefers-reduced-motion: reduce)').matches) return; }catch(_){} const t=document.createElement('div'); t.className='oshi-tape'; const C=['#ffd600','#ff3b5c','#2a6bff','#18c26b','#ff8a00','#fff'];
  t.innerHTML=Array.from({length:18},(_,k)=>`<i style="left:${(k*53+7)%100}%;background:${C[k%C.length]};animation-delay:${(k%6)*0.12}s"></i>`).join(''); document.body.append(t); setTimeout(()=>t.remove(),3000); }
function oshiCeremony(x){ const o=document.createElement('div'); o.className='oshi-cer'; o.setAttribute('role','status');
  o.innerHTML=`<div class="oc-in"><small>専属契約、成立</small><b>${esc(x.d)}</b><span>異名「${esc(x.nn)}」</span><em>あなたの推しになりました</em></div>`;
  o.onclick=()=>o.remove(); document.body.append(o); setTimeout(()=>o.remove(),3200); }
function oshiGet(){ try{ const o=JSON.parse(localStorage.getItem(OSHI_KEY)||'null'); if(o&&typeof o==='object'&&o.R) return o; }catch(_){} return {cur:'',R:{}}; }
function oshiPut(o){ try{ localStorage.setItem(OSHI_KEY,JSON.stringify(o)); }catch(_){} }
const OSHI_T=[['w1','初勝利','はじめて勝った',x=>x.w>=1],['w10','二桁勝利','10勝した',x=>x.w>=10],['w30','歴戦の雄','30勝した',x=>x.w>=30],
  ['r3','三連勝','3連勝した',x=>(x.br||0)>=3],['r5','負け知らず','5連勝した',x=>(x.br||0)>=5],['ko','KOアーティスト','KO勝ちを5回した',x=>(x.ko||0)>=5],
  ['gk','大物食い','10倍以上読まれている記事に勝った',x=>(x.gk||0)>=1],['gk100','ジャイアントキリング','100倍以上読まれている記事に勝った',x=>(x.gm||0)>=100],
  ['up','下馬評破り','番狂わせで勝った',x=>(x.up||0)>=1],['l10','不屈','10敗しても看板を下ろさなかった',x=>x.l>=10],
  ['dh','ダークホース','今週のダークホースに載った',x=>!!x.dh],['ch','王者','王座戦で王座を取った',x=>!!x.ch]];
function oshiTitles(x){ const nw=[]; x.t=x.t||{}; for(const [id,nm,,f] of OSHI_T) if(!x.t[id]&&f(x)){ x.t[id]=jstDay(); nw.push(nm); } return nw; }
// 試合の結果を推しの戦績に足す。同じ相手との勝敗は1回だけ（何度戦わせても結果は同じなので、連打で戦績を稼げないように）
function oshiNote(c,res){ const o=oshiGet(), t=o.cur, x=t&&o.R[t]; if(!x||!c||!c.an||!c.an.r) return null;
  const me=[c.ai,c.bi].find(i=>F[i]&&F[i][1]===t); if(me===undefined) return null; const op=me===c.ai?c.bi:c.ai, ot=F[op][1], w=c.an.r.w;
  if(!x.nn) x.nn=oshiNick(me); const out={x,me,op,dup:!!x.o[ot],nw:[]}; if(out.dup){ oshiPut(o); return out; }
  const k=w===null?'d':w===me?'w':'l'; x.o[ot]=k; out.k=k;
  if(k==='w'){ x.w++; x.run=(x.run||0)+1; x.br=Math.max(x.br||0,x.run); if(c.an.r.kind==='KO') x.ko=(x.ko||0)+1; if(c.an.upset) x.up=(x.up||0)+1;
    const g=gkOf(me,op); if(g){ x.gk=(x.gk||0)+1; x.gm=Math.max(x.gm||0,g); }
    const s=pvOf(op)/Math.max(1,pvOf(me))*(c.an.upset?2:1);   /* 名勝負：相手が自分より何倍読まれているか（番狂わせは2倍に見る）の大きい勝ち、上位3つ */
    x.b=[...(x.b||[]),{o:ot,od:F[op][0],s,u:c.an.upset?1:0,day:jstDay()}].sort((a,b)=>b.s-a.s).slice(0,3); }
  else { x.run=0; if(k==='l') x.l++; else x.dr++; }
  if(res&&res.result==='win'&&res.challenger&&res.challenger.title===t) x.ch=1;
  out.nw=oshiTitles(x); oshiPut(o); return out; }
function oshiSet(i){ const o=oshiGet(), t=F[i][1], x=o.R[t]||{d:F[i][0],since:jstDay(),o:{},w:0,l:0,dr:0,t:{},b:[]}; if(!x.nn) x.nn=oshiNick(i); delete o.R[t]; o.R[t]=x; o.cur=t;
  const ks=Object.keys(o.R); for(const k of ks.slice(0,Math.max(0,ks.length-20))) delete o.R[k];   /* 前の推しの記録は、最近の20記事まで残す（戻せば続きから） */
  oshiPut(o); const c=current; if(c&&c.an&&(c.ai===i||c.bi===i)&&!(c.mode&&c.mode.replay)) oshiNote(c,c.mode&&c.mode.res); oshiDraw(); oshiCeremony(x); }
// 次の目標：まだ取っていない称号のうち、近いものから1つ（推しで何をすればいいかを、カードの上で分かるように）
const OSHI_G=[['w1','1勝する',x=>[x.w,1]],['gk','10倍以上読まれている記事に勝つ',x=>[x.gk||0,1]],['r3','3連勝する',x=>[x.run||0,3]],['w10','10勝する',x=>[x.w,10]],
  ['up','番狂わせで勝つ',x=>[x.up||0,1]],['dh','今週のダークホースに載る',null],['ko','KO勝ちを5回する',x=>[x.ko||0,5]],['r5','5連勝する',x=>[x.run||0,5]],
  ['gk100','100倍以上読まれている記事に勝つ',null],['ch','王座戦で王座を取る',null],['w30','30勝する',x=>[x.w,30]]];
function oshiNext(x){ for(const [id,txt,f] of OSHI_G){ if(x.t&&x.t[id]) continue; const T=OSHI_T.find(a=>a[0]===id); const pr=f?f(x):null; return {nm:T?T[1]:'',txt,pr}; } return null; }
function oshiDraw(){ const el=$('#oshi'); if(!el) return; const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(!x){ el.hidden=true; el.innerHTML=''; return; }
  const got=OSHI_T.filter(a=>x.t&&x.t[a[0]]), n=Object.keys(x.o).length, nx=oshiNext(x); el.hidden=false;
  el.innerHTML=`<div class="sechead"><h2>推し選手</h2><span>看板の記事に、戦績がたまっていく</span></div>
  ${x.nn?`<div class="oshi-nn">「${esc(x.nn)}」</div>`:''}<div class="oshi-nm">${esc(x.d)}</div>
  <div class="oshi-rec"><b>${x.w}</b>勝<b>${x.l}</b>敗${x.dr?`<b>${x.dr}</b>分`:''}<small>${n}記事と対戦・${esc(mdS(x.since))}から推し</small></div>
  ${nx?`<div class="oshi-goal"><div class="og-h">次の目標</div><div class="og-t">${esc(nx.txt)}<small>称号「${esc(nx.nm)}」</small></div>${nx.pr?`<div class="og-bar" aria-label="${nx.pr[0]}／${nx.pr[1]}"><i style="width:${Math.min(100,nx.pr[0]/nx.pr[1]*100).toFixed(0)}%"></i><span>${Math.min(nx.pr[0],nx.pr[1])}／${nx.pr[1]}</span></div>`:''}</div>`:''}
  <div class="oshi-acts"><button type="button" class="btn big" id="oshigo">大物に挑ませる</button>
  <div class="go"><button type="button" class="btn" id="oshipick">相手を選ぶ</button><button type="button" class="btn" id="oshith">王座に挑ませる</button></div></div>
  <div class="oshi-msg fsub" aria-live="polite"></div>
  ${x.b&&x.b.length?`<div><div class="oshi-fh">名勝負</div>${x.b.map((b,k)=>`<div class="oshi-b"><span>vs <b>${esc(b.od)}</b>${b.u?'<small>番狂わせ</small>':''}</span><button type="button" class="btn small" data-ob="${k}">観戦</button></div>`).join('')}</div>`:''}
  <details class="oshi-all"><summary>称号 ${got.length}／${OSHI_T.length}</summary><ul>${OSHI_T.map(a=>`<li class="${x.t&&x.t[a[0]]?'got':''}"><b>${esc(a[1])}</b><small>${esc(a[2])}</small></li>`).join('')}</ul></details>
  <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(o.cur)}" target="_blank" rel="noopener">${esc(x.d)} ↗</a></div>`;
  $('#oshigo').onclick=()=>oshiGo(false); $('#oshipick').onclick=()=>oshiGo(true); $('#oshith').onclick=()=>oshiThrone();
  el.querySelectorAll('[data-ob]').forEach(b=>b.onclick=async()=>{ const m=x.b[+b.dataset.ob]; if(m) pairGo(o.cur,m.o,el.querySelector('.oshi-msg')); }); }
// 王座に挑ませる：王座戦の欄を開き、挑戦する記事に推しを入れる（名前を入れて「挑戦する」は自分で押す）
function oshiThrone(){ const o=oshiGet(), note=$('#oshi .oshi-msg'); if(!o.cur) return; if(THRONE&&THRONE.champ&&THRONE.champ.title===o.cur){ if(note) note.textContent='推しは、いまの王者です'; return; } if(note) note.textContent=''; goThrone(o.cur); }
// 2つの記事を読み込んで、自由対戦の枠に入れて戦わせる（名勝負・ダークホースの観戦）
async function pairGo(a,b,note){ const say=t=>{ if(note) note.textContent=t; }; say('読み込んでいます…');
  let i=-1, j=-1; try{ [i,j]=await Promise.all([loadTitle(a),loadTitle(b)]); }catch(_){}
  if(i<0||j<0||BLOCK.has(i)||BLOCK.has(j)) return say('読み込めませんでした'); if(isChamp(i)||isChamp(j)) return say('いまの王者が出る試合なので、自由対戦では観られません');
  say(''); sel[0]=i; sel[1]=j; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); }
async function oshiGo(pick){ const o=oshiGet(), x=o.R[o.cur], note=$('#oshi .oshi-msg'), say=t=>{ if(note) note.textContent=t; }; if(!x) return;
  let me=-1; try{ me=await loadTitle(o.cur); }catch(_){} if(me<0||BLOCK.has(me)) return say('推しの記事を読み込めませんでした'); if(isChamp(me)) return say('いまの王者なので、自由対戦には出られません');
  if(pick){ say(''); sel[0]=me; sel[1]=null; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const e=$('#in1'); if(e) e.focus({preventScroll:true}); },450); return; }
  say('相手を探しています…'); let op=-1;   /* 相手：よく読まれている記事から、まだ戦っていないものを選ぶ（大物食いの機会） */
  for(let k=0;k<12&&op<0;k++){ const t=POPULAR[Math.floor(Math.random()*POPULAR.length)]; if(!t||t===o.cur||x.o[t]||NORAND.has(t)) continue; try{ const i=await loadTitle(t); if(i>=0&&i!==me&&!BLOCK.has(i)&&!isChamp(i)) op=i; }catch(_){} }
  if(op<0){ try{ op=await rnd([me]); }catch(_){} } if(op<0) return say('相手を読み込めませんでした');
  say(''); sel[0]=me; sel[1]=op; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); }
// 試合が終わったとき：大物食いならダークホースに送り、推しが出ていれば戦績に足す
function dhOshiAfter(c,M){ const D={}; if(!c||!c.an||!c.an.r||(M&&M.replay)) return D; const w=c.an.r.w;
  if(w!==null){ const l=w===c.ai?c.bi:c.ai, g=gkOf(w,l); if(g){ D.gk=g; D.w=w; D.l=l;
    dhSend(w,l).then(j=>{ const s=$('#dhst'); if(!s||current!==c||!j||!j.ok) return; s.innerHTML='<a href="#dh" class="dh-go">'+(j.rank?'今週のダークホース '+j.rank+'位':'今週のダークホースへ')+'</a>'; DHJ=null; }); } }
  try{ D.oshi=oshiNote(c,M&&M.res); }catch(_){} if(D.oshi) setTimeout(oshiDraw,0); return D; }
function dhLines(D){ let h=''; if(!D) return h;
  if(D.gk) h+=`<div class="sub dh-hit">🐎 大物食い！ 年間${jn(pvOf(D.w))}回読まれる${esc(F[D.w][0])}が、${jn(pvOf(D.l))}回の${esc(F[D.l][0])}を倒した <span id="dhst"></span></div>`;
  const X=D.oshi; if(X){ const x=X.x, k=X.dup?'':X.k, ML={w:['勝った！','推しが勝つと、なぜか自分が誇らしい','勝利。看板に恥じない戦いでした'],l:['敗れた。','それでも、看板は下ろさない','負けた。推しは、負けても推し'],d:['引き分け。','推しは、倒れていない']}[k];
    const msg=X.dup?'この相手との勝敗は記録ずみ':ML[0]+'<small>'+esc(ML[1+hash('or/'+F[X.op][1])%(ML.length-1)])+'</small>';
    h+=`<div class="oshi-res${k==='w'?' win':k==='l'?' lose':''}"><div class="or-h"><span class="or-rib">★推し</span>${esc(F[X.me][0])}${x.nn?`<small>「${esc(x.nn)}」</small>`:''}</div><div class="or-m">${msg}</div><div class="or-rec">通算 <b>${x.w}</b>勝<b>${x.l}</b>敗${x.dr?`<b>${x.dr}</b>分`:''}</div>${X.nw.length?`<div class="or-t">${X.nw.map(n=>`<span>🏆 ${esc(n)}</span>`).join('')}</div>`:''}${(()=>{ const nx=oshiNext(x); return nx?`<div class="or-nx">次の目標：${esc(nx.txt)}${nx.pr?`（${Math.min(nx.pr[0],nx.pr[1])}／${nx.pr[1]}）`:''}</div>`:''; })()}<div class="or-go"><button type="button" class="btn small oshi-back">推しのカードへ</button></div></div>`; }
  return h; }
// 推しにする：記事へのリンクと見分けられるよう、記事名は上に出し、その下に「★ 推しにする」のボタン（青・赤の2つ）
function oshiOps(ai,bi,M){ if(M&&M.replay) return ''; const cur=oshiGet().cur;
  const one=(i,c)=>`<div class="oo ${c}"><span class="oo-n">${esc(F[i][0])}</span>${F[i][1]===cur?'<span class="oo-cur">★ 推し</span>':BLOCK.has(i)?'':`<button type="button" class="btn small" data-oshi="${i}">★ 推しにする</button>`}</div>`;
  return `<div class="oshiops">${one(ai,'A')}${one(bi,'B')}</div>`; }
let DHJ=null;
async function dhDraw(fresh){ const el=$('#dh'); if(!el||!API) return; let j=null;
  try{ j=await fetch(API+'/api/dh'+(fresh||!DHJ?'?t='+Date.now():'')).then(r=>r.ok?r.json():null); }catch(_){}
  if(!j||!j.rows){ if(!el.dataset.ok) el.innerHTML='<div class="fsub">読み込めませんでした</div>'; return; } DHJ=j; el.dataset.ok=1;
  let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  const row=(r,k)=>`<div class="dh-row"><span class="dh-rk">${k+1}</span><div class="dh-b"><div><b>${esc(r.d)}</b><small>年間${jn(r.pv)}回</small></div><div class="dh-g"><b>${jn(Math.round(r.g))}倍</b>の相手、${esc(r.bd)}（年間${jn(r.bpv)}回）に勝った</div><div class="dh-s">倒した大物 ${r.n}　見つけた人：${esc(r.who)}</div></div><button type="button" class="btn small" data-dh="${k}">観戦</button></div>`;
  const P=j.prev&&j.prev.rows||[];
  el.innerHTML=`<div class="sechead"><h2>今週のダークホース</h2><span>あまり読まれていない記事の大物食い</span></div>
  <div class="dh-wk">${esc(mdS(j.week))}〜${esc(mdS(j.end))}　自分より何倍も読まれている相手に勝った、格差の大きい順</div>
  <div>${j.rows.length?j.rows.map(row).join(''):'<p class="fsub">今週はまだいません。あまり読まれていない記事で、よく読まれている記事に勝つと載ります。</p>'}</div>
  ${P.length?`<div class="dh-prev"><div class="dh-fh">先週のダークホース</div>${P.map((r,k)=>`<div>${k+1}位 <b>${esc(r.d)}</b>　${jn(Math.round(r.g))}倍の${esc(r.bd)}に勝った　見つけた人：${esc(r.who)}</div>`).join('')}</div>`:''}
  <div class="oshi-msg fsub" aria-live="polite"></div>
  <label class="dh-name">見つけた人として載る名前<input id="dhN" maxlength="16" placeholder="名無し" value="${esc(nm)}" autocomplete="off"></label>`;
  el.querySelectorAll('[data-dh]').forEach(b=>b.onclick=()=>{ const r=j.rows[+b.dataset.dh]; if(r) pairGo(r.t,r.bt,el.querySelector('.oshi-msg')); });
  $('#dhN').onchange=e=>{ const v=e.target.value.trim(); try{ if(v) localStorage.setItem('hk-name',v); else localStorage.removeItem('hk-name'); }catch(_){} };
  const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(x&&!x.dh&&j.rows.some(r=>r.t===o.cur)){ x.dh=1; oshiTitles(x); oshiPut(o); oshiDraw(); } }
{ const d=$('#dhx'); if(d) d.addEventListener('toggle',()=>{ if(d.open) dhDraw(); }); }
document.addEventListener('click',e=>{ const t=e.target; if(!t||!t.closest) return;
  const a=t.closest('[data-oshi]'); if(a){ e.preventDefault(); const i=+a.dataset.oshi; if(!F[i]) return; oshiSet(i); const r=a.closest('.oshiops'); if(r&&current) r.outerHTML=oshiOps(current.ai,current.bi,current.mode); return; }
  if(t.closest('.oshi-back')){ e.preventDefault(); oshiDraw(); const o=$('#oshi'); if(o) o.scrollIntoView({behavior:'smooth',block:'start'}); return; }
  const g=t.closest('.dh-go'); if(g){ e.preventDefault(); const d=$('#dh'); if(d){ d.scrollIntoView({behavior:'smooth',block:'start'}); dhDraw(true); } } });
oshiDraw();

renderRec();
(async()=>{ try{""")
# ---- 198. トップを短くする（2026-12-20）
#   機能が増えてトップが長くなったため、正面は「今日の一戦」と「自由対戦」だけにする（𝕏から来た人の多くが1試合目まで進んでいない）
#   ・都道府県を応援（県ダービー・応援試合・県対抗の表）は「ほかの遊び方」へたたむ（王座戦の下）。たたんだ欄へ移るボタンは、開いてから移る（110 の仕組み）
#   ・目次はやめる（「ほかの遊び方」と同じ並びを2回出していた。推し・県の欄が間に入り、1試合目の前から出ていた）
#   ・推し選手の名勝負は、称号と同じく押すと開く形に
#   ・足もとのデータの注記は「データについて」を押すと開く形に（非公式であることの断りは、そのまま出す）
_pf = '  <section id="pref" class="card" style="padding:16px;display:flex;flex-direction:column;gap:12px"></section>\n'
rep('\n' + _pf, '\n')
rep_span('  <nav class="toc"', '</ol></nav>\n', '')
rep('  <details class="more" id="dhx">', '  <details class="more" id="prefx"><summary><b>都道府県を応援</b><small>今日の県ダービー・ゆかりの県の記事で戦う</small></summary>\n' + _pf + '  </details>\n  <details class="more" id="dhx">')
rep("""${x.b&&x.b.length?`<div><div class="oshi-fh">名勝負</div>${x.b.map(""", """${x.b&&x.b.length?`<details class="oshi-all"><summary>名勝負 ${x.b.length}</summary><div>${x.b.map(""")
rep("""<button type="button" class="btn small" data-ob="${k}">観戦</button></div>`).join('')}</div>`:''}""", """<button type="button" class="btn small" data-ob="${k}">観戦</button></div>`).join('')}</div></details>`:''}""")
rep('    <span>データ：', '    <details class="fnote"><summary>データについて</summary><span>データ：')
_k = s.index('<details class="fnote">'); _e = s.index('</span>\n', _k) + len('</span>')
s = s[:_e] + '</details>' + s[_e:]
repall(".fsns{margin-top:4px}", ".fnote>summary{cursor:pointer;width:max-content;text-decoration:underline;text-underline-offset:3px;padding:4px 0}.fnote>span{display:block;margin-top:4px}\n.fsns{margin-top:4px}")

# ---- 199. 試合は画面いっぱいの別レイヤーで見せる（2026-12-20 試作）
#   試合の経過と結果がトップページの途中に積み重なり、ページが長く分かりにくくなっていた。トップは「選ぶ場所」、試合は「見る場所」に分ける
#   ・#ring を画面いっぱいの覆い（position:fixed）にし、うしろのページは動かさない。上に「閉じる」、結果の下に「トップに戻る」
#   ・開くときに履歴を1つ積み、ブラウザの戻る（iPhoneの左端からのスワイプ）で閉じる。共有リンクから来たときは、下にトップの履歴を差し込んでから積む
#   ・結果のボタンでトップの欄（自由対戦・推しのカード・王座戦・県の応援・ダンジョンなど）へ移るときは、先に覆いを閉じる（scrollIntoView で判定するので、ボタンごとの直しはいらない）
#   ・置き場所は欄の後ろではなく body の最後（たたんだ欄の中に入って見えなくならないように）
#   ・.ring{display:flex} が hidden より強いので、#ring[hidden] を明示して隠す（覆いが空のまま画面を覆わないように）
rep("(current.mode?$('#throne'):current.today?$('#today'):$('#setup')).after(ring);", "if(ring.parentNode!==document.body) document.body.append(ring);")
rep("  ring.innerHTML=`\n  ${ringHead(current.mode,current)}", "  ring.innerHTML=`<div class=\"ringbar\"><button type=\"button\" class=\"btn small ringx\">閉じる</button></div>\n  ${ringHead(current.mode,current)}")
rep('<div id="res"></div>', '<div id="res"></div><div class="ringend"><button type="button" class="btn ringx">トップに戻る</button></div>')
_tt = re.search(r"<title>(.*?)</title>", s).group(1)
rep("oshiDraw();\n\nrenderRec();\n", r"""oshiDraw();

/* ---------- 試合のレイヤー：開く・閉じる・戻る操作 ---------- */
let RINGPUSH=false, RINGQ='', RINGIGN=false;
const RINGT0=/ ― 百科拳典$/.test(document.title)?__TOPTITLE__:document.title;   // 閉じたときのページの題名（共有リンクから来たときは、試合の題名になっているので戻す）
try{ history.scrollRestoration='manual'; }catch(_){}
const ringEl=()=>document.getElementById('ring');
const ringOn=()=>{ const r=ringEl(); return !!(r&&!r.hidden); };
const ringBase=()=>{ const u=new URL(location.href); ['a','b','c','today','d','from'].forEach(k=>u.searchParams.delete(k)); return u.pathname+u.search; };
// pop：戻る操作で閉じたとき（履歴はもう戻っている）
function ringClose(pop){ const r=ringEl(); if(!r||r.hidden) return; try{ clearInterval(timer); }catch(_){} try{ introGone(); }catch(_){} r.hidden=true; r.classList.remove('lead'); document.title=RINGT0;
  if(pop) return; if(RINGPUSH){ RINGPUSH=false; RINGIGN=true; history.back(); } else { try{ history.replaceState(null,'',ringBase()); }catch(_){} } }
{ const sb=startBattle; startBattle=function(...a){ let pushed=false;
    if(!RINGPUSH){ try{ const here=location.pathname+location.search, base=ringBase(); if(here!==base) history.replaceState(null,'',base); history.pushState({hk:'ring'},'',here); RINGPUSH=pushed=true; }catch(_){} }
    const out=sb.apply(this,a); RINGQ=location.search;
    if(pushed&&!ringOn()){ RINGPUSH=false; RINGIGN=true; history.back(); }   // 試合が始まらなかったときは、積んだ履歴を戻す
    return out; }; }
addEventListener('popstate',()=>{ if(RINGIGN){ RINGIGN=false; return; } if(RINGPUSH&&ringOn()&&location.search!==RINGQ){ RINGPUSH=false; ringClose(true); } });
document.addEventListener('click',e=>{ const b=e.target&&e.target.closest&&e.target.closest('.ringx'); if(b){ e.preventDefault(); ringClose(); } });
// トップの欄へ移るときは、先に覆いを閉じる。覆いそのものへ移るときは、覆いのいちばん上へ
{ const siv=Element.prototype.scrollIntoView; Element.prototype.scrollIntoView=function(...a){ const r=ringEl();
    if(r&&!r.hidden){ if(this===r){ r.scrollTo({top:0}); return; } if(!r.contains(this)) ringClose(); }
    return siv.apply(this,a); }; }

renderRec();
""".replace('__TOPTITLE__', json.dumps(_tt, ensure_ascii=False)))
repall(".fsns{margin-top:4px}", r"""#ring[hidden]{display:none!important}
#ring{position:fixed;inset:0;z-index:40;margin:0;overflow-y:auto;overscroll-behavior:contain;background:var(--bg);padding:0 max(16px,calc((100vw - 860px)/2)) calc(40px + env(safe-area-inset-bottom,0px))}
#ring>.ringbar{position:sticky;top:0;z-index:9;display:flex;justify-content:flex-end;align-items:center;min-height:48px;padding-top:env(safe-area-inset-top,0px);background:var(--bg)}
#ring .scoreboard{top:calc(48px + env(safe-area-inset-top,0px))}
#ring .ringend{display:flex;justify-content:center}#ring:not(:has(.result)) .ringend{display:none}
:root:has(#ring:not([hidden])),:root:has(#ring:not([hidden])) body{overflow:hidden}
.fsns{margin-top:4px}""")

# ---- 200. 点検で見つけた4点を直す（2026-12-20）
#   ・推し選手がいない人（初めて来た人は全員）に、自由対戦の下へ空の白い枠が出ていた。#oshi{display:flex} が hidden より強いので明示して隠す
#   ・試験用（?nostat=1）のブラウザでも大物食いを今週のダークホースへ送っていた。ほかの送信と同じく止める
#   ・今週のダークホースに今日の一戦の結果が載り、予想する前に勝敗が分かっていた。今日の一戦をまだ見ていない人には、その行の中身を伏せる
#   ・王者の殿堂・図鑑・仲間さがしなどの下から出るシート（dialog）が、ブラウザの戻る（iPhoneの左端からのスワイプ）で閉じず、ページごと前へ戻っていた。
#     開くときに同じアドレスの履歴を1つ積み、戻るで閉じる。閉じるボタンで閉じたときは、積んだ履歴を戻して取り除く（その間に別の履歴が積まれていたら触らない）
rep("function dhSend(w,l){ if(!API) return Promise.resolve(null);", "function dhSend(w,l){ if(!API||NOSTAT) return Promise.resolve(null);")
rep("\nlet DHJ=null;\n", r"""
let DHJ=null;
// 今日の一戦をまだ見ていない人には、今日の組み合わせの行を伏せる（予想の前に勝敗が分からないように）
const dhHide=r=>{ try{ if(typeof TD==='undefined'||!TD) return false; const me=tdLoad()[TD.day]||{}; if(me.done) return false;
  const p=new Set([F[TD.a][1],F[TD.b][1]]); return p.has(r.t)&&p.has(r.bt); }catch(_){ return false; } };
const dhMask=k=>`<div class="dh-row"><span class="dh-rk">${k+1}</span><div class="dh-b"><div><b>今日の一戦から</b></div><div class="dh-s">勝敗が分かってしまうので、今日の一戦を見るまで伏せています</div></div></div>`;
""")
rep("${j.rows.length?j.rows.map(row).join('')", "${j.rows.length?j.rows.map((r,k)=>dhHide(r)?dhMask(k):row(r,k)).join('')")
rep("\nrenderRec();\n", r"""
/* ---------- 下から出るシート（dialog）：ブラウザの戻るで閉じる ---------- */
{ const sm=HTMLDialogElement.prototype.showModal; let n=0;
  HTMLDialogElement.prototype.showModal=function(...a){ const r=sm.apply(this,a); const d=this;
    try{ if(!d._hkst){ const st={hkdlg:++n}; history.pushState(st,'',location.href); d._hkst=st;
      d.addEventListener('close',()=>{ const st0=d._hkst; d._hkst=null; if(d._hkpop){ d._hkpop=false; return; }
        setTimeout(()=>{ try{ if(history.state&&history.state.hkdlg===st0.hkdlg) history.back(); }catch(_){} },0); },{once:true}); } }catch(_){}
    return r; };
  addEventListener('popstate',()=>{ const ds=[...document.querySelectorAll('dialog[open]')].filter(d=>d._hkst); const d=ds[ds.length-1]; if(d){ d._hkpop=true; d.close(); } }); }

renderRec();
""")
rep(".fsns{margin-top:4px}", "#oshi[hidden]{display:none!important}\n.fsns{margin-top:4px}")

# ---- 201. 点検で見つけた小さい点を直す（2026-12-20）
#   ・決め手の技名を実況と同じ名前にする（実況は「噴火」、決め手は元の「正体開示」と出ていた）
rep("function analyze0(ai,bi,lite){", "const mvDisp=(i,o,m)=>{ try{ const x=pickMoves(i,o).find(x=>x[1]===m); return (x&&x[8])||m; }catch(_){ return m; } };   // 実況で使う技の名前（「正体開示」→「噴火」など）\nfunction analyze0(ai,bi,lite){")
rep("dec.push({who:i,move:m,", "dec.push({who:i,move:mvDisp(i,i===ai?bi:ai,m),")
#   ・都道府県を応援：たたんだ欄の中では見出しを隠しているので、県ダービーの上の線と余白をなくす
#   ・たたんだ欄の中へ移るとき（「今週のダークホース n位」「県を応援する」）、欄の見出しの行が画面の上に隠れないようにする
#   ・読み込み中の今日の一戦の枠が空白に見えないよう、読み込み中と出す
#   ・カタカナの長音（ー）や小さい文字から行が始まらないようにする（「モンテデラ／ーモ」「激レアハンタ／ー」）
#   ・候補の一覧を入力欄より広くし、長い記事名が2行にならないようにする
#   ・言葉の途中で改行しない部分（「（年間◯回）」「見つけた人：名前」「（1日1回）」）
rep(".fsns{margin-top:4px}", """details.more #pdby>.pbd:first-child{margin-top:0;border-top:0;padding-top:0}
details.more>section{scroll-margin-top:64px}
#today.tdload::after{content:'読み込んでいます…';display:block;text-align:center;color:var(--muted);font-size:13px;padding-top:72px}
body{line-break:strict}
.pick .sgw .sg{right:auto;width:max(100%,min(calc(100vw - 64px),360px))}
.nw{white-space:nowrap}
.fsns{margin-top:4px}""")
rep("に勝った</div><div class=\"dh-s\">倒した大物 ${r.n}　見つけた人：${esc(r.who)}</div>", "に勝った</div><div class=\"dh-s\">倒した大物 ${r.n}　<span class=\"nw\">見つけた人：${esc(r.who)}</span></div>")
rep("（年間${jn(r.bpv)}回）", "<span class=\"nw\">（年間${jn(r.bpv)}回）</span>")
rep("<small>年間${jn(r.pv)}回</small>", "<small class=\"nw\">年間${jn(r.pv)}回</small>")
rep("代表を選んで出陣しよう（1日1回）", "代表を選んで出陣しよう<span class=\"nw\">（1日1回）</span>")
#   ・王座戦の入力欄：500px幅前後で案内文が切れていたので短くする
rep('placeholder="挑戦する記事名（一部でも可）"', 'placeholder="記事名（一部でも可）"')
#   ・スマホでは押したあともボタンが黒く塗られたまま（:hover が残る）だったので、ホバーの見た目はマウスのある端末だけにする
for _sel in ['.btn:hover', '.btn.big:hover', '.result .btn:hover', '.result .repf .btn:hover', '.famchip:hover', '.famcard:hover']:
    _p = r'(?<=[\n}])' + re.escape(_sel) + r'\{[^}]*\}'
    assert len(re.findall(_p, s)) == 1, _sel
    s = re.sub(_p, lambda m: '@media (hover:hover){' + m.group(0) + '}', s)
#   ・「今週のダークホース n位」を押したとき、たたんだ欄を開いてから移る
rep("const d=$('#dh'); if(d){ d.scrollIntoView(", "const d=$('#dh'); if(d){ const x=$('#dhx'); if(x) x.open=true; d.scrollIntoView(")
#   ・候補の並び：完全一致のあと、入力で始まる記事を先に（「富士」で富士山が力士より後ろに出ていた）
rep("const all=[...new Set([...b.filter(t=>normQ(t)===n),...a.filter(t=>normQ(t)===n),...b,...a])];", "const pf=t=>normQ(t).startsWith(n); const all=[...new Set([...b.filter(t=>normQ(t)===n),...a.filter(t=>normQ(t)===n),...b.filter(pf),...a.filter(pf),...b,...a])];")
#   ・結果で「★ 推しにする」を押したとき、試合の画面の表示位置が動かないようにする
rep("if(r&&current) r.outerHTML=oshiOps(current.ai,current.bi,current.mode); return; }", "if(r&&current){ const g=document.getElementById('ring'), st=g?g.scrollTop:0, y0=r.getBoundingClientRect().top; r.outerHTML=oshiOps(current.ai,current.bi,current.mode);\n    const fix=()=>{ const n=g&&g.querySelector('.oshiops'); if(n) g.scrollTop=st+(n.getBoundingClientRect().top-y0)+(g.scrollTop-st); }; fix(); requestAnimationFrame(fix); } return; }")
#   ・試合を開いている間は、タブの題名を試合の名前にする（今日の一戦から王座戦の記録を開くと、今日の一戦の題名のままだった）
rep("const out=sb.apply(this,a); RINGQ=location.search;", "const out=sb.apply(this,a); RINGQ=location.search; try{ if(current&&F[current.ai]&&F[current.bi]) document.title=F[current.ai][0]+' vs '+F[current.bi][0]+' ― 百科拳典'; }catch(_){}")
#   ・王者の殿堂から試合を見て閉じたら、殿堂に戻る
rep("dlg.close(); replayChallenge(+a.dataset.c); });", "dlg.close(); HALLRET=true; replayChallenge(+a.dataset.c); });")
rep("document.title=RINGT0;\n  if(pop) return;", "document.title=RINGT0;\n  if(HALLRET){ HALLRET=false; setTimeout(()=>openHall(),400); }\n  if(pop) return;")
rep("let RINGPUSH=false, RINGQ='', RINGIGN=false;", "let RINGPUSH=false, RINGQ='', RINGIGN=false, HALLRET=false;")

# ---- 202. 今日の一戦を見終えたら、ダークホース一覧の伏せた行を開ける（2026-12-20）
#   一覧は欄を開いたときにしか描き直さないため、開いたまま今日の一戦を見ると「伏せています」のまま観戦ボタンが出なかった
rep("function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return;", "function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return; setTimeout(()=>{ try{ const e=$('#dh'); if(e&&e.dataset.ok) dhDraw(); }catch(_){} },0);")

# ---- 203. 人気の推しには、横綱らしい目標を出す（2026-12-20 試作）
#   大物食い（自分が年間1万回未満で、相手が10倍以上）は、年間1万回以上読まれる推し（例：Mr.Children）では条件に入らず、
#   推しのカードの「次の目標」「大物に挑ませる」と、大物食い・ジャイアントキリング・ダークホースの称号が目標にならなかった
#   人気の推し（年間の閲覧数が DH_MAXPV 以上）は、その3つの称号を挑戦を受けて立つ側の称号に替える（称号の数は12のまま。ダークホースの条件は変えない）
#     横綱相撲：閲覧数が自分の10分の1以下の挑戦者を迎え撃って10勝／土つかず：その挑戦者に負けも引き分けもなく10連勝／防衛：王者として王座を守った
#   主ボタンは「挑戦者を迎え撃つ」（閲覧数が10分の1以下の記事から、まだ戦っていない相手を選ぶ）。挑戦者に負けたら結果の推しの欄は「挑戦者の金星」
#   相手の記事には敬意を払う：「しか読まれていない」「格下」のような、相手を下に見る言い方はしない（2026-12-20 ユーザーの指摘）
#   推しの閲覧数は推しにしたとき・試合のときに記録する（x.pv）。前から推しにしている記事は、カードを描くときに読み込んで記録する
rep("""['dh','ダークホース','今週のダークホースに載った',x=>!!x.dh],['ch','王者','王座戦で王座を取った',x=>!!x.ch]];""",
    """['dh','ダークホース','今週のダークホースに載った',x=>!!x.dh],['ch','王者','王座戦で王座を取った',x=>!!x.ch]];
// 人気の推し（大物食いに入れない閲覧数）は、大物食い・ジャイアントキリング・ダークホースの代わりに、挑戦を受けて立つ側の称号
const OSHI_YK=DH_RATIO;   // 閲覧数が自分の10分の1以下の記事を「挑戦者」とみる（大物食いの裏返し）
const oshiBig=x=>(x.pv||0)>=DH_MAXPV;
const ykOf=(me,op)=>{ const a=pvOf(me), b=pvOf(op); return a>=DH_MAXPV&&b>0&&b*OSHI_YK<=a; };
const OSHI_TB=OSHI_T.map(a=>a[0]==='gk'?['yk','横綱相撲','閲覧数が10分の1以下の挑戦者を迎え撃ち、10勝した',x=>(x.yk||0)>=10]
  :a[0]==='gk100'?['ykr','土つかず','閲覧数が10分の1以下の挑戦者に、負けも引き分けもなく10連勝した',x=>(x.ykb||0)>=10]
  :a[0]==='dh'?['df','防衛','王者として王座を守った',x=>!!x.df]:a);
const oshiTL=x=>oshiBig(x)?OSHI_TB:OSHI_T;""")
rep("function oshiTitles(x){ const nw=[]; x.t=x.t||{}; for(const [id,nm,,f] of OSHI_T)", "function oshiTitles(x){ const nw=[]; x.t=x.t||{}; for(const [id,nm,,f] of oshiTL(x))")
rep("if(!x.nn) x.nn=oshiNick(me); const out=", "if(!x.nn) x.nn=oshiNick(me); if(pvOf(me)) x.pv=pvOf(me); const out=")
rep("const g=gkOf(me,op); if(g){ x.gk=(x.gk||0)+1; x.gm=Math.max(x.gm||0,g); }",
    "const g=gkOf(me,op); if(g){ x.gk=(x.gk||0)+1; x.gm=Math.max(x.gm||0,g); } if(ykOf(me,op)){ x.yk=(x.yk||0)+1; x.ykrun=(x.ykrun||0)+1; x.ykb=Math.max(x.ykb||0,x.ykrun); }")
rep("else { x.run=0; if(k==='l') x.l++; else x.dr++; }", "else { x.run=0; if(ykOf(me,op)){ x.ykrun=0; if(k==='l') out.kin=1; } if(k==='l') x.l++; else x.dr++; }")
rep("if(!x.nn) x.nn=oshiNick(i); delete o.R[t];", "if(!x.nn) x.nn=oshiNick(i); if(pvOf(i)) x.pv=pvOf(i); delete o.R[t];")
rep("function oshiNext(x){ for(const [id,txt,f] of OSHI_G){ if(x.t&&x.t[id]) continue; const T=OSHI_T.find(",
    """const OSHI_GB=[['w1','1勝する',x=>[x.w,1]],['yk','挑戦者を迎え撃って10勝する',x=>[x.yk||0,10]],['r3','3連勝する',x=>[x.run||0,3]],['w10','10勝する',x=>[x.w,10]],
  ['up','番狂わせで勝つ',x=>[x.up||0,1]],['ko','KO勝ちを5回する',x=>[x.ko||0,5]],['r5','5連勝する',x=>[x.run||0,5]],['ykr','挑戦者に負けずに10連勝する',x=>[x.ykrun||0,10]],
  ['ch','王座戦で王座を取る',null],['df','王者として王座を守る',null],['w30','30勝する',x=>[x.w,30]]];
function oshiNext(x){ for(const [id,txt,f] of (oshiBig(x)?OSHI_GB:OSHI_G)){ if(x.t&&x.t[id]) continue; const T=oshiTL(x).find(""")
rep("""function oshiDraw(){ const el=$('#oshi'); if(!el) return; const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(!x){ el.hidden=true; el.innerHTML=''; return; }
  const got=OSHI_T.filter(a=>x.t&&x.t[a[0]]),""",
    """const OSHI_PVQ=new Set();   // 閲覧数を読み込み中の推し
function oshiDraw(){ const el=$('#oshi'); if(!el) return; const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(!x){ el.hidden=true; el.innerHTML=''; return; }
  if(x.pv===undefined&&!OSHI_PVQ.has(o.cur)){ const t=o.cur; OSHI_PVQ.add(t); loadTitle(t).then(i=>{ const o2=oshiGet(), y=o2.R[t]; if(!y) return; y.pv=i>=0?pvOf(i):0; oshiTitles(y); oshiPut(o2); if(o2.cur===t) oshiDraw(); }).catch(()=>{}); }
  if(THRONE&&THRONE.champ&&THRONE.champ.title===o.cur&&THRONE.champ.defenses>=1&&!x.df){ x.df=1; oshiTitles(x); oshiPut(o); }
  const TL=oshiTL(x), got=TL.filter(a=>x.t&&x.t[a[0]]),""")
rep("""<small>${n}記事と対戦・${esc(mdS(x.since))}から推し</small></div>""",
    """<small>${n}記事と対戦・${esc(mdS(x.since))}から推し</small></div>${oshiBig(x)?`<div class="fsub">年間${jn(x.pv)}回読まれる人気記事。閲覧数が10分の1以下の記事を挑戦者として迎え、受けて立つ側</div>`:''}""")
rep("""<button type="button" class="btn big" id="oshigo">大物に挑ませる</button>""", """<button type="button" class="btn big" id="oshigo">${oshiBig(x)?'挑戦者を迎え撃つ':'大物に挑ませる'}</button>""")
rep("""<summary>称号 ${got.length}／${OSHI_T.length}</summary><ul>${OSHI_T.map(""", """<summary>称号 ${got.length}／${TL.length}</summary><ul>${TL.map(""")
rep("""  for(let k=0;k<12&&op<0;k++){ const t=POPULAR[""",
    """  if(oshiBig(x)){ for(let k=0;k<20&&op<0;k++){ let i=-1; try{ i=await rnd([me]); }catch(_){} if(i>=0&&i!==me&&!x.o[F[i][1]]&&!BLOCK.has(i)&&!isChamp(i)&&ykOf(me,i)) op=i; } }   /* 人気の推し：閲覧数が10分の1以下の記事から、まだ戦っていない挑戦者を選ぶ */
  else for(let k=0;k<12&&op<0;k++){ const t=POPULAR[""")
rep("const msg=X.dup?'この相手との勝敗は記録ずみ':ML[0]", "const msg=X.dup?'この相手との勝敗は記録ずみ':X.kin?'挑戦者の金星<small>見事な挑戦でした。横綱にも負ける日はある</small>':ML[0]")
rep("THRONE=d; const c=d.champ; el.hidden=false;", "THRONE=d; const c=d.champ; el.hidden=false; try{ const o=oshiGet(), x=o.R[o.cur]; if(x&&!x.df&&c&&c.title===o.cur&&c.defenses>=1) setTimeout(oshiDraw,0); }catch(_){}")

# ---- 204. 試合の相手・記事に敬意を払う言い方にする（2026-12-20）
#   ユーザーの指摘：「試合は相手にも最大限敬意を表するべき」。閲覧数の少なさや弱さを笑う実況・解説、記事を見下す異名をやめる
#   笑いは、数字の大きさや場の様子、勝った側の大きさに向け、負けた側・読まれていない側には向けない。技の自慢（〜マウント）は攻める側の台詞なので残す
for a, b in [
    ("{L}、名乗りを上げる。客席の反応は控えめだった。", "{L}、名乗りを上げる。記事を書いた編集者たちが、客席で拳を握った。"),
    ("{L}、深く一礼して入場する。拍手は、まばらだった。", "{L}、深く一礼して入場する。数は少なくとも、熱い拍手が起きた。"),
    ("{L}、入場。会場の何人かが、記事名を検索し始めた。", "{L}、入場。この一戦で{L}を知る人もいるだろう。"),
    ("{L}、渾身の一撃を放つ。{W}は気づかなかった。", "{L}、渾身の一撃を放つ。{W}は、それを真正面から受け止めた。"),
    ("{L}は反撃の機会をうかがっていた。うかがっているうちに終わった。", "{L}は反撃の機会をうかがっていた。あと一歩、届かなかった。"),
    ("{L}、まだ自分の技を一つも説明していない。", "{L}には、まだ見せていない技があった。"),
    ("{L}陣営、タオルを投げる準備すら間に合わなかった。", "{L}陣営、最後まで声援を送り続けた。"),
    ("{W}、特に何もしていない。{L}の方が勝手に倒れた。", "{W}、構えを崩さない。{L}は最後まで前に出続けた。"),
    ("{W}がそこにいるだけで、{L}は吹き飛んだ。", "{W}の大きさに、{L}は逃げずにぶつかっていった。"),
    ("早い。{L}は自己紹介の途中でした", "早い。{W}、{L}に名乗る間も与えませんでした"),
    ("{L}の記事は、いまも静かに公開されています", "{L}の記事は、今日も誰かの調べものを支えています"),
    ("{L}も、書いてあることで精一杯戦いました", "{L}も、書いてあることで堂々と戦いました"),
    ("{L}も健闘しました。数字が小さかっただけです", "{L}も健闘しました。今日は数字の差が大きすぎました"),
    ("異論は出なかった。誰も見ていなかったからだ。", "異論は出なかった。両者の健闘に、場内から拍手が送られた。"),
    ("観客の一部が帰り始める", "観客は息をのんで見守っている"),
    ("事前の予想は「どちらでもいい」が最多だった。", "事前の予想は真っ二つに割れた。"),
    ("両者、記事の情報量に恵まれているとは言いがたい。", "両者、決め手となる技は少ない。ここからは粘り比べだ。"),
    ("両者、次は記事を育ててから来てほしいですね", "両者とも、記事が育てば、また違う戦いが見られるでしょう"),
    ("技が尽きてからが本当の勝負でした。地味でしたが", "技が尽きてからが本当の勝負でした。粘り強い戦いでした"),
    ("15カウントでは決着がつきませんでした。記事の長さが足りなかったのかもしれません", "15カウントでは決着がつきませんでした。両者とも、最後まで倒れませんでした"),
    ("両者とも、記事がもう少し長ければ違う展開もあったでしょう", "両者とも、持てる事実を出し切りました"),
    # 推しの異名：記事の中身を見下す形をやめる
    ("kind+'の皮をかぶった何か',", "kind+'の名を背負う者',"),
    ("'自称・最強の'+kind", "kind+'の星'"),
    ("'百科事典の迷い子'", "'百科事典からの挑戦者'"),
    # 名場面の選び方：言い換えた行も、これまでと同じく選ばれやすくする
    ("|勝手に|気づかなかった|編集合戦|所要時間|まばら/", "|前に出続け|受け止めた|編集合戦|所要時間|熱い拍手/"),
]:
    repall(a, b)
# 前から推しにしている記事の異名（端末に残っている）も、同じ言い換えで読み替える
rep("function oshiGet(){ try{ const o=JSON.parse(localStorage.getItem(OSHI_KEY)||'null'); if(o&&typeof o==='object'&&o.R) return o; }catch(_){} return {cur:'',R:{}}; }",
    "function oshiGet(){ try{ const o=JSON.parse(localStorage.getItem(OSHI_KEY)||'null'); if(o&&typeof o==='object'&&o.R){ for(const x of Object.values(o.R)) if(x&&typeof x.nn==='string') x.nn=x.nn.replace(/の皮をかぶった何か$/,'の名を背負う者').replace(/^自称・最強の(.+)$/,'$1の星').replace(/^百科事典の迷い子$/,'百科事典からの挑戦者'); return o; } }catch(_){} return {cur:'',R:{}}; }")

# ---- 205. YouTube から来た人を「YouTube」として数える（2026-12-20）
#   YouTube のアプリから開くと来た元（document.referrer）が空になりやすく、「直接」に混ざる。リンクに ?via=yt を付けて貼り、来た元をはっきりさせる
#   置き場所を分けたいときは ?via=yt-ch（チャンネルのリンク）のように yt- の後ろに書く。来た元のサイト（ref）として via-yt-ch の形で届き、種類はどれも yt
#   via が無くても、youtube.com・youtu.be・Android の YouTube アプリから来た人は yt にする
#   読み取ったら、アドレスから via を消す（ブックマークや貼り直しで、あとから来た人の来た元が YouTube に化けないように）
rep(r"""/* 来た元の種類（このタブで最初に開いたときの来た元。対戦数を送るときに使う。タブを閉じると消える） */""",
    r"""/* 来た元の印（?via=yt など。英小文字・数字・ハイフンで20字まで）。読み込んだときに一度だけ読み、アドレスからは消す */
const VIA=(()=>{ try{ const v=(new URLSearchParams(location.search).get('via')||'').toLowerCase(); return /^[a-z0-9-]{1,20}$/.test(v)?v:''; }catch(_){ return ''; } })();
/* 来た元の種類（このタブで最初に開いたときの来た元。対戦数を送るときに使う。タブを閉じると消える） */""")
rep(r"""?'waiwai':!h?'direct':""", r"""?'waiwai':/^yt(-|$)/.test(VIA)||/(^|\.)(youtube\.com|youtu\.be)$|^com\.google\.android\.youtube$/.test(h)?'yt':!h?'direct':""")
rep(r"""if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase();""", r"""if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase(); if(VIA) ref='via-'+VIA;""")
rep(r"""filter(k=>!['nostat','v'].includes(k))""", r"""filter(k=>!['nostat','v','via'].includes(k))""")
rep(r"""function sendVisit(){""", r"""if(VIA){ try{ const u=new URL(location.href); u.searchParams.delete('via'); history.replaceState(history.state,'',u.pathname+u.search+u.hash); }catch(_){} }
function sendVisit(){""")

# ---- 206. 試合中にスクロールしても、速さと「結果に移動」を押せるようにする（2026-12-21）
#   2つのボタンは実況の見出しの横にあり、実況が伸びてスクロールすると、上に貼りつく帯（閉じる）と点数板の裏に隠れて押せなくなっていた
#   ・2つを上の帯（「閉じる」の左）へ移し、どこまでスクロールしても見えるようにする。実況の見出しは「実況」だけにする
#   ・結果が出たら、2つとも帯から消す（「閉じる」だけを残す）
#   ・「結果に移動」で結果の頭が上の帯に隠れないよう、帯の高さぶん余白をとって止める
#   ・攻撃のエフェクト（ダメージの数字・回復・加勢・鈍足など）は点数板の上へはみ出して出るので、上の帯の裏に隠れていた。試合中は点数板を帯より手前に出す
#     （エフェクトはどれも押せない飾り（pointer-events:none）なので、帯のボタンはそのまま押せる。決着後の点数板は貼りつかずに流れるので、帯の裏へ回す）
rep('<div class="ringbar"><button type="button" class="btn small ringx">閉じる</button></div>',
    '<div class="ringbar"><div class="ringctl"><button type="button" class="btn small" id="spd" aria-label="実況の速さを切り替える">速さ：${SPD_LB[spdGet()]}</button><button type="button" class="btn small" id="skip">結果に移動</button></div><button type="button" class="btn small ringx">閉じる</button></div>')
rep('<div class="logbar"><h3>実況</h3><div style="display:flex;gap:6px"><button type="button" class="btn small" id="spd" aria-label="実況の速さを切り替える">速さ：${SPD_LB[spdGet()]}</button><button type="button" class="btn small" id="skip">結果に移動</button></div></div>',
    '<div class="logbar"><h3>実況</h3></div>')
repall("#ring .scoreboard{top:", "#ring .ringctl{display:flex;gap:6px;margin-right:auto}#ring:has(.result) .ringctl{display:none}#ring #res{scroll-margin-top:calc(56px + env(safe-area-inset-top,0px))}#ring .scoreboard:not(.done){z-index:10}\n#ring .scoreboard{top:")

# ---- 207. 今日の一戦の結果で、次の試合への導線を結果から分け、画面の下の帯に出す（2026-12-22 試作）
#   今日の一戦は1日1試合なので、次の1試合をすぐ始められる自由対戦を主のボタンにする。県の応援は副のボタンとして隣に残す
#   ・結果のいちばん下ではスクロールするまで見えず、勝敗のすぐ下では結果と混ざってごちゃごちゃした（ユーザーの指摘）。結果の中には置かず、上の帯（閉じる）と対になる下の帯に分ける
#   ・帯は #ring の最後に足し、画面の下に貼りつける。「結果を見る」を押すまでは出さない
#   ・称号の知らせ（画面の下に出る）は、帯のボタンに重ならないよう帯の上へずらす
#   ・戦績表へのボタン（補助）は結果の中の今までの場所に残す。ほかの種類の試合の結果は変えない
rep("""      <button type="button" class="btn big" id="topref">県を応援する</button>
      <button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>
      <div style="flex-basis:100%"><button type="button" class="btn small" id="tdback">今日の一戦の戦績表へ</button></div>`""",
    """      <button type="button" class="btn small" id="tdback">今日の一戦の戦績表へ</button>`""")
rep("  if($('#mychal')) $('#mychal').onclick=", """  if(TDY){ const nb=document.createElement('nav'); nb.className='ringnext'; nb.setAttribute('aria-label','次の試合');
    nb.innerHTML='<button type="button" class="btn big" id="tofree">自由対戦で遊ぶ</button><button type="button" class="btn" id="topref">県を応援する</button>'; $('#ring').append(nb); }
  if($('#mychal')) $('#mychal').onclick=""")
repall("#ring .scoreboard{top:", """#ring{--rx:max(16px,calc((100vw - 860px)/2))}#ring:has(>.ringnext):not(:has(#res[hidden])){padding-bottom:0}
#ring>.ringnext{position:sticky;bottom:0;z-index:9;display:flex;justify-content:center;gap:8px;margin:0 calc(-1*var(--rx));padding:10px var(--rx) calc(10px + env(safe-area-inset-bottom,0px));background:var(--bg);border-top:1px solid var(--line)}
#ring>.ringnext>.btn{display:flex;align-items:center;justify-content:center}#ring>.ringnext>.btn.big{flex:1;max-width:420px}
#ring:has(#res[hidden])>.ringnext{display:none}
body:has(#ring:not([hidden])>.ringnext) .achtoast{bottom:calc(92px + env(safe-area-inset-bottom,0px))}
#ring .scoreboard{top:""")

# ---- 208. 王座戦・都道府県の応援・県ダービー・ダークホースの試合を、自由対戦と分けて数える（2026-12-23）
#   どの遊びが続ける理由になっているかを比べるため。画面と試合は何も変えない
#   ・対戦の内訳（/api/plays の k）に p 都道府県の応援・y 県ダービー・h ダークホースの観戦を足す。今までは残り（自由対戦）に入っていた
#   ・王座戦は対戦の数（plays）には入れていないので、今までどおり入れない。挑戦を送るときに端末の種類と来た元の種類を添え、サーバーで別の合計（ev＝throne）に足す。計測なしの端末では添えない
rep("k=c.today?'t':c.orig&&c.orig.k==='mine'?'m':c.orig&&c.orig.k==='fam'?'f':'';", "O=c.orig||{}, k=c.today?'t':O.k==='pref'?(O.derby?'y':'p'):({mine:'m',fam:'f',dh:'h'})[O.k]||'';")
rep("for(const x of ['t','m','f','d']){ const v=Math.min(left,", "for(const x of ['t','m','f','d','p','y','h']){ const v=Math.min(left,")
rep("async function pairGo(a,b,note){", "async function pairGo(a,b,note,from){")
rep("if(r) pairGo(r.t,r.bt,el.querySelector('.oshi-msg'));", "if(r) pairGo(r.t,r.bt,el.querySelector('.oshi-msg'),'dh');")
PG = "  say(''); sel[0]=i; sel[1]=j; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); }"
rep(PG, PG.replace("startBattle(); }", "if(from) ORIG={k:from}; startBattle(); }"))
rep("reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId()})", "reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId(),...statTag()})")
rep("function flushPlays(beacon){", """/* 王座戦の挑戦に添える、端末の種類（スマホか）と来た元の種類。計測なしの端末では添えない */
function statTag(){ if(NOSTAT) return {}; let s='other', mob=0; try{ s=sessionStorage.getItem('hk-src')||'other'; }catch(_){} try{ mob=matchMedia('(pointer: coarse)').matches?1:0; }catch(_){} return {s,mob}; }
function flushPlays(beacon){""")

# ---- 209. 物に書いてある言葉をかざして、本日の大物を倒す（2026-12-24 試作）
#   読み取る手段の見直し：バーコード → 物に印刷された文字
#     ・バーコードは番号しか入っておらず、無関係な記事が出るか、よその商品データ（規約がはっきりしない）に頼るしかなかった
#     ・文字なら、どの物にもある。Wikipediaの記事名と別名（転送ページ）がそのまま辞書になるので、書いてある言葉と記事が必ずつながる
#   ・赤い点を文字に重ねて止めると、点の上の言葉を読み取る（0.35秒ほど同じに読めたら決まり。動かしている途中の言葉では鳴らない）。読み取りは lib/ocr/worker.mjs が、端末の中だけで行う
#   ・印刷された文字を切り抜いて、選手の顔にする。写真も文字も、保存も送信もしない
#   ・レイド（2026-12-26）：1語かざすたびに短く1戦し、終わるとそのままカメラに戻る。減らした体力が積み重なり、何語目かで倒す
#       5語ためてから総攻撃する形も試したが、「かざす→戦う→減る」を地道に重ねるほうが作者の描いた形だった
#       相手は日替わりで全員同じ（SC_BOSS）。体力は 10,000＋相手の戦闘力。削る量は「言葉の戦闘力×試合の結果」（勝てば会心で2倍、負けても削った割合。最低2割）
#       身近な言葉204語の試算で、倒すまでの中央値はどの相手も4〜8語。試合の結果だけで決めると、どの言葉も約0.8で差が出なかった
#       減らした体力はその日のうちは残り、使った言葉はもう使えない。何語で倒したかがその日の記録
#   ・人物は読み取らない（名札などから、同じ名前の別の人の記事につながらないように）
#   ・1戦は画面いっぱいの舞台で見せる（scFight、5〜8秒。押すと飛ばせる）。実際の試合で効いた技を2〜3発に絞り、相手の反撃をはさむ。とどめの1発だけ溜める
#   ・記録はこの端末だけ（hk-scan4。相手の残りの体力・使った言葉と削った量・最少の語数）
rep('  <section id="today" class="card tdload">', '  <section id="scan" class="card"></section>\n\n  <section id="today" class="card tdload">')
rep("\n</style>\n</head>", r"""
#scan{padding:16px;display:flex;flex-direction:column;gap:12px}#scan[hidden]{display:none}
#scan>.btn{width:100%;box-sizing:border-box}
.sc-msg{font-size:13px;line-height:1.6;color:var(--muted)}.sc-msg:empty{display:none}
.sc-boss{display:grid;grid-template-columns:auto 1fr;gap:2px 8px;align-items:baseline}.sc-boss small{font-size:12px;color:var(--muted)}.sc-boss b{font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}
.sc-hp{grid-column:1/-1;height:12px;border:2px solid var(--ink);border-radius:3px;overflow:hidden;background:var(--paper);margin-top:4px}.sc-hp i{display:block;height:100%;width:100%;background:#e53935;transition:width .9s cubic-bezier(.3,0,.2,1)}
.sc-boss span{grid-column:1/-1;font-size:12px;color:var(--muted);overflow-wrap:anywhere}
.sc-cam{position:relative;overflow:hidden;border-radius:8px;background:#000;aspect-ratio:4/3}
.sc-cam video{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:100%;max-width:none;height:auto}
.sc-cam::before,.sc-cam::after{content:'';position:absolute;left:0;right:0;height:16.67%;background:rgba(0,0,0,.55);z-index:1}.sc-cam::before{top:0}.sc-cam::after{bottom:0}
.sc-cam svg{position:absolute;left:0;width:100%;top:16.67%;height:66.66%;z-index:2}
.sc-cam .w{fill:none;stroke:#7fb2ff;stroke-width:5;stroke-linecap:round}.sc-cam .on{fill:rgba(255,225,77,.35);stroke:#ffe14d;stroke-width:5;stroke-linejoin:round}
.sc-cam .dot{fill:#e53935;stroke:#fff;stroke-width:4}
.sc-txt{min-height:3.4em;font-size:15px;line-height:1.7;overflow-wrap:anywhere}.sc-txt i{font-style:normal;color:var(--a);text-decoration:underline;text-underline-offset:3px}.sc-txt i.on{background:var(--hl);color:var(--hl-ink);text-decoration:none;border-radius:2px;padding:0 2px}
.sca{position:fixed;inset:0;z-index:300;overflow:hidden;background:#0b0e1a;color:#fff;touch-action:manipulation;user-select:none;-webkit-user-select:none}
html.sca-on,html.sca-on body{overflow:hidden}
.sca .ray{position:absolute;left:50%;top:32%;width:220vmax;height:220vmax;margin:-110vmax 0 0 -110vmax;background:repeating-conic-gradient(rgba(255,255,255,.07) 0 6deg,transparent 6deg 15deg);animation:scray 40s linear infinite}
@keyframes scray{to{transform:rotate(360deg)}}
.sca .stg{position:absolute;inset:0}
.sca .bs{position:absolute;left:0;right:0;top:calc(5% + env(safe-area-inset-top));text-align:center;opacity:0}
.sca .bs small{display:block;font-size:12px;opacity:.75}
.sca .bn{font-family:var(--f-display);line-height:1.1;color:#ff5a4f;text-shadow:0 4px 0 #7a1510,0 10px 30px rgba(0,0,0,.6);white-space:nowrap}.sca .bn span{display:inline-block;transition:transform .25s}
.sca .hp{height:12px;border:2px solid #fff;border-radius:3px;overflow:hidden;background:rgba(0,0,0,.5);margin:8px auto 0;width:86%}.sca .hp i{display:block;height:100%;width:100%;background:#e53935;transition:width .35s}
.sca .pw{font-size:13px;line-height:1.3;margin-top:4px;opacity:0}.sca .pw b{display:inline-block;font-family:var(--f-display);font-weight:400;font-size:28px;color:#ff8a80;font-variant-numeric:tabular-nums}
.sca .me{position:absolute;left:0;right:0;bottom:calc(7% + env(safe-area-inset-bottom));text-align:center}.sca .me canvas{display:block;margin:0 auto;max-width:min(56vw,300px);max-height:15vh;border-radius:4px;box-shadow:0 0 0 3px #fff,0 8px 30px rgba(0,0,0,.6)}
.sca .me.cr canvas{box-shadow:0 0 0 4px #ffe14d,0 0 30px #ffe14d}.sca .me .nm{font-family:var(--f-display);font-size:20px;line-height:1.3;margin-top:8px;padding:0 12px;overflow-wrap:anywhere}.sca .me .pw b{color:#ffe14d;font-size:26px}.sca .me .hp{width:min(56vw,300px);opacity:0}.sca .me .hp i{background:#ffe14d}
.sca .dm{position:absolute;left:0;right:0;top:20%;text-align:center;font-family:var(--f-display);font-size:min(17vw,84px);line-height:1;color:#fff;text-shadow:0 4px 0 #b01010,0 0 30px #000;pointer-events:none;font-variant-numeric:tabular-nums}.sca .dm.cr{color:#ffe14d;font-size:min(18vw,104px)}.sca .dm small{display:block;font-size:.3em;margin-bottom:.2em}
.sca .mid{position:absolute;left:0;right:0;top:46%;transform:translateY(-50%);text-align:center;padding:0 14px;pointer-events:none}
.sca .mv{font-family:var(--f-display);font-size:min(11vw,46px);line-height:1.15;text-shadow:0 3px 0 #000,0 0 20px #000;overflow-wrap:anywhere}.sca .mv.b{color:#ff8a80}.sca .mv.a{color:#ffe14d}
.sca .ft{display:inline-block;margin-top:8px;padding:3px 10px;font-size:14px;line-height:1.5;background:rgba(0,0,0,.72);border-radius:4px;overflow-wrap:anywhere}
.sca .tag{display:table;margin:6px auto;padding:4px 12px;font-size:15px;line-height:1.5;background:#fff;color:#111;border-radius:3px;max-width:88vw;overflow-wrap:anywhere}
.sca .sh{position:absolute;left:0;top:0;font-family:var(--f-display);white-space:nowrap;pointer-events:none;text-shadow:0 2px 0 #000,0 0 12px #000;will-change:transform}
.sca .fl{position:absolute;inset:0;background:#fff;opacity:0;pointer-events:none}.sca .dk{position:absolute;inset:0;background:#000;opacity:0;pointer-events:none}
.sca .sk{position:absolute;right:12px;bottom:calc(8px + env(safe-area-inset-bottom));font-size:12px;opacity:.6}
.sca .sheet{position:absolute;left:0;right:0;bottom:0;background:var(--card,var(--paper));color:var(--ink);border-radius:14px 14px 0 0;padding:18px 16px calc(16px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:10px;max-width:560px;margin:0 auto;user-select:text;-webkit-user-select:text}
.sca .sheet h3{margin:0;font-family:var(--f-display);font-weight:400;font-size:25px;line-height:1.35;text-align:center;overflow-wrap:anywhere;word-break:auto-phrase;text-wrap:balance}
.sca .sheet p{margin:0;font-size:14px;line-height:1.7}.sca .sheet .sc-ds{text-align:center}.sca .sheet small{text-align:center;font-size:13px}.sca .sheet .btn{width:100%;box-sizing:border-box}.sca .sheet .btn.small{width:auto;align-self:center}
.sca .stamp{position:absolute;left:50%;top:27%;font-family:var(--f-display);font-size:min(24vw,110px);line-height:1;white-space:nowrap;background:var(--hl);color:var(--hl-ink);padding:8px 20px;border-radius:6px}
.sc-ls{list-style:none;margin:0;padding:0;max-height:34vh;overflow:auto;font-size:14px;line-height:1.5}.sc-ls li{display:flex;justify-content:space-between;gap:12px;padding:5px 0;border-bottom:1px solid var(--line)}.sc-ls a{color:var(--a);text-decoration:underline;text-underline-offset:3px;cursor:pointer;min-width:0;overflow-wrap:anywhere}.sc-ls span{white-space:nowrap;font-variant-numeric:tabular-nums}
.sc-ws{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:16px;line-height:1.9}.sc-ws a{color:var(--a);text-decoration:underline;text-underline-offset:3px;cursor:pointer;overflow-wrap:anywhere}
@media (prefers-reduced-motion: reduce){.sca .ray{animation:none}}
</style>
</head>""")
rep("""c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':c&&c.orig&&c.orig.k==='dg'""", """c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':c&&c.orig&&c.orig.k==='scan'?'本日の大物に挑戦':c&&c.orig&&c.orig.k==='dg'""")
rep("""current.orig&&current.orig.k==='sp'?'<button type="button" class="btn" id="toorig">特集に戻る</button>':''""", """current.orig&&current.orig.k==='sp'?'<button type="button" class="btn" id="toorig">特集に戻る</button>':current.orig&&current.orig.k==='scan'?'<button type="button" class="btn" id="toorig">スキャンに戻る</button>':''""")
rep("""o.k==='fam'?openFam(o.key):""", """o.k==='scan'?$('#scan').scrollIntoView({block:'start'}):o.k==='fam'?openFam(o.key):""")
rep("  renderPick(0); renderPick(1); updateFight(); loadThrone(); })();", r"""  renderPick(0); renderPick(1); updateFight(); loadThrone(); })();
/* ---------- 物に書いてある言葉をかざして、本日の大物を倒す（2026-12-24 試作） ---------- */
const SC_BOSS=['富士山','国際宇宙ステーション','太陽の塔','太平洋','アポロ計画','スペースシャトル','明石海峡大橋','バチカン宮殿','太陽','ストーンヘンジ','サターンV','東京都','ギザの大ピラミッド','木星','サハラ砂漠','コロッセオ','東京ドーム','青函トンネル','アンコール・ワット','ノイシュヴァンシュタイン城','名古屋城','桜島','万里の長城','月','ナイアガラの滝','琵琶湖','タージ・マハル','摩周湖'];
const SC_KEY='hk-scan4', scBoss=()=>[...SC_BOSS].sort((a,b)=>hash('scan/'+a)-hash('scan/'+b))[Math.floor(Date.parse(jstDay())/864e5)%SC_BOSS.length];
let SCS=null, SCA=null, SCT=0, SCL={k:'',t:0}, SCW=null, SCN=0; const SCQ={}, SCNO={};   // カメラの映像・音・読み取りの回（閉じたら進めて、前の回を止める）・直前に読んだ言葉・裏の働き手とその返事待ち・辞書になかった言葉
const scGet=()=>{ let o=null; try{ o=JSON.parse(localStorage.getItem(SC_KEY)||'null'); }catch(_){} return o&&o.d===jstDay()&&o.b===scBoss()?o:{d:jstDay(),b:scBoss(),max:0,hp:0,used:[],best:0}; };
const scSet=o=>{ try{ localStorage.setItem(SC_KEY,JSON.stringify(o)); }catch(_){} };
const scWait=ms=>new Promise(r=>setTimeout(r,ms));
function scAsk(m,tr){ if(!SCW){ SCW=new Worker('lib/ocr/worker.mjs?v='+VER,{type:'module'});
    SCW.onmessage=e=>{ const d=e.data; if(d.type==='progress'){ const p=$('#scpr'); if(p) p.textContent=d.p+'%'; return; } const q=SCQ[d.id]; delete SCQ[d.id]; if(q) d.ok?q[0](d):q[1](new Error(d.err)); };
    SCW.onerror=()=>{ for(const k in SCQ){ SCQ[k][1](new Error('worker')); delete SCQ[k]; } SCW=null; }; }
  return new Promise((ok,ng)=>{ const id=++SCN; SCQ[id]=[ok,ng]; SCW.postMessage({id,...m},tr||[]); }); }
const scLib=()=>scAsk({type:'load',base:new URL('./',location.href).href.replace(/[?#].*$/,'')});
// 読み取りの「ピッ」。音はボタンを押したときに用意しておく（あとからでは鳴らせない端末がある）
function scAudio(){ try{ SCA=SCA||new (window.AudioContext||window.webkitAudioContext)(); if(SCA.state==='suspended') SCA.resume(); }catch(_){} }
function scBeep(){ try{ const t=SCA.currentTime, o=SCA.createOscillator(), g=SCA.createGain(); o.type='square'; o.frequency.value=2000; g.gain.setValueAtTime(.12,t); g.gain.setValueAtTime(.12,t+.09); g.gain.linearRampToValueAtTime(0,t+.11); o.connect(g).connect(SCA.destination); o.start(t); o.stop(t+.12); }catch(_){} try{ navigator.vibrate&&navigator.vibrate(60); }catch(_){} }
function scStop(){ SCT++; if(SCS){ SCS.getTracks().forEach(t=>t.stop()); SCS=null; } }
const scNum=n=>n.toLocaleString('ja-JP'), scBn=()=>scBoss().replace(/ \(.*\)$/,'');
const scHp=b=>Math.round((10000+scPw(b))/100)*100, scDone=()=>{ const o=scGet(); return o.max>0&&o.hp<=0; };
function scHead(){ const o=scGet(), u=o.used.length; return `<div class="sechead"><h2>スキャン</h2><span>書いてある言葉で、大物を削り倒す</span></div>
  <div class="sc-boss"><small>本日の相手</small><b>${esc(scBn())}</b><div class="sc-hp" role="img" aria-label="相手の体力"><i style="width:${o.max?Math.max(0,o.hp/o.max*100):100}%"></i></div>${scDone()?`<span>${u}語で討伐${o.best<u?`（今日の最少は${o.best}語）`:''}</span>`:o.max?`<span>残り ${scNum(o.hp)}／${scNum(o.max)}　${o.used.length}語</span><span>${[...o.used].reverse().slice(0,5).map(x=>`${esc(x[1])} −${scNum(x[2])}`).join('、')}${o.used.length>5?' ほか':''}</span>`:''}</div>`; }
const scHeadUp=()=>{ const e=$('#scan .sc-boss'); if(e){ const d=document.createElement('div'); d.innerHTML=scHead(); e.replaceWith(d.querySelector('.sc-boss')); } };
function scIdle(msg,photo){ const el=$('#scan'); if(!el) return; const done=scDone(); el.innerHTML=scHead()+`<div class="sc-msg" aria-live="polite">${msg||''}</div><button type="button" class="btn big" id="scopen">${done?'もう一度挑む':'カメラを開く'}</button>`+(photo?'<div><button type="button" class="btn small" id="scph">写真で読み取る</button><input type="file" id="scfile" accept="image/*" hidden></div>':SCW?'':'<div class="sc-msg">はじめの1回だけ、読み取りの部品を約10MB読み込みます</div>');
  $('#scopen').onclick=()=>{ if(scDone()) scAgain(); scCam(); }; if(photo){ $('#scph').onclick=()=>{ if(scDone()) scAgain(); scAudio(); $('#scfile').click(); }; $('#scfile').onchange=e=>{ const f=e.target.files[0]; if(f) scPhoto(f); }; } }
const scAgain=()=>{ const o=scGet(); scSet({...o,max:0,hp:0,used:[]}); };
/* カメラ：まん中の帯（横2：縦1）だけを読む。帯のまん中の赤い点が狙い */
async function scCam(){ scAudio(); const el=$('#scan'), my=++SCT;
  el.innerHTML=scHead()+'<div class="sc-cam"><video playsinline muted autoplay></video><svg viewBox="0 0 1000 500" preserveAspectRatio="none" aria-hidden="true"><g id="scov"></g><circle class="dot" cx="500" cy="250" r="11"/></svg></div><div class="sc-txt" id="sctx">準備しています… <span id="scpr"></span></div><div><button type="button" class="btn small" id="scx">閉じる</button></div>';
  $('#scx').onclick=()=>{ scStop(); scIdle(); }; const v=el.querySelector('video'); el.scrollIntoView({block:'start'});
  try{ if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) throw new Error('none'); const lib=scLib(); lib.catch(()=>{});
    if(!SCS||!SCS.getTracks().some(t=>t.readyState==='live')){ const st=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:1920},height:{ideal:1080}}}); if(my!==SCT){ st.getTracks().forEach(t=>t.stop()); return; } SCS=st; }
    try{ await SCS.getVideoTracks()[0].applyConstraints({advanced:[{focusMode:'continuous'}]}); }catch(_){}
    v.srcObject=SCS; await v.play().catch(()=>{}); }
  catch(e){ if(my!==SCT) return; scStop(); scIdle(e&&e.name==='NotAllowedError'?'カメラが使えませんでした。ブラウザの設定で許可するか、写真で読み取ってください':'このブラウザではカメラが使えません。写真で読み取るか、SafariやChromeで開いてください',true); return; }
  try{ await Promise.all([scLib(),loadTitle(scBoss())]); }catch(_){ if(my===SCT){ scStop(); scIdle('読み込めませんでした。通信状態を確かめて、もう一度試してください'); } return; }
  if(my!==SCT) return; const tx=$('#sctx'), ov=$('#scov'), HINT='文字に、赤い点を重ねてください'; tx.textContent=HINT; const F=document.createElement('canvas'), S=document.createElement('canvas'), fx=F.getContext('2d',{willReadFrequently:true}), sx=S.getContext('2d',{willReadFrequently:true}); S.width=512; S.height=256; let last='', n=0, pre=null, idle=0, seen=0, tk=0; tk=performance.now(); const t0=tk;
  while(my===SCT&&v.isConnected){ const vw=v.videoWidth, vh=v.videoHeight; if(!vw||document.hidden){ await scWait(80); continue; }
    const rw=vh>=vw?vw*.92:Math.min(vw*.6,vh*1.6), rh=rw/2, W=Math.min(1280,Math.round(rw/2)*2), H=W/2; if(F.width!==W){ F.width=W; F.height=H; v.style.width=(vw/rw*100)+'%'; }
    fx.drawImage(v,(vw-rw)/2,(vh-rh)/2,rw,rh,0,0,W,H); sx.imageSmoothingQuality='high'; sx.drawImage(F,0,0,512,256); const a=fx.getImageData(0,0,W,H).data, s=sx.getImageData(0,0,512,256).data, tr=performance.now(); let r;
    try{ r=await scAsk({type:'read',full:a,W,H,small:s,w:512,h:256,ax:.5,ay:.5},[a.buffer,s.buffer]); }catch(_){ if(my===SCT){ scStop(); scIdle('読み取りが止まりました。もう一度開いてください'); } return; } if(my!==SCT) return;
    const w=r.pick>=0&&r.words[r.pick].p>.45&&!SCNO[r.words[r.pick].k]?r.words[r.pick]:null, k=w?w.k:''; idle=r.text?0:idle+1; if(r.text) tk=performance.now(); else if(performance.now()-tk>90000){ scStop(); scIdle('しばらく文字が写らなかったので、カメラを閉じました'); return; }
    ov.innerHTML=(r.words||[]).map(o=>{ const p=o.q.map(([x,y])=>(x/W*1000).toFixed(0)+' '+(y/H*500).toFixed(0)); return o===w?`<path class="on" d="M${p.join('L')}Z"/>`:`<path class="w" d="M${p[3]}L${p[2]}"/>`; }).join('');
    if(r.text) tx.innerHTML=scMark(r,w)+(k&&k===SCL.k?'<br><small>いま読んだ言葉です。ほかの言葉へ動かしてください</small>':''); else if(idle>4) tx.textContent=performance.now()-t0>15000?'読めないときは、文字が大きく写るまで近づけるか、明るい所で試してください':HINT;
    if(k&&k===last) n++; else { last=k; n=1; seen=performance.now(); pre=k?scAsk({type:'title',k}).catch(()=>null):null; }
    // 2回続けて同じ言葉なら決める。1回の読み取りに0.7秒以上かかる端末では、はっきり読めたら1回で決める（速い端末との待ち時間の差を縮める。2026-12-27、試験画像612件で読み違いは増えなかった）
    if(k&&(n>=2&&performance.now()-seen>=350&&!(k===SCL.k&&performance.now()-SCL.t<3000)||n===1&&k!==SCL.k&&w.p>=.9&&performance.now()-tr>=700)){ const t=await pre; if(my!==SCT) return; if(!t) last=''; else if(t.title===null) SCNO[k]=1; else { if(await scPick(w,t.title,F,my)) return; last=''; } }
    if(k&&k===SCL.k&&k===last) SCL.t=performance.now(); await scWait(idle>10?150:20); } }
const scMark=(r,w)=>{ let h='', p=0; const L=[...r.text]; for(const o of r.words){ h+=esc(L.slice(p,o.i).join(''))+`<i${o===w?' class="on"':''}>${esc(L.slice(o.i,o.j).join(''))}</i>`; p=o.j; } return h+esc(L.slice(p).join('')); };
/* 印刷された文字を切り抜く（4すみは、読む向きの左上・右上・右下・左下）。縦書きは立てたまま */
function scCrop(F,q){ const [a,b,,d]=q, w=Math.hypot(b[0]-a[0],b[1]-a[1]), h=Math.hypot(d[0]-a[0],d[1]-a[1]), ux=(b[0]-a[0])/w, uy=(b[1]-a[1])/w, vx=(d[0]-a[0])/h, vy=(d[1]-a[1])/h, m=h*.28, up=Math.abs(uy)>.8, z=Math.min(4,Math.max(1,110/h)), c=document.createElement('canvas'), x=c.getContext('2d');
  c.width=Math.round(((up?h:w)+m*2)*z); c.height=Math.round(((up?w:h)+m*2)*z); x.imageSmoothingQuality='high'; x.scale(z,z); x.translate(m,m); const [px,py,qx,qy,o]=up?[-vx,-vy,ux,uy,d]:[ux,uy,vx,vy,a];
  const D=px*qy-py*qx; x.transform(qy/D,-py/D,-qx/D,px/D,0,0); x.translate(-o[0],-o[1]); x.drawImage(F,0,0); return c; }
/* 勝った側の技の一文。その記事らしい事実の技を先に選ぶ */
const SC_META=['名前で殴る','多言語詠唱','長文で殴る','リンク網','リンク乱打','外部リンク渡り','画像攻撃','見出し連打','注目の視線','カテゴリ包囲'];
// ピッ → 1戦 → カメラへ戻る。カメラは舞台の裏で開いたまま待つ。倒したときだけ true を返して、カメラの回を終える
async function scPick(w,t,F,my){ const tx=$('#sctx')||$('#scan .sc-msg'), say=async x=>{ if(tx) tx.textContent=x; await scWait(1100); return false; }; SCL={k:w.k,t:performance.now()};
  if(t===scBoss()) return say('それは本日の相手です。ほかの言葉をかざしてください'); if(scGet().used.some(u=>u[0]===t)) return say(`「${w.w}」はもう使いました。ほかの言葉をかざしてください`);
  const cam=$('#scan .sc-cam'), pic=scCrop(F,w.q); scBeep(); const A=scStage(pic,w.w,cam?cam.getBoundingClientRect():null);
  let i=-1, b=-1; try{ [i,b]=await Promise.all([loadTitle(t),loadTitle(scBoss()),A.wait(480)]); }catch(_){}
  if(my!==SCT){ A.close(); return true; } if(i<0||b<0||BLOCK.has(i)){ A.close(); return say(i>=0&&BLOCK.has(i)?`「${w.w}」は確認中のため使えません`:'読み込めませんでした。もう一度かざしてください'); }
  const dead=await scFight(A,t,i,b,!!F._ph,my); SCL.t=performance.now(); if(dead||my!==SCT) return true; scHeadUp(); if(tx) tx.textContent=cam?'次をかざしてください':'次の言葉を選んでください'; return !cam?false:(await scWait(500),false); }
const SC_RM=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
/* 効果音：低い打撃・大きい登場・決着。音の用意ができていないときは黙る */
function scSnd(k,p){ if(!SCA) return; try{ const t=SCA.currentTime, tone=(f0,f1,d,v,ty,at)=>{ const o=SCA.createOscillator(), g=SCA.createGain(); o.type=ty||'sine'; o.frequency.setValueAtTime(f0,t+(at||0)); o.frequency.exponentialRampToValueAtTime(f1,t+(at||0)+d); g.gain.setValueAtTime(v,t+(at||0)); g.gain.exponentialRampToValueAtTime(.001,t+(at||0)+d); o.connect(g).connect(SCA.destination); o.start(t+(at||0)); o.stop(t+(at||0)+d+.02); };
  const nz=(d,v,f)=>{ const N=Math.floor(SCA.sampleRate*d), b=SCA.createBuffer(1,N,SCA.sampleRate), c=b.getChannelData(0); for(let i=0;i<N;i++) c[i]=(Math.random()*2-1)*(1-i/N)**2; const s=SCA.createBufferSource(), g=SCA.createGain(), l=SCA.createBiquadFilter(); l.type='lowpass'; l.frequency.value=f; g.gain.value=v; s.buffer=b; s.connect(l).connect(g).connect(SCA.destination); s.start(t); };
  if(k==='hit'){ tone(170,45,.18,.4); nz(.12,.3,1800); } else if(k==='big'){ tone(120,28,.7,.6); nz(.5,.4,900); } else if(k==='tag'){ tone(520,380,.07,.12,'square'); } else if(k==='tick'){ tone(500+900*(p||0),500+900*(p||0),.03,.06,'square'); } else if(k==='go'){ tone(300,900,.25,.1,'sawtooth'); } else if(k==='heart'){ tone(70,40,.16,.5); tone(62,36,.2,.4,'sine',.22); }
  else if(k==='win'){ [523,659,784,1047].forEach((f,i)=>tone(f,f,.26+(i===3?.5:0),.12,'square',i*.11)); } else if(k==='lose'){ [330,277,220].forEach((f,i)=>tone(f,f*.97,.3,.1,'triangle',i*.2)); } }catch(_){} }
/* 舞台：上に相手、下に読み取った言葉。切り抜いた字がカメラの位置から飛んでくる。押すと早送り */
function scStage(pic,word,from){ const el=document.createElement('div'); el.className='sca'; el.setAttribute('role','dialog'); el.setAttribute('aria-label','本日の相手との一戦'); el.innerHTML=`<div class="ray"></div><div class="stg"><div class="bs"><small>本日の相手</small><div class="bn"></div><div class="hp"><i></i></div><div class="pw">&nbsp;</div></div><div class="me"><div class="nm">${esc(word)}</div><div class="hp" role="img" aria-label="読み取った言葉の体力"><i></i></div><div class="pw">&nbsp;</div></div><div class="dk"></div><div class="mid"></div></div><div class="fl"></div><div class="sk">押すと早送り</div>`;
  document.body.append(el); document.documentElement.classList.add('sca-on'); const q=x=>el.querySelector(x), A={el,q,fast:SC_RM(),close(){ A.fast=true; el.remove(); document.documentElement.classList.remove('sca-on'); }}; q('.me').prepend(pic); el.addEventListener('click',e=>{ if(!e.target.closest('.sheet')) A.fast=true; });
  A.wait=ms=>new Promise(r=>{ const t=performance.now(), f=()=>A.fast||performance.now()-t>=ms?r():setTimeout(f,30); f(); });
  A.an=(e,k,o)=>{ if(A.fast||!e) return null; return e.animate(k,typeof o==='number'?{duration:o}:o); };
  A.shake=(p,ms)=>A.an(q('.stg'),[0,1,2,3,4,5,6,7].map(i=>({transform:i===7?'none':`translate(${(i%2?1:-1)*p*(1-i/8)}px,${(i%3-1)*p*.7*(1-i/8)}px)`})),ms||320);
  A.flash=v=>A.an(q('.fl'),[{opacity:v||.8},{opacity:0}],220);
  if(!A.fast){ const b=pic.getBoundingClientRect(), fx=from?from.left+from.width/2-(b.left+b.width/2):0, fy=(from?from.top+from.height/2:innerHeight*.4)-(b.top+b.height/2); A.flash(1); pic.animate([{transform:`translate(${fx}px,${fy}px) scale(.8) rotate(-8deg)`},{transform:`translate(${fx*.8}px,${fy*.8}px) scale(1.7) rotate(4deg)`,offset:.45},{transform:'none'}],{duration:560,easing:'cubic-bezier(.4,0,.3,1)'}); } return A; }
/* 戦闘力：記事の基礎の力と技の強さから出す目安。重みは、身近な言葉204個×大物31体の実際の試合に合わせて決めた（2026-12-25）。数字で上回って負ける試合が16〜19%と多かったブラックホール・鳴門海峡・ハッブル宇宙望遠鏡は、相手から外した（2026-12-27。残り28体では全体の約6%、いちばん多いストーンヘンジで約12%）。勝敗の計算には使わない */
const SC_W=[0.00791,0.03413,0.01582,0.01985,0.01312,-0.01076,0.04483,-0.00419,0.04158,-0.01267,-0.01536,0.0,0.01614,-0.03224];
function scPw(i){ const P=(POOL[i]||[]).filter(m=>m[3]), v=P.map(m=>m[4]).sort((a,b)=>b-a), k=t=>P.reduce((a,m)=>m[0]===t?Math.max(a,m[4]):a,0), x=[...F[i][3].slice(0,4),v.slice(0,5).reduce((a,b)=>a+b,0),Math.min(12,v.length),...['STRIKE','MULTI','SUMMON','GUARD','BIND','HEAL','HASTE','SLOW'].map(k)], s=x.reduce((a,b,j)=>a+b*SC_W[j],0); return Math.max(100,Math.round(10**(2.3+(s-2.2)*3.1))); }
// 数字が桁を鳴らしながら駆け上がり、止まった所で弾む
async function scCount(A,e,to,ms,lb,fr){ fr=fr||0; if(lb) e.innerHTML=lb+' <b></b>'; e.style.opacity=1; const b=e.querySelector('b'), t0=performance.now(); let tk=0; while(!A.fast){ const p=(performance.now()-t0)/ms; if(p>=1) break; b.textContent=scNum(Math.round(fr+(to-fr)*(1-(1-p)**3))); if(performance.now()-tk>70){ tk=performance.now(); scSnd('tick',p); } await new Promise(requestAnimationFrame); }
  b.textContent=to.toLocaleString('ja-JP'); if(!A.fast){ scSnd('hit'); A.an(b,[{transform:'scale(1.9)'},{transform:'none'}],{duration:260,easing:'cubic-bezier(.2,1.6,.4,1)'}); } }
// 技の中身の言葉（弾になって飛ぶ）
function scWords(m){ if(!m) return []; const f=String(m[3]||m[2]||'').replace(/^[^：]*：/,'').replace(/\s*(など|全\d+件).*$/,'').replace(/^記録上の(.+?)[\d,]+件$/,'$1'); let L=m[1]==='要出典'?[m[1]]:f.split(/[、・]/).map(x=>x.trim()).filter(Boolean); if(f.includes(' 対 ')) L=[f.split(' 対 ')[0]]; L=L.map(x=>[...x].length>14?[...x].slice(0,13).join('')+'…':x).slice(0,4); return L.length?L:[m[1]]; }
/* 1戦：実際の試合をして削る量を決め、効いた技2〜3発に割り振って見せる。倒したら true */
async function scFight(A,t,i,b,ph,my){ const o=scGet(), first=!o.max, max=o.max||scHp(b), h0=o.max?o.hp:max, p=scPw(i), an=analyze(i,b), r=an.r, win=r.w===i, name=F_name(i), meta=m=>SC_META.includes(m[1])?1:0, ftx=(x,n)=>{ x=String(x||'').replace(/^Wikidataでの/,''); return [...x].length>n?[...x].slice(0,n-1).join('')+'…':x; }, tops=(k,f)=>[...(POOL[k]||[])].filter(m=>m[3]).sort((x,y)=>meta(x)-meta(y)||(f?f(x)-f(y):0)||y[4]-x[4]);
  const dmg=Math.max(1,Math.round(p*(win?2:Math.max(.2,Math.min(1,1-r.hp[1]/r.max[1]))))), h1=Math.max(0,h0-dmg), dead=h1<=0, nB=win||dead?3:2;
  const pick=(sd,k,n)=>{ const M=[], had=new Set(), add=(m,d)=>{ if(m&&m[3]&&!had.has(m[1])&&M.length<n){ had.add(m[1]); M.push([m,d||6]); } }; r.log.filter(l=>l.side===sd&&l.mv).sort((x,y)=>(y.d||0)-(x.d||0)).forEach(l=>add(l.mv,l.d)); tops(k).forEach(m=>add(m)); return M; };
  const mine=pick(0,i,nB).sort((x,y)=>x[1]-y[1]), foe=pick(1,b,3); if(!mine.length) mine.push([null,6]); const tot=mine.reduce((a,x)=>a+x[1]*(x===mine[mine.length-1]?1.6:1),0); let left=dmg, h=h0; const B=[]; mine.forEach((x,k)=>{ if(h<=0) return; const e=k===mine.length-1, d=e?left:Math.max(1,Math.round(dmg*x[1]/tot)); left-=d; h=Math.max(0,h-d); B.push({m:x[0],d,h,cr:e&&win}); });
  o.max=max; o.hp=h1; o.used.push([t,name,dmg]); const cnt=o.used.length; if(dead&&(!o.best||cnt<o.best)) o.best=cnt; scSet(o);
  const {q,wait}=A, me=q('.me'), pic=q('.me canvas'), bs=q('.bs'), mid=q('.mid'), bn=q('.bn'), nameB=scBn(), C=[...nameB], nb=C.length, cl=c=>/[ァ-ヶー]/.test(c)?1:/[ぁ-ん]/.test(c)?2:3, calm=SC_RM(); let cut=0;   // 長い名前は、字の種類の変わり目かまん中で2行に分けて大きく出す
  if(nb>7){ cut=Math.ceil(nb/2); let bd=nb*.2; for(let k=2;k<nb-1;k++) if((C[k-1]==='・'||cl(C[k-1])!==cl(C[k])&&C[k]!=='・')&&Math.abs(k-nb/2)<=bd){ bd=Math.abs(k-nb/2); cut=k; } }
  const ln=Math.max(2.6,cut?Math.max(cut,nb-cut):nb); bn.innerHTML=C.map((c,k)=>(cut&&k===cut?'<br>':'')+`<span>${esc(c)}</span>`).join(''); bn.style.fontSize=`min(${(92/ln).toFixed(1)}vw,${Math.round(620/ln)}px,${cut?10:19}vh)`; const L=[...bn.querySelectorAll('span')];
  const pose=h=>{ const d=1-h/max; q('.bs .hp i').style.width=(100-d*100)+'%'; L.forEach((e,k)=>{ e.style.transform=`translateY(${d*d*(k%3+1)*7}px) rotate(${(k%2?1:-1)*d*d*24}deg)`; }); }; pose(h0);
  // 味方の体力：実際の試合の残りまで、反撃のたびに同じ幅で減らす（数字は出さない）。負けた試合でも討伐したときは、最後の反撃を受けないので少し残る
  const meHp=q('.me .hp'), end=Math.max(0,Math.min(1,r.hp[0]/r.max[0])), hits=win?B.length-1:B.length, hurt=k=>{ meHp.firstChild.style.width=(100-(1-end)*100*Math.min(1,(k+1)/hits))+'%'; };
  // 戦闘力が駆け上がり、相手が現れる（その日の1戦目だけ、落ちてくる）
  q('.me .nm').textContent=name; meHp.style.opacity=1; const ct=scCount(A,q('.me .pw'),p,650,'戦闘力'); if(first) await ct; bs.style.opacity=1; const hpE=q('.bs .pw');
  if(first){ scSnd('go'); A.an(bs,[{transform:'translateY(-70vh) scale(2.4)'},{transform:'none'}],{duration:420,easing:'cubic-bezier(.7,0,1,.6)'}); await wait(410); if(!A.fast){ scSnd('big'); A.shake(18,520); A.flash(.6); try{ navigator.vibrate&&navigator.vibrate(120); }catch(_){} } const bf=tops(b,m=>/\d/.test(m[3])?0:1)[0]; if(bf&&!A.fast) mid.innerHTML=`<div class="ft">${esc(ftx(bf[3],30))}</div>`; await scCount(A,hpE,h0,700,'体力'); await wait(350); }
  else { hpE.innerHTML=`体力 <b>${scNum(h0)}</b>`; hpE.style.opacity=1; A.an(bs,[{transform:'translateY(-40vh)'},{transform:'none'}],{duration:260,easing:'cubic-bezier(.2,1.3,.4,1)'}); await ct; await wait(200); }
  // 弾：言葉が飛ぶ
  const shot=(W,from,to,N,col,sz)=>{ const P=from.getBoundingClientRect(), Q=to.getBoundingClientRect(); for(let y=0;y<N;y++){ const g=document.createElement('div'), z=sz+(y%3)*4; g.className='sh'; g.style.color=col; g.style.fontSize=z+'px'; g.textContent=W[y%W.length]; q('.stg').append(g); const ew=g.offsetWidth, x0=P.left+P.width/2-ew/2, y0=P.top+P.height/2-z/2, x1=Q.left+Q.width*(.1+.8*Math.random())-ew/2, y1=Q.top+Q.height*(.2+.6*Math.random())-z/2; g.style.opacity=0;
      g.animate([{transform:`translate(${x0}px,${y0}px) scale(.3)`,opacity:1},{transform:`translate(${(x0+x1)/2+(Math.random()-.5)*160}px,${(y0+y1)/2}px) scale(1.15) rotate(${(Math.random()-.5)*40}deg)`,opacity:1,offset:.55},{transform:`translate(${x1}px,${y1}px) scale(.9) rotate(${(Math.random()-.5)*60}deg)`,opacity:1,offset:.9},{transform:`translate(${x1}px,${y1}px) scale(1.8)`,opacity:0}],{duration:400,delay:y*(N>9?26:55),easing:'cubic-bezier(.4,0,.9,.7)'}).onfinish=()=>g.remove(); } };
  const ttl=(m,own)=>{ mid.innerHTML=`<div class="mv ${own?'a':'b'}">${esc(m?m[1].replace(/（.*）$/,''):'地道に殴る')}</div><div class="ft">${esc(ftx(m?String(m[0]==='K'?m[3].replace(/^[^：]*：/,''):m[3]||m[2]||''):name,36))}</div>`; A.an(mid.firstChild,[{transform:`translateX(${own?-60:60}vw) skewX(-18deg)`},{transform:'none'}],{duration:190,easing:'ease-out'}); scSnd('go'); };
  h=h0; for(let k=0;k<B.length&&!A.fast;k++){ const e=B[k], last=k===B.length-1, fin=last&&dead, m=e.m;
    if(fin){ mid.innerHTML=''; A.an(q('.dk'),[{opacity:0},{opacity:.72,offset:.2},{opacity:.72,offset:.85},{opacity:0}],1250); scSnd('heart'); await wait(620); scSnd('heart'); await wait(480); if(A.fast) break; }
    ttl(m,true); await wait(fin?560:380); if(A.fast) break; const W=m?scWords(m):[name], N=(m&&m[0]==='MULTI'?14:Math.max(W.length,4))+(fin?5:0); shot(W,pic,bn,N,'#ffe14d',(N>9?20:28)+(fin?8:0)); await wait(260); if(A.fast) break;
    const gap=pic.getBoundingClientRect().top-bn.getBoundingClientRect().bottom; A.an(pic,[{transform:'none'},{transform:'translateY(16px) scale(.94)',offset:.35},{transform:`translateY(${-gap*.9}px) scale(1.12) rotate(-6deg)`,offset:.75},{transform:'none'}],{duration:460,easing:'ease-in'}); await wait(340); if(A.fast) break;
    scSnd(fin||e.cr?'big':'hit'); A.shake(fin?24:e.cr?18:9,fin?600:340); A.flash(fin?1:e.cr?.7:.35); A.an(bn,[{transform:'none'},{transform:'translateY(-14px) scale(.93)'},{transform:'none'}],220); try{ navigator.vibrate&&navigator.vibrate(fin?160:e.cr?80:30); }catch(_){}
    A.el.querySelectorAll('.dm').forEach(x=>x.remove()); const D=document.createElement('div'); D.className='dm'+(e.cr?' cr':''); D.innerHTML=(e.cr?'<small>会心！</small>':'')+scNum(e.d); q('.stg').append(D); A.an(D,[{transform:'scale(2.2)',opacity:0},{transform:'none',opacity:1,offset:.16},{transform:'none',opacity:1,offset:.8},{transform:'translateY(-30px)',opacity:0}],{duration:fin?1100:last?1000:720,fill:'forwards'}); pose(e.h); scCount(A,hpE,e.h,300,'',h); h=e.h; if(fin){ await wait(420); break; } await wait(last&&e.cr?800:480); if(A.fast) break;
    // 相手の反撃。勝った言葉は最後に胸を張り、負けた言葉は最後の反撃で吹き飛ぶ
    if(last&&win){ mid.innerHTML=''; me.classList.add('cr'); scSnd('win'); A.an(me,[{transform:'none'},{transform:'translateY(-16px) scale(1.08)'},{transform:'none'}],{duration:340,iterations:2}); await wait(700); break; }
    const f=foe.length?foe[k%foe.length][0]:null; if(f){ ttl(f,false); await wait(240); shot(scWords(f),bn,pic,3,'#ff8a80',30); await wait(400); if(A.fast) break; } scSnd('hit'); A.shake(8,260); hurt(k);
    if(last){ await wait(260); A.an(me,[{transform:'none',filter:'none'},{transform:`translate(${(cnt%2?1:-1)*innerWidth*.6}px,50vh) rotate(${(cnt%2?1:-1)*140}deg)`,filter:'grayscale(1)'}],{duration:480,easing:'ease-in',fill:'forwards'}); await wait(420); } else { A.an(pic,[{transform:'none'},{transform:'translateY(14px) rotate(5deg)',filter:'brightness(.5)'},{transform:'none'}],260); await wait(260); } }
  if(!dead||my!==SCT){ A.close(); return dead; }
  // 討伐
  A.fast=calm; A.el.querySelectorAll('.sh,.dm').forEach(e=>e.remove()); mid.innerHTML=''; q('.sk').remove(); pose(h1); bs.style.opacity=1; bs.querySelector('.hp').style.visibility=hpE.style.visibility=meHp.style.visibility='hidden'; me.classList.add('cr'); scSnd('win'); if(calm) bn.style.opacity=.15; else{ L.forEach((e,k)=>e.animate([{transform:e.style.transform||'none'},{transform:`translate(${(k%2?1:-1)*(20+k*13)}px,110vh) rotate(${(k%2?1:-1)*(120+k*40)}deg)`}],{duration:900+k%3*160,delay:k*70,easing:'cubic-bezier(.5,0,.9,.6)',fill:'forwards'})); await wait(500); }
  scSnd('big'); A.shake(20,500); const st=document.createElement('div'); st.className='stamp'; st.style.transform='translate(-50%,-50%) rotate(-5deg)'; st.textContent='討伐！'; q('.stg').append(st);
  if(!calm){ st.animate([{transform:'translate(-50%,-50%) rotate(-5deg) scale(3)',opacity:0},{transform:'translate(-50%,-50%) rotate(-5deg)',opacity:1}],{duration:200,easing:'ease-in'}); me.animate([{transform:'none'},{transform:'translateY(-16px) scale(1.1)'},{transform:'none'}],{duration:420,iterations:3}); for(let z=0;z<30;z++){ const e=document.createElement('div'); e.className='tag'; e.style.cssText='position:absolute;left:0;top:0;margin:0;padding:2px 8px;font-size:12px;white-space:nowrap;pointer-events:none;transform:translateY(-99px)'; e.textContent=o.used[z%cnt][1]; q('.stg').append(e); const x=Math.random()*innerWidth-30; e.animate([{transform:`translate(${x}px,-60px) rotate(0)`},{transform:`translate(${x+(Math.random()-.5)*160}px,${innerHeight+60}px) rotate(${(Math.random()-.5)*900}deg)`}],{duration:1700+Math.random()*1300,delay:Math.random()*700}).onfinish=()=>e.remove(); } } await wait(1300);
  scStop(); scIdle('',ph); const sh=document.createElement('div'); sh.className='sheet'; sh.innerHTML=`<h3>${esc(nameB)}を、${cnt}語で討伐</h3><small>${o.best<cnt?`今日の最少は${o.best}語`:'今日の最少記録'}</small><ul class="sc-ls">${o.used.map((u,k)=>`<li><a href="#scan" data-k="${k}">${esc(u[1])}</a><span>${scNum(u[2])}</span></li>`).join('')}</ul><button type="button" class="btn big" id="scnx">もう一度挑む</button><button type="button" class="btn small" id="sccl">閉じる</button>`;
  A.el.append(sh); if(!calm) sh.animate([{transform:'translateY(100%)'},{transform:'none'}],{duration:320,easing:'cubic-bezier(.2,.9,.3,1)'}); $('#scnx').focus({preventScroll:true}); $('#sccl').onclick=()=>A.close();
  $('#scnx').onclick=()=>{ A.close(); scAgain(); if(ph){ scIdle('',true); $('#scan').scrollIntoView({block:'start'}); } else scCam(); };
  sh.querySelectorAll('[data-k]').forEach(a=>a.onclick=async ev=>{ ev.preventDefault(); const k=await loadTitle(o.used[+a.dataset.k][0]).catch(()=>-1); if(k<0) return; A.close(); MODE=null; ORIG={k:'scan'}; startBattle([k,b]); }); return true; }
const F_name=i=>F[i][0];
/* 写真から読む（カメラが使えないとき）：写っている言葉をならべて、選んでもらう */
async function scPhoto(f){ const my=++SCT, el=$('#scan'); el.innerHTML=scHead()+'<div class="sc-msg" aria-live="polite">読み取っています… <span id="scpr"></span></div>'; const m=el.querySelector('.sc-msg');
  try{ const [im]=await Promise.all([createImageBitmap(f),scLib()]), z=Math.min(1,1600/Math.max(im.width,im.height)), F=document.createElement('canvas'), S=document.createElement('canvas'); F._ph=true; F.width=Math.round(im.width*z); F.height=Math.round(im.height*z); const y=Math.min(1,960/Math.max(F.width,F.height)); S.width=Math.max(64,Math.round(F.width*y/32)*32); S.height=Math.max(64,Math.round(F.height*y/32)*32);
    const fx=F.getContext('2d',{willReadFrequently:true}), sx=S.getContext('2d',{willReadFrequently:true}); fx.drawImage(im,0,0,F.width,F.height); sx.imageSmoothingQuality='high'; sx.drawImage(F,0,0,S.width,S.height); const a=fx.getImageData(0,0,F.width,F.height).data, s=sx.getImageData(0,0,S.width,S.height).data;
    const r=await scAsk({type:'read',all:true,full:a,W:F.width,H:F.height,small:s,w:S.width,h:S.height},[a.buffer,s.buffer]); if(my!==SCT) return; const W=[], had=new Set(); for(const l of r.all) for(const w of l.words) if(w.p>.5&&!had.has(w.k)){ had.add(w.k); W.push(w); }
    if(!W.length){ scIdle('記事になる言葉が見つかりません。文字を大きく写して、もう一度試してください',true); return; }
    m.textContent='かざす言葉を選んでください'; m.insertAdjacentHTML('afterend','<div class="sc-ws">'+W.slice(0,40).map((w,i)=>`<a href="#scan" data-w="${i}">${esc(w.w)}</a>`).join('')+'</div><div><button type="button" class="btn small" id="scx">閉じる</button></div>'); $('#scx').onclick=()=>{ scStop(); scIdle('',true); };
    el.querySelectorAll('[data-w]').forEach(x=>x.onclick=async e=>{ e.preventDefault(); const w=W[+x.dataset.w], t=await scAsk({type:'title',k:w.k}).catch(()=>null); if(!t||t.title===null){ x.remove(); return; } x.style.pointerEvents='none'; x.style.opacity=.4; await scPick(w,t.title,F,my); }); }
  catch(_){ if(my===SCT) scIdle('読み取れませんでした。もう一度試してください',true); } }
document.addEventListener('visibilitychange',()=>{ if(document.hidden&&SCS){ const on=!!$('#scan video'); scStop(); if(on) scIdle(); } });
if(window.HK_ORIGIN){ const e=$('#scan'); if(e) e.hidden=true; } else scIdle();   // よそのサイトに載せた版（PLiCy）では、部品を読み込めないので出さない""")

# ---- 210. スキャンを軸に、トップを組み直す。拾った言葉を残して、ほかの遊びにつなぐ（2026-12-27 試作。作者が「拾った言葉でつなぐ」形を選んだ）
#   ・並び：スキャン → 今日の一戦 → 拾った言葉（推し・図鑑・称号もここ）→ 自由対戦・王座戦 → ほかの遊び方
#   ・拾った言葉：かざして1戦した言葉を、この端末に残す（hk-words。新しい順に500語まで）。言葉は強くならない（同じ組み合わせなら同じ結果のまま）
#       選ぶと、自由対戦・王座戦・推しに出せる。自由対戦の記事名の欄でも、入力の前に候補として出す
#   ・1語で削れる量に上限（体力の3分の1）を付ける形も試したが、「理不尽」との作者の判断で外した（2026-12-27）
#   ・「最少の語数」は、強い言葉を書いた人ほど有利なので目立たせない。代わりに、その挑戦で新しく拾った言葉の数を出す
#   ・「写真で読み取る」は初めから出す（カメラを使えない画面・パソコンのため）
#   ・よそのサイトに載せた版（PLiCy）はスキャンが動かないので、図鑑などの記録だけを、今までどおりページの下に出す
rep('<p class="sub">Wikipediaの記事が、事実だけで殴り合う。</p>', '<p class="sub">身のまわりの言葉で、百科の大物に挑む。</p>')
rep('  <section id="oshi" class="card" hidden aria-live="polite"></section>\n', '')
rep('    <div class="record" id="record"></div>\n', '')
_su = s.index('  <section id="setup" class="card"')
s = s[:_su] + '  <section id="words" class="card"><div id="wdbox"></div><div class="record" id="record"></div></section>\n\n  <section id="oshi" class="card" hidden aria-live="polite"></section>\n\n' + s[_su:]
_th = '  <details class="more"><summary><b>王座戦</b><small>いまの王者に挑み、勝てば王座を奪う</small></summary>\n  <section id="throne" class="card" hidden aria-live="polite"></section>\n  </details>\n'
rep(_th, '')
rep('  <div class="morebox"><h2 class="moreh">ほかの遊び方</h2>\n', '  <div class="morebox thbox">\n' + _th + '  </div>\n\n  <div class="morebox"><h2 class="moreh">ほかの遊び方</h2>\n')
rep("\n</style>\n</head>", r"""
#words{padding:16px;display:flex;flex-direction:column;gap:14px}#words #wdbox{display:flex;flex-direction:column;gap:10px}#words #wdbox:empty{display:none}#words .cols{margin-top:6px}
.wd-ls a[aria-pressed=true]{background:var(--hl);color:var(--hl-ink);text-decoration:none;border-radius:2px;padding:0 4px}
.wd-act{display:flex;flex-direction:column;gap:8px;border-top:1px solid var(--line);padding-top:10px}.wd-act>b{font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}.wd-act>small{font-size:12px;color:var(--muted)}
.wd-act .two{display:grid;grid-template-columns:1fr 1fr;gap:8px}.wd-act .reads{margin:0}
.wd-f{display:flex;gap:8px;flex-wrap:wrap}
</style>
</head>""")
# 拾った言葉を残す
rep("o.used.push([t,name,dmg]);", "o.used.push([t,name,dmg]); const isNew=wdAdd(t,name); if(isNew) o.nw=(o.nw||0)+1;")
rep("scSet({...o,max:0,hp:0,used:[]})", "scSet({...o,max:0,hp:0,used:[],nw:0})")
rep("${u}語で討伐${o.best<u?`（今日の最少は${o.best}語）`:''}", "${u}語で討伐${o.nw?`・新しく拾った言葉${o.nw}語`:''}")
rep("<small>${o.best<cnt?`今日の最少は${o.best}語`:'今日の最少記録'}</small>", "<small>${o.nw?`新しく拾った言葉 ${o.nw}語`:'どれも前に拾った言葉'}</small>")
rep("""id="scnx">もう一度挑む</button><button type="button" class="btn small" id="sccl">閉じる</button>`;""", """id="scnx">もう一度挑む</button><button type="button" class="btn" id="scwd">拾った言葉を見る</button><button type="button" class="btn small" id="sccl">閉じる</button>`;""")
rep("$('#sccl').onclick=()=>A.close();", "$('#sccl').onclick=()=>A.close(); $('#scwd').onclick=()=>{ A.close(); $('#words').scrollIntoView({block:'start'}); };")
# 写真の読み取りを初めから出す
rep("function scIdle(msg,photo){ const el=$('#scan');", "function scIdle(msg){ const photo=true, el=$('#scan');")
rep("""accept="image/*" hidden></div>':SCW?'':'<div""", """accept="image/*" hidden></div>':'')+(SCW?'':'<div""")
# 自由対戦の欄：入力する前に、拾った言葉を候補に出す
rep("dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>liftInput(inp));", "dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>{ liftInput(inp); setTimeout(()=>{ if(inp.value.trim()||document.activeElement!==inp) return; const L=wdList().slice(0,8).map(x=>x[0]).filter(t=>t!==champTitle()&&!(sel[1-side]!==null&&F[sel[1-side]][1]===t)); if(L.length){ OPT=new Set(L); showSugg(inp,dl,L); } },0); });")
rep("let SCS=null, SCA=null,", r"""/* ---------- 拾った言葉（この端末だけ。hk-words = {記事名:[表示名, 初めて拾った日, 最後に拾った時刻]}） ---------- */
const WD_KEY='hk-words', WD_MAX=500; let WDSEL='', WDCLR=false;
const wdGet=()=>{ try{ const o=JSON.parse(localStorage.getItem(WD_KEY)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const wdList=()=>Object.entries(wdGet()).filter(e=>Array.isArray(e[1])).sort((a,b)=>(b[1][2]||0)-(a[1][2]||0));
// 初めて拾った言葉なら true
function wdAdd(t,nm){ const o=wdGet(), nw=!Object.prototype.hasOwnProperty.call(o,t); o[t]=[nm,nw?jstDay():o[t][1],Date.now()]; const ks=Object.keys(o); if(ks.length>WD_MAX){ ks.sort((a,b)=>(o[a][2]||0)-(o[b][2]||0)); for(const k of ks.slice(0,ks.length-WD_MAX)) delete o[k]; } try{ localStorage.setItem(WD_KEY,JSON.stringify(o)); }catch(_){} wdDraw(); return nw; }
const wdLinks=L=>`<div class="sc-ws wd-ls">${L.map(([t,x])=>`<a href="#words" role="button" data-wd="${esc(t)}" aria-pressed="${t===WDSEL}">${esc(x[0])}</a>`).join('')}</div>`;
function wdDraw(){ const el=$('#wdbox'); if(!el||window.HK_ORIGIN) return; const L=wdList(), n=L.length, one=L.find(e=>e[0]===WDSEL), top=L.slice(0,12); if(one&&!top.includes(one)) top.unshift(one);
  el.innerHTML=`<div class="sechead"><h2>拾った言葉</h2><span>${n?`${n}語　選んで戦わせる`:'かざした言葉が、ここに残る'}</span></div>${n?wdLinks(top):''}${one?`<div class="wd-act"><b>${esc(one[1][0])}</b><small>${esc(String(one[1][1]).replace(/^(\d+)-0?(\d+)-0?(\d+)$/,'$1/$2/$3'))} に拾った</small>
    <div class="two"><button type="button" class="btn" id="wdfr">自由対戦に出す</button><button type="button" class="btn" id="wdth">王座に挑む</button></div><div><button type="button" class="btn small" id="wdos">推しにする</button></div><div class="fsub" id="wdmsg" aria-live="polite"></div>
    <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(one[0])}" target="_blank" rel="noopener">${esc(one[1][0])} ↗</a></div></div>`:''}${n>top.length?'<div><button type="button" class="btn small" id="wdall">すべて見る</button></div>':n?'<div><button type="button" class="btn small" id="wdall">整理する</button></div>':''}`;
  wdBind(el); if($('#wdall')) $('#wdall').onclick=wdOpen; if(!one) return; const t=one[0], say=x=>{ const m=$('#wdmsg'); if(m) m.textContent=x; };
  const use=async f=>{ say('読み込んでいます…'); let i=-1; try{ i=await loadTitle(t); }catch(_){ return say('読み込めませんでした。もう一度押してください'); } if(i<0||BLOCK.has(i)) return say('この記事は、いまは出せません'); say(''); f(i); };
  $('#wdfr').onclick=()=>use(async i=>{ if(isChamp(i)) return say('いまの王者なので、自由対戦には出せません'); sel[0]=i; streak={idx:null,n:0}; if(!pickOK(1)||sel[1]===i) sel[1]=await rnd([i]); renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); });
  $('#wdth').onclick=()=>{ if(!THRONE) return say('王座戦を読み込めていません。少し待ってから押してください'); if(champTitle()===t) return say('いまの王者です'); say(''); goThrone(t); };
  $('#wdos').onclick=()=>use(i=>oshiSet(i)); }
function wdBind(el,after){ el.querySelectorAll('[data-wd]').forEach(a=>a.onclick=e=>{ e.preventDefault(); WDSEL=after||WDSEL!==a.dataset.wd?a.dataset.wd:''; wdDraw(); if(after) after(); }); }
function wdOpen(){ let dl=$('#wddlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='wddlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','拾った言葉'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const L=wdList(), one=L.find(e=>e[0]===WDSEL); dl.innerHTML=`<div class="dexh"><h2>拾った言葉</h2><button type="button" class="btn small" id="wdx">閉じる</button></div><div class="dexsum"><b>${L.length}</b>語</div>${wdLinks(L)}<div class="wd-f" style="margin-top:16px">${one?`<button type="button" class="btn small" id="wd1">選んだ言葉を消す</button>`:''}<button type="button" class="btn small" id="wdcl">${WDCLR?'本当にすべて消す':'すべて消す'}</button></div>`;
  wdBind(dl,()=>{ WDCLR=false; dl.close(); $('#words').scrollIntoView({block:'start'}); }); $('#wdx').onclick=()=>{ WDCLR=false; dl.close(); };
  if($('#wd1')) $('#wd1').onclick=()=>{ const o=wdGet(); delete o[WDSEL]; WDSEL=''; wdPut(o); wdDraw(); Object.keys(o).length?wdOpen():dl.close(); };
  $('#wdcl').onclick=()=>{ if(!WDCLR){ WDCLR=true; $('#wdcl').textContent='本当にすべて消す'; return; } WDCLR=false; WDSEL=''; wdPut({}); wdDraw(); dl.close(); }; if(!dl.open) dl.showModal(); }
const wdPut=o=>{ try{ localStorage.setItem(WD_KEY,JSON.stringify(o)); }catch(_){} };
// PLiCy の版：スキャンが動かないので、記録だけを今までどおりページの下に出す
if(window.HK_ORIGIN){ const w=$('#words'), f=$('footer'), p=$('.sub'), o=$('#oshi'), r=$('#setup'); if(w&&f) f.before(w); if(o&&r) r.after(o); if(p) p.textContent='Wikipediaの記事が、事実だけで殴り合う。'; } else wdDraw();
let SCS=null, SCA=null,""")

# ---- 211. スキャンの主役を「文字」から「モノ」にする（2026-12-27 試作。作者が、Cloudflare の画像AIで見分ける形を選んだ）
#   ・撮った写真1枚を /api/see に送り、写っているモノの名前（具体的な順に6つまで）をもらう。辞書を前から引いて、最初に当たった記事で1戦する
#   ・ねらい：強い言葉を紙に書くより、モノを探して写すほうが得で楽しい形にする。紙に書いた文字・画面に出した写真・人は受け付けない
#   ・文字の読み取りは「文字を読む」に残す（画像AIの無料枠を使い切った日と、写真を送りたくない人のため）
rep('<p class="sub">身のまわりの言葉で、百科の大物に挑む。</p>', '<p class="sub">身のまわりのモノで、百科の大物に挑む。</p>')
rep("\n</style>\n</head>", r"""
.sc-cam.ob{aspect-ratio:1}.sc-cam.ob::before,.sc-cam.ob::after{display:none}.sc-cam.ob video{width:100%;height:100%;object-fit:cover}
.sc-cam.ob.on::before{display:block;top:0;height:3px;background:#ffe14d;box-shadow:0 0 14px 4px #ffe14d;animation:scan 1.1s ease-in-out infinite alternate}@keyframes scan{to{top:calc(100% - 3px)}}
#scan .btn.big:disabled{opacity:.45}
@media (prefers-reduced-motion: reduce){.sc-cam.ob.on::before{animation:none}}
</style>
</head>""")
rep("<h2>スキャン</h2><span>書いてある言葉で、大物を削り倒す</span>", "<h2>スキャン</h2><span>身のまわりのモノで、大物を削り倒す</span>")
rep("""+(photo?'<div><button type="button" class="btn small" id="scph">写真で読み取る</button><input type="file" id="scfile" accept="image/*" hidden></div>':'')+(SCW?'':'<div class="sc-msg">はじめの1回だけ、読み取りの部品を約10MB読み込みます</div>');""",
    """+`<div class="wd-f"><button type="button" class="btn small" id="scob">写真を選ぶ</button><input type="file" id="scobf" accept="image/*" hidden><button type="button" class="btn small" id="sctm">文字を読む</button>${photo?'<button type="button" class="btn small" id="scph">写真の文字を読む</button><input type="file" id="scfile" accept="image/*" hidden>':''}</div><div class="sc-msg">写真は画像AIへ送って見分けます（保存なし）</div>`;
  $('#sctm').onclick=()=>{ if(scDone()) scAgain(); SCM='tx'; scCam(); }; $('#scob').onclick=()=>{ if(scDone()) scAgain(); scAudio(); $('#scobf').click(); }; $('#scobf').onchange=e=>{ const f=e.target.files[0]; if(f) scObFile(f); };""")
rep("function scIdle(msg){ const photo=true, el=$('#scan');", "function scIdle(msg,photo){ photo=photo&&SCM==='tx'; const el=$('#scan');")
rep("$('#scopen').onclick=()=>{ if(scDone()) scAgain(); scCam(); };", "$('#scopen').onclick=()=>{ if(scDone()) scAgain(); scSee(); };")
rep("else scCam(); };\n  sh.query", "else if(SCM==='ob') scSee(); else scCam(); };\n  sh.query")
rep("id=\"sctx\">準備しています… <span", "id=\"sctx\">準備しています（はじめの1回は約10MB）… <span")
rep("許可するか、写真で読み取ってください", "許可するか、写真から読み取ってください")
rep("使えません。写真で読み取るか、", "使えません。写真から読み取るか、")
# 1戦に入る所：モノのときは、撮った写真をそのまま出す
rep("if(t===scBoss()) return say('それは本日の相手です。ほかの言葉をかざしてください');", "const ob=!!w.pic, nx=ob?'ほかのモノを写してください':'ほかの言葉をかざしてください'; if(t===scBoss()) return say('それは本日の相手です。'+nx);")
rep("return say(`「${w.w}」はもう使いました。ほかの言葉をかざしてください`);", "return say(`「${w.w}」はもう使いました。${nx}`);")
rep("pic=scCrop(F,w.q); scBeep();", "pic=w.pic||scCrop(F,w.q); scBeep();")
rep("'読み込めませんでした。もう一度かざしてください'); }", "ob?'読み込めませんでした。もう一度撮ってください':'読み込めませんでした。もう一度かざしてください'); }")
rep("tx.textContent=cam?'次をかざしてください'", "tx.textContent=ob?'次のモノを写してください':cam?'次をかざしてください'")
rep("/* 印刷された文字を切り抜く", r"""/* モノを見分ける：まん中の正方形を1枚撮って画像AIに送り、返ってきた名前の記事で1戦する。写真はどこにも残さない */
const SC_OB='モノを大きく写して、撮ってください', SC_NO={paper:'紙の文字ではなく、モノを写してください',screen:'画面ではなく、実物を写してください',person:'人は対象外です。モノを写してください',none:'見分けられませんでした。明るい所で、大きく写してください'};
const scSq=(src,w,h)=>{ const z=Math.min(w,h), c=document.createElement('canvas'), x=c.getContext('2d'); c.width=c.height=512; x.imageSmoothingQuality='high'; x.drawImage(src,(w-z)/2,(h-z)/2,z,z,0,0,512,512); return c; };
// 写真 → {w:名前, k, title:記事名} か、{say:伝える言葉, off:今日はもう使えない}
async function scName(c,n){ let d, st=0; const ac=new AbortController(), tm=setTimeout(()=>ac.abort(),n?14000:7000);   // たまに返事が止まる（約100回に2回）ので、7秒で一度だけ頼み直す
  try{ const r=await fetch(API+'/api/see',{method:'POST',signal:ac.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId()})}); st=r.status; d=await r.json(); }catch(_){ if(!n&&ac.signal.aborted) return scName(c,1); return {say:'つながりませんでした。もう一度撮ってください'}; } finally{ clearTimeout(tm); }
  if(st===429||d.error==='off') return {off:true,say:'今日はモノを見分けられる回数を使い切りました。「文字を読む」で続けられます'}; if(st!==200) return {say:'見分けられませんでした。もう一度撮ってください'};
  if(d.kind!=='thing'||!d.names.length) return {say:SC_NO[d.kind]||SC_NO.none};
  try{ const r=await scAsk({type:'names',names:d.names,base:new URL('./',location.href).href.replace(/[?#].*$/,'')}); return r.title===null?{say:`「${d.names[0]}」の記事が見つかりません。ほかのモノを写してください`}:r; }catch(_){ return {say:'つながりませんでした。もう一度撮ってください'}; } }
async function scSee(){ scAudio(); SCM='ob'; const el=$('#scan'), my=++SCT;
  el.innerHTML=scHead()+'<div class="sc-cam ob"><video playsinline muted autoplay></video></div><div class="sc-txt" id="sctx" aria-live="polite">準備しています…</div><button type="button" class="btn big" id="scsh" disabled>撮る</button><div><button type="button" class="btn small" id="scx">閉じる</button></div>';
  $('#scx').onclick=()=>{ scStop(); scIdle(); }; const v=el.querySelector('video'), cam=el.querySelector('.sc-cam'), tx=$('#sctx'), b=$('#scsh'); el.scrollIntoView({block:'start'});
  try{ if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) throw new Error('none');
    if(!SCS||!SCS.getTracks().some(t=>t.readyState==='live')){ const st=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:960}}}); if(my!==SCT){ st.getTracks().forEach(t=>t.stop()); return; } SCS=st; }
    v.srcObject=SCS; await v.play().catch(()=>{}); while(my===SCT&&!v.videoWidth) await scWait(50); }
  catch(e){ if(my!==SCT) return; scStop(); scIdle(e&&e.name==='NotAllowedError'?'カメラが使えませんでした。ブラウザの設定で許可するか、写真を選んでください':'このブラウザではカメラが使えません。写真を選ぶか、SafariやChromeで開いてください'); return; }
  if(my!==SCT) return; loadTitle(scBoss()).catch(()=>{}); tx.textContent=SC_OB; b.disabled=false;
  b.onclick=async()=>{ if(b.disabled) return; b.disabled=true; scAudio(); const c=scSq(v,v.videoWidth,v.videoHeight); v.pause(); cam.classList.add('on'); tx.textContent='見分けています…';
    const r=await scName(c); if(my!==SCT) return; cam.classList.remove('on');
    if(r.say){ if(r.off){ scStop(); scIdle(r.say); return; } tx.textContent=r.say; } else { tx.textContent=r.w; if(await scPick({w:r.w,k:r.k,pic:c},r.title,c,my)) return; }
    if(my!==SCT) return; v.play().catch(()=>{}); b.disabled=false; }; }
async function scObFile(f){ SCM='ob'; const my=++SCT, el=$('#scan'); el.innerHTML=scHead()+'<div class="sc-msg" aria-live="polite">見分けています…</div>';
  try{ const im=await createImageBitmap(f), c=scSq(im,im.width,im.height); c._ph=true; const r=await scName(c); if(my!==SCT) return; if(r.say) return scIdle(r.say); if(await scPick({w:r.w,k:r.k,pic:c},r.title,c,my)) return; if(my===SCT) scIdle($('#scan .sc-msg')?esc($('#scan .sc-msg').textContent):''); }
  catch(_){ if(my===SCT) scIdle('写真を開けませんでした。別の写真を選んでください'); } }
/* 印刷された文字を切り抜く""")
rep("new Worker('lib/ocr/worker.mjs?v='+VER,", "new Worker('lib/ocr/worker.mjs?v='+VER+'&w=3',")   # worker.mjs を直したら w を増やす（前に来た人の端末に、古いものが残るため）
rep("let SCS=null, SCA=null,", "let SCM='ob', SCS=null, SCA=null,")   # SCM：ob＝モノを見分ける、tx＝文字を読む

# ---- 212. スキャンの表示を、言葉からモノに合わせる（2026-12-27 試作）
#   ・「拾った言葉」→「見つけたモノ」。1つの記事が1種類なので、数は「語」ではなく「種類」で数える（猫や建物も写せるので「個」にしない）
#   ・文字を読んで出した記事も、同じ一覧に入れる。端末に残す場所（hk-words）は変えない
rep("<h2>拾った言葉</h2><span>${n?`${n}語　選んで戦わせる`:'かざした言葉が、ここに残る'}</span>", "<h2>見つけたモノ</h2><span>${n?`${n}種類　選んで戦わせる`:'撮ったモノが、ここに残る'}</span>")
rep("'$1/$2/$3'))} に拾った</small>", "'$1/$2/$3'))} に見つけた</small>")
rep("dl.setAttribute('aria-label','拾った言葉')", "dl.setAttribute('aria-label','見つけたモノ')")
rep('<div class="dexh"><h2>拾った言葉</h2>', '<div class="dexh"><h2>見つけたモノ</h2>')
rep('<b>${L.length}</b>語</div>', '<b>${L.length}</b>種類</div>')
rep('id="wd1">選んだ言葉を消す<', 'id="wd1">選んだモノを消す<')
rep("${u}語で討伐${o.nw?`・新しく拾った言葉${o.nw}語`:''}", "${u}種類で討伐${o.nw?`・新しく見つけたモノ${o.nw}種類`:''}")
rep("　${o.used.length}語</span>", "　${o.used.length}種類</span>")
rep("を、${cnt}語で討伐</h3><small>${o.nw?`新しく拾った言葉 ${o.nw}語`:'どれも前に拾った言葉'}</small>", "を、${cnt}種類で討伐</h3><small>${o.nw?`新しく見つけたモノ ${o.nw}種類`:'どれも前に見つけたモノ'}</small>")
rep('id="scwd">拾った言葉を見る<', 'id="scwd">見つけたモノを見る<')
rep('aria-label="読み取った言葉の体力"', 'aria-label="味方の体力"')
# ---- 213. 撮ったモノを主役に、ゲーム全体を組み直す（2026-12-27 試作。作者の依頼「スキャン前提でゲームの構成見直し案を考えてプレビューに出して」）
#   残す：スキャン／王座戦（撮ったモノで挑む）／今日の一戦。まとめる：自由対戦・都道府県・ダークホース・記録は「ほかの遊び方」へ
#   外す：百科ダンジョン・見つける（仲間さがし・代表戦）。画面から隠すだけで、仕組みもデータも残す（id="offs" の hidden を外せば戻る）。推しは、もう決めている人にだけ出す
#   ・モノ図鑑：撮ったモノを、小さな写真つきで端末に残す（hk-mono = {記事名:写真}。新しい順に200枚まで）。記事と「撮った証し」は hk-words の4つ目に入れる。文字を読んで出した記事は、大物とは戦えるが図鑑には入らない
#   ・さがしもの：身近なモノを日替わりで3つ。撮って見つけると、大物を3,000だけ余分に削る（強い言葉を弱めるのではなく、撮った人の得を増やす）
#   ・PLiCy に載せた版はスキャンが動かないので、今までの並びと、記事名で挑む形のまま
def cut(a, b):   # a から b の手前までを取り出して消す
    global s
    assert s.count(a) == 1, a
    i = s.index(a); j = s.index(b, i); x = s[i:j]; s = s[:i] + s[j:]; return x
cut('  <section id="words" class="card">', '  <section id="oshi"')
cut('  <section id="oshi" class="card"', '  <section id="setup"')
setup = cut('  <section id="setup" class="card"', '  <section id="ring"').rstrip() + '\n'
cut('  <div class="morebox thbox">', '  <div class="morebox"><h2 class="moreh">')
cut('  <section id="scan" class="card"></section>', '  <section id="today"')
rep('  <section id="today" class="card tdload">', """  <section id="scan" class="card"></section>

  <section id="words" class="card"><div id="wdbox"></div></section>

  <section id="throne" class="card" hidden aria-live="polite"></section>

  <section id="today" class="card tdload">""")
rep('<h2 class="moreh">ほかの遊び方</h2>\n', '<h2 class="moreh">ほかの遊び方</h2>\n  <details class="more" id="setupx"><summary><b>自由対戦</b><small>好きな2記事を選んで戦わせる</small></summary>\n' + setup + '  </details>\n')
rep("""  <details class="more"><summary><b>百科ダンジョン</b>""", """  <details class="more" id="recx"><summary><b>あなたの記録</b><small>技図鑑・選手図鑑・称号</small></summary>
  <section class="card" style="padding:16px"><div class="record" id="record"></div></section>
  <section id="oshi" class="card" hidden aria-live="polite"></section>
  </details>
  <div id="offs" hidden>
  <details class="more"><summary><b>百科ダンジョン</b>""")
i = s.index('id="mineopen"'); j = s.index('</details></div>', i); s = s[:j] + '</details></div></div>' + s[j + len('</details></div>'):]
rep("\n</style>\n</head>", r"""
.mn-g{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px 8px}.mn-g a{display:block;color:inherit;text-decoration:none;font-size:12px;line-height:1.35;text-align:center;overflow-wrap:anywhere;cursor:pointer}
.mn-g .ph{display:block;aspect-ratio:1;border:2px solid var(--ink);border-radius:6px;overflow:hidden;background:var(--paper);margin-bottom:4px}.mn-g img,.wd-top img{display:block;width:100%;height:100%;object-fit:cover}
.mn-g .ph i,.wd-top .ph i{display:flex;height:100%;align-items:center;justify-content:center;font-style:normal;font-family:var(--f-display);font-size:26px}
.mn-g a[aria-pressed=true] .ph{outline:4px solid var(--hl);outline-offset:0}.mn-g a[aria-pressed=true]{font-weight:700}
.mn-g span.t{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}
.mn-bar{height:8px;border:2px solid var(--ink);border-radius:3px;overflow:hidden;background:var(--paper)}.mn-bar i{display:block;height:100%;background:var(--hl)}
.wd-top{display:flex;gap:12px;align-items:center}.wd-top .ph{flex:none;width:88px;height:88px;border:2px solid var(--ink);border-radius:6px;overflow:hidden}.wd-top b{display:block;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}.wd-top small{font-size:12px;color:var(--muted)}
.sc-boss .sc-sg{font-size:14px;color:inherit;border-top:1px solid var(--line);margin-top:8px;padding-top:8px;display:flex;flex-wrap:wrap;gap:2px 12px;align-items:baseline}.sc-sg small{flex-basis:100%}.sc-sg em{font-style:normal;font-weight:700}.sc-sg em.on{color:var(--muted);font-weight:400}.sc-sg em.on::before{content:'✓ '}
.sca .me .sgf{font-size:14px;font-weight:700;color:#ffe14d}
#throne .mn-g{display:flex;overflow-x:auto;padding:4px;margin:0 -4px}#throne .mn-g a{flex:0 0 72px}#throne #chf.mn{display:flex;flex-direction:column;gap:10px;align-items:stretch}#throne #chf.mn,#chf.mn>*{min-width:0;max-width:100%}#throne #chf.mn>*{flex:none;width:auto}#throne #chp .mn-g{margin:0;padding:4px}#throne #chf [hidden]{display:none}
</style>
</head>""")
# --- モノ図鑑
i = s.index("const wdLinks=L=>"); j = s.index("const wdPut=o=>", i)
s = s[:i] + r"""/* モノ図鑑：撮ったモノだけを並べる（hk-words の4つ目に、サーバーが付けた「撮った証し」がある記事）。写真は hk-mono に小さくして残す */
const MN_KEY='hk-mono', MN_MAX=200, MN_GOAL=[10,30,50,100,200,300,500];
const mnGet=()=>{ try{ const o=JSON.parse(localStorage.getItem(MN_KEY)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const mnProof=t=>{ const x=wdGet()[t]; return Array.isArray(x)&&typeof x[3]==='string'?x[3]:''; }, mnList=()=>wdList().filter(e=>e[1][3]);
function mnSave(o){ const W=wdGet(), at=t=>W[t]?W[t][2]||0:0, ks=Object.keys(o).filter(t=>W[t]).sort((a,b)=>at(b)-at(a)); let n=Math.min(MN_MAX,ks.length);
  for(;;){ try{ localStorage.setItem(MN_KEY,JSON.stringify(Object.fromEntries(ks.slice(0,n).map(t=>[t,o[t]])))); return; }catch(_){ if(!n) return; n=n>>1; } } }   // 端末の空きが足りなければ、古い写真から減らす
function mnPut(t,c){ try{ const k=document.createElement('canvas'); k.width=k.height=128; const x=k.getContext('2d'); x.imageSmoothingQuality='high'; x.drawImage(c,0,0,128,128); mnSave({...mnGet(),[t]:k.toDataURL('image/jpeg',.7)}); }catch(_){} }
const mnPic=(P,t,nm)=>`<span class="ph">${/^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(P[t]||'')?`<img src="${P[t]}" alt="">`:`<i>${esc([...nm][0]||'')}</i>`}</span>`;
const mnGrid=(L,on)=>{ const P=mnGet(); return `<div class="mn-g">${L.map(([t,x])=>`<a href="#words" role="button" data-wd="${esc(t)}" aria-pressed="${t===on}">${mnPic(P,t,x[0])}<span class="t">${esc(x[0])}</span></a>`).join('')}</div>`; };
function wdDraw(){ const el=$('#wdbox'); if(!el||window.HK_ORIGIN) return; thPick(); const L=mnList(), n=L.length, one=L.find(e=>e[0]===WDSEL), top=L.slice(0,8), g=MN_GOAL.find(x=>x>n); if(one&&!top.includes(one)) top.splice(top.length-1,1,one);
  el.innerHTML=`<div class="sechead"><h2>モノ図鑑</h2><span>${n?`${n}種類${g?`　${g}種類まで、あと${g-n}`:''}`:'撮ったモノが、写真つきでここに残る'}</span></div>${n&&g?`<div class="mn-bar" aria-hidden="true"><i style="width:${n/g*100}%"></i></div>`:''}${n?mnGrid(top,WDSEL):''}${one?`<div class="wd-act"><div class="wd-top">${mnPic(mnGet(),one[0],one[1][0])}<div><b>${esc(one[1][0])}</b><small>${esc(String(one[1][1]).replace(/^(\d+)-0?(\d+)-0?(\d+)$/,'$1/$2/$3'))} に見つけた</small></div></div>
    <div class="two"><button type="button" class="btn" id="wdth">王座に挑む</button><button type="button" class="btn" id="wdfr">自由対戦に出す</button></div><div class="fsub" id="wdmsg" aria-live="polite"></div>
    <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(one[0])}" target="_blank" rel="noopener">${esc(one[1][0])} ↗</a></div></div>`:''}${n?`<div><button type="button" class="btn small" id="wdall">${n>top.length?'すべて見る':'整理する'}</button></div>`:''}`;
  wdBind(el); if($('#wdall')) $('#wdall').onclick=wdOpen; if(!one) return; const t=one[0], say=x=>{ const m=$('#wdmsg'); if(m) m.textContent=x; };
  const use=async f=>{ say('読み込んでいます…'); let i=-1; try{ i=await loadTitle(t); }catch(_){ return say('読み込めませんでした。もう一度押してください'); } if(i<0||BLOCK.has(i)) return say('この記事は、いまは出せません'); say(''); f(i); };
  $('#wdfr').onclick=()=>use(async i=>{ if(isChamp(i)) return say('いまの王者なので、自由対戦には出せません'); sel[0]=i; streak={idx:null,n:0}; if(!pickOK(1)||sel[1]===i) sel[1]=await rnd([i]); renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); });
  $('#wdth').onclick=()=>{ if(!THRONE) return say('王座戦を読み込めていません。少し待ってから押してください'); if(champTitle()===t) return say('いまの王者です'); say(''); goThrone(t); }; }
function wdBind(el,after){ el.querySelectorAll('[data-wd]').forEach(a=>a.onclick=e=>{ e.preventDefault(); WDSEL=after||WDSEL!==a.dataset.wd?a.dataset.wd:''; wdDraw(); if(after) after(); }); }
function wdOpen(){ let dl=$('#wddlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='wddlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','モノ図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const L=mnList(), one=L.find(e=>e[0]===WDSEL); dl.innerHTML=`<div class="dexh"><h2>モノ図鑑</h2><button type="button" class="btn small" id="wdx">閉じる</button></div><div class="dexsum"><b>${L.length}</b>種類</div>${mnGrid(L,WDSEL)}<div class="wd-f" style="margin-top:16px">${one?`<button type="button" class="btn small" id="wd1">選んだモノを消す</button>`:''}<button type="button" class="btn small" id="wdcl">${WDCLR?'本当にすべて消す':'すべて消す'}</button></div>`;
  wdBind(dl,()=>{ WDCLR=false; dl.close(); $('#words').scrollIntoView({block:'start'}); }); $('#wdx').onclick=()=>{ WDCLR=false; dl.close(); };
  if($('#wd1')) $('#wd1').onclick=()=>{ const o=wdGet(); delete o[WDSEL]; WDSEL=''; wdPut(o); mnSave(mnGet()); wdDraw(); mnList().length?wdOpen():dl.close(); };
  $('#wdcl').onclick=()=>{ if(!WDCLR){ WDCLR=true; $('#wdcl').textContent='本当にすべて消す'; return; } WDCLR=false; WDSEL=''; wdPut({}); mnSave({}); wdDraw(); dl.close(); }; if(!dl.open) dl.showModal(); }
/* 王座戦：挑むモノを写真から選ぶ。選んだ記事名は隠した欄（#chT）に入れ、挑戦の仕組みは今までと同じものを使う */
function thPick(){ const b=$('#chp'), f=$('#chT'); if(!b||!f) return; const L=mnList().filter(e=>e[0]!==champTitle()).slice(0,60), box=b.firstElementChild, x=box?box.scrollLeft:0; for(const e of L) CHOPT.add(e[0]); if(!L.some(e=>e[0]===f.value)) f.value='';
  const go=$('#chgo'), n=$('#chN'), k=$('#chf button[type=submit]'); go.hidden=!!L.length; n.hidden=k.hidden=!L.length; k.disabled=!f.value;
  b.innerHTML=L.length?mnGrid(L,f.value):''; if(b.firstElementChild) b.firstElementChild.scrollLeft=x;
  b.querySelectorAll('[data-wd]').forEach(a=>a.onclick=e=>{ e.preventDefault(); f.value=a.dataset.wd; thPick(); }); }
/* さがしもの：身近で、画像AIが見分けやすいモノを、日替わりで3つ。見つけると SG_UP だけ余分に削る（大物の体力は1.4万前後なので、3つで半分あまり）。それだけで倒せる強いモノは候補に入れない */
const SG_UP=3000, SG_L=['箸','やかん','フライパン','茶碗','包丁','マグカップ','皿','電子レンジ','冷蔵庫','炊飯器','歯ブラシ','タオル','靴下','スリッパ','帽子','手袋','傘','財布','鍵','腕時計','眼鏡','枕','はさみ','鉛筆','ボールペン','消しゴム','時計','電球','乾電池','ハンガー','ペットボトル','段ボール','ティッシュペーパー','ぬいぐるみ','鏡','蛇口','バナナ'];
const sgDay=()=>{ const d=jstDay(); return [...SG_L].sort((a,b)=>hash('sg/'+d+'/'+a)-hash('sg/'+d+'/'+b)).slice(0,3); }, sgGot=()=>{ const g=scGet().sg; return Array.isArray(g)?g:[]; };
const sgHtml=()=>{ const g=sgGot(), L=sgDay(), all=L.every(t=>g.includes(t)); return `<span class="sc-sg"><small>${all?'きょうのさがしもの、3つとも発見！':'きょうのさがしもの　撮ると追い打ち'}</small>${L.map(t=>`<em${g.includes(t)?' class="on"':''}>${esc(t)}</em>`).join('')}</span>`; };
""" + s[j:]
rep("function wdAdd(t,nm){ const o=wdGet(), nw=!Object.prototype.hasOwnProperty.call(o,t); o[t]=[nm,nw?jstDay():o[t][1],Date.now()];",
    "function wdAdd(t,nm,pf){ const o=wdGet(), h=Object.prototype.hasOwnProperty.call(o,t)&&Array.isArray(o[t])&&o[t][3]?o[t]:null, nw=!h; o[t]=[nm,nw?jstDay():h[1],Date.now(),pf];")
rep("f=$('footer'), p=$('.sub'), o=$('#oshi'), r=$('#setup'); if(w&&f) f.before(w); if(o&&r) r.after(o); if(p)",
    "f=$('#offs'), p=$('.sub'), o=$('#oshi'), r=$('#setup'), x=$('#setupx'), d=$('#today'), th=$('#throne'); if(w) w.remove(); if(f) f.hidden=false; if(d&&r&&th){ d.after(r); r.after(th); if(o) r.after(o); } if(x) x.remove(); if(p)")
# --- スキャン：さがしものと、撮った証し
rep("${o.used.length>5?' ほか':''}</span>`:''}</div>`; }", "${o.used.length>5?' ほか':''}</span>`:''}${sgHtml()}</div>`; }")
rep("・新しく見つけたモノ${o.nw}種類`:''}", "・図鑑に${o.nw}種類追加`:''}")
rep("写真は画像AIへ送って見分けます（保存なし）", "写真は画像AIに送って見分けます")
i = s.index("  if(d.kind!=='thing'||!d.names.length) return {say:SC_NO"); j = s.index("async function scSee()", i)
s = s[:i] + r"""  if(d.kind!=='thing'||!d.names.length) return {say:SC_NO[d.kind]||SC_NO.none}; const H=Array.isArray(d.hits)?d.hits:[], g=sgGot(), L=sgDay(), sg=H.find(h=>L.includes(h.title)&&!g.includes(h.title)), h=sg||H[0];
  return h?{...h,k:h.title,sg:!!sg||L.includes(h.title)}:{say:`「${d.names[0]}」の記事が見つかりません。ほかのモノを写してください`}; }
""" + s[j:]
rep("scPick({w:r.w,k:r.k,pic:c},r.title,c,my)", "scPick({...r,pic:c},r.title,c,my)", 2)
rep("+'&w=3',", "+'&w=4',")
rep("const dead=await scFight(A,t,i,b,!!F._ph,my);", "const dead=await scFight(A,t,i,b,!!F._ph,my,w);")
rep("async function scFight(A,t,i,b,ph,my){", "async function scFight(A,t,i,b,ph,my,w){")
rep("Math.min(1,1-r.hp[1]/r.max[1]))))),", "Math.min(1,1-r.hp[1]/r.max[1])))))+(w.sg?SG_UP:0),")
rep("const isNew=wdAdd(t,name); if(isNew) o.nw=(o.nw||0)+1;", "if(w.sg) o.sg=[...new Set([...(Array.isArray(o.sg)?o.sg:[]),t])]; const isNew=!!w.proof&&wdAdd(t,name,w.proof); if(isNew) o.nw=(o.nw||0)+1; if(w.proof){ mnPut(t,w.pic); wdDraw(); }")
rep("q('.me .nm').textContent=name; meHp.style.opacity=1;", "q('.me .nm').textContent=name; if(w.sg) q('.me .nm').insertAdjacentHTML('afterend',`<div class=\"sgf\">さがしもの発見　追い打ち ${scNum(SG_UP)}</div>`); meHp.style.opacity=1;")
rep("<small>${o.nw?`新しく見つけたモノ ${o.nw}種類`:'どれも前に見つけたモノ'}</small>", "<small>${o.nw?`モノ図鑑に、新しく${o.nw}種類`:''}</small>")
rep('id="scwd">見つけたモノを見る<', 'id="scwd">モノ図鑑を見る<')
# --- 王座戦：撮ったモノで挑む
rep("""  <details class="thx" id="thx"${THOPEN||msg?' open':''}><summary>この王者に挑む・王座戦の記録</summary>
  
  <form id="chf"><span class="sgw">""", """  ${window.HK_ORIGIN?'<form id="chf">':`<form id="chf" class="mn"><b>挑むモノを選ぶ</b><div id="chp"></div><input type="hidden" id="chT"><button type="button" class="btn" id="chgo" hidden>モノを撮る</button>`}${window.HK_ORIGIN?`<span class="sgw">""")
rep("""<ul class="sg" id="sgT" role="listbox" hidden></ul></span>
    <input id="chN\"""", """<ul class="sg" id="sgT" role="listbox" hidden></ul></span>`:''}
    <input id="chN\"""")
rep("勝てば、あなたの記事が次の王者。同じ組み合わせで挑めるのは1回だけです。</div>", "${window.HK_ORIGIN?'勝てば、あなたの記事が次の王者。同じ組み合わせで挑めるのは1回だけです。':'挑めるのは撮ったモノだけ。同じ相手には1回'}</div>")
rep("<details><summary>最近の挑戦</summary><ol>", "<details class=\"thx\" id=\"thx\"${THOPEN?' open':''}><summary>最近の挑戦</summary><ol>")
rep("""<li>まだ挑戦はありません</li>'}</ol></details>
</details>`;""", """<li>まだ挑戦はありません</li>'}</ol></details>`;""")
rep("  const inp=$('#chT'), dl=$('#sgT'); inp.addEventListener", "  if(!window.HK_ORIGIN){ $('#chT').addEventListener('change',thPick); $('#chgo').onclick=()=>{ $('#scan').scrollIntoView({block:'start'}); if($('#scopen')) $('#scopen').click(); }; $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); }; el.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); replayChallenge(+a.dataset.c); }); thPick(); return; }\n  const inp=$('#chT'), dl=$('#sgT'); inp.addEventListener")
rep("function goThrone(t){ THOPEN=true; try{", "function goThrone(t){ try{")
rep("th.scrollIntoView({behavior:'smooth',block:'start'}); const x=$('#thx'); if(x) x.open=true;", "th.scrollIntoView({behavior:'smooth',block:'start'});")
rep("CHOPT=new Set([t]); inp.dispatchEvent(new Event('change')); }\n  setTimeout", "CHOPT=new Set([t]); inp.dispatchEvent(new Event('change')); }\n  if(!window.HK_ORIGIN){ const a=$('#chp [aria-pressed=true]'), p=a&&a.parentNode; if(p) p.scrollLeft=a.offsetLeft-p.offsetLeft-8; return; }\n  setTimeout")
rep("k.onclick=()=>{ const x=$('#thx'); if(x) x.open=true; const t=$('#chT'); if(t){ t.scrollIntoView({block:'center'}); t.focus({preventScroll:true}); } };", "k.onclick=()=>{ const t=$('#chf'); if(t) t.scrollIntoView({block:'center'}); };")
rep("$('#thr').onclick=()=>{ THOPEN=true; if($('#thx')) $('#thx').open=true; $('#throne')", "$('#thr').onclick=()=>{ $('#throne')")
rep("'新王者に挑む':'別の記事で挑む'}", "'新王者に挑む':window.HK_ORIGIN?'別の記事で挑む':'別のモノで挑む'}")
rep("reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId(),", "reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId(),proof:mnProof(t),")
rep("m.textContent='挑戦する記事名を入れてください'", "m.textContent=window.HK_ORIGIN?'挑戦する記事名を入れてください':'挑むモノを選んでください'")
rep("${!TDY&&!M&&w!==null&&THRONE&&!isChamp(w)&&", "${!TDY&&!M&&w!==null&&THRONE&&!isChamp(w)&&(window.HK_ORIGIN||mnProof(F[w][1]))&&")
rep("(THB.btn?'<button", "(THB.btn&&window.HK_ORIGIN?'<button")   # 挑むモノがすぐ下に並ぶので、同じ役目のボタンは出さない
# --- 推し：新しく選ぶボタンは出さない（もう決めている人には、今までどおり出す）
rep("function oshiOps(ai,bi,M){ if(M&&M.replay) return ''; const cur=oshiGet().cur;", "function oshiOps(ai,bi,M){ if(M&&M.replay) return ''; const cur=oshiGet().cur; if(!cur&&!window.HK_ORIGIN) return '';")

# ---- 214. 大物との試合を、王座戦と同じ画面・進み方にそろえ、戦闘力をほかの画面にも出す（2026-12-27 試作。作者「戦闘力は他にも横展開した上で、戦闘は既存の王座戦と合わせたいね」）
#   ・大物との試合も startBattle で見せる。変えるのは見せる数字だけで、試合の計算（analyze）は同じ。大物の体力の棒は、何戦もかけて減っていく残りの体力にする
#   ・続けて撮れるように、その日の2戦目からは入場を省き、実況の速さは「はやい」から始める（スキャンだけ別に覚える）
#   ・戦闘力は目安。無作為の組み合わせでは、高いほうが勝つのは6〜7割（1.5倍以内だと五分に近く、10倍以上だと9割以上。2026-12-27に手元で確かめた）。上回れば勝てる、と読める書き方をしない
i = s.index("/* 勝った側の技の一文。"); j = s.index("// ピッ → 1戦 → カメラへ戻る", i); s = s[:i] + s[j:]
i = s.index("const SC_RM=()=>"); j = s.index("/* 戦闘力：記事の基礎の力", i); s = s[:i] + s[j:]
i = s.index("// 数字が桁を鳴らしながら駆け上がり"); j = s.index("const F_name=i=>F[i][0];", i)
s = s[:i] + r"""/* 1戦：実際の試合をして削る量を決め、王座戦と同じ画面で見せる。倒したら true */
async function scFight(t,i,b,ph,my,w){ const o=scGet(), first=!o.max, max=o.max||scHp(b), h0=o.max?o.hp:max, p=scPw(i), r=analyze(i,b).r, win=r.w===i, name=F_name(i), up=w.sg?SG_UP:0;
  const base=Math.max(1,Math.round(p*(win?2:Math.max(.2,Math.min(1,1-r.hp[1]/r.max[1]))))), dmg=base+up, h1=Math.max(0,h0-dmg), dead=h1<=0;
  o.max=max; o.hp=h1; o.used.push([t,name,dmg]); if(w.sg) o.sg=[...new Set([...(Array.isArray(o.sg)?o.sg:[]),t])]; const isNew=!!w.proof&&wdAdd(t,name,w.proof,p); if(isNew) o.nw=(o.nw||0)+1; if(w.proof){ mnPut(t,w.pic); wdDraw(); } if(dead&&(!o.best||o.used.length<o.best)) o.best=o.used.length; scSet(o);
  const cam=!!$('#scan .sc-cam'), L={name,p,win,first,max,h0,h1,base,up,dmg,dead,isNew,t,o,proof:!!w.proof,nx:!cam?'スキャンに戻る':w.pic?'次を撮る':'次を読む',go:''};
  await new Promise(done=>{ L.done=done; MODE=null; ORIG={k:'scan',live:L}; startBattle([i,b]); if(!ringOn()) done(); });
  if(!dead||my!==SCT) return dead; scStop(); scIdle('',ph);
  if(L.go==='again'){ scAgain(); if(ph||!cam){ scIdle('',true); $('#scan').scrollIntoView({block:'start'}); } else if(SCM==='ob') scSee(); else scCam(); } else if(L.go==='words') $('#words').scrollIntoView({block:'start'}); return true; }
/* 大物との試合の見せ方：試合の記録を、大物の残りの体力と戦闘力の大きさに直した写しを作る（元の記録は変えない） */
function scView(r,L){ const m0=r.max[0], m1=r.max[1], lo=Math.min(m1,...r.log.map(l=>l.hp[1])), all=Math.min(L.base,L.h0), ra=L.p/m0, rb=lo<m1?all/(m1-lo):0; let H=L.h0; const log=[];
  for(const l of r.log){ const x={...l}, h=Math.round(Math.max(0,L.h0-(m1-l.hp[1])*rb)), k=l.side===0?ra:rb||1; x.hp=[Math.round(l.hp[0]*ra),h];   // k：回復は自分の側、軽減は受けた側の大きさに合わせる
    x.s=String(l.s||'').replace(/HPを(\d+)回復/,(_,n)=>'HPを'+scNum(Math.max(1,Math.round(n*k)))+'回復').replace(/構えで(\d+)軽減/,(_,n)=>'構えで'+scNum(Math.max(1,Math.round(n*(l.side===0?rb||1:ra))))+'軽減');
    if(l.d>0) x.d=l.side===0?Math.max(1,H-h):Math.max(1,Math.round(l.d*ra)); H=h; log.push(x); if(L.dead&&!L.win&&h<=0) break; }   // 負けた試合でも、残りの体力を削り切ったらそこで討伐
  const e=log[log.length-1]; if(H>L.h1) log.push({side:0,t:e.t,d:H-L.h1,sg:1,hp:[e.hp[0],L.h1],s:L.name+(L.up?'、さがしものの追い打ち！':'、最後の意地！')});
  return {...r,log,max:[L.p,L.max],big:[L.p,Math.max(1,L.h0-L.h1)]}; }
/* 大物との試合の終わり：結果の代わりに、削った量と次の一手を出す */
function scEnd(L){ const rs=$('#res'), fl=$('#fnl'); if(!rs) return; rs.hidden=true; if(fl) fl.hidden=true; const o=L.o, n=o.used.length, e=document.createElement('div'); e.className='reshold sc-end card';
  if(L.dead){ const A=$('#sb .sb.A'), B=$('#sb .sb.B'); if(A&&B){ A.classList.remove('lost'); A.classList.add('won'); B.classList.remove('won'); B.classList.add('lost'); } }
  e.innerHTML=L.dead?`<h3>${esc(scBn())}を、${n}種類で討伐</h3>${o.nw?`<small>モノ図鑑に、新しく${o.nw}種類</small>`:''}<ul class="sc-ls">${o.used.map((u,k)=>`<li><a href="#scan" data-k="${k}">${esc(u[1])}</a><span>${scNum(u[2])}</span></li>`).join('')}</ul><button type="button" class="btn big" id="scnx">もう一度挑む</button><button type="button" class="btn" id="scwd">モノ図鑑を見る</button>`
    :`<h3>${L.win?'会心！　':''}${scNum(L.dmg)} 削った</h3><small>${esc(scBn())}の体力　残り ${scNum(L.h1)}${L.isNew?'<br>モノ図鑑に追加':''}</small><button type="button" class="btn big" id="scnx">${L.nx}</button>${L.proof&&THRONE&&champTitle()!==L.t?'<button type="button" class="btn" id="scth">王座に挑む</button>':''}<div><button type="button" class="btn small" id="scrs">結果を見る</button></div>`;
  rs.before(e); $('#scnx').onclick=()=>{ L.go='again'; ringClose(); }; if($('#scwd')) $('#scwd').onclick=()=>{ L.go='words'; ringClose(); };
  if($('#scth')) $('#scth').onclick=()=>{ ringClose(); scStop(); scIdle(); goThrone(L.t); };
  if($('#scrs')) $('#scrs').onclick=()=>{ $('#scrs').parentNode.remove(); rs.hidden=false; if(fl) fl.hidden=false; rs.scrollIntoView({behavior:'smooth',block:'start'}); };
  e.querySelectorAll('[data-k]').forEach(a=>a.onclick=async ev=>{ ev.preventDefault(); const k=await loadTitle(o.used[+a.dataset.k][0]).catch(()=>-1), b=await loadTitle(scBoss()).catch(()=>-1); if(k<0||b<0) return; ringClose(); setTimeout(()=>{ MODE=null; ORIG={k:'scan'}; startBattle([k,b]); },350); });
  e.scrollIntoView({block:'center'}); }
/* 戦闘力の札。どの画面でも同じ形で出す */
const pwTx=i=>i>=0&&F[i]&&POOL[i]?`<span class="pwt">戦闘力 <b>${scNum(scPw(i))}</b></span>`:'';
const mnImg=i=>{ const p=mnGet()[F[i][1]]; return /^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(p||'')?`<img class="mnp" src="${p}" alt="">`:''; };   // 自分が撮ったモノなら、その写真を添える
""" + s[j:]
s = '\n'.join(l for l in s.split('\n') if not re.match(r'\.sca[ {]|html\.sca-on|@keyframes scray|@media \(prefers-reduced-motion: reduce\)\{\.sca \.ray', l))
rep("\n</style>\n</head>", r"""
.pwt{font-size:12px;line-height:1.4;color:var(--muted);font-variant-numeric:tabular-nums}.pwt b{font-family:var(--f-display);font-weight:400;font-size:15px;color:var(--ink)}
.sb .mnp{width:44px;height:44px;object-fit:cover;border:2px solid var(--ink);border-radius:5px;align-self:flex-start}.sb.B .mnp{align-self:flex-end}
:is(.inA,.inB) .mnp{width:96px;height:96px;object-fit:cover;border:3px solid #fff;border-radius:8px}.inB .mnp{align-self:flex-end}:is(.inA,.inB) .pwt{color:#fff}:is(.inA,.inB) .pwt b{display:inline;color:#fff;font-size:20px}
.mn-g .pwt{display:block;font-size:11px}.mn-g .pwt b{font-size:14px}.wd-top .pwt{display:block}.wd-top .pwt b{display:inline;font-size:18px}
#throne .thpw{margin:0}:is(#today,.pdby) .tdvs .pwt b{font-size:15px;color:var(--ink)}
.sc-end{padding:16px;margin:18px 0;display:flex;flex-direction:column;gap:10px;text-align:center}.sc-end h3{margin:0;font-family:var(--f-display);font-weight:400;font-size:25px;line-height:1.35;overflow-wrap:anywhere;word-break:auto-phrase;text-wrap:balance}.sc-end small{font-size:13px;color:var(--muted)}.sc-end .sc-ls{text-align:left}
</style>
</head>""")
# --- 舞台の入口
i = s.index("const cam=$('#scan .sc-cam'), pic=w.pic||scCrop(F,w.q); scBeep();"); j = s.index("SCL.t=performance.now(); if(dead", i)
s = s[:i] + r"""const cam=$('#scan .sc-cam'); scBeep(); if(tx) tx.textContent=w.w;
  let i=-1, b=-1; try{ [i,b]=await Promise.all([loadTitle(t),loadTitle(scBoss())]); }catch(_){}
  if(my!==SCT) return true; if(i<0||b<0||BLOCK.has(i)) return say(i>=0&&BLOCK.has(i)?`「${w.w}」は確認中のため使えません`:ob?'読み込めませんでした。もう一度撮ってください':'読み込めませんでした。もう一度かざしてください');
  const dead=await scFight(t,i,b,!!F._ph,my,w); """ + s[j:]
i = s.index("/* 印刷された文字を切り抜く"); j = s.index("// ピッ → 1戦 → カメラへ戻る", i); s = s[:i] + s[j:]
rep("// ピッ → 1戦 → カメラへ戻る。カメラは舞台の裏で開いたまま待つ。", "// ピッ → 1戦 → カメラへ戻る。カメラは試合の画面の裏で開いたまま待つ。")
# --- 試合の画面
rep("  const {r}=an; const ring=$('#ring');", "  const live=current.orig&&current.orig.k==='scan'&&current.orig.live||null, r=live?scView(an.r,live):an.r, bigM=r.big||r.max; const ring=$('#ring');")
rep("l.d>=r.max[l.side===0?1:0]*0.45", "l.d>=bigM[l.side===0?1:0]*0.45")
rep("${oshiIs(ai)?'<i class=\"oshistar\">★</i>':''}${esc(F[ai][0])}</span>${an.type==='kurabe'?", "${oshiIs(ai)?'<i class=\"oshistar\">★</i>':''}${esc(F[ai][0])}</span>${pwTx(ai)}${live&&an.type==='kurabe'?'<span class=\"hpbar\"><i id=\"hpA\" style=\"width:100%\"></i></span>':''}${an.type==='kurabe'?")
rep("${oshiIs(bi)?'<i class=\"oshistar\">★</i>':''}${esc(F[bi][0])}</span>${an.type==='kurabe'?", "${oshiIs(bi)?'<i class=\"oshistar\">★</i>':''}${esc(F[bi][0])}</span>${pwTx(bi)}${live?`<span class=\"pwt\">体力 <b id=\"scH\">${scNum(live.h0)}</b></span>`:''}${live&&an.type==='kurabe'?'<span class=\"hpbar\"><i id=\"hpB\" style=\"width:100%\"></i></span>':''}${an.type==='kurabe'?")
rep("""<div class="sb A">${current.orig""", """<div class="sb A">${mnImg(ai)}${current.orig""")
rep("""<div class="sb B">${current.orig""", """<div class="sb B">${mnImg(bi)}${current.orig""")
rep("<b>−${l.d}</b>${esc(tgt)}", "<b>−${l.d.toLocaleString('ja-JP')}</b>${esc(tgt)}")
rep("n.textContent='−'+l.d;", "n.textContent='−'+l.d.toLocaleString('ja-JP');")
rep("h.parentElement.prepend(t); } });", "h.parentElement.prepend(t); if(live&&s==='B') h.style.width=t.style.width=(live.h0/live.max*100)+'%'; } });")
rep("const setHP=idx=>{ const l=r.log[idx]; if(!l) return;", "const setHP=idx=>{ const l=r.log[idx]; if(!l) return; if(live){ $('#scH').textContent=scNum(l.hp[1]); ['A','B'].forEach((s,j)=>{ $('#hp'+s).style.width=(l.hp[j]/r.max[j]*100)+'%'; }); }")
rep("if(x&&x.side>=0&&!x.kai) w[x.side]++; }\n      ['A','B']", "if(x&&x.side>=0&&!x.kai&&!x.sg) w[x.side]++; }\n      ['A','B']")
rep("match(/HPを(\\d+)回復/)", "match(/HPを([\\d,]+)回復/)")
rep("if(r.w===oi) oshiTape(); } } sb.append(s); };", "if(r.w===oi) oshiTape(); } } if(live){ s.className='kostamp'+(live.dead?' up':''); s.textContent=live.dead?'討伐！':live.win?'会心！':'−'+scNum(live.dmg); } sb.append(s); };")
rep("const noIntro=reduce||(", "const noIntro=reduce||(live&&!live.first)||(")
rep("<b>${esc(F[ai][0])}</b>${oshiIs(ai)?`<em", "${mnImg(ai)}<b>${esc(F[ai][0])}</b>${pwTx(ai)}${oshiIs(ai)?`<em")
rep("<b>${esc(F[bi][0])}</b>${oshiIs(bi)?`<em", "${mnImg(bi)}<b>${esc(F[bi][0])}</b>${pwTx(bi)}${oshiIs(bi)?`<em")
rep("stamp(); showResult(); { const rs=$('#res'); if(rs) rs.scrollIntoView", "stamp(); showResult(); if(live){ resHold(); return; } { const rs=$('#res'); if(rs) rs.scrollIntoView")
rep("function resHold(follow){ const rs", "function resHold(follow){ const lv=current&&current.orig&&current.orig.live; if(lv){ scEnd(lv); return; } const rs")
# 実況の速さ：スキャンだけ別に覚え、はじめは「はやい」
rep("function spdGet(){ try{ const v=+localStorage.getItem('hk-speed'); return v>=0&&v<=2&&localStorage.getItem('hk-speed')!==null?v:1; }catch(_){ return 1; } }",
    "const spdSc=()=>!!(current&&current.orig&&current.orig.live), spdKey=()=>spdSc()?'hk-speed-sc':'hk-speed';\nfunction spdGet(){ const df=spdSc()?2:1; try{ const x=localStorage.getItem(spdKey()), v=+x; return x!==null&&v>=0&&v<=2?v:df; }catch(_){ return df; } }")
rep("localStorage.setItem('hk-speed',String(n));", "localStorage.setItem(spdKey(),String(n));")
# 試合の数：大物との試合は、まだサーバーの対戦数に入れない（遊び方の内訳がないため）
rep("function addPlay(){ if(current&&current.orig&&current.orig.k==='dg') return;", "function addPlay(){ if(current&&current.orig&&(current.orig.k==='dg'||current.orig.live)) return;")
rep("HALLRET=false; setTimeout(()=>openHall(),400); }", "HALLRET=false; setTimeout(()=>openHall(),400); }\n  { const L=current&&current.orig&&current.orig.live; if(L&&L.done){ const f=L.done; L.done=null; setTimeout(f,0); } }   // 大物との試合を閉じたら、カメラへ戻る")
# スキャンの試合の結果：次の相手選びではなく、スキャンへ戻す
rep("'<button type=\"button\" class=\"btn big\" id=\"todg\">ダンジョンに戻る</button>':`", "'<button type=\"button\" class=\"btn big\" id=\"todg\">ダンジョンに戻る</button>':current.orig&&current.orig.k==='scan'?'<button type=\"button\" class=\"btn\" id=\"toorig\">スキャンに戻る</button>':`")
rep(":current.orig&&current.orig.k==='scan'?'<button type=\"button\" class=\"btn\" id=\"toorig\">スキャンに戻る</button>':''}`}", ":''}`}")
rep("  if(M) streak={idx:null,n:0};", "  if(M||current.orig&&current.orig.live) streak={idx:null,n:0};")
# --- 戦闘力：図鑑・王座戦・今日の一戦・自由対戦
rep("function wdAdd(t,nm,pf){", "function wdAdd(t,nm,pf,pw){"); rep("Date.now(),pf]; const ks", "Date.now(),pf,pw,VER]; const ks")
rep("""<span class="t">${esc(x[0])}</span></a>`""", """<span class="t">${esc(x[0])}</span>${mnPw(x)}</a>`""")
rep("const mnGrid=(L,on)=>", "const mnPw=x=>`<span class=\"pwt\">${x[4]>0&&x[5]===VER?`戦闘力<br><b>${scNum(x[4])}</b>`:''}</span>`;   // データが新しくなったら測り直す\nasync function mnFill(L){ if(mnFill.on||!VER) return; const need=L.filter(([t,x])=>!(x[4]>0&&x[5]===VER)).slice(0,60); if(!need.length) return; mnFill.on=true; const got={};\n  for(const [t] of need){ try{ const i=await loadTitle(t); if(i>=0) got[t]=scPw(i); }catch(_){} } mnFill.on=false; if(!Object.keys(got).length) return; const o=wdGet(); for(const t in got) if(o[t]){ o[t][4]=got[t]; o[t][5]=VER; } wdPut(o); wdDraw(); }\nconst mnGrid=(L,on)=>")
rep("に見つけた</small></div></div>", "に見つけた</small>${one[1][4]>0?`<span class=\"pwt\">戦闘力 <b>${scNum(one[1][4])}</b></span>`:''}</div></div>")
rep("  wdBind(el); if($('#wdall')) $('#wdall').onclick=wdOpen;", "  wdBind(el); mnFill(top); if($('#wdall')) $('#wdall').onclick=wdOpen;")
rep("N=m.n-(m.hold||0); NB=m.nb; VER=m.build||m.asof;", "N=m.n-(m.hold||0); NB=m.nb; VER=m.build||m.asof; wdDraw();")
rep("rel=\"noopener\">記事 ↗</a></div>\n  <div class=\"meta\">防衛", "rel=\"noopener\">記事 ↗</a></div>\n  <div class=\"thpw\" id=\"thpw\"></div>\n  <div class=\"meta\">防衛")
rep("$('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; });", "$('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; }); loadTitle(c.title).then(i=>{ const e=$('#thpw'); if(e&&THRONE&&THRONE.champ.title===c.title) e.innerHTML=pwTx(i); }).catch(()=>{});")
rep("'挑めるのは撮ったモノだけ。同じ相手には1回'}", "'撮ったモノだけが挑める'}")
rep("  <div class=\"fams\" data-fi=\"${i}\"></div>", "  ${pwTx(i)}<div class=\"fams\" data-fi=\"${i}\"></div>")
rep('<div class="tdq">どっちが勝つ？ 予想してから観戦しよう</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${esc(nm(a))}', '<div class="tdq">どっちが勝つ？</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${esc(nm(a))}')
rep('<div class="tA"><b>${esc(nm(a))}</b><small class="tdk" id="tdka">', '<div class="tA"><b>${esc(nm(a))}</b>${pwTx(a)}<small class="tdk" id="tdka">')
rep('<div class="tB"><b>${esc(nm(b))}</b><small class="tdk" id="tdkb">', '<div class="tB"><b>${esc(nm(b))}</b>${pwTx(b)}<small class="tdk" id="tdkb">')

# ---- 215. 試合の画面で、左右の名前・戦闘力・体力・棒を同じ高さに並べる（2026-12-27 作者「戦闘力と体力の位置を揃えてほしい」）
#   下の端でそろえ、片方だけにある写真は上に足す。決着のあとに、この欄が下へずれて技の一覧に重なっていたのも直す。大物との試合では、味方にも体力の数字を出して段の数を同じにする
rep("\n</style>\n</head>", r"""
.scoreboard{align-items:end}.scoreboard .tick{align-self:center}.sb .nm{line-height:22px;height:22px}.sb .pwt{line-height:20px;height:20px;white-space:nowrap}
#ring .scoreboard.done{top:0}
</style>
</head>""")
rep("</span>${pwTx(ai)}${live&&an.type==='kurabe'?", "</span>${pwTx(ai)}${live?`<span class=\"pwt\">体力 <b id=\"scM\">${scNum(live.p)}</b></span>`:''}${live&&an.type==='kurabe'?")
rep("$('#scH').textContent=scNum(l.hp[1]);", "$('#scM').textContent=scNum(l.hp[0]); $('#scH').textContent=scNum(l.hp[1]);")

# ---- 216. 仕組みの種明かしや言い訳の文言をなくす（2026-12-27 作者「メタ的な文言は不要。ユーザーの想像力にもう少し頼ろう」）
rep('<div class="empty">相手に合わせて4つ選び、数字で勝っている相手には比べ技も出す</div><ul class="moves">', '<ul class="moves">')
rep("""<div class="mtype">試合の型：<b>${esc(an.tlabel||'')}</b>${an.type==='kurabe'?'（●は取った本数）':''}</div>""", """<div class="mtype"><b>${esc(an.tlabel||'')}</b></div>""")
rep("""${an.type==='kurabe'?'<div class="sub">比べ合いは技を使わない数字勝負。</div>':''}""", "")
rep("""'<div class="sub">どの技を1つ外しても結果は変わらない。地力の勝利。</div>'""", """w===null?'':'<div class="sub">地力の勝利。</div>'""")
s = re.sub(r"    if\(k\.length===1&&d\.rep\)\{ const eff=.*?（使わなければ勝っていた）`\); \}", "    lines.push(`<b>自滅</b>：${esc(F[i][0])}の${mv(k)}が裏目に出た`); }", s, count=1, flags=re.S); assert '裏目に出た`' in s
rep("    const d=k[0], op=F[i===ai?bi:ai][0];\n", "")
rep("初撃の1.5倍がなければ、結果は違っていた", "初撃が、勝負を分けた")
rep("勝敗が分かってしまうので、今日の一戦を見るまで伏せています", "今日の一戦を観ると開く")
rep("いまの王者です。共有された対戦の観戦だけで、王座は動きません", "いまの王者です")

# ---- 217. 大物を討伐した瞬間の演出（2026-12-27 作者「討伐した瞬間の演出がさっぱりしているので、欲しいな」）
#   大物の名前を一太刀で断ち割り、「討伐」の判と、とどめのモノ、いっしょに削ったモノたちを出す。約4秒、押せばすぐ閉じる
rep("\n</style>\n</head>", r"""
.fell{position:fixed;inset:0;z-index:62;overflow:hidden;cursor:pointer;touch-action:none;background:#0b0d16;color:#fff;animation:fellOut .35s 3.75s ease-in both}
.fell>div{position:absolute;inset:0}
.fell .fnm b{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;font-family:var(--f-display);font-weight:400;line-height:1.12;white-space:nowrap}
.fell .fnm b.u{clip-path:polygon(0 0,100% 0,100% calc(50% - 15vw + 1px),0 calc(50% + 15vw + 1px));animation:fellU .75s .62s cubic-bezier(.3,.1,.7,1) both}
.fell .fnm b.d{clip-path:polygon(0 calc(50% + 15vw),100% calc(50% - 15vw),100% 100%,0 100%);animation:fellD .75s .62s cubic-bezier(.3,.1,.7,1) both}
.fell .fnm{animation:fellTr .09s linear 6 alternate}
.fell .fsl{inset:auto;left:-20%;right:-20%;top:50%;height:7px;margin-top:-3px;background:#fff;box-shadow:0 0 18px 6px rgba(255,255,255,.8),0 0 60px 20px rgba(255,212,0,.5);transform:rotate(-16.7deg) translateX(-50%) scaleX(0);animation:fellSl .14s .5s ease-out forwards,fellHide .3s .75s forwards}
.fell .ffl{background:#fff;opacity:0;animation:inFlash .4s .6s ease-out forwards,inFlash .4s 1.22s ease-out forwards}
.fell .fwin{animation:fellIn .2s 1.05s both;background:radial-gradient(circle at 50% 42%,#ffd400 0,#ff8a00 60%,#c2321a 100%)}
.fell .fwin::before{content:'';position:absolute;left:50%;top:42%;width:164vmax;height:164vmax;margin:-82vmax 0 0 -82vmax;background:repeating-conic-gradient(rgba(255,255,255,.34) 0 6deg,transparent 6deg 18deg);animation:inSpin 14s linear infinite}
.fell .fbox{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:0 20px;animation:inShake .4s 1.24s ease-out both}
.fell .fko{font-family:var(--f-display);font-size:min(38vw,190px);line-height:1;color:#fff;-webkit-text-stroke:14px #111;paint-order:stroke fill;text-shadow:0 10px 0 #111;animation:fellKo .24s 1.05s cubic-bezier(.5,0,.8,.6) both}
.fell .fby{display:flex;flex-direction:column;align-items:center;gap:8px;max-width:100%;animation:fellPop .35s 1.5s cubic-bezier(.3,1.7,.5,1) both}
.fell .fby img{width:132px;height:132px;object-fit:cover;border:5px solid #fff;border-radius:12px;box-shadow:0 0 0 4px #111,0 10px 0 4px rgba(0,0,0,.35)}
.fell .fby span{max-width:100%;box-sizing:border-box;background:#111;color:#fff;font-weight:900;font-size:20px;line-height:1.35;padding:5px 16px;border-radius:6px;text-align:center;overflow-wrap:anywhere}.fell .fby small{color:var(--hl);font-size:14px;margin-right:8px}
.fell .fal{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;max-width:330px}.fell .fal img{width:46px;height:46px;object-fit:cover;border:3px solid #fff;border-radius:8px;box-shadow:0 0 0 2px #111;animation:fellPop .3s cubic-bezier(.3,1.7,.5,1) both}
@keyframes fellOut{to{opacity:0}}@keyframes fellHide{to{opacity:0}}@keyframes fellIn{from{opacity:0}to{opacity:1}}
@keyframes fellTr{from{transform:translate(-2px,1px)}to{transform:translate(2px,-1px)}}
@keyframes fellSl{to{transform:rotate(-16.7deg) translateX(0) scaleX(1)}}
@keyframes fellU{12%{transform:translate(-10px,-5px)}100%{transform:translate(-70px,-60px) rotate(-7deg);opacity:0}}
@keyframes fellD{12%{transform:translate(10px,5px)}100%{transform:translate(70px,130px) rotate(9deg);opacity:0}}
@keyframes fellKo{from{transform:scale(5) rotate(-12deg);opacity:0}60%{opacity:1}to{transform:rotate(-6deg)}}
@keyframes fellPop{from{transform:scale(0) rotate(-14deg)}to{transform:none}}
@media (max-height:520px){.fell .fko{font-size:84px}.fell .fby img{width:84px;height:84px}.fell .fbox{gap:10px}.fell .fal{max-width:100%;gap:6px}.fell .fal img{width:34px;height:34px}}
@media (prefers-reduced-motion:reduce){.fell *,.fell *::before{animation:none!important}.fell .fnm,.fell .fsl,.fell .ffl{display:none}.fell .fko{transform:rotate(-6deg)}}
</style>
</head>""")
rep("function scEnd(L){", r"""const fellGone=()=>document.querySelectorAll('.fell').forEach(e=>e.remove());
/* 大きな名前の折り返し：文字の種類が変わる所のうち、まん中に近い所で2行に分ける */
const fellNm=n=>{ if(n.length<7) return [n]; const k=c=>/[ァ-ヶー]/.test(c)?1:/[ぁ-ん]/.test(c)?2:/[・\s]/.test(c)?3:/[一-龠々]/.test(c)?4:5, m=n.length/2; let b=Math.ceil(m), g=n.length*.22; for(let i=2;i<n.length-1;i++) if(k(n[i])!==k(n[i-1])&&k(n[i])!==3&&Math.abs(i-m)<g){ g=Math.abs(i-m); b=i; } return [n.slice(0,b),n.slice(b)]; };
function scFell(L){ fellGone(); const G=mnGet(), im=(t,x='')=>{ const p=G[t]; return /^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(p||'')?`<img src="${p}" alt=""${x}>`:''; };
  const N=fellNm(scBn()), fs=`min(${Math.floor(88/Math.max(...N.map(x=>x.length)))}vw,96px)`, nm=N.map(esc).join('<br>'), al=L.o.used.slice(0,-1).map(u=>u[0]).filter((t,k,a)=>a.indexOf(t)===k&&t!==L.t&&G[t]).slice(-12);
  const e=document.createElement('div'); e.className='fell'; e.setAttribute('aria-hidden','true');
  e.innerHTML=`<div class="fnm" style="font-size:${fs}"><b class="u"><span>${nm}</span></b><b class="d"><span>${nm}</span></b></div><div class="fsl"></div><div class="fwin"></div><div class="fbox"><div class="fko">討伐</div><div class="fby">${im(L.t)}<span><small>とどめ</small>${esc(L.name)}</span></div>${al.length?`<div class="fal">${al.map((t,k)=>im(t,` style="animation-delay:${(1.8+k*.07).toFixed(2)}s"`)).join('')}</div>`:''}</div><div class="ffl"></div>`;
  const T=[setTimeout(()=>{ if(e.isConnected) oshiTape(); },1150),setTimeout(()=>e.remove(),4100)]; e.onclick=()=>{ T.forEach(clearTimeout); e.remove(); document.querySelectorAll('.oshi-tape').forEach(x=>x.remove()); };
  document.body.append(e); try{ navigator.vibrate&&navigator.vibrate([0,500,60,40,430,140]); }catch(_){} }
function scEnd(L){""")
rep("  e.scrollIntoView({block:'center'}); }", "  e.scrollIntoView({block:'center'}); if(L.dead&&!L.fell){ L.fell=true; scFell(L); } }")
rep("if(live){ s.className='kostamp'+(live.dead?' up':'');", "if(live){ if(live.dead) return; s.className='kostamp';")
rep("s.textContent=live.dead?'討伐！':live.win?'会心！'", "s.textContent=live.win?'会心！'")
rep("try{ introGone(); }catch(_){} r.hidden=true;", "try{ introGone(); fellGone(); }catch(_){} r.hidden=true;")

# ---- 218. 選んだ写真は、カメラで撮った記録（Exif）があるものだけ受け付ける（2026-12-28 作者「ダウンロードした富士山の写真で呼び出せるのを回避したい」「旅行先で撮影した写真を載せたい時もあるよね」）
#   機種・撮影日時・露出時間の3つがそろえば、撮った写真とみなす。ネットの画像やスクリーンショットには、たいてい入っていない。記録は端末の中で見るだけで、送らない
rep("async function scObFile(f){", r"""async function scShot(f){ const b=new Uint8Array(await f.arrayBuffer()), v=new DataView(b.buffer), n=b.length;
  const read=o=>{ try{ const le=b[o]===0x49, u2=p=>v.getUint16(p,le), u4=p=>v.getUint32(p,le); if(!(le&&b[o+1]===0x49||b[o]===0x4d&&b[o+1]===0x4d)||u2(o+2)!==42) return false;
      const ifd=q=>{ const R=new Map(), c=u2(q); for(let k=0;k<c&&k<300;k++){ const e=q+2+k*12; R.set(u2(e),e); } return R; };
      const str=e=>{ if(e===undefined||u2(e+2)!==2) return ''; const c=u4(e+4), a=c>4?o+u4(e+8):e+8; return String.fromCharCode(...b.subarray(a,a+Math.min(c,64))).replace(/\0[\s\S]*$/,'').trim(); };
      const A=ifd(o+u4(o+4)), x=A.get(0x8769); if(x===undefined) return false; const B=ifd(o+u4(x+8)), t=B.get(0x829a); if(t===undefined) return false; const r=o+u4(t+8);
      return !!(str(A.get(0x10f))||str(A.get(0x110)))&&/^(19|20)\d\d:\d\d:\d\d /.test(str(B.get(0x9003)))&&u4(r)>0&&u4(r+4)>0; }catch(_){ return false; } };
  const id=(p,t)=>[...t].every((c,k)=>b[p+k]===c.charCodeAt(0));
  if(b[0]===0xff&&b[1]===0xd8){ for(let p=2;p+4<n&&b[p]===0xff;){ const k=b[p+1]; if(k===0xda) break; const z=v.getUint16(p+2); if(k===0xe1&&id(p+4,'Exif\0\0')) return read(p+10); p+=2+z; } return false; }
  for(let p=b.indexOf(0x45);p>=0&&p<n-14;p=b.indexOf(0x45,p+1)) if(id(p,'Exif\0\0')&&read(p+6)||id(p,'EXIF')&&(read(p+8)||id(p+8,'Exif\0\0')&&read(p+14))) return true;   // HEIC・WebP など
  return false; }
async function scObFile(f){ if(!await scShot(f).catch(()=>false)){ scIdle('撮影の記録がない画像です。自分で撮った写真を選んでください'); return; }""")

# ---- 219. スキャンした直後の呼び出しの演出と、エラーの見せ方（2026-12-28 作者「スキャンした後の演出が地味なのと、エラーがわかりづらい」）
#   呼び出し：撮った写真が光の中で札になり、名前と戦闘力が出る。約2秒、押せばすぐ試合へ。色は戦闘力の大きさで3段階
#   エラー：理由（太字）と次にすること（1行）を赤い枠で出す。文は「理由\n次にすること」の形で渡す
rep("\n</style>\n</head>", r"""
.sc-er{display:flex;gap:12px;align-items:center;border:2px solid var(--b);border-left-width:8px;border-radius:8px;background:var(--b-soft);color:var(--ink);padding:12px;font-size:14px;line-height:1.5;animation:shake .35s ease-out}
.sc-er>span{min-width:0;overflow-wrap:anywhere;word-break:auto-phrase;text-wrap:balance}.sc-er b{display:block;font-size:17px;line-height:1.4;color:var(--b)}
.sc-er::before{content:'！';flex:none;width:34px;height:34px;border-radius:50%;background:var(--b);color:var(--bg);font-weight:900;font-size:20px;line-height:34px;text-align:center}
.sc-er.p::before{display:none}.sc-er img{flex:none;width:72px;height:72px;object-fit:cover;border-radius:6px;filter:grayscale(.6)}
.sc-pv{position:relative;overflow:hidden;border-radius:8px;aspect-ratio:1;background:#000}.sc-pv canvas{display:block;width:100%;height:100%}
.sc-pv::before{content:'';position:absolute;left:0;right:0;top:0;height:3px;background:#ffe14d;box-shadow:0 0 14px 4px #ffe14d;animation:scan 1.1s ease-in-out infinite alternate;z-index:1}
.sc-cam.ob.on::after,.sc-pv::after{content:'';display:block;position:absolute;inset:7%;height:auto;z-index:1;--k:#ffe14d;background:linear-gradient(var(--k),var(--k)) 0 0/34px 5px,linear-gradient(var(--k),var(--k)) 0 0/5px 34px,linear-gradient(var(--k),var(--k)) 100% 0/34px 5px,linear-gradient(var(--k),var(--k)) 100% 0/5px 34px,linear-gradient(var(--k),var(--k)) 0 100%/34px 5px,linear-gradient(var(--k),var(--k)) 0 100%/5px 34px,linear-gradient(var(--k),var(--k)) 100% 100%/34px 5px,linear-gradient(var(--k),var(--k)) 100% 100%/5px 34px;background-repeat:no-repeat;animation:scLock .5s ease-in-out infinite alternate}
.call{position:fixed;inset:0;z-index:62;overflow:hidden;cursor:pointer;touch-action:none;color:#fff;--c1:#38b6ff;--c2:#1746d1;--c3:#0a1445;background:#05081a;animation:fellOut .25s 2.35s ease-in both}
.call.t2{--c1:#d58bff;--c2:#7b2ff2;--c3:#2a0a5e}.call.t3{--c1:#fff0a0;--c2:#ffb300;--c3:#b34700}
.call>div{position:absolute;inset:0}
.call .cbg{background:radial-gradient(circle at 50% 40%,var(--c1) 0,var(--c2) 45%,var(--c3) 100%);animation:fellIn .2s .2s both}
.call .cbg::before{content:'';position:absolute;left:50%;top:40%;width:164vmax;height:164vmax;margin:-82vmax 0 0 -82vmax;background:repeating-conic-gradient(rgba(255,255,255,.26) 0 5deg,transparent 5deg 15deg);animation:inSpin 12s linear infinite}
.call .cbx{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;padding:0 18px;animation:inShake .35s .72s ease-out both}
.call .cph{position:relative;width:min(56vw,34vh,260px);aspect-ratio:1;animation:callPh .5s .1s cubic-bezier(.2,1.3,.4,1) both}
.call .cph canvas{display:block;width:100%;height:100%;box-sizing:border-box;border:6px solid #fff;border-radius:16px;box-shadow:0 0 0 4px #111,0 12px 0 4px rgba(0,0,0,.35),0 0 60px 10px rgba(255,255,255,.6)}
.call .ctg{position:absolute;left:50%;top:-16px;white-space:nowrap;background:var(--hl);color:#111;border:3px solid #111;border-radius:6px;font-weight:900;font-size:16px;line-height:1.3;padding:3px 14px;transform:translateX(-50%) rotate(-4deg);animation:callTg .3s 1.15s cubic-bezier(.3,1.7,.5,1) both}
.call .cbx>.ctg{position:static;transform:rotate(-4deg);animation-name:fellPop}
.call b{display:block;font-family:var(--f-display);font-weight:400;line-height:1.12;text-align:center;white-space:nowrap;-webkit-text-stroke:10px #111;paint-order:stroke fill;text-shadow:0 7px 0 #111;animation:callNm .22s .52s cubic-bezier(.5,0,.8,.6) both}
.call .cpw{display:flex;align-items:baseline;gap:10px;background:#111;border-radius:8px;padding:6px 18px;font-size:15px;font-weight:700;animation:fellPop .28s .8s cubic-bezier(.3,1.5,.5,1) both}.call .cpw i{font-style:normal;font-family:var(--f-display);font-size:34px;line-height:1.2;color:var(--hl);font-variant-numeric:tabular-nums}
.call .cfl{background:#fff;opacity:0;pointer-events:none;animation:inFlash .4s .12s ease-out both,inFlash .3s .7s ease-out forwards}
@keyframes scLock{from{transform:scale(1.04)}to{transform:scale(.94)}}
@keyframes callPh{from{transform:scale(1.7)}45%{transform:scale(.82) rotate(-7deg)}to{transform:rotate(-3deg)}}
@keyframes callNm{from{transform:scale(4.5) rotate(8deg);opacity:0}60%{opacity:1}to{transform:none}}
@keyframes callTg{from{transform:translateX(-50%) scale(0)}to{transform:translateX(-50%) rotate(-4deg)}}
@media (max-height:520px){.call .cbx{gap:8px}.call .cph{width:30vh}.call b{font-size:34px!important}}
@media (prefers-reduced-motion:reduce){.sc-er,.sc-pv::before,.sc-pv::after,.sc-cam.ob.on::after{animation:none}.call *,.call *::before{animation:none!important}.call .cfl{display:none}}
</style>
</head>""")
rep("const fellGone=()=>document.querySelectorAll('.fell')", r"""/* 音：名前が出るときの上がる3音と、エラーの低い2音。カメラを開いたときに用意した音の出口を使う */
function scTone(L,v){ try{ const t0=SCA.currentTime; for(const [d,f,n,ty] of L){ const o=SCA.createOscillator(), g=SCA.createGain(), t=t0+d; o.type=ty||'square'; o.frequency.value=f; g.gain.setValueAtTime(v,t); g.gain.linearRampToValueAtTime(0,t+n); o.connect(g).connect(SCA.destination); o.start(t); o.stop(t+n+.02); } }catch(_){} }
/* モノを呼び出す演出。終わるか、押されたら次へ進む */
function scCall(L,pic){ document.querySelectorAll('.call').forEach(e=>e.remove()); let still=false; try{ still=matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  const N=L.name.length<9?[L.name]:fellNm(L.name), top=Math.max(...N.map(x=>x.length)), e=document.createElement('div'), tg=L.up?'さがしもの発見！':L.isNew?'はじめて！':''; e.className='call'+(L.p>=8000?' t3':L.p>=2500?' t2':''); e.setAttribute('aria-hidden','true');
  const g=tg?`<span class="ctg">${tg}</span>`:''; e.innerHTML=`<div class="cbg"></div><div class="cbx">${pic?`<div class="cph">${g}</div>`:g}<b style="font-size:min(${Math.floor(86/top)}vw,76px)">${N.map(esc).join('<br>')}</b><div class="cpw">戦闘力 <i>${still?scNum(L.p):'0'}</i></div></div><div class="cfl"></div>`;
  if(pic){ const c=document.createElement('canvas'); c.width=pic.width; c.height=pic.height; c.getContext('2d').drawImage(pic,0,0); e.querySelector('.cph').prepend(c); }
  document.body.append(e); const n=e.querySelector('.cpw i'), t0=performance.now(); if(!still){ n.style.minWidth=(scNum(L.p).length*.66)+'em'; n.style.textAlign='right'; const up=()=>{ if(!e.isConnected) return; const k=Math.max(0,Math.min(1,(performance.now()-t0-850)/600)); n.textContent=scNum(Math.round(L.p*(1-(1-k)**3))); if(k<1) requestAnimationFrame(up); }; up(); }
  scTone([[.55,523,.12],[.67,659,.12],[.79,L.p>=2500?1047:784,.3]],.07); const T=[setTimeout(()=>{ if(e.isConnected&&L.p>=8000) oshiTape(); },700),setTimeout(()=>{ n.textContent=scNum(L.p); },1500)];   // 描画が間引かれる端末でも、数字は必ず出し切る
  return new Promise(ok=>{ T.push(setTimeout(ok,2350),setTimeout(()=>e.remove(),2650)); e.onclick=()=>{ T.forEach(clearTimeout); e.remove(); document.querySelectorAll('.oshi-tape').forEach(x=>x.remove()); ok(); }; }); }
/* エラーの札。x は「理由\n次にすること」。pic があれば、どの写真のことかも出す */
const scEr=(x,pic)=>{ const [a,b]=String(x).split('\n'); return `<div class="sc-er${pic?' p':''}" role="alert">${pic?`<img src="${pic.toDataURL('image/jpeg',.7)}" alt="">`:''}<span><b>${esc(a)}</b>${esc(b||'')}</span></div>`; };
const scBuzz=()=>{ scTone([[0,196,.12,'sawtooth'],[.15,147,.22,'sawtooth']],.06); try{ navigator.vibrate&&navigator.vibrate([60,60,60]); }catch(_){} };
const fellGone=()=>document.querySelectorAll('.fell')""")
rep("function scIdle(msg,photo){ photo=photo&&SCM==='tx';", "function scIdle(msg,photo,pic){ photo=photo&&SCM==='tx'; const er=/\\n/.test(msg||'');")
rep("scHead()+`<div class=\"sc-msg\" aria-live=\"polite\">${msg||''}</div><button type=\"button\" class=\"btn big\" id=\"scopen\">", "scHead()+`${er?scEr(msg,pic):`<div class=\"sc-msg\" aria-live=\"polite\">${esc(msg||'')}</div>`}<button type=\"button\" class=\"btn big\" id=\"scopen\">")
rep("<div class=\"sc-msg\">写真は画像AIに送って見分けます</div>`;", "<div class=\"sc-msg\">写真は画像AIに送って見分けます</div>`; if(er){ scBuzz(); const r=el.querySelector('.sc-er').getBoundingClientRect(); if(r.top<0||r.bottom>innerHeight) el.querySelector('.sc-er').scrollIntoView({block:'center'}); }")
for a,b in [
 ("'カメラが使えませんでした。ブラウザの設定で許可するか、写真から読み取ってください':'このブラウザではカメラが使えません。写真から読み取るか、SafariやChromeで開いてください'","'カメラが許可されていません\\nブラウザの設定で許可するか、写真から読み取ってください':'このブラウザではカメラが使えません\\n写真から読み取るか、SafariやChromeで開いてください'"),
 ("'カメラが使えませんでした。ブラウザの設定で許可するか、写真を選んでください':'このブラウザではカメラが使えません。写真を選ぶか、SafariやChromeで開いてください'","'カメラが許可されていません\\nブラウザの設定で許可するか、写真を選んでください':'このブラウザではカメラが使えません\\n写真を選ぶか、SafariやChromeで開いてください'"),
 ("scIdle('読み込めませんでした。通信状態を確かめて、もう一度試してください')","scIdle('読み込めませんでした\\n通信の状態を確かめて、もう一度試してください')"),
 ("'読み取りが止まりました。もう一度開いてください'","'読み取りが止まりました\\nもう一度開いてください'"),
 ("'記事になる言葉が見つかりません。文字を大きく写して、もう一度試してください'","'記事になる言葉が見つかりません\\n文字を大きく写して、もう一度試してください'"),
 ("'読み取れませんでした。もう一度試してください'","'読み取れませんでした\\nもう一度試してください'"),
 ("{paper:'紙の文字ではなく、モノを写してください',screen:'画面ではなく、実物を写してください',person:'人は対象外です。モノを写してください',none:'見分けられませんでした。明るい所で、大きく写してください'}","{paper:'紙に書いたものは呼び出せません\\nモノを写してください',person:'人は呼び出せません\\nモノを写してください',none:'何が写っているか分かりません\\n明るい所で、モノを大きく写してください'}"),
 ("'つながりませんでした。もう一度撮ってください'","'つながりませんでした\\n通信の状態を確かめて、もう一度試してください'"),
 ("'今日はモノを見分けられる回数を使い切りました。「文字を読む」で続けられます'","'今日はもう、モノを見分けられません\\n「文字を読む」なら続けられます'"),
 ("'見分けられませんでした。もう一度撮ってください'","'見分けられませんでした\\nもう一度試してください'"),
 ("`「${d.names[0]}」の記事が見つかりません。ほかのモノを写してください`","`「${String(d.names[0]).replace(/\\s+/g,' ')}」の記事が見つかりません\\nほかのモノを写してください`"),
 ("tx.textContent=r.say; }","tx.innerHTML=scEr(r.say); scBuzz(); }"),
 ("say=async x=>{ if(tx) tx.textContent=x; await scWait(1100); return false; };","ob=!!w.pic, say=async x=>{ if(F._ph&&ob){ scIdle(x,false,w.pic); return true; } if(tx) tx.innerHTML=scEr(x); scBuzz(); if(!ob) await scWait(1600); return false; };"),
 ("  const ob=!!w.pic, nx=ob?","  const nx=ob?"),
 ("say('それは本日の相手です。'+nx)","say('それは本日の相手です\\n'+nx)"),
 ("`「${w.w}」はもう使いました。${nx}`","`「${w.w}」はもう使いました\\n${nx}`"),
 ("`「${w.w}」は確認中のため使えません`:ob?'読み込めませんでした。もう一度撮ってください':'読み込めませんでした。もう一度かざしてください'","`「${w.w}」は、いま使えません\\n${nx}`:'読み込めませんでした\\n通信の状態を確かめて、もう一度試してください'"),
 ("  await new Promise(done=>{ L.done=done; MODE=null;","  await scCall(L,w.pic);\n  await new Promise(done=>{ L.done=done; MODE=null;"),
]: rep(a,b)
a=s.index("async function scObFile(f){"); b=s.index("// ピッ → 1戦 → カメラへ戻る。",a)
s=s[:a]+r"""async function scObFile(f){ SCM='ob'; const my=++SCT, el=$('#scan'); let c=null;
  try{ const im=await createImageBitmap(f); c=scSq(im,im.width,im.height); c._ph=true; if(my!==SCT) return; }catch(_){ if(my===SCT) scIdle('写真を開けませんでした\n別の写真を選んでください'); return; }
  try{ if(!await scShot(f).catch(()=>false)){ if(my===SCT) scIdle('保存した画像は呼び出せません\n自分で撮った、元の写真を選んでください',false,c); return; } if(my!==SCT) return;
    el.innerHTML=scHead()+'<div class="sc-pv"></div><div class="sc-txt" id="sctx" aria-live="polite">見分けています…</div>'; el.querySelector('.sc-pv').append(c); el.querySelector('.sc-pv').scrollIntoView({block:'center'});
    const r=await scName(c); if(my!==SCT) return; if(r.say) return scIdle(r.say,false,c); if(await scPick({...r,pic:c},r.title,c,my)) return; if(my===SCT) scIdle(); }
  catch(_){ if(my===SCT) scIdle('見分けられませんでした\nもう一度試してください',false,c); } }
"""+s[b:]

# ---- 220. モノ図鑑を棚に分ける（2026-12-28 作者「モノ図鑑、カテゴリ分けとか構造化したいね」）
#   ・トップの新しい8枚はそのまま。「すべて見る」は棚の一覧（1つの棚に新しい4枚）にし、棚を押すとその中身を全部出す
#   ・棚の決め方：tools/shelf.txt の表 → 撮ったときの画像AIの答え → 記事の分類（前に撮ったモノのため）。同じ記事は、表にあれば必ず同じ棚になる
#   ・端末に残す形：hk-words の7つ目。画像AIの答えは印1文字、記事の分類から決めたものは「版の数字＋印」（決まりを直したら MC_V を増やすと決め直す）
MC = [l.split('\t') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shelf.txt'), encoding='utf-8').read().split('\n') if l and l[0] != '#']
assert len(MC) == 12 and all(len(x) == 3 for x in MC)
mct = [t for x in MC for t in x[2].split('|')]; assert len(mct) == len(set(mct)), '同じ記事が2つの棚にある'
# 「缶」「菓子」のように、商品などの名前まで見たほうがよい種類（244番）。端末の目や軽い目がこう答えても、そこで終わらず画像AIに名前を聞く
NMK = [t.replace('_', ' ') for t in ('弁当 パン カップ麺 カップヌードル インスタントラーメン レトルト食品 冷凍食品 インスタント食品 缶詰 チョコレート クッキー ビスケット クラッカー_(食品) 煎餅 飴 キャンディ チューインガム グミ スナック菓子 ポテトチップス 菓子 和菓子 アイスクリーム ソフトクリーム ヨーグルト チーズ 牛乳 醤油 マヨネーズ ケチャップ ソース_(調味料) ウスターソース '
       'ミネラルウォーター 茶 緑茶 麦茶 烏龍茶 紅茶 コーヒー 缶コーヒー ジュース 炭酸飲料 コーラ_(飲料) コカ・コーラ サイダー スポーツドリンク 栄養ドリンク 清涼飲料水 ビール 発泡酒 ワイン 日本酒 焼酎 ウイスキー 酒 シリアル食品 ふりかけ サプリメント '
       'ペットボトル 瓶 缶 アルミ缶 ミルクカートン 箱 段ボール レジ袋 ゴミ袋 洗剤 合成洗剤 柔軟剤 漂白剤 シャンプー リンス 歯磨剤 化粧品 香水 殺虫剤 消臭剤 医薬品 錠剤 たばこ ポスター 本 辞典 教科書 雑誌 漫画 新聞 絵本 文庫本 看板 '
       'ぬいぐるみ フィギュア 人形 玩具 レゴ プラモデル ゲーム機 ゲームコントローラ ミニカー_(玩具) トレーディングカード ボードゲーム 自動車 乗用車 軽自動車 セダン スポーツカー スポーツ・ユーティリティ・ビークル ミニバン オートバイ スクーター 原動機付自転車 '
       '建築物 塔 城 寺院 神社 橋 超高層建築物 スニーカー 腕時計 コンビニエンスストア レストラン 銅像').split()]
assert not set(NMK) - set(mct), set(NMK) - set(mct)
# 撮ったモノの名前 → 記事名（サーバー用）。tools/mono_names.txt と棚の表から作る。組み立てたら worker/src/mono.mjs に写す
MN = [l.split('\t') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mono_names.txt'), encoding='utf-8').read().split('\n') if l and l[0] != '#']
assert all(len(x) == 2 for x in MN)
MT = [[x[0][1:], x[1]] for x in MN if x[0][0] == '～']; MB = [[x[0][1:], x[1]] for x in MN if x[0][0] == '◎']; MN = [x for x in MN if x[0][0] not in '～◎']   # 「◎」は商品などの名前。 「～皿」は、名前のうしろの言葉から引く表
MF = [l.split('\t') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fine.txt'), encoding='utf-8').read().split('\n') if l and l[0] != '#']
assert all(len(x) == 2 and x[0] in mct for x in MF) and not set(mct) & {t for x in MF for t in x[1].split('|')}
open(os.path.join(os.path.dirname(dst), 'mono.mjs'), 'w', encoding='utf-8').write('/* 撮ったモノの名前 → 記事名（tools/mono_names.txt と tools/shelf.txt から自動生成。直接編集しない） */\nexport const NAMES = ' + json.dumps(MN, ensure_ascii=False, separators=(',', ':')) + ';\nexport const BRANDS = ' + json.dumps(MB, ensure_ascii=False, separators=(',', ':')) + ';\nexport const NAMED = new Set(' + json.dumps(NMK, ensure_ascii=False, separators=(',', ':')) + ');\nexport const TAILS = ' + json.dumps(MT, ensure_ascii=False, separators=(',', ':')) + ';\nexport const TITLES = ' + json.dumps('|'.join(mct), ensure_ascii=False) + ".split('|');\nexport const SHELVES = " + json.dumps([[x[0], len(x[2].split('|'))] for x in MC]) + ";   // 棚の印と、上の記事名が前から何件ずつその棚か\nexport const FINE = " + json.dumps(MF, ensure_ascii=False, separators=(',', ':')) + ";   // 端末の目だけが知っている細かい種類：[大きな名前, 細かい種類|…]（tools/fine.txt）\n")
rep("\n</style>\n</head>", r"""
.mc{margin-top:18px}.mc-h{display:flex;align-items:baseline;justify-content:space-between;gap:10px;color:inherit;text-decoration:none;border-bottom:2px solid var(--ink);padding:6px 0;margin-bottom:10px;cursor:pointer}
.mc-h b{font-family:var(--f-display);font-weight:400;font-size:18px;line-height:1.3}.mc-h span{flex:none;font-size:13px;color:var(--muted)}
.mc-no{margin-top:18px;font-size:14px;line-height:1.7;color:var(--muted)}.mc-no b{display:block;font-size:13px}.mc-no span{display:inline-block;margin-right:14px}
.dexh .mc-b{display:flex;flex:none;gap:6px}
</style>
</head>""")
rep("const mnGrid=(L,on)=>", "/* 図鑑の棚 */\nconst MC=" + json.dumps(MC, ensure_ascii=False, separators=(',', ':')) + r""", MC_V='1', MC_T=new Map(MC.flatMap(([k,,l])=>l.split('|').map(t=>[t,k])));
const mcOf=(t,x)=>MC_T.get(t)||String(x&&x[6]||'').slice(-1)||'x', mcNm=k=>(MC.find(m=>m[0]===k)||[0,'そのほか'])[1], mcNeed=(t,x)=>!MC_T.has(t)&&(!x[6]||x[6].length>1&&x[6][0]!==MC_V);
const MC_R=[
 ['x',/漫画|アニメ|映画|ドラマ|番組|楽曲|アルバム|シングル|小説|音楽グループ|バンド$|コンビ$|登場人物|キャラクター|架空|企業|会社|政党|戦争|事件|病気|疾患|数学|哲学|宗派|言語|神話|妖怪|民族|職業|法律|学問/],
 ['f',/食品|食材|食物|料理$|菓子|飲料$|調味料|香辛料|野菜|果物|食文化|パン$|麺|の酒|ビール|ワイン$|カクテル|乳製品|肉$|食用|漬物|穀物|豆類|きのこ|キノコ|デザート|氷菓/],
 ['e',/家電|電気機器|電化製品|電子機器|コンピュータ|スマートフォン|携帯電話|電話機|カメラ|音響機器|映像機器|ゲーム機|電池|照明器具|半導体|電子部品|光学機器/],
 ['v',/車両|車種|自動車$|オートバイ|二輪車|機関車|電車|航空機|飛行機|船舶|船$|艦|フェリー|ヨット|交通の種類|交通手段|乗り物|建設機械|トラクター/],
 ['p',/楽器|玩具|おもちゃ|人形|ボードゲーム|カードゲーム|パズル|遊具|スポーツ用品|スポーツ器具|スポーツ用具|球技|絵画|彫刻|版画|美術作品|釣具|武道具|遊び|キャンプ/],
 ['w',/アウターウェア|衣類|衣服|被服|衣料|服飾|服装|ファッション|スポーツウェア|履物|靴|帽子|鞄|かばん|装身具|和服|下着|アクセサリー|眼鏡/],
 ['k',/調理器具|調理用器具|食器|台所|キッチン|ウェア$|酒器|茶道具|茶器|コーヒー器具|刃物|鍋/],
 ['s',/文房具|文具|筆記|画材|ペン$|工具|裁縫道具|印刷物|出版物|書物|紙製品|貨幣|紙幣|硬貨|郵便|計測機器|農具|接着|締結|実験器具|医療機器/],
 ['h',/家具|日用品|生活用品|衛生|化粧|清掃|洗濯|洗剤|寝具|石鹸|便所|容器|包装|住宅用品|インテリア|時計|建具|医薬品|医療|敷物|暖房|喫煙|仏具/],
 ['b',/建築|建物|建造物|構造物|構造カテゴリ|工作物|寺院|神社|城$|教会|塔$|橋|道路|歩道|トンネル|駅$|空港|港湾|公園|庭園|施設|学校|大学|病院|博物館|美術館|水族館|動物園|スタジアム|劇場|ホテル|小売業|百貨店|ダム|灯台|遺跡|都市|市$|工場|インフラ|標識|温泉|遊園地|消防設備/],
 ['n',/^山$|火山|山脈|川$|河川|湖|^池$|滝|^海|海岸|海峡|湾$|島$|峠|洞窟|砂漠|砂丘|地形|地理的特徴|気象|大気|天体|天文|惑星|衛星|月相|星$|岩石|鉱物|宝石|地質|現象|雲|^雪$|天気|氷|水域/],
 ['g',/植物|花$|花に|花卉|樹|果実|園芸|つる|草$|草本|山菜|油糧|作物|桜|竹|タケ|キク|バラ|イネ|マメ|ツツジ|モクレン|シソ|ムラサキ科|ナス|アブラナ|ラン科|ユリ|サトイモ科|ヒノキ|コナラ|スギ|マツ|コケ|海藻|春の季語|庭木|木$/],
 ['a',/動物|哺乳|鳥|魚|虫|爬虫|両生|甲殻|貝|犬|猫|家畜|家禽|タクソン|恐竜|品種|ウマ$|生物/]];
// 記事の分類から棚を決める。人・作品・会社は「そのほか」、「ミヤマクワガタ」は「クワガタムシ」のような表の名前から、残りは分類の言葉から
function mcRule(t,g){ g=g||{}; const m=t.match(/^(.+) \((.+)\)$/), b=m?m[1]:t, c=g.c||'', C=(g.cc||[]).filter(x=>!/^パラメータ|^参照方法$|^正確性$/.test(x)); if(MC_R[0][1].test(c)||m&&MC_R[0][1].test(m[2])) return 'x';
  for(const x of C) if(MC_T.has(x)) return MC_T.get(x); for(let i=1;i<b.length-1;i++) if(MC_T.has(b.slice(i))) return MC_T.get(b.slice(i));
  if(/タクソン|生物の一般名/.test(c)) return C.some(x=>MC_R[11][1].test(x))?'g':'a';
  for(const x of [c,...C,m?m[2]:'']) if(x) for(const [k,r] of MC_R) if(k!=='x'&&r.test(x)) return k; return 'x'; }
const mnGrid=(L,on)=>""")
# 棚が決まっていないモノは、戦闘力の測り直しと一緒に決める
rep("const need=L.filter(([t,x])=>!(x[4]>0&&x[5]===VER)).slice(0,60);", "const need=L.filter(([t,x])=>!(x[4]>0&&x[5]===VER)||mcNeed(t,x)).slice(0,60);")
rep("if(i>=0) got[t]=scPw(i); }catch(_){} }", "if(i>=0) got[t]=[scPw(i),MC_V+mcRule(t,GEN[i])]; }catch(_){} }")
rep("if(o[t]){ o[t][4]=got[t]; o[t][5]=VER; } wdPut(o); wdDraw(); }", "if(o[t]){ o[t][4]=got[t][0]; o[t][5]=VER; if(mcNeed(t,o[t])) o[t][6]=got[t][1]; } wdPut(o); const dl=$('#wddlg'); if(dl&&dl.open) wdOpen(); wdDraw(); }")
rep("function wdAdd(t,nm,pf,pw){", "function wdAdd(t,nm,pf,pw,sh){"); rep("Date.now(),pf,pw,VER]; const ks", "Date.now(),pf,pw,VER,sh||h&&h[6]||(TIX[t]>=0?MC_V+mcRule(t,GEN[TIX[t]]):'')]; const ks")
rep("wdAdd(t,name,w.proof,p)", "wdAdd(t,name,w.proof,p,w.shelf)")
rep("return h?{...h,k:h.title,sg:!!sg||L.includes(h.title)}:", "return h?{...h,k:h.title,sg:!!sg||L.includes(h.title),shelf:h===H[0]&&MC.some(m=>m[0]===d.shelf)?d.shelf:''}:")
rep("${L.isNew?'<br>モノ図鑑に追加':''}", "${L.isNew?`<br>モノ図鑑の「${mcNm(mcOf(L.t,wdGet()[L.t]))}」に追加`:''}")
rep("<div><b>${esc(one[1][0])}</b><small>${esc(String(one[1][1])", "<div><b>${esc(one[1][0])}</b><small>${mcNm(mcOf(one[0],one[1]))}<br>${esc(String(one[1][1])")
rep("${n>top.length?'すべて見る':'整理する'}", "すべて見る"); rep("$('#wdall').onclick=wdOpen;", "$('#wdall').onclick=()=>{ MCSEL=''; wdOpen(); };")
i = s.index("  const L=mnList(), one=L.find(e=>e[0]===WDSEL); dl.innerHTML="); j = s.index("  if($('#wd1')) $('#wd1').onclick", i)
s = s[:i] + r"""  const L=mnList(), G={}; for(const e of L) (G[mcOf(e[0],e[1])]=G[mcOf(e[0],e[1])]||[]).push(e); if(MCSEL&&!G[MCSEL]) MCSEL='';
  const V=MCSEL?G[MCSEL]:L, K=[...MC.map(m=>m[0]),'x'].filter(k=>G[k]), no=MC.filter(m=>!G[m[0]]), one=V.find(e=>e[0]===WDSEL), y=dl.scrollTop, x='<button type="button" class="btn small" id="wdx">閉じる</button>';
  dl.innerHTML=(MCSEL?`<div class="dexh"><h2>${mcNm(MCSEL)}</h2><div class="mc-b"><button type="button" class="btn small" id="mcb">戻る</button>${x}</div></div><div class="dexsum" style="margin-bottom:12px"><b>${V.length}</b>種類</div>${mnGrid(V,WDSEL)}`
    :`<div class="dexh"><h2>モノ図鑑</h2>${x}</div><div class="dexsum"><b>${L.length}</b>種類</div>${K.map(k=>`<section class="mc"><a class="mc-h" href="#words" role="button" data-mc="${k}"><b>${mcNm(k)}</b><span>${G[k].length}種類 ›</span></a>${mnGrid(G[k].slice(0,4),WDSEL)}</section>`).join('')}${no.length?`<div class="mc-no"><b>まだ空の棚</b>${no.map(m=>`<span>${m[1]}</span>`).join('')}</div>`:''}`)
    +`<div class="wd-f" style="margin-top:20px">${one?`<button type="button" class="btn small" id="wd1">選んだモノを消す</button>`:''}${MCSEL?'':`<button type="button" class="btn small" id="wdcl">${WDCLR?'本当にすべて消す':'すべて消す'}</button>`}</div>`; dl.scrollTop=y;
  const go=k=>{ const from=MCSEL; MCSEL=k; WDCLR=false; wdOpen(); dl.scrollTop=0; const h=k?$('#mcb'):dl.querySelector(`[data-mc="${from}"]`); if(h){ if(!k) h.scrollIntoView({block:'center'}); h.focus({preventScroll:true}); } };
  dl.querySelectorAll('[data-mc]').forEach(a=>a.onclick=e=>{ e.preventDefault(); go(a.dataset.mc); }); if($('#mcb')) $('#mcb').onclick=()=>go(''); mnFill(MCSEL?V:L.filter(([t,x])=>mcNeed(t,x)||G[mcOf(t,x)].slice(0,4).some(e=>e[0]===t)));
  wdBind(dl,()=>{ WDCLR=false; dl.close(); $('#words').scrollIntoView({block:'start'}); }); $('#wdx').onclick=()=>{ WDCLR=false; dl.close(); };
""" + s[j:]
rep("  $('#wdcl').onclick=()=>{ if(!WDCLR)", "  if($('#wdcl')) $('#wdcl').onclick=()=>{ if(!WDCLR)")
rep("let WDSEL='', WDCLR=false;", "let WDSEL='', WDCLR=false, MCSEL='';")

# ---- 221. 𝕏からの入口を「本日の大物」にする（2026-12-29 試作。作者「今日の一戦を残すべきかどうか議論したい」「𝕏の入り口の感覚だね」「進めて」）
#   ・今日の一戦はトップに出さない。共有URL（?today=1&d=日付）で来たときだけ、その日の組み合わせで開く（今までは、過去の日付でも今日の組み合わせになっていた）
#   ・本日の大物に「まず1戦観る」：用意したモノと大物の試合を、勝敗を予想して観る。カメラを使えない人もすぐ遊べる。大物の体力やモノ図鑑は動かない
#   ・予想の記録は hk-watch。称号・連続の日数・戦績表は、今までの今日の一戦の記録（hk_today）と合わせて続きから数える。戦績表は「あなたの記録」へ移す
#   ・PLiCy 版はスキャンが動かないので、今までどおり今日の一戦を出す
rep('<section id="today" class="card tdload">', '<section id="today" class="card tdload" hidden>')
i0 = s.index('#today .tdcal summary{'); i1 = s.index('#today .belt{'); s = s[:i0] + s[i0:i1 + 12].replace('#today ', ':is(#today,#tdrec) ') + s[i1 + 12:]
rep(":is(#today,.pdby) .mlink,#today .tdcal>summary,", ":is(#today,.pdby) .mlink,:is(#today,#tdrec) .tdcal>summary,")
rep('<div class="record" id="record"></div></section>', '<div class="record" id="record"></div><div id="tdrec"></div></section>')
rep("\n</style>\n</head>", "\n.bw .btn{margin:0}.bw .tdvs{margin:4px 0 12px}\n</style>\n</head>")
# 今日の一戦：共有URLで来たときだけ
rep("const tdLoad=()=>{ try{ return JSON.parse(localStorage.getItem(TD_K)||'{}')||{}; }catch(_){ return {}; } };", """const TDON=()=>!!window.HK_ORIGIN||LAND==='today', TDX={};   // TDX：過ぎた日の一戦を、共有URLから観たときの予想（連続の日数などには数えないので、残さない）
const tdRaw=k=>{ try{ const o=JSON.parse(localStorage.getItem(k)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const tdLoad=()=>({...TDX,...tdRaw(TD_K)});
const BW_K='hk-watch', tdAll=()=>{ const a=tdRaw(TD_K), b=tdRaw(BW_K), o={...a}; for(const d in b) if(b[d]&&b[d].done) o[d]=a[d]&&a[d].done&&(a[d].hit||!b[d].hit)?a[d]:b[d]; return o; };   // 今日の一戦と本日の大物の予想を、1日1つにまとめる""")
rep("const tdSave=o=>{ try{ const ks", "const tdSave=(o,k=TD_K)=>{ try{ if(k===TD_K&&TD&&TD.old){ if(o[TD.day]) TDX[TD.day]=o[TD.day]; return; } const ks")
rep("while(ks.length>60) delete o[ks.shift()]; localStorage.setItem(TD_K,", "while(ks.length>60) delete o[ks.shift()]; localStorage.setItem(k,")
rep("async function todayInit(){ const box=$('#today'); if(!box) return; if(!POPULAR.length){ box.hidden=true; return; } const day=jstDay();", "async function todayInit(){ const box=$('#today'); if(!box||!TDON()) return; if(!POPULAR.length){ box.hidden=true; return; } if(!window.HK_ORIGIN) $('#scan').before(box); box.hidden=false; const now=jstDay(), qd=LAND==='today'?TDD:'', day=/^20\\d\\d-\\d\\d-\\d\\d$/.test(qd)&&qd<now&&!isNaN(Date.parse(qd))?qd:now;")
rep("if(!TD){ box.hidden=true; return; } box.classList.remove('tdload'); todayDraw();", "if(!TD){ box.hidden=true; return; } TD.old=day!==now&&!(tdRaw(TD_K)[day]||{}).done; box.classList.remove('tdload'); todayDraw();")
rep("if(new URLSearchParams(location.search).has('today')) box.scrollIntoView({behavior:'smooth',block:'start'})", "if(LAND==='today') box.scrollIntoView({behavior:window.HK_ORIGIN?'smooth':'auto',block:'start'})")   # 共有URLで来た人には、スキャンより上に、すぐ見える位置で出す
rep("const LAND=(()=>{", "const TDD=(()=>{ try{ return new URLSearchParams(location.search).get('d')||''; }catch(_){ return ''; } })();\nconst LAND=(()=>{")
rep("const st=tdStreak(o);\n    const ttl=", "const st=TD.day===jstDay()?tdStreak(tdAll()):0;\n    const ttl=")
rep("${tdDays(o)>1?`<div class=\"tddays\">今日の一戦、<b>${tdDays(o)}</b>日連続で観戦中</div>`:''}<div class=\"tdtmr\" id=\"tdtmr\">明日の一戦を少しだけ…</div>", "${tdDays(tdAll())>1&&TD.day===jstDay()?`<div class=\"tddays\"><b>${tdDays(tdAll())}</b>日連続で観戦中</div>`:''}${window.HK_ORIGIN?'<div class=\"tdtmr\" id=\"tdtmr\">明日の一戦を少しだけ…</div>':''}")
rep("${act}${Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`;", "${act}${window.HK_ORIGIN&&Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`; tdRec();")
rep("if(res&&me.p!==null&&me.p!==undefined){ const st=tdStreak(o);", "if(res&&me.p!==null&&me.p!==undefined){ const st=TD.old?0:tdStreak(tdAll());")
rep("const st=tdStreak({...tdLoad(),[TD.day]:{...me,done:1,hit}});", "const st=TD.day!==jstDay()?0:tdStreak({...tdAll(),[TD.day]:{...me,done:1,hit}});")
rep("function tdShareURL(day,a,b,me,o){ const st=tdStreak(o),", "function tdShareURL(day,a,b,me,o){ const st=day===jstDay()?tdStreak(tdAll()):0,")
rep('id="tdback">今日の一戦の戦績表へ</button>', 'id="tdback">今日の一戦に戻る</button>')
rep("""nb.innerHTML='<button type="button" class="btn big" id="tofree">自由対戦で遊ぶ</button><button type="button" class="btn" id="topref">県を応援する</button>';""", """nb.innerHTML=window.HK_ORIGIN?'<button type="button" class="btn big" id="tofree">自由対戦で遊ぶ</button><button type="button" class="btn" id="topref">県を応援する</button>':'<button type="button" class="btn big" id="toscan">大物に挑む</button><button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>';""")
rep("  if($('#topref')) $('#topref').onclick=", "  if($('#toscan')) $('#toscan').onclick=()=>$('#scan').scrollIntoView({block:'start'});\n  if($('#topref')) $('#topref').onclick=")
rep("if(typeof TD==='undefined'||!TD) return false; const me", "if(typeof TD==='undefined'||!TD||TD.day!==jstDay()) return false; const me")
# 称号・戦績表は、2つの記録を合わせて数える
rep("const o=JSON.parse(localStorage.getItem('hk_today')||'{}')||{}; const days=", "const o=tdAll(); const days=")
for a, b in [('予想を1回当てた', 0), ('予想を10回当てた', 0), ('予想を3日続けて当てた', 0), ('予想を7日続けて当てた', 0)]: rep("'今日の一戦の" + a + "'", "'勝敗の" + a + "'")
rep("let TMR=null;", "function tdRec(){ const e=$('#tdrec'); if(!e||window.HK_ORIGIN) return; const o=tdAll(), w=e.querySelector('details'), on=!!(w&&w.open); e.innerHTML=Object.values(o).some(x=>x&&x.done)?tdCal(o):''; if(on&&e.querySelector('details')) e.querySelector('details').open=true; }\nlet TMR=null;")
rep("\nrenderRec();\n(async()=>{ try{", "\nrenderRec(); tdRec();\n(async()=>{ try{")
# まず1戦観る
rep("""id="scopen">${done?'もう一度挑む':'カメラを開く'}</button>`+`<div class="wd-f">""", """id="scopen">${done?'もう一度挑む':'カメラを開く'}</button><button type="button" class="btn" id="scbw">${(tdRaw(BW_K)[jstDay()]||{}).done?'もう一度観る':'まず1戦観る'}</button>`+`<div class="wd-f">""")
rep("$('#scopen').onclick=()=>{ if(scDone()) scAgain(); scSee(); };", "$('#scopen').onclick=()=>{ if(scDone()) scAgain(); scSee(); }; $('#scbw').onclick=()=>bwOpen();")
rep("const scAgain=()=>{", r"""/* まず1戦観る：用意したモノと本日の大物の試合を、予想してから観る。モノは日替わりで、みんな同じ。勝つ日と負ける日が半々になるように選ぶ */
const BW_L=['ノートパソコン','自転車','自動販売機','ギター','椅子','時計','ラーメン','リモコン','スプーン','消火器','洗濯機','電子レンジ','鏡','手袋','電球','冷蔵庫','鉛筆','枕','扇風機','おにぎり','マグカップ','ぬいぐるみ'];
let BWP=null; async function bwPair(){ const d=jstDay(); if(BWP&&BWP.d===d) return BWP; const b=await loadTitle(scBoss()); if(b<0) return null; const want=hash('bw/'+d)%2===1, sg=sgDay(); let one=null;
  for(const t of BW_L.filter(t=>!sg.includes(t)).sort((x,y)=>hash('bw/'+d+'/'+x)-hash('bw/'+d+'/'+y)).slice(0,10)){ const i=await loadTitle(t).catch(()=>-1); if(i<0||BLOCK.has(i)||isChamp(i)) continue; const x={d,a:i,b}; one=one||x; if((analyze(i,b).r.w===i)===want){ one=x; break; } }
  return BWP=one; }
async function bwOpen(){ const my=++SCT, el=$('#scan'), m=el.querySelector('.sc-msg'); if(m) m.textContent='対戦を準備しています…'; $('#scbw').disabled=true; let x=null; try{ x=await bwPair(); }catch(_){} if(my!==SCT) return; if(!x) return scIdle('読み込めませんでした\n通信の状態を確かめて、もう一度試してください');
  const me=tdRaw(BW_K)[x.d]||{}, go=p=>{ if(!me.done){ const o=tdRaw(BW_K); o[x.d]={p}; tdSave(o,BW_K); } scIdle(); MODE=null; ORIG={k:'watch',d:x.d}; startBattle([x.a,x.b]); }; if(me.done) return go(me.p);
  const nm=i=>esc(F[i][0]); el.innerHTML=`<div class="sechead"><h2>本日の大物</h2><span>${mdJ(x.d)}の対戦</span></div><div class="pdby bw"><div class="tdvs"><div class="tA"><b>${nm(x.a)}</b>${pwTx(x.a)}</div><span class="tvx">vs</span><div class="tB"><b>${nm(x.b)}</b>${pwTx(x.b)}</div></div><div class="tdq">どっちが勝つ？</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${nm(x.a)}</button><button type="button" class="btn pb" data-p="1">${nm(x.b)}</button></div></div><div class="wd-f"><button type="button" class="btn small" id="bwno">予想せずに観る</button><button type="button" class="btn small" id="bwx">戻る</button></div>`;
  el.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>go(+b.dataset.p)); $('#bwno').onclick=()=>go(null); $('#bwx').onclick=()=>scIdle(); el.scrollIntoView({block:'nearest'}); }
function bwDone(c){ const d=c.orig.d, o=tdRaw(BW_K), me=o[d]||{p:null}, w=c.an.r.w, wi=w===null?null:w===c.ai?0:1; if(!me.done){ o[d]={p:me.p,w:wi,done:1,hit:me.p!==null&&me.p!==undefined&&me.p===wi}; tdSave(o,BW_K); achCheck(true); tdRec(); const b=$('#scbw'); if(b) b.textContent='もう一度観る'; }
  const y=o[d], st=d===jstDay()?tdStreak(tdAll()):0, res=$('#res .result'); if(!res||y.p===null||y.p===undefined) return; const n=document.createElement('div'); n.className='tdnote'; n.textContent='予想は'+(y.hit?'当たり！'+(st>1?'（'+(tdTitle(st)?'称号「'+tdTitle(st)+'」・':'')+st+'日連続）':''):'外れでした'); res.prepend(n); }
const scAgain=()=>{""")
rep("if(current.today) setTimeout(()=>todayDone(current),0);", "if(current.today) setTimeout(()=>todayDone(current),0); if(current.orig&&current.orig.k==='watch') setTimeout(()=>bwDone(current),0);")
rep("c&&c.orig&&c.orig.k==='scan'?'本日の大物に挑戦'", "c&&c.orig&&(c.orig.k==='scan'||c.orig.k==='watch')?'本日の大物に挑戦'")
rep("""current.orig&&current.orig.k==='scan'?'<button type="button" class="btn" id="toorig">スキャンに戻る</button>':`""", """current.orig&&current.orig.k==='watch'?'<button type="button" class="btn big" id="bwcam">カメラを開く</button><button type="button" class="btn" id="toorig">スキャンに戻る</button>':current.orig&&current.orig.k==='scan'?'<button type="button" class="btn" id="toorig">スキャンに戻る</button>':`""")
rep("${!TDY&&!M&&!(current.orig&&current.orig.k==='pref')?'<div class=\"reads nextops\"", "${!TDY&&!M&&!(current.orig&&(current.orig.k==='pref'||current.orig.k==='watch'))?'<div class=\"reads nextops\"")
rep("o.k==='scan'?$('#scan').scrollIntoView", "o.k==='scan'||o.k==='watch'?$('#scan').scrollIntoView")
rep("  if($('#todby')) $('#todby').onclick", "  if($('#bwcam')) $('#bwcam').onclick=()=>{ scAudio(); ringClose(); setTimeout(()=>{ if(scDone()) scAgain(); scSee(); },350); };\n  if($('#todby')) $('#todby').onclick")
rep("  const PRF=current.orig&&current.orig.k==='pref'?current.orig:null;", "  if(current.orig&&current.orig.k==='watch') share=share.replace('【百科拳典】','【百科拳典 本日の大物】');\n  const PRF=current.orig&&current.orig.k==='pref'?current.orig:null;")

# ---- 222. スキャンの「文字を読む」をやめる（2026-12-29。作者「プレビューの文字を読むはもう不要なので削除しよう、」）
#   ・スキャンはモノを撮る（写真を選ぶ）形だけ。文字の読み取りの部品（約10MB）・カメラの帯・写真の言葉選びを外す
#   ・画像AIの1日の上限に来たときの案内は「まず1戦観る」にする
def cut(a, b, new=''):   # a から b の手前までを new に置き換える
    global s
    assert s.count(a) == 1, (s.count(a), a[:60]); i = s.index(a); j = s.index(b, i); s = s[:i] + new + s[j:]
cut("let SCM='ob', SCS=null,", "\nconst scGet=", "let SCS=null, SCA=null, SCT=0;   // カメラの映像・音・撮影の回（閉じたら進めて、前の回を止める）")
cut("function scAsk(m,tr){", "// 読み取りの「ピッ」")
cut("/* カメラ：まん中の帯", "/* モノを見分ける：")
cut("/* 写真から読む（カメラが使えないとき）", "document.addEventListener('visibilitychange',()=>{ if(document.hidden&&SCS)")
rep("function scIdle(msg,photo,pic){ photo=photo&&SCM==='tx'; ", "const bwLb=()=>(tdRaw(BW_K)[jstDay()]||{}).done?'もう一度観る':'まず1戦観る';\nfunction scIdle(msg,pic){ ")
rep("${(tdRaw(BW_K)[jstDay()]||{}).done?'もう一度観る':'まず1戦観る'}</button>`+`<div", "${bwLb()}</button><div")
cut('<button type="button" class="btn small" id="sctm">', '</div><div class="sc-msg">写真は画像AI')
rep("$('#sctm').onclick=()=>{ if(scDone()) scAgain(); SCM='tx'; scCam(); }; ", "")
cut(" if(photo){ $('#scph').onclick", " }\n/* まず1戦観る：")
s = s.replace(',false,c);', ',c);').replace("async function scSee(){ scAudio(); SCM='ob';", "async function scSee(){ scAudio();").replace("async function scObFile(f){ SCM='ob';", "async function scObFile(f){")
rep("scIdle(x,false,w.pic)", "scIdle(x,w.pic)")
rep("say:'今日はもう、モノを見分けられません\\n「文字を読む」なら続けられます'", "say:`今日はもう、モノを見分けられません\\n「${bwLb()}」で対戦を楽しめます`")
rep("ob=!!w.pic, say=async x=>{ if(F._ph&&ob){", "say=x=>{ if(F._ph){")
rep(" scBuzz(); if(!ob) await scWait(1600); return false; }; SCL={k:w.k,t:performance.now()};", " scBuzz(); return false; };")
rep("const nx=ob?'ほかのモノを写してください':'ほかの言葉をかざしてください';", "const nx='ほかのモノを写してください';")
rep("  const cam=$('#scan .sc-cam'); scBeep();", "  scBeep();")
rep("SCL.t=performance.now(); if(dead||my!==SCT) return true; scHeadUp(); if(tx) tx.textContent=ob?'次のモノを写してください':cam?'次をかざしてください':'次の言葉を選んでください'; return !cam?false:(await scWait(500),false); }", "if(dead||my!==SCT) return true; scHeadUp(); if(tx) tx.textContent='次のモノを写してください'; return false; }")
rep("nx:!cam?'スキャンに戻る':w.pic?'次を撮る':'次を読む'", "nx:cam?'次を撮る':'スキャンに戻る'")
rep("scIdle('',ph);", "scIdle();")
rep("if(ph||!cam){ scIdle('',true); $('#scan').scrollIntoView({block:'start'}); } else if(SCM==='ob') scSee(); else scCam(); }", "if(cam) scSee(); else $('#scan').scrollIntoView({block:'start'}); }")
rep("const dead=await scFight(t,i,b,!!F._ph,my,w);", "const dead=await scFight(t,i,b,my,w);"); rep("async function scFight(t,i,b,ph,my,w){", "async function scFight(t,i,b,my,w){")
rep(".sc-cam{position:relative;overflow:hidden;border-radius:8px;background:#000;aspect-ratio:4/3}", ".sc-cam{position:relative;overflow:hidden;border-radius:8px;background:#000;aspect-ratio:1}")
cut(".sc-cam video{", ".sc-txt{"); cut(".sc-txt i{", ".sc-ls{", "\n"); cut(".sc-ws{", "#words{padding")
rep(".sc-cam.ob{aspect-ratio:1}.sc-cam.ob::before,.sc-cam.ob::after{display:none}", "")
rep(".sc-cam.ob video{width:100%;", ".sc-cam.ob video{position:absolute;inset:0;width:100%;"); rep(".sc-cam.ob.on::before{display:block;top:0;", ".sc-cam.ob.on::before{content:'';position:absolute;left:0;right:0;z-index:1;top:0;")
rep("物に書いてある言葉をかざして、本日の大物を倒す", "モノを撮って、本日の大物を倒す"); rep("// 読み取りの「ピッ」。", "// 見分けたときの「ピッ」。")
s = s.replace('.sc-cam.ob', '.sc-cam').replace('class="sc-cam ob"', 'class="sc-cam"')

# ---- 223. 枠のはみ出しとずれを直す（2026-12-29。作者「枠がはみ出ているので全体的にレイアウトがおかしくないか見直して」）
#   ・hidden を付けた欄は、どの画面でも必ず隠す（#today などの display の指定が勝って、外したはずの「今日の一戦」が出ていた）
#   ・ボタンと入力欄は、枠と余白を含めて幅を数え、入れ物より広げない。王座戦の欄は折り返す並べ方が残っていて、iPhone の入力欄の幅に全体が引っぱられていた
#   ・図鑑と王座戦のモノは、名前が2行でも戦闘力の高さをそろえる
rep("\n</style>\n</head>", """
[hidden]{display:none!important}
.btn,input,select,textarea{box-sizing:border-box;max-width:100%}
#throne #chf.mn{flex-wrap:nowrap}#throne #chf.mn>:is(#chp,input,.btn){width:100%}
#throne .mn-g a{flex-basis:86px}
.mn-g a{display:flex;flex-direction:column}.mn-g .pwt{margin-top:auto}.mn-g .t{text-wrap:balance}.pwt b{white-space:nowrap}
.bw .tdvs{align-items:end}.bw .tdvs .tvx{align-self:center}.bw .tdvs b,.bw .tdbtn .btn{word-break:keep-all;overflow-wrap:anywhere}
.btn{text-wrap:balance}#throne .msg:empty{display:none}
@media (max-width:350px){.mn-g{grid-template-columns:repeat(3,minmax(0,1fr))}}
</style>
</head>""")
#   ・大物の予想：名前が2行でも戦闘力の高さをそろえ、「・」の後ろで折り返す
rep("const nm=i=>esc(F[i][0]); el.innerHTML=`<div class=\"sechead\"><h2>本日の大物", "const nm=i=>esc(F[i][0]).replace(/・/g,'・<wbr>'); el.innerHTML=`<div class=\"sechead\"><h2>本日の大物")

# ---- 224. トップを「スキャン → モノ図鑑 → 王座戦」に絞り、余興は自由対戦だけにする（2026-12-29。作者「スキャンが中心になった今、自由対戦以下、その他の遊びを残すかどうかを議論したい」→「進めて」）
#   ・都道府県とダークホースは入口を隠すだけ。共有URL（?pref=）や県ダービーの試合から来た人には、その場で出す。大物食いの記録も今までどおり送る
#   ・「あなたの記録」（と、決めている人だけの推し）は、モノ図鑑の欄に入れる
#   ・入口のない遊びの称号・目標は、もう取った人にだけ見せる
#   ・PLiCy 版は今までどおりの並び
rep('<div class="morebox"><h2 class="moreh">', '<div class="morebox"><h2 class="moreh" hidden>')
rep('<details class="more" id="prefx">', '<details class="more" id="prefx" hidden>'); rep('<details class="more" id="dhx">', '<details class="more" id="dhx" hidden>')
cut('<details class="more" id="recx">', '<div id="offs" hidden>')
rep('<div id="wdbox"></div></section>', """<div id="wdbox"></div>
  <details class="more" id="recx"><summary><b>あなたの記録</b><small>戦績・図鑑・称号</small></summary>
  <div id="recb"><div class="record" id="record"></div><div id="tdrec"></div></div>
  <section id="oshi" hidden aria-live="polite"></section>
  </details></section>""")
rep("\n</style>\n</head>", """
#recb{display:flex;flex-direction:column;gap:12px;padding:4px 0 12px}#words #recx{margin-bottom:-12px;border-bottom:0}#words #recb .mine .you{display:none}#words #oshi>.sechead{display:flex}#words #oshi{padding:16px 0;border-top:1px solid var(--line)}
</style>
</head>""")
rep("const d=this.closest&&this.closest('details.more'); if(d&&!d.open) d.open=true;", "const d=this.closest&&this.closest('details.more'); if(d){ d.hidden=false; if(!d.open) d.open=true; }")
rep("if(window.HK_ORIGIN){ const w=$('#words'), ", "if(LAND==='pref') $('#prefx').hidden=false;\nif(window.HK_ORIGIN){ $('#offs').before($('#recx')); $('#recb').className='card'; $('#recb').style.padding='16px'; $('#oshi').className='card'; for(const q of ['.moreh','#prefx','#dhx']) $(q).hidden=false; const w=$('#words'), ")
# 入口のない遊びへの案内を外す
rep("if(!s||current!==c||!j||!j.ok) return; s.innerHTML=", "if(!s||current!==c||!j||!j.ok||!window.HK_ORIGIN) return; s.innerHTML=")
rep("{ if(x.t&&x.t[id]) continue; const T=", "{ if(x.t&&x.t[id]||id==='dh'&&!window.HK_ORIGIN) continue; const T=")
rep("const TL=oshiTL(x), got=", "const TL=oshiTL(x).filter(a=>window.HK_ORIGIN||a[0]!=='dh'||x.t&&x.t.dh), got=")
rep("function achBind(){", "const achL=a=>window.HK_ORIGIN?ACHS:ACHS.filter(x=>x[0][0]!=='p'||a.got[x[0]]);   // p：都道府県の称号\nfunction achBind(){")
rep("Object.keys(a.got).filter(k=>ACHS.some(x=>x[0]===k)).length+'／'+ACHS.length", "achL(a).filter(x=>a.got[x[0]]).length+'／'+achL(a).length")
cut("  const got=ACHS.filter(x=>a.got[x[0]]).length;", "\n  dl.innerHTML=`<div class=\"dexh\"><h2>称号", "  const LS=achL(a), got=LS.filter(x=>a.got[x[0]]).length;")
rep("<b>${got}</b>／${ACHS.length}</div>", "<b>${got}</b>／${LS.length}</div>"); rep("(got/ACHS.length*100)", "(got/LS.length*100)"); rep("${ACHS.map(([id,nm,cd])", "${LS.map(([id,nm,cd])")

# ---- 225. 自由対戦の選手を、都道府県からも選べるようにする（2026-12-29。作者「自由対戦で、選手を選ぶ際に都道府県から選べるようにもするのはどうだろう？」）
#   ・県を選ぶと、その県の記事が1つ入り、となりの欄で人物・名所・自然・名物・文化から選び直せる。県を選んでいる側は、ランダム・おまかせもその県の中から選ぶ
#   ・一覧は「都道府県を応援」と同じもの（約100KB）を、県を選んだときに初めて読む。勝敗の計算は変えない
rep("  <div class=\"pmsg\" aria-live=\"polite\"></div>\n  ${i===null?'<div class=\"empty\">'", "  <div class=\"ppk\"><select data-pp=\"${side}\" aria-label=\"${side===0?'青コーナー':'赤コーナー'}の都道府県\"><option value=\"\">都道府県から選ぶ</option>${PREFS.map(p=>`<option${ppOf(side)===p?' selected':''}>${p}</option>`).join('')}</select>${ppOpt(side)}</div>\n  <div class=\"pmsg\" aria-live=\"polite\"></div>\n  ${i===null?'<div class=\"empty\">'")
rep("function renderPick(side){", """const PPK=[null,null]; let PPR=null;   // 県から選んだ記事（県と記事）。ほかの方法で選び直したら、県の選択は外れる
const ppOf=side=>{ const x=PPK[side]; return x&&x.i===sel[side]?x.p:''; };
const ppOpt=side=>{ const p=ppOf(side), R=PPR&&PPR[p]; if(!R) return ''; const nm=t=>esc(t.replace(/ \\(.*\\)$/,'')); return `<select data-pt="${side}" aria-label="${p}の記事"><option value="">記事を選ぶ</option>${PCATS.filter(c=>(R[c]||[]).length).map(c=>`<optgroup label="${c}">${R[c].map(t=>`<option value="${esc(t)}">${nm(t)}</option>`).join('')}</optgroup>`).join('')}</select>`; };
// 県 p の記事を1つ入れる。t がなければ、種類を等しい割合で選び、その中から選ぶ
async function ppPut(side,p,t){ const say=x=>{ const m=(side===0?$('#pickA'):$('#pickB')).querySelector('.pmsg'); if(m) m.textContent=x; }; PPR=await prefLoad(); const R=PPR[p]; if(!R){ PPR=null; renderPick(side); say('読み込めませんでした。もう一度選んでください'); return false; }
  const C=PCATS.filter(c=>(R[c]||[]).length); let bad=''; for(let k=0;k<(t?1:12);k++){ const L=R[C[Math.floor(Math.random()*C.length)]], x=t||L[Math.floor(Math.random()*L.length)]; let i=-1; try{ i=await loadTitle(x); }catch(_){}
    if(i<0||BLOCK.has(i)){ bad='この記事は、いまは選べません'; continue; } if(isChamp(i)){ bad='いまの王者なので、自由対戦には出せません'; continue; } if(i===sel[1-side]){ bad='相手と同じ記事です'; continue; }
    PPK[side]={p,t:x,i}; sel[side]=i; streak={idx:null,n:0}; renderPick(side); updateFight(); return true; }
  renderPick(side); say(bad||'読み込めませんでした。もう一度選んでください'); return false; }
const ppRnd=async(side,ex)=>{ const p=ppOf(side); if(p&&await ppPut(side,p)) return; sel[side]=await rnd(ex); };
function renderPick(side){""")
rep("  el.querySelector('[data-rnd]').onclick=async()=>{ sel[side]=await rnd([sel[1-side]]);", "  { const a=el.querySelector('[data-pp]'), b=el.querySelector('[data-pt]'); a.onchange=()=>{ if(a.value) ppPut(side,a.value); else { PPK[side]=null; renderPick(side); updateFight(); } }; if(b) b.onchange=()=>{ if(b.value) ppPut(side,ppOf(side),b.value); }; }\n  el.querySelector('[data-rnd]').onclick=async()=>{ await ppRnd(side,[sel[1-side]]);")
rep("$('#omakase').onclick=async()=>{ sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]);", "$('#omakase').onclick=async()=>{ await ppRnd(0,[]); await ppRnd(1,[sel[0]]);")
rep("\n</style>\n</head>", "\n.ppk{display:flex;gap:8px}.ppk select{flex:1 1 0;min-width:0;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--ink);text-overflow:ellipsis}\n</style>\n</head>")

# ---- 226. 図鑑・称号・記録を、撮ることに合わせる（2026-12-29。作者「記録や称号、図鑑もスキャンの要素に合わせて見直した方がいいか？」→「進めて」「既にとった称号と記録も、もう存在しないのであれば削除してOK」）
#   ・記録：見つけた種類・倒した大物・王座に就いた回数。図鑑はモノ図鑑と技図鑑の2つ（選手図鑑は入口を隠す。端末の記録は残す）
#   ・称号：集めた数・棚・大物・さがしもの・王座をほめる。観戦数・番狂わせ・連勝・夜中・都道府県の称号は出さない。技と予想の称号は引き継ぐ
#   ・難しさの目安（身近なモノ156個×大物28体）：1種類だけで討伐できるのは約4%（9個）、3分の1以下の戦闘力で会心は約7%、討伐までは中央値6種類・10種類以上は約1割
#   ・大物の記録は hk-mrec。同じ日に倒し直しても1体と数える
#   ・PLiCy 版はスキャンがないので、今までの記録・図鑑・称号のまま
rep("const ACHS=[\n", """const ACHS=!window.HK_ORIGIN?[
 ['x1','はじめての1枚','モノを1つ撮った',s=>s.m>=1,'撮る'],['x10','見習い収集家','モノを10種類集めた',s=>s.m>=10],['x30','収集家','モノを30種類集めた',s=>s.m>=30],['x100','百種の主','モノを100種類集めた',s=>s.m>=100],['x300','歩く百科事典','モノを300種類集めた',s=>s.m>=300],
 ['xs6','棚めぐり','6つの棚にモノを入れた',s=>s.sh>=6],['xs12','全館制覇','12の棚すべてにモノを入れた',s=>s.sh>=12],['xa','小さな動物園','生きものを10種類集めた',s=>s.sc.a>=10],['xf','食いしん坊','食べもの・飲みものを10種類集めた',s=>s.sc.f>=10],['xt','道具箱','文具と道具を10種類集めた',s=>s.sc.s>=10],
 ['xp','規格外','戦闘力10,000以上のモノを撮った',s=>s.hi>=10000],['xl','能ある鷹','戦闘力500未満のモノを撮った',s=>s.lo<500],
 ['k1','初討伐','大物を1体倒した',s=>s.k>=1,'大物'],['k10','大物ハンター','大物を10体倒した',s=>s.k>=10],['kall','大物総なめ','すべての大物を倒した',s=>s.kall],['ko','一撃必殺','1種類だけで大物を討伐した',s=>s.r.one],['kx','総力戦','10種類以上で大物を討伐した',s=>s.r.many],
 ['kl','大金星','大物の3分の1以下の戦闘力で、会心を出した',s=>s.r.low],['kw','とどめの一刺し','戦闘力1,000未満のモノで、とどめを刺した',s=>s.r.weak],
 ['g3','さがしもの上手','きょうのさがしものを3つとも見つけた',s=>s.r.g3,'さがしものと王座'],['th1','王座奪取','撮ったモノで王座を奪った',s=>s.r.th>=1],['th5','王座の常連','王座を5回奪った',s=>s.r.th>=5],
 ['d10','技マニア見習い','技図鑑を10種類集めた',s=>s.dex>=10,'技'],['d50','技マニア','技図鑑を50種類集めた',s=>s.dex>=50],['d100','技博士','技図鑑を100種類集めた',s=>s.dex>=100],['d200','技の生き字引','技図鑑を200種類集めた',s=>s.dex>=200],
 ['r1','激レアハンター','激レアの技を1つ見た',s=>s.rare>=1],['r10','激レア収集家','激レアの技を10種類見た',s=>s.rare>=10],['r30','激レア王','激レアの技を30種類見た',s=>s.rare>=30],
 ['kd','全系統制覇','打撃・召喚・連撃・守り・回復・縛る・鈍らせる・速さの技を、それぞれ1つ以上見た',s=>s.kinds>=8],['big','ド派手好き','とどめの必殺技を見た',s=>s.fl.big],['draw','痛み分け','引き分けを見た',s=>s.fl.draw],
 ['t1','予想屋デビュー','勝敗の予想を1回当てた',s=>s.th>=1,'予想'],['t10','予想屋','勝敗の予想を10回当てた',s=>s.th>=10],['ts3','三連単','勝敗の予想を3日続けて当てた',s=>s.ts>=3],['ts7','千里眼','勝敗の予想を7日続けて当てた',s=>s.ts>=7]]:[
""")
rep("async function achState(){", """/* 大物・さがしもの・王座の記録（この端末だけ。hk-mrec = {b:{大物:倒した日数}, d:最後に倒した日, one・many・low・weak・g3:一度でもあれば1, th:王座を奪った回数}） */
const mrGet=()=>{ let o=null; try{ o=JSON.parse(localStorage.getItem('hk-mrec')||'null'); }catch(_){} o=o&&typeof o==='object'&&!Array.isArray(o)?o:{}; if(!o.b||typeof o.b!=='object') o.b={}; if(o.th===undefined){ const N=new Set(mnList().map(e=>e[1][0])); o.th=(lsJ('hk-mych')||[]).filter(x=>x&&x.r==='win'&&N.has(x.t)).length; } return o; };   // th がまだないとき：この端末に残っている挑戦の記録から、撮ったモノで勝った分を数える
const mrPut=o=>{ try{ localStorage.setItem('hk-mrec',JSON.stringify(o)); }catch(_){} mrDraw(); }, mrKill=o=>Object.values(o.b).reduce((a,n)=>a+(+n||0),0);
function mrDraw(){ const o=mrGet(), put=(q,n)=>{ const e=$(q); if(e) e.textContent=n.toLocaleString('ja-JP'); }; put('#mr1',mnList().length); put('#mr2',mrKill(o)); put('#mr3',+o.th||0); }
// 今日の大物との試合を記録する（s：今日の残りの体力など。x：いまの1戦）
function mrScan(s,x){ const o=mrGet(), dead=s.max>0&&s.hp<=0; if(dead&&o.d!==s.d){ o.d=s.d; o.b[s.b]=(+o.b[s.b]||0)+1; } if(dead&&s.used.length===1) o.one=1; if(dead&&s.used.length>=10) o.many=1; if(sgDay().every(t=>Array.isArray(s.sg)&&s.sg.includes(t))) o.g3=1; if(x){ if(dead&&x.p<1000) o.weak=1; if(x.win&&x.p*3<=x.q) o.low=1; } mrPut(o); }
const mrState=()=>{ if(window.HK_ORIGIN) return {}; const o=mrGet(), L=mnList(), sc={}, P=L.map(e=>e[1][4]).filter(n=>n>0); for(const e of L){ const k=mcOf(e[0],e[1]); sc[k]=(sc[k]||0)+1; } return {m:L.length,sc,sh:MC.filter(m=>sc[m[0]]).length,hi:Math.max(0,...P),lo:Math.min(1e9,...P),k:mrKill(o),kall:SC_BOSS.every(t=>o.b[t]>0),r:o}; };
async function achState(){""")
rep("{b:rec.battles,u:rec.upsets,best:rec.best,dex:", "{...mrState(),b:rec.battles,u:rec.upsets,best:rec.best,dex:")
s = re.sub(r"const achL=a=>window\.HK_ORIGIN\?[^\n]*", "const achL=()=>ACHS;", s, count=1)
rep("${LS.map(([id,nm,cd])=>`<li class=", "${LS.map(([id,nm,cd,,gp])=>`${gp?`<li class=\"ah\">${gp}</li>`:''}<li class=")
rep("\n</style>\n</head>", "\n.achl li.ah{border:0;padding:0;margin-top:14px;opacity:1;font-family:var(--f-display);font-size:18px;grid-column:1/-1}#words #recb .you{display:none}#wdbox:has(>.sechead:only-child)+#recx{border-top:0;margin-top:-12px}\n</style>\n</head>")
rep("function renderRec(){ ", """function renderRec(){ if(!window.HK_ORIGIN){ $('#record').innerHTML=`<div class="mine">${[['mr1','見つけた種類'],['mr2','倒した大物'],['mr3','王座に就いた回数']].map(x=>`<span class="st"><b id="${x[0]}">0</b><small>${x[1]}</small></span>`).join('')}</div><div class="cols">${[['dexbtn','技図鑑','dexp'],['achbtn','称号','achp']].map(x=>`<button type="button" class="btn small colb" id="${x[0]}"><span>${x[1]}</span><span class="dexp" id="${x[2]}"></span></button>`).join('')}</div>`; setTimeout(mrDraw,0); dexBind(); achBind(); return; }
  """)
rep("try{ if(current) plRec(", "try{ if(current&&window.HK_ORIGIN) plRec(")
rep("setTimeout(()=>achCheck(true),1800);", "setTimeout(()=>achCheck(true),current&&current.orig&&current.orig.live&&current.orig.live.dead?4300:1800);")   # 討伐の演出が終わってから知らせる
rep("if(dead&&(!o.best||o.used.length<o.best)) o.best=o.used.length; scSet(o);", "if(dead&&(!o.best||o.used.length<o.best)) o.best=o.used.length; scSet(o); mrScan(o,{p,win,q:scPw(b)});")
rep("  myChAdd(d);\n", "  { const o=window.HK_ORIGIN?null:mrGet(); myChAdd(d); if(o&&d.result==='win'){ o.th=(+o.th||0)+1; mrPut(o); } }\n")
rep("setTimeout(()=>achCheck(false),1500);", "setTimeout(()=>{ if(!window.HK_ORIGIN&&scDone()&&mrGet().d!==jstDay()) mrScan(scGet()); achCheck(false); },1500);")   # この形になる前に、今日の大物を倒していた人の分
rep("<small>戦績・図鑑・称号</small>", "<small>戦績・技図鑑・称号</small>")
rep("a=achGet(), now=new Date().toISOString().slice(0,10), nw=[];", "a=achGet(), now=jstDay(), nw=[];")   # 朝9時までに取った称号が、前の日の日付になっていた
rep("if(!el||window.HK_ORIGIN) return; thPick(); const L=mnList(), n=L.length,", "if(!el||window.HK_ORIGIN) return; thPick(); mrDraw(); const L=mnList(), n=L.length,")

# ---- 227. モノ図鑑のモノで、替わった大物にもう一度挑めるようにする（2026-12-29。作者「1は、繰り返しやっても楽しくない。ただ、相手が変わってから再度同じ選手でチャレンジするのはありだね」）
#   ・大物は日替わり。同じ大物に同じモノで挑めるのは1回だけ（撮って戦わせた分も、討伐したあとの挑み直しも合わせて数える。hk-scan4 の fd）
#   ・スキャンの上限に達したときも、まだ挑めるモノがあれば、ここへ案内する
#   ・さがしものの追い打ちと、討伐の腕前の称号（一撃必殺・総力戦・大金星・とどめの一刺し）は、撮って戦ったときだけ
rep("const scAgain=()=>{ const o=scGet(); scSet({...o,max:0,hp:0,used:[],nw:0}); };", """const scAgain=()=>{ const o=scGet(); scSet({...o,max:0,hp:0,used:[],nw:0,bk:0}); };
const scFd=()=>{ const o=scGet(); return [...(Array.isArray(o.fd)?o.fd:[]),...o.used.map(u=>u[0])]; };   // 今日の大物に、もう挑んだモノ
const bkList=()=>{ const f=new Set([...scFd(),scBoss()]); return mnList().filter(e=>!f.has(e[0])); };
const bkPic=t=>new Promise(ok=>{ const p=mnGet()[t]; if(!/^data:image\\/jpeg;base64,[A-Za-z0-9+\\/=]+$/.test(p||'')) return ok(null); const im=new Image(); im.onload=()=>{ const c=document.createElement('canvas'); c.width=im.width; c.height=im.height; c.getContext('2d').drawImage(im,0,0); ok(c); }; im.onerror=()=>ok(null); im.src=p; });
/* モノ図鑑のモノで、本日の大物に挑む */
async function bkGo(t){ const x=wdGet()[t]; if(!Array.isArray(x)||!x[3]) return; scAudio(); scStop(); if(scDone()) scAgain(); scIdle(); const my=++SCT, pic=await bkPic(t), w={w:x[0],k:t,pic,proof:x[3],shelf:'',bk:1}; if(my!==SCT||await scPick(w,t,{_ph:true},my)||my!==SCT) return;
  scIdle(); if(w.go!=='again'||!bkList().length) return;
  for(let k=0;k<40&&RINGIGN;k++) await scWait(50);   // 試合を閉じたときの「履歴を1つ戻る」が届く前に開くと、その戻るで閉じてしまう
  await scWait(30); if(my===SCT&&!ringOn()&&!document.querySelector('dialog[open]')) bkOpen(); }
function bkOpen(){ let dl=$('#bkdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='bkdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','図鑑から選ぶ'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const L=bkList(); dl.innerHTML=`<div class="dexh"><h2>図鑑から選ぶ</h2><button type="button" class="btn small" id="bkx">閉じる</button></div><div class="dexsum" style="margin-bottom:12px"><b>${L.length}</b>種類が挑める</div>${mnGrid(L)}`;
  $('#bkx').onclick=()=>dl.close(); dl.querySelectorAll('[data-wd]').forEach(a=>{ a.removeAttribute('aria-pressed'); a.onclick=e=>{ e.preventDefault(); dl.close(); bkGo(a.dataset.wd); }; }); if(!dl.open) dl.showModal(); dl.scrollTop=0; mnFill(L); }""")
rep("""id="scobf" accept="image/*" hidden></div>""", """id="scobf" accept="image/*" hidden>${bkList().length?'<button type="button" class="btn small" id="scbk">図鑑から選ぶ</button>':''}</div>""")
rep("$('#scbw').onclick=()=>bwOpen();", "$('#scbw').onclick=()=>bwOpen(); if($('#scbk')) $('#scbk').onclick=()=>bkOpen();")
rep("\\n「${bwLb()}」で対戦を楽しめます`", "\\n${bkList().length?'「図鑑から選ぶ」で、集めたモノが挑めます':`「${bwLb()}」で対戦を楽しめます`}`")
rep("const nx='ほかのモノを写してください'; if(t===scBoss())", "const nx=w.bk?'ほかのモノを選んでください':'ほかのモノを写してください'; if(t===scBoss())")
rep("if(scGet().used.some(u=>u[0]===t)) return say(`「${w.w}」はもう使いました\\n${nx}`);", "if(scFd().includes(t)) return say(`「${w.w}」は、もうこの大物に挑みました\\n${nx}`);")
rep("o.used.push([t,name,dmg]); if(w.sg)", "o.fd=[...new Set([...scFd(),t])]; o.used.push([t,name,dmg]); if(w.bk) o.bk=1; if(w.sg)")
rep("const isNew=!!w.proof&&wdAdd(", "const isNew=!!w.proof&&!w.bk&&wdAdd("); rep("if(w.proof){ mnPut(t,w.pic); wdDraw(); }", "if(w.proof&&!w.bk) mnPut(t,w.pic);")
rep("scSet(o); mrScan(o,{p,win,q:scPw(b)});", "scSet(o); mrScan(o,{p,win,q:scPw(b)}); if(w.proof) wdDraw();")
rep("nx:cam?'次を撮る':'スキャンに戻る'", "nx:cam?'次を撮る':w.bk&&bkList().length?'次を選ぶ':'スキャンに戻る'")
rep("  if(!dead||my!==SCT) return dead; scStop(); scIdle();", "  w.go=L.go; if(!dead||my!==SCT) return dead; scStop(); scIdle();")
rep("if(dead&&s.used.length===1) o.one=1; if(dead&&s.used.length>=10) o.many=1;", "if(dead&&!s.bk&&s.used.length===1) o.one=1; if(dead&&!s.bk&&s.used.length>=10) o.many=1;")
rep("if(x){ if(dead&&x.p<1000)", "if(x&&!s.bk){ if(dead&&x.p<1000)")
rep("ko','一撃必殺','1種類だけで大物を討伐した'", "ko','一撃必殺','撮ったその場で、1種類だけで大物を討伐した'"); rep("'10種類以上で大物を討伐した'", "'その日に撮った10種類以上で大物を討伐した'")
# モノ図鑑で選んだモノから、そのまま挑む
rep("""    <div class="two"><button type="button" class="btn" id="wdth">""", """    ${one[0]===scBoss()?'':scFd().includes(one[0])?'<button type="button" class="btn big" disabled>大物に挑戦ずみ</button>':'<button type="button" class="btn big" id="wdbk">大物に挑む</button>'}<div class="two"><button type="button" class="btn" id="wdth">""")
rep("  $('#wdth').onclick=()=>{ if(!THRONE)", "  if($('#wdbk')) $('#wdbk').onclick=()=>bkGo(t);\n  $('#wdth').onclick=()=>{ if(!THRONE)")

# ---- 228. 撮ったモノだけで倒した大物に、金の印（2026-12-29。作者の感想待ち）
#   その日に撮ったモノだけで（モノ図鑑のモノを使わずに）倒した大物に付く。強さや勝敗には関わらない。記録は hk-mrec の g（{大物:1}）。大物の一覧は「大物図鑑」
rep("o.b[s.b]=(+o.b[s.b]||0)+1; } if(dead&&!s.bk&&s.used.length===1)", "o.b[s.b]=(+o.b[s.b]||0)+1; } if(dead&&!s.bk) o.g[s.b]=1; if(dead&&!s.bk&&s.used.length===1)")
rep("if(!o.b||typeof o.b!=='object') o.b={}; if(o.th===undefined)", "if(!o.b||typeof o.b!=='object') o.b={}; if(!o.g||typeof o.g!=='object'){ o.g={}; const n=lsJ('hk-scan4')||{}; for(const t in o.b) if(!(n.bk&&n.b===t)) o.g[t]=1; } if(o.th===undefined)")   # g がまだない端末：モノ図鑑から挑めるようになる前の討伐は、どれも撮ったモノだけ
rep("const mrState=()=>{ if(window.HK_ORIGIN)", r"""const gmTx=()=>'<i class="gm" role="img" aria-label="金の印">金</i>';
function bsBind(){ const b=$('#bsbtn'); if(b) b.onclick=bsOpen; }
function bsOpen(){ const o=mrGet(), n=SC_BOSS.filter(t=>o.b[t]>0).length, g=SC_BOSS.filter(t=>o.g[t]).length; let dl=$('#bsdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='bsdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','大物図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  dl.innerHTML=`<div class="dexh"><h2>大物図鑑</h2><button type="button" class="btn small" id="bsx">閉じる</button></div><div class="dexsum"><b>${n}</b>／${SC_BOSS.length}<span>${gmTx()} ${g}</span></div><div class="dexbar"><i style="width:${(n/SC_BOSS.length*100).toFixed(1)}%"></i></div><div class="fsub" style="margin-bottom:10px">その日に撮ったモノだけで倒すと、金の印</div><ul>${SC_BOSS.map(t=>o.b[t]>0?`<li class="got${o.g[t]?' t2':''}"><b>${esc(t)}${o.g[t]?gmTx():''}</b></li>`:'<li><b>？？？</b></li>').join('')}</ul>`;
  $('#bsx').onclick=()=>dl.close(); if(!dl.open) dl.showModal(); dl.scrollTop=0; }
const mrState=()=>{ if(window.HK_ORIGIN)""")
rep("put('#mr2',mrKill(o));", "put('#mr2',mrKill(o)); { const p=$('#bsp'); if(p){ p.textContent=SC_BOSS.filter(t=>o.b[t]>0).length+'／'+SC_BOSS.length; colP(p); } }")
rep("${[['dexbtn','技図鑑','dexp'],['achbtn','称号','achp']].map(", "${[['bsbtn','大物図鑑','bsp'],['dexbtn','技図鑑','dexp'],['achbtn','称号','achp']].map(")
rep("setTimeout(mrDraw,0); dexBind(); achBind(); return; }", "setTimeout(mrDraw,0); bsBind(); dexBind(); achBind(); return; }")
rep('<b>${esc(scBn())}</b><div class="sc-hp"', '<b>${esc(scBn())}${mrGet().g[scBoss()]?gmTx():\'\'}</b><div class="sc-hp"')
rep("種類で討伐</h3>${o.nw?", "種類で討伐</h3>${o.bk?'':`<small>${gmTx()} 撮ったモノだけで討伐</small>`}${o.nw?")
rep('<div class="fko">討伐</div>', '<div class="fko">討伐${L.o.bk?\'\':\'<i class="gm">金</i>\'}</div>')
rep("</style>", """.dexdlg li.got,.dexdlg li.got b{color:#111}.dexdlg li.got small{color:#555}
.gm{display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;width:22px;height:22px;margin-left:6px;vertical-align:middle;border:2px solid #7a5a00;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff3b0 0,#ffd400 45%,#d79a00 100%);color:#4a3500;font-family:var(--f-display);font-style:normal;font-weight:400;font-size:12px;line-height:1}.sc-end small .gm,.dexsum .gm{margin-left:0}.dexsum .gm{margin-right:2px}
.fell .fko{position:relative}.fell .fko .gm{position:absolute;right:-26px;top:-34px;width:84px;height:84px;margin:0;border-width:5px;font-size:44px;-webkit-text-stroke:0;text-shadow:none;transform:rotate(12deg);animation:fellGm .3s 1.75s cubic-bezier(.5,0,.8,.6) both}@keyframes fellGm{from{opacity:0;transform:rotate(-20deg) scale(3)}to{opacity:1;transform:rotate(12deg)}}
@media (max-height:520px){.fell .fko .gm{width:46px;height:46px;font-size:24px;top:-14px;right:-30px;border-width:3px}}
</style>""")

# ---- 230. スマホの中で先に見分ける（2026-12-29。作者「スキャンできる回数を増やしてから考えるよ」）
#   ・カメラを開くか写真を選んだときに、裏で端末の目（lib/eye/ 約10MB。2回目からは端末に残ったものを使う）を読み込む。そろうまでは今までどおりサーバーに聞くので、待たせない
#   ・端末の目に自信があれば、写真を送らず記事名だけを /api/see に届け、「撮った証し」をもらう。迷ったらサーバーの画像AIに聞く
#   ・画像AIの1日の上限に来たあとも、よくあるモノは続けて撮れる（境目を少しゆるめる）
#   ・通信量の節約を選んでいる端末と、PLiCy に載せた版では使わない。lib/eye/ を直したら EY_V を増やす
#   ・2：犬種や和傘など、細かい種類（tools/fine.txt）も答える。自信がなければ「傘」のような大きな名前で答える（2026-12-29。作者「傘の種類を分けるのはわかりやすいけど、無料枠を消費するよね」）。サーバーに送る写真は増えない
rep("async function scName(c,n){", """const EY_V=2; let EYW=null, EYR=false, EYN=0; const EYQ=new Map();
function eyOn(){ if(EYW!==null||window.HK_ORIGIN||navigator.connection&&navigator.connection.saveData) return; const off=()=>{ if(EYW) EYW.terminate(); EYW=false; EYR=false; EYQ.forEach(f=>f(null)); EYQ.clear(); };
  try{ EYW=new Worker('lib/eye/worker.mjs?v='+EY_V,{type:'module'}); EYW.onerror=off; EYW.onmessage=e=>{ const d=e.data; if(d.ready) EYR=true; else if(d.dead) off(); else { const f=EYQ.get(d.id); EYQ.delete(d.id); if(f) f(d.r); } }; }catch(_){ EYW=false; } }
// 写真 → {sure:自信がある, loose:たぶん合っている, titles:記事名}。使えないときと、3秒で終わらないときは null
function eyLook(c){ if(!EYR) return Promise.resolve(null); const k=document.createElement('canvas'), x=k.getContext('2d',{willReadFrequently:true}), id=++EYN; k.width=k.height=224; x.imageSmoothingQuality='high'; x.drawImage(c,0,0,224,224); const px=x.getImageData(0,0,224,224).data;
  return new Promise(f=>{ EYQ.set(id,f); setTimeout(()=>{ if(EYQ.delete(id)) f(null); },3000); EYW.postMessage({id,px},[px.buffer]); }); }
async function scName(c){ const e=await eyLook(c).catch(()=>null); if(e&&e.sure){ const r=await scAskAI(c,0,e.titles); if(!r.say) return r; } const r=await scAskAI(c); if(!r.off||!e) return r; if(e.loose){ const q=await scAskAI(c,0,e.titles); if(!q.say) return q; } return {say:'見分けられませんでした\\nよくあるモノを、大きく写してください'}; }
async function scAskAI(c,n,eye){""")
rep("body:JSON.stringify({img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId()})", "body:JSON.stringify(eye?{eye,client:clientId()}:{img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId()})")
rep("if(!n&&ac.signal.aborted) return scName(c,1);", "if(!n&&ac.signal.aborted) return scAskAI(c,1,eye);")
rep("async function scSee(){ scAudio();", "async function scSee(){ scAudio(); eyOn();")
rep("写真は画像AIに送って見分けます</div>`;", "端末で見分けられない写真は、画像AIに送ります</div>`;")
rep("まん中の正方形を1枚撮って画像AIに送り、返ってきた名前の記事で1戦する。", "まん中の正方形を1枚撮り、端末の目か画像AIが答えた名前の記事で1戦する。")
rep("async function scObFile(f){ const my=++SCT,", "async function scObFile(f){ eyOn(); const my=++SCT,")

# ---- 231. 討伐の瞬間を、もっとド派手にする（2026-12-29。作者「討伐時の演出をもっとド派手にして」）
#   いっしょに削ったモノたちの総攻撃 → とどめの一撃で一瞬白くなって止まる（白い面は次の背景の下に置き、コマ落ちで残っても見えない）→ 大物の名前が砕け散る → 「討」「伐」が1文字ずつ落ちる → 花火と金の紙吹雪。約5.5秒。217番の流れを置きかえる
#   破片・火花・光の筋・紙吹雪は canvas に描く（重い端末では粒を自動で減らす）。画面全体が白く光るのは2回だけにする（光の点滅が苦手な人のため）
#   押せばすぐ閉じ、音もそこで止まる。動きを減らす設定では、動かない「討伐」の画面だけを出す
cut(".fell{position:fixed;inset:0;", ".sc-er{display:flex;gap:12px;", r""".fell{position:fixed;inset:0;z-index:62;overflow:hidden;cursor:pointer;touch-action:none;background:#0b0408;color:#fff;animation:fellOut .4s 5.1s ease-in both}
.fell .fst,.fell .fst>*{position:absolute;inset:0}.fell .fst{animation:fellSh .5s 1.52s linear both,fellSh2 .22s 1.98s linear,fellSh2 .3s 2.24s linear}
.fell .fbk{background:radial-gradient(circle at 50% 50%,#a3131f 0,#4a0710 38%,#0b0408 78%);animation:fellIn .2s both}
.fell .fst>:is(.fbk,.fiv,.fwin){inset:-30px}.fell canvas{width:100%;height:100%;pointer-events:none}
.fell .fnm{display:flex;align-items:center;justify-content:center;text-align:center;font-family:var(--f-display);line-height:1.12;white-space:nowrap;animation:fellNmIn .22s cubic-bezier(.5,0,.8,.6) both,fellHide .01s 1.5s forwards}
.fell .fnm span{display:block;text-shadow:0 0 26px rgba(255,60,40,.9);animation:fellTr .07s .3s linear 18 alternate,fellInk .2s 1.32s steps(1) forwards}
.fell .fst>.fat{inset:auto;left:50%;top:50%;width:92px;height:92px;margin:-46px 0 0 -46px;object-fit:cover;border:4px solid #fff;border-radius:10px;box-shadow:0 0 0 3px #111;animation:fellAt .42s cubic-bezier(.6,0,.9,.6) both}
.fell .fst>.fat.z{width:180px;height:180px;margin:-90px 0 0 -90px;border-width:7px;border-radius:14px;box-shadow:0 0 0 4px #111,0 0 60px 20px rgba(255,212,0,.8);animation:fellZ .45s 1.05s cubic-bezier(.6,0,.8,.5) both}
.fell .fiv{background:#fff;opacity:0;animation:fellIv .16s 1.32s steps(1) forwards}
.fell .ffl{background:#fff;opacity:0;animation:inFlash .5s 1.5s ease-out forwards}
.fell .fwin{animation:fellIn .25s 1.6s both;background:radial-gradient(circle at 50% 42%,#fff3a0 0,#ffd400 18%,#ff7a00 58%,#b3121a 100%)}
.fell .fbox{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:20px;padding:0 20px}
.fell .fko{position:relative;font-family:var(--f-display);font-size:min(44vw,230px);line-height:1;white-space:nowrap;transform:rotate(-6deg)}
.fell .fko b{display:inline-block;font-weight:400;color:#fff;-webkit-text-stroke:16px #111;paint-order:stroke fill;text-shadow:0 10px 0 #111,0 0 0 #111;animation:fellKo .22s 1.76s cubic-bezier(.5,0,.8,.6) both}.fell .fko b+b{animation-delay:2.02s}
.fell .fby{display:flex;flex-direction:column;align-items:center;gap:8px;max-width:100%;animation:fellPop .35s 2.5s cubic-bezier(.3,1.7,.5,1) both}
.fell .fby img{width:140px;height:140px;object-fit:cover;border:6px solid #fff;border-radius:12px;box-shadow:0 0 0 4px #111,0 0 44px 14px rgba(255,240,140,.9)}
.fell .fby span{max-width:100%;box-sizing:border-box;background:#111;color:#fff;font-weight:900;font-size:20px;line-height:1.35;padding:5px 16px;border-radius:6px;text-align:center;overflow-wrap:anywhere}.fell .fby small{color:var(--hl);font-size:14px;margin-right:8px}
.fell .fal{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;max-width:330px}.fell .fal img{width:46px;height:46px;object-fit:cover;border:3px solid #fff;border-radius:8px;box-shadow:0 0 0 2px #111;animation:fellPop .3s cubic-bezier(.3,1.7,.5,1) both}
@keyframes fellOut{to{opacity:0}}@keyframes fellHide{to{opacity:0}}@keyframes fellIn{from{opacity:0}to{opacity:1}}
@keyframes fellNmIn{from{transform:scale(3.4);opacity:0}to{transform:none;opacity:1}}
@keyframes fellTr{from{transform:translate(-3px,2px)}to{transform:translate(3px,-2px)}}
@keyframes fellAt{0%{transform:translate(var(--x),var(--y)) rotate(var(--r)) scale(1.5);opacity:0}6%{opacity:1}62%{transform:none;opacity:1}100%{transform:translate(calc(var(--x)*.3),calc(var(--y)*-.35)) rotate(calc(var(--r)*-3)) scale(.5);opacity:0}}
@keyframes fellZ{0%{transform:translateY(90vh) rotate(-40deg) scale(2.4);opacity:0}6%{opacity:1}60%,99%{transform:rotate(-8deg);opacity:1}100%{transform:rotate(-8deg) scale(1.3);opacity:0}}
@keyframes fellInk{from,to{color:#111;text-shadow:none}}@keyframes fellIv{0%{opacity:1}100%{opacity:0}}
@keyframes fellSh{0%,100%{transform:none}10%{transform:translate(-18px,12px) rotate(-1deg)}25%{transform:translate(16px,-14px) rotate(1deg)}40%{transform:translate(-13px,-9px)}55%{transform:translate(11px,9px)}70%{transform:translate(-7px,5px)}85%{transform:translate(4px,-3px)}}
@keyframes fellSh2{0%,100%{transform:none}25%{transform:translate(0,16px)}55%{transform:translate(0,-9px)}80%{transform:translate(0,4px)}}
@keyframes fellKo{from{transform:translateY(-10vh) scale(6);opacity:0}50%{opacity:1}to{transform:none}}
@keyframes fellPop{from{transform:scale(0) rotate(-14deg)}to{transform:none}}
@media (max-height:520px){.fell .fko{font-size:92px}.fell .fby img{width:84px;height:84px}.fell .fbox{gap:10px}.fell .fal{max-width:100%;gap:6px}.fell .fal img{width:34px;height:34px}}
@media (prefers-reduced-motion:reduce){.fell *{animation:none!important}.fell .fst>:is(.fnm,.fat,.fiv,.ffl,canvas){display:none}}
""")
rep("animation:fellGm .3s 1.75s", "animation:fellGm .3s 2.95s")
cut("function scFell(L){", "function scEnd(L){", r"""function scFell(L){ fellGone(); let still=false; try{ still=matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  const G=mnGet(), im=(t,x='')=>{ const p=G[t]; return /^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(p||'')?`<img src="${p}" alt=""${x}>`:''; };
  const N=fellNm(scBn()), fs=`min(${Math.floor(88/Math.max(...N.map(x=>x.length)))}vw,96px)`, al=L.o.used.slice(0,-1).map(u=>u[0]).filter((t,k,a)=>a.indexOf(t)===k&&t!==L.t&&G[t]).slice(-12), at=al.slice(-6), hit=at.length?at.map((t,k)=>.55+k*.6/Math.max(4,at.length)):[.5,.72,.94];
  const e=document.createElement('div'); e.className='fell'; e.setAttribute('aria-hidden','true');
  e.innerHTML=`<div class="fst"><div class="fbk"></div><div class="fiv"></div><div class="fnm" style="font-size:${fs}"><span>${N.map(esc).join('<br>')}</span></div><div class="fwin"></div><canvas></canvas>${at.map((t,k)=>{ const a=k*2.4+.6; return im(t,` class="fat" style="--x:${Math.round(Math.cos(a)*75)}vw;--y:${Math.round(Math.sin(a)*60)}vh;--r:${k%2?50:-50}deg;animation-delay:${(hit[k]-.26).toFixed(2)}s"`); }).join('')}${im(L.t,' class="fat z"')}<div class="fbox"><div class="fko"><b>討</b><b>伐</b>${L.o.bk?'':'<i class="gm">金</i>'}</div><div class="fby">${im(L.t)}<span><small>とどめ</small>${esc(L.name)}</span></div>${al.length?`<div class="fal">${al.map((t,k)=>im(t,` style="animation-delay:${(2.8+k*.07).toFixed(2)}s"`)).join('')}</div>`:''}</div><canvas></canvas><div class="ffl"></div></div>`;
  let mute=()=>{}; const end=()=>{ clearTimeout(T); mute(); e.remove(); }, T=setTimeout(end,5500); e.onclick=end; document.body.append(e); if(still) return;
  mute=fellSnd(hit,!L.o.bk); try{ fellFx(e,N,hit,!L.o.bk); }catch(_){} try{ navigator.vibrate&&navigator.vibrate([0,450,40,90,40,90,40,550,320,140,70,120,90,220]); }catch(_){} }
/* 討伐の粒：位置は生まれてからの時間だけで決めるので、コマが落ちても流れはずれない */
function fellFx(e,N,hit,gold){ const [A,B]=e.querySelectorAll('canvas'), W=innerWidth, H=innerHeight, D=Math.min(2,window.devicePixelRatio||1), a=A.getContext('2d'), b=B.getContext('2d'), R=(x,y)=>x+Math.random()*(y-x), cx=W/2, cy=H/2, M=Math.max(W,H), TAU=Math.PI*2;
  for(const c of [A,B]){ c.width=Math.round(W*D); c.height=Math.round(H*D); }
  const P=[], Q=[], rings=[], cuts=[], HOT=['#fff','#ffe14d','#ffb300','#ff5a1f'], TAPE=['#ffd600','#ff3b5c','#2a6bff','#18c26b','#ff8a00','#fff'], GOLD=['#fff3a0','#ffd400','#e0a100'];
  const burst=(t,x,y,n,v,C,life,g=500)=>{ for(let k=0;k<n;k++){ const r=R(0,TAU), s=v*R(.25,1); P.push({t,x,y,vx:Math.cos(r)*s,vy:Math.sin(r)*s,g,l:life*R(.6,1),w:R(2,5),c:C[k%C.length]}); } };
  hit.forEach((t,k)=>{ const r=k*2.1+.5; cuts.push({t,r}); burst(t,cx+R(-60,60),cy+R(-30,30),22,620,HOT,.5); });
  burst(1.33,cx,cy,40,900,HOT,.5); burst(1.5,cx,cy,150,1500,HOT,1.3,700); for(const [t,w] of [[1.5,34],[1.58,20],[1.7,10]]) rings.push({t,x:cx,y:cy,w,s:M*1.1,c:'#fff'});
  const ky=H*.36; for(const [t,x] of [[1.96,cx-W*.2],[2.22,cx+W*.2]]){ burst(t,x,ky,46,900,HOT,.7); rings.push({t,x,y:ky,w:16,s:M*.5,c:'#fff'}); }
  [[2.7,.18,.17],[3,.84,.24],[3.35,.5,.1],[3.7,.14,.72],[4.05,.87,.66],[4.35,.35,.16]].forEach(([t,x,y],k)=>{ for(let j=0;j<44;j++){ const r=j*TAU/44, s=j%2?620:400; P.push({t,x:W*x,y:H*y,vx:Math.cos(r)*s,vy:Math.sin(r)*s,g:200,l:R(.8,1.15),w:j%2?6:4,c:j%2?TAPE[k%4]:'#fff',top:1}); } rings.push({t,x:W*x,y:H*y,w:14,s:130,c:'#fff'}); });
  if(gold){ const g=e.querySelector('.gm').getBoundingClientRect(), x=Math.min(W-30,g.left+g.width/2)||W*.85; burst(3.2,x,H*.27,70,560,GOLD,1.1,500); rings.push({t:3.2,x,y:H*.27,w:12,s:200,c:'#ffd400'}); }
  for(let k=0;k<210;k++) Q.push({t:R(1.95,4.4),x:R(-.05,1.05)*W,v:R(300,560),w:R(8,15),h:R(13,24),p:R(0,TAU),q:R(5,11),s:R(14,46),c:gold&&k%2?GOLD[k%3]:TAPE[k%6]});
  for(const L of [P,Q]) L.sort(()=>Math.random()-.5);   // 間引いても色が偏らないように混ぜる
  // 大物の名前を、三角のかけらに切り分ける
  const S=[], sp=e.querySelector('.fnm span'), px=parseFloat(getComputedStyle(sp).fontSize)||48, lh=px*1.12, bw=Math.min(W,sp.offsetWidth+px*.4), bh=lh*N.length+px*.2, bx=cx-bw/2, by=cy-bh/2, src=document.createElement('canvas');
  src.width=Math.ceil(bw*D); src.height=Math.ceil(bh*D); { const c=src.getContext('2d'); c.scale(D,D); c.font=`400 ${px}px ${getComputedStyle(sp).fontFamily}`; c.textAlign='center'; c.textBaseline='middle'; c.fillStyle='#fff'; N.forEach((x,k)=>c.fillText(x,bw/2,px*.1+lh*(k+.5))); }
  { const nx=8, ny=N.length*2, pt=[]; for(let j=0;j<=ny;j++) for(let i=0;i<=nx;i++) pt.push([bw*(i+(i%nx?R(-.35,.35):0))/nx,bh*(j+(j%ny?R(-.35,.35):0))/ny]);
    const tri=(...v)=>{ const x0=Math.min(...v.map(p=>p[0])), y0=Math.min(...v.map(p=>p[1])), w=Math.max(...v.map(p=>p[0]))-x0, h=Math.max(...v.map(p=>p[1]))-y0, c=document.createElement('canvas'); c.width=Math.max(1,Math.ceil(w*D)); c.height=Math.max(1,Math.ceil(h*D));
      const q=c.getContext('2d'); q.beginPath(); v.forEach((p,k)=>q[k?'lineTo':'moveTo']((p[0]-x0)*D,(p[1]-y0)*D)); q.closePath(); q.clip(); q.fillStyle='rgba(255,90,40,.28)'; q.fillRect(0,0,c.width,c.height); q.drawImage(src,-x0*D,-y0*D);
      const x=bx+x0+w/2, y=by+y0+h/2, r=Math.atan2(y-cy,x-cx)+R(-.4,.4), s=R(350,1250); S.push({c,w,h,x,y,vx:Math.cos(r)*s,vy:Math.sin(r)*s-R(100,420),q:R(-9,9),z:R(.4,2.4)}); };
    for(let j=0;j<ny;j++) for(let i=0;i<nx;i++){ const k=j*(nx+1)+i, p=pt[k], q=pt[k+1], r=pt[k+nx+1], u=pt[k+nx+2]; if((i+j)%2){ tri(p,q,r); tri(q,u,r); } else { tri(p,q,u); tri(p,u,r); } } }
  let t0=0, last=0, slow=0, step=1;
  const draw=now=>{ if(!e.isConnected) return; if(!t0) t0=now; const t=(now-t0)/1000; if(last&&now-last>34&&step<4&&++slow>8){ step*=2; slow=0; } last=now; requestAnimationFrame(draw);
    for(const c of [a,b]){ c.setTransform(D,0,0,D,0,0); c.clearRect(0,0,W,H); }
    if(t<1.5){ a.strokeStyle=t>1.32&&t<1.48?'rgba(0,0,0,.75)':'rgba(255,255,255,.5)'; a.lineWidth=t>1.32?4:2; a.beginPath(); for(let k=0;k<26;k+=step){ const r=R(0,TAU), d=M*R(.32,.5); a.moveTo(cx+Math.cos(r)*d,cy+Math.sin(r)*d); a.lineTo(cx+Math.cos(r)*M,cy+Math.sin(r)*M); } a.stroke();   // 集中線
      for(const c of cuts){ const u=(t-c.t)/.22; if(u<0||u>1) continue; b.save(); b.translate(cx,cy); b.rotate(c.r); const l=M*.75*Math.min(1,u*3), w=11*(1-u); b.fillStyle='#fff'; b.shadowColor='#ffd400'; b.shadowBlur=18; b.beginPath(); b.moveTo(-l,0); b.lineTo(0,-w); b.lineTo(l,0); b.lineTo(0,w); b.fill(); b.restore(); } }
    if(t>1.6){ const v=Math.min(1,(t-1.6)*4); a.save(); a.translate(cx,H*.42); for(const [n,sp,al] of [[16,.35,.4],[9,-.55,.25]]){ a.fillStyle=`rgba(255,255,255,${al*v})`; a.beginPath(); for(let k=0;k<n;k++){ const r=t*sp+k*TAU/n, d=Math.PI/n*.5; a.moveTo(0,0); a.lineTo(Math.cos(r-d)*M*1.2,Math.sin(r-d)*M*1.2); a.lineTo(Math.cos(r+d)*M*1.2,Math.sin(r+d)*M*1.2); } a.fill(); } a.restore(); }
    if(t>=1.5&&t<3.3) for(const s of S){ const u=t-1.5, k=1+s.z*u, x=s.x+s.vx*u, y=s.y+s.vy*u+520*u*u; if(y>H+200||x<-200||x>W+200) continue; a.save(); a.translate(x,y); a.rotate(s.q*u); a.scale(k*Math.cos(s.q*u*.8),k); a.drawImage(s.c,-s.w/2,-s.h/2,s.w,s.h); a.restore(); }
    for(const r of rings){ const u=(t-r.t)/.6; if(u<0||u>=1) continue; const z=1-(1-u)**3; a.globalAlpha=1-u; a.strokeStyle=r.c; a.lineWidth=r.w*(1-u)+1; a.beginPath(); a.arc(r.x,r.y,r.s*z,0,TAU); a.stroke(); } a.globalAlpha=1; b.lineCap='round';
    for(let i=0;i<P.length;i+=step){ const p=P[i], u=t-p.t; if(u<0||u>p.l) continue; const f=u=>[p.x+p.vx*(1-Math.exp(-3*u))/3*1.6,p.y+p.vy*(1-Math.exp(-3*u))/3*1.6+p.g*u*u/2], [x,y]=f(u), [x1,y1]=f(Math.max(0,u-.045)), c=p.t<2.3||p.top?b:a; c.globalAlpha=1-(u/p.l)**2; c.strokeStyle=p.c; c.lineWidth=p.w; c.lineCap='round'; c.beginPath(); c.moveTo(x1,y1); c.lineTo(x+.1,y); c.stroke(); } a.globalAlpha=b.globalAlpha=1;
    for(let i=0;i<Q.length;i+=step){ const q=Q[i], u=t-q.t; if(u<0) continue; const y=-20+q.v*u; if(y>H+20) continue; b.save(); b.translate(q.x+Math.sin(u*3+q.p)*q.s,y); b.rotate(Math.sin(u*2+q.p)); b.scale(1,Math.cos(u*q.q+q.p)); b.fillStyle=q.c; b.fillRect(-q.w/2,-q.h/2,q.w,q.h); b.restore(); } };
  requestAnimationFrame(draw); }
/* 討伐の音：打撃 → 爆発 → 「討」「伐」→ ファンファーレ。閉じたら止める */
function fellSnd(hit,gold){ try{ if(!SCA||SCA.state!=='running') return ()=>{}; const c=SCA, z=c.currentTime, m=c.createGain(); m.gain.value=.8; m.connect(c.destination);
    const nb=c.createBuffer(1,c.sampleRate,c.sampleRate), nd=nb.getChannelData(0); for(let i=0;i<nd.length;i++) nd[i]=Math.random()*2-1;
    const env=(t,v,n)=>{ const g=c.createGain(); g.gain.setValueAtTime(v,z+t); g.gain.exponentialRampToValueAtTime(.001,z+t+n); g.connect(m); return g; };
    const noise=(t,v,n,f)=>{ const s=c.createBufferSource(), q=c.createBiquadFilter(); s.buffer=nb; q.type='lowpass'; q.frequency.setValueAtTime(f,z+t); q.frequency.exponentialRampToValueAtTime(80,z+t+n); s.connect(q).connect(env(t,v,n)); s.start(z+t); s.stop(z+t+n); };
    const tone=(t,v,n,f,f2,ty)=>{ const o=c.createOscillator(); o.type=ty; o.frequency.setValueAtTime(f,z+t); if(f2) o.frequency.exponentialRampToValueAtTime(f2,z+t+n); o.connect(env(t,v,n)); o.start(z+t); o.stop(z+t+n); };
    for(const t of hit){ noise(t,.22,.12,4000); tone(t,.2,.14,220,60,'triangle'); } noise(1.32,.3,.15,6000); noise(1.5,.5,.98,2600); tone(1.5,.5,.9,130,32,'sine'); for(const t of [1.96,2.22]){ noise(t,.3,.25,1500); tone(t,.4,.3,150,45,'sine'); }
    [[2.45,392],[2.57,523],[2.69,659],[2.81,784]].forEach(([t,f])=>tone(t,.07,.16,f,0,'square')); for(const f of [523,659,784,1047]) tone(2.95,.055,1.5,f,0,'square'); if(gold) for(const [t,f] of [[3.2,1568],[3.3,2093],[3.4,2637]]) tone(t,.06,.5,f,0,'triangle');
    return ()=>{ try{ m.gain.cancelScheduledValues(0); m.gain.value=0; m.disconnect(); }catch(_){} }; }catch(_){ return ()=>{}; } }
""")
rep("setTimeout(()=>achCheck(true),current&&current.orig&&current.orig.live&&current.orig.live.dead?4300:1800);", "setTimeout(()=>achCheck(true),1800);")
rep("async function achCheck(loud){", "async function achCheck(loud){ if(loud&&document.querySelector('.fell')){ setTimeout(()=>achCheck(true),500); return; }")   # 称号の知らせは、討伐の演出が閉じてから（裏で消えてしまわないように）

# ---- 232. 「あなたの記録」から、予想の戦績表を外す（2026-12-29。作者「戦績表が残ってるけど、これは不要では？」）
#   「まず1戦観る」の予想・連続日数・予想の称号はそのまま。PLiCy 版は、今日の一戦の欄に今までどおり出す
rep('<div id="tdrec"></div>', '')
cut("function tdRec(){", "let TMR=null;", "")
rep(":''}`; tdRec();", ":''}`;"); rep("renderRec(); tdRec();", "renderRec();"); rep("achCheck(true); tdRec();", "achCheck(true);")
s = s.replace(':is(#today,#tdrec)', '#today')
rep("<small>戦績・技図鑑・称号</small>", "<small>大物図鑑・技図鑑・称号</small>")

# ---- 236. 自由対戦の入口を隠してみる（2026-12-29。作者「そもそも要るかどうかだね」→「進めてみよう」）
#   入口と、自由対戦へ進むボタンを出さないだけ。中身は残してあるので、下の FREE を true にすれば全部元に戻る（トップの欄は #setupx の hidden を JS で外す）
#   共有された対戦のURL（?a=&b=）・特集・推しの試合は今までどおり観られる。PLiCy 版は今までどおり
rep('<details class="more" id="setupx">', '<details class="more" id="setupx" hidden>')
rep("const LAND=(()=>{", "const FREE=!!window.HK_ORIGIN;   // 自由対戦の入口を出すか。戻すときは true にする\nconst LAND=(()=>{")
rep("if(LAND==='pref') $('#prefx').hidden=false;\n", "if(LAND==='pref') $('#prefx').hidden=false; if(FREE) $('#setupx').hidden=false;\n")
# 試合のあと：次の対戦を組むボタンの代わりに、大物へ
rep("""<button type="button" class="btn" id="tofree">自由対戦へ</button>`:current.orig""", """${FREE?'<button type="button" class="btn" id="tofree">自由対戦へ</button>':''}`:current.orig""")
rep("""      ${sh1?`<div class="sub" style="flex-basis:100%">""", """      ${!FREE?'<button type="button" class="btn big" id="toscan">大物に挑む</button>':`${sh1?`<div class="sub" style="flex-basis:100%">""")
rep("""      ${sh1?'':'<button type="button" class="btn" id="back">選び直す</button>'}
""", """      ${sh1?'':'<button type="button" class="btn" id="back">選び直す</button>'}`}
""")
rep("""id="toscan">大物に挑む</button><button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>';""", """id="toscan">大物に挑む</button>'+(FREE?'<button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>':'');""")
rep("    $('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); }; }\n  if($('#tofree')&&!M)", "    }\n  if($('#tofree'))")
rep("${!TDY&&!M&&!(current.orig&&(current.orig.k==='pref'||", "${FREE&&!TDY&&!M&&!(current.orig&&(current.orig.k==='pref'||")
rep(":'自由対戦')+'</div>';", ":FREE?'自由対戦':'対戦')+'</div>';")
# モノ図鑑・推し・仲間さがし
rep("""<div class="two"><button type="button" class="btn" id="wdth">王座に挑む</button><button type="button" class="btn" id="wdfr">自由対戦に出す</button></div>""", """${FREE?'<div class="two"><button type="button" class="btn" id="wdth">王座に挑む</button><button type="button" class="btn" id="wdfr">自由対戦に出す</button></div>':'<button type="button" class="btn" id="wdth">王座に挑む</button>'}""")
rep("  $('#wdfr').onclick=", "  if($('#wdfr')) $('#wdfr').onclick=")
rep("""<button type="button" class="btn" id="oshipick">相手を選ぶ</button>""", """${FREE?'<button type="button" class="btn" id="oshipick">相手を選ぶ</button>':''}""")
rep("$('#oshipick').onclick=()=>oshiGo(true);", "if($('#oshipick')) $('#oshipick').onclick=()=>oshiGo(true);")
rep("""<button type="button" class="btn" id="famset">選んで閉じる</button>""", """${FREE?'<button type="button" class="btn" id="famset">選んで閉じる</button>':''}""")
rep("$('#famset').onclick=()=>famApply(false);", "if($('#famset')) $('#famset').onclick=()=>famApply(false);")
rep("say('いまの王者が出る試合なので、自由対戦では観られません')", "say(FREE?'いまの王者が出る試合なので、自由対戦では観られません':'いまの王者が出る試合なので、いまは観られません')")
rep("say('いまの王者なので、自由対戦には出られません')", "say(FREE?'いまの王者なので、自由対戦には出られません':'いまの王者なので、ここでは戦えません')")
# 共有された対戦の記事が、もう収録されていないとき：自由対戦の欄の代わりに、スキャンの欄で知らせる
rep("  if(!why[0]&&!why[1]){ const ch=", "  if(!FREE&&(why[0]||why[1])) scIdle(`「${why[0]?ta:tb}」の対戦は開けませんでした\\nかわりに、本日の大物に挑めます`);\n  if(!why[0]&&!why[1]){ const ch=")

# ---- 237. カメラのない端末（パソコンなど）での案内（2026-12-29。作者の感想待ち）
#   カメラが見つからないときだけ文を変える。アプリの中のブラウザなど、カメラの機能がないときは今までどおり
rep(":'このブラウザではカメラが使えません\\n写真を選ぶか、", ":e&&e.name==='NotFoundError'?'カメラが見つかりません\\nスマホで開くか、撮った写真を選んでください':'このブラウザではカメラが使えません\\n写真を選ぶか、")

# ---- 238. 金の印の条件を「初めて撮ったモノで、とどめを刺す」に変える（2026-12-29。作者「進めて」）
#   強いモノを毎日撮り直すより、新しいモノを探すほうが印に近づくように。強さや削る量は変えない。228番の条件（撮ったモノだけで倒す）で付いた印は残す
#   「初めて」は、とどめのモノがその1戦でモノ図鑑に加わったとき。今日の記録（hk-scan4）の gn に残す
#   図鑑は500種類で古いモノから消えていて、消えたモノがまた「初めて」になってしまうので、3,000種類まで残す。消すときは、撮った証しのない昔の言葉から
rep("if(dead&&!s.bk) o.g[s.b]=1;", "if(dead&&s.gn) o.g[s.b]=1;")
rep("if(isNew) o.nw=(o.nw||0)+1;", "if(isNew) o.nw=(o.nw||0)+1; if(dead&&isNew) o.gn=1;")
rep("used:[],nw:0,bk:0});", "used:[],nw:0,bk:0,gn:0});")
rep("<b>伐</b>${L.o.bk?'':'<i class=\"gm\">金</i>'}", "<b>伐</b>${L.isNew?'<i class=\"gm\">金</i>':''}")
rep("mute=fellSnd(hit,!L.o.bk); try{ fellFx(e,N,hit,!L.o.bk); }", "mute=fellSnd(hit,L.isNew); try{ fellFx(e,N,hit,L.isNew); }")
rep("${o.bk?'':`<small>${gmTx()} 撮ったモノだけで討伐</small>`}", "${L.isNew?`<small>${gmTx()} 初めて撮ったモノで、とどめ</small>`:''}")
rep("その日に撮ったモノだけで倒すと、金の印", "初めて撮ったモノでとどめを刺すと、金の印")
rep("WD_MAX=500;", "WD_MAX=3000;")
rep("ks.sort((a,b)=>(o[a][2]||0)-(o[b][2]||0));", "ks.sort((a,b)=>(o[a][3]?1:0)-(o[b][3]?1:0)||(o[a][2]||0)-(o[b][2]||0));")

# ---- 239. 分野の王座（2026-12-30 試作。作者「織田信長 対 ティラノサウルスのように、人も、恐竜も、事件も、同じ土俵で戦うゲーム」を再現するには、「応仁の乱なんかとも戦いたい」）
#   ・自分の側は撮ったモノ、相手は戦国武将・合戦と乱・恐竜などの記事。分野ごとに王者がいて、撮ったモノならどの王座にも挑める。顔ぶれは tools/fields.txt、仕組みは worker/src/field.mjs
#   ・最初の王者だけは記事。王者が替わるのは、だれかが撮ったモノで挑んで勝ったときだけ。作者「（挑戦者は）他の遊んでる誰かであって、機械的に自動的に出てくるものではない。それは出来レース」
#   ・また開いたとき、自分のモノがほかの人の挑戦をしりぞけたか・敗れたかを、いちばん上に出す（だれも挑んでいなければ出さない）。自分のモノの番号は、この端末だけが覚える（hk-fdk）
#   ・モノ図鑑の12の棚に王者を置く形（同じ日に試作）は、この形に置き換えた
#   ・今までの1つの王座は、画面から隠すだけ（記録も /api/throne も残す）。THRONE は空のままになるので、王者を避ける仕組みも働かない。PLiCy 版は今までどおりの1つの王座
FL = [l.split('\t') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fields.txt'), encoding='utf-8').read().split('\n') if l and l[0] != '#']
assert all(len(x) == 4 and x[2] in x[3].split('|') and len(set(x[3].split('|'))) == len(x[3].split('|')) for x in FL)
open(os.path.join(os.path.dirname(dst), 'fields.mjs'), 'w', encoding='utf-8').write('/* 分野の王座（tools/fields.txt から自動生成。直接編集しない）：[印, 名前, 最初の王者] */\nexport const FIELDS = ' + json.dumps([x[:3] for x in FL], ensure_ascii=False, separators=(',', ':')).replace('],[', '],\n[') + ';\n')
rep('  <section id="scan" class="card"></section>', '  <section id="shnews" class="card" hidden aria-live="polite"></section>\n\n  <section id="scan" class="card"></section>')
rep("async function loadThrone(msg,keep){ if(!API) return;", "async function loadThrone(msg,keep){ if(!window.HK_ORIGIN) return shLoad(); if(!API) return;")
rep("function goThrone(t){ try{", "function goThrone(t){ if(!window.HK_ORIGIN) return shGo(t); try{")
# 試合の画面の言い方：「第○代王者」の代わりに、棚の名前を出す
rep("} ／ 第${m.no}代王者 ${esc(m.res.champ.display)} に", "} ／ ${m.res.field?fdNm(m.res.field)+'の':'第'+m.no+'代'}王者 ${esc(m.res.champ.display)} に")
rep("`新王者誕生！ 第${M.no+1}代王者 ${x.challenger.display}`", "`新王者誕生！ ${x.field?fdNm(x.field)+'の':'第'+(M.no+1)+'代'}王者 ${x.challenger.display}`")
rep("(x.result==='win'?`第${M.no+1}代王者に。`:", "(x.result==='win'?(x.field?`「${fdNm(x.field)}」の王者に。`:`第${M.no+1}代王者に。`):")
rep("""      <button type="button" class="btn big" id="thr">${M.replay?""", """      ${M.res.field&&!M.replay?(M.res.result==='win'?'<button type="button" class="btn big" id="shsc">スキャンに戻る</button><button type="button" class="btn" id="thr">王座を見る</button>':'<button type="button" class="btn big" id="thr">別のモノで挑む</button><button type="button" class="btn" id="shsc">スキャンに戻る</button>'):`<button type="button" class="btn big" id="thr">${M.replay?""")
rep("window.HK_ORIGIN?'別の記事で挑む':'別のモノで挑む'}</button>", "window.HK_ORIGIN?'別の記事で挑む':'別のモノで挑む'}</button>`}")
rep("  if(M){ $('#thr').onclick=", "  if(M&&!window.HK_ORIGIN){ const x=M.res; $('#thr').onclick=()=>{ ringClose(); if(x.field) shOpen(x.field); else shGo(''); }; if($('#shsc')) $('#shsc').onclick=()=>{ ringClose(); $('#scan').scrollIntoView({block:'start'}); }; }\n  else if(M){ $('#thr').onclick=")
# スキャンのあと・モノ図鑑から
rep("${L.proof&&THRONE&&champTitle()!==L.t?'<button type=\"button\" class=\"btn\" id=\"scth\">王座に挑む</button>':''}", "${shAsk(L.t)}")
rep("id=\"scnx\">もう一度挑む</button><button type=\"button\" class=\"btn\" id=\"scwd\">", "id=\"scnx\">もう一度挑む</button>${shAsk(L.t)}<button type=\"button\" class=\"btn\" id=\"scwd\">")
rep("$('#scth').onclick=()=>{ ringClose(); scStop(); scIdle(); goThrone(L.t); };", "$('#scth').onclick=()=>{ L.go='shelf'; ringClose(); scStop(); scIdle(); goThrone(L.t); };")
rep("  $('#wdth').onclick=()=>{ if(!THRONE) return say('王座戦を読み込めていません。少し待ってから押してください'); if(champTitle()===t) return say('いまの王者です'); say(''); goThrone(t); }; }",
    "  if($('#wdth')) $('#wdth').onclick=()=>goThrone(t); }")
rep(""":'<button type="button" class="btn" id="wdth">王座に挑む</button>'}<div class="fsub" id="wdmsg\"""", """:'<button type="button" class="btn" id="wdth">王座に挑む</button>'}<div class="fsub" id="wdmsg\"""")
rep("に見つけた</small>${one[1][4]>0?", "に見つけた</small>${shMy().filter(y=>y.t===one[0]&&shMine(y.k)).map(y=>`<small class=\"sh-t\">${fdNm(y.k)}の王者</small>`).join('')}${one[1][4]>0?")
rep("/* さがしもの：身近で、画像AIが見分けやすいモノを、日替わりで3つ。", r"""/* 分野の王座。SH = {by:{分野の印:いまの王者}}。hk-fdk = [{r:王者の番号, k:分野, t:記事名, n:表示名, df:最後に見た防衛の回数}] この端末から送り出した王者 */
const FDL=""" + json.dumps([x[:2] for x in FL], ensure_ascii=False, separators=(',', ':')) + r""", fdNm=k=>(FDL.find(x=>x[0]===k)||[0,''])[1];
const SH_KEY='hk-fdk'; let SH=null, SHAT=0, SHN=[], SHS=null;
const shMy=()=>{ const L=lsJ(SH_KEY); return Array.isArray(L)?L.filter(x=>x&&x.r>0&&fdNm(x.k)):[]; }, shPut=L=>lsJ(SH_KEY,L.slice(-24)), shMine=k=>{ const c=SH&&SH.by[k]; return !!(c&&c.id&&shMy().some(x=>x.r===c.id)); };
const shSet=c=>{ if(SH&&c&&c.k) SH.by[c.k]=c; };
async function shLoad(){ if(!API) return; try{ const d=await fetch(API+'/api/field').then(r=>r.json()); if(!Array.isArray(d.list)) return; SH={by:Object.fromEntries(d.list.map(c=>[c.k,c]))}; SHAT=Date.now(); }catch(_){ return; } shDraw(); shNews(); }
const shAsk=t=>{ const x=wdGet()[t]; return x&&x[3]&&SH?'<button type="button" class="btn" id="scth">王座に挑む</button>':''; };
const shGrid=()=>{ const P=mnGet(); return `<div class="sh-g">${FDL.map(([k,n])=>{ const c=SH.by[k], my=shMine(k), z=[my?'あなたのモノ':c.own?'撮られたモノ':'',c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).map(y=>`<small>${y}</small>`).join(''); return `<a href="#throne" role="button" data-sh="${k}"${my?' class="my"':''}>${my?mnPic(P,c.title,c.display):''}<span><small>${n}</small><b>${esc(c.display)}</b>${z}</span></a>`; }).join('')}</div>`; };
function shDraw(){ const el=$('#throne'); if(!el||!SH||window.HK_ORIGIN) return; el.hidden=false;
  el.innerHTML=`<div class="sechead"><h2>王座戦</h2><span>撮ったモノで、王座を奪う</span></div>${shGrid()}`;
  el.querySelectorAll('[data-sh]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shOpen(a.dataset.sh); }); }
/* 自分のモノのその後。ほかの人の挑戦をしりぞけた・敗れた、を1回ずつ知らせる。だれも挑んでいなければ、何も出さない */
async function shNews(){ if(shNews.on) return; const L=shMy(); if(!L.length) return; shNews.on=true;
  try{ const d=await fetch(API+'/api/field/reigns?ids='+L.map(x=>x.r).join(',')).then(r=>r.json()), by=new Map((d.list||[]).map(r=>[r.id,r])), N=[], keep=[];
    if(!Array.isArray(d.list)) return;
    for(const x of shMy()){ const r=by.get(x.r); if(!r){ if(!L.some(y=>y.r===x.r)) keep.push(x); continue; } const up=r.defenses-(x.df||0);   // 読んでいる間に取った王座は、そのまま残す
      if(r.st==='on'){ if(up>0) N.push({...x,st:'def',up,df:r.defenses,beat:r.beat}); keep.push({...x,df:r.defenses}); } else N.push({...x,st:'lost',up,df:r.defenses,by:r.by,ch:r.ch}); }
    shPut(keep); if(N.length){ const o={lost:0,def:1}; SHN=[...N,...SHN.filter(x=>!N.some(y=>y.r===x.r))].sort((a,b)=>o[a.st]-o[b.st]); shNewsDraw(); } }catch(_){} finally{ shNews.on=false; } }
function shNewsDraw(){ const el=$('#shnews'); if(!el) return; el.hidden=!SHN.length; if(!SHN.length) return; const P=mnGet(), df=x=>x.df?`・防衛${x.df}回`:'', T={lost:x=>[`${esc(x.by)}に敗れた`,fdNm(x.k)+'の王座'+df(x)],def:x=>{ const B=(x.beat||[]).slice(0,Math.min(2,x.up)).map(y=>esc(y.n)); return [`${B.join('・')||'挑戦者'}${x.up>B.length&&B.length?`ほか${x.up-B.length}組`:''}をしりぞけた`,fdNm(x.k)+'の王者'+df(x)]; }};
  el.innerHTML=`<div class="sechead"><h2>あなたのモノ</h2></div>${SHN.slice(0,4).map((x,j)=>{ const [a,b]=T[x.st](x); return `<div class="sh-n ${x.st}">${mnPic(P,x.t,x.n)}<div><small>${esc(x.n)}</small><b>${a}</b><small>${b}</small>${(()=>{ const id=x.st==='lost'?x.ch:x.st==='def'&&x.beat&&x.beat[0]?x.beat[0].id:''; return x.st==='lost'||id?`<div class="sh-b">${x.st==='lost'?`<button type="button" class="btn small" data-sn="${j}">取り返す</button>`:''}${id?`<button type="button" class="btn small" data-sr="${esc(id)}">試合を見る</button>`:''}</div>`:''; })()}</div></div>`; }).join('')}${SHN.length>4?`<div class="fsub">ほか${SHN.length-4}件</div>`:''}<div><button type="button" class="btn small" id="shnx">閉じる</button></div>`;
  $('#shnx').onclick=()=>{ SHN=[]; el.hidden=true; }; el.querySelectorAll('[data-sn]').forEach(b=>b.onclick=()=>shOpen(SHN[+b.dataset.sn].k)); el.querySelectorAll('[data-sr]').forEach(b=>b.onclick=()=>shReplay(b.dataset.sr)); }
async function shReplay(id){ try{ const x=await fetch(API+'/api/challenge/'+id).then(r=>r.json()); if(x.error) return; const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return; const d=$('#shdlg'); if(d&&d.open) d.close(); const w=$('#wddlg'); if(w&&w.open) w.close(); MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); }catch(_){} }
/* 撮ったモノで、どの王座に挑むかを選ぶ */
async function shGo(t){ const x=t&&wdGet()[t]; if(!SH||!x||!x[3]) return $('#throne').scrollIntoView({behavior:'smooth',block:'start'}); await shWait();
  let dl=$('#shgo'); if(!dl){ dl=document.createElement('dialog'); dl.id='shgo'; dl.className='dexdlg'; dl.setAttribute('aria-label','王座を選ぶ'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  dl.innerHTML=`<div class="dexh"><h2>どの王座に挑む？</h2><button type="button" class="btn small" id="shgx">閉じる</button></div><div class="wd-top sh-c">${mnPic(mnGet(),t,x[0])}<div><b>${esc(x[0])}</b>${x[4]>0?`<span class="pwt">戦闘力 <b>${scNum(x[4])}</b></span>`:''}</div></div>${shGrid()}`;
  $('#shgx').onclick=()=>dl.close(); dl.querySelectorAll('[data-sh]').forEach(a=>a.onclick=e=>{ e.preventDefault(); dl.close(); shOpen(a.dataset.sh,t); }); if(!dl.open) dl.showModal(); dl.scrollTop=0; }
const shWait=async()=>{ for(let j=0;j<40&&RINGIGN;j++) await new Promise(r=>setTimeout(r,50)); };   // 試合を閉じたときの「履歴を1つ戻る」を待つ
/* 1つの分野の王座：王者・挑むモノ・最近の試合。k：分野、t：はじめから選んでおくモノ */
async function shOpen(k,t,msg){ await shWait();
  let dl=$('#shdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='shdlg'; dl.className='dexdlg'; document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  if(!SH) return; SHS={k,t:t||'',msg:msg||'',one:null}; const my=SHS; shSheet(); if(!dl.open) dl.showModal(); dl.scrollTop=0;
  try{ const d=await fetch(API+'/api/field/one?k='+k).then(r=>r.json()); if(SHS!==my||!d.champ) return; const o=SH.by[k]; my.one=d; shSet(d.champ); if(o.title!==d.champ.title||o.defenses!==d.champ.defenses) shDraw(); shSheet(); }catch(_){} }
function shSheet(){ const dl=$('#shdlg'), S=SHS, k=S.k, c=SH.by[k], P=mnGet(), me=shMine(k), met=new Set([c.title,...(S.one?S.one.met:[])]), all=mnList(), L=all.filter(e=>!met.has(e[0])), old=dl.querySelector('.sh-p .mn-g'), x0=old?old.scrollLeft:-1; if(!L.some(e=>e[0]===S.t)) S.t=''; const pick=L.slice(0,60); { const e=L.find(e=>e[0]===S.t); if(e&&!pick.includes(e)) pick.unshift(e); } const done=all.filter(e=>e[0]!==c.title&&met.has(e[0])).slice(0,20);
  const nm=$('#shN')?$('#shN').value:(()=>{ try{ return localStorage.getItem('hk-name')||''; }catch(_){ return ''; } })(); dl.setAttribute('aria-label',fdNm(k)+'の王座');
  dl.innerHTML=`<div class="dexh"><h2>${fdNm(k)}の王座</h2><button type="button" class="btn small" id="shx">閉じる</button></div>
  <div class="wd-top sh-c">${mnPic(me?P:{},c.title,c.display)}<div><small>${me?'王者・あなたのモノ':'王者'}</small><b>${esc(c.display)}</b><span id="shpw"></span><small>${[c.defenses?`防衛${c.defenses}回`:'',me?'':c.holder?`${esc(c.holder)}のモノ`:''].filter(Boolean).join('・')}</small></div></div>
  ${L.length?`<form id="shf"><b>挑むモノを選ぶ</b><div class="sh-p">${mnGrid([...pick,...done],S.t)}</div><input id="shN" maxlength="16" placeholder="名前（任意）" value="${esc(nm)}" aria-label="名前"><button type="submit" class="btn big"${S.t?'':' disabled'}>挑戦する</button></form>`:`<div class="sh-e"><p>${all.length?'まだ戦っていないモノを撮ると挑める':'モノを撮ると挑める'}</p><button type="button" class="btn big" id="shcam">モノを撮る</button></div>`}
  <div class="msg${S.msg?' err':''}" id="shM" role="status">${S.msg}</div>
  ${S.one&&S.one.recent.length?`<div class="sh-r"><b>最近の試合</b>${S.one.recent.map(x=>`<p><a class="rp" href="?c=${x.id}" data-c="${x.id}">${esc(x.display)} 対 ${esc(x.cdisplay)}</a><small>${RES[x.result]||''}　${x.name?esc(x.name)+'・':''}${esc(dt(x.at))}</small></p>`).join('')}</div>`:''}
  <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(c.title)}" target="_blank" rel="noopener">${esc(c.display)} ↗</a></div>`;
  $('#shx').onclick=()=>dl.close(); loadTitle(c.title).then(i=>{ const e=$('#shpw'); if(e&&SHS===S&&SH.by[k].title===c.title) e.innerHTML=pwTx(i); }).catch(()=>{});
  const g=dl.querySelector('.sh-p .mn-g'); if(g){ const a=g.querySelector('[aria-pressed=true]'); g.scrollLeft=x0>=0?x0:a?a.offsetLeft-g.offsetLeft-8:0;
    g.querySelectorAll('[data-wd]').forEach(a=>{ if(!done.some(e=>e[0]===a.dataset.wd)) return; a.classList.add('done'); a.setAttribute('aria-disabled','true'); a.querySelector('.t').insertAdjacentHTML('afterend','<small>挑戦ずみ</small>'); });
    g.querySelectorAll('[data-wd]').forEach(a=>a.onclick=a.classList.contains('done')?e=>e.preventDefault():e=>{ e.preventDefault(); S.t=a.dataset.wd; S.msg=''; $('#shM').textContent=''; g.querySelectorAll('[data-wd]').forEach(b=>b.setAttribute('aria-pressed',b===a)); $('#shf button').disabled=false; }); mnFill([...pick,...done]); $('#shf').onsubmit=e=>{ e.preventDefault(); shFight(); }; }
  if($('#shcam')) $('#shcam').onclick=()=>{ dl.close(); const w=$('#wddlg'); if(w&&w.open) w.close(); $('#scan').scrollIntoView({block:'start'}); if($('#scopen')) $('#scopen').click(); };
  dl.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shReplay(a.dataset.c); }); }
async function shFight(){ const S=SHS, k=S.k, t=S.t, c=SH.by[k], name=$('#shN').value.trim(), m=$('#shM'), b=$('#shf button'), err=x=>{ if(SHS!==S) return; b.disabled=false; m.className='msg err'; m.textContent=x; }; if(!t||b.disabled) return; try{ localStorage.setItem('hk-name',name); }catch(_){}
  b.disabled=true; m.className='msg'; m.textContent='挑戦しています…'; let d;
  try{ d=await fetch(API+'/api/field/challenge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,field:k,champ:{no:c.no,title:c.title},name,client:clientId(),proof:mnProof(t),...statTag()})}).then(r=>r.json()); }catch(_){ return err('送れませんでした。通信の状態を確かめてください'); }
  if(d.changed&&d.champ){ shSet(d.champ); shDraw(); if(SHS===S) shOpen(k,t,`王者は「${esc(SH.by[k].display)}」`); return; }
  if(d.error){ err(d.error); if(d.known&&SHS===S){ const a=document.createElement('a'); a.href='?c='+d.known.id; a.className='rp'; a.textContent='その試合を見る'; a.onclick=e=>{ e.preventDefault(); shReplay(d.known.id); }; m.append(' ',a); } return; }
  const L=shMy(), w=L.find(x=>x.r===d.champ.id); if(w){ if(d.result==='win') L.splice(L.indexOf(w),1); else w.df=Math.max(w.df||0,(w.df||0)+(d.gone?0:1)); }   // 自分のモノどうしの試合は、あとで知らせない
  if(d.result==='win'){ if(d.reign) L.push({r:d.reign,k,t:d.challenger.title,n:d.challenger.display,df:0}); const o=mrGet(); o.th=(+o.th||0)+1; mrPut(o); } shPut(L); if(d.cur) shSet(d.cur);
  try{ const a=await loadTitle(d.challenger.title), z=await loadTitle(d.champ.title); if(a<0||z<0) throw 0; try{ document.activeElement.blur(); }catch(_){} await kbClosed(); const dl=$('#shdlg'), wd=$('#wddlg'); if(dl.open) dl.close(); if(wd&&wd.open) wd.close(); MODE={res:d,no:d.reignNo}; startBattle([a,z]); shDraw(); }
  catch(_){ shDraw(); shOpen(k,'',esc(d.result==='win'?`${d.challenger.display}が新しい王者に`:`${d.challenger.display}は届かず`)); } }
document.addEventListener('visibilitychange',()=>{ if(!document.hidden&&!window.HK_ORIGIN&&SH&&Date.now()-SHAT>60000&&!ringOn()) shLoad(); });
/* さがしもの：身近で、画像AIが見分けやすいモノを、日替わりで3つ。""")
rep("\n</style>\n</head>", """
.sh-g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.sh-g a{display:flex;gap:8px;align-items:center;min-height:58px;padding:8px;box-sizing:border-box;border:2px solid var(--ink);border-radius:6px;background:var(--paper);color:inherit;text-decoration:none;cursor:pointer}.sh-g a>span:last-child{min-width:0}
.sh-g small{display:block;font-size:11px;line-height:1.4;color:var(--muted)}.sh-g b{display:block;font-family:var(--f-display);font-weight:400;font-size:15px;line-height:1.3;overflow-wrap:anywhere;word-break:auto-phrase}.sh-g a.my{background:var(--hl);color:#111}.sh-g a.my small{color:#333}
.sh-g .ph,.sh-n .ph{flex:none;width:36px;height:36px;border:2px solid var(--ink);border-radius:5px;overflow:hidden;background:var(--paper)}:is(.sh-g,.sh-n) .ph img{display:block;width:100%;height:100%;object-fit:cover}:is(.sh-g,.sh-n) .ph i{display:flex;height:100%;align-items:center;justify-content:center;font-style:normal;font-family:var(--f-display);font-size:20px}
#shnews{padding:16px;display:flex;flex-direction:column;gap:12px}.sh-n{display:flex;gap:12px;align-items:center}.sh-n .ph{width:64px;height:64px}.sh-n .ph i{font-size:28px}.sh-n>div{min-width:0}.sh-n small{display:block;font-size:12px;line-height:1.5;color:var(--muted)}.sh-n b{display:block;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere;word-break:auto-phrase}.sh-n.lost .ph img{filter:grayscale(.8)}.sh-b{display:flex;gap:8px;margin-top:6px}
.sh-t{font-weight:700;color:var(--ink)!important}
#shdlg .sh-c{margin:14px 0}#shgo .sh-c{margin:14px 0}#shgo .sh-g{margin-top:4px}#shdlg form,.sh-e{display:flex;flex-direction:column;gap:10px}#shdlg input{width:100%;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--ink)}.sh-e p{margin:0;font-size:14px}
.sh-p .mn-g{display:flex;overflow-x:auto;padding:4px;margin:0 -4px}.sh-p .mn-g a{flex:0 0 86px}.sh-p .mn-g a.done{opacity:.45;cursor:default}.sh-p .mn-g a.done .pwt{display:none}#shdlg .msg{font-size:14px;margin:8px 0}#shdlg .msg:empty{display:none}#shdlg .msg.err{color:var(--b)}
.sh-r{margin:14px 0;font-size:13px}.sh-r p{margin:0;padding:6px 0;border-bottom:1px solid var(--line)}.sh-r small{display:block;color:var(--muted);font-size:12px}#shdlg a.rp{color:inherit;text-underline-offset:3px}#shdlg .reads{margin-top:14px}
</style>
</head>""")
# PLiCy 版では使わない
rep("if(window.HK_ORIGIN){ $('#offs').before($('#recx'));", "if(window.HK_ORIGIN){ $('#shnews').remove(); $('#offs').before($('#recx'));")

# ---- 240. 記事単体の新しい能力と技（2026-12-30 試作。preview だけ。本番は 12/31 まで試合の結果を変えない）
#   作者の判断：能力値は「記事そのもの」で決める（体力＝本文の長さ、攻撃＝読まれた数、防御＝記事の古さ、速さ＝名前の短さ）。装備のように2つを組み合わせる形にはしない
#   能力値・事実の珍しさ・技の合計は、配布データに tools/stat_build.mjs が書き込む（f[3]・sr・sb）。ここでは技の側を合わせる
#   ・事実の技は、同じことが書かれた記事が少ないほど強い（sr）
#   ・1試合で使う4つの技の合計（sb）を、どの記事も近い大きさにそろえる。書かれている量が多いだけでは強くならない
#   ・技の値打ちの偏りを直す（docs/balance.md）：召喚の「＋5」をやめる、縛る・鈍らせるの遅らせる量を2倍、連打を0.45→0.5倍、守り・回復のときの痛手を0.5→0.75倍
repall("POOL[i]=mvName(makePool(i));", "SB[i]=rec.sb||0; POOL[i]=mvName(makePool(i)).map(m=>{ const t=(rec.sr||{})[m[1]]; if(t===undefined) return m; const c=[...m]; c[4]=t; return c; });")
rep("const PICK={};", """const PICK={}, SB=[];   // SB：1試合で使う技の段階の合計（配布データの sb）
// 技の段階を、合計が sb になるように配り直す。事実の技を厚く、記事データの技は薄く。1つの上限は5で、あふれたぶんはほかの技へ回す
const pgMv=m=>m[7]==='meta'||m[7]==='wp'||m[1]==='分身の術'||m[1]==='外部リンク渡り';
function dealT(i,l){ if(!SB[i]) return l; const w=l.map(m=>m[0]==='SENIORITY'||m[0]==='NAME'?0:(pgMv(m)?.4:1)*Math.max(.5,m[4])), t=w.map(()=>0); let left=SB[i], act=w.map((x,k)=>x>0?k:-1).filter(k=>k>=0);
  while(act.length&&left>1e-6){ const s=act.reduce((a,k)=>a+w[k],0), over=act.filter(k=>left*w[k]/s>=5); if(!over.length){ act.forEach(k=>t[k]=left*w[k]/s); break; } over.forEach(k=>{ t[k]=5; left-=5; }); act=act.filter(k=>!over.includes(k)); }
  return l.map((m,k)=>{ if(!w[k]) return m; const c=[...m]; c[4]=+t[k].toFixed(2); return c; }); }""")
rep("return PICK[key]=bonus?out.map(m=>{ const c=[...m]; c[4]=Math.min(5,+(m[4]+bonus).toFixed(2)); return c; }):out;", "return PICK[key]=dealT(i,bonus?out.map(m=>{ const c=[...m]; c[4]=Math.min(5,+(m[4]+bonus).toFixed(2)); return c; }):out);")
rep("m[0]==='SUMMON'?b0*1.5+5:", "m[0]==='SUMMON'?b0*1.5:")
rep("d=Math.round(b0*1.5)+5;", "d=Math.round(b0*1.5);")
rep("*Math.max(1,Math.round(b0*0.45))", "*Math.max(1,Math.round(b0*0.5))", 2)
rep("y.g-=Math.round(10*T);", "y.g-=Math.round(20*T);")
rep("y.g-=Math.round(12*T);", "y.g-=Math.round(24*T);")
rep("x.gnew=Math.min(0.6,0.1*T+0.1); d=Math.round(b0*0.5);", "x.gnew=Math.min(0.6,0.1*T+0.1); d=Math.round(b0*0.75);")
rep("x.hp=Math.min(x.maxhp,x.hp+h); d=Math.round(b0*0.5);", "x.hp=Math.min(x.maxhp,x.hp+h); d=Math.round(b0*0.75);")

# 戦闘力：重みを、新しい能力と技での試合（撮れるモノ×分野の王座の記事・大物、モノどうし。約9万試合）に合わせて測り直した。並びの散らばりは今までと同じにしたので、大物の体力（10,000＋戦闘力）はそのまま（討伐までの中央値は6種類→5種類）
rep("const SC_W=[0.00791,0.03413,0.01582,0.01985,0.01312,-0.01076,0.04483,-0.00419,0.04158,-0.01267,-0.01536,0.0,0.01614,-0.03224];", "const SC_W=[0.0739,0.30922,0.18374,0.15569,0.02149,-0.02647,0.12775,-0.13017,0.03754,-0.00858,-0.09792,-0.02867,-0.07421,0.04692,0.09842];   // 最後の1つは技の合計（SB）")
rep("'HASTE','SLOW'].map(k)], s=x.reduce((a,b,j)=>a+b*SC_W[j],0); return Math.max(100,Math.round(10**(2.3+(s-2.2)*3.1))); }", "'HASTE','SLOW'].map(k),SB[i]||0], s=x.reduce((a,b,j)=>a+b*SC_W[j],0); return Math.max(100,Math.round(10**(s-19.1985))); }")

# さがしもの：1種類だけで大物を倒せてしまうことの多い歯ブラシを、候補から外す
rep("'炊飯器','歯ブラシ','タオル'", "'炊飯器','タオル'")

# ---- 241. 試合のリンクを開いた直後に、実況の文が一瞬映るのをなくす（2026-12-30。作者「一瞬だけ文字の羅列が映るのは何？」）
#   正体は、検索エンジン向けにサーバーが本文へ書き込む「試合のはじまり」（worker/src/index.js の preHTML）。文は HTML に残し、
#   プログラムが動くブラウザでは画面にだけ出さず、「試合を準備しています…」を出す。動かないとき・game.js を読めなかったときは、今までどおり文を出す
#   目印の script は、プログラム本体より前に置くので <script> とは書かない（下の書き出しが、最初の <script> を本体とみなすため）
rep('<link rel="manifest" href="manifest.webmanifest">', """<link rel="manifest" href="manifest.webmanifest">
<script id="jsmark">document.documentElement.classList.add('js'); addEventListener('error',e=>{ if(/\\/game\\.js/.test(e.target&&e.target.src||'')) document.documentElement.classList.remove('js'); },true);</script>""")
rep('.prelog{margin:0;', """.prewait{display:none}.js .prewait{display:flex;align-items:center;justify-content:center;min-height:60vh;margin:0}
.js .prelog,.js .presub{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.prelog{margin:0;""")

# ---- 242. 必殺技：その記事のいちばん珍しい事実の技に、力を集める（2026-12-30 試作。preview だけ）
#   どの技が必殺技かと、その珍しさ（0〜5）は、tools/stat_build.mjs が配布データに書き込む（sk）。事実のない記事は、記事データの技でいちばん強いもの
#   必ず4つの技に入り、3番目に出す。威力は基本の 1.6＋0.2×珍しさ 倍。縛る・回復などの効き目も残す。残りの3つの技の段階の合計は sb
rep("const PICK={}, SB=[];", "const PICK={}, SB=[], SK=[];   // SK：必殺技 [技の名前, 珍しさ]\nconst skX=v=>1.6+0.2*v;\nconst")
s=s.replace("const   // SB：1試合で", "// SB：1試合で",1)
rep("SB[i]=rec.sb||0; POOL[i]=", "SB[i]=rec.sb||0; SK[i]=rec.sk||null; POOL[i]=")
rep("  cand.sort((a,b)=>b.s-a.s);\n", "  if(SK[i]) cand.forEach(c=>{ if(c.m[1]===SK[i][0]) c.s+=100; });\n  cand.sort((a,b)=>b.s-a.s);\n")
rep("function dealT(i,l){ if(!SB[i]) return l; const w=l.map(m=>m[0]==='SENIORITY'||m[0]==='NAME'?0:", """function dealT(i,l){ if(!SB[i]||!l.length) return l; let h=SK[i]?l.findIndex(m=>m[1]===SK[i][0]):-1; if(h<0) h=Math.max(0,l.findIndex(m=>m[0]!=='SENIORITY'));
  const top=[...l[h]]; top[4]=3; top[9]=SK[i]?SK[i][1]:2.5; const o=dealO(i,l.filter((_,k)=>k!==h)); o.splice(2,0,top); return o; }
function dealO(i,l){ const w=l.map(m=>m[0]==='SENIORITY'||m[0]==='NAME'?0:""")
rep("const BIG=m=>m&&(", "const BIG=m=>m&&(m[9]!==undefined||")
rep("const b0=baseDmg(x,y), T=m[4]; return m[0]==='STRIKE'?", "const b0=baseDmg(x,y), T=m[4]; return m[9]!==undefined?b0*skX(m[9]):m[0]==='STRIKE'?")
rep("      const ck=CLASH[mv[1]];\n", "      if(mv[9]!==undefined){ d=Math.round(b0*skX(mv[9])); line='必殺！ '+line; }\n      const ck=CLASH[mv[1]];\n")

# 戦闘力：重みを、必殺技を入れた試合で測り直した（並びの散らばりは今までと同じ）。最後の1つは必殺技の珍しさ（SK）
import re as _re
_m=_re.search(r"const SC_W=\[[^\]]*\];[^\n]*", s); rep(_m.group(0), "const SC_W=[0.05167,0.28021,0.14178,0.10507,0.0178,-0.11094,0.00638,-0.24221,0.01428,0.00133,-0.03462,0.02038,-0.04857,0.07397,0.205];   // 最後の1つは必殺技の珍しさ（SK）")
rep("'HASTE','SLOW'].map(k),SB[i]||0]", "'HASTE','SLOW'].map(k),SK[i]?SK[i][1]:2.5]")
rep("Math.round(10**(s-19.1985))", "Math.round(10**(s-12.75))")

# さがしもの：必殺技を入れると、1種類だけで大物を倒せてしまうことの多いモノを、候補から外す
_l=_re.search(r"SG_L=\[[^\]]*\]", s).group(0); _n=_l
for _t in ['フライパン','マグカップ','電子レンジ','スリッパ','電球']:
    assert _n.count("'"+_t+"'")==1, _t; _n=_n.replace("'"+_t+"',",'').replace(",'"+_t+"'",'')
rep(_l,_n)

# ---- 243. かざしたものが、そのまま戦う。今日の王者を倒せ（2026-12-31 試作。作者「140万の記事が活躍できる×Wikipedia版バーコードバトラー×直感的」に立ち返る案に「進めてみて」）
#   ・モノに加えて、書いてある言葉も読む（216番で外した文字の読み取りを戻す）。1つのカメラで、大きく写した文字が囲まれていればその言葉、なければモノが選手になる。勝手には始めず、必ず「撮る」を押す
#   ・相手は全員共通の「今日の王者」だけ。最初の王者は日替わりの記事（tools/daily.txt）で、だれかが勝つと替わる。その日の最後の王者は「歴代の王者」に残る。仕組みは worker/src/field.mjs
#   ・大物の体力を削る遊び・さがしもの・金の印・12分野の王座は、この1つにまとめて画面から外した。PLiCy 版は今までどおり
#   ・どの王者にもほぼ勝てる言葉がないことを先に測った（2026-12-31。219の記事を相手に、言葉 約6.9万語で平均46%、98%以上は0語、90%以上は約0.3%）
DL = [l for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'daily.txt'), encoding='utf-8').read().split('\n') if l and l[0] != '#']
assert len(DL) == len(set(DL)) and len(DL) > 100
open(os.path.join(os.path.dirname(dst), 'daily.mjs'), 'w', encoding='utf-8').write('/* 日替わりの最初の王者（tools/daily.txt から自動生成。直接編集しない）。1つ目が 2027-01-02 */\nexport const DAILY = ' + json.dumps(DL, ensure_ascii=False, separators=(',', ':')) + ';\n')
def cut(start, end, b=''):
    """start から end の手前までを置き換える（end は残す）"""
    global s
    assert s.count(start) == 1, (s.count(start), start[:60])
    i = s.index(start); j = s.index(end, i + len(start)); s = s[:i] + b + s[j:]

# --- 入口の文 ---
rep('<p class="sub">身のまわりのモノで、百科の大物に挑む。</p>', '<p class="sub">かざしたものが、そのまま戦う。</p>')
rep('<small>大物図鑑・技図鑑・称号</small>', '<small>技図鑑・称号</small>')

# --- 記録と称号：大物・さがしものの代わりに、王者になった回数と、その日の王者として残った日 ---
rep("[['mr1','見つけた種類'],['mr2','倒した大物'],['mr3','王座に就いた回数']]", "[['mr1','見つけた種類'],['mr3','王者になった回数'],['mr2','その日の王者']]")
rep("[['bsbtn','大物図鑑','bsp'],['dexbtn','技図鑑','dexp']", "[['dexbtn','技図鑑','dexp']")
rep("setTimeout(mrDraw,0); bsBind(); dexBind();", "setTimeout(mrDraw,0); dexBind();")
cut("/* 大物・さがしもの・王座の記録（この端末だけ。", "async function achState()", r"""/* 王座の記録（この端末だけ。hk-mrec = {th:王者になった回数, dy:{日付:その日の最後の王者だった自分の記事}, df:防いだ回数, low・wd:一度でもあれば1}） */
const mrGet=()=>{ let o=null; try{ o=JSON.parse(localStorage.getItem('hk-mrec')||'null'); }catch(_){} o=o&&typeof o==='object'&&!Array.isArray(o)?o:{}; if(!o.dy||typeof o.dy!=='object') o.dy={}; return o; };
const mrPut=o=>{ try{ localStorage.setItem('hk-mrec',JSON.stringify(o)); }catch(_){} mrDraw(); }, mrDays=o=>Object.keys(o.dy).length;
function mrDraw(){ const o=mrGet(), put=(q,n)=>{ const e=$(q); if(e) e.textContent=n.toLocaleString('ja-JP'); }; put('#mr1',mnList().length); put('#mr2',mrDays(o)); put('#mr3',+o.th||0); }
const mrState=()=>{ if(window.HK_ORIGIN) return {}; const o=mrGet(), L=mnList(), sc={}, P=L.map(e=>e[1][4]).filter(n=>n>0); for(const e of L){ const k=mcOf(e[0],e[1]); sc[k]=(sc[k]||0)+1; } return {m:L.length,sc,sh:MC.filter(m=>sc[m[0]]).length,hi:Math.max(0,...P),lo:Math.min(1e9,...P),dy:mrDays(o),r:o}; };
""")
rep("setTimeout(()=>{ if(!window.HK_ORIGIN&&scDone()&&mrGet().d!==jstDay()) mrScan(scGet()); achCheck(false); },1500);", "setTimeout(()=>achCheck(false),1500);")
cut(" ['x1','はじめての1枚'", " ['d10','技マニア見習い'", """ ['x1','はじめての1枚','はじめて呼び出した',s=>s.m>=1,'図鑑'],['x10','見習い収集家','10種類集めた',s=>s.m>=10],['x30','収集家','30種類集めた',s=>s.m>=30],['x100','百種の主','100種類集めた',s=>s.m>=100],['x300','歩く百科事典','300種類集めた',s=>s.m>=300],
 ['xs6','棚めぐり','6つの棚をうめた',s=>s.sh>=6],['xs12','全館制覇','すべての棚をうめた',s=>s.sh>=MC.length],['xa','小さな動物園','生きものを10種類集めた',s=>s.sc.a>=10],['xf','食いしん坊','食べもの・飲みものを10種類集めた',s=>s.sc.f>=10],['xt','道具箱','文具と道具を10種類集めた',s=>s.sc.s>=10],['xh','歴史の証人','歴史とできごとを5種類集めた',s=>s.sc.H>=5],
 ['xp','規格外','戦闘力10,000以上を呼び出した',s=>s.hi>=10000],['xl','能ある鷹','戦闘力500未満を呼び出した',s=>s.lo<500],
 ['th1','王座奪取','今日の王者になった',s=>s.r.th>=1,'王者'],['th5','王座の常連','今日の王者に5回なった',s=>s.r.th>=5],['th30','王の中の王','今日の王者に30回なった',s=>s.r.th>=30],['kl','大金星','王者の3分の1以下の戦闘力で勝った',s=>s.r.low],['kt','言葉の力','書いてある言葉で王者になった',s=>s.r.wd],
 ['df5','鉄壁','挑戦を5回しりぞけた',s=>s.r.df>=5],['dy1','歴代の王者','その日の最後の王者になった',s=>s.dy>=1],['dy7','七つの王冠','その日の最後の王者に7回なった',s=>s.dy>=7],
""")

# --- 試合の画面：体力の数字と「○○削った」をやめ、ほかの王座戦と同じ見せ方にする ---
rep("r=live?scView(an.r,live):an.r,", "r=an.r,")
rep("${live?`<span class=\"pwt\">体力 <b id=\"scM\">${scNum(live.p)}</b></span>`:''}${live&&an.type==='kurabe'?'<span class=\"hpbar\"><i id=\"hpA\" style=\"width:100%\"></i></span>':''}", "")
rep("${live?`<span class=\"pwt\">体力 <b id=\"scH\">${scNum(live.h0)}</b></span>`:''}${live&&an.type==='kurabe'?'<span class=\"hpbar\"><i id=\"hpB\" style=\"width:100%\"></i></span>':''}", "")
rep("if(live){ $('#scM').textContent=scNum(l.hp[0]); $('#scH').textContent=scNum(l.hp[1]); ['A','B'].forEach((s,j)=>{ $('#hp'+s).style.width=(l.hp[j]/r.max[j]*100)+'%'; }); }", "")
rep(" if(live){ if(live.dead) return; s.className='kostamp'; s.textContent=live.win?'会心！':'−'+scNum(live.dmg); } sb.append(s);", " sb.append(s);")
rep("if(lv){ scEnd(lv); return; }", "if(lv&&current.orig.k==='scan'){ scEnd(lv); return; }")
rep("""${M.res.field&&!M.replay?(M.res.result==='win'?'<button type="button" class="btn big" id="shsc">スキャンに戻る</button><button type="button" class="btn" id="thr">王座を見る</button>':'<button type="button" class="btn big" id="thr">別のモノで挑む</button><button type="button" class="btn" id="shsc">スキャンに戻る</button>'):`<button""", """${!window.HK_ORIGIN?`<button type="button" class="btn big" id="thr">${M.replay?'いまの王者に挑む':M.res.result==='win'?'王座を見る':'次を撮る'}</button>`:`<button""")
rep("const x=M.res; $('#thr').onclick=()=>{ ringClose(); if(x.field) shOpen(x.field); else shGo(''); }; if($('#shsc')) $('#shsc').onclick=()=>{ ringClose(); $('#scan').scrollIntoView({block:'start'}); }; }", "$('#thr').onclick=()=>{ const L=current.orig&&current.orig.live; if(L) L.go=M.res.result==='win'?'home':'again'; ringClose(); if(!L) $('#scan').scrollIntoView({block:'start'}); }; }")
rep("`「${fdNm(x.field)}」の王者に。`", "`${fdNm(x.field)}の王者に。`")
repall('id="toscan">大物に挑む</button>', 'id="toscan">王者に挑む</button>')
rep("setTimeout(()=>{ if(scDone()) scAgain(); scSee(); },350);", "setTimeout(scSee,350);")
repall("スキャンに戻る", "もどる")

# --- 相手：日替わりの大物をやめる ---
cut("const SC_BOSS=[", "/* ---------- 拾った言葉（この端末だけ。")

# --- 図鑑：言葉で呼び出した人物・歴史・作品の棚を足す ---
rep("地平線|水平線|風景|地球|惑星|流星|日食|桜島|草原|湿原|干潟|サンゴ礁|恒星\"]], MC_V='1',", "地平線|水平線|風景|地球|惑星|流星|日食|桜島|草原|湿原|干潟|サンゴ礁|恒星\"],[\"P\",\"人物\",\"\"],[\"H\",\"歴史とできごと\",\"\"],[\"W\",\"作品\",\"\"]], MC_V='2',")
rep("C=(g.cc||[]).filter(x=>!/^パラメータ|^参照方法$|^正確性$/.test(x)); if(", """C=(g.cc||[]).filter(x=>!/^パラメータ|^参照方法$|^正確性$/.test(x)); if(c==='ヒト') return 'P';
  if(/戦争|戦い|合戦|内戦|事件|内乱|反乱|革命|条約|一揆|政変|歴史上の|時代$|幕府|王朝|帝国|クーデター|かつて存在した国/.test(c)||/の(乱|変|戦い|役)$/.test(b)) return 'H'; if(/漫画|アニメ|映画|ドラマ|番組|楽曲|アルバム|シングル|小説|文学作品|戯曲|物語|随筆|童話|ゲーム作品|コンピュータゲーム|フランチャイズ|架空|登場人物|キャラクター/.test(c)) return 'W'; if(""")
repall("モノ図鑑", "図鑑")
rep("'撮ったモノが、写真つきでここに残る'", "'かざしたものが、写真つきでここに残る'")
rep(">選んだモノを消す<", ">選んだものを消す<")
rep("${shMy().filter(y=>y.t===one[0]&&shMine(y.k)).map(y=>`<small class=\"sh-t\">${fdNm(y.k)}の王者</small>`).join('')}", "${dyMine()&&DAY.champ.title===one[0]?'<small class=\"sh-t\">今日の王者</small>':''}${Object.entries(mrGet().dy).filter(e=>e[1]===one[0]).slice(-3).map(e=>`<small class=\"sh-t\">${mdJ(e[0])}の王者</small>`).join('')}")
cut("    ${one[0]===scBoss()?''", "<div class=\"fsub\" id=\"wdmsg\"", """    ${DAY&&DAY.champ.title===one[0]?'':DAY&&DAY.met.includes(one[0])?'<button type="button" class="btn big" disabled>挑戦ずみ</button>':'<button type="button" class="btn big" id="wdbk">王者に挑む</button>'}${FREE?'<button type="button" class="btn" id="wdfr">自由対戦に出す</button>':''}""")
rep("$('#wdbk').onclick=()=>bkGo(t);\n  if($('#wdth')) $('#wdth').onclick=()=>goThrone(t); }", "$('#wdbk').onclick=()=>bkGo(t); }")

# --- 今日の王者 ---
cut("/* 分野の王座。SH = ", "/* 自分のモノのその後。", """/* 今日の王者。DAY = /api/day の中身 {k:日付の印, seed:最初の王者, champ:いまの王者, recent:最近の試合, met:いまの王者ともう戦った記事}
   hk-fdk = [{r:王者の番号, k:日付の印, t:記事名, n:表示名, df:最後に見た防衛の回数}] この端末から送り出した王者 */
const FDL=""" + json.dumps([x[:2] for x in FL], ensure_ascii=False, separators=(',', ':')) + r""", fdNm=k=>/^d\d/.test(k)?mdJ(k.slice(1)):(FDL.find(x=>x[0]===k)||[0,''])[1];   // FDL：前の「分野の王座」の試合のリンクを開いたときの名前
const SH_KEY='hk-fdk'; let DAY=null, DAYAT=0, SHN=[], DYF='';
const shMy=()=>{ const L=lsJ(SH_KEY); return Array.isArray(L)?L.filter(x=>x&&x.r>0&&/^d\d/.test(x.k)):[]; }, shPut=L=>lsJ(SH_KEY,L.slice(-24)), dyMine=()=>!!(DAY&&DAY.champ.id&&shMy().some(x=>x.r===DAY.champ.id));
async function dyGet(re){ if(DAY&&!re) return DAY; const d=await fetch(API+'/api/day').then(r=>r.json()); if(!d.champ) throw new Error('day'); DAY=d; DAYAT=Date.now(); return d; }
// 王者が替わったときの写し（old：いま倒した王者は、続けては挑めない）
function dyTo(c,old){ if(!c) return; if(c.k!==DAY.k) DAY={k:c.k,seed:'',champ:c,recent:[],met:[]}; else if(c.id!==DAY.champ.id||c.title!==DAY.champ.title) DAY={...DAY,champ:c,met:old?[old]:[]}; else DAY.champ=c; }
async function shLoad(){ if(!API) return; try{ await dyGet(true); }catch(_){ return; } scHeadUp(); wdDraw(); shNews(); dyPast(); }
const shGo=t=>{ if(t&&mnProof(t)) return bkGo(t); $('#scan').scrollIntoView({behavior:'smooth',block:'start'}); };
/* きのうまでの、その日の最後の王者 */
async function dyPast(all){ const el=$('#throne'); if(!el||window.HK_ORIGIN) return; if(!dyPast.L||dyPast.d!==DAY.k){ try{ const d=await fetch(API+'/api/day/past').then(r=>r.json()); dyPast.L=d.list||[]; dyPast.d=DAY.k; }catch(_){ return; } }
  const L=dyPast.L, me=mrGet().dy; el.hidden=!L.length; if(!L.length) return; el.innerHTML=`<div class="sechead"><h2>歴代の王者</h2></div><ol class="dy-p">${L.slice(0,all?60:7).map(c=>`<li><small>${fdNm(c.k)}</small><div><b>${esc(c.display)}</b><small>${[me[c.k.slice(1)]===c.title?'あなた':dyWho(c),c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small></div></li>`).join('')}</ol>${!all&&L.length>7?'<div><button type="button" class="btn small" id="dypa">すべて見る</button></div>':''}`; if($('#dypa')) $('#dypa').onclick=()=>dyPast(true); }
const dyWho=c=>c.own&&c.holder&&c.holder!=='名無しの挑戦者'?esc(c.holder):'';
""")
# 自分の王者のその後：日付が替わるまで守り切ったら、その日の王者として1回知らせて、記録に残す
rep("if(r.st==='on'){ if(up>0)", "if(up>0) df+=up; if(r.st==='on'&&DAY&&x.k<DAY.k){ dy[x.k.slice(1)]=x.t; N.push({...x,st:'crown',up,df:r.defenses}); } else if(r.st==='on'){ if(up>0)")
rep("by=new Map((d.list||[]).map(r=>[r.id,r])), N=[], keep=[];", "by=new Map((d.list||[]).map(r=>[r.id,r])), N=[], keep=[], dy={}; let df=0;")
rep("shPut(keep); if(N.length){ const o={lost:0,def:1};", "shPut(keep); if(df||Object.keys(dy).length){ const o=mrGet(); o.df=(+o.df||0)+df; Object.assign(o.dy,dy); mrPut(o); achCheck(true); } if(N.length){ const o={crown:0,lost:1,def:2};")
rep("T={lost:x=>[`${esc(x.by)}に敗れた`,fdNm(x.k)+'の王座'+df(x)],", "T={crown:x=>[fdNm(x.k)+'の王者！','最後まで守り抜いた'+df(x)],lost:x=>[`${esc(x.by)}に敗れた`,fdNm(x.k)+'の王座'+df(x)],")
rep("<h2>あなたのモノ</h2>", "<h2>あなたの王者</h2>")
rep("${x.st==='lost'?`<button type=\"button\" class=\"btn small\" data-sn=\"${j}\">取り返す</button>`:''}", "${x.st==='lost'&&DAY&&x.k===DAY.k?`<button type=\"button\" class=\"btn small\" data-sn=\"${j}\">取り返す</button>`:''}")
rep("b.onclick=()=>shOpen(SHN[+b.dataset.sn].k));", "b.onclick=()=>scSee());")
rep("const d=$('#shdlg'); if(d&&d.open) d.close(); const w=$('#wddlg');", "const w=$('#wddlg');")
cut("/* 撮ったモノで、どの王座に挑むかを選ぶ */", "const wdPut=", "document.addEventListener('visibilitychange',()=>{ if(!document.hidden&&!window.HK_ORIGIN&&Date.now()-DAYAT>60000&&!ringOn()) shLoad(); });\n")

# --- 入口のカード ---
cut("const scGet=()=>{", "const scWait=")
cut("const scNum=n=>", "/* まず1戦観る：", r"""const scNum=n=>n.toLocaleString('ja-JP');
function scHead(){ const c=DAY&&DAY.champ, my=dyMine(); if(c&&TIX[c.title]===undefined) loadTitle(c.title).then(i=>{ if(i>=0) scHeadUp(); }).catch(()=>{});
  return `<div class="sechead"><h2>今日の王者</h2><span id="scdy">${DAY?fdNm(DAY.k):''}</span></div><div class="sc-boss${my?' my':''}">${c?`${my?mnPic(mnGet(),c.title,c.display):''}<b style="font-size:min(${Math.floor(76/Math.max(...fellNm(c.display).map(x=>x.length)))}vw,40px)">${fellNm(c.display).map(esc).join('<wbr>')}</b>${TIX[c.title]>=0?pwTx(TIX[c.title]):'<span class="pwt">　</span>'}<small>${[my?'あなたの王座':dyWho(c),c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small>`:'<b>　</b><span class="pwt">　</span>'}</div>`; }
const scRec=()=>{ const R=DAY?DAY.recent.slice(0,3):[]; return R.length?`<b>最近の試合</b>${R.map(x=>`<p><a class="rp" href="?c=${x.id}" data-c="${x.id}">${esc(x.display)} 対 ${esc(x.cdisplay)}</a><small>${RES[x.result]||''}　${x.name&&x.name!=='名無しの挑戦者'?esc(x.name)+'・':''}${esc(dt(x.at))}</small></p>`).join('')}`:''; };
const scHeadUp=()=>{ const e=$('#scan .sc-boss'), r=$('#scrc'); if(!e) return; const d=document.createElement('div'); d.innerHTML=scHead(); e.replaceWith(d.querySelector('.sc-boss')); $('#scdy').textContent=d.querySelector('#scdy').textContent; if(r){ r.innerHTML=scRec(); r.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shReplay(a.dataset.c); }); } };
const bwLb=()=>(tdRaw(BW_K)[jstDay()]||{}).done?'もう一度観る':'まず1戦観る';
function scIdle(msg,pic){ const er=/\n/.test(msg||''); const el=$('#scan'); if(!el) return; el.innerHTML=scHead()+`${er?scEr(msg,pic):`<div class="sc-msg" aria-live="polite">${esc(msg||'')}</div>`}<button type="button" class="btn big" id="scopen">カメラを開く</button><button type="button" class="btn" id="scbw">${bwLb()}</button><div class="wd-f"><button type="button" class="btn small" id="scob">写真を選ぶ</button><input type="file" id="scobf" accept="image/*" hidden>${bkList().length?'<button type="button" class="btn small" id="scbk">図鑑から選ぶ</button>':''}</div><div class="sc-msg">端末で見分けられない写真は、画像AIに送ります</div><div class="sh-r" id="scrc"></div>`; scHeadUp(); if(er){ scBuzz(); const r=el.querySelector('.sc-er').getBoundingClientRect(); if(r.top<0||r.bottom>innerHeight) el.querySelector('.sc-er').scrollIntoView({block:'center'}); }
  $('#scob').onclick=()=>{ scAudio(); $('#scobf').click(); }; $('#scobf').onchange=e=>{ const f=e.target.files[0]; if(f) scObFile(f); };
  $('#scopen').onclick=()=>scSee(); $('#scbw').onclick=()=>bwOpen(); if($('#scbk')) $('#scbk').onclick=()=>bkOpen(); }
""")

# --- まず1戦観る：相手は、今日の最初の王者 ---
rep("const b=await loadTitle(scBoss()); if(b<0) return null; const want=hash('bw/'+d)%2===1, sg=sgDay();", "const y=await dyGet(), b=await loadTitle(y.seed||y.champ.title); if(b<0) return null; const want=hash('bw/'+d)%2===1;")
rep("BW_L.filter(t=>!sg.includes(t)).sort(", "[...BW_L].sort(")
rep("if(i<0||BLOCK.has(i)||isChamp(i)) continue;", "if(i<0||i===b||BLOCK.has(i)) continue;")
rep("<h2>本日の大物</h2>", "<h2>まず1戦</h2>")

rep("'【百科拳典 本日の大物】'", "'【百科拳典 今日の王者】'")
rep("(c.orig.k==='scan'||c.orig.k==='watch')?'本日の大物に挑戦'", "(c.orig.k==='scan'||c.orig.k==='watch')?'まず1戦'")
rep("かわりに、本日の大物に挑めます", "かわりに、今日の王者に挑めます")
rep("'「図鑑から選ぶ」で、集めたモノが挑めます'", "'文字を写すか、「図鑑から選ぶ」で挑めます'")
# --- 図鑑から挑む ---
cut("const scAgain=()=>", "const bkPic=", "const bkList=()=>{ const f=new Set(DAY?[DAY.champ.title,...DAY.met]:[]); return mnList().filter(e=>!f.has(e[0])); };\n")
rep("/* 図鑑のモノで、本日の大物に挑む */", "/* 図鑑から、今日の王者に挑む */")
rep("scAudio(); scStop(); if(scDone()) scAgain(); scIdle(); const my=++SCT, pic=await bkPic(t),", "scAudio(); scStop(); scIdle(); const my=++SCT, pic=await bkPic(t),")

# --- カメラ：モノと文字の両方を見る ---
rep("const SC_OB='モノを大きく写して、撮ってください', SC_NO={paper:'紙に書いたものは呼び出せません\\nモノを写してください',person:'人は呼び出せません\\nモノを写してください',none:'何が写っているか分かりません\\n明るい所で、モノを大きく写してください'};",
    "const SC_OB='モノか文字を大きく写して、撮ってください', SC_NO={paper:'文字が読めませんでした\\n文字を大きく、まん中に写してください',person:'人は呼び出せません\\nほかのものを写してください',none:'何が写っているか分かりません\\n明るい所で、大きく写してください'};")
rep("""const H=Array.isArray(d.hits)?d.hits:[], g=sgGot(), L=sgDay(), sg=H.find(h=>L.includes(h.title)&&!g.includes(h.title)), h=sg||H[0];
  return h?{...h,k:h.title,sg:!!sg||L.includes(h.title),shelf:h===H[0]&&MC.some(m=>m[0]===d.shelf)?d.shelf:''}:""", """const h=(Array.isArray(d.hits)?d.hits:[])[0];
  return h?{...h,k:h.title,shelf:MC.some(m=>m[0]===d.shelf)?d.shelf:''}:""")
rep("の記事が見つかりません\\nほかのモノを写してください`}; }\n", r"""の記事が見つかりません\nほかのものを写してください`}; }
/* 文字：カメラのまん中の帯（横2：縦1）だけを、端末の中で読み続ける（lib/ocr/worker.mjs）。映像はどこにも送らない。部品（約7MB）はカメラを開いてから裏で読み込み、それまではモノだけを撮れる
   大きく写した言葉だけを選手にする（字の高さが、画面の幅の4.5%以上）。缶やラベルの小さな字に、モノを横取りされないように */
let OCW=null, OCR=false, OCN=0, TXW=null, TXH='';   // TXW：いま囲んでいる言葉。TXH：いま断った言葉（ほかの言葉を写すまで、断りの札を残す）
const OCQ=new Map(), OCNO=new Set();
const ocAsk=(m,tr)=>new Promise(f=>{ if(!OCW) return f(null); const id=++OCN; OCQ.set(id,f); OCW.postMessage({id,...m},tr||[]); });
function ocOn(){ if(OCW!==null||window.HK_ORIGIN||typeof DecompressionStream==='undefined'||navigator.connection&&navigator.connection.saveData) return; const off=v=>{ if(OCW) OCW.terminate(); OCW=v; OCR=false; OCQ.forEach(f=>f(null)); OCQ.clear(); };
  try{ OCW=new Worker('lib/ocr/worker.mjs?v='+VER+'&w=5&e='+EY_V,{type:'module'}); OCW.onerror=()=>off(false); OCW.onmessage=e=>{ const d=e.data, f=OCQ.get(d.id); if(f){ OCQ.delete(d.id); f(d.ok?d:null); } };
    ocAsk({type:'load',base:new URL('./',location.href).href.replace(/[?#].*$/,'')}).then(r=>{ if(r) OCR=true; else if(OCW) off(null); }); }catch(_){ OCW=false; } }
async function ocLoop(v,my,tx,ov){ const F=document.createElement('canvas'), S=document.createElement('canvas'), fx=F.getContext('2d',{willReadFrequently:true}), sx=S.getContext('2d',{willReadFrequently:true}); S.width=512; S.height=256; let miss=9, idle=0;
  const show=(w,q,W)=>{ const n=w?w.w:''; if((TXH||(TXW?TXW.w:'')!==n)&&(w?w.k!==TXH:!TXH)){ tx.innerHTML=w?`<b class="sc-w">${esc(n)}</b>`:esc(SC_OB); TXH=''; } TXW=w; ov.innerHTML=w?`<path d="M${q.map(([x,y])=>(x/W*1000).toFixed(0)+' '+(y/W*1000).toFixed(0)).join('L')}Z"/>`:''; };
  while(my===SCT&&v.isConnected&&OCW!==false){ const vw=v.videoWidth, vh=v.videoHeight; if(!OCR||!vw||v.paused||document.hidden||ringOn()){ await scWait(150); continue; }
    const z=Math.min(vw,vh), W=Math.min(1280,z&~1), H=W>>1; if(F.width!==W||F.height!==H){ F.width=W; F.height=H; } fx.drawImage(v,(vw-z)/2,(vh-z/2)/2,z,z/2,0,0,W,H); sx.imageSmoothingQuality='high'; sx.drawImage(F,0,0,512,256);
    const a=fx.getImageData(0,0,W,H).data, s=sx.getImageData(0,0,512,256).data, r=await ocAsk({type:'read',full:a,W,H,small:s,w:512,h:256,ax:.5,ay:.5},[a.buffer,s.buffer]); if(my!==SCT) return; if(!r||v.paused){ await scWait(150); continue; }
    let w=r.pick>=0?r.words[r.pick]:null; if(w&&(w.p<.5||OCNO.has(w.k)||Math.hypot(w.q[3][0]-w.q[0][0],w.q[3][1]-w.q[0][1])<W*.045)) w=null;
    if(w){ const t=await ocAsk({type:'title',k:w.k}); if(my!==SCT) return; if(v.paused) continue; if(!t||t.title===null){ if(t) OCNO.add(w.k); w=null; } }
    if(w){ miss=0; idle=0; show({w:w.w,k:w.k,q:w.q,W},w.q,W); } else { idle++; if(++miss===2) show(null); }   // 1回読めなかっただけでは消さない
    await scWait(idle>8?300:30); } }
// 言葉の写真：囲んだ言葉のまわりを、正方形に切り抜く
function ocPic(v,w,vw=v.videoWidth,vh=v.videoHeight,top=.25){ const z=Math.min(vw,vh), k=z/w.W, X=w.q.map(p=>p[0]*k), Y=w.q.map(p=>p[1]*k+z*top), n=Math.min(z,Math.max((Math.max(...X)-Math.min(...X))*1.12,(Math.max(...Y)-Math.min(...Y))*1.5,z*.35)), at=A=>Math.max(0,Math.min(z-n,(Math.max(...A)+Math.min(...A)-n)/2)), c=document.createElement('canvas'), x=c.getContext('2d'); c.width=c.height=512; x.imageSmoothingQuality='high'; x.drawImage(v,(vw-z)/2+at(X),(vh-z)/2+at(Y),n,n,0,0,512,512); return c; }
// 選んだ写真：まん中の正方形の文字を全部読み、いちばん大きく写った言葉を選ぶ。なければ null（モノとして見分ける）
async function ocShot(im,my){ ocOn(); for(let k=0;k<80&&OCW&&!OCR&&my===SCT;k++) await scWait(100); if(!OCR||my!==SCT) return null; const vw=im.width, vh=im.height, z=Math.min(vw,vh), W=Math.min(1280,z), F=document.createElement('canvas'), S=document.createElement('canvas'), px=(c,n)=>{ c.width=c.height=n; const x=c.getContext('2d'); x.imageSmoothingQuality='high'; x.drawImage(im,(vw-z)/2,(vh-z)/2,z,z,0,0,n,n); return x.getImageData(0,0,n,n).data; }, a=px(F,W), s=px(S,512);
  const r=await ocAsk({type:'read',all:true,full:a,W,H:W,small:s,w:512,h:512},[a.buffer,s.buffer]); for(const l of r&&r.all||[]) for(const w of [...l.words].sort((p,q)=>q.k.length-p.k.length)){ if(w.p<.6||Math.hypot(w.q[3][0]-w.q[0][0],w.q[3][1]-w.q[0][1])<W*.045) continue; const t=await ocAsk({type:'title',k:w.k}); if(t&&t.title!==null) return {w:w.w,k:w.k,q:w.q,W}; } return null; }
// 読んだ言葉 → 記事と「撮った証し」。送るのは、選んだ言葉だけ
async function scWord(w){ let d, st=0; try{ const r=await fetch(API+'/api/see',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({word:w.k,client:clientId()})}); st=r.status; d=await r.json(); }catch(_){ return {say:'つながりませんでした\n通信の状態を確かめて、もう一度試してください'}; }
  if(st===429) return {say:'今日はもう、文字を読めません\nまた明日、写してください'}; const h=d.hits&&d.hits[0]; return h?{...h,k:h.title,shelf:'',txt:1}:{say:st===404?`「${w.w}」は呼び出せません\nほかのものを写してください`:'読み取れませんでした\nもう一度試してください'}; }
""")
rep("async function scSee(){ scAudio(); eyOn(); const el=$('#scan'), my=++SCT;", "async function scSee(){ scAudio(); eyOn(); ocOn(); TXW=null; TXH=''; const el=$('#scan'), my=++SCT;")
rep("<video playsinline muted autoplay></video></div><div class=\"sc-txt\" id=\"sctx\"", "<video playsinline muted autoplay></video><svg viewBox=\"0 0 1000 500\" preserveAspectRatio=\"none\" aria-hidden=\"true\"></svg></div><div class=\"sc-txt\" id=\"sctx\"")
rep("width:{ideal:1280},height:{ideal:960}", "width:{ideal:1920},height:{ideal:1080}")
rep("loadTitle(scBoss()).catch(()=>{}); tx.textContent=SC_OB; b.disabled=false;", "dyGet().then(()=>scHeadUp()).catch(()=>{}); tx.textContent=SC_OB; b.disabled=false; ocLoop(v,my,tx,el.querySelector('.sc-cam svg'));")
rep("const c=scSq(v,v.videoWidth,v.videoHeight); v.pause(); cam.classList.add('on'); tx.textContent='見分けています…';\n    const r=await scName(c);", "const W=TXW, c=W?ocPic(v,W):scSq(v,v.videoWidth,v.videoHeight); v.pause(); cam.classList.add('on'); if(!W) tx.textContent='見分けています…';\n    const r=W?await scWord(W):await scName(c);")
rep("else { tx.textContent=r.w; if(await scPick({...r,pic:c},r.title,c,my)) return; }\n    if(my!==SCT) return; v.play().catch(()=>{});", "else { tx.textContent=r.w; if(await scPick({...r,pic:c},r.title,c,my)) return; }\n    if(my!==SCT) return; TXH=tx.querySelector('.sc-er')?W?W.k:'-':''; if(!TXH){ TXW=null; el.querySelector('.sc-cam svg').innerHTML=''; } v.play().catch(()=>{});")

rep("async function scObFile(f){ eyOn(); const my=++SCT, el=$('#scan'); let c=null;\n  try{ const im=await createImageBitmap(f);", "async function scObFile(f){ eyOn(); const my=++SCT, el=$('#scan'); let c=null, im=null;\n  try{ im=await createImageBitmap(f);")
rep("const r=await scName(c); if(my!==SCT) return; if(r.say) return scIdle(r.say,c);", "const W=await ocShot(im,my).catch(()=>null); if(my!==SCT) return; if(W){ c=ocPic(im,W,im.width,im.height,0); c._ph=true; const e=el.querySelector('.sc-pv canvas'); if(e) e.replaceWith(c); $('#sctx').textContent=W.w; }\n    const r=W?await scWord(W):await scName(c); if(my!==SCT) return; if(r.say) return scIdle(r.say,c);")
# --- 挑む ---
cut("// ピッ → 1戦 → カメラへ戻る。", "/* 戦闘力：記事の基礎の力", r"""// ピッ → 今日の王者と1戦 → カメラへ戻る。カメラは試合の画面の裏で開いたまま待つ。王座を見に行くときと、写真・図鑑で断るときは true を返して、この回を終える
async function scPick(w,t,F,my){ const tx=$('#sctx')||$('#scan .sc-msg'), say=x=>{ if(F._ph){ scIdle(x,w.pic); return true; } if(tx) tx.innerHTML=scEr(x); scBuzz(); return false; }, nx=w.bk?'ほかのものを選んでください':'ほかのものを写してください';
  scBeep(); if(tx) tx.textContent=w.w; let i=-1; try{ [i]=await Promise.all([loadTitle(t),dyGet()]); }catch(_){}
  if(my!==SCT) return true; if(i<0||!DAY) return say('読み込めませんでした\n通信の状態を確かめて、もう一度試してください'); if(BLOCK.has(i)) return say(`「${w.w}」は、いま使えません\n${nx}`);
  const name=F_name(i), p=scPw(i), isNew=!w.bk&&!!w.proof&&wdAdd(t,name,w.proof,p,w.shelf); if(w.proof&&!w.bk){ mnPut(t,w.pic); wdDraw(); }
  if(t===DAY.champ.title) return say(`「${name}」は、いまの王者です\n${nx}`); if(DAY.met.includes(t)) return say(`「${name}」は、もう王者と戦いました\n${nx}`);
  const cam=!!$('#scan .sc-cam'), L={name,p,isNew,t,cam,nx:cam?'次を撮る':w.bk?'次を選ぶ':'次を撮る',go:''}, [d]=await Promise.all([dyAsk(t,w.proof||mnProof(t)),scCall(L,w.pic)]); if(my!==SCT) return true;
  if(d.error){ if(d.known) DAY.met.push(t); scHeadUp(); return say(/。/.test(d.error)?d.error.replace('。','\n'):d.error+'\n'+nx); }
  const win=d.result==='win', S=shMy(), old=S.find(x=>x.r===d.champ.id), b=await loadTitle(d.champ.title).catch(()=>-1); if(old){ if(win) S.splice(S.indexOf(old),1); else if(!d.gone) old.df=(old.df||0)+1; }   // 自分どうしの試合は、あとで知らせない
  if(win){ if(d.reign) S.push({r:d.reign,k:d.field,t,n:name,df:0}); const o=mrGet(); o.th=(+o.th||0)+1; if(w.txt) o.wd=1; if(b>=0&&p*3<=scPw(b)) o.low=1; mrPut(o); } shPut(S);
  const key=d.field+'/'+d.champ.id; Object.assign(L,{d,win,foe:d.champ.display,first:DYF!==key}); DYF=key; dyTo(d.cur,win?d.champ.title:''); if(!win&&DAY.champ.id===d.champ.id) DAY.met.push(t); if(my!==SCT) return true;
  if(b>=0) await new Promise(done=>{ L.done=done; MODE={res:d,no:d.reignNo}; ORIG={k:'scan',live:L}; startBattle([i,b]); if(!ringOn()) done(); }); else L.go='home';
  w.go=L.go; dyGet(true).then(()=>scHeadUp()).catch(()=>{}); if(my!==SCT) return true; wdDraw(); if(L.go==='home'){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return true; } scHeadUp(); if(tx) tx.textContent=SC_OB; return false; }
// 挑戦を送る。送る間に王者が替わっていたら、新しい王者に1回だけ挑み直す
async function dyAsk(t,proof,re){ let d, name=''; try{ name=localStorage.getItem('hk-name')||''; }catch(_){} const c=DAY.champ;
  try{ d=await fetch(API+'/api/field/challenge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,field:DAY.k,champ:{no:c.no,title:c.title},name,client:clientId(),proof,...statTag()})}).then(r=>r.json()); }catch(_){ return {error:'つながりませんでした。通信の状態を確かめて、もう一度試してください'}; }
  if(d.changed&&d.champ){ dyTo(d.champ); return re||d.champ.title===t?{error:`王者が「${d.champ.display}」に替わりました`}:dyAsk(t,proof,1); } return d; }
""")
cut("/* 1戦：実際の試合をして削る量を決め、", "/* 音：名前が出るときの上がる3音と、")
rep("tg=L.up?'さがしもの発見！':L.isNew?'はじめて！':'';", "tg=L.isNew?'はじめて！':'';")
# 王座を奪ったときの演出：討伐の演出（217・231番）を、そのまま使う
rep("const N=fellNm(scBn()), fs=", "const N=fellNm(L.foe), fs=")
rep("al=L.o.used.slice(0,-1).map(u=>u[0]).filter((t,k,a)=>a.indexOf(t)===k&&t!==L.t&&G[t]).slice(-12), at=al.slice(-6), hit=at.length?at.map((t,k)=>.55+k*.6/Math.max(4,at.length)):[.5,.72,.94];", "hit=[.5,.72,.94];")
cut("${at.map((t,k)=>{ const a=k*2.4+.6;", "${im(L.t,' class=\"fat z\"')}")
rep("<b>討</b><b>伐</b>${L.isNew?'<i class=\"gm\">金</i>':''}</div>", "<b>王</b><b>座</b></div>")
rep("<small>とどめ</small>", "<small>新しい王者</small>")
cut("${al.length?`<div class=\"fal\">", "</div><canvas></canvas><div class=\"ffl\">")
rep("mute=fellSnd(hit,L.isNew); try{ fellFx(e,N,hit,L.isNew); }catch(_){}", "mute=fellSnd(hit,false); try{ fellFx(e,N,hit,false); }catch(_){}")
cut("function scEnd(L){", "/* 戦闘力の札。どの画面でも", r"""function scEnd(L){ const rs=$('#res'), fl=$('#fnl'); if(!rs) return; rs.hidden=true; if(fl) fl.hidden=true; const d=L.d, r=current.an.r, hp=Math.max(1,Math.round(r.hp[1]/r.max[1]*100)), foe=esc(L.foe), nm=d.name&&d.name!=='名無しの挑戦者'?d.name:'', e=document.createElement('div'); e.className='reshold sc-end card';
  const late=(d.result==='late'||d.gone)&&d.now?`そのすきに、王者は「${esc(d.now.display)}」に替わっていた`:'';
  e.innerHTML=L.win?`<h3>${esc(L.name)}が、<wbr>今日の王者！</h3>${d.reign?`<form id="scnf"${nm?' hidden':''}><input id="scnm" maxlength="16" placeholder="あなたの名前" aria-label="あなたの名前" value="${esc(nm)}"><button type="submit" class="btn">名前を刻む</button></form><small id="scns" role="status">${nm?`王座に「${esc(nm)}」と刻んだ`:''}</small>`:''}<button type="button" class="btn big" id="scnx">王座を見る</button><div class="wd-f c">${d.reign&&nm?'<button type="button" class="btn small" id="scnc">名前を変える</button>':''}<button type="button" class="btn small" id="scrs">結果を見る</button></div>`
    :`<h3>${late?`${esc(L.name)}の${d.result==='late'?'勝ち':'挑戦'}`:d.result==='draw'?'引き分け':`${foe}が、<wbr>王座を守った`}</h3><small>${late||(d.result==='draw'?`王座は${foe}のまま`:`${foe}の体力　残り ${hp}%`)}${L.isNew?`<br>図鑑の「${mcNm(mcOf(L.t,wdGet()[L.t]))}」に追加`:''}</small><button type="button" class="btn big" id="scnx">${L.nx}</button><div class="wd-f c"><button type="button" class="btn small" id="scrs">結果を見る</button></div>`;
  rs.before(e); $('#scnx').onclick=()=>{ L.go=L.win?'home':'again'; ringClose(); }; $('#scrs').onclick=()=>{ $('#scrs').parentNode.remove(); rs.hidden=false; if(fl) fl.hidden=false; rs.scrollIntoView({behavior:'smooth',block:'start'}); };
  if($('#scnc')) $('#scnc').onclick=()=>{ $('#scnf').hidden=false; $('#scnc').remove(); $('#scns').textContent=''; $('#scnm').focus(); };
  if($('#scnf')) $('#scnf').onsubmit=async ev=>{ ev.preventDefault(); const f=$('#scnf'), b=f.querySelector('button'), m=$('#scns'), v=$('#scnm').value.trim(); if(!v||b.disabled) return; b.disabled=true; m.textContent=''; let x=null; try{ x=await fetch(API+'/api/field/name',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reign:d.reign,name:v,client:clientId()})}).then(r=>r.json()); }catch(_){}
    b.disabled=false; if(!x||x.error){ m.textContent=x&&x.error||'つながりませんでした。もう一度押してください'; return; } try{ localStorage.setItem('hk-name',x.name); }catch(_){} if(DAY&&DAY.champ.id===d.reign) DAY.champ.holder=x.name; f.hidden=true; m.textContent=`王座に「${x.name}」と刻んだ`; };
  e.scrollIntoView({block:'center'}); if(L.win&&!L.fell){ L.fell=true; scFell(L); } }
""")

# --- 見た目 ---
cut(".sc-boss{display:grid;", ".sc-cam{position:relative;", """.sc-boss{display:flex;flex-direction:column;align-items:center;gap:4px;padding:18px 12px 14px;border:3px solid var(--ink);border-radius:8px;background:var(--paper);text-align:center}.sc-boss.my{background:var(--hl);color:#111}.sc-boss>b{font-family:var(--f-display);font-weight:400;line-height:1.2;overflow-wrap:anywhere;word-break:keep-all}.sc-boss small{font-size:13px;color:var(--muted)}.sc-boss small:empty{display:none}.sc-boss.my :is(small,.pwt,.pwt b){color:#111}.sc-boss .pwt{font-size:13px}.sc-boss .pwt b{font-size:20px}
.sc-boss .ph{width:112px;height:112px;border:3px solid var(--ink);border-radius:8px;overflow:hidden;background:var(--paper);margin-bottom:4px}.sc-boss .ph img{display:block;width:100%;height:100%;object-fit:cover}.sc-boss .ph i{display:flex;height:100%;align-items:center;justify-content:center;font-style:normal;font-family:var(--f-display);font-size:56px}
#scrc{margin:4px 0 0}#scrc:empty{display:none}#scrc a.rp{color:inherit;text-underline-offset:3px}
.sc-cam svg{position:absolute;left:0;top:25%;width:100%;height:50%;z-index:2}.sc-cam svg path{fill:rgba(255,225,77,.35);stroke:#ffe14d;stroke-width:7;stroke-linejoin:round}.sc-w{display:block;font-family:var(--f-display);font-weight:400;font-size:28px;line-height:1.3;text-align:center}
.sc-end form{display:flex;gap:8px;justify-content:center}.sc-end input{flex:1;min-width:0;width:0;font:inherit;font-size:16px;padding:8px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--ink)}.sc-end small:empty{display:none}.wd-f.c{justify-content:center}
#throne .dy-p{list-style:none;margin:0;padding:0}.dy-p li{display:flex;gap:14px;align-items:baseline;padding:8px 0;border-bottom:1px solid var(--line)}.dy-p li>small{flex:0 0 5.2em;font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}.dy-p b{display:block;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}.dy-p div small{font-size:12px;color:var(--muted)}.dy-p div small:empty{display:none}
""")
_a=s.index(".sc-boss .sc-sg{"); s=s[:_a]+s[s.index("\n",_a)+1:]

# ---- 244. 種類より先に、商品などの名前を見る（2026-12-31。作者「身の回りのものとWikipediaって相性悪い？」→「進めてみて」）
#   ・端末の目が「缶」「菓子」「自動車」などと答えたら、そこで終わらず画像AIに名前を聞く（缶 → ポカリスエット）。画像AIが使えないときは、端末の答えのまま
#   ・商品には小さな字がたくさんある。成分や売り文句は言葉として拾わない。短い言葉やありふれた言葉（いちご、カレー）を囲んだときは、先に写真全体の名前を聞き、商品などの名前がわかればそちらを選手にする
rep("async function scName(c){ const e=await eyLook(c).catch(()=>null); if(e&&e.sure){", "const EY_NM=new Set(" + json.dumps(NMK, ensure_ascii=False, separators=(',', ':')) + ");   // 名前まで聞く種類\nasync function scName(c){ const e=await eyLook(c).catch(()=>null), nm=!!e&&e.sure&&EY_NM.has(e.titles[0]); if(e&&e.sure&&!nm){")
rep("const r=await scAskAI(c); if(!r.off||!e) return r; if(e.loose){", "const r=await scAskAI(c); if(nm&&r.say||r.off&&e&&e.loose){")
rep("if(!q.say) return q; } return {say:'見分けられませんでした\\nよくあるモノを", "if(!q.say) return q; } if(!r.off||!e) return r; return {say:'見分けられませんでした\\nよくあるモノを")
rep("const OCQ=new Map(), OCNO=new Set();", """const OCQ=new Map(), OCNO=new Set('賞味期限 消費期限 食塩相当量 栄養成分 栄養成分表示 原材料 原材料名 名称 内容量 保存方法 製造者 販売者 製造所 限定 期間限定 無添加 着色 着色料 無着色 香料 個包装 要冷蔵 要冷凍 冷蔵 冷凍 エネルギー タンパク質 たんぱく質 脂質 炭水化物 糖質 糖類 ナトリウム カルシウム マグネシウム カロリー アレルゲン 旨み 旨味 コク 高品質 増量 新発売 税込 無料 写真 国産 国内製造 国内産 開封 保存 調理 調理例 電子レンジ kcal net the and with new best before made'.split(' '));   // 包みに書かれた、売り文句や成分
// 短い言葉・ありふれた言葉は、商品の名前の一部や説明のことが多い
const ocWeak=w=>w.k.length<4||/^[a-z0-9]+$/.test(w.k)||MC_T.has(w.w)||MC_T.has(w.w.replace(/[ぁ-ゖ]/g,c=>String.fromCharCode(c.charCodeAt(0)+96)));
const OC_ON=new Set('本 雑誌 絵本 文庫本 漫画 辞典 教科書 新聞 地図 紙 ノートブック カレンダー ポスター 看板 道路標識 ホワイトボード 黒板 テレビ 薄型テレビ ノートパソコン スマートフォン ディスプレイ_(コンピュータ) タブレット_(コンピュータ) 書道 掛軸'.split(' ').map(t=>t.replace('_',' ')));   // 言葉が主役のことが多いもの：言葉のほうを選手にする
async function scRead(w,sq){ if(!ocWeak(w)) return scWord(w); const r=await scAskAI(sq); if(!r.say&&!OC_ON.has(r.title)) return {...r,sq:1}; const q=await scWord(w); return q.say&&!r.say?{...r,sq:1}:q; }""")
rep("c=W?ocPic(v,W):scSq(v,v.videoWidth,v.videoHeight); v.pause(); cam.classList.add('on'); if(!W) tx.textContent='見分けています…';\n    const r=W?await scWord(W):await scName(c);", "sq=scSq(v,v.videoWidth,v.videoHeight); let c=W?ocPic(v,W):sq; v.pause(); cam.classList.add('on'); if(!W) tx.textContent='見分けています…';\n    const r=W?await scRead(W,sq):await scName(c); if(r.sq) c=sq;")
rep("const r=W?await scWord(W):await scName(c); if(my!==SCT) return; if(r.say) return scIdle(r.say,c);", "const r=W?await scRead(W,sq):await scName(c); if(my!==SCT) return; if(r.sq) c=sq; if(r.say) return scIdle(r.say,c);")
rep("const W=await ocShot(im,my).catch(()=>null); if(my!==SCT) return; if(W){", "const sq=c, W=await ocShot(im,my).catch(()=>null); if(my!==SCT) return; if(W){")
rep("if(w.p<.6||", "if(w.p<.6||OCNO.has(w.k)||")
rep("端末で見分けられない写真は、画像AIに送ります", "写真を画像AIに送って調べることがあります")

# ---- 245. カメラを開いている間は、王者・映像・「撮る」を1画面に収める（2026-12-31。作者「「撮る」がちょうどSafariのバーに被ってて、毎回ボタンを押すのにスクロールが必要」）
#   ・王者は1行に縮め、案内と断りは映像の下の端に重ねる（文が長くなっても「撮る」が動かない）
#   ・映像の大きさは、Safari のバーがいちばん出ているときの高さ（svh）で決める。164px は、映像のほか（余白・王者・「撮る」）の高さ
rep("SC_OB='モノか文字を大きく写して、撮ってください'", "SC_OB='モノか文字を大きく写してください'")
rep('</svg></div><div class="sc-txt" id="sctx" aria-live="polite">準備しています…</div><button', '</svg><div class="sc-txt" id="sctx" aria-live="polite">準備しています…</div></div><button')
rep("\n</style>\n</head>", r"""
.sc-cam .sc-txt{position:absolute;left:0;right:0;bottom:0;z-index:3;min-height:0;padding:8px 12px;background:rgba(0,0,0,.6);color:#fff;font-size:14px;text-align:center}.sc-cam .sc-er{text-align:left}
@supports (height:1svh){
#scan:has(.sc-cam) .sechead{display:none}#scan .sc-cam{width:min(100%,max(180px,100svh - 176px));margin:0 auto}
#scan:has(.sc-cam) .sc-boss{display:grid;grid-template-columns:auto minmax(0,1fr) auto;grid-template-rows:16px 26px;gap:0;align-items:center;text-align:left;padding:5px 12px}
#scan:has(.sc-cam) .sc-boss::before{content:'今日の王者';grid-column:2;grid-row:1;font-size:11px;line-height:16px}#scan:has(.sc-cam) .sc-boss>b{grid-column:2;grid-row:2;font-size:20px!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#scan:has(.sc-cam) .sc-boss .pwt{grid-column:3;grid-row:1/3;margin-left:10px;font-size:11px;text-align:right}#scan:has(.sc-cam) .sc-boss .pwt b{display:block;line-height:1.2}#scan:has(.sc-cam) .sc-boss>small{display:none}
#scan:has(.sc-cam) .sc-boss .ph{grid-column:1;grid-row:1/3;width:42px;height:42px;margin:0 10px 0 0;border-width:2px;border-radius:6px;box-sizing:border-box}#scan:has(.sc-cam) .sc-boss .ph i{font-size:22px}}
</style>
</head>""")

# ---- 246. 撮影のときの拡大・縮小（2026-12-31。作者「撮影時に拡大、縮小できないかな？」）
#   ・映像を2本の指でつまむ。見えている範囲が、そのまま写真と文字の読み取りに使われる
#   ・カメラの拡大（zoom）が使える端末は、指を離したらカメラに任せる（細かい字がつぶれない）。使えない端末は、映像を切り抜いて拡大する
#   ・元より広く写せるのは、カメラの zoom の下限が1倍より小さい端末だけ
rep("const scWait=ms=>", r"""// 拡大・縮小。z：見た目の倍率、n：カメラに任せた倍率、d：残りを画面で拡大する倍率（写真と文字の読み取りも、この倍率で切り抜く）、c：変わった回数
let SCZ={z:1,n:1,d:1,c:0,lo:1,hi:3};
function scZoomOn(tr){ let k=null, b=1; try{ k=(tr.getCapabilities?tr.getCapabilities():{}).zoom; b=tr.getSettings().zoom||1; }catch(_){} if(!k||!(k.max>k.min)) k=null; SCZ={z:1,n:1,d:1,c:0,lo:k?Math.min(1,k.min/b):1,hi:k?Math.max(3,Math.min(5,k.max/b)):3,k,b,tr,busy:false}; }
function scZoomTo(z,end){ const Z=SCZ; Z.z=Math.max(Z.lo,Math.min(Z.hi,z)); if(Math.abs(Z.z-1)<.04) Z.z=1; scZoomDraw(); if(Z.k&&(end||Z.z<Z.n)) scZoomCam(Z); }
async function scZoomCam(Z){ if(Z.busy) return; Z.busy=true; try{ for(let n;Z===SCZ&&Z.k&&(n=Math.max(Z.k.min,Math.min(Z.k.max,Z.z*Z.b)))!==Z.n*Z.b;){ await Z.tr.applyConstraints({advanced:[{zoom:n}]}); Z.n=n/Z.b; if(Z===SCZ) scZoomDraw(); } }catch(_){ Z.k=null; Z.lo=Math.min(1,Z.n); if(Z===SCZ) scZoomTo(Math.max(Z.z,Z.n)); } Z.busy=false; }
function scZoomDraw(){ const Z=SCZ, v=$('#scan .sc-cam video'); if(!v||v.paused) return; const d=Math.max(1,Z.z/Z.n), e=$('#scan .sc-zm'); Z.d=d; Z.c++; v.style.transform=d>1?`scale(${d})`:''; e.textContent=Z.z===1?'':Z.z.toFixed(1)+'×';
  $('#scan .sc-cam svg').innerHTML=''; if(TXW){ TXW=null; if($('#sctx .sc-w')) $('#sctx').textContent=SC_OB; } }
function scPinch(cam,v){ let l=0, z=1; const len=t=>Math.hypot(t[0].clientX-t[1].clientX,t[0].clientY-t[1].clientY)||1, o={passive:false};
  cam.addEventListener('touchstart',e=>{ if(e.touches.length===2){ if(e.cancelable) e.preventDefault(); l=v.paused?0:len(e.touches); z=SCZ.z; } },o);
  cam.addEventListener('touchmove',e=>{ if(e.touches.length<2) return; if(e.cancelable) e.preventDefault(); if(l&&!v.paused) scZoomTo(z*len(e.touches)/l); },o);
  for(const t of ['touchend','touchcancel']) cam.addEventListener(t,e=>{ if(l&&e.touches.length<2){ l=0; scZoomTo(SCZ.z,true); } });
  cam.addEventListener('gesturestart',e=>e.preventDefault()); }
const scWait=ms=>""")
rep("const scSq=(src,w,h)=>{ const z=Math.min(w,h),", "const scSq=(src,w,h,d=1)=>{ const z=Math.min(w,h)/d,")
rep("vh=v.videoHeight,top=.25){ const z=Math.min(vw,vh),", "vh=v.videoHeight,top=.25,d=1){ const z=Math.min(vw,vh)/d,")
rep("const z=Math.min(vw,vh), W=Math.min(1280,z&~1), H=W>>1;", "const z=Math.min(vw,vh)/SCZ.d, W=Math.min(1280,Math.max(SCZ.d>1?512:0,z&~1)), H=W>>1, zc=SCZ.c;")
rep("if(!r||v.paused){ await scWait(150); continue; }", "if(!r||v.paused){ await scWait(150); continue; } if(zc!==SCZ.c) continue;")
rep("if(v.paused) continue; if(!t||t.title===null)", "if(v.paused||zc!==SCZ.c) continue; if(!t||t.title===null)")
rep('aria-hidden="true"></svg><div class="sc-txt" id="sctx"', 'aria-hidden="true"></svg><span class="sc-zm" aria-hidden="true"></span><div class="sc-txt" id="sctx"')
rep("SCS=st; }\n    v.srcObject=SCS;", "SCS=st; scZoomOn(st.getVideoTracks()[0]); }\n    v.srcObject=SCS;")
rep("b.disabled=false; ocLoop(v,my,", "b.disabled=false; scPinch(cam,v); scZoomDraw(); ocLoop(v,my,")
rep("sq=scSq(v,v.videoWidth,v.videoHeight); let c=W?ocPic(v,W):sq;", "sq=scSq(v,v.videoWidth,v.videoHeight,SCZ.d); let c=W?ocPic(v,W,v.videoWidth,v.videoHeight,.25,SCZ.d):sq;")
rep("innerHTML=''; } v.play().catch(()=>{}); b.disabled=false;", "innerHTML=''; } v.play().catch(()=>{}); if(SCZ.d!==Math.max(1,SCZ.z/SCZ.n)) scZoomDraw(); b.disabled=false;")
rep("\n</style>\n</head>", r"""
.sc-cam{touch-action:pan-y}.sc-zm{position:absolute;right:8px;top:8px;z-index:3;padding:4px 10px;border-radius:99px;background:rgba(0,0,0,.6);color:#fff;font-size:14px;font-weight:700;line-height:1.4;pointer-events:none}.sc-zm:empty{display:none}
</style>
</head>""")

# ---- 247. 必殺技が決まり手になり、もとの一文が大きく出る（2026-12-31 試作。preview だけ。作者「2番もよろしく」「どの辺りがWikipediaなの？」）
#   ・必殺技は、とどめを刺せるときに出す。少ない記事にしか出てこない言葉ほど強く、早く決まる。だから、画面に出る一文と記事の数が、そのまま勝った理由になる（測った数字は docs/balance.md）
#   ・一文は、結果の札に「決め手」として出し、相手の言葉と並べる。はじめは出る瞬間に試合を止めて大きく見せたが、作者「読まずに流してしまったかな」で外した（2027-01-01）。必殺技は、技の名前と短い演出だけで、試合を止めない
#   ・一文は tools/quote_build.py が選び、stat_build.mjs が記事データの sk・sq に入れる
rep("const skX=v=>1.6+0.2*v;", "const skX=v=>0.8+0.4*v;")
rep("const PICK={}, SB=[], SK=[];", "const PICK={}, SB=[], SK=[], SQ=[];   // SQ：必殺技のもとになった本文の一文 {t 一文, k 言葉}\n")
rep("SK[i]=rec.sk||null;", "SK[i]=rec.sk||null; SQ[i]=rec.sq||null;")
rep("top[9]=SK[i]?SK[i][1]:2.5;", "top[9]=SK[i]?SK[i][1]:2; if(SQ[i]&&SK[i][2]&&top[1]===SK[i][0]){ top[2]=SQ[i].k; top[3]=String(top[3]||'記事の本文').split('：')[0]+'：'+SQ[i].k; }")
rep("const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0]));", """const sk=L.find(m=>m[9]!==undefined), ot=L.filter(m=>m!==sk);   // 必殺技は、とどめを刺せるときか、ほかの技を出し尽くしたときに出す
    if(sk) return [!ot.length||est(x,y,sk)*(1-(y.guard||0))>=y.hp?sk:ot[0],''];
    const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0]));""")
rep("line='必殺！ '+line; }", "line='必殺！ '+(SQ[x.i]&&SK[x.i][2]&&mv[1]===SK[x.i][0]?'{A}の【{N}】！ 「'+SQ[x.i].t+'」':line); }")
rep("(big?'<small>必殺</small>':'')", "(l.mv[9]!==undefined?'<small>必殺</small>':'')")
# 戦闘力の重みを測り直す（高いほうが勝つ割合 61→65%）。散らばりは前と同じ
_m=_re.search(r"const SC_W=\[[^\]]*\];", s); rep(_m.group(0), "const SC_W=[0.015,0.08601,0.04553,0.03355,-0.00633,-0.14433,0.02927,-0.12168,0.00397,0.01111,-0.04309,0.00717,0.00219,0.05078,0.38754];")
rep("SK[i]?SK[i][1]:2.5], s=", "SK[i]?SK[i][1]:2], s="); rep("Math.round(10**(s-12.75))", "Math.round(10**(s-1.22))")
# 必殺技の一文の札と、決め手
rep("function startBattle(pair){", r"""const kmLast=r=>{ if(r.w===null) return null; const L=r.log.filter(l=>l.side>=0&&l.d>0), x=L[L.length-1]; return x&&x.mv&&x.mv[9]!==undefined&&x.hp&&x.hp[1-x.side]<=0?x:null; };
const kmTx=i=>{ const q=SQ[i], a=q.t.indexOf(q.k); return a<0?esc(q.t):esc(q.t.slice(0,a))+'<mark>'+esc(q.k)+'</mark>'+esc(q.t.slice(a+q.k.length)); };
const kmN=i=>SK[i][2]===1?'この記事だけ':fmt(SK[i][2])+'記事';
// 結果に残す決め手。相手の言葉のほうが多くの記事に出てくるときは、並べて見せる
function kmBox(ai,bi,r){ const x=kmLast(r); if(!x) return ''; const w=x.side===0?ai:bi, l=w===ai?bi:ai; if(!SQ[w]) return '';
  const cp=SK[w][2]&&SQ[l]&&SK[l][2]>SK[w][2]?[w,l]:SK[w][2]?[w]:[];
  return `<div class="kmb"><small>決め手</small><q>${kmTx(w)}</q><cite>Wikipedia「<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[w][1])}" target="_blank" rel="noopener">${esc(F[w][1])}</a>」（CC BY-SA 4.0）</cite>${cp.length?`<dl><dt>この言葉が出てくる記事</dt>${cp.map(i=>`<dd${i===w?' class="w"':''}><span>${esc(SQ[i].k)}</span><b>${kmN(i)}</b></dd>`).join('')}</dl>`:''}</div>`; }
function startBattle(pair){""")
rep("if(k===finIdx&&!held&&!reduce&&timer){", "if(k===finIdx&&!held&&!reduce&&timer&&!(r.log[k].mv&&r.log[k].mv[9]!==undefined)){")   # 必殺技は、決まり手でも間を置かずに出す
rep("""${an.type==='kurabe'||recMis?'':lines.length?""", """${recMis||spMis?'':kmBox(ai,bi,r)}${an.type==='kurabe'||recMis||kmLast(r)&&SQ[w]?'':lines.length?""")
_a="const late=(d.result==='late'||d.gone)&&d.now?"; rep(_a, "const km=kmBox(current.ai,current.bi,r); "+_a)
rep("""<h3>${esc(L.name)}が、<wbr>今日の王者！</h3>""", """<h3>${esc(L.name)}が、<wbr>今日の王者！</h3>${km}""")
rep("""に追加`:''}</small><button""", """に追加`:''}</small>${km}<button""")
rep("</style>", """.kmb q{display:block;quotes:none;text-align:left;line-height:1.7;overflow-wrap:anywhere}
.kmb q{font-size:16px}
.kmb q mark{font-size:inherit!important;margin:0;padding:0 2px;background:var(--hl);color:#111;border:0;box-shadow:none;-webkit-text-stroke:0;text-shadow:none;font-family:inherit;transform:none;display:inline}
.kmb cite{display:block;margin-top:10px;font-style:normal;font-size:12px;color:var(--muted);text-align:right}
.kmb cite a{color:inherit}
.kmb{text-align:left;border:1px solid var(--line);border-radius:4px;padding:12px;margin:10px 0}
.kmb small{display:block;font-size:13px;color:var(--muted);margin-bottom:4px}
.kmb dl{margin:10px 0 0;padding-top:8px;border-top:1px solid var(--line)}
.kmb dt{font-size:13px;color:var(--muted)}
.kmb dd{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:4px 0 0;font-size:15px}
.kmb dd span{overflow-wrap:anywhere}
.kmb dd b{flex:none;font-weight:400}
.kmb dd.w b{font-weight:700;font-size:19px}
</style>""")

# ---- 250. 必殺技が自動で派手に決まる（2027-01-01。preview だけ）
#   ・2026-12-31 に「必殺！」のボタン（打つ瞬間を遊び手が選ぶ）を試作したが、作者「なくても困らない」で外した（2027-01-01）
#   ・王座戦（st を渡す試合）は、いつも殴り合いで見せる。必殺技は、とどめを刺せるとき・追い込まれたとき（体力が SKLOW 以下）・ほかの技を出し尽くしたときに、どちらの側も自動で出す
#   ・st＝{i 挑戦した側の番号, n 必殺技の出し方}。n＝5 は自動（いまの王座戦）。1〜4 はボタンがあったころの記録で、挑戦した側がその回の行動で打つ（再生のために計算を残す。威力は SKC）
#   ・st がない試合（自由対戦・さらに前の記録の再生）は今までと同じ
rep("const skX=v=>0.8+0.4*v;", "const skX=v=>0.8+0.4*v, SKC=[.6,.8,1,1.2], SKLOW=.35;   // SKC：ボタンがあったころの記録で、何回目の行動で打ったかによる威力の倍率。SKLOW：追い込まれて必殺技を出す体力の割合\n")
rep("const left=x=>x.moves.filter(m=>!x.used[m[1]]);", "const ST=opt.st, isS=m=>m[9]!==undefined, AU=!!ST&&ST.n>SKC.length, hand=x=>!!ST&&!AU&&x.i===ST.i, sN=ST?Math.max(1,Math.min(SKC.length,ST.n||SKC.length)):0;\n  const skOf=x=>x.moves.find(m=>isS(m)&&!x.used[m[1]]), left=x=>x.moves.filter(m=>!x.used[m[1]]&&!(hand(x)&&isS(m)));   // hand：ボタンで打っていた側は、必殺技を自分では選ばない")
rep("const yn=plain(y,x,y.n+1)[0]; if(guard", "const yn=hand(y)&&y.n+1===SKC.length&&skOf(y)||plain(y,x,y.n+1)[0]; if(guard")   # 相手が構えるのは、見えている技に対してだけ。打つ瞬間は読まれない
rep("const act=(x,y,tick)=>{ x.n++; const [mv,tag]=choose(x,y);", """/* くらべ合いで負ける技は、威力が控えめになる（勝ち抜き戦が使う） */
  const clashW=(x,y,m)=>{ const c=CLASH[m[1]], a=QT[x.i], b=QT[y.i]; return c&&a&&b&&a[c[0]]>0&&b[c[0]]>a[c[0]]&&jn(b[c[0]]-a[c[0]])!=='0'?.6:1; };
  const act=(x,y,tick)=>{ x.n++; let [mv,tag]=hand(x)&&x.n===sN&&skOf(x)?[skOf(x),'']:choose(x,y);""")
rep("d=Math.round(b0*skX(mv[9]));", "d=Math.round(b0*skX(mv[9])*(hand(x)?SKC[x.n-1]:1));")
rep("if(sk) return [!ot.length||est(x,y,sk)*(1-(y.guard||0))>=y.hp?sk:ot[0],''];", "if(sk) return [!ot.length||est(x,y,sk)*(1-(y.guard||0))>=y.hp||AU&&x.hp<=x.maxhp*SKLOW?sk:ot[0],''];")
rep("max:[A.maxhp,B.maxhp],riv,used,summoned};", "max:[A.maxhp,B.maxhp],riv,used,summoned,...(ST?{st:ST}:{})};")
rep("function analyze(ai,bi,lite){ if(lt(ai,bi)) return analyze0(ai,bi,lite);\n  const an=analyze0(bi,ai,lite),", "function analyze(ai,bi,lite,st){ if(lt(ai,bi)) return analyze0(ai,bi,lite,st);\n  const an=analyze0(bi,ai,lite,st),")
rep("function analyze0(ai,bi,lite){", "function analyze0(ai,bi,lite,st){")
rep("const r=koLast(simC(ai,bi)); const base=", "const so=st?{st}:{}, r=koLast(simC(ai,bi,so)); const base=")
rep("simC(ai,bi,{disable:{[i]:m}})", "simC(ai,bi,{disable:{[i]:m},...so})")
rep("const c=simC(ai,bi,{noRiv:true}); if(c.w!==r.w", "const c=simC(ai,bi,{noRiv:true,...so}); if(c.w!==r.w")
# 王座戦は、いつも殴り合いで見せる（比べ合い・瞬殺・泥仕合に変えると、必殺技を出す場面がなくなる）。解説も挟まない
rep("function matchType(ai,bi,an){ const r=an.r;", "function matchType(ai,bi,an){ const r=an.r; if(r.st) return 'normal';")
rep("log:[...midKai(r.log,K0,ai,bi),kai(", "log:[...(r.st?r.log:midKai(r.log,K0,ai,bi)),kai(")

# 勝ちすぎる記事の重り（2027-01-02）：王者の候補を相手に9割を超えて勝つ記事だけ、攻撃を少し下げる。表は tools/omori.txt（tools/omori.mjs が測って作る）、配布データの om に入れる
#   効くのは、出し方の印が6からの試合だけ。前の記録（空・1〜5）の再生は変わらない
rep("SQ=[];   // SQ：", "SQ=[], OM=[];   // OM：勝ちすぎる記事の重り（攻撃から引く数）。SQ：")
rep("SQ[i]=rec.sq||null;", "SQ[i]=rec.sq||null; OM[i]=rec.om||0;")
rep("atk:s[1],df:s[2]", "atk:s[1]-(opt.st&&opt.st.n>=6&&OM[i]||0),df:s[2]")

# --- 画面 ---
rep("const an=analyze(ai,bi); current={ai,bi,an,mode:MODE,", "const S0=MODE&&MODE.res&&MODE.res.strike?{i:ai,n:MODE.res.strike}:null, an=analyze(ai,bi,false,S0); current={ai,bi,an,mode:MODE,")
#   ・必殺技は、画面いっぱいの見せ場にする（.hsk、約2.7秒）：①溜め（だれが出すか） ②技の名前を1文字ずつたたきつける ③相手に当たり、体力が減る。1秒の帯では、作者「早すぎて分かりづらい。ド派手に」（2027-01-02）
#   ・見せ場のあいだ、実況は先へ進まない。読ませる文は置かない。押せばすぐ次へ進む
rep("if(mv){ sb.querySelectorAll('.cutin')", """const isk=!!(l.mv&&l.mv[9]!==undefined); if(isk){ sb.querySelectorAll('.cutin').forEach(e=>e.remove()); { const p=r.log.slice(0,idx).reverse().find(x=>x.hp), j=l.side===0?1:0; skShow({nm:mv,side:atk,fact:String(l.mv[2]||'').trim(),by:l.side===0?ai:bi,to:l.side===0?bi:ai,d:l.d,a:(p?p.hp:r.h0||r.max)[j]/r.max[j]*100,z:l.hp[j]/r.max[j]*100,still:reduce}); } }
    if(mv&&!isk){ sb.querySelectorAll('.cutin')""")
rep("(l.mv[9]!==undefined?'<small>必殺</small>':'')+", "")
rep("if(big&&!reduce){ ring.classList.remove('flash');", "if((big||isk)&&!reduce){ ring.classList.remove('flash');")
rep("function startBattle(pair){", r"""/* 必殺技の見せ場。by が to に技 nm を出す。a→z：相手の体力の割合。still：動きを減らす設定なら、動かさずに1枚で出す */
const skGone=()=>document.querySelectorAll('.hsk').forEach(e=>e.remove());
function skShow(o){ skGone(); const N=o.nm.length<7?[o.nm]:fellNm(o.nm), top=Math.max(...N.map(x=>x.length)), dl=Math.min(70,480/o.nm.length), e=document.createElement('div'); let j=0;
  const big=(i,px)=>{ const M=fellNm(F_name(i)), w=Math.max(...M.map(x=>x.length)); return `<b style="font-size:min(${Math.floor(84/w)}vw,${px}px)">${M.map(esc).join('<br>')}</b>`; };
  e.className='hsk '+o.side+(o.still?' still':'')+(o.z<=0?' ko':''); e.setAttribute('aria-hidden','true');
  e.innerHTML=`<div class="h1">${mnImg(o.by)}${big(o.by,80)}</div><div class="h2"><i></i><div class="hb"><small>必殺！</small><b style="font-size:min(${Math.floor(90/top)}vw,120px)">${N.map(x=>[...x].map(c=>`<span style="animation-delay:${Math.round(700+dl*j++)}ms">${esc(c)}</span>`).join('')).join('<br>')}</b>${o.fact&&o.fact!==o.nm&&o.fact.length<=24?`<em>${esc(o.fact)}</em>`:''}</div></div><div class="h3"><i></i><div>${big(o.to,56)}<u><s style="width:${o.a}%;--z:${o.a>0?o.z/o.a:0}"></s></u>${o.d>0?`<strong style="font-size:min(${Math.floor(112/(o.d.toLocaleString('ja-JP').length+1))}vw,150px)">−${o.d.toLocaleString('ja-JP')}</strong>`:''}</div></div>`;
  document.body.append(e); e.onclick=ev=>{ ev.stopPropagation(); e.remove(); }; const at=(t,f)=>setTimeout(()=>{ if(e.isConnected) f(); },t), bz=v=>{ try{ navigator.vibrate&&navigator.vibrate(v); }catch(_){} };
  if(o.still){ at(2200,()=>e.remove()); return; }
  scTone([[0,70,.6,'sawtooth'],[.12,98,.5,'sawtooth'],[.24,139,.4,'sawtooth'],[.36,196,.3,'sawtooth'],[.46,277,.2,'sawtooth']],.05); bz([40,60,40,40,40,20,40]);
  at(700,()=>{ scTone([[0,82,.5,'sawtooth'],[.03,880,.1],[.1,1175,.1],[.17,1568,.5]],.08); bz([0,180]); });
  at(1850,()=>{ scTone([[0,110,.12,'square'],[.04,65,.6,'sawtooth'],[.1,49,.7,'sawtooth'],...(o.z<=0?[[.3,392,.1],[.4,523,.1],[.5,784,.3]]:[])],.11); bz([0,260,40,90]); });
  at(2750,()=>e.remove()); }
function startBattle(pair){""")
_i=s.rindex("\n</style>\n</head>"); s=s[:_i]+r"""
.hsk{position:fixed;inset:0;z-index:62;overflow:hidden;cursor:pointer;touch-action:none;color:#fff;background:#07070c;--k:#1746c8;--l:#4fa3ff;--t:#ffe14d;animation:fellOut .2s 2.55s ease-in both}.hsk.B{--k:#d3131d;--l:#ff7a3c}
.hsk>div{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}.hsk b{display:block;font-family:var(--f-display);font-weight:400;line-height:1.12;white-space:nowrap;-webkit-text-stroke:8px #111;paint-order:stroke fill;text-shadow:0 6px 0 #111}
.h1{gap:18px;background:radial-gradient(circle,var(--k) 0,#07070c 62%);animation:hsOff .01s .7s both}.h1::before,.h2 i,.h3 i{content:'';position:absolute;left:50%;top:50%;width:170vmax;height:170vmax;margin:-85vmax 0 0 -85vmax}
.h1::before{background:repeating-conic-gradient(from 0deg,var(--l) 0 1deg,transparent 1deg 9deg,#fff 9deg 9.5deg,transparent 9.5deg 14deg);-webkit-mask:radial-gradient(circle,transparent 12%,#000 34%);mask:radial-gradient(circle,transparent 12%,#000 34%);animation:hsIn .7s ease-in both}
.h1 .mnp{position:relative;width:min(44vw,200px);height:auto;aspect-ratio:1;object-fit:cover;margin:0;border:5px solid #fff;border-radius:14px;box-shadow:0 0 0 4px #111,0 0 60px 14px var(--l);animation:hsUp .7s ease-in both}.h1 b{position:relative;filter:drop-shadow(0 0 18px var(--l));animation:hsUp .7s ease-in both,hsQ .08s linear infinite}
.h2{background:var(--k);animation:hsOn .01s .7s both,hsOff .01s 1.85s forwards}.h2 i{background:repeating-conic-gradient(from 0deg,var(--t) 0 4deg,transparent 4deg 12deg,rgba(0,0,0,.5) 12deg 14deg,transparent 14deg 18deg);animation:inSpin 7s linear infinite}
.hb{position:relative;width:124%;padding:22px 12% 28px;box-sizing:border-box;background:#0b0b10;border:solid var(--t);border-width:8px 0;transform:rotate(-7deg);animation:hsB .22s .7s cubic-bezier(.1,.9,.3,1) both,hsSh .5s .78s linear}
.hb small{display:block;font-family:var(--f-display);font-size:34px;line-height:1.3;letter-spacing:.2em;text-indent:.2em;color:#fff}.hsk .hb b{color:var(--t);-webkit-text-stroke:8px #d3131d;text-shadow:0 6px 0 #5c0509}.hsk.A .hb b{-webkit-text-stroke-color:#1746c8;text-shadow:0 6px 0 #07194d}.hb b span{display:inline-block;animation:hsC .2s cubic-bezier(.2,1.4,.4,1) both}
.hb em{display:block;margin-top:8px;font-style:normal;font-weight:700;font-size:min(4.2vw,17px);line-height:1.4;color:#fff;animation:fellIn .2s 1.2s both}
.h3{background:#111;animation:hsOn .01s 1.85s both}.h3 i{background:repeating-conic-gradient(from 3deg,#fff 0 3deg,var(--t) 3deg 7deg,#ff8a00 7deg 11deg,#fff 11deg 13deg);animation:hsBm .5s 1.85s cubic-bezier(.1,.8,.3,1) both}.h3>div{position:relative;width:100%;animation:hsSh .6s 1.85s linear both}
.h3 u{display:block;width:78%;height:24px;margin:20px auto 0;box-sizing:border-box;border:4px solid #111;border-radius:14px;background:#fff;overflow:hidden;box-shadow:0 0 0 4px #fff}.h3 s{display:block;height:100%;background:#d3131d;transform-origin:0 50%;animation:hsHp .45s 2s cubic-bezier(.5,0,.3,1) both}.hsk.B .h3 s{background:#1746c8}
.h3 strong{display:block;font-family:var(--f-display);font-weight:400;line-height:1.1;color:#ffe14d;-webkit-text-stroke:14px #d3131d;paint-order:stroke fill;text-shadow:0 8px 0 #111;animation:hsC .24s 1.88s cubic-bezier(.2,1.4,.4,1) both}.hsk.ko .h3 b{animation:hsKo .5s 2.15s ease-in both}
.hsk::after{content:'';position:absolute;inset:0;pointer-events:none;background:#fff;opacity:0;animation:inFlash .3s .68s ease-out,inFlash .35s 1.83s ease-out}
@keyframes hsOn{from{visibility:hidden}to{visibility:visible}}@keyframes hsOff{from{visibility:visible}to{visibility:hidden}}@keyframes hsIn{from{transform:scale(2.6);opacity:0}30%{opacity:1}to{transform:scale(.5) rotate(20deg)}}@keyframes hsUp{from{transform:scale(.55);opacity:0}20%{opacity:1}to{transform:scale(1.12)}}@keyframes hsQ{0%,100%{translate:-2px 1px}50%{translate:2px -1px}}
@keyframes hsB{from{transform:rotate(-7deg) scaleY(0)}to{transform:rotate(-7deg)}}@keyframes hsC{from{transform:scale(4);opacity:0}to{transform:none;opacity:1}}@keyframes hsSh{0%,100%{translate:0 0}12%{translate:-14px 9px}26%{translate:12px -9px}42%{translate:-9px -6px}60%{translate:7px 5px}80%{translate:-3px 2px}}@keyframes hsBm{from{transform:scale(0)}to{transform:scale(1) rotate(8deg)}}@keyframes hsHp{to{transform:scaleX(var(--z))}}@keyframes hsKo{to{transform:rotate(12deg) translateY(10px);opacity:.35}}
.hsk.still,.hsk.still *,.hsk.still *::before,.hsk.still::after{animation:none!important}.hsk.still .h1{display:none}.hsk.still>div{visibility:visible;overflow:hidden}.hsk.still .h2{bottom:48%}.hsk.still .h3{top:52%}.hsk.still .h3 strong{font-size:64px!important}.hsk.still .h3 s{transform:scaleX(var(--z))}.hsk.still i{opacity:.35}
"""+s[_i+1:]
rep("const step=()=>{ if(k===finIdx", "const step=()=>{ if(document.querySelector('.hsk')) return; if(k===finIdx")
rep("$('#skip').onclick=()=>{ {", "$('#skip').onclick=()=>{ skGone(); {")
rep("try{ introGone(); fellGone(); }catch(_){}", "try{ introGone(); fellGone(); skGone(); }catch(_){}")
rep("document.querySelectorAll('.intro').forEach(o=>o.remove());", "document.querySelectorAll('.intro').forEach(o=>o.remove()); skGone();")
# ---- 250 ここまで

# ---- 250. 見分けが外れても冷めないようにする（2026-12-31。作者「全部直せるところ直そうよ」。「判定が外れると、一気に冷める」への手当て）
#   ・名前が出る画面に「ちがう」。押すと、包みの文字を読むところから見直して、ほかの候補を並べる。選べるのは、写真から出た候補だけ（名前は打ち込めない）
#   ・挑戦を送るのは、名前が決まったあと。外れた名前では、図鑑にも王座の記録にも残らない
#   ・同じモノを撮り直したら、前と同じ名前にする。見た目の特徴（端末の目が出す192個の数）を端末に置いて比べる。商品38個を2枚ずつ撮った写真では、違うモノどうしは最大0.81、同じモノは4分の1が0.86以上
#     EM_SAME 以上なら、画像AIに聞かずに前の名前。EM_NEAR 以上なら、「ちがう」で選び直した名前が候補にあるときだけ、そちらにする
rep("const EY_V=2;", "const EY_V=3;")
rep("function scStop(){ SCT++;", "function scStop(){ SCT++; const g=$('#scdlg'); if(g&&g.open) g.close();")   # アプリを切り替えてカメラが閉じたら、選び直しの紙も閉じる
rep("async function scName(c){ const e=await eyLook(c).catch(()=>null),", r"""const EM_KEY='hk-look', EM_SAME=.86, EM_NEAR=.7, EM_MAX=200;   // {記事名:[特徴,「ちがう」で選んだ,時刻]}
const emGet=()=>{ try{ const o=JSON.parse(localStorage.getItem(EM_KEY)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const emPut=o=>{ const k=Object.keys(o); if(k.length>EM_MAX) k.sort((a,b)=>(o[a][2]||0)-(o[b][2]||0)).slice(0,k.length-EM_MAX).forEach(t=>delete o[t]); try{ localStorage.setItem(EM_KEY,JSON.stringify(o)); }catch(_){} };
const emSave=(t,v,ch)=>{ if(!v) return; const o=emGet(); o[t]=[btoa(String.fromCharCode(...new Uint8Array(v.buffer,v.byteOffset,v.length))),ch||o[t]&&o[t][1]?1:0,Date.now()]; emPut(o); };
const emDrop=t=>{ const o=emGet(); if(o[t]){ delete o[t]; emPut(o); } };
// 見た目の近い順に、前に撮ったモノを返す。図鑑に「撮った証し」が残っているモノだけ
function emNear(v){ if(!v) return []; const W=wdGet(), L=[]; for(const [t,x] of Object.entries(emGet())){ if(!W[t]||!W[t][3]||!Array.isArray(x)) continue; try{ const b=Int8Array.from(atob(x[0]),c=>c.charCodeAt(0)); let d=0,p=0,q=0; for(let i=0;i<v.length;i++){ d+=v[i]*b[i]; p+=v[i]*v[i]; q+=b[i]*b[i]; } L.push([d/Math.sqrt(p*q)||0,t,x[1]]); }catch(_){} } return L.filter(x=>x[0]>=EM_NEAR).sort((a,b)=>b[0]-a[0]); }
async function scName(c,ask=scName0){ const e=await eyLook(c).catch(()=>null), N=emNear(e&&e.v), W=wdGet(); if(N[0]&&N[0][0]>=EM_SAME){ const t=N[0][1]; return {w:W[t][0],title:t,k:t,proof:W[t][3],shelf:W[t][6]||'',alt:[],v:e.v,mem:1}; }
  const r=await ask(c,e); if(r.say) return r; r.v=e&&e.v; const L=[r,...r.alt], n=N.find(x=>x[2]&&L.some(h=>h.title===x[1])); if(!n||n[1]===r.title) return r; const h=L.find(h=>h.title===n[1]); return {...r,...h,k:h.title,alt:L.filter(x=>x!==h)}; }
// 商品の袋を紙と見まちがえたときや、記事が見つからないときは、断る前にもう1回だけ見直す
async function scAsk2(c){ const r=await scAskAI(c); if(!r.re) return r; const m=await scAskAI(c,0,null,true); return m.say?r:m; }
async function scName0(c,e){ const""")
rep("if(!ocWeak(w)) return scWord(w); const r=await scAskAI(sq);", "if(!ocWeak(w)) return scWord(w); const r=await scName(sq,scAsk2);")
rep("return {say:SC_NO[d.kind]||SC_NO.none};", "return {say:SC_NO[d.kind]||SC_NO.none,re:d.kind==='paper'};")
rep("」の記事が見つかりません\\nほかのものを写してください`};", "」の記事が見つかりません\\nほかのものを写してください`,re:1};")
rep("if(!r.say) return r; } const r=await scAskAI(c); if(nm", "if(!r.say) return r; } const r=await scAsk2(c); if(nm")
rep("async function scAskAI(c,n,eye){", "async function scAskAI(c,n,eye,more){")
rep("body:JSON.stringify(eye?{eye,client:clientId()}:{img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId()})", "body:JSON.stringify(eye?{eye,client:clientId()}:{img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId(),...(more?{more:1}:{})})")
rep("if(!n&&ac.signal.aborted) return scAskAI(c,1,eye);", "if(!n&&ac.signal.aborted) return scAskAI(c,1,eye,more);")
rep("const h=(Array.isArray(d.hits)?d.hits:[])[0];\n  return h?{...h,k:h.title,", "const H=Array.isArray(d.hits)?d.hits:[], h=H[0];\n  return h?{...h,k:h.title,alt:H.slice(1),")
# 名前が決まるまで、図鑑に入れない・挑戦を送らない
rep("""if(F._ph){ scIdle(x,w.pic); return true; } if(tx) tx.innerHTML=scEr(x); scBuzz(); return false; }, nx=""", """if(F._ph){ scIdle(x,w.pic); return true; } if(tx) tx.innerHTML=scEr(x); scBuzz(); return false; }, fix=!w.bk&&!w.txt&&!w.fix, ng=async()=>{ const h=await scNg(w,t,my); if(my!==SCT) return true; if(h) return scPick({...h,k:h.title,pic:w.pic,v:w.v,fix:1},h.title,F,my); if(F._ph){ scIdle(); return true; } if(tx) tx.textContent=SC_OB; return false; }, nx=""")
rep("const name=F_name(i), p=scPw(i), isNew=!w.bk&&!!w.proof&&wdAdd(t,name,w.proof,p,w.shelf); if(w.proof&&!w.bk){ mnPut(t,w.pic); wdDraw(); }\n", """const name=F_name(i), p=scPw(i), own=wdGet()[t], isNew=!w.bk&&!!w.proof&&!(own&&own[3]), add=()=>{ if(!w.proof||w.bk) return; wdAdd(t,name,w.proof,p,w.shelf); mnPut(t,w.pic); if(!w.txt) emSave(t,w.v,w.fix); wdDraw(); };
  if(fix&&(t===DAY.champ.title||DAY.met.includes(t))){ if(await scSame(name,t===DAY.champ.title?'いまの王者です':'もう王者と戦いました',w.pic)) return ng(); if(my!==SCT) return true; add(); if(F._ph){ scIdle(); return true; } if(tx) tx.textContent=SC_OB; return false; }
  if(t===DAY.champ.title||DAY.met.includes(t)) add();
""")
rep("L={name,p,isNew,t,cam,nx:cam?'次を撮る':w.bk?'次を選ぶ':'次を撮る',go:''}, [d]=await Promise.all([dyAsk(t,w.proof||mnProof(t)),scCall(L,w.pic)]); if(my!==SCT) return true;",
    "L={name,p,isNew,t,cam,nx:cam?'次を撮る':w.bk?'次を選ぶ':'次を撮る',go:'',ng:fix}; let d; if(fix){ if(await scCall(L,w.pic)==='ng') return my!==SCT||ng(); if(my!==SCT) return true; add(); d=await dyAsk(t,w.proof); } else { add(); [d]=await Promise.all([dyAsk(t,w.proof||mnProof(t)),scCall(L,w.pic)]); } if(L.off) L.off(); if(my!==SCT) return true;")
# 呼び出しの画面の「ちがう」：押されるまでの時間を少し長くし、挑戦の返事が来るまで画面を残す
rep("""</i></div></div><div class="cfl"></div>`;""", """</i></div>${L.ng?'<button type="button" class="btn small cng">ちがう</button>':''}</div><div class="cfl"></div>`; if(L.ng) e.classList.add('ask');""")
rep("return new Promise(ok=>{ T.push(setTimeout(ok,2350),setTimeout(()=>e.remove(),2650)); e.onclick=()=>{", """if(L.ng){ e.removeAttribute('aria-hidden'); L.off=()=>{ e.classList.add('bye'); setTimeout(()=>e.remove(),260); }; return new Promise(ok=>{ const go=()=>{ e.querySelector('.cng').style.visibility='hidden'; e.onclick=null; ok(); }; T.push(setTimeout(go,3000)); const cut=()=>{ T.forEach(clearTimeout); document.querySelectorAll('.oshi-tape').forEach(x=>x.remove()); n.textContent=scNum(L.p); }; e.onclick=()=>{ cut(); go(); }; e.querySelector('.cng').onclick=v=>{ v.stopPropagation(); cut(); e.remove(); ok('ng'); }; }); }
  return new Promise(ok=>{ T.push(setTimeout(ok,2350),setTimeout(()=>e.remove(),2650)); e.onclick=()=>{""")
rep("/* エラーの札。x は「理由", r"""/* 名前の選び直し。下から出る1枚の紙。閉じる・戻るは「撮り直す」と同じ */
function scAsk(html,pic,set){ let dl=$('#scdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='scdlg'; dl.className='dexdlg'; document.body.append(dl); } dl.innerHTML=`<div class="ng"><div class="ngp"></div>${html}</div>`; if(pic){ const c=document.createElement('canvas'); c.width=pic.width; c.height=pic.height; c.getContext('2d').drawImage(pic,0,0); dl.querySelector('.ngp').append(c); }
  return new Promise(ok=>{ dl.onclose=()=>ok(null); set(dl,v=>{ dl.onclose=null; dl.close(); ok(v); }); if(!dl.open) dl.showModal(); }); }
const scSame=(name,why,pic)=>scAsk(`<b class="ngh" role="alert">「${esc(name)}」は、<br>${why}</b><button type="button" class="btn big" data-n="">次を撮る</button><div><button type="button" class="btn small" data-n="1">ちがう</button></div>`,pic,(dl,go)=>{ dl.setAttribute('aria-label','撮ったモノ'); dl.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>go(b.dataset.n)); });
async function scNg(w,t,my){ if(w.mem) emDrop(t); return scAsk('<b class="ngh" aria-live="polite">見直しています…</b><div class="ngl"></div><div><button type="button" class="btn small" id="ngx">撮り直す</button></div>',w.pic,async(dl,go)=>{ dl.setAttribute('aria-label','名前を選び直す'); dl.querySelector('#ngx').onclick=()=>go(null);
  const r=await scAskAI(w.pic,0,null,true), H=[], S=new Set([t]); if(my!==SCT||!dl.open||!dl.querySelector('.ngl')) return; for(const h of [...(r.say?[]:[r,...r.alt]),...(w.alt||[])]) if(!S.has(h.title)&&H.length<4){ S.add(h.title); H.push(h); }
  dl.querySelector('.ngh').textContent=H.length?'どれですか？':'ほかの名前が見つかりません'; const l=dl.querySelector('.ngl'); l.innerHTML=H.map((h,i)=>`<button type="button" class="btn" data-i="${i}">${esc(h.title.replace(/ \(.*$/,''))}</button>`).join(''); l.querySelectorAll('[data-i]').forEach(b=>b.onclick=()=>go(H[+b.dataset.i])); }); }
/* エラーの札。x は「理由""")
rep("\n</style>\n</head>", r"""
.call.ask{animation:none}.call.bye{animation:fellOut .25s ease-in both}.call .cng{margin-top:8px;background:#fff;color:#111;border-color:#111;animation:fellIn .2s .9s both}
.ng{display:flex;flex-direction:column;gap:12px}.ngp canvas{display:block;width:min(44vw,24vh,180px);aspect-ratio:1;margin:0 auto;border:3px solid var(--ink);border-radius:8px;box-sizing:border-box}.ngh{font-size:17px;line-height:1.5;text-align:center;overflow-wrap:anywhere}.ngl{display:flex;flex-direction:column;gap:8px}.ngl:empty{display:none}
</style>
</head>""")

# ---- 251. 王座の重み：王者は、守るたびに傷を負う（2026-12-31 試作。作者「全部直せるところ直そうよ」＝批評の4・5番）
#   ・強い言葉が座ると、その日はだれも勝てなかった。王者は防衛1回ごとに体力が減った状態で次の試合を始めるので、いろいろなものを撮って挑めば、いつかは崩せる。減るのは始まりの体力だけで、攻撃・守り・技は変えない
#   ・渡さなければ今までと同じ（自由対戦・昔の試合の記録・PLiCy 版は変わらない）。減り方は WEAR。始まりの体力は、試合を始めた時点の防衛の回数（df）で決まる
rep("function simulate(ai,bi,opt={}){ disamb(ai,bi);", "const WEAR=n=>Math.max(.1,1-.03*(+n||0));   // 防衛 n 回の王者の、始まりの体力（満タンを1とした割合）\nfunction simulate(ai,bi,opt={}){ disamb(ai,bi); const hp0=(i,m)=>opt.hp0&&opt.hp0[i]?Math.max(1,Math.round(m*opt.hp0[i])):m;")
rep("maxhp:s[0],hp:s[0],atk", "maxhp:s[0],hp:hp0(i,s[0]),atk")
rep("const summoned=[];\n  if(riv)", "const summoned=[], h0=[A.hp,B.hp];\n  if(riv)")
rep("max:[A.maxhp,B.maxhp],riv,", "max:[A.maxhp,B.maxhp],h0,riv,")
rep("max:[r.max[1],r.max[0]]};\n}", "max:[r.max[1],r.max[0]],h0:[r.h0[1],r.h0[0]]};\n}")
rep("function analyze(ai,bi,lite,st){ if(lt(ai,bi)) return analyze0(ai,bi,lite,st);\n  const an=analyze0(bi,ai,lite,st)", "function analyze(ai,bi,lite,st,hp0){ if(lt(ai,bi)) return analyze0(ai,bi,lite,st,hp0);\n  const an=analyze0(bi,ai,lite,st,hp0)")
rep("max:[r.max[1],r.max[0]]}}; }", "max:[r.max[1],r.max[0]],h0:[r.h0[1],r.h0[0]]}}; }")
rep("const pre=k>=0?L[k].hp:r.max;", "const pre=k>=0?L[k].hp:r.h0;")
rep("function analyze0(ai,bi,lite,st){", "function analyze0(ai,bi,lite,st,hp0){")
rep("const so=st?{st}:{},", "const so={...(st?{st}:{}),...(hp0?{hp0}:{})},")
rep("simC(ai,bi,{noMoves:true,noRiv:true})", "simC(ai,bi,{noMoves:true,noRiv:true,...(hp0?{hp0}:{})})")
repall("hp:hp||[r.max[0],r.max[1]]", "hp:hp||[r.h0[0],r.h0[1]]")
rep("return l?l.hp:[r.max[0],r.max[1]]; };", "return l?l.hp:[r.h0[0],r.h0[1]]; };")
rep("L=w===ai?B:A, hp=[r.max[0],r.max[1]];", "L=w===ai?B:A, hp=[r.h0[0],r.h0[1]];")
rep("d:r.max[w===ai?1:0],hp,", "d:r.h0[w===ai?1:0],hp,")
rep("const hp=[r.max[0],r.max[1]]; const need=Math.ceil(n/2)+1;\n    const step=[Math.ceil(r.max[0]/need),Math.ceil(r.max[1]/need)];", "const hp=[r.h0[0],r.h0[1]]; const need=Math.ceil(n/2)+1;\n    const step=[Math.ceil(r.h0[0]/need),Math.ceil(r.h0[1]/need)];")
# サーバーの判定にも渡す
rep(", an=analyze(ai,bi,false,S0); current=", ", H0=MODE&&MODE.res&&MODE.res.field&&MODE.res.df?{[bi]:WEAR(MODE.res.df)}:undefined, an=analyze(ai,bi,false,S0,H0); current=")
# 試合の画面：始まりの体力から見せる
rep("if(live&&s==='B') h.style.width=t.style.width=(live.h0/live.max*100)+'%'; }", "h.style.width=t.style.width=(r.h0[s==='A'?0:1]/r.max[s==='A'?0:1]*100)+'%'; }")

#   ・トップの王者には、残りの体力の帯と「何代目」を出す。挑んで負けても、傷が残ったことを結果の札で見せる
rep("<small>${[my?'あなたの王座':dyWho(c),c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small>`:", "${c.defenses?wearBar(c.defenses):''}<small>${[my?'あなたの王座':dyWho(c),c.no>1?c.no+'代目':'',c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small>`:")
rep("const scNum=n=>n.toLocaleString('ja-JP');\n", "const scNum=n=>n.toLocaleString('ja-JP');\n// 王者の残りの体力。cut：いま付けた傷（赤い所）も見せる\nconst wearBar=(n,cut)=>{ const a=WEAR(n)*100; return `<span class=\"wear\" role=\"img\" aria-label=\"王者の体力 ${Math.round(a)}%\"><i style=\"width:${a}%\"></i>${cut?`<u style=\"width:${WEAR(n-1)*100-a}%\"></u>`:''}</span>`; };\n")
rep(":`${foe}の体力　残り ${hp}%`)}", ":`${foe}に、傷が残った`)}${late?'':wearBar((d.df||0)+1,1)}")
rep(", hp=Math.max(1,Math.round(r.hp[1]/r.max[1]*100)), foe=", ", foe=")

#   ・図鑑のモノに、倒した王者と防衛の記録が残る。強さは変えない（同じモノを使い続けるほうが得、にはしない）
#   hk-wl = {記事名:{w:勝ち, l:負けと引き分け, d:王者として守った回数, b:[[倒した王者の名前, 日付, 試合の番号], …新しい順に20]}}（この端末だけ）
rep("/* 自分のモノのその後。", r"""const wlGet=()=>{ const o=lsJ('hk-wl'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }, wlOf=t=>{ const x=wlGet()[t]; return x&&Array.isArray(x.b)?x:null; }, wlKing=t=>{ const x=wlOf(t); return !!(x&&x.b.length); };
function wlAdd(t,f){ const o=wlGet(), x=o[t]&&Array.isArray(o[t].b)?o[t]:{w:0,l:0,d:0,b:[]}; f(x); o[t]=x; lsJ('hk-wl',o); }
const wlFight=(t,d)=>wlAdd(t,x=>{ if(d.result==='win'){ x.w++; x.b=[[d.champ.display,DAY.k.slice(1),d.id],...x.b].slice(0,20); } else if(d.result!=='late') x.l++; });
function wlCard(t){ const x=wlOf(t); if(!x||!x.b.length) return ''; return `<div class="wl"><b>倒した王者</b>${x.b.slice(0,5).map(([n,k,id])=>`<p><a class="rp" href="?c=${esc(id)}" data-c="${esc(id)}">${esc(n)}</a><small>${mdJ(k)}</small></p>`).join('')}${x.w>5?`<p><small>ほか${x.w-5}組</small></p>`:''}</div>`; }
const wlLine=t=>{ const x=wlOf(t); return x&&x.w+x.l?`<small>${x.w}勝${x.l}敗${x.d?`・防衛${x.d}回`:''}</small>`:''; };
/* 自分のモノのその後。""")
rep("if(up>0) df+=up; if(r.st==='on'&&DAY", "if(up>0){ df+=up; wlAdd(x.t,y=>{ y.d+=up; }); } if(r.st==='on'&&DAY")
rep("<span class=\"pwt\">戦闘力 <b>${scNum(one[1][4])}</b></span>`:''}</div></div>\n", "<span class=\"pwt\">戦闘力 <b>${scNum(one[1][4])}</b></span>`:''}${wlLine(one[0])}</div></div>${wlCard(one[0])}\n")
rep("wdBind(el); mnFill(top); if($('#wdall'))", "wdBind(el); el.querySelectorAll('.wl [data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shReplay(a.dataset.c); }); mnFill(top); if($('#wdall'))")
rep("aria-pressed=\"${t===on}\">${mnPic(P,t,x[0])}<span class=\"t\">", "aria-pressed=\"${t===on}\">${mnPic(P,t,x[0])}${Y[t]?`<em class=\"kg y\">👑${Y[t]}</em>`:K[t]&&K[t].b&&K[t].b.length?'<em class=\"kg\">王者</em>':''}<span class=\"t\">")
rep("const mnGrid=(L,on)=>{ const P=mnGet();", "const mnGrid=(L,on)=>{ const P=mnGet(), K=wlGet(), Y={}; for(const [d,t] of Object.entries(mrGet().dy).sort()) Y[t]=+d.slice(5,7)+'/'+ +d.slice(8,10);")
#   図鑑の先頭に、王者になったものの棚を置く。写真の角の札は、王座を取ったもの（白）と、その日の最後まで守ったもの（黄色と日付）
rep("if(MCSEL&&!G[MCSEL]) MCSEL='';", "{ const k=L.filter(e=>wlKing(e[0])); if(k.length) G['!']=k; } if(MCSEL&&!G[MCSEL]) MCSEL='';")
rep("K=[...MC.map(m=>m[0]),'x'].filter(k=>G[k])", "K=['!',...MC.map(m=>m[0]),'x'].filter(k=>G[k])")
rep("mcNm=k=>(MC.find(", "mcNm=k=>k==='!'?'王者になったもの':(MC.find(")
rep("const o=wdGet(); delete o[WDSEL]; WDSEL=''; wdPut(o);", "const o=wdGet(), w=wlGet(); delete o[WDSEL]; delete w[WDSEL]; lsJ('hk-wl',w); WDSEL=''; wdPut(o);")
rep("WDCLR=false; WDSEL=''; wdPut({}); mnSave({});", "WDCLR=false; WDSEL=''; wdPut({}); lsJ('hk-wl',{}); mnSave({});")

#   ・歴代の王者に、その日の始まりの記事と何代目かを出す。自分のモノなら写真も
rep("L.slice(0,all?60:7).map(c=>`<li><small>${fdNm(c.k)}</small><div><b>${esc(c.display)}</b><small>${[me[c.k.slice(1)]===c.title?'あなた':dyWho(c),c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small></div></li>`)",
    "L.slice(0,all?60:7).map(c=>{ const my=me[c.k.slice(1)]===c.title; return `<li><small>${fdNm(c.k)}</small>${my?mnPic(P,c.title,c.display):''}<div><b>${esc(c.display)}</b><small>${[my?'あなた':dyWho(c),c.no>2?`${esc(c.seed)}から${c.no}代目`:c.no===2?`${esc(c.seed)}を倒した`:c.defenses?'だれにも負けなかった':'',c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).map((x,j)=>`<span>${j?'・':''}${x}</span>`).join('')}</small></div></li>`; })")
rep("const L=dyPast.L, me=mrGet().dy;", "const L=dyPast.L, me=mrGet().dy, P=mnGet();")
rep("</style>", """.wear{display:flex;width:min(220px,80%);height:12px;margin:4px auto;border:2px solid var(--ink);border-radius:7px;overflow:hidden;background:var(--paper);box-sizing:border-box}.wear i{display:block;background:var(--ink)}.wear u{display:block;background:#d22}.sc-boss.my .wear{border-color:#111;background:#fff}.sc-boss.my .wear i{background:#111}#scan:has(.sc-cam) .wear{display:none}
.mn-g a{position:relative}.kg{position:absolute;left:0;top:0;z-index:1;padding:1px 6px;border:2px solid var(--ink);border-radius:6px 0 6px 0;background:var(--paper);color:var(--ink);font-style:normal;font-weight:700;font-size:11px;line-height:1.5}.kg.y{background:var(--hl);color:#111}
.wd-top small{display:block}.dy-p div small span{display:inline-block}.wl>b{font-size:13px}.wl p{margin:0;padding:6px 0;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:baseline;gap:12px}.wl a.rp{color:inherit;text-underline-offset:3px;overflow-wrap:anywhere}.wl p small{flex:none;font-size:12px;color:var(--muted)}
.dy-p .ph{flex:none;align-self:center;width:44px;height:44px;border:2px solid var(--ink);border-radius:5px;overflow:hidden;background:var(--paper)}.dy-p .ph img{display:block;width:100%;height:100%;object-fit:cover}.dy-p .ph i{display:flex;height:100%;align-items:center;justify-content:center;font-style:normal;font-family:var(--f-display);font-size:22px}
</style>""")
#   サーバー用の書き出し（下）の verdict は、始まりの体力を受け取る
rep("mrPut(o); } shPut(S);\n  const key=", "mrPut(o); } shPut(S); wlFight(t,d);\n  const key=")

# ---- 252. 試合中の実況には、必殺技の一文を流さない（2027-01-01。作者「読まずに流してしまったかな」）。一文は結果の「決め手」で読める
rep("${mark(l.s)}${fnOf(l)}", "${mark(l.mv&&l.mv[9]!==undefined&&SQ[l.side?bi:ai]?l.s.replace('「'+SQ[l.side?bi:ai].t+'」',''):l.s)}${fnOf(l)}")

# ---- 253. 勝ち抜き戦：撮ったもの1つで、Wikipediaの記事に次々と挑む（2027-01-01 試作。preview だけ。作者「テンポは良いけどWikipediaらしさは皆無。妙案頼む」）
#   ・撮ると、ジャンルのばらばらな記事が1つずつ出てくる。負けたら終わりで「やかん、17連勝。ブラックホールに敗れる」。相手の並びは日替わりで全員同じ（tools/rush.txt → tools/rush_build.mjs）
#   ・体力は次の相手に持ち越し、勝つたびに3割戻る。相手は少しずつ手ごわくなる（RSP）。「会心！」は組み合わせで決まり、何度やっても同じ
#   ・「必殺！」は1回の挑戦で1度だけ。押した瞬間に打つ。打った所（何人目の、何手目のあと）をサーバーへ送り、何連勝かはサーバーが同じ計算で決める（worker/src/rush.mjs）
#   ・相手は名前と一言だけ。試合の途中で読ませない・選ばせない。記事を読む案内は、終わったあとに1つだけ
#   ・元の「今日の王者に1戦で挑む」形は、243〜252番とサーバーの field.mjs にそのまま残してある。
#   ・2027-01-01 作者「何が面白いのこれ？」で取りやめ、画面は元の形に戻した。見返すときは HK_RUSH=1 で組み立て、preview.yml に rush_build.mjs の手順を戻す
RUSH = os.environ.get('HK_RUSH', '0') == '1'
# --- 計算（どちらの形でも入れておく。run を渡さない試合は、今までと同じ） ---
rep("maxhp:s[0],hp:hp0(i,s[0]),atk", "maxhp:RN&&i!==RN.i?Math.max(1,Math.round(s[0]*RN.s)):s[0],hp:RN?(i===RN.i?RN.hp:Math.max(1,Math.round(s[0]*RN.s))):hp0(i,s[0]),atk")
rep("function simulate(ai,bi,opt={}){ disamb(ai,bi); ", "// opt.run：勝ち抜き戦の1試合 {i 遊び手, hp 始まりの体力, s 相手の体力の倍率, a 相手の攻撃の倍率, c・f 遊び手・相手の会心の割合, hit 何手目のあとに必殺技を打つか（-1 は打たない）}\nfunction simulate(ai,bi,opt={}){ const RN=opt.run; if(!RN) disamb(ai,bi); ")
rep("hand=x=>!!ST&&!AU&&x.i===ST.i,", "hand=x=>!!ST&&!AU&&x.i===ST.i||!!RN&&x.i===RN.i,")
rep("const act=(x,y,tick)=>{ x.n++; let [mv,tag]=hand(x)", "const act=(x,y,tick,sk)=>{ x.n++; let [mv,tag]=sk?[sk,'']:!RN&&hand(x)")
rep("*(hand(x)?SKC[x.n-1]:1))", "*(sk?RSP.sk:hand(x)?SKC[x.n-1]:1))")
rep("    if(x.first&&riv&&d>0)", "    let cr=0; if(RN&&d>0){ if(x.i!==RN.i) d=Math.max(1,Math.round(d*RN.a)); if(!sk&&hash(F[x.i][2]+'>'+F[y.i][2]+'#'+x.n)%1000<(x.i===RN.i?RN.c:RN.f)*1000){ cr=1; d*=2; } }\n    if(x.first&&riv&&d>0)")
rep("    return {d,line,mv}; };", "    return {d,line,mv,cr}; };")
rep("let tick; const used={[ai]:[],[bi]:[]};", """let tick; const used={[ai]:[],[bi]:[]};
  /* 勝ち抜き戦：遊び手の必殺技は、押した瞬間（acts 手目のあと）に割り込む */
  const P=RN&&B.i===RN.i?B:A, O=P===A?B:A; let acts=0;
  const aimR=()=>{ const m=P.moves.find(x=>isS(x)&&!P.used[x[1]]); if(!m||!P.hp||!O.hp) return 0; let d=Math.max(1,Math.round(Math.round(baseDmg(P,O)*skX(m[9])*RSP.sk)*clashW(P,O,m))); if(O.guard) d-=Math.round(d*O.guard); return d; }, aimA=RN?aimR():0;
  const cut=()=>{ if(!RN||acts!==RN.hit||!P.hp||!O.hp) return; const m=P.moves.find(isS); if(!m) return; const r=act(P,O,tick||0,m); O.hp=Math.max(0,O.hp-r.d); acts++; log.push({t:tick||0,side:P===A?0:1,s:r.line,d:r.d,hp:[A.hp,B.hp],mv:r.mv,sk:1,aim:0}); }; cut();
""")
rep("  for(tick=1;tick<=15;tick++){ const bA", "  for(tick=1;tick<=(RN?60:15);tick++){ if(A.hp===0||B.hp===0) break; const bA")
rep("else groups=[actors];", "else groups=[actors]; if(RN) groups=groups.flatMap(g=>g.length>1?[[P],[O]]:[g]);   // 勝ち抜き戦に相打ちはない。同時なら遊び手が先")
rep("mv:r.mv}); if(r.mv) used[x.i].push(r.mv[1]); } }", "mv:r.mv}); acts++; if(r.mv) used[x.i].push(r.mv[1]); if(RN){ log[log.length-1].cr=r.cr; log[log.length-1].aim=aimR(); } } }")
rep("log[log.length-1].aim=aimR(); } } }", "log[log.length-1].aim=aimR(); } } if(RN) cut(); }")
rep("h0,riv,used,summoned,...(", "h0,riv,used,summoned,...(RN?{aimA}:{}),...(")
rep("function analyze(ai,bi,lite,st,hp0){", r"""/* ---------- 勝ち抜き戦 ---------- */
// hp・at：k人目の相手の体力と攻撃の倍率。heal：勝つたびに戻る体力。cr：会心（2倍）の割合。calm：はじめの何人かは会心を出さない（撮ってすぐ一撃で終わらないように）。sk：必殺技の倍率（2027-01-01 測った。docs/balance.md）
const RSP={hp:k=>.3+.015*k,at:k=>1+.02*k,heal:.3,cr:.2,calm:3,sk:1.2};
// 遊び手 pi が、相手の並び L に順に挑む。hit：必殺技を打った所 [何人目（0から）, 何手目のあと]。fights は見せるための全試合
function rush(pi,L,hit){ const max=F[pi][3][0], fights=[]; let hp=max, n=0, foe=null;
  for(let k=0;k<L.length;k++){ const f=L[k]; if(f.i===pi) continue; const r=simC(pi,f.i,{noRiv:true,run:{i:pi,hp,s:RSP.hp(k),a:RSP.at(k),c:RSP.cr,f:k<RSP.calm?0:RSP.cr,hit:hit&&hit[0]===k?hit[1]:-1}}); fights.push({k,f,r}); if(r.w!==pi){ foe=f; break; } n++; hp=Math.min(max,r.hp[0]+Math.round(max*RSP.heal)); }
  return {n,foe,fights,max}; }
// その日の相手をまとめて読む（data/r/番号.json.gz）→ [{i 番号, t 記事名, w 一言, g ジャンル, d 出す名前}]
const RSL={};
function loadDay(no){ return RSL[no]||(RSL[no]=Promise.all([fetch('data/r/'+no+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }),fixLoad()]).then(([o])=>{ for(const t in o.fx) FXA[t]={...o.fx[t],...(FXA[t]||{})}; return o.l.map(([t,w,g,d])=>({i:EXCL.has(t)?-1:TIX[t]!==undefined?TIX[t]:register(o.rec[t]),t,w,g,d:d||t.replace(/ \([^)]*\)$/,'')})).filter(f=>f.i>=0&&!BLOCK.has(f.i)); }).catch(e=>{ delete RSL[no]; throw e; })); }
function analyze(ai,bi,lite,st,hp0){""")

if RUSH:
    # --- 入口：今日の王者（いちばん遠くまで勝ち抜いた記録）と、今日の相手 ---
    rep("<p class=\"sub\">かざしたものが、そのまま戦う。</p>", "<p class=\"sub\">撮ったもので、Wikipediaに何連勝できるか。</p>")
    cut("async function dyGet(re){", "const shGo=t=>", r"""// 勝ち抜き戦（worker/src/rush.mjs）。DAY = {k:日付の印, no:相手の並びの番号, champ:今日の1位（まだなければ null）, recent:最近の挑戦, met:この端末で今日もう挑んだ記事, L:相手の並び}
//   hk-rush = {d:日付の印, m:[挑んだ記事], ids:{挑戦の番号:[日付, 記事名]}（自分が1位になった回。歴代に「あなた」と出すため）}
const rsGet=()=>{ const o=lsJ('hk-rush'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }, rsMet=k=>{ const o=rsGet(); return o.d===k&&Array.isArray(o.m)?o.m:[]; }, rsIds=()=>rsGet().ids||{};
const rsUsed=(k,t)=>{ const o=rsGet(), m=rsMet(k); if(!m.includes(t)) m.push(t); lsJ('hk-rush',{...o,d:k,m}); if(DAY&&DAY.k===k) DAY.met=m; };
async function dyGet(re){ if(DAY&&!re&&DAY.k==='d'+jstDay()) return DAY; const d=await fetch(API+'/api/rush').then(r=>r.json()); if(!Number.isInteger(d.no)) throw new Error('day'); d.met=rsMet(d.k); d.L=await loadDay(d.no); DAY=d; DAYAT=Date.now(); return d; }
async function shLoad(){ if(!API) return; try{ await dyGet(true); }catch(_){ return; } scHeadUp(); wdDraw(); dyPast(); }
""")
    rep("dyMine=()=>!!(DAY&&DAY.champ.id&&shMy().some(x=>x.r===DAY.champ.id));", "dyMine=()=>!!(DAY&&DAY.champ&&rsIds()[DAY.champ.id]);")
    cut("async function dyPast(all){", "const dyWho=", r"""async function dyPast(all){ const el=$('#throne'); if(!el||window.HK_ORIGIN) return; if(!dyPast.L||dyPast.d!==DAY.k){ try{ const d=await fetch(API+'/api/rush/past').then(r=>r.json()); dyPast.L=d.list||[]; dyPast.d=DAY.k; }catch(_){ return; } }
  const L=dyPast.L, I=rsIds(), P=mnGet(); { const o=mrGet(); let up=0; for(const c of L) if(I[c.id]&&!o.dy[c.k.slice(1)]){ o.dy[c.k.slice(1)]=c.title; up=1; } if(up){ mrPut(o); achCheck(true); } }
  el.hidden=!L.length; if(!L.length) return; el.innerHTML=`<div class="sechead"><h2>歴代の王者</h2></div><ol class="dy-p">${L.slice(0,all?60:7).map(c=>{ const my=!!I[c.id]; return `<li><small>${fdNm(c.k)}</small>${my?mnPic(P,c.title,c.display):''}<div><b>${esc(c.display)}</b><small>${[c.n+'連勝',my?'あなた':dyWho(c)].filter(Boolean).map((x,j)=>`<span>${j?'・':''}${x}</span>`).join('')}</small></div></li>`; }).join('')}</ol>${!all&&L.length>7?'<div><button type="button" class="btn small" id="dypa">すべて見る</button></div>':''}`; if($('#dypa')) $('#dypa').onclick=()=>dyPast(true); }
""")
    rep("const dyWho=c=>c.own&&c.holder&&", "const dyWho=c=>c.holder&&")
    cut("function scHead(){ const c=DAY&&DAY.champ", "const scHeadUp=", r"""function scHead(){ const c=DAY&&DAY.champ, my=dyMine(), b=(n,x='')=>`<b style="font-size:min(${Math.floor(76/Math.max(...fellNm(n).map(y=>y.length)))}vw,40px)"${x}>${fellNm(n).map(esc).join('<wbr>')}</b>`;
  return `<div class="sechead"><h2>今日の王者</h2><span id="scdy">${DAY?fdNm(DAY.k):''}</span></div><div class="sc-boss rs-b${my?' my':''}">${c?`${my?mnPic(mnGet(),c.title,c.display):''}${b(c.display)}<span class="pwt"><b>${c.n}</b>連勝</span><small>${[my?'あなた':dyWho(c),c.foe?esc(c.foe)+'に敗れる':'全員に勝った'].filter(Boolean).join('・')}</small>`:DAY?b('まだいない'):'<b>　</b><span class="pwt">　</span>'}</div>`; }
const scRec=()=>{ const R=DAY?DAY.recent.slice(0,3):[], N=DAY?DAY.L.slice(0,3):[]; return `${N.length?`<b>今日の相手</b><p class="rs-n">${N.map(f=>`<span>${esc(f.d)}</span>`).join('')}<span>…</span></p>`:''}${R.length?`<b>最近の挑戦</b>${R.map(x=>`<p><span>${esc(x.display)}　${x.n}連勝</span><small>${x.name&&x.name!=='名無しの挑戦者'?esc(x.name)+'・':''}${esc(dt(x.at))}</small></p>`).join('')}`:''}`; };
""")
    rep('<button type="button" class="btn" id="scbw">${bwLb()}</button>', '<button type="button" class="btn" id="scbw">試しに戦う</button>')
    rep("$('#scbw').onclick=()=>bwOpen();", "$('#scbw').onclick=()=>rsTry();")
    # --- 図鑑 ---
    rep("const f=new Set(DAY?[DAY.champ.title,...DAY.met]:[]);", "const f=new Set(DAY?DAY.met:[]);")
    rep("""${DAY&&DAY.champ.title===one[0]?'':DAY&&DAY.met.includes(one[0])?'<button type="button" class="btn big" disabled>挑戦ずみ</button>':'<button type="button" class="btn big" id="wdbk">王者に挑む</button>'}""", """${DAY&&DAY.met.includes(one[0])?'<button type="button" class="btn big" disabled>今日は挑戦ずみ</button>':'<button type="button" class="btn big" id="wdbk">これで挑む</button>'}""")
    rep("return x&&x.w+x.l?`<small>${x.w}勝${x.l}敗${x.d?`・防衛${x.d}回`:''}</small>`:''; };", "return x&&x.s?`<small>最高 ${x.s}連勝</small>`:''; };")
    # --- 称号 ---
    rep("['kl','大金星','王者の3分の1以下の戦闘力で勝った',s=>s.r.low],", "")
    rep(" ['df5','鉄壁','挑戦を5回しりぞけた',s=>s.r.df>=5],", " ['rs5','五人抜き','5連勝した',s=>s.r.st>=5],['rs10','十人抜き','10連勝した',s=>s.r.st>=10],['rs20','二十人抜き','20連勝した',s=>s.r.st>=20],['rs30','三十人抜き','30連勝した',s=>s.r.st>=30],")
    # --- 挑む流れ：撮る → 呼び出し → すぐ勝ち抜き戦 → カメラへ戻る ---
    rep("if(fix&&(t===DAY.champ.title||DAY.met.includes(t))){ if(await scSame(name,t===DAY.champ.title?'いまの王者です':'もう王者と戦いました',w.pic))", "if(fix&&DAY.met.includes(t)){ if(await scSame(name,'今日はもう挑みました',w.pic))")
    rep("  if(t===DAY.champ.title||DAY.met.includes(t)) add();\n  if(t===DAY.champ.title) return say(`「${name}」は、いまの王者です\\n${nx}`); if(DAY.met.includes(t)) return say(`「${name}」は、もう王者と戦いました\\n${nx}`);\n", "  if(DAY.met.includes(t)){ add(); return say(`「${name}」は、今日はもう挑みました\\n${nx}`); }\n")
    cut("  if(d.error){ if(d.known) DAY.met.push(t); scHeadUp();", "// 必殺技を打った回（0 は打たずに終わった）を送る。", r"""  if(d.error){ if(d.known) rsUsed(DAY.k,t); scHeadUp(); return say(/。/.test(d.error)?d.error.replace('。','\n'):d.error==='今日はもう挑みました'?`「${name}」は、${d.error}\n${nx}`:d.error+'\n'+nx); }
  rsUsed(d.k,t); let foes; try{ foes=await loadDay(d.no); }catch(_){ return say('読み込めませんでした\n通信の状態を確かめて、もう一度試してください'); }
  Object.assign(L,{i,foes,pic:w.pic,d,txt:w.txt}); await rsRun(L); w.go=L.go; dyGet(true).then(()=>scHeadUp()).catch(()=>{}); if(my!==SCT) return true; wdDraw(); if(L.go==='home'){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return true; } scHeadUp(); if(tx) tx.textContent=SC_OB; return false; }
""")
    cut("async function dyAsk(t,proof,re){", "/* 戦闘力：記事の基礎の力", r"""async function dyAsk(t,proof){ let name=''; try{ name=localStorage.getItem('hk-name')||''; }catch(_){} 
  try{ return await rsPost('start',{title:t,name,proof,...statTag()}); }catch(_){ return {error:'つながりませんでした。通信の状態を確かめて、もう一度試してください'}; } }
const rsPost=(p,b)=>fetch(API+'/api/rush/'+p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...b,client:clientId()})}).then(r=>r.json());
/* カメラなしで、1回だけ見てみる。日替わりのモノで戦い、記録には残さない */
async function rsTry(){ const my=++SCT, b=$('#scbw'); scAudio(); if(b) b.disabled=true; try{ const y=await dyGet(), t=[...BW_L].sort((p,q)=>hash('rs/'+y.k+p)-hash('rs/'+y.k+q))[0], i=await loadTitle(t); if(my!==SCT) return; if(i<0) throw 0; const L={name:F_name(i),p:scPw(i),i,t,foes:y.L,demo:1,nx:'カメラを開く',go:''}; await scCall(L); if(my!==SCT) return; await rsRun(L); scIdle(); if(L.go==='again') scSee(); }catch(_){ if(my===SCT) scIdle('読み込めませんでした\n通信の状態を確かめて、もう一度試してください'); } }
/* 勝ち抜き戦の画面。1手 RS_T ミリ秒で進み、「必殺！」を押した瞬間に割り込む */
const RS_T={in:430,hit:290,cr:430,sk:1050,ko:430,end:900};
const rsOn=()=>!!document.querySelector('.rs');
function rsRun(L){ return new Promise(done=>{ let still=false; try{ still=matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  document.querySelectorAll('.rs').forEach(e=>e.remove()); const e=document.createElement('div'); e.className='rs'; e.setAttribute('role','dialog'); e.setAttribute('aria-modal','true'); e.setAttribute('aria-label','勝ち抜き戦');
  e.innerHTML=`<div class="rs-c" aria-live="off"><b>0</b><span>連勝</span></div><div class="rs-f"></div><div class="rs-m" aria-hidden="true"></div><div class="rs-p"><div class="rs-ph"></div><div class="rs-pi"><b>${esc(L.name)}</b><span class="rs-hp"><i></i></span></div></div><button type="button" class="btn big rs-k"><span>必殺！</span></button>`;
  const q=s=>e.querySelector(s), ph=q('.rs-ph'); if(L.pic){ const c=document.createElement('canvas'); c.width=L.pic.width; c.height=L.pic.height; c.getContext('2d').drawImage(L.pic,0,0); ph.append(c); } else ph.textContent=[...L.name][0];
  document.body.append(e); document.documentElement.classList.add('rs-lock'); let pushed=false; try{ history.pushState({hk:'rs'},''); pushed=true; }catch(_){}
  let hit=null, R=rush(L.i,L.foes,null), x=0, h=0, open=false, wake=null, over=false, closed=false, sent=null; const max=R.max, btn=q('.rs-k');
  const wait=ms=>new Promise(r=>{ const t=setTimeout(()=>{ wake=null; r(); },ms); wake=()=>{ clearTimeout(t); wake=null; r(); }; }), re=(el,c)=>{ el.classList.remove(c); void el.offsetWidth; el.classList.add(c); };
  let hpv=max; const hpP=v=>{ hpv=v; const b=q('.rs-pi .rs-hp'); b.firstChild.style.width=v/max*100+'%'; b.classList.toggle('low',v<=max*.3); };
  const aim=(a,v,m)=>{ const u=q('.rs-f:not(.out) .rs-hp u'); if(hit||!u) return; btn.classList.toggle('fin',a>=v&&hpv<=max*.5); u.style.right=Math.max(0,(v-a)/m*100)+'%'; u.style.width=Math.min(v,a)/m*100+'%'; };
  // 送る：勝ち抜きが終わったとき（途中で閉じたときも）に1回。届かなければ、間をあけて3回まで
  const send=()=>sent||(sent=(async()=>{ for(let j=0;j<3;j++){ try{ const d=await rsPost('end',{id:L.d.id,hit,...statTag()}); if(d.error) return d; if(Number.isInteger(d.n)){ got(d); return d; } }catch(_){} await scWait(600*(j+1)); } sent=null; return null; })());
  const got=d=>{ if(d.top){ const o=rsGet(), I=o.ids||{}; I[d.id]=[L.d.k,L.t]; for(const k of Object.keys(I).slice(0,-80)) delete I[k]; lsJ('hk-rush',{...o,ids:I}); } const o=mrGet(); o.st=Math.max(+o.st||0,d.n); if(d.top){ o.th=(+o.th||0)+1; if(L.txt) o.wd=1; } mrPut(o); wlAdd(L.t,y=>{ y.s=Math.max(y.s||0,d.n); }); if(DAY&&DAY.k===L.d.k) DAY.champ=d.champ; achCheck(true); };
  const close=pop=>{ if(closed) return; closed=true; over=true; if(wake) wake(); if(!L.demo&&!sent) send(); removeEventListener('popstate',onPop); removeEventListener('keydown',onKey); document.documentElement.classList.remove('rs-lock'); document.querySelectorAll('.oshi-tape').forEach(t=>t.remove()); e.remove(); if(!L.go) L.go='home'; if(pushed&&!pop){ RINGIGN=true; history.back(); } done(); }, onPop=()=>{ if(!RINGIGN) close(true); }, onKey=v=>{ if(v.key==='Escape'&&over) close(); };
  addEventListener('popstate',onPop); addEventListener('keydown',onKey);
  btn.onclick=()=>{ if(hit||over) return; const f=R.fights[x]; if(open&&h<f.r.log.length) hit=[f.k,h]; else if(f.r.w===L.i&&R.fights[x+1]) hit=[R.fights[x+1].k,0]; else return; R=rush(L.i,L.foes,hit); btn.classList.add('used'); btn.disabled=true; const u=q('.rs-f:not(.out) .rs-hp u'); if(u) u.remove(); try{ navigator.vibrate&&navigator.vibrate(30); }catch(_){} if(open&&wake) wake(); };
  (async()=>{ hpP(max); let n=0;
    for(x=0;!over&&x<R.fights.length;x++){ let f=R.fights[x]; const N=fellNm(f.f.d), old=q('.rs-f'), o=document.createElement('div'); open=false; h=0;
      o.className='rs-f'; o.innerHTML=`<i class="rs-g" aria-hidden="true">${esc(f.f.g)}</i><small>${esc(f.f.w)}</small><b style="font-size:min(${Math.floor(82/Math.max(...N.map(y=>y.length)))}vw,${N.length>1?46:60}px)">${N.map(esc).join('<br>')}</b><span class="rs-hp"><i></i>${hit?'':'<u></u>'}</span>`; old.replaceWith(o); scTone([[0,330,.05],[.06,494,.07]],.03);
      hpP(f.r.h0[0]); aim(f.r.aimA,f.r.max[1],f.r.max[1]); await wait(RS_T.in); if(over) return; open=true;
      for(;;){ f=R.fights[x]; if(h>=f.r.log.length) break; const l=f.r.log[h++], m=q('.rs-m'), nm=l.mv?l.mv[8]||l.mv[1]:'', me=l.side===0;
        m.className='rs-m '+(me?'me':'foe')+(l.cr?' cr':'')+(l.sk?' sk':''); m.innerHTML=l.sk?`<b>${esc(nm)}</b>`:`${l.cr?'<em>会心！</em>':''}${nm?`<b>${esc(nm)}</b>`:''}`; if(!still) re(m,'go');
        o.querySelector('.rs-hp i').style.width=l.hp[1]/f.r.max[1]*100+'%'; hpP(l.hp[0]); if(l.d>0&&!still) re(me?o:q('.rs-p'),l.cr||l.sk?'hurt2':'hurt'); if(l.sk&&!still) re(e,'flash'); aim(l.aim,l.hp[1],f.r.max[1]);
        if(l.sk){ scTone([[0,110,.35,'sawtooth'],[.05,880,.1],[.12,1175,.1],[.19,1568,.3]],.07); try{ navigator.vibrate&&navigator.vibrate([0,120]); }catch(_){} } else if(l.d>0) scTone([[0,me?220:150,l.cr?.14:.06,'triangle'],...(l.cr?[[.03,me?990:110,.12]]:[])],l.cr?.09:.06);
        await wait(l.sk?RS_T.sk:l.cr?RS_T.cr:RS_T.hit); if(over) return; }
      open=false; f=R.fights[x]; if(f.r.w!==L.i) break; n++; o.classList.add('out'); const c=q('.rs-c'); c.firstChild.textContent=n; c.classList.toggle('hot',n>=10); if(!still) re(c,'up'); hpP(R.fights[x+1]?R.fights[x+1].r.h0[0]:f.r.hp[0]); scTone([[0,523+Math.min(n,20)*26,.07],[.07,784+Math.min(n,20)*39,.12]],.05); await wait(RS_T.ko); if(over) return; }
    over=true; btn.hidden=true; if(R.foe){ q('.rs-p').classList.add('down'); scTone([[0,196,.2,'sawtooth'],[.2,147,.4,'sawtooth']],.06); } const s=L.demo?Promise.resolve({n:R.n,foe:R.foe?R.foe.d:''}):send(); await scWait(RS_T.end); if(!closed) rsEnd(L,R,e,s,close,send); })(); }); }
/* 結果：「やかん、17連勝。ブラックホールに敗れる」。倒した相手を並べ、読みに行けるのは最後の相手だけ */
async function rsEnd(L,R,e,s,close,send){ const n=R.n, foe=R.foe, c=document.createElement('div'), N=fellNm(L.name); c.className='rs-r'; const B=R.fights.filter(f=>f.r.w===L.i).map(f=>f.f);
  c.innerHTML=`<div class="rs-t" aria-live="polite"></div><div class="rs-ph"></div><h3><span style="font-size:min(${Math.floor(70/Math.max(...N.map(y=>y.length)))}vw,34px)">${N.map(esc).join('<wbr>')}、</span><b>${n?`<i>${n}</i>連勝。`:'健闘。'}</b></h3><p>${foe?`${esc(foe.d)}に敗れる`:'全員に勝った'}</p><div class="rs-nm"></div><button type="button" class="btn big" data-g="again">${L.nx}</button>${L.demo?'':`<button type="button" class="btn" data-s>${dgShareLab()}</button>`}<div><button type="button" class="btn small" data-g="home">閉じる</button></div>${B.length?`<div class="rs-l"><small>倒した相手</small>${B.map(f=>`<span>${esc(f.d)}</span>`).join('')}</div>`:''}${foe?`<div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(foe.t)}" target="_blank" rel="noopener">${esc(foe.d)} ↗</a></div>`:''}`;
  const p=e.querySelector('.rs-ph'), t=c.querySelector('.rs-t'), nb=c.querySelector('.rs-nm'); c.querySelector('.rs-ph').replaceWith(p); e.classList.add('end'); e.append(c); e.scrollTop=0; c.querySelectorAll('[data-g]').forEach(b=>b.onclick=()=>{ L.go=b.dataset.g; close(); });
  const sb=c.querySelector('[data-s]'); if(sb) sb.onclick=async()=>{ const x=`【百科拳典】${L.name}、${n?n+'連勝。':'健闘。'}${foe?foe.d+'に敗れる。':'全員に勝った。'}\n${location.origin}/`; try{ if(navigator.share&&TOUCH) await navigator.share({text:x}); else { await navigator.clipboard.writeText(x); sb.textContent='コピーしました'; } }catch(_){} };
  c.querySelector('[data-g]').focus({preventScroll:true}); if(L.demo) return;
  const show=d=>{ if(!e.isConnected) return; if(!d||d.error){ t.innerHTML=`<b class="ng">${esc(d?d.error:'結果を送れませんでした')}</b>${d?'':'<button type="button" class="btn small">もう一度送る</button>'}`; const b=t.querySelector('button'); if(b) b.onclick=()=>{ t.innerHTML=''; send().then(show); }; return; }
    if(!d.top){ t.textContent=d.champ?`今日の王者は ${d.champ.display}、${d.champ.n}連勝`:''; return; } t.innerHTML='<b class="king">今日の王者！</b>'; oshiTape(); scTone([[0,392,.1],[.11,523,.1],[.22,659,.1],[.33,784,.14],[.48,1047,.5]],.07); try{ navigator.vibrate&&navigator.vibrate([0,120,70,120,90,220]); }catch(_){}
    const nm=L.d.name&&L.d.name!=='名無しの挑戦者'?L.d.name:'', f=()=>{ nb.innerHTML=`<form><input maxlength="16" placeholder="あなたの名前" aria-label="あなたの名前" value="${esc(nm)}"><button type="submit" class="btn">名前を刻む</button></form><small role="status"></small>`; nb.querySelector('form').onsubmit=async ev=>{ ev.preventDefault(); const b=nb.querySelector('button'), v=nb.querySelector('input').value.trim(), m=nb.querySelector('small'); if(!v||b.disabled) return; b.disabled=true; let r=null; try{ r=await rsPost('name',{id:L.d.id,name:v}); }catch(_){} b.disabled=false; if(!r||r.error){ m.textContent=r&&r.error||'つながりませんでした。もう一度押してください'; return; } try{ localStorage.setItem('hk-name',r.name); }catch(_){} if(DAY&&DAY.champ) DAY.champ.holder=r.name; nb.innerHTML=`<small>「${esc(r.name)}」と刻んだ</small>`; }; };
    if(nm) nb.innerHTML=`<small>「${esc(nm)}」と刻んだ</small>`; else f(); };
  show(await s); }
""")
    rep("const ringOn=()=>{ const r=ringEl(); return !!(r&&!r.hidden); };", "const ringOn=()=>{ const r=ringEl(); return !!(r&&!r.hidden)||!!document.querySelector('.rs'); };")
    rep("今日の王者に挑めます", "撮ったもので挑めます")
    repall('id="toscan">王者に挑む</button>', 'id="toscan">撮って挑む</button>')
    _i = s.rindex("\n</style>\n</head>"); s = s[:_i] + r"""
.rs-b .pwt b{font-size:30px}.rs-n{justify-content:flex-start!important;flex-wrap:wrap;gap:2px 0!important}.rs-n span+span::before{content:'→';margin:0 7px;color:var(--muted)}
html.rs-lock,html.rs-lock body{overflow:hidden}
.rs{position:fixed;inset:0;z-index:61;display:grid;grid-template-rows:auto 1fr 64px auto auto;gap:6px;padding:calc(12px + env(safe-area-inset-top,0px)) 16px calc(16px + env(safe-area-inset-bottom,0px));box-sizing:border-box;background:#12141c;color:#fff;overflow:hidden;user-select:none;-webkit-user-select:none;touch-action:manipulation}
.rs>*{width:100%;max-width:520px;margin:0 auto;box-sizing:border-box;min-width:0}
.rs-c{font-family:var(--f-display);text-align:center;line-height:1}.rs-c b{font-weight:400;font-size:56px;font-variant-numeric:tabular-nums}.rs-c span{font-size:18px;margin-left:4px}.rs-c.hot{color:#ffe14d}.rs-c.up{animation:rsUp .3s cubic-bezier(.3,1.9,.5,1)}@keyframes rsUp{0%{transform:scale(1.5)}}
.rs-f{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;text-align:center;min-height:0;animation:rsIn .3s cubic-bezier(.2,1.3,.4,1) both}.rs-f:empty{animation:none}.rs-f small{font-size:14px;padding:2px 12px;border:1px solid rgba(255,255,255,.5);border-radius:99px}.rs-f>b{font-family:var(--f-display);font-weight:400;line-height:1.15;overflow-wrap:anywhere}
.rs-g{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font:400 min(62vw,38vh,300px)/1 var(--f-display);color:rgba(255,255,255,.07);z-index:-1;pointer-events:none}.rs-f{z-index:0}
@keyframes rsIn{0%{transform:translateX(70vw) rotate(6deg);opacity:0}}.rs-f.out{animation:rsOut .4s ease-in both}@keyframes rsOut{20%{transform:translateY(-10px)}100%{transform:translate(-60vw,-30vh) rotate(-50deg) scale(.5);opacity:0}}
.rs-hp{position:relative;display:block;width:min(100%,320px);height:12px;border:2px solid #fff;border-radius:99px;overflow:hidden;box-sizing:content-box}.rs-hp i{display:block;height:100%;width:100%;background:#37d67a;transition:width .18s ease-out}.rs-f .rs-hp i{background:#ff6b5e}.rs-hp.low i{background:#ffb020}.rs-hp u{position:absolute;top:0;bottom:0;background:repeating-linear-gradient(135deg,#12141c 0 3px,#ffe14d 3px 7px);transition:right .18s,width .18s}
.rs-m{display:flex;align-items:center;justify-content:center;gap:8px;font-family:var(--f-display);font-size:20px;text-align:center;line-height:1.2;overflow-wrap:anywhere}.rs-m b{font-weight:400}.rs-m.me{color:#9ff0c0}.rs-m.foe{color:#ffb3ab}.rs-m em{font-style:normal;color:#ffe14d;font-size:26px;white-space:nowrap}.rs-m.sk{color:#12141c}.rs-m.sk b{background:#ffe14d;padding:8px 20px;font-size:min(7.5vw,32px);transform:rotate(-3deg)}.rs-m.me.go{animation:rsMe .22s ease-out}.rs-m.foe.go{animation:rsFoe .22s ease-out}.rs-m.sk.go{animation:rsSk .35s cubic-bezier(.2,1.6,.4,1)}@keyframes rsMe{0%{transform:translateY(26px);opacity:0}}@keyframes rsFoe{0%{transform:translateY(-26px);opacity:0}}@keyframes rsSk{0%{transform:scale(2.6);opacity:0}}
.rs-p{display:flex;align-items:center;gap:14px;padding:4px 0 10px}.rs-ph{flex:none;width:84px;height:84px;border:3px solid #fff;border-radius:10px;overflow:hidden;box-sizing:border-box;display:flex;align-items:center;justify-content:center;font:400 46px/1 var(--f-display);background:#2a2f40}.rs-ph canvas{display:block;width:100%;height:100%;object-fit:cover}.rs-pi{flex:1;min-width:0;display:flex;flex-direction:column;gap:8px}.rs-pi b{font-family:var(--f-display);font-weight:400;font-size:22px;line-height:1.2;overflow-wrap:anywhere}.rs-pi .rs-hp{width:auto;height:16px}
.rs-p.down{transition:transform .5s ease-in,opacity .5s;transform:translateY(14px) rotate(-5deg);opacity:.45}
.hurt{animation:rsHu .2s}.hurt2{animation:rsHu2 .34s}@keyframes rsHu{25%{transform:translateX(-9px)}75%{transform:translateX(7px)}}@keyframes rsHu2{20%{transform:translate(-20px,6px) rotate(-2deg)}50%{transform:translate(16px,-6px) rotate(2deg)}80%{transform:translateX(-8px)}}
.rs.flash::after{content:'';position:absolute;inset:0;max-width:none;background:#fff;pointer-events:none;animation:rsFl .4s ease-out both}@keyframes rsFl{to{opacity:0}}
.rs .rs-k{background:#b3161f;color:#fff;border-color:#fff}.rs .rs-k.fin{background:#ffe14d;color:#111;border-color:#111;animation:rsK .5s ease-in-out infinite alternate}@keyframes rsK{to{transform:scale(1.03)}}.rs .rs-k.used{background:transparent;border-color:rgba(255,255,255,.35);color:rgba(255,255,255,.35);animation:none;cursor:default}@media (hover:hover){.rs .rs-k:not(.used):hover{background:#ffe14d;color:#111}}.rs-k[hidden]{display:none}
.rs.end{display:block;overflow-y:auto;user-select:auto;-webkit-user-select:auto}.rs.end>:not(.rs-r){display:none}.rs-r{min-height:100%;display:flex;flex-direction:column;justify-content:center;align-items:stretch;gap:12px;text-align:center;animation:fellIn .25s both}.rs-r .rs-ph{margin:0 auto;width:112px;height:112px;font-size:60px}.rs-r h3{margin:0;font-family:var(--f-display);font-weight:400;line-height:1.15}.rs-r h3 span{display:block;word-break:keep-all;overflow-wrap:anywhere}.rs-r h3 b{font-weight:400;font-size:34px}.rs-r h3 i{font-style:normal;font-size:88px;color:#ffe14d;font-variant-numeric:tabular-nums}.rs-r p{margin:0;font-size:18px;font-weight:700;overflow-wrap:anywhere}
.rs-t{min-height:22px;font-size:14px}.rs-t .king{font-family:var(--f-display);font-weight:400;font-size:34px;color:#ffe14d}.rs-t .ng{display:block;color:#ffb3ab;margin-bottom:8px}
.rs-l{font-size:13px;line-height:1.8;text-align:left;border-top:1px solid rgba(255,255,255,.25);border-bottom:1px solid rgba(255,255,255,.25);padding:8px 0}.rs-l small{display:block;opacity:.7}.rs-l span{display:inline-block}.rs-l span+span::before{content:'→';margin:0 5px;opacity:.5}
.rs-r .reads{justify-content:center}.rs-r .btn:not(.big){border-color:#fff;color:#fff}.rs-r .btn.big{background:#ffe14d;color:#111;border-color:#ffe14d}.rs-nm:empty{display:none}.rs-nm form{display:flex;gap:8px}.rs-nm input{flex:1;min-width:0;width:0;font:inherit;padding:8px 10px;border:1px solid #fff;border-radius:4px;background:#12141c;color:#fff}
@media (max-height:600px){.rs-c b{font-size:44px}.rs-ph{width:64px;height:64px;font-size:36px}.rs{grid-template-rows:auto 1fr 52px auto auto}.rs-r h3 i{font-size:68px}}
@media (prefers-reduced-motion:reduce){.rs *,.rs.flash::after{animation:none!important;transition:none!important}.rs.flash::after{display:none}}
""" + s[_i + 1:]

# ---- 254. 現実のモノに、青いリンクを付ける（2027-01-01 試作。preview だけ。作者「撮りたくなる瞬間はいくらでもある。それがWikipediaとうまく結び付いてないだけ」→「やってみよう！」）
#   ・カメラを向けると、写っている言葉とモノに、Wikipediaと同じ青いリンクがいくつも付く。押すと、その記事がすぐ今日の王者と戦う（名前は押す前に見えているので、「ちがう」は出さない）
#   ・もう戦った記事は紫。Wikipediaの「読んだことのあるリンク」と同じ
#   ・黄色い囲みはやめた。「撮る」は今までどおり残す（リンクが付かないときと、商品などの名前を画像AIに聞くとき）
#   ・言葉：まん中の正方形の行を全部見つけ、新しく見えた行だけを読む（lib/ocr/worker.mjs の links）。小さな字は、3文字以上の言葉だけ
#   ・モノ：正方形の全体と、9つに切り分けた所を、端末の目に順に見せる。切り抜きは自信が5割以上のときだけ（写真118枚の目視で約9割が正解）。同じ記事のリンクは1つだけ
#   ・前に撮って名前の決まったモノ（hk-look）は、全体の見た目が似ていれば、その名前のリンクが付く
#   ・読み取りの合間も、画面の動きを小さな白黒の絵で追いかけて、リンクをモノに貼り付ける
#   ・向けただけでは何も送らない。送るのは、押したリンクの言葉か記事名だけ
#   ・写真は、押した瞬間の1枚ではなく、直前の数枚からいちばんくっきりしたものを使う（同日 作者「リンク押した時にピントが合ってなくて、ぶれた写真が保存される時がある」）。「撮る」も同じ
#   ・出る瞬間は「撮る」のスキャンと同じ演出を派手に（同日 作者「いいじゃん。撮る、を押した時のスキャンしてる演出が好き」「真面目にバカに、演出は派手に」）：
#     向けている間は光の線が走り続け、リンクごとに黄色い四隅がガシッと捕まえ、光が文字を走って青いリンクになる。1つずつ、音を上げながら「ピピピピッ」。同じリンクは8秒以内に出直しても、演出をくり返さない
rep("lib/ocr/worker.mjs?v='+VER+'&w=5&e='", "lib/ocr/worker.mjs?v='+VER+'&w=6&e='")
rep("new Worker('lib/eye/worker.mjs?v='+EY_V,", "new Worker('lib/eye/worker.mjs?v='+EY_V+'&w=1',")
rep("TXW=null, TXH='';   // TXW：いま囲んでいる言葉。TXH：いま断った言葉（ほかの言葉を写すまで、断りの札を残す）", "LKS=null;   // LKS：いま付いているリンク")
rep("SC_OB='モノか文字を大きく写してください'", "SC_OB='モノや文字に向けてください'")
rep("/* 文字：カメラのまん中の帯（横2：縦1）だけを、端末の中で読み続ける（lib/ocr/worker.mjs）。映像はどこにも送らない。部品（約7MB）はカメラを開いてから裏で読み込み、それまではモノだけを撮れる\n   大きく写した言葉だけを選手にする（字の高さが、画面の幅の4.5%以上）。缶やラベルの小さな字に、モノを横取りされないように */",
    "/* 文字：カメラの映像を、端末の中で読み続ける（lib/ocr/worker.mjs）。映像はどこにも送らない。部品（約7MB）はカメラを開いてから裏で読み込む */")
cut("async function ocLoop(v,my,tx,ov){", "// 言葉の写真：囲んだ言葉の", r"""/* 青いリンク。位置は、正方形の映像の左上を0・右下を1とした数。映像が動いた分（S.g）を引いた所でおぼえておき、描くときに足す */
const LK_EYE=[[0,0,1],[.3,.3,.4],[0,0,.4],[.6,.6,.4],[.6,0,.4],[0,.6,.4],[.3,0,.4],[.3,.6,.4],[0,.3,.4],[.6,.3,.4]], LK_SURE=.5, LK_MAX=14;   // 端末の目に見せる順（左・上・大きさ）
const lkCv=(w,h)=>{ const c=document.createElement('canvas'), x=c.getContext('2d',{willReadFrequently:true}); c.width=w; c.height=h; x.imageSmoothingQuality='high'; return [c,x]; };
const lkSq=(v,x,y,k,c,g)=>{ const z=Math.min(v.videoWidth,v.videoHeight)/SCZ.d; g.drawImage(v,(v.videoWidth-z)/2+x*z,(v.videoHeight-z)/2+y*z,z*k,z*k,0,0,c.width,c.height); };
// くっきり度：となりの点との差の差（大きいほど、輪郭がはっきりしている）。g：白黒にする前の絵の入った n×n の画板
const lkEdge=(g,n)=>{ const d=g.getImageData(0,0,n,n).data, w=n*4; let a=0,b=0,k=0; for(let y=1;y<n-1;y++) for(let x=1;x<n-1;x++){ const i=(y*n+x)*4+1, q=4*d[i]-d[i-4]-d[i+4]-d[i-w]-d[i+w]; a+=q*q; b+=q; k++; } return a/k-(b/k)**2; };
function lkStart(v,cam,tx,my,go){ const box=cam.querySelector('.lks'), S=LKS={M:new Map(),g:[0,0],mv:0,sc:0,hold:0,box,z:0}, ok=()=>my===SCT&&v.isConnected, run=()=>!v.paused&&v.videoWidth&&!document.hidden&&!ringOn(); let W=box.clientWidth||340;
  // 付ける・動かす。t：記事名。o：{w,k,x,y,a:傾き,v:縦書き,h:字の高さ,q:4すみ,s:切り抜いた大きさ,pr:証し}
  S.put=(t,o)=>{ let l=S.M.get(t); if(l&&l.txt&&!o.txt) return; if(!l||l.w!==o.w||l.v!==o.v){ if(l) l.e.remove(); const e=document.createElement('a'); e.href='#scan'; e.className='lk'+(o.v?' v':''); e.innerHTML=`<b>${esc(o.w)}</b>`; e.draggable=false; box.append(e); l={e,t,px:o.x,py:o.y,on:!1}; S.M.set(t,l); } const f=Math.max(13,Math.min(28,(o.h||.06)*W*.8)); if(Math.abs((l.f||0)-f)>1.5){ l.f=f; l.e.style.fontSize=f+'px'; l.bw=0; } Object.assign(l,o,{miss:0}); l.e.classList.toggle('been',!!DAY&&DAY.met.includes(t)); S.dirty=true; return l; };
  S.del=l=>{ S.M.delete(l.t); l.e.classList.remove('on'); setTimeout(()=>l.e.remove(),200); S.dirty=true; };
  S.clear=()=>{ S.M.clear(); box.textContent=''; S.g=[0,0]; S.z++; S.sc++; };
  // 直前の映像を、4分の1秒ごとに6枚まで持っておく（端末の中だけ。カメラを閉じると消える）。入れ替えるのは、古いものか、まん中がぼけているもの
  const KP=[], [tc,tg]=lkCv(240,240), [uc,ug]=lkCv(256,256); let kt=0;
  const snap=()=>{ const now=performance.now(), H=Math.min(960,Math.min(v.videoWidth,v.videoHeight)/SCZ.d|0), wt=k=>k.z!==S.z||now-k.t>4000?-1:k.e*2**(-(now-k.t)/2000); let k; if(KP.length<6){ const [c,x]=[document.createElement('canvas')].map(c=>[c,c.getContext('2d')])[0]; KP.push(k={c,x}); } else k=KP.reduce((a,b)=>wt(b)<wt(a)?b:a);
    if(k.c.width!==H) k.c.width=k.c.height=H; lkSq(v,0,0,1,k.c,k.x); tg.drawImage(k.c,(H-240)/2,(H-240)/2,240,240,0,0,240,240); Object.assign(k,{t:now,z:S.z,g:[...S.g],e:lkEdge(tg,240)}); kt=now; return k; };
  // いちばんくっきりした1枚。l：リンク（そのまわりで比べる）。なければ全体で比べ、いま写っているものとほぼ同じ所を、1秒以内から選ぶ
  S.best=l=>{ const cur=snap(), now=cur.t, sc=k=>{ const H=k.c.width, n=l?Math.max(256,(l.txt?Math.max(l.h*3,.25):l.s)*H)|0:H, at=i=>Math.max(0,Math.min(H-n,(l?(l.txt?[l.x,l.y]:[l.sx,l.sy])[i]+k.g[i]:.5)*H-n/2)); ug.drawImage(k.c,at(0),at(1),n,n,0,0,256,256); return lkEdge(ug,256); };
    let b=cur, m=sc(cur)*1.15; for(const k of KP){ const d=Math.hypot(k.g[0]-cur.g[0],k.g[1]-cur.g[1]); if(k===cur||k.z!==S.z||now-k.t>(l?4000:1000)||d>(l?.25:.06)) continue; if(l){ const x=l.x+k.g[0], y=l.y+k.g[1]; if(x<.08||y<.08||x>.92||y>.92) continue; } const e=sc(k); if(e>m){ m=e; b=k; } } return b; };
  // 重なりをよける：文字・先に出ていたものから置き、モノの名前は上下にずらす。置けなければ、すき間ができるまで出さない
  const lay=()=>{ S.dirty=false; const P=[]; for(const l of [...S.M.values()].sort((a,b)=>!!b.txt-!!a.txt||b.on-a.on||b.f*b.w.length-a.f*a.w.length)){ if(!l.bw){ l.bw=l.e.offsetWidth; l.bh=l.e.offsetHeight; } const c=Math.abs(Math.cos(l.a||0)), s=Math.abs(Math.sin(l.a||0)), w=(l.bw*c+l.bh*s)/W, h=(l.bw*s+l.bh*c)/W; let y=null; for(const d of l.txt?[0]:[0,1,-1,2,-2]){ const Y=l.y+d*(h+.01); if(!P.some(p=>Math.abs(p[0]-l.x)<(p[2]+w)/2+.004&&Math.abs(p[1]-Y)<(p[3]+h)/2+.004)){ y=Y; break; } } l.on=y!==null; if(l.on){ l.dy=y-l.y; P.push([l.x,y,w,h]); } l.bx=w; l.by=h; if(!l.on){ l.e.classList.remove('on','new'); l.at=0; } } };
  // 出す：新しく見つけたものは、上から順に75ミリ秒ずつずらして1つずつ捕まえる
  const SEEN=new Map(); let nx=0, step=0; const show=()=>{ const now=performance.now(); if(now<nx) return; const L=[...S.M.values()].filter(l=>l.on&&!l.at).sort((a,b)=>a.y-b.y||a.x-b.x); for(const l of L){ const old=now-(SEEN.get(l.t)||-1e9)<8000; l.at=now; SEEN.set(l.t,now); l.e.classList.add('on'); if(old) continue; l.e.classList.add('new'); setTimeout(()=>l.e.classList.remove('new'),1300);
      step=now-nx<400?Math.min(step+1,12):0; scTone([[0,1320*2**(step/12),.05,'square'],[.045,1980*2**(step/12),.06,'square']],.035); try{ navigator.vibrate&&navigator.vibrate(15); }catch(_){} nx=now+75; return; } for(const l of S.M.values()) if(l.at) SEEN.set(l.t,now); };
  // 画面の動きを追う：64×64の白黒の絵を前の絵と重ね、いちばん合うずれを探す
  const [mc,mx]=lkCv(64,64); let A=null, T=-1; const cost=(a,b,X,Y)=>{ let n=0,s=0; for(let y=8;y<56;y+=2) for(let x=8;x<56;x+=2){ s+=Math.abs(b[(y*64+x)]-a[(y-Y)*64+x-X]); n++; } return s/n; };
  const move=()=>{ lkSq(v,0,0,1,mc,mx); const d=mx.getImageData(0,0,64,64).data, B=new Float32Array(4096); for(let i=0;i<4096;i++) B[i]=d[i*4]*.3+d[i*4+1]*.6+d[i*4+2]*.1; const a=A; A=B; if(!a) return; const c0=cost(a,B,0,0); let m=c0,X=0,Y=0; if(c0>1.5){ for(let r=4;r;r>>=1){ const x0=X,y0=Y; for(let j=-1;j<2;j++) for(let i=-1;i<2;i++){ const x=x0+i*r,y=y0+j*r, c=Math.abs(x)>8||Math.abs(y)>8?1e9:cost(a,B,x,y); if(c<m){ m=c; X=x; Y=y; } } } }
    S.mv=S.mv*.8+c0*.2; if(m>c0*.85) X=Y=0; let fx=0,fy=0; if(c0>1.5&&Math.abs(X)<8&&Math.abs(Y)<8){ const sub=(l,r)=>{ const q=l+r-2*m; return q>1e-3?Math.max(-.5,Math.min(.5,(l-r)/2/q)):0; }; fx=sub(cost(a,B,X-1,Y),cost(a,B,X+1,Y)); fy=sub(cost(a,B,X,Y-1),cost(a,B,X,Y+1)); if(!X&&!Y&&m>c0*.98&&Math.hypot(fx,fy)<.12) fx=fy=0; } S.g[0]+=(X+fx)/64; S.g[1]+=(Y+fy)/64; if(m>34) S.clear(); };   // 景色ががらりと変わったら、付け直す
  const tick=()=>{ if(!ok()) return; if(run()&&v.currentTime!==T){ T=v.currentTime; move(); if(performance.now()-kt>250) snap(); } if(S.dirty&&run()){ W=box.clientWidth||W; lay(); } cam.classList.toggle('live',!v.paused); if(run()) show();
    if(run()){ let n=0; for(const l of S.M.values()){ l.px+=(l.x-l.px)*.35; l.py+=(l.y+(l.dy||0)-l.py)*.35; const x=l.px+S.g[0], y=l.py+S.g[1], out=x<-.02||y<-.02||x>1.02||y>1.02; if(x<-.3||y<-.3||x>1.3||y>1.3){ S.del(l); continue; } if(l.on&&!out) n++; const cl=(p,b)=>b>=1?.5:Math.max(b/2,Math.min(1-b/2,p)); l.cx=out?x:cl(x,l.bx||0); l.cy=out?y:cl(y,l.by||0); l.e.style.transform=`translate(${(l.cx*W).toFixed(1)}px,${(l.cy*W).toFixed(1)}px) translate(-50%,-50%) rotate(${((l.a||0)*57.3).toFixed(1)}deg)`; l.e.style.visibility=out?'hidden':''; }
      if(performance.now()>S.hold){ const h=n>0; cam.classList.toggle('got',h); if(tx.hidden!==h) tx.hidden=h; if(!h&&tx.textContent!==SC_OB) tx.textContent=SC_OB; } } requestAnimationFrame(tick); };
  // 言葉
  const words=async()=>{ const [s,sx]=lkCv(512,512), f=document.createElement('canvas'), fx=f.getContext('2d',{willReadFrequently:true}); let p=null, z=-1; while(ok()&&OCW!==false){ if(!OCR||!run()){ await scWait(150); continue; }
      const H=Math.min(1280,Math.max(512,Math.min(v.videoWidth,v.videoHeight)/SCZ.d&~1)), g=[...S.g], rs=z!==S.z||!p; z=S.z; if(f.width!==H) f.width=f.height=H; lkSq(v,0,0,1,f,fx); sx.drawImage(f,0,0,512,512); const a=fx.getImageData(0,0,H,H).data, b=sx.getImageData(0,0,512,512).data;
      const r=await ocAsk({type:'links',full:a,W:H,H,small:b,w:512,h:512,min:H*.02,ms:220,reset:rs,dx:rs?0:(g[0]-p[0])*H,dy:rs?0:(g[1]-p[1])*H},[a.buffer,b.buffer]); if(!ok()) return; if(!r||z!==S.z){ await scWait(50); continue; } p=g;
      const L=r.words.map(w=>({...w,n:w.k.length,c:w.h/H})).filter(w=>w.p>=.6&&!OCNO.has(w.k)&&w.n>=(w.c>=.08?1:/^[a-z0-9]+$/.test(w.k)?w.c>=.045?3:5:w.c>=.035?2:3)).sort((x,y)=>y.c*Math.min(y.n,8)*(1+y.f/14)-x.c*Math.min(x.n,8)*(1+x.f/14)).slice(0,LK_MAX);
      const Q=await Promise.all(L.map(w=>w.k in S_T?S_T[w.k]:ocAsk({type:'title',k:w.k}).then(t=>{ if(!t) return null; if(t.title===null) OCNO.add(w.k); return S_T[w.k]=t.title; }))); if(!ok()) return; if(z!==S.z||v.paused) continue; const on=new Set();
      L.forEach((w,i)=>{ const t=Q[i]; if(!t||on.has(t)) return; on.add(t); const q=w.q.map(([x,y])=>[x/H-g[0],y/H-g[1]]); S.put(t,{txt:1,w:w.w,k:w.k,q,x:(q[0][0]+q[2][0])/2,y:(q[0][1]+q[2][1])/2,a:w.v?w.t-Math.PI/2:w.t,v:w.v,h:w.c}); });
      for(const l of [...S.M.values()]) if(l.txt&&!on.has(l.t)&&++l.miss>(r.left?5:2)) S.del(l);
      await scWait(S.mv<2&&!r.left?250:20); } };
  // モノ
  const things=async()=>{ const [c,x]=lkCv(224,224); let k=0, R=0, still=0; while(ok()&&EYW!==false){ if(!EYR||!run()){ await scWait(150); k=0; continue; }
      const [X,Y,K]=LK_EYE[k], g=[...S.g], z=S.z; lkSq(v,X,Y,K,c,x); const e=await eyLook(c).catch(()=>null); if(!ok()) return; if(z!==S.z||v.paused){ k=0; continue; }
      if(e){ const m=!k&&emNear(e.v)[0], o=m&&m[0]>=EM_SAME?[m[1],wdGet()[m[1]]]:null, t=o?o[0]:e.c>=(k?LK_SURE:.4)?e.titles[0]:'';
        if(t){ const l=S.M.get(t), cx=X+K/2-g[0], cy=Y+K/2-g[1], wt=e.c/K/K, p=l&&l.R===R?l.wt:0; S.put(t,{w:o?o[1][0]:t.replace(/ \(.*$/,''),x:p?(l.x*p+cx*wt)/(p+wt):cx,y:p?(l.y*p+cy*wt)/(p+wt):cy,wt:p+wt,R,s:p?l.s:K,sx:p?l.sx:cx,sy:p?l.sy:cy,pr:o?o[1]:null}); } }
      if(++k===LK_EYE.length){ k=0; for(const l of [...S.M.values()]) if(!l.txt&&l.R<R-1) S.del(l); R++; still=S.mv<2?still+1:0; } await scWait(still>1?250:10); } };
  // 押す：指の近く（28px まで）の、いちばん近いリンク
  let hit=null; const at=(X,Y)=>{ const r=box.getBoundingClientRect(); let b=null, bd=28; for(const l of S.M.values()){ if(!l.on||l.e.style.visibility) continue; const x=X-r.left-l.cx*W, y=Y-r.top-l.cy*W, c=Math.cos(l.a||0), s=Math.sin(l.a||0), d=Math.hypot(Math.max(0,Math.abs(x*c+y*s)-l.bw/2),Math.max(0,Math.abs(-x*s+y*c)-l.bh/2)); if(d<bd){ bd=d; b=l; } } return b; };
  box.onpointerdown=e=>{ hit=at(e.clientX,e.clientY); }; box.onclick=e=>{ e.preventDefault(); const l=e.detail?hit:[...S.M.values()].find(l=>l.e===e.target.closest('.lk')); hit=null; if(l&&!v.paused) go(l); };
  tick(); words(); things(); return S; }
const S_T=Object.create(null);   // 言葉 → 記事名（引いたものをおぼえておく）
// 押したリンクのまわりの写真（図鑑と呼び出しの画面に使う）
function lkPic(k,l){ const g=k.g, H=k.c.width; if(l.txt) return ocPic(k.c,{W:1,q:l.q.map(([x,y])=>[x+g[0],y+g[1]])},H,H,0); const [c,x]=lkCv(512,512), cl=p=>Math.max(0,Math.min(1-l.s,p-l.s/2)); x.drawImage(k.c,cl(l.sx+g[0])*H,cl(l.sy+g[1])*H,H*l.s,H*l.s,0,0,512,512); return c; }
const lkAsk=async(l,c)=>{ if(l.txt) return scWord(l); if(l.pr) return {w:l.pr[0],title:l.t,k:l.t,proof:l.pr[3],shelf:l.pr[6]||'',alt:[]}; const r=await scAskAI(c,0,[l.t]); return r.off?{say:'今日はもう、挑めません\nまた明日、写してください'}:r; };
// 「撮る」を押したとき、まん中に大きく写っている言葉（字の高さが、画面の幅の4.5%以上）。なければモノを見分ける
function lkMid(){ const S=LKS; let b=null, bd=1; if(S) for(const l of S.M.values()){ if(!l.txt||l.h<.045) continue; const X=.5-l.x-S.g[0], Y=.5-l.y-S.g[1], t=l.v?l.a+Math.PI/2:l.a, c=Math.cos(t), s=Math.sin(t), w=Math.hypot(l.q[1][0]-l.q[0][0],l.q[1][1]-l.q[0][1]), d=Math.hypot(Math.max(0,Math.abs(X*c+Y*s)-w/2),Math.max(0,Math.abs(-X*s+Y*c)-l.h/2))/l.h; if(d<bd){ bd=d; b=l; } } return b; }
""")
rep("ocOn(); TXW=null; TXH=''; const el=$('#scan')", "ocOn(); LKS=null; const el=$('#scan')")
rep('<svg viewBox="0 0 1000 500" preserveAspectRatio="none" aria-hidden="true"></svg>', '<div class="lks"></div>')
cut("  $('#scan .sc-cam svg').innerHTML='';", "function scPinch(", "  if(LKS) LKS.clear(); }\n")
rep("ocLoop(v,my,tx,el.querySelector('.sc-cam svg'));", "lkStart(v,cam,tx,my,l=>shot(l));")
cut("  b.onclick=async()=>{ if(b.disabled) return;", "async function scShot(f){", r"""  // l：押したリンク。なければ「撮る」
  async function shot(l){ if(b.disabled) return; b.disabled=true; scAudio(); v.pause(); const W=l?null:lkMid(), k=LKS.best(l||W), sq=scSq(k.c,k.c.width,k.c.width); let c=l||W?lkPic(k,l||W):sq; tx.hidden=false; LKS.hold=1e15; if(l){ l.e.classList.add('hit'); cam.classList.add('lkgo'); tx.textContent=l.w; loadTitle(l.t).catch(()=>{}); } else { cam.classList.add('on'); tx.textContent=W?W.w:'見分けています…'; }
    const r=l?await lkAsk(l,c):W?await scRead(W,sq):await scName(c); if(r.sq) c=sq; if(my!==SCT) return; cam.classList.remove('on');
    if(r.say){ if(r.off){ scStop(); scIdle(r.say); return; } tx.innerHTML=scEr(r.say); scBuzz(); } else { tx.textContent=r.w; if(await scPick({...r,pic:c,...(l?{fix:1}:{})},r.title,c,my)) return; }
    if(my!==SCT) return; cam.classList.remove('lkgo'); LKS.clear(); LKS.hold=tx.querySelector('.sc-er')?performance.now()+4000:0; v.play().catch(()=>{}); if(SCZ.d!==Math.max(1,SCZ.z/SCZ.n)) scZoomDraw(); b.disabled=false; }
  b.onclick=()=>shot(); }
""")
rep("if(!w.txt) emSave(t,w.v,w.fix);", "if(!w.txt&&w.v) emSave(t,w.v,w.fix);")
_i = s.rindex("\n</style>\n</head>"); s = s[:_i] + r"""
.sc-txt[hidden]{display:none}.lks{position:absolute;inset:0;z-index:2;overflow:hidden;cursor:pointer;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
.lk{position:absolute;left:0;top:0;color:#36c;text-decoration:none;font-weight:700;line-height:1.25;white-space:nowrap;opacity:0;transition:opacity .15s;will-change:transform;-webkit-touch-callout:none}
.lk b{display:block;padding:.08em .22em;border-radius:3px;background:#fff;text-decoration:underline;text-decoration-thickness:.09em;text-underline-offset:.14em}
.lk.v{writing-mode:vertical-rl}.lk.v b{text-underline-position:left;padding:.22em .08em}.lk.on{opacity:1}.lk.been{color:#6a60b0}.lk:focus-visible{outline:3px solid #ffe14d}
.sc-cam.lkgo .lk:not(.hit),.sc-cam.on .lk{opacity:0}.lk.hit b{background:#36c;color:#fff}
.sc-cam.live::before{content:'';position:absolute;left:0;right:0;z-index:1;top:0;height:3px;background:#ffe14d;box-shadow:0 0 14px 4px #ffe14d;animation:scan 1.1s ease-in-out infinite alternate}
.lk.new,.lk.hit{z-index:2}.lk.new::after,.lk.hit::after,.sc-cam.live:not(.got):not(.on)::after{content:'';position:absolute;--k:#ffe14d;--l:12px;--t:4px;background:linear-gradient(var(--k),var(--k)) 0 0/var(--l) var(--t),linear-gradient(var(--k),var(--k)) 0 0/var(--t) var(--l),linear-gradient(var(--k),var(--k)) 100% 0/var(--l) var(--t),linear-gradient(var(--k),var(--k)) 100% 0/var(--t) var(--l),linear-gradient(var(--k),var(--k)) 0 100%/var(--l) var(--t),linear-gradient(var(--k),var(--k)) 0 100%/var(--t) var(--l),linear-gradient(var(--k),var(--k)) 100% 100%/var(--l) var(--t),linear-gradient(var(--k),var(--k)) 100% 100%/var(--t) var(--l);background-repeat:no-repeat;pointer-events:none}
.sc-cam.live:not(.got):not(.on)::after{inset:7%;z-index:1;--l:34px;--t:5px;animation:scLock .5s ease-in-out infinite alternate}
.lk.new::after,.lk.hit::after{inset:-9px;filter:drop-shadow(0 0 5px #ffe14d)}.lk.new::after{animation:lkCatch 1.3s both}.lk.hit::after{animation:scLock .2s ease-in-out infinite alternate}
@keyframes lkCatch{0%{transform:scale(3.2);opacity:0}8%{opacity:1}20%{transform:scale(.88)}28%,44%,60%{transform:scale(1.1)}36%,52%,68%{transform:scale(.97)}80%{opacity:1}100%{transform:scale(1.15);opacity:0}}
.lk.new b{animation:lkPop .5s .16s cubic-bezier(.2,1.6,.4,1) both,lkGlow 1.1s .16s ease-out both}.lk.new::before{content:'';position:absolute;z-index:1;inset:-4px auto -4px 0;width:7px;border-radius:4px;background:#fff6c4;box-shadow:0 0 14px 6px #ffe14d;animation:lkRun .4s .16s ease-in-out both}.lk.new.v::before{inset:0 -4px auto -4px;width:auto;height:7px;animation-name:lkRunV}
@keyframes lkPop{0%{transform:scale(.4);opacity:0}40%{opacity:1}60%{transform:scale(1.28)}100%{transform:none}}@keyframes lkGlow{0%,25%{background:#ffe14d;box-shadow:0 0 22px 8px #ffe14d}100%{background:#fff;box-shadow:0 0 0 0 rgba(255,225,77,0)}}
@keyframes lkRun{0%{left:-6px;opacity:0}15%,85%{opacity:1}100%{left:100%;opacity:0}}@keyframes lkRunV{0%{top:-6px;opacity:0}15%,85%{opacity:1}100%{top:100%;opacity:0}}
@media (prefers-reduced-motion:reduce){.lk{transition:none}.lk.new b,.sc-cam.live::before,.sc-cam.live::after,.lk.hit::after{animation:none!important}.lk.new::before,.lk.new::after,.sc-cam.live::before{display:none}}
""" + s[_i + 1:]

# ---- 257. 「データの扱い」を今の遊び方に合わせる（2027-01-01）：カメラの入口の一言に説明へのリンクを足し、名前が公開されることを入れる所で知らせる
rep("写真を画像AIに送って調べることがあります</div>", "写真を画像AIに送って調べることがあります　<a href=\"privacy.html\" style=\"color:inherit;white-space:nowrap\">データの扱い</a></div>")
rep('placeholder="あなたの名前" aria-label="あなたの名前" value="${esc(nm)}"', 'placeholder="みんなに見える名前" aria-label="みんなに見える名前" value="${esc(nm)}"')
rep("入力は記事を探すためだけに使い、サーバーには送りません。", "入力は記事を探すためだけに使い、百科拳典のサーバーには送りません。出身地が一覧にないときだけ、日本語版Wikipediaで探します。")

# ---- 258. 消したものは残さず、画面に出さないものは送らない（2027-01-01）：①図鑑から消すと見た目の特徴も消す ②入れた名前を消せる ③今週のダークホースは、画面に出している版（PLiCy）だけが届ける
rep("wdPut(o); mnSave(mnGet()); wdDraw(); mnList().length?wdOpen():dl.close(); };", "wdPut(o); mnSave(mnGet()); emPut(Object.fromEntries(Object.entries(emGet()).filter(e=>o[e[0]]))); wdDraw(); mnList().length?wdOpen():dl.close(); };")
rep("lsJ('hk-wl',{}); mnSave({});", "lsJ('hk-wl',{}); mnSave({}); emPut({});")
rep("function dhSend(w,l){ if(!API||NOSTAT) return Promise.resolve(null);", "function dhSend(w,l){ if(!API||NOSTAT||!window.HK_ORIGIN) return Promise.resolve(null);")
rep("""</span></button>`).join('')}</div>`; setTimeout(mrDraw,0);""", """</span></button>`).join('')}</div><div class="mrnm" id="mrnm" hidden></div>`; setTimeout(mrDraw,0);""")
rep("put('#mr3',+o.th||0); }", """put('#mr3',+o.th||0); let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){} const e=$('#mrnm'); if(!e) return; e.hidden=!nm; e.innerHTML=nm?`<span>王座に刻む名前<b>${esc(nm)}</b></span><button type="button" class="btn small">消す</button>`:'';
  if(nm) e.querySelector('button').onclick=()=>{ try{ localStorage.removeItem('hk-name'); }catch(_){} mrDraw(); }; }   // 消すと、次の挑戦からは名前なし""")
# 王座に刻んだ名前は、空にして送ると消える（サーバーでは「名無しの挑戦者」に戻る）
rep("v=$('#scnm').value.trim(); if(!v||b.disabled) return;", "v=$('#scnm').value.trim(), h=(()=>{ try{ return localStorage.getItem('hk-name')||''; }catch(_){ return ''; } })(); if(!v&&!h||b.disabled) return;")
rep("try{ localStorage.setItem('hk-name',x.name); }catch(_){} if(DAY&&DAY.champ.id===d.reign) DAY.champ.holder=x.name; f.hidden=true; m.textContent=`王座に「${x.name}」と刻んだ`;", "try{ if(v) localStorage.setItem('hk-name',x.name); else localStorage.removeItem('hk-name'); }catch(_){} mrDraw(); if(DAY&&DAY.champ.id===d.reign) DAY.champ.holder=x.name; f.hidden=true; m.textContent=v?`王座に「${x.name}」と刻んだ`:'名前を消した';")
_i = s.rindex("\n</style>\n</head>"); s = s[:_i] + "\n.mrnm{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:12px;font-size:13px;color:var(--muted)}.mrnm[hidden]{display:none}#mrnm b{margin-left:.7em;font:700 14px/1.4 var(--f-body);color:var(--ink);overflow-wrap:anywhere}" + s[_i:]

# ---- 260. よそのサイトの枠の中でカメラが使えないとき、本家へ案内する（2027-01-02。作者「つくげー、『カメラが許可されていません』と表示される」）
#   つくゲーの枠は allow="fullscreen; gamepad; autoplay"、sandbox に allow-popups なし（同日に公開ページで確認）。カメラも新しいタブも使えず、中からは直せない
#   ・HKB：カメラを止められた枠の中か。Chrome などは開いた時に分かる。iPhone の Safari は聞く道具がないので、カメラを頼んですぐ断られたら止められているとみなす
#   ・「カメラを開く」の代わりに「カメラで遊ぶ」を出し、押すと本家を新しいタブで開く。開けない枠では、本家のリンク（コピー）と、パソコンならQRコードを出す
#   ・カメラが許された枠と、枠の外では、今までどおり。PLiCy に載せた版（window.HK_ORIGIN）は259番の形のまま（.hkqr の見た目も259番と共通）
HKQ1 = 'M0 0h7v1h-7zM8 0h2v1h-2zM11 0h3v1h-3zM18 0h7v1h-7zM0 1h1v1h-1zM6 1h1v1h-1zM8 1h2v1h-2zM11 1h3v1h-3zM18 1h1v1h-1zM24 1h1v1h-1zM0 2h1v1h-1zM2 2h3v1h-3zM6 2h1v1h-1zM8 2h4v1h-4zM13 2h1v1h-1zM18 2h1v1h-1zM20 2h3v1h-3zM24 2h1v1h-1zM0 3h1v1h-1zM2 3h3v1h-3zM6 3h1v1h-1zM11 3h3v1h-3zM15 3h2v1h-2zM18 3h1v1h-1zM20 3h3v1h-3zM24 3h1v1h-1zM0 4h1v1h-1zM2 4h3v1h-3zM6 4h1v1h-1zM8 4h1v1h-1zM11 4h1v1h-1zM14 4h1v1h-1zM16 4h1v1h-1zM18 4h1v1h-1zM20 4h3v1h-3zM24 4h1v1h-1zM0 5h1v1h-1zM6 5h1v1h-1zM10 5h1v1h-1zM14 5h1v1h-1zM18 5h1v1h-1zM24 5h1v1h-1zM0 6h7v1h-7zM8 6h1v1h-1zM10 6h1v1h-1zM12 6h1v1h-1zM14 6h1v1h-1zM16 6h1v1h-1zM18 6h7v1h-7zM10 7h1v1h-1zM13 7h1v1h-1zM16 7h1v1h-1zM0 8h1v1h-1zM3 8h6v1h-6zM11 8h1v1h-1zM14 8h4v1h-4zM20 8h1v1h-1zM22 8h3v1h-3zM0 9h1v1h-1zM2 9h1v1h-1zM4 9h1v1h-1zM7 9h3v1h-3zM12 9h4v1h-4zM17 9h1v1h-1zM19 9h5v1h-5zM0 10h1v1h-1zM2 10h2v1h-2zM6 10h4v1h-4zM11 10h1v1h-1zM13 10h1v1h-1zM15 10h3v1h-3zM20 10h2v1h-2zM24 10h1v1h-1zM0 11h2v1h-2zM3 11h1v1h-1zM7 11h3v1h-3zM12 11h1v1h-1zM15 11h2v1h-2zM18 11h1v1h-1zM20 11h5v1h-5zM0 12h1v1h-1zM4 12h1v1h-1zM6 12h1v1h-1zM9 12h1v1h-1zM11 12h2v1h-2zM14 12h1v1h-1zM16 12h1v1h-1zM18 12h2v1h-2zM24 12h1v1h-1zM0 13h2v1h-2zM3 13h2v1h-2zM10 13h1v1h-1zM12 13h1v1h-1zM14 13h3v1h-3zM20 13h1v1h-1zM23 13h1v1h-1zM0 14h3v1h-3zM4 14h3v1h-3zM9 14h2v1h-2zM12 14h1v1h-1zM14 14h2v1h-2zM18 14h1v1h-1zM20 14h5v1h-5zM0 15h1v1h-1zM2 15h1v1h-1zM4 15h2v1h-2zM9 15h2v1h-2zM12 15h1v1h-1zM14 15h1v1h-1zM16 15h4v1h-4zM21 15h2v1h-2zM24 15h1v1h-1zM0 16h1v1h-1zM2 16h1v1h-1zM4 16h4v1h-4zM9 16h1v1h-1zM11 16h3v1h-3zM15 16h6v1h-6zM22 16h2v1h-2zM8 17h1v1h-1zM10 17h3v1h-3zM16 17h1v1h-1zM20 17h1v1h-1zM22 17h2v1h-2zM0 18h7v1h-7zM8 18h1v1h-1zM10 18h2v1h-2zM14 18h1v1h-1zM16 18h1v1h-1zM18 18h1v1h-1zM20 18h1v1h-1zM24 18h1v1h-1zM0 19h1v1h-1zM6 19h1v1h-1zM8 19h1v1h-1zM11 19h1v1h-1zM13 19h1v1h-1zM15 19h2v1h-2zM20 19h1v1h-1zM23 19h2v1h-2zM0 20h1v1h-1zM2 20h3v1h-3zM6 20h1v1h-1zM8 20h1v1h-1zM11 20h2v1h-2zM14 20h7v1h-7zM0 21h1v1h-1zM2 21h3v1h-3zM6 21h1v1h-1zM8 21h1v1h-1zM10 21h6v1h-6zM17 21h2v1h-2zM23 21h2v1h-2zM0 22h1v1h-1zM2 22h3v1h-3zM6 22h1v1h-1zM9 22h3v1h-3zM13 22h1v1h-1zM15 22h3v1h-3zM20 22h5v1h-5zM0 23h1v1h-1zM6 23h1v1h-1zM10 23h2v1h-2zM14 23h1v1h-1zM17 23h1v1h-1zM19 23h2v1h-2zM22 23h3v1h-3zM0 24h7v1h-7zM8 24h1v1h-1zM12 24h1v1h-1zM16 24h1v1h-1zM21 24h1v1h-1zM24 24h1v1h-1z'   # https://hyakkakenten.com/（segno で作った、訂正レベル M）
rep('<button type="button" class="btn big" id="scopen">カメラを開く</button><button type="button" class="btn" id="scbw">', '<div id="hkout"><button type="button" class="btn big" id="scopen">${HKB?\'カメラで遊ぶ\':\'カメラを開く\'}</button></div><button type="button" class="btn" id="scbw">')
rep("$('#scopen').onclick=()=>scSee(); $('#scbw')", "$('#scopen').onclick=()=>HKB?hkOut():scSee(); $('#scbw')")
rep("async function scSee(){ scAudio();", r"""// よそのサイトの枠の中（HKFR）と、そこでカメラを止められているか（HKB）。HKPP：許可を聞く道具（iPhone の Safari にはない）
const HKFR=!window.HK_ORIGIN&&window.top!==window, HKPP=document.permissionsPolicy||document.featurePolicy;
let HKB=HKFR&&!!HKPP&&!HKPP.allowsFeature('camera');
// 本家を新しいタブで開く。開けない枠なら、本家へ行く道をその場に出す
function hkOut(){ const u=location.origin+'/'+(NOSTAT?'?nostat=1':''); let w=null; try{ w=window.open(u,'_blank'); }catch(_){} if(w){ try{ w.opener=null; }catch(_){} return; }
  const el=$('#hkout'); let tk=false; try{ tk=[...location.ancestorOrigins].some(o=>/\/\/(www\.)?tsukuge\.com(:\d+)?$/.test(o)); }catch(_){}
  el.innerHTML=`<div class="hkqr">${matchMedia('(pointer: coarse)').matches?'':'<svg viewBox="-3 -3 31 31" role="img" aria-label="スマホで開くQRコード"><path d="M-3-3h31v31h-31z" fill="#fff"/><path d="@@QP@@"/></svg>'}<div><b>${tk?'このページの「別のタブで遊ぶ」から、カメラで遊べます':'ブラウザで開くと、カメラで遊べます'}</b><a href="${u}" target="_blank" rel="noopener">${location.host}</a></div></div><button type="button" class="btn big" id="hkcp">リンクをコピー</button>`;
  const a=el.querySelector('a'), b=$('#hkcp'); a.onclick=e=>{ e.preventDefault(); e.stopPropagation(); b.click(); };
  b.onclick=async()=>{ let ok=false; try{ await navigator.clipboard.writeText(u); ok=true; }catch(_){ try{ const t=document.createElement('textarea'); t.value=u; t.readOnly=true; t.style.cssText='position:fixed;top:0;left:0;opacity:0'; document.body.append(t); t.select(); ok=document.execCommand('copy'); t.remove(); }catch(_){} }
    b.textContent=ok?'コピーしました':'コピーできませんでした'; el.querySelector('b').textContent=ok?'アドレス欄に貼り付けて開く':'ブラウザで、このアドレスを開く'; };
  el.scrollIntoView({block:'center'}); }
async function scSee(){ if(HKB){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return; } const t0=performance.now(); scAudio();""".replace('@@QP@@', HKQ1))
rep("catch(e){ if(my!==SCT) return; scStop(); scIdle(", "catch(e){ if(my!==SCT) return; scStop(); if(HKFR&&!HKPP&&(e.message==='none'||e.name==='NotAllowedError'&&performance.now()-t0<800)){ HKB=true; scIdle(); hkOut(); return; } scIdle(")
_i = s.rindex("\n</style>\n</head>"); s = s[:_i] + r"""
#hkout{display:contents}#hkout .hkqr{margin-bottom:0}.hkqr b{word-break:auto-phrase;text-wrap:balance}.hkqr a{display:block;color:inherit;margin-top:6px;overflow-wrap:anywhere}
""" + s[_i + 1:]

# ---- 261. 王座を奪った瞬間を、ド派手な戴冠式にする（2027-01-02。作者「王座奪還時の演出が若干チープだからもう少しド派手にしたい」）
#   ・前の形は「王座」の2文字が主役で、勝ったものは小さな札だけ、後半は止まって見えた。主役を、勝ったもの（写真と名前）に替える
#   ・約7.4秒：①王冠をかぶった前の王者の名前を打ち砕く（〜1.7秒） ②暗闇の空で王冠が光を集め、影だけの挑戦者が現れる（〜2.9秒） ③王冠が落ちて稲妻。「新」「王」「者」→ 名前 → 花火の大連発。押せばいつでも終わる
#   ・大きさは --u（画面の幅と高さの小さいほうで決まる）で数え、低い画面や横向きでも1枚に収める。画面全体の白い光は1秒に3回までにする（点滅の刺激を避ける）
cut(".fell{position:fixed;inset:0;", ".sc-er{display:flex;gap:12px;", r""".fell{--u:min(1vw,.53vh);position:fixed;inset:0;z-index:62;overflow:hidden;cursor:pointer;touch-action:none;background:#0b0408;color:#fff;animation:fellOut .4s 7s ease-in both}
.fell .fst,.fell .fst>*{position:absolute;inset:0}.fell .fst{animation:fellSh .5s 1.5s linear both,fellSh .6s 2.92s linear,fellSh2 .17s 3.27s linear,fellSh2 .17s 3.45s linear,fellSh2 .3s 3.63s linear,fellSh .4s 4.42s linear}
.fell .fst>:is(.fbk,.fiv,.fng,.fwin,.fdk){inset:-30px}.fell canvas{width:100%;height:100%;pointer-events:none}
.fell .fbk{background:radial-gradient(circle at 50% 50%,#a3131f 0,#4a0710 38%,#0b0408 78%);animation:fellIn .2s both}
.fell .fnm{display:flex;align-items:center;justify-content:center;text-align:center;font-family:var(--f-display);line-height:1.12;white-space:nowrap;animation:fellNmIn .22s cubic-bezier(.5,0,.8,.6) both,fellHide .01s 1.5s forwards}
.fell .fnm span{display:block;text-shadow:0 0 26px rgba(255,60,40,.9);animation:fellTr .07s .3s linear 18 alternate,fellInk .2s 1.32s steps(1) forwards}
.fell .fiv{background:#fff;opacity:0;animation:fellIv .16s 1.32s steps(1) forwards}
.fell .fng{background:radial-gradient(circle at 50% 30%,#2b2350 0,#0d0a1e 45%,#030208 90%);animation:fellIn .3s 1.6s both}
.fell .fwin{background:radial-gradient(circle at 50% 42%,#fff2a8 0,#ffc21a 13%,#f0680c 34%,#a5121c 62%,#35040f 100%);animation:fellIn .06s 2.9s both}
.fell .ffl{background:#fff;opacity:0;animation:inFlash .45s 1.5s ease-out forwards,inFlash .6s 2.9s ease-out forwards}
.fell .fbox{display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:var(--f-display);text-align:center;line-height:1.1;white-space:nowrap}
.fell .fko{display:flex;font-size:calc(var(--u)*29);line-height:1;transform:rotate(-4deg)}
.fell .fko b{position:relative;font-weight:400;color:#3a0206;-webkit-text-stroke:calc(var(--u)*4) #3a0206;text-shadow:0 calc(var(--u)*2.2) 0 #3a0206;animation:fellKo .2s 3.07s cubic-bezier(.5,0,.8,.6) both}.fell .fko b+b{animation-delay:3.25s}.fell .fko b+b+b{animation-delay:3.43s}
.fell .fko b::after{content:attr(data-c);position:absolute;inset:0;-webkit-text-stroke:0;text-shadow:none;color:transparent;background:linear-gradient(100deg,transparent 42%,#fff 50%,transparent 58%) 130% 0/300% 100% no-repeat,linear-gradient(#fffbd6 8%,#ffe14d 42%,#f59a00 58%,#ffd84a 92%);-webkit-background-clip:text;background-clip:text;animation:fellShn .7s 4.7s ease-in-out 2 both}
.fell .fcr{width:calc(var(--u)*40);height:calc(var(--u)*27);margin:calc(var(--u)*3) 0 calc(var(--u)*-5);position:relative;z-index:1;animation:fellCr 2.95s linear both,fellBnc .4s 2.95s ease-out}.fell .fcr svg{display:block;width:100%;height:100%;overflow:visible}
.fell .fph{position:relative;animation:fellUp 1s 1.85s cubic-bezier(.2,.8,.3,1) both,fellHit .45s 2.92s ease-out}
.fell .fdk{background:radial-gradient(circle at 50% 44%,transparent 0,transparent 24%,rgba(48,4,40,.62) 52%,rgba(8,2,24,.94) 100%);animation:fellIn .5s 4.4s both}
.fell .fph .ph{display:block;width:calc(var(--u)*48);height:calc(var(--u)*48);box-sizing:border-box;border:calc(var(--u)*1.6) solid #ffe14d;border-radius:calc(var(--u)*4);overflow:hidden;background:#fff;box-shadow:0 0 0 calc(var(--u)*1) #3a0206,0 0 calc(var(--u)*14) calc(var(--u)*5) rgba(255,236,130,.85);animation:fellDk 2.9s steps(1) both}.fell .fph .ph>*{animation:fellDm 2.9s steps(1) both}
.fell .fph img{display:block;width:100%;height:100%;object-fit:cover}.fell .fph i{display:flex;height:100%;align-items:center;justify-content:center;font-style:normal;font-size:calc(var(--u)*30);color:#111}
.fell .fwn{margin-top:calc(var(--u)*4)}.fell .fwn span{display:inline-block;white-space:pre;color:#fff;-webkit-text-stroke:calc(var(--u)*3.4) #b3000f;paint-order:stroke fill;text-shadow:0 calc(var(--u)*1.6) 0 #3a0206;animation:fellKo .2s cubic-bezier(.5,0,.8,.6) both}
.fell .fby{max-width:92vw;box-sizing:border-box;margin-top:calc(var(--u)*3.5);padding:calc(var(--u)*1.2) calc(var(--u)*5);background:#111;color:#ffe14d;border-radius:calc(var(--u)*1.5);font-family:inherit;font-size:max(13px,calc(var(--u)*4.8));line-height:1.4;white-space:normal;overflow-wrap:anywhere;animation:fellPop .3s 4.6s cubic-bezier(.3,1.7,.5,1) both}
@keyframes fellOut{to{opacity:0}}@keyframes fellHide{to{opacity:0}}@keyframes fellIn{from{opacity:0}to{opacity:1}}
@keyframes fellNmIn{from{transform:scale(3.4);opacity:0}to{transform:none;opacity:1}}
@keyframes fellTr{from{transform:translate(-3px,2px)}to{transform:translate(3px,-2px)}}
@keyframes fellInk{from,to{color:#111;text-shadow:none}}@keyframes fellIv{0%{opacity:1}100%{opacity:0}}
@keyframes fellSh{0%,100%{transform:none}10%{transform:translate(-18px,12px) rotate(-1deg)}25%{transform:translate(16px,-14px) rotate(1deg)}40%{transform:translate(-13px,-9px)}55%{transform:translate(11px,9px)}70%{transform:translate(-7px,5px)}85%{transform:translate(4px,-3px)}}
@keyframes fellSh2{0%,100%{transform:none}25%{transform:translate(0,16px)}55%{transform:translate(0,-9px)}80%{transform:translate(0,4px)}}
@keyframes fellKo{from{transform:translateY(-6vh) scale(5);opacity:0}50%{opacity:1}to{transform:none}}
@keyframes fellShn{from{background-position:130% 0,0 0}to{background-position:-30% 0,0 0}}
@keyframes fellCr{0%{transform:translateY(calc(var(--cy) - 30vh));opacity:0}7%,50.8%{transform:translateY(var(--cy));opacity:1}51%{transform:translateY(var(--cy));animation-timing-function:cubic-bezier(.1,.7,.4,1)}68%{transform:translateY(var(--ct)) rotate(720deg) scale(1.25);animation-timing-function:ease-in-out}92%{transform:translateY(var(--ct)) rotate(720deg) scale(1.5);animation-timing-function:cubic-bezier(.7,0,1,.6)}100%{transform:rotate(720deg);opacity:1}}
@keyframes fellBnc{0%{transform:scale(1.3,.6)}35%{transform:translateY(calc(var(--u)*-7)) scale(.94,1.1) rotate(-5deg)}70%{transform:scale(1.08,.9)}100%{transform:none}}
@keyframes fellUp{from{transform:translateY(105vh)}to{transform:none}}@keyframes fellHit{0%{transform:scale(1.35,.8)}40%{transform:scale(.94,1.06)}100%{transform:none}}
@keyframes fellDk{from{background:#0a0818;border-color:#ffe9a0;box-shadow:0 0 calc(var(--u)*9) calc(var(--u)*2) rgba(255,214,110,.6)}}@keyframes fellDm{from{filter:brightness(.3)}}
@keyframes fellPop{from{transform:scale(0) rotate(-14deg)}to{transform:none}}
@media (prefers-reduced-motion:reduce){.fell *,.fell *::after{animation:none!important}.fell .fst>:is(.fnm,.fiv,.fng,.ffl,canvas){display:none}}
""")
cut("function scFell(L){", "function scEnd(L){", r"""const FCROWN='<svg viewBox="0 0 120 80"><defs><linearGradient id="fcg" x2="0" y2="1"><stop offset="0" stop-color="#fff6b0"/><stop offset=".45" stop-color="#ffcf1f"/><stop offset="1" stop-color="#e08600"/></linearGradient></defs><g stroke="#3a0206" stroke-width="5" stroke-linejoin="round"><path fill="url(#fcg)" d="M14 66 6 22l27 18L60 8l27 32 27-18-8 44z"/><rect x="12" y="60" width="96" height="15" rx="4" fill="url(#fcg)"/><circle cx="6" cy="19" r="6" fill="#ff3b5c"/><circle cx="60" cy="8" r="7.5" fill="#ff3b5c"/><circle cx="114" cy="19" r="6" fill="#ff3b5c"/></g><path fill="#e3122b" stroke="#3a0206" stroke-width="3" d="m60 36 9 11-9 11-9-11z"/><g fill="#2a6bff" stroke="#3a0206" stroke-width="2"><circle cx="33" cy="67.5" r="4"/><circle cx="87" cy="67.5" r="4"/></g><circle cx="60" cy="67.5" r="4" fill="#18c26b" stroke="#3a0206" stroke-width="2"/></svg>';
function scFell(L){ fellGone(); let still=false; try{ still=matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  const N=fellNm(L.foe), wid=n=>Math.max(...n.map(x=>x.length)), fs=`min(${Math.floor(88/wid(N))}vw,96px)`, sc=[...L.name].map((c,k)=>c===' '?k:-1).filter(k=>k>0).sort((x,y)=>Math.abs(x-L.name.length/2)-Math.abs(y-L.name.length/2))[0], M=L.name.length>6&&sc?[L.name.slice(0,sc),L.name.slice(sc+1)]:fellNm(L.name), ms=Math.min(M.length>1?19:25,90/wid(M)).toFixed(1), hit=[.5,.72,.94], dl=Math.min(.09,.45/L.name.length), no=L.d&&L.d.reign&&L.d.reignNo?L.d.reignNo+1:0; let j=0;
  const e=document.createElement('div'); e.className='fell'; e.setAttribute('aria-hidden','true');
  e.innerHTML=`<div class="fst"><div class="fbk"></div><div class="fiv"></div><div class="fnm" style="font-size:${fs}"><span>${N.map(esc).join('<br>')}</span></div><div class="fng"></div><div class="fwin"></div><div class="fdk"></div><canvas></canvas><div class="fbox"><div class="fko">${[...'新王者'].map(c=>`<b data-c="${c}">${c}</b>`).join('')}</div><div class="fcr">${FCROWN}</div><div class="fph">${mnPic(mnGet(),L.t,L.name)}</div><div class="fwn" style="font-size:calc(var(--u)*${ms})">${M.map(x=>[...x].map(c=>`<span style="animation-delay:${(3.92+dl*j++).toFixed(2)}s">${esc(c)}</span>`).join('')).join('<br>')}</div><div class="fby">${no>1?no+'代目　':''}${esc(L.foe)}を倒した</div></div><canvas></canvas><div class="ffl"></div></div>`;
  let mute=()=>{}; const end=()=>{ clearTimeout(T); mute(); e.remove(); }, T=setTimeout(end,still?5000:7400); e.onclick=end; document.body.append(e); if(still) return;
  // 王冠の動く先：はじめは前の王者の名前の上、つぎに空の上のほう（どちらも、最後に載る場所からのずれ）
  const cr=e.querySelector('.fcr'), y0=cr.offsetTop+cr.offsetHeight/2, nh=e.querySelector('.fnm span').offsetHeight, H=innerHeight; cr.style.setProperty('--cy',Math.round(H/2-nh/2-cr.offsetHeight*.55-y0)+'px'); cr.style.setProperty('--ct',Math.round(H*.2-y0)+'px');
  mute=fellSnd(hit); try{ fellFx(e,N,hit,y0); }catch(_){} try{ navigator.vibrate&&navigator.vibrate([0,450,40,90,40,90,40,550,300,1000,40,300,40,90,90,90,90,160,200,420,80,60,200,60,300,60]); }catch(_){} }
/* 戴冠の粒：位置は生まれてからの時間だけで決めるので、コマが落ちても流れはずれない。A＝文字の後ろ、B＝文字の前 */
function fellFx(e,N,hit,hy){ const [A,B]=e.querySelectorAll('canvas'), W=innerWidth, H=innerHeight, D=Math.min(2,window.devicePixelRatio||1), a=A.getContext('2d'), b=B.getContext('2d'), R=(x,y)=>x+Math.random()*(y-x), cx=W/2, cy=H/2, M=Math.max(W,H), U=Math.min(W/100,H*.0053), TAU=Math.PI*2, ct=H*.2;
  for(const c of [A,B]){ c.width=Math.round(W*D); c.height=Math.round(H*D); }
  const P=[], Q=[], C=[], rings=[], cuts=[], glow=[], HOT=['#fff','#ffe14d','#ffb300','#ff5a1f'], GOLD=['#fff','#fff3a0','#ffd400','#ffae00'], TAPE=['#ffd600','#ff3b5c','#2a6bff','#18c26b','#ff8a00','#fff'], FW=[['#ff4d6d','#ffd1da'],['#4da3ff','#d9ecff'],['#ffd400','#fff'],['#3ddc84','#dcffe9'],['#c77dff','#f3e3ff']];
  const burst=(t,x,y,n,v,K,life,g=500)=>{ for(let k=0;k<n;k++){ const r=R(0,TAU), s=v*R(.25,1); P.push({t,x,y,vx:Math.cos(r)*s,vy:Math.sin(r)*s,g,l:life*R(.6,1),w:R(2,5),c:K[k%K.length]}); } };
  hit.forEach((t,k)=>{ cuts.push({t,r:k*2.1+.5}); burst(t,cx+R(-60,60),cy+R(-30,30),26,680,HOT,.5); });
  burst(1.33,cx,cy,40,900,HOT,.5); burst(1.5,cx,cy,150,1500,HOT,1.1,700); for(const [t,w] of [[1.5,34],[1.58,20]]) rings.push({t,x:cx,y:cy,w,s:M*1.1,c:'#fff'});
  // 暗闇：まわりの光が王冠へ吸い込まれる
  for(let k=0;k<130;k++){ const t=R(1.75,2.6); C.push({t,l:Math.min(.6,2.76-t),r:R(0,TAU),d:R(.3,.75)*M,w:R(1.5,4),c:GOLD[k%4]}); }
  // 戴冠：稲妻と金の大爆発
  burst(2.92,cx,hy,230,1900,GOLD,1.5,650); burst(2.92,cx,hy,60,900,HOT,1,300); for(const [t,w] of [[2.92,44],[3,26],[3.12,14]]) rings.push({t,x:cx,y:hy,w,s:M*1.2,c:'#fff3a0'}); glow.push({t:2.92,x:cx,y:hy,s:M*.9,l:.7});
  const bolts=[-.3,-.1,.14,.34].map(q=>{ const o=[[cx+W*q*1.6,-20]], n=9; for(let k=1;k<n;k++){ const u=k/n; o.push([cx+W*q*1.6*(1-u)+R(-26,26),-20+(hy+20)*u+R(-10,10)]); } o.push([cx,hy]); return o; });
  const fko=e.querySelector('.fko'), ky=fko.offsetTop+fko.offsetHeight/2, bs=fko.offsetWidth/3; [3.26,3.44,3.62].forEach((t,k)=>{ const x=cx+bs*(k-1); burst(t,x,ky,40,950,HOT,.6); rings.push({t,x,y:ky,w:14,s:M*.4,c:'#fff'}); });
  const fw=e.querySelector('.fwn'), ny=fw.offsetTop+fw.offsetHeight/2; burst(4.42,cx,ny,110,1400,GOLD,.9); rings.push({t:4.42,x:cx,y:ny,w:30,s:M,c:'#fff3a0'});
  // 左右の足元から噴き上がる金の火柱
  for(let k=0;k<460;k++){ const s=k%2?1:-1, r=-Math.PI/2-s*R(.02,.34); P.push({t:R(2.95,6.5),x:s<0?W*.04:W*.96,y:H+10,vx:Math.cos(r)*R(.9,1)*H*1.25,vy:Math.sin(r)*R(.55,1)*H*1.9,g:H*.9,l:R(.6,1.1),w:R(1.5,3.5),c:GOLD[k%4]}); }
  // 打ち上げ花火：だんだん間を詰めて、最後は大連発
  [[3.75,.16,.2],[4.1,.85,.15],[4.55,.5,.1],[4.8,.13,.5],[4.95,.88,.46],[5.15,.28,.14],[5.3,.74,.2],[5.45,.1,.3],[5.55,.92,.32],[5.7,.5,.07],[5.8,.2,.72],[5.88,.82,.7],[6,.34,.24],[6.06,.68,.12]].forEach(([t,x,y],k)=>{ const [c,d]=FW[k%5], big=k>=8?1.45:1.1, n=60; glow.push({t,x:W*x,y:H*y,s:M*.24*big,l:.45});
    for(let j=0;j<n;j++){ const r=j*TAU/n*(j%2?1:1.01), s=(j%2?M*1.05:M*.6)*big*R(.94,1.04); P.push({t,x:W*x,y:H*y,vx:Math.cos(r)*s,vy:Math.sin(r)*s,g:150,l:R(.85,1.3),w:j%2?5:4,c:j%2?c:d,fw:1}); } });
  for(let k=0;k<230;k++) Q.push({t:R(3,6),x:R(-.05,1.05)*W,v:R(300,560),w:R(7,13),h:R(12,21),p:R(0,TAU),q:R(5,11),s:R(14,46),o:k%3===0,f:k%5===0,c:TAPE[k%6]});
  for(const L of [P,Q,C]) L.sort(()=>Math.random()-.5);   // 間引いても色が偏らないように混ぜる
  const gs=document.createElement('canvas'); gs.width=gs.height=128; { const g=gs.getContext('2d'), q=g.createRadialGradient(64,64,0,64,64,64); q.addColorStop(0,'rgba(255,250,210,1)'); q.addColorStop(.25,'rgba(255,214,90,.55)'); q.addColorStop(1,'rgba(255,150,0,0)'); g.fillStyle=q; g.fillRect(0,0,128,128); }
  // 前の王者の名前を、三角のかけらに切り分ける
  const S=[], sp=e.querySelector('.fnm span'), px=parseFloat(getComputedStyle(sp).fontSize)||48, lh=px*1.12, bw=Math.min(W,sp.offsetWidth+px*.4), bh=lh*N.length+px*.2, bx=cx-bw/2, by=cy-bh/2, src=document.createElement('canvas');
  src.width=Math.ceil(bw*D); src.height=Math.ceil(bh*D); { const c=src.getContext('2d'); c.scale(D,D); c.font=`400 ${px}px ${getComputedStyle(sp).fontFamily}`; c.textAlign='center'; c.textBaseline='middle'; c.fillStyle='#fff'; N.forEach((x,k)=>c.fillText(x,bw/2,px*.1+lh*(k+.5))); }
  { const nx=8, ny=N.length*2, pt=[]; for(let j=0;j<=ny;j++) for(let i=0;i<=nx;i++) pt.push([bw*(i+(i%nx?R(-.35,.35):0))/nx,bh*(j+(j%ny?R(-.35,.35):0))/ny]);
    const tri=(...v)=>{ const x0=Math.min(...v.map(p=>p[0])), y0=Math.min(...v.map(p=>p[1])), w=Math.max(...v.map(p=>p[0]))-x0, h=Math.max(...v.map(p=>p[1]))-y0, c=document.createElement('canvas'); c.width=Math.max(1,Math.ceil(w*D)); c.height=Math.max(1,Math.ceil(h*D));
      const q=c.getContext('2d'); q.beginPath(); v.forEach((p,k)=>q[k?'lineTo':'moveTo']((p[0]-x0)*D,(p[1]-y0)*D)); q.closePath(); q.clip(); q.fillStyle='rgba(255,90,40,.28)'; q.fillRect(0,0,c.width,c.height); q.drawImage(src,-x0*D,-y0*D);
      const x=bx+x0+w/2, y=by+y0+h/2, r=Math.atan2(y-cy,x-cx)+R(-.4,.4), s=R(350,1250); S.push({c,w,h,x,y,vx:Math.cos(r)*s,vy:Math.sin(r)*s-R(100,420),q:R(-9,9),z:R(.4,2.4)}); };
    for(let j=0;j<ny;j++) for(let i=0;i<nx;i++){ const k=j*(nx+1)+i, p=pt[k], q=pt[k+1], r=pt[k+nx+1], u=pt[k+nx+2]; if((i+j)%2){ tri(p,q,r); tri(q,u,r); } else { tri(p,q,u); tri(p,u,r); } } }
  const spr=(c,x,y,r,al)=>{ c.globalAlpha=al; c.drawImage(gs,x-r,y-r,r*2,r*2); c.globalAlpha=1; };
  let t0=0, last=0, slow=0, step=1;
  const draw=now=>{ if(!e.isConnected) return; if(!t0) t0=now; const t=(now-t0)/1000; if(last&&now-last>34&&step<4&&++slow>8){ step*=2; slow=0; } last=now; requestAnimationFrame(draw);
    for(const c of [a,b]){ c.setTransform(D,0,0,D,0,0); c.globalCompositeOperation='source-over'; c.globalAlpha=1; c.lineCap='round'; c.clearRect(0,0,W,H); }
    if(t<1.5){ a.strokeStyle=t>1.32&&t<1.48?'rgba(0,0,0,.75)':'rgba(255,255,255,.5)'; a.lineWidth=t>1.32?4:2; a.beginPath(); for(let k=0;k<26;k+=step){ const r=R(0,TAU), d=M*R(.32,.5); a.moveTo(cx+Math.cos(r)*d,cy+Math.sin(r)*d); a.lineTo(cx+Math.cos(r)*M,cy+Math.sin(r)*M); } a.stroke();   // 集中線
      for(const c of cuts){ const u=(t-c.t)/.22; if(u<0||u>1) continue; b.save(); b.translate(cx,cy); b.rotate(c.r); const l=M*.75*Math.min(1,u*3), w=13*(1-u); b.fillStyle='#fff'; b.beginPath(); b.moveTo(-l,0); b.lineTo(0,-w); b.lineTo(l,0); b.lineTo(0,w); b.fill(); b.restore(); } }
    if(t>=1.5&&t<3) for(const s of S){ const u=t-1.5, k=1+s.z*u, x=s.x+s.vx*u, y=s.y+s.vy*u+520*u*u; if(y>H+200||x<-200||x>W+200) continue; a.save(); a.translate(x,y); a.rotate(s.q*u); a.scale(k*Math.cos(s.q*u*.8),k); a.drawImage(s.c,-s.w/2,-s.h/2,s.w,s.h); a.restore(); }
    a.globalCompositeOperation='lighter';
    if(t>1.8&&t<2.92){ const u=Math.min(1,(t-1.8)/.9), g=a.createLinearGradient(0,0,0,H); g.addColorStop(0,`rgba(255,236,150,${.75*u})`); g.addColorStop(1,'rgba(255,190,60,0)'); a.fillStyle=g; a.beginPath(); a.moveTo(cx-U*8,-5); a.lineTo(cx+U*8,-5); a.lineTo(cx+U*34*u,H); a.lineTo(cx-U*34*u,H); a.fill();   // 天からの光
      spr(a,cx,ct,U*(24+44*u+5*Math.sin(t*50)),.5+.5*u); for(let i=0;i<C.length;i+=step){ const c=C[i], v=(t-c.t)/c.l; if(v<0||v>1) continue; const d=c.d*(1-v*v), d1=d+c.d*.16*v; a.strokeStyle=c.c; a.globalAlpha=Math.min(1,v*3); a.lineWidth=c.w; a.beginPath(); a.moveTo(cx+Math.cos(c.r)*d1,ct+Math.sin(c.r)*d1); a.lineTo(cx+Math.cos(c.r)*d,ct+Math.sin(c.r)*d); a.stroke(); } a.globalAlpha=1; }
    if(t>2.9){ const v=Math.min(1,(t-2.9)*5), py=H*.42; a.save(); a.translate(cx,py); for(const [n,sp,al] of [[14,.3,.3],[9,-.5,.2]]){ const g=a.createRadialGradient(0,0,0,0,0,M*.9); g.addColorStop(0,`rgba(255,240,150,${al*v*1.6})`); g.addColorStop(1,`rgba(255,170,30,${al*v*.5})`); a.fillStyle=g; a.beginPath(); for(let k=0;k<n;k++){ const r=t*sp+k*TAU/n, d=Math.PI/n*.5; a.moveTo(0,0); a.lineTo(Math.cos(r-d)*M*1.2,Math.sin(r-d)*M*1.2); a.lineTo(Math.cos(r+d)*M*1.2,Math.sin(r+d)*M*1.2); } a.fill(); } a.restore(); }
    for(const g of glow){ const u=(t-g.t)/g.l; if(u>=0&&u<1) spr(a,g.x,g.y,g.s*(.5+.5*u),(1-u)**2); }
    for(const r of rings){ const u=(t-r.t)/.6; if(u<0||u>=1) continue; const z=1-(1-u)**3; a.globalAlpha=1-u; a.strokeStyle=r.c; a.lineWidth=r.w*(1-u)+1; a.beginPath(); a.arc(r.x,r.y,r.s*z,0,TAU); a.stroke(); } a.globalAlpha=1;
    if(t>2.86&&t<3.3){ const u=(t-2.86)/.44; b.lineJoin='round'; bolts.forEach((o,k)=>{ if(u<k*.06) return; for(const [w,c] of [[16,'rgba(255,200,40,.45)'],[5,'#fff']]){ b.strokeStyle=c; b.lineWidth=w*(1-u); b.globalAlpha=1-u; b.beginPath(); o.forEach((p,i)=>b[i?'lineTo':'moveTo'](p[0]+(i%9?R(-4,4):0),p[1])); b.stroke(); } }); b.globalAlpha=1; }
    for(let i=0;i<P.length;i+=step){ const p=P[i], u=t-p.t; if(u<0||u>p.l) continue; const f=u=>[p.x+p.vx*(1-Math.exp(-3*u))/3*(p.fw?.8:1.6),p.y+p.vy*(1-Math.exp(-3*u))/3*(p.fw?.8:1.6)+p.g*u*u/2], [x,y]=f(u), [x1,y1]=f(Math.max(0,u-(p.fw?.13:.045))), c=p.t<1.5?b:a, q=u/p.l; c.globalAlpha=(1-q*q)*(p.fw&&q>.6&&i%3===0?R(.2,1):1); c.strokeStyle=p.c; c.lineWidth=p.w; c.beginPath(); c.moveTo(x1,y1); c.lineTo(x+.1,y); c.stroke(); } a.globalAlpha=b.globalAlpha=1;
    a.globalCompositeOperation='source-over';
    for(let i=0;i<Q.length;i+=step){ const q=Q[i], u=t-q.t; if(u<0) continue; const y=-20+q.v*u, c=q.f?b:a; if(y>H+20) continue; c.save(); c.translate(q.x+Math.sin(u*3+q.p)*q.s,y); if(q.o){ c.scale(Math.cos(u*q.q+q.p),1); c.fillStyle='#ffd400'; c.strokeStyle='#b36b00'; c.lineWidth=2; c.beginPath(); c.arc(0,0,q.w*.75,0,TAU); c.fill(); c.stroke(); } else { c.rotate(Math.sin(u*2+q.p)); c.scale(1,Math.cos(u*q.q+q.p)); c.fillStyle=q.c; c.fillRect(-q.w/2,-q.h/2,q.w,q.h); } c.restore(); } };
  requestAnimationFrame(draw); }
/* 戴冠の音：打撃 → 爆発 → せり上がる溜め → 落雷 → 太鼓3つ → ファンファーレと花火。閉じたら止める */
function fellSnd(hit){ try{ if(!SCA||SCA.state!=='running') return ()=>{}; const c=SCA, z=c.currentTime, m=c.createGain(), k=c.createDynamicsCompressor(); m.gain.value=.8; m.connect(k).connect(c.destination);
    const nb=c.createBuffer(1,c.sampleRate,c.sampleRate), nd=nb.getChannelData(0); for(let i=0;i<nd.length;i++) nd[i]=Math.random()*2-1;
    const env=(t,v,n)=>{ const g=c.createGain(); g.gain.setValueAtTime(v,z+t); g.gain.exponentialRampToValueAtTime(.001,z+t+n); g.connect(m); return g; };
    const noise=(t,v,n,f)=>{ const s=c.createBufferSource(), q=c.createBiquadFilter(); s.buffer=nb; q.type='lowpass'; q.frequency.setValueAtTime(f,z+t); q.frequency.exponentialRampToValueAtTime(80,z+t+n); s.connect(q).connect(env(t,v,n)); s.start(z+t); s.stop(z+t+n); };
    const tone=(t,v,n,f,f2,ty)=>{ const o=c.createOscillator(); o.type=ty; o.frequency.setValueAtTime(f,z+t); if(f2) o.frequency.exponentialRampToValueAtTime(f2,z+t+n); o.connect(env(t,v,n)); o.start(z+t); o.stop(z+t+n); };
    const rise=(t,v,n,f,f2,ty)=>{ const o=c.createOscillator(), g=c.createGain(); o.type=ty; o.frequency.setValueAtTime(f,z+t); o.frequency.exponentialRampToValueAtTime(f2,z+t+n); g.gain.setValueAtTime(.001,z+t); g.gain.exponentialRampToValueAtTime(v,z+t+n); o.connect(g).connect(m); o.start(z+t); o.stop(z+t+n); };
    for(const t of hit){ noise(t,.22,.12,4000); tone(t,.2,.14,220,60,'triangle'); } noise(1.32,.3,.15,6000); noise(1.5,.5,.8,2600); tone(1.5,.5,.8,130,32,'sine');
    rise(1.85,.06,.95,110,880,'sawtooth'); rise(1.85,.05,.95,165,1320,'triangle'); for(let i=0;i<9;i++) tone(1.9+.9*Math.sqrt(i/9),.05,.12,1047+i*130,0,'triangle');
    noise(2.9,.6,.98,7000); tone(2.9,.6,1.1,150,28,'sine'); for(const f of [2093,2637,3136]) tone(2.93,.05,.9,f,0,'triangle');
    for(const t of [3.26,3.44,3.62]){ noise(t,.3,.22,1500); tone(t,.45,.3,160,45,'sine'); } for(let i=0;i<5;i++) noise(3.94+i*.09,.12,.06,5000); noise(4.42,.4,.6,3000); tone(4.42,.45,.6,140,36,'sine');
    [[3.95,392],[4.07,523],[4.19,659],[4.31,784]].forEach(([t,f])=>tone(t,.07,.16,f,0,'square')); for(const [t,n,F] of [[4.44,.55,[523,659,784]],[4.9,.3,[587,740,880]],[5.15,1.8,[659,784,1047,1319]]]) for(const f of F) tone(t,.05,n,f,0,'square');
    for(const t of [4.8,5.15,5.45,5.7,5.88,6.06]){ noise(t,.2,.45,1800); tone(t,.2,.35,110,40,'sine'); }
    return ()=>{ try{ m.gain.cancelScheduledValues(0); m.gain.value=0; m.disconnect(); k.disconnect(); }catch(_){} }; }catch(_){ return ()=>{}; } }
""")

# ---- 262. 遊ばれ方の数え方を、今の遊び方に合わせる（2027-01-02。作者「サイトのアクセス解析のアップデートは必要ではないだろうか？」）。画面は変わらない
#   ・stp：その日に初めて「開いた・カメラの入口を押した・カメラが映った・青いリンク・撮る・写真を選ぶ・挑んだ・まず1戦を観た」ときに、1回だけ知らせる（/api/step）。だれのものかは送らない
#     hk-step = {d:日付, s:数えたもの, n:挑んだ回数}。この端末の中だけで、同じ日の二重数えを防ぐ。wf は「まず1戦を観て、王者にも挑んだ」（観ただけで帰った人を引き算で出すため）
#   ・「まず1戦観る」の対戦は w として分ける（前は自由対戦に混ざっていた）
#   ・枠の中で開かれ、来た元が伝わらないとき（つくゲーなど）は、枠を置いたサイトの名前を来た元にする（Firefox には調べる道具がない版があり、その分は今までどおり直接・不明）
rep("{ const bot=(()=>{ try{ return !!navigator.webdriver||", r"""const STP_K='hk-step';
function stp(k,f){ if(!API||NOSTAT||HKBOT) return; try{ const d=jstDay(); let o=JSON.parse(localStorage.getItem(STP_K)||'null'); if(!o||o.d!==d||!Array.isArray(o.s)) o={d,s:[],n:0};
  const K=['open']; if(k) K.push(k); if(f){ o.n=(+o.n||0)+1; K.push('fight'); if(o.n>=2) K.push('fight2'); if(o.n>=5) K.push('fight5'); } if(['watch','fight'].every(x=>o.s.includes(x)||K.includes(x))) K.push('wf');
  const N=K.filter(x=>!o.s.includes(x)); if(!N.length&&!f) return; o.s.push(...N); localStorage.setItem(STP_K,JSON.stringify(o));
  if(N.length) fetch(API+'/api/step',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({k:N,...statTag()}),keepalive:true}).catch(()=>{}); }catch(_){} }
const HKBOT=(()=>{ try{ return !!navigator.webdriver||""")
rep("catch(_){ return true; } })();\n  if(!bot){ const EV=", "catch(_){ return true; } })();\n{ if(!HKBOT){ const EV=")
rep("removeEventListener(x,go,true)); sendVisit(); };", "removeEventListener(x,go,true)); sendVisit(); stp(); };")
rep("fam:'f',dh:'h'})[O.k]||'';", "fam:'f',dh:'h',watch:'w'})[O.k]||'';")
rep("for(const x of ['t','m','f','d','p','y','h']){ const v=Math.min(left,", "for(const x of ['t','m','f','d','p','y','h','w']){ const v=Math.min(left,")
# 来た元
rep("/* 来た元の種類（このタブで最初に開いたとき", r"""/* 枠の中で開かれているとき、枠を置いたサイトの名前 */
function frHost(){ try{ if(window.top===window) return ''; const a=location.ancestorOrigins, h=a&&a.length?new URL(a[a.length-1]).hostname.toLowerCase():''; return h===location.hostname?'':h; }catch(_){ return ''; } }
/* 来た元の種類（このタブで最初に開いたとき""")
rep("if(h===location.hostname) h='';\n  sessionStorage.setItem('hk-src',", "if(h===location.hostname) h=''; if(!h) h=frHost();\n  sessionStorage.setItem('hk-src',")
rep("/(^|\\.)waiwai\\.town$/.test(h)?'waiwai':/^yt", "/(^|\\.)waiwai\\.town$/.test(h)?'waiwai':/^(tsukuge|gameyard|aipicks|tsukutta|protopedia)$/.test(VIA)?VIA:/(^|\\.)tsukuge\\.com$/.test(h)?'tsukuge':/(^|\\.)play-game-yard\\.com$/.test(h)?'gameyard':/(^|\\.)aipicks\\.jp$/.test(h)?'aipicks':/(^|\\.)tsukutta\\.app$/.test(h)?'tsukutta':/(^|\\.)protopedia\\.net$/.test(h)?'protopedia':/^yt")
rep("if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase();", "if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase(); if(!ref) ref=frHost();")
# 数える所
rep("function hkOut(){ ", "function hkOut(){ stp('try'); ")
rep("const t0=performance.now(); scAudio();", "const t0=performance.now(); stp('try'); scAudio();")
rep("tx.textContent=SC_OB; b.disabled=false; scPinch(", "stp('cam'); tx.textContent=SC_OB; b.disabled=false; scPinch(")
rep("async function shot(l){ if(b.disabled) return; b.disabled=true;", "async function shot(l){ if(b.disabled) return; b.disabled=true; stp(l?'link':'shot');")
rep("async function scObFile(f){ ", "async function scObFile(f){ stp('photo'); ")
rep("  const win=d.result==='win', S=shMy(),", "  stp('',1); const win=d.result==='win', S=shMy(),")
rep("ORIG={k:'watch',d:x.d}; startBattle(", "ORIG={k:'watch',d:x.d}; stp('watch'); startBattle(")

# ---- 263. 王者に挑んだ試合の共有画像（2027-01-02。作者「進めて」）。「結果を共有」を押した試合だけ、遊んだ人の端末の中で1枚作る
#   ・決まった型に、名前・必殺技・残りの体力・結果の言葉をはめ込む。撮った写真は入れない（端末の外に出さない約束のため）。サーバーには何も送らない
#   ・スマホは、画像・文・試合のURLをまとめて共有の画面に渡す。渡せない所（パソコン・よそのサイトの枠の中など）では、その場に画像を出し、コピー・保存・𝕏への投稿を選べる
#   ・画像だけが届くアプリもあるので、画像の下に hyakkakenten.com を入れておく
rep(""" id="scnx">王座を見る</button>""", """ id="scnx">王座を見る</button><button type="button" class="btn" id="scsr">結果を共有</button>""")
rep(""" id="scnx">${L.nx}</button>""", """ id="scnx">${L.nx}</button><button type="button" class="btn" id="scsr">結果を共有</button>""")
rep("""  rs.before(e); $('#scnx').onclick=()=>{""", """  rs.before(e); cpFont(cpInfo()); $('#scsr').onclick=()=>cpGo($('#scsr'),$('#scsr')); $('#scnx').onclick=()=>{""")
rep("""  if($('#nshare')) $('#nshare').onclick=()=>{ navigator""", """  if($('#nshare')) $('#nshare').onclick=e=>{ if(M&&!recMis){ cpGo(e.currentTarget,e.currentTarget.parentNode); return; } navigator""")
rep("""function scEnd(L){ """, r"""/* 王者に挑んだ試合の共有画像。cpInfo：絵と文の中身 → cpDraw：絵 → cpGo：共有 */
let CPU='';
function cpInfo(){ const {ai,bi,an}=current, x=current.mode.res, r=an.r, pc=s=>Math.max(0,Math.min(1,r.hp[s]/r.max[s])), me=x.challenger.display, foe=x.champ.display, kb=an.type==='kurabe';
  const sk=s=>{ const L=r.log.filter(l=>l.side===s&&l.mv&&l.mv[9]!==undefined), m=L.length&&L[L.length-1].mv; return m?m[1]:''; }, S=[sk(0),sk(1)];
  const win=x.result==='win', late=x.result==='late', left=pc(1), from=r.h0?r.h0[1]/r.max[1]:1;
  const hd=win?(!kb&&pc(0)<=.1?'紙一重で、新王者！':!kb&&pc(0)>=.6?'秒殺で、新王者！':scPw(ai)*3<=scPw(bi)?'大番狂わせ！':'新王者、誕生！'):late?'一足遅かった…！':x.result==='draw'?(r.kind==='相打ち'?'相打ち…！':'引き分け！')
    :kb?(/^3勝/.test(r.how||'')?'届かず…！':'惜しい…！'):left<=.15?'あと一歩…！':!S[0]&&r.tick<=8&&left>=from*.4?'秒殺…！':left<=.3?'惜しい…！':'届かず…！';
  const who=!x.field?`第${x.reignNo||current.mode.no}代王者`:x.field==='d'+jstDay()?'今日の王者':fdNm(x.field)+'の王者', m=kb?(an.tail||'').match(/【(.+?)】/):null;
  const q='あなたの家のモノは、王者に勝てるか？', a=win?`${me}が${foe}を倒して、${who}に！`:late?`${me}が${who}・${foe}に勝った！ でも王座は、ひと足先に別の記事へ。`:`${who}・${foe}に、${me}で挑んだ。${hd}`, t='【百科拳典】'+a;
  return {me,foe,win,late,hd,who,S,hp:kb?null:[pc(0),pc(1)],km:m?`決勝点は「${m[1]}」`:'',tx:(xlen(t+'\n'+q)<=280-24-xlen(DISC)-2?t+'\n'+q:fitPost(t))+'\n'+DISC,q}; }
const cpFont=o=>{ try{ return Promise.race([document.fonts.load('40px "Dela Gothic One"',[o.me,o.foe,o.hd,o.who,...o.S,o.km,o.q,'百科拳典挑戦者新必殺「」前のhyakkakenten.com'].join('')),new Promise(f=>setTimeout(f,2500))]).catch(()=>{}); }catch(_){ return Promise.resolve(); } };
function cpDraw(o){ const W=1200, H=630, Z=1.5, INK='#14151c', YL='#ffe14a', c=document.createElement('canvas'), g=c.getContext('2d'), up=o.win||o.late; c.width=W*Z; c.height=H*Z; g.scale(Z,Z); g.lineJoin='round'; g.textBaseline='alphabetic';
  const F1=n=>g.font=n+'px "Dela Gothic One","Hiragino Sans","Yu Gothic",sans-serif', fit=(L,w,n)=>{ for(;n>18;n-=2){ F1(n); if(Math.max(...L.map(t=>g.measureText(t).width))<=w) break; } F1(n); return n; };
  const ink=(t,x,y,f,b)=>{ g.strokeStyle=INK; g.lineWidth=b; g.strokeText(t,x,y); g.fillStyle=f; g.fillText(t,x,y); }, poly=P=>{ g.beginPath(); P.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y)); g.closePath(); };
  let sd=7; const rnd=()=>(sd=sd*16807%2147483647)/2147483647;
  // 背景：挑戦者（青）と王者（赤）の集中線。勝ったときは、青が赤を押し込む
  const dx=up?70:0, X1=684+dx, X2=516+dx, half=(P,cx,a,b,hi)=>{ g.save(); poly(P); g.clip(); g.fillStyle=a; g.fillRect(0,0,W,H); g.fillStyle=b; for(let i=0;i<26;i++){ const t=i*Math.PI/13, u=t+Math.PI/26; poly([[cx,300],[cx+1400*Math.cos(t),300+1400*Math.sin(t)],[cx+1400*Math.cos(u),300+1400*Math.sin(u)]]); g.fill(); }
    const q=g.createRadialGradient(cx,300,20,cx,300,620); q.addColorStop(0,hi); q.addColorStop(1,'rgba(8,8,20,.5)'); g.fillStyle=q; g.fillRect(0,0,W,H); g.restore(); };
  half([[0,0],[X1,0],[X2,H],[0,H]],310,'#1a52e0','#3584ff',up?'rgba(235,248,255,.8)':'rgba(160,210,255,.4)'); half([[X1,0],[W,0],[W,H],[X2,H]],930+dx/2,'#ac101d','#dc2635',up?'rgba(10,0,5,.25)':'rgba(255,190,120,.45)');
  if(up){ poly([[X1,0],[W,0],[W,H],[X2,H]]); g.fillStyle='rgba(12,4,12,.38)'; g.fill(); }
  poly([[X1-7,0],[X1+7,0],[X2+7,H],[X2-7,H]]); g.fillStyle=INK; g.fill();
  if(o.win) for(let i=0;i<90;i++){ g.save(); g.translate(rnd()*W,rnd()*560); g.rotate(rnd()*6.3); g.fillStyle=[YL,'#fff','#ff5a4d','#5ee08a'][i%4]; g.fillRect(-8,-4,16,7+rnd()*5); g.restore(); }
  // 名前の札・体力・必殺技
  const crown=(x,y,k)=>{ g.save(); g.translate(x,y); g.scale(k,k); poly([[-46,26],[-54,-22],[-26,-2],[0,-38],[26,-2],[54,-22],[46,26]]); g.strokeStyle=INK; g.lineWidth=13; g.stroke(); g.fillStyle='#ffc62e'; g.fill(); g.fillStyle='#e03131'; for(const [a,b] of [[-54,-24],[0,-40],[54,-24]]){ g.beginPath(); g.arc(a,b,7,0,7); g.strokeStyle=INK; g.lineWidth=6; g.stroke(); g.fill(); } g.fillStyle='#fff3b0'; g.fillRect(-42,12,84,8); g.restore(); };
  const SK2=[], side=(s,cx,w,lb,nm,col,rot)=>{ const top=(s===0)===up; g.textAlign='center'; const N=nm.length>7?fellNm(nm):[nm], n=fit(N,w-64,N.length>1?54:78), lh=n*1.16, bw=Math.max(200,Math.max(...N.map(t=>g.measureText(t).width))+60), bh=Math.max(96,N.length*lh+34);
    fit([lb],w,34); const lw=g.measureText(lb).width, cw=top?72:0; ink(lb,cx+cw/2,62,'#fff',11); if(top) crown(cx-lw/2-4,50,.62);
    g.save(); g.translate(cx,166); g.rotate(rot); g.fillStyle=INK; g.fillRect(-bw/2-15,-bh/2-15,bw+30,bh+30); g.fillStyle=YL; g.fillRect(-bw/2-9,-bh/2-9,bw+18,bh+18); g.fillStyle='#fff'; g.fillRect(-bw/2,-bh/2,bw,bh);
    fit(N,w-64,N.length>1?54:78); g.fillStyle=col; N.forEach((t,i)=>{ const y=(i-(N.length-1)/2)*lh+n*.36; g.fillText(t,0,y); if(s===0){ const u=g.measureText(t).width; g.fillRect(-u/2,y+n*.15,u,Math.max(3,n*.06)); } }); g.restore();
    if(o.hp){ const v=o.hp[s], bx=cx-170; g.fillStyle=INK; g.fillRect(bx-7,257,354,34); g.fillStyle='#4a4d5e'; g.fillRect(bx,264,340,20); g.fillStyle=v<=.2?'#ff8a1f':'#4be07a'; g.fillRect(bx,264,v>0?Math.max(5,340*v):0,20); }
    if(o.S[s]) SK2.push(()=>{ const t='必殺「'+o.S[s]+'」'; g.textAlign='center'; fit([t],w-10,40); ink(t,cx,336,YL,14); }); };
  side(0,305+dx/2,550+dx/2,o.win?'新王者':'挑戦者',o.me,'#1c56d8',-.05); side(1,920+dx*.45,up?400:480,o.win?'前の王者':o.who,o.foe,INK,.04); if(o.km){ g.textAlign='center'; fit([o.km],1000,40); ink(o.km,600,322,YL,13); }
  // 結果の言葉：ぎざぎざの吹き出しの上に大きく
  g.save(); g.translate(600,464); g.rotate(-.035); const P=[], K=44; for(let i=0;i<K;i++){ const t=i/K*Math.PI*2, k=i%2?1:.8+rnd()*.07; P.push([Math.cos(t)*(600+rnd()*30)*k,Math.sin(t)*(104+rnd()*12)*k]); } poly(P); g.fillStyle=o.win?'#e01f2d':INK; g.strokeStyle=o.win?INK:'#fff'; g.lineWidth=o.win?16:7; g.stroke(); g.fill();
  g.textAlign='center'; const hn=fit([o.hd],930,140); g.strokeStyle=INK; g.lineWidth=26; g.strokeText(o.hd,0,hn*.36+7); ink(o.hd,0,hn*.36,o.win?YL:'#fff',24); g.restore(); SK2.forEach(f=>f());
  // 下の帯
  g.fillStyle=INK; g.fillRect(0,562,W,68); g.textAlign='left'; F1(34); g.fillStyle=YL; g.fillText('百科拳典',36,608); g.textAlign='right'; fit(['hyakkakenten.com'],300,26); g.fillStyle=YL; g.fillText('hyakkakenten.com',W-36,606); g.textAlign='center'; fit([o.q],640,30); g.fillStyle='#fff'; g.fillText(o.q,556,607);
  return c; }
async function cpGo(bt,at){ if(bt.disabled) return; bt.disabled=true; const o=cpInfo(), u=battleURL(), tx=o.tx+'\n'+u, N=navigator; let f=null;
  try{ await cpFont(o); const b=await new Promise(k=>cpDraw(o).toBlob(k,'image/png')); if(b) f=new File([b],'hyakkakenten.png',{type:'image/png'}); }catch(_){}
  bt.disabled=false; if(!bt.isConnected) return; let can=false; try{ can=TOUCH&&!!f&&!!N.canShare&&N.canShare({files:[f],text:tx}); }catch(_){}
  const send=()=>N.share({files:[f],text:tx}); if(can){ try{ await send(); return; }catch(e){ if(e&&e.name==='AbortError') return; can=!!e&&e.name==='NotAllowedError'&&window.top===window; } }
  if(!f&&TOUCH&&N.share){ N.share({text:tx}).catch(()=>{}); return; }
  // 画像を渡せないとき：その場に出して選んでもらう
  const old=document.querySelector('.cpv'); if(old) old.remove(); if(CPU) URL.revokeObjectURL(CPU); CPU=f?URL.createObjectURL(f):''; const d=document.createElement('div'), cb=!!f&&!!window.ClipboardItem&&!!(N.clipboard&&N.clipboard.write); d.className='cpv';
  d.innerHTML=`${f?`<img src="${CPU}" width="1200" height="630" alt="${esc(`${o.me} 対 ${o.foe} ${o.hd}`)}">`:''}<small role="status"></small>${can?'<button type="button" class="btn" data-k="s">共有</button>':''}${f?`<div>${cb?'<button type="button" class="btn" data-k="c">画像をコピー</button>':''}<a class="btn" href="${CPU}" download="hyakkakenten.png">画像を保存</a></div>`:''}<a class="btn" target="_blank" rel="noopener" href="https://x.com/intent/tweet?text=${encodeURIComponent(o.tx)}&url=${encodeURIComponent(u)}">Xに投稿</a>`;
  const m=d.querySelector('small'), hand=TOUCH?'画像を長押しすると、保存できます':'画像を右クリックすると、コピーや保存ができます'; if(window.top!==window&&f) m.textContent=hand;
  const s=d.querySelector('[data-k=s]'), k=d.querySelector('[data-k=c]'); if(s) s.onclick=()=>send().catch(()=>{}); if(k) k.onclick=async()=>{ try{ await N.clipboard.write([new ClipboardItem({'image/png':f})]); k.textContent='コピーしました'; m.textContent='𝕏の投稿などに貼り付けられます'; }catch(_){ m.textContent=hand; } };
  if(at===bt) bt.hidden=true; at.after(d); d.scrollIntoView({behavior:'smooth',block:'center'}); }
function scEnd(L){ """)
_i = s.rindex("\n</style>\n</head>"); s = s[:_i] + r"""
.cpv{display:flex;flex-direction:column;gap:8px;margin-top:4px;text-align:center}.cpv img{display:block;width:100%;height:auto;border-radius:6px}.cpv>div{display:flex;gap:8px}.cpv>div>*{flex:1}.cpv small{font-size:13px;color:var(--muted)}.cpv small:empty{display:none}.cpv a.btn{text-decoration:none}.cpv a.btn:not(:hover){color:inherit}
""" + s[_i + 1:]

# ---- 264. 試合の結果を、最初の画面で主役にする（2027-01-02 試作。作者「結果は大事にしたいんだよね」→「進めて」）
#   王者に挑んだ試合だけ。「結果を見る」をなくし、勝敗・残りの体力・とどめ → 決め手の一文 → 2つの記事の対決 → 残りの事実、と下へ続ける。次の挑戦と共有は画面の下に貼りつける
#   対決に出した項目は、下の表では隠す（.dup）。「違う点を知らせる」を押すと出て、ほかの行と同じように知らせられる
_a = "    // 1. 試合で使われた比べ（どちらの数字かを書く）"
rep(_a, """    const VS=current.orig&&current.orig.k==='scan'&&current.orig.live?vsTop(ai,bi,r):null;   // 大きく見せる対決。知らせる先にもなるので、事実の1つとして入れておく
    if(VS&&add(null,VS.k+'：'+nm(ai)+' '+VS.v[0]+' ／ '+nm(bi)+' '+VS.v[1],0,{k:VS.k,it:[ai,bi].map((i,n)=>({t:F[i][1],n:nm(i),v:VS.v[n]}))})) out[0].vs=1;
""" + _a)
rep("if(an.kq) an.kq.filter(x=>!['_sl','_pv','_ch','P106','P1343'].includes(x.k))", "if(an.kq) an.kq.filter(x=>!(VS&&VS.q===x.k)&&!['_sl','_pv','_ch','P106','P1343'].includes(x.k))")
rep("if(c&&out.filter(o=>o.who===null).length<1)", "if(c&&!(VS&&c[1]===VS.k)&&out.filter(o=>o.who===null&&!o.vs).length<1)")
rep("${facts.length?'<div class=\"fh\">2つの記事から分かること</div>':''}", "${facts.some(f=>!f.vs)?'<div class=\"fh\">2つの記事から分かること</div>':''}")
rep("cmp.map(f=>`<li${fxa(f)}>", "cmp.map(f=>`<li${f.vs?' class=\"dup\"':''}${fxa(f)}>")
cut("function scEnd(L){", "/* 戦闘力の札。どの画面でも", r"""/* 2つの記事の対決：両方に記録のある項目から、差のいちばん大きいものを1つ。記事そのものの数字（文字数・閲覧数など）は使わない */
function vsTop(i,j,r){ const sc=x=>x.k==='yr'?Math.log10(1+Math.abs(x.a-x.b))-1:Math.log10(Math.max(x.a,x.b)/Math.min(x.a,x.b));   // 年は倍率で比べられないので、100年の差を10倍くらいに見る
  const x=rounds(i,j).filter(x=>!METAD.includes(x.k)&&x.k!=='P1343'&&x.k!=='P106'&&fmtR(x.k,x.a)!==fmtR(x.k,x.b)).sort((x,y)=>sc(y)-sc(x))[0];
  if(!x||x.k==='yr') for(const l of r.log){ const c=l.mv&&l.side>=0&&l.d>0&&String(l.mv[3]||'').match(/^(高さ|標高|重さ|体重|質量|面積|人口|長さ|全長|深さ|最大水深|速さ)：(.+) 対 (.+)$/); if(c&&c[2]!==c[3]) return {q:'',k:c[1],v:l.side?[c[3],c[2]]:[c[2],c[3]],w:l.side}; }   // 試合で使われた比べ（標高と高さのように、項目がちがう組もある）
  return x?{q:x.k,k:(RLAB[x.k]||x.k).replace(/（.*/,''),v:[fmtR(x.k,x.a),fmtR(x.k,x.b)],w:x.a>x.b?0:1}:null; }
function scEnd(L){ const rs=$('#res'), fl=$('#fnl'), ring=$('#ring'); if(!rs) return; const d=L.d, {ai,bi}=current, r=current.an.r, o=cpInfo(), foe=esc(L.foe), nm=d.name&&d.name!=='名無しの挑戦者'?d.name:'', e=document.createElement('div'); e.className='reshold sc-end card';
  const late=(d.result==='late'||d.gone)&&d.now?`そのすきに、王者は「${esc(d.now.display)}」に替わっていた`:'', vs=vsTop(ai,bi,r), pc=x=>Math.round(x*1000)/10;
  const k=kmLast(r), ls=r.kind==='KO'&&!o.km?[...r.log].reverse().find(l=>l.side>=0&&l.d>0):null, lm=k?k.mv[1]:ls&&(ls.s.match(/【(.+?)】/)||[])[1]||'';
  const fin=k?`<small>とどめの必殺技</small><b>「${esc(lm)}」</b>`:lm?`<small>とどめ</small><b>「${esc(lm)}」</b>`:o.km?`<b>${esc(o.km)}</b>`:'';
  const hp=o.hp?`<div class="hpz">${[o.me,o.foe].map((n,s)=>`<div><span>${esc(n)}</span><u role="img" aria-label="残りの体力 ${Math.round(o.hp[s]*100)}%"><i style="--z:${pc(o.hp[s])}%;--a:${r.h0?pc(r.h0[s]/r.max[s]):100}%"></i></u></div>`).join('')}</div>`:'';
  const hd=L.win?`${esc(L.name)}が、<wbr>今日の王者！`:late?`${esc(L.name)}の${d.result==='late'?'勝ち':'挑戦'}`:d.result==='draw'?'引き分け':`${foe}が、<wbr>王座を守った`;
  const sub=[L.win?'':late||(d.result==='draw'?`王座は${foe}のまま`:`${foe}に、傷が残った`),!L.win&&L.isNew?`図鑑の「${mcNm(mcOf(L.t,wdGet()[L.t]))}」に追加`:''].filter(Boolean).join('<br>');
  e.innerHTML=`<div class="hero${L.win?' win':''}"><h3>${hd}</h3>${hp}${fin?`<p>${fin}</p>`:''}</div>${sub?`<small>${sub}</small>`:''}${L.win&&d.reign?`<form id="scnf"${nm?' hidden':''}><input id="scnm" maxlength="16" placeholder="みんなに見える名前" aria-label="みんなに見える名前" value="${esc(nm)}"><button type="submit" class="btn">名前を刻む</button></form><small id="scns" role="status">${nm?`王座に「${esc(nm)}」と刻んだ`:''}</small>${nm?'<div class="wd-f c"><button type="button" class="btn small" id="scnc">名前を変える</button></div>':''}`:''}${kmBox(ai,bi,r)}${vs?`<div class="duel"><small>${esc(vs.k)}</small>${[o.me,o.foe].map((n,s)=>`<div${vs.w===s?' class="w"':''}><b>${esc(vs.v[s])}</b><span>${esc(n)}</span></div>`).join('<i>対</i>')}</div>`:''}`;
  rs.before(e); { const R=rs.querySelector('.result'); if(R){ R.classList.add('lt'); [...R.children].forEach(x=>{ if(!x.matches('.facts,.reads:not(.nextops)')) x.remove(); }); } } rs.hidden=false; if(fl) fl.hidden=false;   // 上に出したもの（勝敗・決め手・共有）は、下の欄から外す
  const nb=document.createElement('nav'); nb.className='ringnext'; nb.setAttribute('aria-label','次の試合'); nb.innerHTML=`<button type="button" class="btn big" id="scnx">${L.win?'王座を見る':L.nx}</button><button type="button" class="btn" id="scsr">結果を共有</button>`; { const q=ring.querySelector('.ringnext'); if(q) q.remove(); } ring.append(nb);
  cpFont(o); $('#scsr').onclick=()=>cpGo($('#scsr'),e.querySelector('.hero')); $('#scnx').onclick=()=>{ L.go=L.win?'home':'again'; ringClose(); };
  if($('#scnc')) $('#scnc').onclick=()=>{ $('#scnf').hidden=false; $('#scnc').remove(); $('#scns').textContent=''; $('#scnm').focus(); };
  if($('#scnf')) $('#scnf').onsubmit=async ev=>{ ev.preventDefault(); const f=$('#scnf'), b=f.querySelector('button'), m=$('#scns'), v=$('#scnm').value.trim(), h=(()=>{ try{ return localStorage.getItem('hk-name')||''; }catch(_){ return ''; } })(); if(!v&&!h||b.disabled) return; b.disabled=true; m.textContent=''; let x=null; try{ x=await fetch(API+'/api/field/name',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reign:d.reign,name:v,client:clientId()})}).then(r=>r.json()); }catch(_){}
    b.disabled=false; if(!x||x.error){ m.textContent=x&&x.error||'つながりませんでした。もう一度押してください'; return; } try{ if(v) localStorage.setItem('hk-name',x.name); else localStorage.removeItem('hk-name'); }catch(_){} mrDraw(); if(DAY&&DAY.champ.id===d.reign) DAY.champ.holder=x.name; f.hidden=true; m.textContent=v?`王座に「${x.name}」と刻んだ`:'名前を消した'; };
  e.scrollIntoView({block:'start'}); if(L.win&&!L.fell){ L.fell=true; scFell(L); } }
""")
_i = s.rindex("\n</style>\n</head>"); s = s[:_i] + r"""
.sc-end{flex:none;scroll-margin-top:calc(56px + env(safe-area-inset-top,0px));overflow:hidden}#ring:has(>.ringnext) .ringend{padding-bottom:24px}
.hero{--h1:#3b4a86;--h2:#232c58;--hs:#0b0f26;position:relative;overflow:hidden;margin:-16px -16px 0;padding:22px 16px 20px;background:var(--h2);color:#fff;isolation:isolate}.hero.win{--h1:#f0502a;--h2:#c8141f;--hs:#3a0206}
.hero::before{content:'';position:absolute;z-index:-1;left:50%;top:38%;width:1800px;height:1800px;margin:-900px 0 0 -900px;background:radial-gradient(circle,rgba(255,255,255,.34) 0,transparent 260px),repeating-conic-gradient(var(--h1) 0 7deg,var(--h2) 7deg 15deg);animation:inSpin 60s linear infinite}
.hero h3{font-size:clamp(28px,8.6vw,42px);line-height:1.25;-webkit-text-stroke:8px var(--hs);paint-order:stroke fill;text-shadow:0 5px 0 var(--hs);animation:heroIn .3s cubic-bezier(.5,0,.8,.6) both}.hero.win h3{color:#ffe14d}
.hero .hpz{display:grid;grid-template-columns:1fr 1fr;gap:14px;align-items:end;margin-top:16px}.hero .hpz>div{min-width:0}.hero .hpz span{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;font-weight:700;font-size:14px;line-height:1.35;overflow-wrap:anywhere;text-shadow:0 1px 3px var(--hs)}
.hero .hpz u{display:block;height:18px;margin-top:4px;border:3px solid #111;border-radius:5px;background:#4a4d5e;overflow:hidden;text-decoration:none}.hero .hpz i{display:block;height:100%;width:var(--z);background:#4be07a;animation:heroHp .9s .35s ease-in both}
.hero p{margin:18px 0 0;animation:heroIn .25s 1.2s cubic-bezier(.5,0,.8,.6) both}.hero p small{display:inline-block;background:#111;color:#fff;font-weight:700;font-size:12px;line-height:1.5;padding:1px 10px;border-radius:4px}.hero p b{display:block;margin-top:4px;font-family:var(--f-display);font-weight:400;font-size:clamp(21px,6.6vw,32px);line-height:1.25;color:#ffe14d;-webkit-text-stroke:7px var(--hs);paint-order:stroke fill;overflow-wrap:anywhere;word-break:auto-phrase;text-wrap:balance}
body:has(>.fell) .hero *{animation-play-state:paused}
@keyframes heroIn{from{transform:scale(2.6);opacity:0}60%{opacity:1}to{transform:none}}@keyframes heroHp{from{width:var(--a)}}
@media (prefers-reduced-motion:reduce){.hero::before,.hero *{animation:none!important}}
.sc-end .kmb{margin:0}
.duel{display:grid;grid-template-columns:1fr auto 1fr;gap:2px 8px;align-items:end;border:1px solid var(--line);border-radius:4px;padding:12px}.duel>small{grid-column:1/-1}.duel>div{min-width:0}.duel>i{align-self:center;font-style:normal;font-size:13px;color:var(--muted)}
.duel b{display:block;font-family:var(--f-display);font-weight:400;font-size:20px;line-height:1.3;overflow-wrap:anywhere}.duel .w b{font-size:27px}.duel .w b::after{content:'';display:block;height:6px;margin-top:2px;background:var(--hl)}.duel span{display:block;font-size:13px;line-height:1.4;overflow-wrap:anywhere}
.facts:not(.pick) li.dup{display:none}
#ring .result.lt{background:none;box-shadow:none;color:inherit;padding:0}.result.lt .reads{margin:0}
""" + s[_i + 1:]

open(dst, 'w', encoding='utf-8').write(s)
left = [w for w in ['DATA.', 'NAMES', 'recompute(', 'renderReview', 'dbRef', 'window.claude', 'isAdmin', "list=\"names\""] if w in s]
print('ok', len(s), 'leftover:', left)

# ---- サーバー（王座戦の判定）用：ページと同じ戦闘エンジンを ES モジュールとして書き出す ----
js = s[s.index('<script>') + 8:s.rindex('</script>')]
a = js[:js.index('/* ---------- 記録（この端末だけ）')]
b = js[js.index('/* ---------- 保留・通報・確認'):js.index('function setCount()')]
a = a.replace("const $=s=>document.querySelector(s);", "")
eng = "/* 百科拳典の戦闘エンジン（index.html から自動生成。直接編集しない） */\nlet DATA_BASE='data/', FETCH=u=>fetch(u);\n" + a.replace("fetch('data/a/'", "fetch(DATA_BASE+'a/'").replace("fetch(DATA_BASE+'a/'", "FETCH(DATA_BASE+'a/'").replace("fetch('data/r/'", "FETCH(DATA_BASE+'r/'") + b.replace("fetch('data/fix.json?t='+Date.now(),{cache:'no-store'})", "FETCH(DATA_BASE+'fix.json')").replace("fetch('data/unhold.json?t='+Date.now(),{cache:'no-store'})", "FETCH(DATA_BASE+'unhold.json')").replace("fetch('data/fixa/'+k+'.json')", "FETCH(DATA_BASE+'fixa/'+k+'.json')") + r"""
/* ---------- サーバー用：1記事だけを取り出して登録する（全体を解析しないので軽い） ---------- */
const TXT={};
function pickRec(txt,t){ const key=JSON.stringify(t)+':{'; let i=txt.indexOf(key); if(i<0) return null; i+=key.length-1; let d=0,inS=false;
  for(let j=i;j<txt.length;j++){ const c=txt.charCodeAt(j); if(inS){ if(c===92){ j++; continue; } if(c===34) inS=false; continue; }
    if(c===34) inS=true; else if(c===123) d++; else if(c===125){ d--; if(!d) return JSON.parse(txt.slice(i,j+1)); } } return null; }
async function loadOne(t){ t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]); if(!t) return -1; if(TIX[t]!==undefined) return TIX[t]; const k=fnv(t)%NB;
  if(!TXT[k]){ const r=await FETCH(DATA_BASE+'a/'+k+'.json.gz?v='+VER); if(!r.ok) throw new Error('data '+r.status);
    TXT[k]=await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text(); }
  const rec=pickRec(TXT[k],t); return rec?register(rec):-1; }
function setup(o){ if(o.base) DATA_BASE=o.base; if(o.fetch) FETCH=o.fetch; if(o.nb) NB=o.nb; if(o.ver&&o.ver!==VER){ VER=o.ver; for(const k in TXT) delete TXT[k]; } if(o.excl) EXCL=new Set(o.excl); }
function verdict(ai,bi,st,hp0){ const an=analyze(ai,bi,true,st,hp0); const r=an.r; return {w:r.w===null?null:F[r.w][1], kind:r.kind, how:r.how||(r.kind==='KO'?r.tick+'カウントでKO勝ち':r.kind==='判定'?'判定勝ち':r.kind), type:an.type||null}; }
function info(i){ const f=F[i]; return {title:f[1], name:f[0], q:f[2], stats:f[3], hold:!!HOLD[i], blocked:BLOCK.has(i), pv:(META[i]&&META[i].pv)||0}; }   // pv：1年間の閲覧数（今週のダークホースの確かめに使う。勝敗の計算には使わない）
// 試合のはじまり：実況の最初の n 行（決着の手番より前だけ。勝敗は分からない）。検索エンジン向けに、対戦ページの本文へ書き込む
function opening(ai,bi,n){ const r=analyze(ai,bi,true).r; const out=[]; let prev=-1;
  for(const l of r.log){ if(!l.s||l.t<prev||l.t>=r.tick) break; prev=l.t; out.push({side:l.side,s:l.s}); if(out.length>=n) break; } return out; }
export {setup, loadOne, verdict, info, opening, WEAR, loadDay, rush};
"""
open(os.path.join(os.path.dirname(dst), 'engine.mjs'), 'w', encoding='utf-8').write(eng)
print('engine', len(eng))

# ---- 188. ゲームのプログラムを game.js に分ける（2026-12-14）
#   index.html は共有カードの文字を書き換えるため毎回 Worker から配る。プログラムを別のファイルにすれば、ブラウザが覚えておけて2回目から速い
#   ファイル名に中身の印（?v=）を付け、直すたびに別のファイルとして読ませる（古い game.js と新しい HTML が食い違わないように）
#   置く場所は元の <script> と同じ（同期で読み込むので、動く順番は変わらない）。PLiCy 版も同じ game.js を使う
import hashlib
html = open(dst, encoding='utf-8').read()
# 計測なしの印（2027-01-01）：保存を禁じたブラウザ（よそのサイトに埋め込まれたときなど）でも止まるよう、このタブの名前（window.name）にも付ける。
#   この行は engine.mjs にも入るので、サーバーの計算の部品を変えないよう、画面の側だけをここで置き換える
_a = """const NOSTAT=(()=>{ try{ const q=new URLSearchParams(location.search).get('nostat'); if(q==='1') localStorage.setItem('hk-nostat','1'); if(q==='0') localStorage.removeItem('hk-nostat'); return localStorage.getItem('hk-nostat')==='1'; }catch(_){ return false; } })();"""
_b = """const NOSTAT=(()=>{ const K='hk-nostat', q=new URLSearchParams(location.search).get('nostat'); if(q==='1') window.name=K; if(q==='0'&&window.name===K) window.name=''; try{ if(q==='1') localStorage.setItem(K,'1'); if(q==='0') localStorage.removeItem(K); return q==='1'||window.name===K||localStorage.getItem(K)==='1'; }catch(_){ return window.name===K; } })();"""
assert html.count(_a) == 1
html = html.replace(_a, _b)
i = html.index('<script>\nconst NOSTAT='); j = html.index('</script>', i)
code = html[i + 8:j]
gv = hashlib.sha1(code.encode('utf-8')).hexdigest()[:10]
open(os.path.join(os.path.dirname(dst), 'game.js'), 'w', encoding='utf-8').write(code)
open(dst, 'w', encoding='utf-8').write(html[:i] + '<script src="game.js?v=' + gv + '"></script>' + html[j + 9:])
print('game.js', len(code), gv, 'index.html', len(html) - len(code))

# ---- 189. 別のサイト（PLiCy）に載せる版（2026-12-14）
#   game.js は本家と同じもの。HTML 側で window.HK_ORIGIN に本家のアドレスを入れると、記事のデータ・API・共有のリンクが本家を向く（入れなければ今までどおり）
#   本家の記事データは _headers でよそのサイトからの読み込みを許し、API は ALLOWED_ORIGINS で許す
#   PLiCy に上げる一式は plicy/（index.html・game.js・style.css）。manifest は外し、アイコンは本家のものを使う
g = os.path.join(os.path.dirname(dst), 'game.js'); code = open(g, encoding='utf-8').read()
nd, no = code.count("'data/"), code.count('location.origin')
HKQR = 'M0 0.5h7m2 0h1m5 0h2m2 0h1m2 0h7m-29 1h1m5 0h1m1 0h1m1 0h1m2 0h1m1 0h1m1 0h4m1 0h1m5 0h1m-29 1h1m1 0h3m1 0h1m4 0h1m2 0h1m3 0h1m3 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m2 0h2m4 0h2m2 0h1m2 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m1 0h3m1 0h1m2 0h5m2 0h1m1 0h3m1 0h1m-29 1h1m5 0h1m3 0h3m1 0h2m2 0h2m2 0h1m5 0h1m-29 1h7m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h7m-17 1h7m1 0h1m-21 1h1m1 0h1m1 0h1m1 0h1m2 0h2m2 0h2m4 0h2m3 0h1m2 0h1m-27 1h1m1 0h3m1 0h1m2 0h2m1 0h2m2 0h1m2 0h1m1 0h2m1 0h1m2 0h1m-29 1h2m1 0h1m1 0h5m1 0h1m2 0h1m1 0h2m2 0h3m1 0h1m1 0h3m-29 1h3m4 0h1m1 0h2m1 0h3m2 0h2m1 0h1m3 0h1m2 0h1m-28 1h1m1 0h5m2 0h2m3 0h1m2 0h1m1 0h2m1 0h1m2 0h1m1 0h2m-29 1h1m1 0h4m1 0h3m3 0h1m3 0h1m3 0h2m2 0h1m2 0h1m-27 1h1m1 0h6m1 0h2m1 0h1m3 0h1m2 0h1m1 0h3m1 0h2m-26 1h1m3 0h1m3 0h3m2 0h4m1 0h2m1 0h2m1 0h1m-27 1h2m3 0h3m2 0h1m2 0h4m1 0h1m1 0h2m2 0h1m1 0h2m-28 1h4m4 0h3m8 0h1m1 0h1m2 0h2m1 0h1m-29 1h1m1 0h1m1 0h4m2 0h1m1 0h2m8 0h1m1 0h1m2 0h2m-28 1h2m2 0h1m2 0h1m3 0h1m2 0h1m1 0h2m2 0h1m3 0h1m1 0h1m-28 1h1m5 0h1m1 0h2m1 0h1m3 0h1m1 0h1m2 0h5m-17 1h1m1 0h1m2 0h1m2 0h2m1 0h2m3 0h1m1 0h3m-29 1h7m2 0h1m1 0h2m1 0h1m4 0h2m1 0h1m1 0h2m1 0h2m-29 1h1m5 0h1m2 0h3m1 0h3m1 0h2m1 0h1m3 0h2m2 0h1m-29 1h1m1 0h3m1 0h1m1 0h5m1 0h1m1 0h1m3 0h5m2 0h2m-29 1h1m1 0h3m1 0h1m2 0h1m1 0h1m2 0h1m1 0h3m5 0h1m1 0h3m-29 1h1m1 0h3m1 0h1m1 0h1m5 0h1m1 0h1m1 0h1m4 0h3m2 0h1m-29 1h1m5 0h1m2 0h2m3 0h4m1 0h2m1 0h2m3 0h1m-28 1h7m1 0h1m1 0h1m4 0h3m1 0h2m1 0h1m4 0h2'   # https://html5.plicy.net/GamePlay/244071（segno で作った、訂正レベル M）
# ---- 259. PLiCy 版も、本家と同じ「かざしたものが、そのまま戦う」にする（2027-01-01。作者「PLiCyも頼む」）
#   ・PLiCy の画面は2通り。作品ページに埋め込まれた枠は、PLiCy がカメラを許していない（allow="autoplay" だけ）。「大画面でゲームを遊ぶ」とスマホの一覧からは html5.plicy.net が直接開き、カメラが使える
#   ・HKF：カメラを止められた枠の中か。枠の中では「カメラを開く」の代わりに、スマホで開くQRコードを出し、自由対戦も開いておく。ほかは本家と同じ
#   ・OLDP：2026年12月までの PLiCy 版の並び（今日の一戦・今までの王座・都道府県など）。もう使わない。戻すときは !!window.HK_ORIGIN にする
#   ・カメラの部品（lib/eye・lib/ocr）は本家から読み込む（_headers で許す）。よそのサイトの Worker は直接は作れないので、読み込むだけの小さな Worker をはさむ
def _r(x, y, n=1):
    global code
    assert code.count(x) == n, (x[:60], code.count(x)); code = code.replace(x, y)
for x in ["'hk-src',window.HK_ORIGIN||", "if(!ref&&window.HK_ORIGIN)"]: _r(x, x.replace('window.HK_ORIGIN', '@@HK'))   # 来た元の数え方だけは、載せた場所で決める
_r("const FREE=!!window.HK_ORIGIN;", "const FREE=HKF;")
_r("EYW!==null||window.HK_ORIGIN||", "EYW!==null||"); _r("OCW!==null||window.HK_ORIGIN||", "OCW!==null||")
_r("if(window.HK_ORIGIN){ const e=$('#scan'); if(e) e.hidden=true; } else scIdle();   // よそのサイトに載せた版（PLiCy）では、部品を読み込めないので出さない", "scIdle(); if(HKF) $('#setupx').open=true;")
_r("new Worker('lib/eye/worker.mjs", "hkWorker('lib/eye/worker.mjs"); _r("new Worker('lib/ocr/worker.mjs", "hkWorker('lib/ocr/worker.mjs")
_r("&e='+EY_V,{type:'module'})", "&e='+EY_V)"); _r("&w=1',{type:'module'})", "&w=1')")
_r("base:new URL('./',location.href).href.replace(/[?#].*$/,'')", "base:HKD||new URL('./',location.href).href.replace(/[?#].*$/,'')")
_r("const base=location.origin+location.pathname;", "const base=location.origin+(window.HK_ORIGIN?'/':location.pathname);")   # 共有のリンクに PLiCy の置き場所の道筋が混ざり、開けなかった
_r('<a href="privacy.html" style', '<a href="${HKD}privacy.html"${HKD?\' target="_blank" rel="noopener"\':\'\'} style')
_r('<div id="hkout"><button type="button" class="btn big" id="scopen">${HKB?\'カメラで遊ぶ\':\'カメラを開く\'}</button></div><button type="button" class="btn" id="scbw">${bwLb()}</button>', '${HKF?`<div class="hkqr"><svg viewBox="-3 -3 35 35" role="img" aria-label="スマホで開くQRコード"><path d="M-3-3h35v35h-35z" fill="#fff"/><path stroke="#000" d="' + HKQR + '"/></svg><div><b>スマホで読み取って、カメラをかざす</b><small>このパソコンのカメラなら、下の「大画面でゲームを遊ぶ」から</small></div></div>`:`<div id="hkout"><button type="button" class="btn big" id="scopen">${HKB?\'カメラで遊ぶ\':\'カメラを開く\'}</button></div>`}<button type="button" class="btn${HKF?\' big\':\'\'}" id="scbw">${bwLb()}</button>')
_r("$('#scopen').onclick=()=>HKB?hkOut():scSee(); $('#scbw')", "if($('#scopen')) $('#scopen').onclick=()=>HKB?hkOut():scSee(); $('#scbw')")
_r("HKFR=!window.HK_ORIGIN&&", "HKFR=!@@HK&&")
_r("async function scSee(){ if(HKB)", "async function scSee(){ if(HKF){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return; } if(HKB)")
code = code.replace('window.HK_ORIGIN', 'OLDP').replace('@@HK', 'window.HK_ORIGIN')
_r("const base=location.origin+(OLDP?'/':", "const base=location.origin+(window.HK_ORIGIN?'/':")
code = ("/* 置き場所：別のサイトに載せるときは、HTML 側で window.HK_ORIGIN に本家のアドレスを入れる */\n"
        "const HK_SITE=window.HK_ORIGIN||location.origin, HKD=window.HK_ORIGIN?window.HK_ORIGIN+'/':'', OLDP=false;\n"
        "// カメラを止められた枠の中か（iPhone の Safari には許可を聞く道具がないので、よそのサイトの枠の中なら止められているとみなす）\n"
        "const HKF=!!window.HK_ORIGIN&&(()=>{ try{ const p=document.permissionsPolicy||document.featurePolicy; if(p) return !p.allowsFeature('camera'); }catch(_){} try{ return window.top!==window&&window.top.location.origin!==location.origin; }catch(_){ return true; } })();\n"
        "const hkWorker=u=>{ if(!HKD) return new Worker(u,{type:'module'}); const b=URL.createObjectURL(new Blob(['import '+JSON.stringify(HKD+u)+';'],{type:'text/javascript'})); return new Worker(b,{type:'module'}); };\n"
        + code.replace("'data/", "HKD+'data/").replace('location.origin', 'HK_SITE'))
open(g, 'w', encoding='utf-8').write(code)
gv2 = hashlib.sha1(code.encode('utf-8')).hexdigest()[:10]
html = open(dst, encoding='utf-8').read().replace('<script src="game.js?v=' + gv + '"></script>', '<script src="game.js?v=' + gv2 + '"></script>')
_q = '.hkqr{display:flex;align-items:center;gap:14px;margin-bottom:12px}.hkqr svg{flex:none;width:132px;height:132px;border:2px solid var(--ink);border-radius:8px}.hkqr b{display:block;font-size:17px;line-height:1.5}.hkqr small{display:block;margin-top:6px;color:var(--muted);font-size:13px;line-height:1.5}'
assert html.count('</style>') == 1; html = html.replace('</style>', _q + '\n</style>')
open(dst, 'w', encoding='utf-8').write(html)
pd = os.path.join(os.path.dirname(dst), 'plicy'); os.makedirs(pd, exist_ok=True)
ph = html.replace('<script src="game.js?v=' + gv2 + '"></script>', '<script>window.HK_ORIGIN=\'https://hyakkakenten.com\';</script><script src="game.js?v=' + gv2 + '"></script>')
ph = re.sub(r'<link rel="manifest"[^>]*>\n?', '', ph)
assert ph.count('<a href="privacy.html">') == 1; ph = ph.replace('<a href="privacy.html">', '<a href="https://hyakkakenten.com/privacy.html" target="_blank" rel="noopener">')
for a in ['favicon.ico', 'favicon-32.png', 'favicon-16.png', 'apple-touch-icon.png']: ph = ph.replace('href="' + a + '"', 'href="https://hyakkakenten.com/' + a + '"')
# 見た目の指定は style.css に分ける（PLiCy は index.html を約100KBまでにするよう勧めている。2027-01-01）
_i = ph.index('<style>'); _j = ph.index('</style>', _i); assert ph.count('<style>') == 1
open(os.path.join(pd, 'style.css'), 'w', encoding='utf-8').write(ph[_i + 7:_j].strip() + '\n')
ph = ph[:_i] + '<link rel="stylesheet" href="style.css">' + ph[_j + 8:]
open(os.path.join(pd, 'index.html'), 'w', encoding='utf-8').write(ph)
open(os.path.join(pd, 'game.js'), 'w', encoding='utf-8').write(code)
print('plicy', nd, no, gv2, len(ph))
