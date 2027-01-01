/* 百科拳典の戦闘エンジン（index.html から自動生成。直接編集しない） */
let DATA_BASE='data/', FETCH=u=>fetch(u);

const NOSTAT=(()=>{ try{ const q=new URLSearchParams(location.search).get('nostat'); if(q==='1') localStorage.setItem('hk-nostat','1'); if(q==='0') localStorage.removeItem('hk-nostat'); return localStorage.getItem('hk-nostat')==='1'; }catch(_){ return false; } })();   // 動作確認に使うブラウザは数えない
/* ---------- 記事データ：必要になった記事だけを読み込む ---------- */
const F=[], RV={}; let VER='', N=0, NB=4096, POPULAR=[], EXCL=new Set();
const fnv=t=>{ let h=0x811c9dc5; for(let k=0;k<t.length;k++){ h^=t.charCodeAt(k); h=Math.imul(h,0x01000193)>>>0; } return h>>>0; };
const BUCKET={};   // 読み込んだ振り分けファイル {番号: {記事名: レコード}}
const TIX={};      // 記事名 → 番号
const TIDX={};     // 記事名だけの索引（data/t/）：候補を収録記事に絞るため
async function tindex(k){ if(!TIDX[k]) TIDX[k]=fetch('data/t/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    return new Set(JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text())); }).catch(()=>{ delete TIDX[k]; return new Set(); }); return TIDX[k]; }
async function inData(t){ return (await tindex(fnv(t)%NB)).has(t); }
// 入力に合う候補：Wikipediaの検索候補（読み・転送ページにも強い）から、収録している記事だけを残す
// 部分一致：記事名を2文字ずつに切った索引（data/g/）から、いちばん絞り込める2文字の一覧を取り、全体を含むものだけ残す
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
  const pf=t=>normQ(t).startsWith(n); const all=[...new Set([...b.filter(t=>normQ(t)===n),...a.filter(t=>normQ(t)===n),...b.filter(pf),...a.filter(pf),...b,...a])];   // 完全一致のあとは、よく読まれている順
  return all.filter(t=>!EXCL.has(t)&&!(exclude&&exclude(t))).slice(0,12); }
// 候補リスト：ブラウザごとの絞り込みに左右されないよう自前で出す（タップ・↑↓・Enterで選べる）
const TOUCH=(()=>{ try{ return matchMedia('(pointer: coarse)').matches; }catch(_){ return false; } })();
function fitSugg(inp,ul){ if(ul.hidden) return; const vv=window.visualViewport; const r=inp.getBoundingClientRect();
  const bottom=vv?vv.offsetTop+vv.height:innerHeight; ul.style.maxHeight=Math.max(140,Math.floor(bottom-r.bottom-16))+'px'; }
function liftInput(inp){ if(!TOUCH) return; setTimeout(()=>{ const r=inp.getBoundingClientRect(); const top=window.visualViewport?window.visualViewport.offsetTop:0; if(r.top-top>70) window.scrollBy({top:r.top-top-12,behavior:'smooth'}); },350); }
if(typeof window!=='undefined'&&window.visualViewport){ const re=()=>document.querySelectorAll('.sg').forEach(ul=>{ const i=ul.parentNode.querySelector('input'); if(i) fitSugg(i,ul); }); visualViewport.addEventListener('resize',re); visualViewport.addEventListener('scroll',re); }
function showSugg(inp,ul,list){ ul.innerHTML=list.map((t,i)=>`<li role="option" data-i="${i}">${esc(t)}</li>`).join(''); ul.hidden=!list.length||document.activeElement!==inp; ul._list=list; ul._on=-1; fitSugg(inp,ul);
  if(inp._sg) return; inp._sg=1;
  const pick=t=>{ inp.value=t; ul.hidden=true; inp.dispatchEvent(new Event('change')); };
  ul.addEventListener('mousedown',e=>{ const li=e.target.closest('li'); if(!li) return; e.preventDefault(); pick(ul._list[+li.dataset.i]); });
  inp.addEventListener('blur',()=>setTimeout(()=>{ ul.hidden=true; },150));
  inp.addEventListener('change',()=>{ if(ul._list&&ul._list.includes(inp.value.trim())) ul.hidden=true; });
  inp.addEventListener('focus',()=>{ if(ul._list&&ul._list.length&&inp.value.trim()){ ul.hidden=false; fitSugg(inp,ul); } });
  inp.addEventListener('keydown',e=>{ if(ul.hidden||!ul._list||!ul._list.length) return; const L=ul.querySelectorAll('li');
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){ e.preventDefault(); ul._on=(ul._on+(e.key==='ArrowDown'?1:-1)+L.length)%L.length; L.forEach((x,i)=>x.classList.toggle('on',i===ul._on)); L[ul._on].scrollIntoView({block:'nearest'}); }
    else if(e.key==='Enter'&&ul._on>=0){ e.preventDefault(); pick(ul._list[ul._on]); }
    else if(e.key==='Escape'){ ul.hidden=true; } }); }
const champTitle=()=>THRONE&&THRONE.champ?THRONE.champ.title:null;
// 振り分けファイルは gzip のまま置いてあるので、ブラウザで展開して読む
async function bucket(k){ if(!BUCKET[k]) BUCKET[k]=FETCH(DATA_BASE+'a/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    const ds=new DecompressionStream('gzip'); return JSON.parse((await new Response(r.body.pipeThrough(ds)).text()).replace(/"所属先：/g,'"〜の一部：')); }).catch(e=>{ delete BUCKET[k]; throw e; }); return BUCKET[k]; }
const REDIR={};   // 転送ページの名前 → 転送先の記事名（問い合わせた結果を覚えておく）
function redirTo(t){ if(typeof document==='undefined') return Promise.resolve(null);   /* サーバーでは問い合わせない（ブラウザが正式な記事名で送ってくる） */ if(!(t in REDIR)) REDIR[t]=fetch('https://ja.wikipedia.org/w/api.php?'+new URLSearchParams({action:'query',format:'json',origin:'*',redirects:1,titles:t})).then(r=>r.json()).then(j=>{ const q=j.query||{}; const n=((q.normalized||[])[0]||{}).to||t; return ((q.redirects||[]).find(x=>x.from===n)||{}).to||(n!==t?n:null); }).catch(()=>null); return REDIR[t]; }
async function loadTitle(t,rd){ t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]); if(!t||EXCL.has(t)) return -1; if(TIX[t]!==undefined) return TIX[t];
  const b=await bucket(fnv(t)%NB); const rec=b[t]; if(rec) return register(rec); if(rd) return -1; const to=await redirTo(t); return to&&to!==t?loadTitle(to,1):-1; }

const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const mark=s=>esc(s).replace(/【(.+?)】/g,'<mark>$1</mark>');
const STAT=['HP','攻撃','防御','速さ'], MAX=[130,36,24,30];
const fmt=n=>(+n).toLocaleString('ja-JP');
const ys=y=>y<=-1e8?Math.floor(-y/1e8)+'億年前':y<=-1e4?fmt(Math.round(-y/1e4))+'万年前':y<0?'紀元前'+(-y)+'年':y+'年';

/* ---------- 戦闘エンジン（決定的） ---------- */
const hash=s=>{let h=2166136261; for(const ch of s){h^=ch.codePointAt(0); h=Math.imul(h,16777619)>>>0;} return h;};
const pickT=(arr,key)=>arr[hash(key)%arr.length];
const rival=(i,j)=>RV[Math.min(i,j)+','+Math.max(i,j)]||null;
const QN=i=>+String(F[i][2]).slice(1), lt=(i,j)=>QN(i)<QN(j)||(QN(i)===QN(j)&&i<j), QK=(i,j)=>lt(i,j)?F[i][2]+'/'+F[j][2]:F[j][2]+'/'+F[i][2];
const SUMMON_LINE={
  '本家召喚':'{A}の【{N}】！ 名前の由来、{F}が一瞬だけ駆けつけた。',
  '生みの親召喚':'{A}の【{N}】！ 生みの親の{F}が一瞬だけ駆けつけた。',
  '親分召喚':'{A}の【{N}】！ {F}が丸ごと駆けつけた。',
  'シリーズ召喚':'{A}の【{N}】！ シリーズの{F}が一斉に駆けつけた。',
  '両陣営召喚':'{A}の【{N}】！ 参戦者の{F}が全員駆けつけた。……どちらの味方かは誰にも分からない。'};
/* ---------- 技の候補と、相手に合わせた選択 ---------- */
const EX={}, QT={};
const jn=n=>{ n=+n; if(n<1e4) return (n<10?+n.toFixed(1):Math.round(n)).toLocaleString('ja-JP'); if(n<1e8) return fmt(Math.round(n/1e4))+'万'; if(n<1e12) return fmt(Math.round(n/1e8))+'億'; if(n<1e16) return fmt(Math.round(n/1e12))+'兆'; const e=Math.floor(Math.log10(n)); return '約'+(n/10**e).toFixed(1)+'×10'+String(e).replace(/\d/g,d=>'⁰¹²³⁴⁵⁶⁷⁸⁹'[d]); };
const unitv=(k,v)=>k==='wca'||k==='wse'?v+'個':k==='wim'?v+'枚':k==='wln'?v+'本':k==='_sl'?v+'言語':k==='_ch'?'約'+jn(v)+'文字':k==='_lh'?v+'本':k==='_pv'?'年間'+jn(v)+'回':k.startsWith('P')?fmt(v)+'件':k==='m'?(v<1?Math.round(v*1000)+'g':jn(v)+'kg'):k==='a'?jn(v)+'km²':k==='p'?jn(v)+'人':k==='l'?(v<1?jn(v*1000)+'m':jn(v)+'km'):k==='s'?'時速'+jn(v)+'km':jn(v)+'m';
const AT={'@領土拡大':i=>'面積'+unitv('a',QT[i].a),'@人海戦術':i=>'人口'+unitv('p',QT[i].p),'@のしかかり':i=>'体重'+unitv('m',QT[i].m),'@全長包囲':i=>'全長'+unitv('l',QT[i].l)};
/* ---------- 追加の技（Wikidataの各プロパティと、記事そのもののデータから） ---------- */
const EXT={}, SN={};   /* SN：脚注に添える本文の1文（作り直しで入る） */
const MAP={
 P1552:['K','特徴アピール','特徴','{A}の【{N}】！ 自慢の「{F}」を見せつけて{B}にぶつかる。'],
 P1299:['C','肖像ラッシュ','{A}を描いた作品','{A}の【{N}】！ 記録された{A}の肖像作品{n}点が額縁ごと押し寄せ、{B}に{H}連撃。'],
 P1343:['G','百科事典の権威','掲載している事典','{A}は【{N}】。{F}など記録上{n}冊の事典に載っている権威で身を固め、次の攻撃を{P}%軽減しつつ{B}に一撃。'],
 P793:['K','歴史の重み','重要な出来事','{A}の【{N}】！ 「{F}」を経験した歴史の重みで{B}を押しつぶす。'],
 P186:['S','素材召喚','材料','{A}の【{N}】！ {A}を形作る{F}が飛び出してきた。'],
 P166:['G','受賞歴のオーラ','受賞','{A}は【{N}】。{F}など記録された受賞{n}件のオーラをまとい、次の攻撃を{P}%軽減しつつ{B}に一撃。'],
 P22:['S','父召喚','父','{A}の【{N}】！ 父の{F}が駆けつけた。'],
 P25:['S','母召喚','母','{A}の【{N}】！ 母の{F}が駆けつけた。'],
 P40:['C','子だくさん','子','{A}の【{N}】！ 記録上の子ども{n}人が一斉に{B}へ飛びかかり、{H}連撃。'],
 P3373:['S','兄弟召喚','きょうだい','{A}の【{N}】！ きょうだいの{F}が加勢に来た。'],
 P1066:['S','師匠召喚','師匠','{A}の【{N}】！ 師匠の{F}が駆けつけ、手本を見せる。'],
 P802:['C','弟子軍団','弟子','{A}の【{N}】！ 記録上の弟子{n}人が師匠のために総出で{H}連撃。'],
 P737:['S','リスペクト召喚','影響を受けたもの','{A}の【{N}】！ 影響を受けた{F}の力を借りる。'],
 P463:['S','仲間召喚','所属グループ','{A}の【{N}】！ 所属する{F}の仲間が駆けつけた。'],
 P69:['S','母校の応援','出身校','{A}の【{N}】！ 母校の{F}から応援団が駆けつけた。'],
 P108:['S','職場の同僚','勤務先','{A}の【{N}】！ 勤め先の{F}から同僚が駆けつけた。'],
 P1412:['C','多言語詠唱','使える言語','{A}の【{N}】！ {F}など記録上{n}か国語でまくし立て、{H}連撃。'],
 P106:['C','肩書きラッシュ','職業',['{A}の【{N}】！ {F}など記録上{n}個の肩書きを次々に名乗り、{H}連撃。','{A}の【{N}】！ 名刺を{n}枚。{F}などの肩書きを一枚ずつ差し出しながら、{H}連撃。']],
 P101:['K','専門分野','専門分野','{A}の【{N}】！ 専門の{F}で{B}を論破する。'],
 P2579:['K','専門分野','研究分野','{A}の【{N}】！ 専門の{F}で{B}を論破する。'],
 P800:['S','代表作召喚','主要作品','{A}の【{N}】！ 代表作の{F}が飛び出してきた。'],
 P1441:['S','出演作召喚','登場する作品','{A}の【{N}】！ 出演した{F}の仲間たちが駆けつけた。'],
 P136:['K','ジャンルで殴る','ジャンル',['{A}の【{N}】！ {F}の作法で{B}を殴る。','{A}の【{N}】！ ジャンルは{F}。その流儀のまま{B}に殴りかかる。']],
 P1830:['S','所有物召喚','所有物','{A}の【{N}】！ 持ち物の{F}を投げつけた。'],
 P127:['S','持ち主召喚','所有者','{A}の【{N}】！ 持ち主の{F}が駆けつけた。'],
 P84:['S','設計者召喚','設計','{A}の【{N}】！ 設計した{F}が図面を片手に駆けつけた。'],
 P149:['G','様式美','建築様式','{A}は【{N}】。{F}の様式美で身を固め、次の攻撃を{P}%軽減しつつ{B}に一撃。'],
 P1435:['G','文化財バリア','遺産保護指定','{A}は【{N}】。{F}として守られ、次の攻撃を{P}%軽減しつつ{B}に一撃。'],
 P366:['K','本来の用途','用途','{A}の【{N}】！ 本来の用途「{F}」を発揮して{B}に襲いかかる。'],
 P2283:['S','道具召喚','使用するもの','{A}の【{N}】！ 愛用の{F}を取り出した。'],
 P1365:['S','先代召喚','先代','{A}の【{N}】！ 先代の{F}が駆けつけた。'],
 P156:['S','後継召喚','後継','{A}の【{N}】！ 後継の{F}が駆けつけた。'],
 P4969:['C','派生作品ラッシュ','派生作品','{A}の【{N}】！ {F}など登録された派生作品{n}本が押し寄せ、{H}連撃。'],
 P1034:['H','腹ごしらえ','主な食べ物','{A}の【{N}】。好物の{F}を食べてHPを{R}回復し、{B}を小突く。'],
 P397:['S','母天体召喚','母天体','{A}の【{N}】！ 周りを回っている{F}が引力で加勢した。'],
 P398:['C','衛星ラッシュ','子天体','{A}の【{N}】！ {F}など登録された{n}個の天体を従えて{H}連撃。'],
 P47:['S','お隣さん召喚','お隣','{A}の【{N}】！ お隣の{F}が駆けつけた。'],
 P150:['C','配下動員','配下の行政区画','{A}の【{N}】！ {F}など配下の{n}区画を動員して{H}連撃。'],
 P190:['S','姉妹都市召喚','姉妹都市','{A}の【{N}】！ 姉妹都市の{F}が駆けつけた。'],
 P1376:['K','首都の威光','首都','{A}の【{N}】！ {F}の首都としての威光で{B}を圧倒する。'],
 P206:['L','地の利','隣接する水域','{A}の【{N}】。{F}に{B}を誘い込み、足止めしたところを殴る。'],
 P706:['L','地の利','位置する地形','{A}の【{N}】。{F}に{B}を誘い込み、足止めしたところを殴る。'],
 P610:['S','最高地点召喚','最も高い地点','{A}の【{N}】！ いちばん高い{F}から飛び降りてきた。'],
 P2348:['K','時代の空気','時代','{A}の【{N}】！ {F}の空気をまとって{B}にぶつかる。'],
 P135:['K','ムーブメント','ムーブメント','{A}の【{N}】！ {F}の勢いに乗って{B}を押し流す。'],
 P178:['S','開発元召喚','開発元','{A}の【{N}】！ 開発元の{F}が駆けつけた。'],
 P176:['S','製造元召喚','製造元','{A}の【{N}】！ 製造元の{F}が駆けつけた。'],
 P375:['S','ロケット召喚','打ち上げロケット','{A}の【{N}】！ 打ち上げた{F}が火を噴いて突っ込んだ。'],
 P3342:['S','キーパーソン召喚','重要な人物','{A}の【{N}】！ 重要人物の{F}が駆けつけた。'],
 P19:['S','地元の声援','生まれた場所','{A}の【{N}】！ 生まれ故郷の{F}から声援が届いた。'],
 P61:['S','発見者召喚','発見者・発明者','{A}の【{N}】！ 見つけてくれた{F}が駆けつけた。'],
 P941:['S','元ネタ召喚','着想を得たもの','{A}の【{N}】！ 元ネタの{F}が駆けつけた。'],
 P2670:['C','部品ラッシュ','含む部分','{A}の【{N}】！ {F}など登録された{n}種類の部品が飛び散り、{H}連撃。'],
 P1344:['S','参加イベント召喚','参加したイベント','{A}の【{N}】！ 参加した{F}の熱気を持ち込んだ。'],
 P937:['L','ホームグラウンド','活動地','{A}の【{N}】。慣れ親しんだ{F}に{B}を誘い込み、足止めして殴る。']};
const SENS=/事件|空襲|暗殺|爆撃|襲撃|の死|ショック|窃盗|ヴァンダリズム|火災|攻囲|包囲|遭難|クーデター|コミューン|処刑|戦争$|占領|題材とした/;
const KMAP={S:'SUMMON',C:'MULTI',G:'GUARD',K:'STRIKE',H:'HEAL',L:'SLOW'};
const cntT=(n,cuts)=>{ let t=0; for(const c of cuts){ if(n>=c) t++; } return t; };
const WP={};
const GEN={};   // 汎用技の素材（分類・別名・作成日・保守タグ・座標・見出し名・カテゴリ名・外部リンク・所在地・本業）
const GENN=new Set(['正体開示','分身の術','外部リンク渡り','地元召喚','本業','要出典','書きかけ指摘','古参の貫禄','北から目線']);
const META=[], CNT=[];
function prepMeta(i){ META[i]=null; CNT[i]={};
  for(const e of (EXT[i]||[])){ if(e[0]==='_m'){ META[i]={sl:e[1],ch:Math.round(e[2]/3),lh:e[3],lhp:e[4],pv:e[5]}; continue; } CNT[i][e[0]]=e[1]; } }
function extMoves(i){ const out=[];
  for(const e of (EXT[i]||[])){ if(e[0]==='_m') continue; const def=MAP[e[0]]; if(!def) continue;
    const [code,name,lab,tpl]=def; let names=e[2].filter(x=>!SENS.test(Array.isArray(x)?x[0]:x)); if(!names.length) continue;
    const n=e[1]; const disp=names.map(x=>Array.isArray(x)?x[0]:x);
    const kind=KMAP[code]; const T=code==='C'?Math.min(5,1+Math.log2(n)/1.3):code==='G'?Math.min(5,1+Math.log2(n)):3;
    const card=lab+'：'+disp.join('、')+(n>disp.length?' など記録上'+n+'件':'');
    const shown=code==='G'||code==='C'?disp.slice(0,1):disp;
    const line=[].concat(tpl).map(t=>t.replace(/\{F\}/g,shown.join('・')).replace(/\{n\}/g,fmt(n)));
    out.push([kind,name,disp.join('と'),card,+T.toFixed(2),code==='S'||code==='H'?1:0,line,code==='S'?names:undefined]); }
  const m=META[i]; if(m){
    out.push(['STRIKE','長文で殴る','約'+jn(m.ch)+'文字','日本語版の記事：約'+jn(m.ch)+'文字',cntT(m.ch,[3000,10000,30000,60000,100000]),0,['{A}の【{N}】！ 約'+jn(m.ch)+'文字の記事本文を丸ごと{B}に叩きつける。','{A}の【{N}】！ 約'+jn(m.ch)+'文字の本文を、冒頭から脚注まで一気に{B}へぶつける。','{A}の【{N}】！ 約'+jn(m.ch)+'文字。{B}が読み終わる前に殴り終わっている。'],'meta']);
    out.push(['BIND','リンク網','被リンク'+m.lh+(m.lhp?'以上':''),'この記事へのリンク：'+m.lh+'本'+(m.lhp?'以上':''),cntT(m.lh,[20,60,150,300,500]),0,['{A}の【{N}】！ '+m.lh+'本'+(m.lhp?'以上':'')+'の被リンクで{B}を縛り上げる。{B}の動きが鈍った。','{A}の【{N}】！ 自分を指す'+m.lh+'本'+(m.lhp?'以上':'')+'のリンクを投げ縄にして{B}を捕まえる。{B}の動きが鈍った。','{A}の【{N}】！ '+m.lh+'本'+(m.lhp?'以上':'')+'のリンク元から一斉に糸が伸び、{B}に絡みつく。{B}の動きが鈍った。'],'meta']);
    out.push(['MULTI','注目の視線','年間'+jn(m.pv)+'回','1年間の閲覧数：'+jn(m.pv)+'回',cntT(m.pv,[1e4,5e4,2e5,6e5,2e6]),0,['{A}の【{N}】！ 年間'+jn(m.pv)+'回読まれた視線が{B}に突き刺さり、{H}連撃。','{A}の【{N}】！ 1年で'+jn(m.pv)+'回開かれたページから、読者の視線が{B}へ。{H}連撃。','{A}の【{N}】！ 年間'+jn(m.pv)+'回の閲覧。その視線がすべて{B}に向き、{H}連撃。'],'meta']); }
  const w=WP[i]; if(w){ const [ca,ln,lc,im,se]=w;
    const g0=GEN[i]||{};
    if(ca>=2) out.push(['BIND','カテゴリ包囲','カテゴリ'+ca+'個','属するカテゴリ：'+ca+'個'+(g0.cc?'（'+g0.cc.join('、')+'など）':''),cntT(ca,[3,6,10,15,25]),0,g0.cc?['{A}の【{N}】！ 「'+g0.cc[0]+'」「'+g0.cc[1]+'」など'+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。','{A}の【{N}】！ 「'+g0.cc[0]+'」にも「'+g0.cc[1]+'」にも属する顔の広さで、'+ca+'方向から{B}を囲む。{B}の動きが鈍った。']:['{A}の【{N}】！ '+ca+'個のカテゴリで{B}を分類し尽くす。{B}の動きが鈍った。','{A}の【{N}】！ '+ca+'個のカテゴリが四方から{B}を囲む。{B}の動きが鈍った。'],'wp']);
    if(se>=3) out.push(['MULTI','見出し連打','見出し'+se+'個','記事の見出し：'+se+'個'+(g0.h?'（'+g0.h.join('、')+'など）':''),cntT(se,[3,6,10,15,25]),0,g0.h?['{A}の【{N}】！ 「'+g0.h.join('」「')+'」……記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。','{A}の【{N}】！ 目次を開くと「'+g0.h.join('」「')+'」……見出し'+se+'個が順番に飛んでくる。{H}連撃。']:['{A}の【{N}】！ 記事の見出し'+se+'個を次々に叩きつけ、{H}連撃。','{A}の【{N}】！ 目次に並ぶ見出し'+se+'個が順番に飛んでくる。{H}連撃。'],'wp']);
    if(ln>=5) out.push(['SLOW','リンク乱打','リンク'+ln+(lc?'本以上':'本'),'記事から出ているリンク：'+ln+(lc?'本以上':'本'),cntT(ln,[20,60,150,300,500]),0,['{A}の【{N}】。記事から伸びる'+ln+(lc?'本以上':'本')+'のリンクで{B}を迷子にさせ、そこを殴る。','{A}の【{N}】。'+ln+(lc?'本以上':'本')+'のリンクを次々に踏ませて{B}を寄り道させ、行動が遅れたところを殴る。'],'wp']);
    if(im>=1) out.push(['STRIKE','画像攻撃','画像'+im+'枚','記事の画像：'+im+'枚',cntT(im,[1,3,6,12,25]),0,'{A}の【{N}】！ 記事に貼られた'+im+'枚の画像を{B}に投げつける。','wp']); }
  const g=GEN[i]; if(g){
    if(g.c) out.push(['STRIKE','正体開示',g.c,'Wikidataでの分類：'+g.c,g.cf||0,0,['{A}の【{N}】！ その正体は「'+g.c+'」。意表を突かれた{B}に一撃。','{A}の【{N}】。「実は、'+g.c+'なんです」——{B}が戸惑った隙に殴る。','{A}の【{N}】！ Wikidataが告げる。{A}は「'+g.c+'」である、と。返す言葉のない{B}に一撃。','{A}の【{N}】。名札に「'+g.c+'」と書いてある。それを見せつけながら{B}を殴る。'],'gen']);
    if(g.r){ const al=g.r.slice(1).map(x=>'「'+x+'」').join(''); out.push(['MULTI','分身の術','別名'+g.r[0]+'個','別名（転送ページ）：'+g.r.slice(1).join('、')+(g.r[0]>g.r.length-1?' など'+g.r[0]+'個':''),cntT(g.r[0],[1,2,4,8,15]),0,['{A}の【{N}】！ '+al+(g.r[0]>g.r.length-1?'など':'')+g.r[0]+'個の別名に分身して、{H}連撃。','{A}の【{N}】！ '+al+(g.r[0]>g.r.length-1?'など':'')+'——転送ページ'+g.r[0]+'個ぶんの{A}が現れ、{H}連撃。','{A}の【{N}】！ どの名前で検索しても{A}にたどり着く。'+al+(g.r[0]>g.r.length-1?'など':'')+g.r[0]+'個の別名で{H}連撃。'],'gen']); }
    if(g.x) out.push(['HASTE','外部リンク渡り','外部リンク'+g.x+'本','記事の外部リンク：'+g.x+'本',cntT(g.x,[3,8,15,30,60]),0,['{A}の【{N}】。記事から張られた外部リンク'+g.x+'本を飛び石にして{B}の背後へ回り込み、一撃。勢いで次の行動が早まる。','{A}の【{N}】。外部リンク'+g.x+'本を次々にたどって会場の外を一周し、{B}の背後から一撃。勢いで次の行動が早まる。','{A}の【{N}】。外部リンク'+g.x+'本を踏み台に跳び上がり、{B}の頭上から一撃。勢いで次の行動が早まる。','{A}の【{N}】。記事の外へ出ていく'+g.x+'本のリンクを渡り歩き、思わぬ方向から{B}に一撃。勢いで次の行動が早まる。'],'gen']);
    if(g.loc) out.push(['SUMMON','地元召喚',g.loc[0],'所在地：'+g.loc[0],2,1,'{A}の【{N}】！ 所在地の'+g.loc[0]+'が丸ごと駆けつけた。',[[g.loc[0],g.loc[1],g.loc[2]]]]);
    if(g.job) out.push(['STRIKE','本業',g.job,'職業：'+g.job,2.5,0,['{A}の【{N}】！ '+g.job+'としての本領を発揮して{B}に挑む。','{A}の【{N}】！ 職業欄には「'+g.job+'」。その肩書きのまま{B}を殴る。','{A}の【{N}】！ '+g.job+'として磨いた腕を、なぜか{B}を殴ることに使う。'],'gen']); }
  return out; }

/* 数値データ（QT）から、まだ持っていない基本の技を補う。事実の表記もQTから作り直す */
const tierL=(x,cuts)=>{ if(!(x>0)) return 0; const f=v=>Math.log10(v), X=f(x), K=cuts.map(f); if(X<K[0]) return 0; for(let k=0;k<K.length-1;k++) if(X<K[k+1]) return k+1+(X-K[k])/(K[k+1]-K[k]); return 5; };
const PLAIN=[['h','急降下','STRIKE',v=>'高さ'+unitv('h',v),[0.35,1.11,2.315,30,102]],['e','標高落とし','STRIKE',v=>'標高'+jn(v)+'m',[18,128,353,924,1751]],['m','のしかかり','STRIKE',v=>'体重'+unitv('m',v),[0.129,52.4,8100,5.62e27,3.62e30]],
  ['a','領土拡大','SLOW',v=>'面積'+unitv('a',v),[3.81,28.47,235.12,2336,15101]],['p','人海戦術','MULTI',v=>'人口'+unitv('p',v),[741,4562,28522,178380,1131016]],['l','全長包囲','BIND',v=>'全長'+unitv('l',v),[0.1,1,10,100,1000]],
  ['d','深淵送り','STRIKE',v=>'最大水深'+jn(v)+'m',[5,20,50,100,500]],['s','全力疾走','HASTE',v=>unitv('s',v),[30,46.3,66.7,160.9,592]]];
const CLASH={'急降下':['h','高さ'],'標高落とし':['e','標高'],'のしかかり':['m','重さ'],'領土拡大':['a','面積'],'人海戦術':['p','人口'],'全長包囲':['l','長さ'],'深淵送り':['d','水深'],'全力疾走':['s','速さ']};
function plainMoves(i){ const q=QT[i]; if(!q) return []; const out=[];
  for(const [k,name,kind,fx,cuts] of PLAIN){ if(!(q[k]>0)) continue; if(k==='l'&&q[k]<1) continue; const fact=fx(q[k]); out.push([kind,name,fact,fact,+tierL(q[k],cuts).toFixed(2),0,0]); }
  return out; }
const POOL=[];
function makePool(i){ const f=F[i]; const out=[...f[7]]; const have=new Set(out.map(m=>m[1]));
  for(const m of (EX[i]||[])){ if(have.has(m[1])) continue; const mm=[...m]; if(String(mm[2]).startsWith('@')){ const g=AT[mm[2]]; if(!g||!QT[i]) continue; mm[2]=mm[3]=g(i); } out.push(mm); have.add(m[1]); }
  for(const m of plainMoves(i)){ const k=out.findIndex(x=>x[1]===m[1]); if(k>=0){ out[k]=[...out[k]]; out[k][2]=out[k][3]=m[2]; } else { out.push(m); have.add(m[1]); } }
  for(const m of extMoves(i)){ if(have.has(m[1])) continue; out.push(m); have.add(m[1]); }
  return out; }
const dimv=(i,k)=>{ if(k.startsWith('w')){ const w=WP[i]; if(!w) return null; const v=k==='wca'?w[0]:k==='wse'?w[4]:k==='wim'?w[3]:(w[2]?null:w[1]); return v>0?v:null; } if(k.startsWith('_')){ const m=META[i]; if(!m) return null; if(k==='_sl') return null; const v=k==='_ch'?m.ch:k==='_pv'?m.pv:(m.lhp?null:m.lh); return v>0?v:null; } if(k.startsWith('P')){ const v=CNT[i][k]; return v>0?v:null; } const q=QT[i]; if(!q) return null; if(k==='h'){ const v=q.h!==undefined?q.h:(q.l===undefined?q.e:undefined); return v>0?v:null; } const v=q[k]; return v>0?v:null; };
const DIMS={h:{lab:'高さ',plain:['急降下','標高落とし'],kind:'STRIKE',name:'見下ろし',line:['{A}の【{N}】！ {B}の{R}の高さから見下ろし、そのまま踏みつける。','{A}の【{N}】！ {B}の{R}の高さ。見上げる{B}の首が痛くなったところを踏みつける。','{A}の【{N}】！ {B}の{R}の高さから、文字どおり上から目線で殴る。']},
  m:{lab:'重さ',plain:['のしかかり'],kind:'STRIKE',name:'重量差',line:'{A}の【{N}】！ {B}の{R}の重さでのしかかる。'},
  a:{lab:'面積',plain:['領土拡大'],kind:'SLOW',name:'面積マウント',line:'{A}の【{N}】！ {B}を{C}個並べられる広さに{B}が迷い込む。行動が遅れたところを殴る。'},
  p:{lab:'人口',plain:['人海戦術'],kind:'MULTI',name:'数の暴力',line:['{A}の【{N}】！ {B}の{R}の人数で押し寄せ、{H}連撃。','{A}の【{N}】！ {B}の{R}の人口が一斉に動き出し、{H}連撃。','{A}の【{N}】！ 住民を数えれば{B}の{R}。その全員で{H}連撃。']},
  l:{lab:'長さ',plain:['全長包囲'],kind:'BIND',name:'長さ比べ',line:'{A}の【{N}】！ {B}の{R}の長さでぐるぐる巻きにする。{B}の動きが鈍った。'},
  s:{lab:'速さ',plain:['全力疾走'],kind:'HASTE',name:'置き去り',line:'{A}の【{N}】！ {B}の{R}の速さで駆け抜けながら体当たり。勢いで次の行動が早まる。'},
  _ch:{lab:'記事の文字数',plain:['長文で殴る'],kind:'STRIKE',name:'文字数マウント',line:['{A}の【{N}】！ {B}の{R}の文字数を誇る記事の重みでのしかかる。','{A}の【{N}】！ {B}の{R}の本文を一冊に綴じて、その角で殴る。','{A}の【{N}】！ 「続きを読む」が終わらない。{B}の{R}の文字数で押しつぶす。','{A}の【{N}】！ {B}の{R}の加筆の積み重ねを、そのまま重みにして叩きつける。'],meta:1},
  _lh:{lab:'被リンク数',plain:['リンク網'],kind:'BIND',name:'人脈マウント',line:['{A}の【{N}】！ {B}の{R}の被リンクで張り巡らせた網で縛る。{B}の動きが鈍った。','{A}の【{N}】！ {B}の{R}の記事から名前を呼ばれる人脈で、{B}を取り囲む。{B}の動きが鈍った。','{A}の【{N}】！ 「リンク元」を開けば{B}の{R}。その顔の広さで{B}を縛る。{B}の動きが鈍った。'],meta:1},
  _pv:{lab:'閲覧数',plain:['注目の視線'],kind:'MULTI',name:'閲覧数マウント',line:['{A}の【{N}】！ {B}の{R}読まれている人気で押し寄せ、{H}連撃。','{A}の【{N}】！ {B}の{R}の閲覧数。読者の視線が束になって、{H}連撃。','{A}の【{N}】！ 「{B}より{R}読まれています」——アクセス数を背負って{H}連撃。','{A}の【{N}】。{B}の{R}の読者が一斉にページを開き、{H}連撃。'],meta:1},
  wca:{lab:'カテゴリの数',plain:['カテゴリ包囲'],kind:'STRIKE',name:'カテゴリ数マウント',line:['{A}の【{N}】！ {B}の{R}のカテゴリに顔を出している顔の広さで殴る。','{A}の【{N}】！ {B}の{R}のカテゴリに名を連ねる顔の広さで、正面から殴る。','{A}の【{N}】！ 「どの分類にも顔が利く」——{B}の{R}のカテゴリを背負って殴る。','{A}の【{N}】！ {B}の{R}のカテゴリから知り合いを総動員する勢いで殴る。'],wp:1},
  wse:{lab:'見出しの数',plain:['見出し連打'],kind:'STRIKE',name:'見出し数マウント',line:'{A}の【{N}】！ {B}の{R}の見出しで章立てした構成力で殴る。',wp:1},
  wim:{lab:'画像の数',plain:['画像攻撃'],kind:'STRIKE',name:'画像数マウント',line:'{A}の【{N}】！ {B}の{R}の画像で視覚的に圧倒する。',wp:1},
  wln:{lab:'記事から出ているリンクの数',plain:['リンク乱打'],kind:'SLOW',name:'リンク数マウント',line:['{A}の【{N}】。{B}の{R}のリンクで道案内して迷わせ、そこを殴る。','{A}の【{N}】。{B}の{R}のリンクで作った迷路に{B}を誘い込み、行動が遅れたところを殴る。','{A}の【{N}】。「詳しくはこちら」「関連項目も参照」——{B}の{R}のリンクで寄り道させ、そこを殴る。','{A}の【{N}】。{B}の{R}のリンクを次々に踏ませて記事の外へ連れ出し、戻ってきたところを殴る。'],wp:1},
  P40:{lab:'子どもの数',plain:['子だくさん'],kind:'MULTI',name:'子だくさんマウント',line:'{A}の【{N}】！ 記録上{B}の{R}の子どもを引き連れて{H}連撃。'},
  P800:{lab:'主要作品の数',plain:[],kind:'STRIKE',name:'代表作マウント',line:'{A}の【{N}】！ {B}の{R}の代表作を並べて殴る。'},
  P166:{lab:'受賞の数',plain:['受賞歴のオーラ'],kind:'STRIKE',name:'受賞歴マウント',line:'{A}の【{N}】！ 記録上{B}の{R}の勲章をじゃらじゃら鳴らして殴る。'},
  P1343:{lab:'載っている事典の数',plain:['百科事典の権威'],kind:'STRIKE',name:'事典掲載マウント',line:'{A}の【{N}】！ {B}の{R}の事典に載っている権威で殴る。'},
  P106:{lab:'肩書きの数',plain:['肩書きラッシュ'],kind:'STRIKE',name:'肩書きマウント',line:'{A}の【{N}】！ 記録上{B}の{R}の肩書きを名乗って圧をかける。'},
  P398:{lab:'従える天体の数',plain:['衛星ラッシュ'],kind:'MULTI',name:'子分マウント',line:'{A}の【{N}】！ 記録上{B}の{R}の天体を従えて{H}連撃。'},
  P190:{lab:'姉妹都市の数',plain:['姉妹都市召喚'],kind:'STRIKE',name:'姉妹都市マウント',line:'{A}の【{N}】！ 記録上{B}の{R}の姉妹都市から援軍を呼んで殴る。'}};
const ratioTxt=r=>r<100?r.toFixed(1)+'倍':r<1e4?fmt(Math.round(r))+'倍':jn(r)+'倍';
const countTxt=r=>r<1e4?fmt(Math.round(r)):jn(r);
/* 相手 j に対して記事 i が使う3つの技を選ぶ（同じ組み合わせなら必ず同じ） */
const PICK={}, SB=[], SK=[], SQ=[];   // SQ：必殺技のもとになった本文の一文 {t 一文, k 言葉}
   // SK：必殺技 [技の名前, 珍しさ]
const skX=v=>0.8+0.4*v, SKC=[.6,.8,1,1.2];   // SKC：何回目の行動で打つかによる、必殺技の威力の倍率

// SB：1試合で使う技の段階の合計（配布データの sb）
// 技の段階を、合計が sb になるように配り直す。事実の技を厚く、記事データの技は薄く。1つの上限は5で、あふれたぶんはほかの技へ回す
const pgMv=m=>m[7]==='meta'||m[7]==='wp'||m[1]==='分身の術'||m[1]==='外部リンク渡り';
function dealT(i,l){ if(!SB[i]||!l.length) return l; let h=SK[i]?l.findIndex(m=>m[1]===SK[i][0]):-1; if(h<0) h=Math.max(0,l.findIndex(m=>m[0]!=='SENIORITY'));
  const top=[...l[h]]; top[4]=3; top[9]=SK[i]?SK[i][1]:2; if(SQ[i]&&SK[i][2]&&top[1]===SK[i][0]){ top[2]=SQ[i].k; top[3]=String(top[3]||'記事の本文').split('：')[0]+'：'+SQ[i].k; } const o=dealO(i,l.filter((_,k)=>k!==h)); o.splice(2,0,top); return o; }
function dealO(i,l){ const w=l.map(m=>m[0]==='SENIORITY'||m[0]==='NAME'?0:(pgMv(m)?.4:1)*Math.max(.5,m[4])), t=w.map(()=>0); let left=SB[i], act=w.map((x,k)=>x>0?k:-1).filter(k=>k>=0);
  while(act.length&&left>1e-6){ const s=act.reduce((a,k)=>a+w[k],0), over=act.filter(k=>left*w[k]/s>=5); if(!over.length){ act.forEach(k=>t[k]=left*w[k]/s); break; } over.forEach(k=>{ t[k]=5; left-=5; }); act=act.filter(k=>!over.includes(k)); }
  return l.map((m,k)=>{ if(!w[k]) return m; const c=[...m]; c[4]=+t[k].toFixed(2); return c; }); }
const MVN={"job":{"サッカー選手":"ボレーシュート","政治家":"所信表明演説","野球選手":"フルスイング","プロ野球選手":"フルスイング","俳優":"迫真の演技","舞台俳優":"迫真の演技","実業家":"敵対的買収","武将":"鬨の声","アナウンサー":"滑舌アタック","軍人":"突撃命令","ラグビーユニオン選手":"タックル","日本の漫画家":"集中線","日本の声優":"イケボ","バスケットボール選手":"ダンクシュート","画家":"一筆入魂","歌手":"熱唱","小説家":"伏線回収","ボクサー":"右ストレート","歴史家":"史料批判","バレーボール選手":"スパイク","フィギュアスケート選手":"4回転ジャンプ","プロレスラー":"ラリアット","柔道家":"一本背負い","教員":"チョーク投げ","作曲家":"転調","経済学者":"見えざる手","貴種":"家柄マウント","力士":"突っ張り","ジャーナリスト":"スクープ","陸上競技選手":"スタートダッシュ","短距離走選手":"スタートダッシュ","外交官":"遺憾の意","武士":"居合斬り","侍":"抜刀","著作家":"書き下ろし","作家":"書き下ろし","官僚":"前例主義","統治者":"勅令","国王":"勅令","君主":"御前会議","建築家":"構造計算","自転車競技選手":"ペダリング","お笑いタレント":"ツッコミ","落語家":"オチ","シンガーソングライター":"弾き語り","経営者":"経営判断","音楽家":"フォルテッシモ","アメリカンフットボール選手":"ブリッツ","詩人":"韻律","騎手":"ムチ一閃","総合格闘家":"パウンド","格闘家":"必殺の拳","イラストレーター":"線画","医師":"診断","テニス選手":"サービスエース","哲学者":"問い直し","写真家":"シャッターチャンス","タレント":"営業スマイル","研究者":"査読","翻訳家":"超訳","アイドル":"ファンサ","映画監督":"カット！","子役":"天才子役の涙","弁護士":"異議あり","顧問弁護士":"契約条項","政治学者":"世論調査","脚本家":"どんでん返し","ファッションモデル":"ランウェイ","モデル":"決めポーズ","グラビアアイドル":"表紙飾り","言語学者":"品詞分解","競泳選手":"バタフライ","エンジニア":"デバッグ","士官":"号令","社会学者":"フィールドワーク","心理学者":"心理分析","教育者":"説教","ハンドボール選手":"ジャンプシュート","ゴルファー":"ドライバーショット","プロゴルファー":"ドライバーショット","物理学者":"相対性理論","化学者":"化学反応","競艇選手":"ターン","芸術家":"アート爆発","軍事指導者":"作戦指揮","テレビプロデューサー":"視聴率","俳人":"五七五","ラジオパーソナリティ":"深夜トーク","科学者":"仮説検証","彫刻家":"削り出し","カーレーサー":"ドリフト","レーシングドライバー":"オーバーテイク","数学者":"証明終わり","オートバイレーサー":"ウィリー","ピアニスト":"超絶技巧","歌人":"三十一文字","評論家":"辛口批評","文芸評論家":"辛口批評","音楽評論家":"辛口批評","指揮者":"タクト","競輪選手":"まくり","卓球選手":"スマッシュ","バドミントン選手":"スマッシュ","棋士":"王手","プロ囲碁棋士":"神の一手","囲碁棋士":"神の一手","天文学者":"天体観測","キックボクサー":"ハイキック","裁判官":"判決","映画プロデューサー":"製作総指揮","書家":"一筆","法学者":"条文解釈","アイスホッケー選手":"スラップショット","オペラ歌手":"アリア","アマチュアレスラー":"タックル","ギタリスト":"速弾き","スキージャンプ選手":"K点越え","銀行家":"貸し剥がし","公卿":"和歌","ヴァイオリニスト":"ビブラート","空手家":"正拳突き","歌舞伎役者":"見得を切る","飛行士":"急上昇","ドラマー":"ドラムロール","起業家":"ピボット","音楽プロデューサー":"ミリオンヒット","作詞家":"サビ","編集者":"赤入れ","ゲームデザイナー":"難易度調整","ダンサー":"ターン","随筆家":"つれづれ","アニメーター":"作画","デザイナー":"レイアウト","グラフィックデザイナー":"レイアウト","陶芸家":"ろくろ","演出家":"ダメ出し","器械体操選手":"月面宙返り","放送作家":"ネタ出し","スピードスケート選手":"インコース","ラッパー":"韻","浮世絵師":"大首絵","探検家":"未踏到達","調教師":"仕上げ","手品師":"種明かし","行司":"軍配","天気キャスター":"晴れ予報","ディスクジョッキー":"スクラッチ","考古学者":"発掘","植物学者":"新種記載","生物学者":"観察記録","医学者":"臨床試験","サッカー指導者":"戦術ボード","コーチ":"檄","撮影監督":"長回し","計算機科学者":"アルゴリズム","機械工学者":"歯車","土木技師":"護岸工事","歯科医師":"抜歯","レースクイーン":"パラソル","公務員":"窓口対応","地方公務員":"窓口対応","ファッションデザイナー":"コレクション","ノンフィクション作家":"取材","ライトノベル作家":"長いタイトル","映像作家":"長回し","地理学者":"地図","農学者":"品種改良","経営理論家":"フレームワーク","大学教員":"休講","編集技師":"カット割り"},"cls":{"企業":"株式公開","シングル":"サビの連打","アルバム":"全曲再生","映画":"クライマックス","テレビ番組":"視聴率","タクソン":"学名詠唱","道路":"渋滞","日本の廃止市区町村":"合併","鉄道駅":"駆け込み乗車","コンピュータゲーム":"コンティニュー","日本の連載漫画":"次号予告","日本の小学校":"チャイム","音楽グループ":"ユニゾン","ラジオ番組":"はがき職人","文学作品":"名文","町丁":"回覧板","仏教寺院":"鐘の音","テレビ番組シリーズ":"最終回","スポーツシーズン":"優勝争い","化学的実体の種類":"化学反応","音楽作品/楽曲":"サビ","歌":"大合唱","日本の中学校":"校内放送","神社":"柏手","ウマ":"末脚","日本の高等学校":"甲子園","集落":"寄り合い","地下鉄・都市高速鉄道の駅":"ラッシュアワー","絵画作品":"額縁","川":"氾濫","山":"落石","活火山":"噴火","火山":"噴火","成層火山":"噴火","サッカークラブ":"サポーターの声援","組織":"根回し","鉄道車両の形式":"警笛","小惑星":"衝突","大字":"境界線","車種":"アクセル全開","オリンピック選手団":"入場行進","インターチェンジ":"合流","架空の人":"設定盛り","雑誌":"袋とじ","ビデオアルバム":"特典映像","化石タクソン":"発掘","島":"孤島の守り","郵便局":"速達","病院":"ナースコール","都市":"再開発","鉄道路線":"ダイヤ改正","日本の城":"籠城","城":"籠城","公園":"噴水","お笑いコンビ":"漫才","温泉":"湯けむり","大学":"単位認定","橋":"渡り切り","テレビアニメシリーズ":"変身シーン","アニメーションテレビシリーズ":"変身シーン","法律":"条文","ショッピングセンター":"タイムセール","会社":"定時退社","定期スポーツイベント":"開会宣言","中継局":"電波","アメリカ合衆国の市":"ダウンタウン","古墳":"前方後円","かつての鉄道駅":"廃線の記憶","野球チームのシーズン":"マジック点灯","競馬 (広義)":"叩き合い","道の駅":"ご当地ソフト","ライトノベルシリーズ":"長いタイトル","ウェブサイト":"アクセス集中","遺跡":"発掘","航空会社":"機内アナウンス","スポーツ競技大会":"決勝戦","航空機ファミリー":"離陸","航空機の型式":"離陸","町":"町内会","日本の町":"町内会","正の整数":"素因数分解","美術館":"特別展","博物館":"特別展","賞":"受賞スピーチ","空港":"ターミナル","国際空港":"ターミナル","ホテル":"モーニングコール","野球チーム":"応援歌","都市の地区":"路地裏","元号":"改元","超高層建築物":"展望台","機関車の型式":"汽笛","音楽劇":"カーテンコール","舞台作品":"カーテンコール","スタジアム":"満員の歓声","サッカースタジアム":"満員の歓声","野球場施設":"満員の歓声","街路":"並木道","言語":"文法攻撃","自然言語":"文法攻撃","恒星":"超新星爆発","ブランド":"ロゴマーク","携帯電話の機種":"着信音","スマートフォンの機種":"着信音","定理":"証明","路面電車停留場":"チンチン","コンピュータゲームシリーズ":"シリーズ最新作","アニメーション映画":"エンドロール","アニメ映画":"エンドロール","テレビ映画":"エンドロール","日本の市":"ご当地キャラ","犬種":"お手","峠":"つづら折り","ロック・バンド":"ギターソロ","マスコット・キャラクター":"ゆるキャラ突進","フィギュアスケート競技会":"採点","図書館":"返却期限","大型船舶":"接岸","劇団":"旗揚げ公演","ダム":"放流","湖":"湖畔の霧","劇場":"開演ブザー","新聞":"号外","遺伝子":"突然変異","藩":"参勤交代","パチンコ":"確変","鉱物種":"結晶","山脈":"連峰","女性アイドルグループ":"センター争い","潜水艦":"急速潜航","ソフトウェア":"アップデート","自由ソフトウェア":"アップデート","レコードレーベル":"新譜","音楽のジャンル":"ジャンル分け","建築物":"定礎","都市公園":"噴水","商品の型式":"新製品発表","専門学校":"実技試験","短期大学":"単位認定","特別支援学校":"チャイム","日本の中高一貫校":"校内放送","叢書":"全巻揃い","コミュニティバス":"ワンマン運転","テレビ放送枠":"視聴率","総合格闘技大会":"ゴング","表彰式":"受賞スピーチ","レーシングカーの型式":"ピットイン","コンパクト盤":"A面B面"}};
const MVK={"突っ張り":"MULTI","パウンド":"MULTI","速弾き":"MULTI","ドラムロール":"MULTI","超絶技巧":"MULTI","サビの連打":"MULTI","全曲再生":"MULTI","スクラッチ":"MULTI","ユニゾン":"MULTI","大合唱":"MULTI","満員の歓声":"MULTI","サポーターの声援":"MULTI","応援歌":"MULTI","漫才":"MULTI","ツッコミ":"MULTI","韻":"MULTI","五七五":"MULTI","三十一文字":"MULTI","韻律":"MULTI","叩き合い":"MULTI","ギターソロ":"MULTI","全巻揃い":"MULTI","特典映像":"MULTI","A面B面":"MULTI","アクセス集中":"MULTI","連峰":"MULTI","落石":"MULTI","ファンサ":"MULTI","センター争い":"MULTI","号外":"MULTI","ラリアット":"MULTI","籠城":"GUARD","孤島の守り":"GUARD","前例主義":"GUARD","遺憾の意":"GUARD","護岸工事":"GUARD","定礎":"GUARD","異議あり":"GUARD","前方後円":"GUARD","結晶":"GUARD","営業スマイル":"GUARD","柏手":"GUARD","査読":"GUARD","休講":"GUARD","構造計算":"GUARD","急速潜航":"GUARD","パラソル":"GUARD","鐘の音":"GUARD","歯車":"GUARD","展望台":"GUARD","家柄マウント":"GUARD","診断":"HEAL","臨床試験":"HEAL","ナースコール":"HEAL","湯けむり":"HEAL","ピットイン":"HEAL","コンティニュー":"HEAL","品種改良":"HEAL","ご当地ソフト":"HEAL","再開発":"HEAL","アップデート":"HEAL","デバッグ":"HEAL","赤入れ":"HEAL","寄り合い":"HEAL","噴水":"HEAL","定時退社":"HEAL","抜歯":"HEAL","契約条項":"BIND","条文":"BIND","条文解釈":"BIND","根回し":"BIND","判決":"BIND","説教":"BIND","返却期限":"BIND","王手":"BIND","号令":"BIND","勅令":"BIND","境界線":"BIND","学名詠唱":"BIND","品詞分解":"BIND","ジャンル分け":"BIND","機内アナウンス":"BIND","チャイム":"BIND","町内会":"BIND","回覧板":"BIND","一本背負い":"BIND","渋滞":"SLOW","長回し":"SLOW","深夜トーク":"SLOW","つれづれ":"SLOW","湖畔の霧":"SLOW","窓口対応":"SLOW","御前会議":"SLOW","参勤交代":"SLOW","つづら折り":"SLOW","路地裏":"SLOW","ダイヤ改正":"SLOW","ワンマン運転":"SLOW","合流":"SLOW","心理分析":"SLOW","史料批判":"SLOW","問い直し":"SLOW","ラッシュアワー":"SLOW","世論調査":"SLOW","並木道":"SLOW","スタートダッシュ":"HASTE","ペダリング":"HASTE","まくり":"HASTE","ドリフト":"HASTE","オーバーテイク":"HASTE","アクセル全開":"HASTE","急上昇":"HASTE","離陸":"HASTE","速達":"HASTE","インコース":"HASTE","末脚":"HASTE","バタフライ":"HASTE","ターン":"HASTE","確変":"HASTE","駆け込み乗車":"HASTE","タイムセール":"HASTE","ピボット":"HASTE","ブリッツ":"HASTE","抜刀":"HASTE","スマッシュ":"HASTE"};
const MVKL={MULTI:'{A}の【{N}】！ {F}の本領で畳みかけ、{B}に{H}連撃。',GUARD:'{A}は【{N}】。{F}の本領で身を固め、次の攻撃を{P}%軽減しつつ{B}に軽く一撃。',HEAL:'{A}の【{N}】。{F}の本領でHPを{R}回復し、ついでに{B}を小突く。',
  BIND:'{A}の【{N}】！ {F}の本領で{B}を締め上げる。{B}の動きが鈍った。',SLOW:'{A}の【{N}】。{F}の本領に{B}が振り回され、行動が遅れる。そこへ一撃。',HASTE:'{A}、【{N}】！ {F}の本領で駆け抜けながら{B}に一撃。勢いで次の行動が早まる。'};
const MVKB={MULTI:2,GUARD:3,HEAL:5,BIND:8,SLOW:6,HASTE:1};   /* 打撃より1回の痛手が小さいぶん、効き目の元を足す */
function mvName(p){ for(const m of p){ const n=m[1]==='本業'?MVN.job[m[2]]:m[1]==='正体開示'?MVN.cls[m[2]]:null; if(n){ m[8]=n; const k=MVK[n]; if(k){ m[0]=k; m[6]=MVKL[k]; m[4]=+(m[4]+(MVKB[k]||0)).toFixed(2); } } } return p; }
function pickMoves(i,j){
  const key=i+'>'+j; if(PICK[key]) return PICK[key];
  const cand=[]; const lose=new Set(), cmpd=new Set();
  for(const [k,d] of Object.entries(DIMS)){ const va=dimv(i,k), vb=dimv(j,k); if(va===null||vb===null) continue;
    const r=va/vb;
    if(r>=1.5){ cmpd.add(k); const pl=POOL[i].find(m=>d.plain.includes(m[1])); const T=Math.min(5,Math.max(pl?pl[4]:0,2+Math.log10(r)));
      const line=[].concat(d.line).map(L=>L.replace('{R}',ratioTxt(r)).replace('{C}',countTxt(r)));
      cand.push({m:[d.kind,d.name,d.lab+'で'+F[j][0]+'の'+ratioTxt(r),d.lab+'：'+unitv(k,va)+' 対 '+unitv(k,vb),+T.toFixed(2),0,line],s:T+(d.meta?-0.6:d.wp?-1.2:0.5),meta:!!d.meta,wp:!!d.wp}); }
    else if(r<=1/1.5) lose.add(k); }
  { const ga=GEN[i]||{}, gb=GEN[j]||{}; const okB=F[j][5]!=='配慮';
    const push=(m,s)=>cand.push({m:[...m,'gen'],s,gen:true});
    if(okB&&(gb.mt||[]).includes('出典')) push(['BIND','要出典',F[j][0]+'は出典が不足','相手の記事に「出典の明記」の札',3,0,['{A}の【{N}】！ {B}の記事に貼られた「出典が不足している」の札を指さした。{B}の動きが止まった。','{A}の【{N}】！ 「その話、出典はありますか」。{B}の記事に貼られた札を読み上げる。{B}の動きが止まった。','{A}の【{N}】！ {B}の記事に掲げられた「出典が不足している」の札。{B}は言い返せず、動きが止まった。']],2.6);
    else if(okB&&(gb.mt||[]).includes('スタブ')) push(['SLOW','書きかけ指摘',F[j][0]+'は書きかけ','相手の記事が「書きかけ」',2,0,['{A}の【{N}】。{B}の記事がまだ書きかけだと指摘する。加筆に気を取られた{B}を殴る。','{A}の【{N}】。「{B}さん、記事がまだ書きかけですよ」。加筆に気を取られた{B}を殴る。','{A}の【{N}】。{B}の記事の「書きかけ」の札を指でつつく。{B}が加筆に走ったところを殴る。']],1.8);
    const ym=c=>c.slice(0,4)+'年'+(+c.slice(5,7))+'月';
    if(ga.ct&&gb.ct){ const ya=+ga.ct.slice(0,4), yb=+gb.ct.slice(0,4); if(yb-ya>=6){ const T=Math.min(5,(yb-ya)/4);
      push(['GUARD','古参の貫禄',ym(ga.ct)+'から','記事の作成：'+ym(ga.ct)+'（'+F[j][0]+'は'+ym(gb.ct)+'）',+T.toFixed(2),0,['{A}は【{N}】。'+ym(ga.ct)+'からWikipediaにいる古株として、'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構え。ついでに小突く。','{A}は【{N}】。'+ym(ga.ct)+'の初版から書き継がれてきた記事として、'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構え。ついでに小突く。','{A}は【{N}】。「私がWikipediaに来たのは'+ym(ga.ct)+'です」。'+(yb-ya)+'年後輩の{B}の攻撃を{P}%受け流す構えで、ついでに小突く。']],T-0.8); } }
    if(ga.co&&gb.co){ const d=ga.co[0]-gb.co[0]; if(d>=1){ const T=Math.min(5,2+Math.log10(d)*1.5);
      push(['STRIKE','北から目線','緯度で'+d.toFixed(1)+'度北','緯度：北緯'+ga.co[0]+'度（'+F[j][0]+'は'+(gb.co[0]>=0?'北緯':'南緯')+Math.abs(gb.co[0])+'度）',+T.toFixed(2),0,'{A}の【{N}】！ {B}より緯度で'+d.toFixed(1)+'度北から見下ろして殴る。'],T-0.3); } } }
  for(const m of POOL[i]){ let s=m[4];
    const dk=Object.keys(DIMS).find(k=>DIMS[k].plain.includes(m[1]));
    if(dk&&cmpd.has(dk)) continue;
    if(dk&&lose.has(dk)) s-=CLASH[m[1]]?0.6:2;
    if(m[0]==='SENIORITY'){ const ya=F[i][8], yb=F[j][8]; if(ya===null) continue; if(yb===null) s=0.8; else if(ya<yb) s=3; else continue; }
    if(m[0]==='SUMMON'&&(m[7]||[]).some(t=>t[2]===F[j][2])) s+=1.5;
    if(m[0]==='NAME') s=F[i][4]>F[j][4]?1.8:0.6;
    if(m[0]==='HEAL'||m[0]==='GUARD') s=Math.max(s,2.2);
    if(m[7]==='meta') s-=m[1]==='リンク網'?2.2:1.4;
    if(m[7]==='wp') s-=m[1]==='リンク乱打'?1.8:0.9;
    const isG=GENN.has(m[1])&&!m[8]; if(isG) s-=m[1]==='外部リンク渡り'?1.5:0.6; if(m[8]) s+=1;
    cand.push({m,s,meta:m[7]==='meta',wp:m[7]==='wp',gen:isG}); }
  /* 同じ組み合わせなら必ず同じになる「ゆらぎ」を足して、相手ごとに顔ぶれを変える */
  cand.forEach(c=>{ c.s+=(hash(QK(i,j)+'/'+F[i][2]+c.m[1])%1000)/1000*1.6; });
  if(SK[i]) cand.forEach(c=>{ if(c.m[1]===SK[i][0]) c.s+=100; });
  cand.sort((a,b)=>b.s-a.s);
  /* 同じ系統の技ばかりにならないよう、召喚は2つまで */
  const cap={SUMMON:2,GUARD:1,HEAL:1,meta:1,wp:2,gen:2}, used={}; const out=[];
  const isPage=c=>c.meta||c.wp||c.m[1]==='外部リンク渡り'; let pg=0; const rest=[];
  const take=c=>{ const g=c.meta?'meta':c.wp?'wp':c.gen?'gen':c.m[0]; if(cap[g]!==undefined){ if((used[g]||0)>=cap[g]) return false; used[g]=(used[g]||0)+1; } out.push(c.m); return true; };
  for(const c of cand){ if(out.length>=4) break; if(isPage(c)&&pg>=1){ rest.push(c); continue; } if(take(c)&&isPage(c)) pg++; }
  for(const c of rest){ if(out.length>=4) break; take(c); }
  /* 実質的な技（記事データ系以外）が少ない記事は、選んだ技を少し強くして差を縮める */
  const real=POOL[i].filter(m=>m[7]!=='meta'&&m[7]!=='wp'&&!GENN.has(m[1])).length; const bonus=Math.max(0,4-real)*0.4;
  return PICK[key]=dealT(i,bonus?out.map(m=>{ const c=[...m]; c[4]=Math.min(5,+(m[4]+bonus).toFixed(2)); return c; }):out);
}
const BIG=m=>m&&(m[9]!==undefined||m[0]==='SUMMON'||(m[0]==='STRIKE'&&m[4]>=4)||(m[0]==='MULTI'&&m[4]>=4));
// 表示名が同じ2記事は、記事名（括弧の説明つき）で表示する（この端末で開いている間ずっと）
function disamb(a,b){ if(a!==null&&b!==null&&a!==b&&F[a]&&F[b]&&F[a][0]===F[b][0]){ F[a][0]=F[a][1]; F[b][0]=F[b][1]; } }
const WEAR=n=>Math.max(.1,1-.03*(+n||0));   // 防衛 n 回の王者の、始まりの体力（満タンを1とした割合）
// opt.run：勝ち抜き戦の1試合 {i 遊び手, hp 始まりの体力, s 相手の体力の倍率, a 相手の攻撃の倍率, c・f 遊び手・相手の会心の割合, hit 何手目のあとに必殺技を打つか（-1 は打たない）}
function simulate(ai,bi,opt={}){ const RN=opt.run; if(!RN) disamb(ai,bi); const hp0=(i,m)=>opt.hp0&&opt.hp0[i]?Math.max(1,Math.round(m*opt.hp0[i])):m;
  const mk=(i,o)=>{const f=F[i], s=f[3]; return {i,name:f[0],maxhp:RN&&i!==RN.i?Math.max(1,Math.round(s[0]*RN.s)):s[0],hp:RN?(i===RN.i?RN.hp:Math.max(1,Math.round(s[0]*RN.s))):hp0(i,s[0]),atk:s[1],df:s[2],spd:s[3],rate:s[3]+30,g:0,n:0,out:false,atkb:0,guard:0,used:{},first:true,year:f[8],
    moves:opt.noMoves?[]:pickMoves(i,o).filter(m=>!(opt.disable&&opt.disable[i]===m[1]))};};
  const A=mk(ai,bi),B=mk(bi,ai); const riv=opt.noRiv?null:rival(ai,bi); const log=[]; const key=F[ai][2]+F[bi][2]; const summoned=[], h0=[A.hp,B.hp];
  if(riv) log.push({t:0,side:-1,s:'【因縁】'+riv+'。両者とも初撃1.5倍',d:0,hp:[A.hp,B.hp]});
  const baseDmg=(x,y)=>Math.max(1,x.atk+x.atkb-Math.floor(y.df/2));
  const ST=opt.st, isS=m=>m[9]!==undefined, hand=x=>!!ST&&x.i===ST.i||!!RN&&x.i===RN.i, sN=ST?Math.max(1,Math.min(SKC.length,ST.n||SKC.length)):0;
  const skOf=x=>x.moves.find(m=>isS(m)&&!x.used[m[1]]), left=x=>x.moves.filter(m=>!x.used[m[1]]&&!(hand(x)&&isS(m)));   // 遊び手の側は、必殺技を自分では選ばない
  const est=(x,y,m)=>{ const b0=baseDmg(x,y), T=m[4]; return m[9]!==undefined?b0*skX(m[9]):m[0]==='STRIKE'?b0*(1+0.15*T):m[0]==='MULTI'?(1+Math.floor(T/2))*Math.max(1,Math.round(b0*0.5)):m[0]==='SUMMON'?b0*1.5:m[0]==='NAME'?b0:b0*0.6; };
  /* 戦況を見て次の技を選ぶ */
  /* 構えを考えない場合に選ぶ技（相手の次の一手を読むのにも使う。n は何回目の行動か） */
  const plain=(x,y,n)=>{ const L=left(x); if(!L.length) return [null,''];
    const heal=L.find(m=>m[0]==='HEAL'); if(heal&&x.hp<=x.maxhp*0.45) return [heal,'（追い込まれて）'];
    const sk=L.find(m=>m[9]!==undefined), ot=L.filter(m=>m!==sk);   // 必殺技は、とどめを刺せるときか、ほかの技を出し尽くしたときに出す
    if(sk) return [!ot.length||est(x,y,sk)*(1-(y.guard||0))>=y.hp?sk:ot[0],''];
    const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0])); const fin=atk.find(m=>est(x,y,m)>=y.hp);
    if(fin&&fin!==L[0]&&n>1) return [fin,'（ここで決めにいく）'];
    return [L[0],''];};
  const choose=(x,y)=>{ const L=left(x); if(!L.length) return [null,''];
    const guard=L.find(m=>m[0]==='GUARD'); const yn=hand(y)&&y.n+1===SKC.length&&skOf(y)||plain(y,x,y.n+1)[0]; if(guard&&BIG(yn)&&!y.out&&!(x.hp<=x.maxhp*0.45&&L.some(m=>m[0]==='HEAL'))) return [guard,'（'+y.name+'の大技の気配を察して）'];
    return plain(x,y,x.n);};
  /* いま打ったときに、必殺技で削れる量（相手の体力バーのしま模様に使う） */
  const clashW=(x,y,m)=>{ const c=CLASH[m[1]], a=QT[x.i], b=QT[y.i]; return c&&a&&b&&a[c[0]]>0&&b[c[0]]>a[c[0]]&&jn(b[c[0]]-a[c[0]])!=='0'?.6:1; };
  const aim=pend=>{ if(!ST) return undefined; const x=A.i===ST.i?A:B, y=x===A?B:A, n=x.n-(pend?1:0), m=pend?x.moves.find(isS):skOf(x); if(!m||n>=SKC.length||!A.hp||!B.hp) return null; let d=Math.max(1,Math.round(Math.round(baseDmg(x,y)*skX(m[9])*SKC[n])*clashW(x,y,m))); if(x.first&&riv) d=Math.round(d*1.5); if(y.guard) d-=Math.round(d*y.guard); return {n:n+1,d}; };   // pend：同時に動く番で、自分の一撃をまだ見せていない
  const act=(x,y,tick,sk)=>{ x.n++; let [mv,tag]=sk?[sk,'']:!RN&&hand(x)&&x.n===sN&&skOf(x)?[skOf(x),'']:choose(x,y);
    const outNow=!mv&&!x.out; if(!mv) x.out=true;
    let d=0,line=''; const b0=baseDmg(x,y); const T=mv?mv[4]:0; const k=key+tick+x.i; let H=0;
    if(!mv){ d=b0; line=outNow?(x.moves.length?'{A}は技を出し尽くした。ここからは地道に殴る。':'{A}には技がない。最初から地道に殴る。'):pickT(['{A}、地道に殴る。','{A}は特に何も考えずに殴った。','{A}、黙々と殴る。'],k); }
    else { x.used[mv[1]]=1; const kind=mv[0]; const tp=Array.isArray(mv[6])?pickT(mv[6],k+'|'+mv[1]):(mv[6]||null);
      if(kind==='STRIKE'){ d=Math.round(b0*(1+0.15*T)); line=tp||pickT(['{A}の【{N}】！ {F}の重みが{B}を襲う。','{A}、{F}を誇示しながら【{N}】。'],k); }
      if(kind==='MULTI'){ H=1+Math.floor(T/2); d=H*Math.max(1,Math.round(b0*0.5)); line=tp||(H===1?'{A}の【{N}】！ {F}が駆けつけ、単発の一撃。':pickT(['{A}の【{N}】！ {F}を総動員して{H}連撃。','{A}の【{N}】！ {F}が押し寄せ、{B}に{H}連撃。'],k)); }
      if(kind==='GUARD'){ x.gnew=Math.min(0.6,0.1*T+0.1); d=Math.round(b0*0.75); const pc=Math.round(x.gnew*100); line=tp?tp.replace('{P}',pc):mv[1]==='保護動物の構え'?'{A}は【{N}】。{F}として手厚く守られ、次の攻撃を'+pc+'%軽減しつつ、{B}に軽く一撃。':pickT(['{A}は【{N}】。{F}の経験で次の攻撃を'+pc+'%軽減しつつ、{B}に軽く一撃。','{A}、【{N}】をとる。{F}の重みで次の被害を'+pc+'%軽減し、構えたまま{B}を小突く。'],k); }
      if(kind==='HEAL'){ const h=Math.round(x.maxhp*0.04*Math.max(1,T)); x.hp=Math.min(x.maxhp,x.hp+h); d=Math.round(b0*0.75); line=tp?tp.replace('{R}',h):'{A}の【{N}】。{F}の粘りでHPを'+h+'回復し、ついでに{B}を小突く。'; }
      if(kind==='SLOW'){ y.g-=Math.round(20*T); d=Math.round(b0*0.7); line=tp||pickT(['{A}の【{N}】。{F}の土地に{B}が迷い込み、行動が遅れる。そこへ一撃。','{A}、【{N}】。{F}の広さに{B}が立ち往生したところを殴る。'],k); }
      if(kind==='BIND'){ y.g-=Math.round(24*T); d=Math.round(b0*0.5); line=tp||'{A}の【{N}】！ {F}で{B}をぐるりと囲んで締め上げる。{B}の動きが鈍った。'; }
      if(kind==='HASTE'){ x.g+=Math.round(10*T); d=Math.round(b0*0.8); line=tp||'{A}、【{N}】。{F}で駆け抜けながら{B}に体当たり。勢いで次の行動が早まる。'; }
      if(kind==='SUMMON'){ d=Math.round(b0*1.5); const tg=Array.isArray(mv[7])?mv[7]:[]; summoned.push(...tg); const art=mv[1]==='親分召喚'&&/^アーティスト：/.test(mv[3]||''); line=tp||(art?'{A}の【{N}】！ {F}本人が駆けつけた。':SUMMON_LINE[mv[1]])||'{A}の【{N}】！ {F}が駆けつけた。';
        const yq=F[y.i][2];
        if(tg.some(t=>t[2]===yq)) line+='……が、呼ばれたのは対戦相手の{B}本人だった。気まずい。';
        else if(mv[1]==='親分召喚'&&tg.some(t=>F[y.i][9].includes(t[2]))) line+=art?'……が、{B}も{F}の作品なので、半分くらいは相手側に立っている。':'……が、{B}もその一員なので、半分くらいは相手側に立っている。'; }
      if(kind==='NAME'){ const ma=F[x.i][4], mb=F[y.i][4]; const r=Math.max(0.5,Math.min(2,ma/Math.max(1,mb))); d=Math.round(b0*r);
        line=pickT(['{A}の【{N}】！ '+(ma<=2?'たった':'')+ma+'音の名前を全力で叩きつける','{A}の【{N}】！ 名前を一音ずつ区切って、'+(ma<=2?'たった':'')+ma+'音ぶん叩きつける','{A}の【{N}】！ 自分の名前を'+(ma<=2?'たった':'')+ma+'音、大声で名乗りながら殴る'],k+'|nm')+(r>=1?'。':'が、'+mb+'音の{B}には効きが薄い。'); }
      if(kind==='SENIORITY'){
        if(y.year===null){ d=0; line=pickT(['{A}は【{N}】を主張した（{F}）。しかし{B}は年齢不詳。先輩風は空を切った。','{A}は【{N}】を主張した（{F}）。しかし{B}の記事には年が書かれていない。先輩風は空を切った。'],k+'|sn'); }
        else if(x.year<y.year){ x.atkb+=3; x.g+=30; d=Math.round(b0*0.5); line=pickT(['{A}の【{N}】。{F}の{A}が、'+ys(y.year)+'の{B}に先輩風を吹かせて小突く。'+fmt(y.year-x.year)+'年の差で攻撃力が上がった。','{A}の【{N}】。{F}の{A}が、'+fmt(y.year-x.year)+'年後輩の{B}に「昔はね」と語りかけながら小突く。攻撃力が上がった。','{A}の【{N}】。「'+ys(y.year)+'？ まだ若いですね」——{F}の{A}が先輩の顔で小突く。'+fmt(y.year-x.year)+'年の差で攻撃力が上がった。'],k+'|sn'); }
        else { d=0; line=pickT(['{A}は【{N}】を主張した（{F}）。しかし{B}のほうが'+fmt(x.year-y.year)+'年先輩だった。何も起きない。','{A}は【{N}】を主張した（{F}）。ところが{B}は'+fmt(x.year-y.year)+'年も先輩だった。何も起きない。'],k+'|sn'); } }
      if(mv[9]!==undefined){ d=Math.round(b0*skX(mv[9])*(sk?RSP.sk:hand(x)?SKC[x.n-1]:1)); line='必殺！ '+(SQ[x.i]&&SK[x.i][2]&&mv[1]===SK[x.i][0]?'{A}の【{N}】！ 「'+SQ[x.i].t+'」':line); }
      const ck=CLASH[mv[1]];
      if(ck&&QT[x.i]&&QT[y.i]&&QT[x.i][ck[0]]>0&&QT[y.i][ck[0]]>0){ const [k,lab]=ck, va=QT[x.i][k], vb=QT[y.i][k], df0=Math.abs(va-vb), df=(Math.min(va,vb)>=10&&df0>=1)?Math.round(df0):df0, dtx=unitv(k,df);
        if(vb>va&&jn(df)!=='0'){ d=Math.max(1,Math.round(d*0.6)); line+='……が、{B}の'+lab+'は'+unitv(k,vb)+'。'+lab+'で挑んだ{A}、'+dtx+'足りなかった。威力は控えめ。'; }
        else if(va>vb&&jn(df)!=='0') line+=pickT(['（'+lab+'比べは'+dtx+'差で{A}の勝ち）','（{B}の'+unitv(k,vb)+'を'+dtx+'上回った）'],k+key); }
      line=tag+line;
    }
    let cr=0; if(RN&&d>0){ if(x.i!==RN.i) d=Math.max(1,Math.round(d*RN.a)); if(!sk&&hash(F[x.i][2]+'>'+F[y.i][2]+'#'+x.n)%1000<(x.i===RN.i?RN.c:RN.f)*1000){ cr=1; d*=2; } }
    if(x.first&&riv&&d>0){ d=Math.round(d*1.5); line+='（因縁で1.5倍）'; }
    if(d>0) x.first=false;
    if(y.guard&&d>0){ const red=Math.round(d*y.guard); d-=red; line+=' {B}の構えで'+red+'軽減。'; y.guard=0; }
    line=line.replace(/\{A\}/g,x.name).replace(/\{B\}/g,y.name).replace(/\{N\}/g,mv?(mv[8]||mv[1]):'').replace(/\{F\}/g,mv?mv[2]:'').replace(/\{H\}/g,H);
    return {d,line,mv,cr}; };
  let tick; const used={[ai]:[],[bi]:[]}, aim0=aim();
  /* 勝ち抜き戦：遊び手の必殺技は、押した瞬間（acts 手目のあと）に割り込む */
  const P=RN&&B.i===RN.i?B:A, O=P===A?B:A; let acts=0;
  const aimR=()=>{ const m=P.moves.find(x=>isS(x)&&!P.used[x[1]]); if(!m||!P.hp||!O.hp) return 0; let d=Math.max(1,Math.round(Math.round(baseDmg(P,O)*skX(m[9])*RSP.sk)*clashW(P,O,m))); if(O.guard) d-=Math.round(d*O.guard); return d; }, aimA=RN?aimR():0;
  const cut=()=>{ if(!RN||acts!==RN.hit||!P.hp||!O.hp) return; const m=P.moves.find(isS); if(!m) return; const r=act(P,O,tick||0,m); O.hp=Math.max(0,O.hp-r.d); acts++; log.push({t:tick||0,side:P===A?0:1,s:r.line,d:r.d,hp:[A.hp,B.hp],mv:r.mv,sk:1,aim:0}); }; cut();
  for(tick=1;tick<=(RN?60:15);tick++){ if(A.hp===0||B.hp===0) break; const bA=A.g,bB=B.g; A.g+=A.rate; B.g+=B.rate; const actors=[A,B].filter(x=>x.g>=100); if(!actors.length) continue;
    let groups; if(actors.length===2){const l=(100-bA)*B.rate, r=(100-bB)*A.rate; groups=l<r?[[A],[B]]:l>r?[[B],[A]]:[[A,B]];} else groups=[actors]; if(RN) groups=groups.flatMap(g=>g.length>1?[[P],[O]]:[g]);   // 勝ち抜き戦に相打ちはない。同時なら遊び手が先
    for(const g of groups){ if(A.hp===0||B.hp===0) break; const res=g.map(x=>{const y=x===A?B:A; x.g-=100; return [x,y,act(x,y,tick)];}); g.forEach(x=>{ if(x.gnew){ x.guard=x.gnew; x.gnew=0; } });
      for(const [x,y,r] of res){ y.hp=Math.max(0,y.hp-r.d); log.push({t:tick,side:x===A?0:1,s:r.line,d:r.d,hp:[A.hp,B.hp],mv:r.mv}); acts++; if(r.mv) used[x.i].push(r.mv[1]); if(RN){ log[log.length-1].cr=r.cr; log[log.length-1].aim=aimR(); } if(ST) log[log.length-1].aim=aim(!hand(x)&&res.length>1&&res[0][0]===x); } if(RN) cut(); }
    if(A.hp===0||B.hp===0) break; }
  let w=null,kind; if(A.hp===0&&B.hp===0) kind='相打ち'; else if(B.hp===0){kind='KO';w=ai;} else if(A.hp===0){kind='KO';w=bi;} else {kind='判定'; const l=A.hp*B.maxhp,r=B.hp*A.maxhp; w=l>r?ai:r>l?bi:null;}
  return {w,kind,tick:Math.min(tick,15),log,hp:[A.hp,B.hp],max:[A.maxhp,B.maxhp],h0,riv,used,summoned,...(RN?{aimA}:{}),...(ST?{aim0,st:ST}:{})};
}

/* 左右を入れ替えても結果が変わらないよう、常に記事番号の小さい側をAとして計算し、表示側に合わせて反転する */
function simC(ai,bi,opt={}){
  if(lt(ai,bi)) return simulate(ai,bi,opt);
  const r=simulate(bi,ai,opt);
  return {...r,log:r.log.map(l=>({...l,side:l.side<0?-1:1-l.side,hp:[l.hp[1],l.hp[0]]})),hp:[r.hp[1],r.hp[0]],max:[r.max[1],r.max[0]],h0:[r.h0[1],r.h0[0]]};
}
/* ---------- 勝ち抜き戦 ---------- */
// hp・at：k人目の相手の体力と攻撃の倍率。heal：勝つたびに戻る体力。cr：会心（2倍）の割合。calm：はじめの何人かは会心を出さない（撮ってすぐ一撃で終わらないように）。sk：必殺技の倍率（2027-01-01 測った。docs/balance.md）
const RSP={hp:k=>.3+.015*k,at:k=>1+.02*k,heal:.3,cr:.2,calm:3,sk:1.2};
// 遊び手 pi が、相手の並び L に順に挑む。hit：必殺技を打った所 [何人目（0から）, 何手目のあと]。fights は見せるための全試合
function rush(pi,L,hit){ const max=F[pi][3][0], fights=[]; let hp=max, n=0, foe=null;
  for(let k=0;k<L.length;k++){ const f=L[k]; if(f.i===pi) continue; const r=simC(pi,f.i,{noRiv:true,run:{i:pi,hp,s:RSP.hp(k),a:RSP.at(k),c:RSP.cr,f:k<RSP.calm?0:RSP.cr,hit:hit&&hit[0]===k?hit[1]:-1}}); fights.push({k,f,r}); if(r.w!==pi){ foe=f; break; } n++; hp=Math.min(max,r.hp[0]+Math.round(max*RSP.heal)); }
  return {n,foe,fights,max}; }
// その日の相手をまとめて読む（data/r/番号.json.gz）→ [{i 番号, t 記事名, w 一言, g ジャンル, d 出す名前}]
const RSL={};
function loadDay(no){ return RSL[no]||(RSL[no]=Promise.all([FETCH(DATA_BASE+'r/'+no+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }),fixLoad()]).then(([o])=>{ for(const t in o.fx) FXA[t]={...o.fx[t],...(FXA[t]||{})}; return o.l.map(([t,w,g,d])=>({i:EXCL.has(t)?-1:TIX[t]!==undefined?TIX[t]:register(o.rec[t]),t,w,g,d:d||t.replace(/ \([^)]*\)$/,'')})).filter(f=>f.i>=0&&!BLOCK.has(f.i)); }).catch(e=>{ delete RSL[no]; throw e; })); }
function analyze(ai,bi,lite,st,hp0){ if(lt(ai,bi)) return analyze0(ai,bi,lite,st,hp0);
  const an=analyze0(bi,ai,lite,st,hp0), r=an.r;   // 並びを入れ替えて計算した結果を、左右反転して返す（勝者・決め手は記事の番号なので、そのまま）
  return {...an, r:{...r, log:r.log.map(l=>({...l,side:l.side<0?-1:1-l.side,hp:l.hp?[l.hp[1],l.hp[0]]:l.hp})), hp:[r.hp[1],r.hp[0]], max:[r.max[1],r.max[0]],h0:[r.h0[1],r.h0[0]]}}; }
// 技を1つ外してやり直した試合で、その技の代わりに最初に出した技（[技名, 種類]）
function repMove(r,c,sd,m){ let k=0; while(k<r.log.length&&k<c.log.length&&r.log[k].s===c.log[k].s) k++;
  for(let j=k;j<c.log.length;j++){ const e=c.log[j]; if(e.side===sd&&e.mv&&e.mv[1]!==m) return [e.mv[8]||e.mv[1],e.mv[0]]; } return null; }
function koLast(r){ const L=r.log;
  for(let i=0;i+1<L.length;i++){ const e=L[i], f=L[i+1]; if(!(e.side>=0&&f.side>=0&&e.side!==f.side&&e.t===f.t&&e.hp&&f.hp&&e.hp[f.side]<=0&&e.hp[e.side]>0)) continue;
    let k=i-1; while(k>=0&&!L[k].hp) k--; const pre=k>=0?L[k].hp:r.h0;
    const h1=pre.map((v,s)=>Math.max(0,v+(f.hp[s]-e.hp[s])));
    L[i]={...f,hp:h1}; L[i+1]={...e,hp:f.hp.slice()}; break; }
  return r; }
const mvDisp=(i,o,m)=>{ try{ const x=pickMoves(i,o).find(x=>x[1]===m); return (x&&x[8])||m; }catch(_){ return m; } };   // 実況で使う技の名前（「正体開示」→「噴火」など）
function analyze0(ai,bi,lite,st,hp0){   // lite：勝敗だけ分かればよいとき（サーバー）。決め手・番狂わせの計算をしない
  const so={...(st?{st}:{}),...(hp0?{hp0}:{})}, r=koLast(simC(ai,bi,so)); const base=lite?{w:null}:simC(ai,bi,{noMoves:true,noRiv:true,...(hp0?{hp0}:{})});
  const dec=[]; if(!lite){
  for(const i of [ai,bi]) for(const m of [...new Set(r.used[i])]){ const c=simC(ai,bi,{disable:{[i]:m},...so}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:i,move:mvDisp(i,i===ai?bi:ai,m),alt:c.w,ak:c.kind,at:c.tick,rep:repMove(r,c,i===ai?0:1,m)}); }
  if(r.riv){ const c=simC(ai,bi,{noRiv:true,...so}); if(c.w!==r.w||c.kind!==r.kind) dec.push({who:-1,move:'因縁',alt:c.w}); } }
  return stage(ai,bi,{r,upset:!lite&&r.w!==null&&base.w!==r.w,baseW:base.w,dec});
}

/* ---------- 試合の型：組み合わせで流れと終わり方を変える（決定的） ---------- */
const CL={};
const realN=i=>POOL[i].filter(m=>m[7]!=='meta'&&m[7]!=='wp'&&!GENN.has(m[1])&&!['NAME','SENIORITY'].includes(m[0])).length;
const PHYS=['h','e','m','a','p','l','d','s'], PCNT=['P800','P166','P1343','P40','P106','P398','P190'], METAD=['_sl','_pv','_ch'];
const RLAB={h:'高さ',e:'標高',m:'重さ',a:'面積',p:'人口',l:'長さ',d:'深さ',s:'速さ',P800:'代表作の数',P166:'受賞の数',P1343:'載っている事典の数',P40:'子どもの数',P106:'肩書きの数',P398:'従える天体の数',P190:'姉妹都市の数',_sl:'言語版の数',_pv:'1年間の閲覧数',_ch:'記事の文字数',yr:'古さ（生まれた・できた年）'};
const EXL={P166:'受賞',P800:'主要作品',P40:'子',P106:'職業'};
const exN=(i,k)=>{ const L=EXL[k]; if(!L) return ''; const m=(POOL[i]||F[i][7]||[]).find(m=>m&&m[3]&&String(m[3]).startsWith(L+'：')); if(!m) return ''; const n=String(m[3]).slice(L.length+1).split(/、| など/)[0].trim(); return n?'（'+n+'など）':''; };   // 数に添える代表例
const isH=(i,j)=>!!(CL[i]&&CL[j]&&CL[i][1]==='ヒト'&&CL[j][1]==='ヒト');
function rounds(i,j){ const out=[]; const hh=isH(i,j); const add=k=>{ if(hh&&k==='P1343') return; if(k==='h'&&!((QT[i]||{}).h>0&&(QT[j]||{}).h>0)) return; const a=dimv(i,k), b=dimv(j,k); if(a!==null&&b!==null&&a!==b) out.push({k,a,b}); };
  PHYS.forEach(add); PCNT.forEach(add); if(F[i][8]!==null&&F[j][8]!==null&&F[i][8]!==F[j][8]) out.push({k:'yr',a:-F[i][8],b:-F[j][8]}); if(!hh) METAD.forEach(add); return out; }
/* 比べ合いで比べる項目（奇数本）と、その勝者 */
function kbQ(ai,bi){ const K0=F[ai][2]+'/'+F[bi][2], R=rounds(ai,bi); const pri=x=>PHYS.includes(x.k)?0:PCNT.includes(x.k)?1:x.k==='yr'?2:3;
  const pick=[...R].sort((x,y)=>pri(x)-pri(y)||(hash(K0+x.k)%7)-(hash(K0+y.k)%7)).slice(0,5);
  return pick.slice(0,pick.length%2?pick.length:pick.length-1); }
const kbW=(ai,bi)=>{ const Q=kbQ(ai,bi); const sa=Q.filter(x=>x.a>x.b).length; return sa*2>Q.length?ai:bi; };
/* 桁違いの差（瞬殺の演出に使う）と、その勝者 */
const gapOf=(ai,bi)=>rounds(ai,bi).filter(x=>PHYS.includes(x.k)||x.k==='_pv').map(x=>({...x,r:Math.max(x.a,x.b)/Math.min(x.a,x.b)})).filter(x=>x.r>=(x.k==='_pv'?5000:1e4)).sort((x,y)=>y.r-x.r)[0];
function matchType(ai,bi,an){ const r=an.r; if(r.st) return 'normal';
  if(r.riv) return 'innen';
  const cs=CL[ai], cb=CL[bi], R=rounds(ai,bi), nPhys=R.filter(x=>PHYS.includes(x.k)).length, nReal=R.filter(x=>!METAD.includes(x.k)).length;
  const same=cs&&cb&&cs[0]===cb[0];
  const gap=gapOf(ai,bi);
  if(gap&&r.w===(gap.a>gap.b?ai:bi)) return 'shunsatsu';
  if(R.length>=3&&r.w!==null&&kbW(ai,bi)===r.w&&(nPhys>=2||nReal>=2||(nReal>=1&&hash('kb'+QK(ai,bi))%3===0)||(same&&cs[1]!=='ヒト'&&nReal>=1)||(same&&cs[1]==='ヒト'&&nReal>=2))) return 'kurabe';
  if(r.w!==null&&r.kind==='KO'){ const w=r.w===ai?0:1; if(r.hp[w]/r.max[w]>=0.6) return 'shunsatsu'; }
  if((Math.max(realN(ai),realN(bi))<=1&&Math.min(realN(ai),realN(bi))===0)||(r.kind==='判定'&&Math.abs(r.hp[0]/r.max[0]-r.hp[1]/r.max[1])<0.12)) return 'doro';
  return 'normal'; }
const TLAB={innen:'因縁の対決',kurabe:'比べ合い',shunsatsu:'瞬殺',doro:'泥仕合',normal:'通常の試合'};
const fmtR=(k,v)=>k==='yr'?ys(-v):unitv(k,v);
/* 語り口：起きていることはすべて事実。それを、誰よりも真剣に実況・解説する */
const PK=(arr,key)=>arr[hash(String(key))%arr.length];
const fill=(s,o)=>s.replace(/\{(\w+)\}/g,(m,k)=>o[k]!==undefined?o[k]:m);
/* 試合の途中で、起きたことに真顔で一言添える（1試合3回まで、続けては入れない） */
const num=s=>{ const m=String(s||'').match(/[\d,]+(?:\.\d+)?/); return m?m[0]:''; };
const tgtNames=mv=>Array.isArray(mv&&mv[7])?mv[7].map(t=>t[0]).filter(Boolean):[];
const MID=[
 // 個別の技
 [e=>e.mv&&/召喚$/.test(e.mv[1])&&tgtNames(e.mv).length, e=>{ const T=tgtNames(e.mv)[0]; return [
   T+'は今日、別件で忙しかったそうです', T+'にとっては、完全にもらい事故です', '召喚された'+T+'、状況がよく分かっていない様子です',
   T+'も、まさか'+e.yn+'と戦うことになるとは思っていなかったでしょう', '呼ばれた側には、事情が説明されていません',
   'Wikidataに書いてある以上、'+T+'は来ないわけにはいかないのでしょう', T+'の交通費は、どちらの陣営が持つのでしょうか',
   T+'、来てはみたものの、何をすればいいのか分かっていません' ]; }],
 [e=>e.mv&&e.mv[1]==='名前で殴る', e=>{ const n=num(e.mv[2]); return [
   '名前の長さで殴る。データが尽きたときの、最後の手段です','読み仮名が、ここで役に立つとは','Wikipediaのふりがなは、こういう時のためにあったんですね',
   n+'音。数えたのは私です','名前は、記事がある限り誰にでもある。平等な技です', '音の数で殴る。言語学者が見たら泣くでしょう','長い名前は、名乗るだけで一仕事です','名付けた人も、まさか殴るのに使われるとは' ]; }],
 [e=>e.mv&&e.mv[1]==='年功序列'&&e.d>0, e=>[ '年齢で殴る。古くからある、由緒正しい技です','先輩風は、Wikipediaの中でも吹きます','敬語を使うべき場面でした','生まれた年で殴る。本人の努力とは一切関係ありません','年上というだけで強い。理屈ではありません' ]],
 [e=>e.mv&&e.mv[1]==='年功序列'&&e.d===0, e=>[ '何も起きませんでした。それもまた、事実です','年齢不詳の相手に年功序列。ジャッジも困っています','先輩風が吹いたつもりで、向かい風でした' ]],
 [e=>/足りなかった/.test(e.s), e=>[ '測量の世界では、誤差とは呼べない差です','挑む前に、相手の記事を読んでおくべきでした','数字で挑み、数字に負ける。美しい展開です','比べなければよかった。それが今の正直な気持ちでしょう' ]],
 [e=>e.mv&&e.mv[1]==='人海戦術', e=>[ num(e.mv[2])+'人以上が押し寄せる。全員、事情は知らされていません','人口で殴る。国勢調査の思わぬ使い道です','住民の皆さんは、今日が試合だと知っていたのでしょうか' ]],
 [e=>e.mv&&e.mv[1]==='標高落とし', e=>[ '標高から落ちてくる。物理的には、かなり危険です','海抜で殴る。登山家なら絶対にやらない技です' ]],
 [e=>e.mv&&e.mv[1]==='急降下', e=>[ '高さから降ってくる。建築基準法上の問題はないのでしょうか','高いところから殴る。古典的ですが、効きます' ]],
 [e=>e.mv&&e.mv[1]==='領土拡大', e=>[ '面積で迷子にする。地理の授業では習わない技です','広さは、それだけで暴力になりえます' ]],
 [e=>e.mv&&e.mv[1]==='のしかかり', e=>[ '体重でのしかかる。計量は試合前に済ませています','重さで殴る。理屈としては、これ以上ないほど明快です' ]],
 [e=>e.mv&&e.mv[1]==='全長包囲', e=>[ '全長で巻きつく。地図で見ると、かなり無理のある体勢です' ]],
 [e=>e.mv&&/保護動物の構え|文化財バリア/.test(e.mv[1]), e=>[ '守られているものを殴るのは、気が引けますね','保護の指定は、試合中も有効です','レッドリストが盾になる。IUCNも想定していなかった使い方でしょう','文化財を殴る。修復費用は誰が持つのでしょうか' ]],
 [e=>e.mv&&e.mv[1]==='歴戦の構え', e=>[ '記録された参戦'+num(e.mv[2])+'件。今日の一戦は、記録されるのでしょうか','戦の経験で構える。本物の戦場と比べれば、ここは平和です' ]],
 [e=>e.mv&&/作品ラッシュ|派生作品ラッシュ|代表作召喚/.test(e.mv[1]), e=>[ '作品が押し寄せる。著作権の扱いが少し気になります','作品で殴る。ファンの方は、目をそらしてください','全部読んだ人は、この会場にはいないでしょう','作品が多いということは、それだけ語られてきたということです' ]],
 [e=>e.mv&&e.mv[1]==='総力戦', e=>[ '構成要素が総出で来る。自分を分解して殴る、高度な技です','部品が全部出てきました。元に戻せるのでしょうか' ]],
 [e=>e.mv&&e.mv[1]==='正体開示', e=>[ '正体を明かすだけで攻撃になる。それがWikidataです','「'+e.mv[2]+'」。言われてみれば、そうでした','分類されただけで殴られる。理不尽ですが、事実です','自己紹介が、そのまま攻撃になっています','Wikidataの分類に、反論の余地はありません' ]],
 [e=>e.mv&&e.mv[1]==='要出典', e=>[ '出典がないことで殴られる。百科事典ならではの痛みです','出典を求められた側は、試合どころではありません','反論するにも、まず出典が要ります','この札が貼られた記事は、実はかなり多いんです','札を外すには、出典を足すしかありません' ]],
 [e=>e.mv&&e.mv[1]==='書きかけ指摘', e=>[ '書きかけを指摘される。加筆の依頼は、ノートページでお願いします','書きかけでも、戦わなければならない時があります','書きかけの記事は、伸びしろの塊でもあります','加筆を待っている記事は、日本語版だけでも膨大な数です' ]],
 [e=>e.mv&&e.mv[1]==='画像攻撃', e=>[ '画像を投げる。ライセンス表記は試合後に確認されます','画像'+num(e.mv[2])+'枚。Wikimedia Commonsの皆さんには申し訳ない','画像で殴る。百聞は一見にしかず、を物理的に実践しています' ]],
 [e=>e.mv&&e.mv[1]==='見出し連打', e=>[ '見出しで殴る。目次の正しい使い方ではありません','節の見出しが飛んでくる。本文は置いてきたようです','見出しだけ読んで分かった気になる。ネットではよくあることです','章立てが整っていると、殴る順番にも迷いがありません' ]],
 [e=>e.mv&&e.mv[1]==='カテゴリ包囲', e=>[ '分類されることが、こんなに苦しいとは','カテゴリで囲む。整理整頓が攻撃になる瞬間です','カテゴリの数は、その記事がどれだけ多くの棚に並んでいるかを示します','分類されると、逃げ場がなくなります' ]],
 [e=>e.mv&&/リンク乱打|リンク網|人脈マウント|リンク数マウント/.test(e.mv[1]), e=>[ 'リンクで縛る。ハイパーテキストの本来の使い方ではありません','青いリンクも、束ねれば縄になります','リンクの先にも記事があります。全員、巻き込まれています','リンクの数は、記事どうしのつながりの数でもあります','青い文字の一つ一つが、縄の一本になっています' ]],
 [e=>e.mv&&/多言語包囲|知名度マウント|多言語詠唱/.test(e.mv[1]), e=>[ '多くの言語で同時に責められる。翻訳の仕事が増えます','知名度で殴る。本人は何もしていません','言語の数は、時に拳より重い' ]],
 [e=>e.mv&&/長文で殴る|文字数マウント/.test(e.mv[1]), e=>[ '記事の長さで殴る。加筆した皆さんの努力が、いま報われました','長文で殴る。最後まで読んだ人はいないはずです','文字数は、積み重なると鈍器になります','この文字数を書いたのは、名もなき編集者の皆さんです','長い記事ほど、殴られたときに痛い。当然です' ]],
 [e=>e.mv&&/注目の視線|閲覧数マウント/.test(e.mv[1]), e=>[ '閲覧数で殴る。アクセス解析の、最も物理的な活用です','読まれた回数で殴られる。読んだ人に罪はありません','人気で殴る。人気者は、それだけで強い','閲覧数の多さは、時に物理的な質量を持ちます','読者の数だけ拳がある。そう考えると、恐ろしい技です','今日この試合を見ている人も、閲覧数に数えられるのでしょうか' ]],
 [e=>e.mv&&/マウント$|見下ろし|重量差|数の暴力|長さ比べ|置き去り/.test(e.mv[1]), e=>[ '数字で上から殴る。いわゆるマウントです','本人は何もしていません。数字が殴っています','比べられた側には、反論の機会が与えられていません','数字は嘘をつきません。ただ、容赦もしません','比べ方を選んだ時点で、勝負はついていたのかもしれません' ]],
 [e=>e.mv&&e.mv[1]==='同族召喚', e=>[ '同じ種類の仲間が押し寄せる。全員、呼ばれた理由を知りません','仲間の数で殴る。数え間違いがないことを祈ります' ]],
 [e=>e.mv&&e.mv[1]==='外部リンク渡り', e=>[ '外部リンクを飛び石にする。リンク切れだったら落ちていました','外部サイトを経由して回り込む。セキュリティ的には推奨されません','外部リンクは、本来は出典や公式サイトを示すためのものです','リンク先のサイトにとっては、知らないうちに試合会場になっています','飛び石が一つでもリンク切れなら、いまごろ池の中です' ]],
 [e=>e.mv&&e.mv[1]==='古参の貫禄', e=>[ '記事の作成日で威張る。Wikipedia歴は、ここで効いてきます','古株の構え。初版の頃の苦労がにじみます','記事の作成日で守りを固める。編集履歴は、こういう時に読み返されます','古い記事には、古い記事なりの重みがあります','初版を書いた人も、まさか盾にされるとは思わなかったでしょう' ]],
 [e=>e.mv&&e.mv[1]==='分身の術', e=>[ '転送ページで分身する。リダイレクトの新しい活用法です','別名の数だけ自分がいる。少し怖いですね','転送ページも、数が集まれば軍勢になります','どの名前で呼んでも本人。相手からすれば、悪夢です' ]],
 [e=>e.mv&&e.mv[1]==='本業', e=>[ e.mv[2]+'としての本領。この試合が本業かどうかは別として', '本業で勝負する。ここが職場かどうかは、議論の余地があります','本職の技です。職務経歴書に書けるかは分かりません','職業欄が、ここでは武器になります' ]],
 [e=>e.mv&&e.mv[1]==='北から目線', e=>[ '緯度で見下ろす。地球が丸いことは、この際考えません','北にいるだけで偉い。地図の上では、そういうことになります' ]],
 [e=>e.mv&&e.mv[0]==='HEAL', e=>[ '試合中に回復する。ルール上は問題ありません','記事に書いてあることで回復する。便利な体です' ]],
 // 状況
 [e=>/因縁で1\.5倍/.test(e.s), e=>[ '因縁の一撃は1.5倍。データで裏付けられた恨みです','初撃に因縁が乗りました。記述の重みです' ]],
 [e=>/構えで\d+軽減/.test(e.s), e=>[ '構えが間に合いました。読み合いの勝利です','構えていた。その一点だけで、被害が減りました' ]],
 [e=>/大技の気配を察して/.test(e.s), e=>[ '危険を察知して構える。記事にも本能はあるようです','読み切っていましたね。記事を読んだのかもしれません' ]],
 [e=>e.big, e=>[ 'これは効いた。記事が一段落削られたような衝撃です','大きい。いまの一撃で、要約欄が書き換わったかもしれません','重い一撃です。脚注まで響いています','いまのは痛い。版の差分で見ても、かなりの削除量です','効いています。カテゴリがいくつか外れたかもしれません','いまの一撃は、ノートページで議論になるレベルです','効いた。差し戻しが必要かもしれません' ]],
 [e=>/技を出し尽くした/.test(e.s), e=>[ 'ここからは地道に殴る。記事の情報は、すべて使い切りました','技が尽きました。ここからは、記事に書いていない戦いです' ]],
];
function midKai(log,key,ai,bi){ const out=[]; let n=0, gap=0; const usedP=new Set();
  log.forEach((x,idx)=>{ out.push(x); gap++; if(n>=3||x.side<0||gap<2||idx===log.length-1) return;
    const e={...x,yn:x.side===0?(F[bi]||[])[0]:(F[ai]||[])[0],big:x.d>0&&x.hp&&x.d>=0.35*Math.max(...x.hp.map((h,k)=>k===(x.side===0?1:0)?h+x.d:0))};
    for(let k=0;k<MID.length;k++){ const [test,pool]=MID[k]; if(usedP.has(k)) continue; let ok=false; try{ ok=test(e); }catch(_){} if(!ok) continue;
      usedP.add(k); if(hash(key+'|'+idx+'|'+k)%10<3) continue;   // いつも喋るわけではない
      const P=pool(e); out.push({t:x.t,side:-1,d:0,hp:x.hp,s:'解説「'+P[hash(key+'/'+k+'/'+idx)%P.length]+'」',kai:1}); n++; gap=0; break; } });
  return out; }
function stage(ai,bi,an){ const type=matchType(ai,bi,an); const r=an.r; const A=F[ai][0], B=F[bi][0]; an.type=type; an.tlabel=TLAB[type];
  const K0=F[ai][2]+'/'+F[bi][2]; let ln=0;
  const sys=(s,hp)=>({t:0,side:-1,s,d:0,hp:hp||[r.h0[0],r.h0[1]]});
  const kai=(s,hp)=>({t:0,side:-1,s:'解説「'+s+'」',d:0,hp:hp||[r.h0[0],r.h0[1]],kai:1});
  const P=(arr,o)=>fill(PK(arr,K0+'#'+(ln++)),o||{});
  const endHP=()=>{ const l=r.log[r.log.length-1]; return l?l.hp:[r.h0[0],r.h0[1]]; };

  /* ---------- 因縁の対決 ---------- */
  if(type==='innen'){ const rv=rival(ai,bi);
    const log=[sys('【因縁の対決】'+rv+'。'),
      sys(P(['この一点において、両者は決して相容れない。','この記述がある限り、両者が同じリングに上がる日は来ないはずだった。','長年、誰も触れずにきた因縁である。'])),
      sys(P(['{A}と{B}、ついに相まみえる。','{A}、入場。{B}、入場。会場が静まり返る。','両者、目を合わせない。Wikidataに書いてあるからだ。'],{A,B})),
      ...midKai(r.log.filter(x=>x.side>=0),K0,ai,bi)];
    const W=r.w===null?null:F[r.w][0], L=r.w===null?null:F[r.w===ai?bi:ai][0];
    log.push(sys(r.w===null?'因縁、決着つかず。この続きは記事の編集合戦に持ち越された。':P(['因縁、決着。{W}が{L}を下した。','{W}、因縁を断ち切った。少なくとも今日のところは。','{L}、膝をつく。因縁の記述だけが、静かに残った。'],{W,L}),endHP()));
    log.push(kai(P(['Wikidataの記述は変わりません。ただ、今日の勝敗は語り継がれるでしょう。どこにも書かれませんが','因縁は、終わりませんね。データがそう言っている以上は','両陣営とも、編集履歴に恥じない戦いでした','明日になれば、両者はまた何事もなかったようにリンクで結ばれています','この因縁を記述した編集者に、今日の試合を見せたかった']),endHP()));
    an.r={...r,log}; return an; }

  /* ---------- 瞬殺 ---------- */
  if(type==='shunsatsu'){ const gap=gapOf(ai,bi);
    if(gap&&r.w===(gap.a>gap.b?ai:bi)){ const w=gap.a>gap.b?ai:bi, W=F[w][0], L=w===ai?B:A, hp=[r.h0[0],r.h0[1]]; hp[w===ai?1:0]=0;
      const rt=gap.r>=1e8?jn(gap.r)+'倍':ratioTxt(gap.r), vw=fmtR(gap.k,Math.max(gap.a,gap.b)), vl=fmtR(gap.k,Math.min(gap.a,gap.b)), lab=RLAB[gap.k];
      const o={W,L,vw,vl,lab,rt,n:Math.max(gap.a,gap.b),m:Math.min(gap.a,gap.b)};
      const log=[sys('【瞬殺】試合開始のゴングが鳴る。')];
      if(gap.k==='_pv'){
        log.push(sys(P(['{L}、名乗りを上げる。記事を書いた編集者たちが、客席で拳を握った。','{L}、深く一礼して入場する。数は少なくとも、熱い拍手が起きた。','{L}、入場。この一戦で{L}を知る人もいるだろう。'],o)));
        log.push(sys(P(['{W}が入場すると、{vw}読まれてきた視線が一斉に{L}へ向いた。','{W}は名乗る必要がない。{vw}読まれているので、全員もう知っている。','{L}の記事は{vl}、{W}は{vw}。読まれた回数の差が、そのまま圧になった。'],o)));
      } else {
        log.push(sys(P(['{L}、構える。{W}は特に構えない。{lab}{vw}。それ自体が{W}の構えだ。','{L}、間合いを測る。{W}の{lab}は{vw}。間合いという概念が成立しない。','{L}、{W}を見上げる。見上げても、まだ{lab}{vw}の全体は見えない。'],o)));
        log.push(sys(P(['{L}は{W}の{lab}を測ろうとした。{vl}用の物差しでは、目盛りが足りなかった。','{L}の{lab}は{vl}。{W}の{lab}は{vw}。以上である。','{L}、渾身の一撃を放つ。{W}は、それを真正面から受け止めた。'],o)));
      }
      log.push({t:1,side:w===ai?0:1,d:r.h0[w===ai?1:0],hp,s:P(['{W}、構えを崩さない。{L}は最後まで前に出続けた。','決着。所要時間、0.3カウント。','{W}の大きさに、{L}は逃げずにぶつかっていった。'],o)});
      log.push(kai(P(['差は{rt}です。これを試合と呼んでいいのか、我々はいまも議論を続けています','{lab}で{rt}の差。戦術や気合いでどうにかなる差ではありません','{L}は何も悪くありません。ただ、{lab}が足りなかった','正直に申し上げて、組み合わせを決めた人に問題があります','{L}陣営、試合後のコメントは「比較の対象として不適切」とのことです','実況席から見えていたのは、ほぼ{W}だけでした'],o),hp));
      an.r={...r,log,w,kind:'KO',tick:1,hp,how:lab+'の差で瞬殺',summoned:[]}; an.tail='差は'+rt+'。勝負にならなかった。'; an.dec=[]; an.upset=false; return an; }
    const wS=r.w===ai?0:1, W=F[r.w][0], L=r.w===ai?B:A; const hits=r.log.filter(x=>x.side===wS);
    const log=[sys('【瞬殺】試合開始のゴングが鳴る。'),...hits.slice(-2)];
    log.push(sys(P(['{L}は反撃の機会をうかがっていた。あと一歩、届かなかった。','{L}には、まだ見せていない技があった。','{L}陣営、最後まで声援を送り続けた。'],{W,L}),endHP()));
    log.push(kai(P(['{W}はほぼ無傷です。{L}にとっては、事実の暴力でした','技の解説をしようと思っていたのですが、終わってしまいました','{L}は悪くありません。相手が{W}だった、それだけです'],{W,L}),endHP()));
    an.r={...r,log}; an.dec=an.dec.filter(d=>d.who===r.w); return an; }

  /* ---------- 比べ合い ---------- */
  if(type==='kurabe'){ const Q=kbQ(ai,bi), n=Q.length; an.kq=Q.map(x=>({...x,ia:ai,ib:bi})); let sa=0,sb=0; const hp=[r.h0[0],r.h0[1]]; const need=Math.ceil(n/2)+1;
    const step=[Math.ceil(r.h0[0]/need),Math.ceil(r.h0[1]/need)];
    const log=[sys(P(['【比べ合い】本日、殴り合いは行わない。両者の数字を、厳正に比べる。','【比べ合い】両者、拳を収める。ここからは数字の格闘技だ。','【比べ合い】ジャッジ陣が入場する。手にしているのは物差しと電卓である。'])),
      sys(P(['{n}本勝負。上回ったほうが1本を取る。それ以上でも以下でもない。','{n}本勝負。勝敗は、すでにWikipediaに書いてある。'],{n}))];
    const KANJI=['一','二','三','四','五'];
    Q.forEach((x,k)=>{ const aw=x.a>x.b; const W=aw?A:B, L=aw?B:A; const va=fmtR(x.k,x.a)+exN(ai,x.k), vb=fmtR(x.k,x.b)+exN(bi,x.k); const ratio=x.k==='yr'?(Math.abs(x.a-x.b)<=1?1.01:2):Math.max(x.a,x.b)/Math.min(x.a,x.b);
      const o={A,B,W,L,va,vb,lab:RLAB[x.k],k:k+1};
      let intro;
      if(x.k==='yr'&&isH(ai,bi)) intro=P(['{k}本目、年功序列。{A}は{va}生まれ、{B}は{vb}生まれ。先に生まれたほうが1本。','{k}本目、生まれた年。{A}、{va}。{B}、{vb}。先輩が1本を取る決まりだ。'],o);
      else if(x.k==='yr') intro=P(['{k}本目、古さ。{A}は{va}から、{B}は{vb}から存在していると申告する。','{k}本目、古さ。両者、戸籍に相当する資料を提出する。{A}、{va}。{B}、{vb}。'],o);
      else if(x.k==='_sl') intro=P(['{k}本目、言語版の数。{A}、{va}分の翻訳者を引き連れて入場。{B}は{vb}。','{k}本目、言語版の数。両陣営、各国語版の名刺を並べる。{A}、{va}。{B}、{vb}。'],o);
      else if(x.k==='_pv') intro=P(['{k}本目、1年間の閲覧数。両陣営、アクセス解析の結果を厳粛に提出する。{A}、{va}。{B}、{vb}。','{k}本目、閲覧数。どれだけ読まれたかで殴る、最も現代的な1本。{A}、{va}。{B}、{vb}。'],o);
      else if(x.k==='_ch') intro=P(['{k}本目、記事の文字数。両者、記事を印刷して持ち込む。{A}は{va}、{B}は{vb}。','{k}本目、文字数。{A}の記事は{va}、{B}は{vb}。ジャッジ陣は全文を読まずに数えた。'],o);
      else intro=P(['{k}本目、{lab}。{A}、{va}の札を掲げる。{B}、{vb}の札で応じる。','{k}本目、{lab}。両者、己の{lab}を申告せよ。{A}、{va}。{B}、{vb}。','{k}本目、{lab}。{A}、{va}。{B}、{vb}。会場がどよめく。'],o);
      if(aw) sa++; else sb++; const lo=aw?1:0; hp[lo]=Math.max(0,hp[lo]-step[lo]);
      const res=ratio>=10?P(['測るまでもなかった。{W}の1本。','ジャッジ陣、物差しを出しかけて、しまった。{W}。','{W}、1本。{L}陣営は数字を二度見した。'],o)
        :ratio<1.1?P(['ジャッジ陣、定規を三度当て直す。わずかな差で{W}の手が上がる。','協議は長引いた。僅差で{W}の1本。','ジャッジ陣、桁を数え直す。{W}、辛くも1本。'],o)
        :P(['ジャッジ陣、協議の末、{W}の手を挙げる。','{W}の1本。','レフェリーが{W}の手を挙げる。'],o);
      log.push({t:k+1,side:aw?0:1,d:0,hp:[hp[0],hp[1]],s:intro+' '+res+'（'+sa+'対'+sb+'）',mv:['K',RLAB[x.k],'',RLAB[x.k]+'：'+(aw?va+' 対 '+vb:vb+' 対 '+va)]});
      if(ratio>=100) log.push(kai(P(['{lab}で{L}の'+ratioTxt(ratio)+'。比べる前から分かっていたことですが、比べました','この一番は、比べるという行為の意味を問いかけています','{L}陣営としては、この項目が選ばれた時点で覚悟していたでしょう','桁が違います。桁が違うものを比べるのも、比べ合いの醍醐味です','{W}の数字を読み上げるのに、少し時間がかかりました'],o),[hp[0],hp[1]]));
      else if(ratio<1.05) log.push(kai(P(['僅差です。記事が一度編集されていれば、結果は逆だったかもしれません','この差は誤差ではありません。誤差ならジャッジ陣が困ります','ほぼ同じです。ほぼ同じですが、比べ合いに「ほぼ」はありません','ジャッジ陣、メガネを拭いています','この差を見るために、我々はここに集まりました','{L}陣営、写真判定を要求しています。数字に写真はありません'],o),[hp[0],hp[1]])); });
    const w=sa>sb?ai:bi, W=F[w][0], L=w===ai?B:A; const lastW=[...Q].reverse().find(x=>(x.a>x.b)===(sa>sb)); an.tail='決勝点は【'+RLAB[lastW.k]+'】。';
    const o={W,L,s:Math.max(sa,sb),t:Math.min(sa,sb),lab:RLAB[lastW.k]};
    log.push(sys(fill('{W}、{s}勝{t}敗で比べ合いを制した。',o)+(o.t===0?'完封である。':''),[hp[0],hp[1]]));
    log.push(kai(o.t===0?P(['{W}、数字の上では完勝です。数字の上では','{L}にとっては、どの項目を選んでも厳しい一日でした','1本も取れませんでした。{L}陣営は今夜、Wikipediaの加筆に励むことでしょう','全項目で上回る。比べ合いとして、これ以上なく正しい結果です'],o)
      :P(['最後は{lab}が明暗を分けました。{L}陣営は今夜、{lab}を見直すことになるでしょう','互いに一歩も引かない、いい比べ合いでした。誰も殴られていませんが','{L}も健闘しました。今日は数字の差が大きすぎました','ジャッジ陣の電卓が、今日も正確に仕事をしました','数字は変えられません。変えられるのは、次の項目選びだけです'],o),[hp[0],hp[1]]));
    an.r={...r,log,w,kind:'比べ合い',tick:n,hp,how:Math.max(sa,sb)+'勝'+Math.min(sa,sb)+'敗で勝利',summoned:[]}; an.dec=[]; an.upset=false; return an; }

  /* ---------- 泥仕合 ---------- */
  if(type==='doro'){ const moves=[], normal=[], ko=r.log.findIndex(x=>x.side>=0&&x.hp&&Math.min(x.hp[0],x.hp[1])<=0), RL=ko>=0?r.log.slice(0,ko+1):r.log; RL.forEach(x=>{ if(x.side<0) return; (/【/.test(x.s)?moves:normal).push(x); });
    const log=[sys(P(['【泥仕合】両者、決め手となる技は少ない。ここからは粘り比べだ。','【泥仕合】互いに決め手を持たない者同士の戦いが始まる。','【泥仕合】本日の対戦、事前の予想は真っ二つに割れた。']))];
    if(moves.length>5){ midKai(moves.slice(0,4),K0,ai,bi).forEach(m=>log.push(m)); const pre=moves[moves.length-2], n=moves.length-5;
      log.push(sys('（このあとも技の応酬が'+n+'手続いた）',pre.hp)); log.push(moves[moves.length-1]); }   /* 決着の一撃 */
    else midKai(moves,K0,ai,bi).forEach(m=>log.push(m));
    const last=RL[RL.length-1]; const o={A,B,n:normal.length};
    if(normal.length>=2) log.push({...last,side:-1,d:0,s:P(['（{A}、地道に殴る。{B}、地道に殴り返す。これが{n}回続いた。観客は息をのんで見守っている）','（以後、技のない殴り合いが{n}回続く。実況席では弁当が配られた）','（{n}回の殴り合い。どちらも相手の記事を読んでいないことが明らかになっていく）'],o)});
    if(r.kind==='判定'){ const C=[['_ch','記事の文字数','文字数の多いほう'],['m0','名前の音の数','名前が長いほう']];
      const c=C[hash(K0)%C.length]; const va=c[0]==='m0'?F[ai][4]:dimv(ai,c[0]), vb=c[0]==='m0'?F[bi][4]:dimv(bi,c[0]);
      log.push({...last,side:-1,d:0,s:'15カウント終了。両者、まだ立っている。'});
      log.push({...last,side:-1,d:0,s:P(['ジャッジ陣、協議に入る。……協議は長引いている。','ジャッジ陣、協議に入る。一人が「もう引き分けでいいのでは」と言い、却下された。'])});
      let w=r.w;
      if(va!==null&&vb!==null&&va!==vb&&(r.w===null||r.w===(va>vb?ai:bi))){ w=va>vb?ai:bi; const W=F[w][0], L=w===ai?B:A; const fa=c[0]==='m0'?va+'音':unitv(c[0],va), fb=c[0]==='m0'?vb+'音':unitv(c[0],vb);
        log.push({...last,side:-1,d:0,s:'ジャッジ陣は苦渋の決断として、勝敗を「'+c[1]+'」で決めると発表した。'+A+'、'+fa+'。'+B+'、'+fb+'。'+c[2]+'、'+W+'の勝ち。'});
        log.push({...last,side:-1,d:0,s:P(['{L}陣営から抗議の声が上がったが、受理されなかった。','{L}、判定に一礼する。納得はしていない。','{W}、勝ち名乗りを受ける。本人が一番驚いている。'],{W,L})});
        an.tail='泥仕合の末、判定基準は「'+c[1]+'」。'; }
      else log.push({...last,side:-1,d:0,s:'ジャッジ陣、残りの体力の差で'+(w===null?'引き分け':F[w][0]+'の勝ち')+'を宣告。異論は出なかった。両者の健闘に、場内から拍手が送られた。'});
      log.push(kai(P(['泥仕合でした。いい意味でも悪い意味でもなく、泥仕合でした','両者とも、持てる事実を出し切りました','この試合で得たものは何か。我々は答えを持ち合わせていません','判定基準を決めたジャッジ陣の勇気を、まず称えたいと思います','記録上は決着です。記憶には、たぶん残りません']),last.hp));
      an.r={...r,log,w,how:'泥仕合の末に判定勝ち'}; if(w!==r.w){ an.dec=[]; an.upset=false; } return an; }
    log.push({...last,side:-1,d:0,s:r.w===null?'泥仕合の末、両者同時に倒れた。ジャッジ陣は顔を見合わせた。':P(['泥仕合の末、{W}がかろうじて立っていた。理由は誰にも分からない。','{L}、ゆっくりと倒れる。{W}も倒れかけたが、踏みとどまった。','決着。{W}の勝ち。ただし、勝ったという実感は本人にもない。'],{W:F[r.w][0],L:F[r.w===ai?bi:ai][0]})});
    log.push(kai(P(['泥仕合でした。いい意味でも悪い意味でもなく、泥仕合でした','記録上は{W}の勝ちです。記録に残す価値があるかは別として','両者とも、記事が育てば、また違う戦いが見られるでしょう'],{W:r.w===null?'':F[r.w][0]}),last.hp));
    an.r={...r,log,how:'泥仕合を制してKO勝ち'}; return an; }

  /* ---------- 通常の試合：決着に解説を一言 ---------- */
  if(r.log.length){ const last=r.log[r.log.length-1]; const W=r.w===null?'':F[r.w][0], L=r.w===null?'':F[r.w===ai?bi:ai][0];
    const lastHit=[...r.log].reverse().find(x=>x.side>=0&&x.d>0&&(r.w===null||x.side===(r.w===ai?0:1))); const lm=lastHit?(lastHit.s.match(/【(.+?)】/)||[])[1]:null;
    const o={W,L,lm:lm||'通常攻撃'};
    const wS=r.w===ai?0:1, rem=r.w===null?0:r.hp[wS]/r.max[wS];
    const pool=r.w===null?['相打ちです。事実と事実がぶつかると、こういうことも起きます','両者同時に倒れました。Wikidata上は、どちらも健在です','引き分け。記事の編集合戦なら、まだ続いていたでしょう']
      :an.upset?['下馬評では{L}が上でした。事実は、下馬評より強い','番狂わせです。Wikidataの記述ひとつで、ここまで変わるものなんですね','{L}陣営は、記事のどの一行に負けたのかを調べることになるでしょう','下馬評を覆しました。下馬評を出していたのは私です']
      :r.kind==='判定'?['判定です。両者、記事の続きで巻き返してほしい','15カウントでは決着がつきませんでした。両者とも、最後まで倒れませんでした','判定勝ち。勝った側も、少し申し訳なさそうです']
      :r.tick<=4?['{W}、{t}カウントで終わらせました。記事を読む時間もありませんでした','早い。{W}、{L}に名乗る間も与えませんでした','開始早々の決着。{L}の記事は、今日も誰かの調べものを支えています']
      :rem<0.1?['{W}、体力はわずか。勝者も満身創痍です','紙一重でした。一行の加筆で結果は逆だったでしょう','{W}、立ってはいますが、記事の半分は持っていかれた気分でしょう']
      :lm?['フィニッシュは【{lm}】。事実で殴るとは、こういうことです','最後は【{lm}】。{W}、記事に書いてあることを全部使い切りました','【{lm}】で決着。{L}も、書いてあることで堂々と戦いました','【{lm}】。この技を、記事の編集者は想定していなかったはずです']
      :['最後は普通に殴って決着。技を出し尽くしたあとは、記事の長さではなく気持ちです','技が尽きてからが本当の勝負でした。粘り強い戦いでした'];
    o.t=r.tick;
    an.r={...r,log:[...(r.st?r.log:midKai(r.log,K0,ai,bi)),kai(P(pool,o),last.hp)]}; }
  return an; }

/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */
const HOLD={};            // 事件の疑いがあり、確認するまで対戦させない記事 {index: 理由}
const QIX={};
const FIXK={'標高':'e','高さ':'h','重さ':'m','面積':'a','人口':'p','長さ':'l','深さ':'d','速さ':'s'};
let FIX=null, FIXP=null, UNH=null;
function fixLoad(){ if(FIX) return Promise.resolve(); return FIXP||(FIXP=Promise.all([FETCH(DATA_BASE+'fix.json').then(r=>r.ok?r.json():{}).catch(()=>({})),FETCH(DATA_BASE+'unhold.json').then(r=>r.ok?r.json():{}).catch(()=>({}))]).then(([o,u])=>{ UNH=u||{}; FIX=o||{}; })); }
const unheld=(t,why)=>!!UNH&&(!!(UNH['記事']||{})[t]||!!(UNH['理由']||{})[String(why).replace(/（[^（）]*年[^（）]*）$/,'')]);   // 確かめて対戦に戻した記事
const FXNB=256, FXA={}, FXAP={};
function fixAuto(t){ const k=fnv(t)%FXNB; return FXAP[k]||(FXAP[k]=FETCH(DATA_BASE+'fixa/'+k+'.json').then(r=>r.ok?r.json():{}).catch(()=>({})).then(o=>{ Object.assign(FXA,o); })); }
function register(rec){ const t=rec.f[1]; { const fc=FIX&&FIX[t]&&FIX[t]['記事の作成']; if(typeof fc==='string'&&/^\d{4}-\d{2}$/.test(fc)&&rec.gen) rec={...rec,gen:{...rec.gen,ct:fc}}; } if(rec.hold&&unheld(t,rec.hold)){ rec={...rec}; delete rec.hold; }
  { const fx=(FIX&&FIX[t])||FXA[t]?{...(FXA[t]||{}),...((FIX&&FIX[t])||{})}:null; if(fx){ rec.qt={...(rec.qt||{})}; const PN={e:'標高落とし',h:'急降下',m:'のしかかり',a:'領土拡大',p:'人海戦術',l:'全長包囲',d:'深淵送り'};
    for(const [p,d] of Object.entries(MAP)) if(Array.isArray(fx[d[2]])&&fx[d[2]].length) rec.ext=(rec.ext||[]).map(e=>e[0]===p?[e[0],e[1],fx[d[2]]]:e);
    if(Array.isArray(fx['主要作品'])&&fx['主要作品'].length){ rec.ext=(rec.ext||[]).map(e=>e[0]==='P800'?[e[0],e[1],fx['主要作品']]:e); }
    if('職業' in fx&&rec.gen){ rec.gen={...rec.gen}; if(typeof fx['職業']==='string'&&fx['職業']) rec.gen.job=fx['職業']; else delete rec.gen.job; }
    for(const [k,v] of Object.entries(fx)){ const q=FIXK[k]; if(!q) continue; if(typeof v==='number'&&v>0) rec.qt[q]=v; else if(v===null||typeof v==='number'){ delete rec.qt[q]; rec.f=rec.f.slice(); rec.f[7]=(rec.f[7]||[]).filter(m=>m[1]!==PN[q]); } } } } /* 振り分けは正式な記事名で（表示名は同名の別記事と重なることがある） */ if(TIX[t]!==undefined) return TIX[t]; const i=F.length;
  F.push(rec.f); TIX[t]=i; QIX[rec.f[2]]=i; EXT[i]=(rec.ext||[]).map(e=>e[0]!=='_m'&&Array.isArray(e[2])&&e[2].length>2?[e[0],e[1],e[2].slice(0,2),e[2].slice(2)]:e); if(rec.qt) QT[i]=rec.qt; if(rec.wp) WP[i]=rec.wp; if(rec.sn) SN[i]=rec.sn; if(rec.gen){ const g={...rec.gen}; if(Array.isArray(g.r)&&g.r.length>3){ g.ra=g.r.slice(3); g.r=g.r.slice(0,3); } GEN[i]=g; }   /* 一覧の事実・別名は先頭2件を本文に使い、残り（e[3]・ra）は脚注で見せる */ if(rec.hold) HOLD[i]=rec.hold;
  for(const [q,txt] of Object.entries(rec.rv||{})){ const j=QIX[q]; if(j!==undefined&&j!==i) RV[Math.min(i,j)+','+Math.max(i,j)]=txt; }
  CL[i]=rec.p?['Q5','ヒト']:(rec.gen&&rec.gen.c?[rec.gen.c,rec.gen.c]:undefined); prepMeta(i); SB[i]=rec.sb||0; SK[i]=rec.sk||null; SQ[i]=rec.sq||null; POOL[i]=mvName(makePool(i)).map(m=>{ const t=(rec.sr||{})[m[1]]; if(t===undefined) return m; const c=[...m]; c[4]=t; return c; }); if(rec.hold||EXCL.has(t)) BLOCK.add(i); return i; }
const BLOCK=new Set();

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
