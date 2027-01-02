/* 置き場所：別のサイトに載せるときは、HTML 側で window.HK_ORIGIN に本家のアドレスを入れる */
const HK_SITE=window.HK_ORIGIN||location.origin, HKD=window.HK_ORIGIN?window.HK_ORIGIN+'/':'', OLDP=false;
// カメラを止められた枠の中か（iPhone の Safari には許可を聞く道具がないので、よそのサイトの枠の中なら止められているとみなす）
const HKF=!!window.HK_ORIGIN&&(()=>{ try{ const p=document.permissionsPolicy||document.featurePolicy; if(p) return !p.allowsFeature('camera'); }catch(_){} try{ return window.top!==window&&window.top.location.origin!==location.origin; }catch(_){ return true; } })();
const hkWorker=u=>{ if(!HKD) return new Worker(u,{type:'module'}); const b=URL.createObjectURL(new Blob(['import '+JSON.stringify(HKD+u)+';'],{type:'text/javascript'})); return new Worker(b,{type:'module'}); };

const NOSTAT=(()=>{ const K='hk-nostat', q=new URLSearchParams(location.search).get('nostat'); if(q==='1') window.name=K; if(q==='0'&&window.name===K) window.name=''; try{ if(q==='1') localStorage.setItem(K,'1'); if(q==='0') localStorage.removeItem(K); return q==='1'||window.name===K||localStorage.getItem(K)==='1'; }catch(_){ return window.name===K; } })();   // 動作確認に使うブラウザは数えない
/* ---------- 記事データ：必要になった記事だけを読み込む ---------- */
const F=[], RV={}; let VER='', N=0, NB=4096, POPULAR=[], EXCL=new Set();
const fnv=t=>{ let h=0x811c9dc5; for(let k=0;k<t.length;k++){ h^=t.charCodeAt(k); h=Math.imul(h,0x01000193)>>>0; } return h>>>0; };
const BUCKET={};   // 読み込んだ振り分けファイル {番号: {記事名: レコード}}
const TIX={};      // 記事名 → 番号
const TIDX={};     // 記事名だけの索引（data/t/）：候補を収録記事に絞るため
async function tindex(k){ if(!TIDX[k]) TIDX[k]=fetch(HKD+'data/t/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    return new Set(JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text())); }).catch(()=>{ delete TIDX[k]; return new Set(); }); return TIDX[k]; }
async function inData(t){ return (await tindex(fnv(t)%NB)).has(t); }
// 入力に合う候補：Wikipediaの検索候補（読み・転送ページにも強い）から、収録している記事だけを残す
// 部分一致：記事名を2文字ずつに切った索引（data/g/）から、いちばん絞り込める2文字の一覧を取り、全体を含むものだけ残す
const GIDX={};
async function gindex(k){ if(!GIDX[k]) GIDX[k]=fetch(HKD+'data/g/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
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
async function bucket(k){ if(!BUCKET[k]) BUCKET[k]=fetch(HKD+'data/a/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status);
    const ds=new DecompressionStream('gzip'); return JSON.parse((await new Response(r.body.pipeThrough(ds)).text()).replace(/"所属先：/g,'"〜の一部：')); }).catch(e=>{ delete BUCKET[k]; throw e; }); return BUCKET[k]; }
const REDIR={};   // 転送ページの名前 → 転送先の記事名（問い合わせた結果を覚えておく）
function redirTo(t){ if(typeof document==='undefined') return Promise.resolve(null);   /* サーバーでは問い合わせない（ブラウザが正式な記事名で送ってくる） */ if(!(t in REDIR)) REDIR[t]=fetch('https://ja.wikipedia.org/w/api.php?'+new URLSearchParams({action:'query',format:'json',origin:'*',redirects:1,titles:t})).then(r=>r.json()).then(j=>{ const q=j.query||{}; const n=((q.normalized||[])[0]||{}).to||t; return ((q.redirects||[]).find(x=>x.from===n)||{}).to||(n!==t?n:null); }).catch(()=>null); return REDIR[t]; }
async function loadTitle(t,rd){ t=String(t||'').trim(); await Promise.all([fixLoad(),t?fixAuto(t):0]); if(!t||EXCL.has(t)) return -1; if(TIX[t]!==undefined) return TIX[t];
  const b=await bucket(fnv(t)%NB); const rec=b[t]; if(rec) return register(rec); if(rd) return -1; const to=await redirTo(t); return to&&to!==t?loadTitle(to,1):-1; }
const $=s=>document.querySelector(s);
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
const PICK={}, SB=[], SK=[], SQ=[], OM=[];   // OM：勝ちすぎる記事の重り（攻撃から引く数）。SQ：必殺技のもとになった本文の一文 {t 一文, k 言葉}
   // SK：必殺技 [技の名前, 珍しさ]
const skX=v=>0.8+0.4*v, SKC=[.6,.8,1,1.2], SKLOW=.35;   // SKC：ボタンがあったころの記録で、何回目の行動で打ったかによる威力の倍率。SKLOW：追い込まれて必殺技を出す体力の割合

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
  const mk=(i,o)=>{const f=F[i], s=f[3]; return {i,name:f[0],maxhp:RN&&i!==RN.i?Math.max(1,Math.round(s[0]*RN.s)):s[0],hp:RN?(i===RN.i?RN.hp:Math.max(1,Math.round(s[0]*RN.s))):hp0(i,s[0]),atk:s[1]-(opt.st&&opt.st.n>=6&&OM[i]||0),df:s[2],spd:s[3],rate:s[3]+30,g:0,n:0,out:false,atkb:0,guard:0,used:{},first:true,year:f[8],
    moves:opt.noMoves?[]:pickMoves(i,o).filter(m=>!(opt.disable&&opt.disable[i]===m[1]))};};
  const A=mk(ai,bi),B=mk(bi,ai); const riv=opt.noRiv?null:rival(ai,bi); const log=[]; const key=F[ai][2]+F[bi][2]; const summoned=[], h0=[A.hp,B.hp];
  if(riv) log.push({t:0,side:-1,s:'【因縁】'+riv+'。両者とも初撃1.5倍',d:0,hp:[A.hp,B.hp]});
  const baseDmg=(x,y)=>Math.max(1,x.atk+x.atkb-Math.floor(y.df/2));
  const ST=opt.st, isS=m=>m[9]!==undefined, AU=!!ST&&ST.n>SKC.length, hand=x=>!!ST&&!AU&&x.i===ST.i||!!RN&&x.i===RN.i, sN=ST?Math.max(1,Math.min(SKC.length,ST.n||SKC.length)):0;
  const skOf=x=>x.moves.find(m=>isS(m)&&!x.used[m[1]]), left=x=>x.moves.filter(m=>!x.used[m[1]]&&!(hand(x)&&isS(m)));   // hand：ボタンで打っていた側は、必殺技を自分では選ばない
  const est=(x,y,m)=>{ const b0=baseDmg(x,y), T=m[4]; return m[9]!==undefined?b0*skX(m[9]):m[0]==='STRIKE'?b0*(1+0.15*T):m[0]==='MULTI'?(1+Math.floor(T/2))*Math.max(1,Math.round(b0*0.5)):m[0]==='SUMMON'?b0*1.5:m[0]==='NAME'?b0:b0*0.6; };
  /* 戦況を見て次の技を選ぶ */
  /* 構えを考えない場合に選ぶ技（相手の次の一手を読むのにも使う。n は何回目の行動か） */
  const plain=(x,y,n)=>{ const L=left(x); if(!L.length) return [null,''];
    const heal=L.find(m=>m[0]==='HEAL'); if(heal&&x.hp<=x.maxhp*0.45) return [heal,'（追い込まれて）'];
    const sk=L.find(m=>m[9]!==undefined), ot=L.filter(m=>m!==sk);   // 必殺技は、とどめを刺せるときか、ほかの技を出し尽くしたときに出す
    if(sk) return [!ot.length||est(x,y,sk)*(1-(y.guard||0))>=y.hp||AU&&x.hp<=x.maxhp*SKLOW?sk:ot[0],''];
    const atk=L.filter(m=>!['GUARD','HEAL','SENIORITY'].includes(m[0])); const fin=atk.find(m=>est(x,y,m)>=y.hp);
    if(fin&&fin!==L[0]&&n>1) return [fin,'（ここで決めにいく）'];
    return [L[0],''];};
  const choose=(x,y)=>{ const L=left(x); if(!L.length) return [null,''];
    const guard=L.find(m=>m[0]==='GUARD'); const yn=hand(y)&&y.n+1===SKC.length&&skOf(y)||plain(y,x,y.n+1)[0]; if(guard&&BIG(yn)&&!y.out&&!(x.hp<=x.maxhp*0.45&&L.some(m=>m[0]==='HEAL'))) return [guard,'（'+y.name+'の大技の気配を察して）'];
    return plain(x,y,x.n);};
  /* くらべ合いで負ける技は、威力が控えめになる（勝ち抜き戦が使う） */
  const clashW=(x,y,m)=>{ const c=CLASH[m[1]], a=QT[x.i], b=QT[y.i]; return c&&a&&b&&a[c[0]]>0&&b[c[0]]>a[c[0]]&&jn(b[c[0]]-a[c[0]])!=='0'?.6:1; };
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
  let tick; const used={[ai]:[],[bi]:[]};
  /* 勝ち抜き戦：遊び手の必殺技は、押した瞬間（acts 手目のあと）に割り込む */
  const P=RN&&B.i===RN.i?B:A, O=P===A?B:A; let acts=0;
  const aimR=()=>{ const m=P.moves.find(x=>isS(x)&&!P.used[x[1]]); if(!m||!P.hp||!O.hp) return 0; let d=Math.max(1,Math.round(Math.round(baseDmg(P,O)*skX(m[9])*RSP.sk)*clashW(P,O,m))); if(O.guard) d-=Math.round(d*O.guard); return d; }, aimA=RN?aimR():0;
  const cut=()=>{ if(!RN||acts!==RN.hit||!P.hp||!O.hp) return; const m=P.moves.find(isS); if(!m) return; const r=act(P,O,tick||0,m); O.hp=Math.max(0,O.hp-r.d); acts++; log.push({t:tick||0,side:P===A?0:1,s:r.line,d:r.d,hp:[A.hp,B.hp],mv:r.mv,sk:1,aim:0}); }; cut();

  for(tick=1;tick<=(RN?60:15);tick++){ if(A.hp===0||B.hp===0) break; const bA=A.g,bB=B.g; A.g+=A.rate; B.g+=B.rate; const actors=[A,B].filter(x=>x.g>=100); if(!actors.length) continue;
    let groups; if(actors.length===2){const l=(100-bA)*B.rate, r=(100-bB)*A.rate; groups=l<r?[[A],[B]]:l>r?[[B],[A]]:[[A,B]];} else groups=[actors]; if(RN) groups=groups.flatMap(g=>g.length>1?[[P],[O]]:[g]);   // 勝ち抜き戦に相打ちはない。同時なら遊び手が先
    for(const g of groups){ if(A.hp===0||B.hp===0) break; const res=g.map(x=>{const y=x===A?B:A; x.g-=100; return [x,y,act(x,y,tick)];}); g.forEach(x=>{ if(x.gnew){ x.guard=x.gnew; x.gnew=0; } });
      for(const [x,y,r] of res){ y.hp=Math.max(0,y.hp-r.d); log.push({t:tick,side:x===A?0:1,s:r.line,d:r.d,hp:[A.hp,B.hp],mv:r.mv}); acts++; if(r.mv) used[x.i].push(r.mv[1]); if(RN){ log[log.length-1].cr=r.cr; log[log.length-1].aim=aimR(); } } if(RN) cut(); }
    if(A.hp===0||B.hp===0) break; }
  let w=null,kind; if(A.hp===0&&B.hp===0) kind='相打ち'; else if(B.hp===0){kind='KO';w=ai;} else if(A.hp===0){kind='KO';w=bi;} else {kind='判定'; const l=A.hp*B.maxhp,r=B.hp*A.maxhp; w=l>r?ai:r>l?bi:null;}
  return {w,kind,tick:Math.min(tick,15),log,hp:[A.hp,B.hp],max:[A.maxhp,B.maxhp],h0,riv,used,summoned,...(RN?{aimA}:{}),...(ST?{st:ST}:{})};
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
function loadDay(no){ return RSL[no]||(RSL[no]=Promise.all([fetch(HKD+'data/r/'+no+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }),fixLoad()]).then(([o])=>{ for(const t in o.fx) FXA[t]={...o.fx[t],...(FXA[t]||{})}; return o.l.map(([t,w,g,d])=>({i:EXCL.has(t)?-1:TIX[t]!==undefined?TIX[t]:register(o.rec[t]),t,w,g,d:d||t.replace(/ \([^)]*\)$/,'')})).filter(f=>f.i>=0&&!BLOCK.has(f.i)); }).catch(e=>{ delete RSL[no]; throw e; })); }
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

/* ---------- 記録（この端末だけ） ---------- */
try{ if(Object.values(JSON.parse(localStorage.getItem('hk_today')||'{}')||{}).some(x=>x&&x.done)) document.getElementById('today')?.classList.add('tdl2'); }catch(_){}
setTimeout(()=>{ try{ const e=document.getElementById('eyebrow'); if(!e) return; const show=()=>document.documentElement.classList.toggle('nostat',localStorage.getItem('hk-nostat')==='1'); show();
  let n=0, t=0; e.addEventListener('click',()=>{ const now=Date.now(); n=now-t<800?n+1:1; t=now; if(n>=5){ n=0; if(localStorage.getItem('hk-nostat')==='1') localStorage.removeItem('hk-nostat'); else localStorage.setItem('hk-nostat','1'); show(); } }); }catch(_){} },0);
setTimeout(()=>{ try{ if(NOSTAT){ const m=document.querySelector('link[rel="manifest"]'); if(m) m.href='manifest-nostat.webmanifest'; } }catch(_){} },0);
{ const siv=Element.prototype.scrollIntoView; Element.prototype.scrollIntoView=function(...a){ const d=this.closest&&this.closest('details.more'); if(d){ d.hidden=false; if(!d.open) d.open=true; } return siv.apply(this,a); }; }
const REC_KEY='wb-record-v1';
let rec={battles:0,upsets:0,best:0};
try{ const s=JSON.parse(localStorage.getItem(REC_KEY)||'null'); if(s) rec={...rec,...s}; }catch(_){}
const saveRec=()=>{ try{ localStorage.setItem(REC_KEY,JSON.stringify(rec)); }catch(_){} };
function renderRec(){ if(!OLDP){ $('#record').innerHTML=`<div class="mine">${[['mr1','見つけた種類'],['mr3','王者になった回数'],['mr2','その日の王者']].map(x=>`<span class="st"><b id="${x[0]}">0</b><small>${x[1]}</small></span>`).join('')}</div><div class="cols">${[['dexbtn','技図鑑','dexp'],['achbtn','称号','achp']].map(x=>`<button type="button" class="btn small colb" id="${x[0]}"><span>${x[1]}</span><span class="dexp" id="${x[2]}"></span></button>`).join('')}</div><div class="mrnm" id="mrnm" hidden></div>`; setTimeout(mrDraw,0); dexBind(); achBind(); return; }
  const A=(typeof ALL!=='undefined'&&ALL&&ALL.plays+ALL.throne>=10000)?`<div class="all">みんなで <b>${(ALL.plays+ALL.throne).toLocaleString()}</b>試合</div>`:'';
  $('#record').innerHTML=A+`<div class="mine"><span class="you">あなた</span><span class="st"><b>${rec.battles}</b><small>観戦した試合</small></span><span class="st"><b>${rec.upsets}</b><small>見た番狂わせ</small></span><span class="st"><b>${rec.best}</b><small>見た最長の連勝</small></span></div><div class="cols"><span class="you">コレクション</span><button type="button" class="btn small colb" id="dexbtn"><span>技図鑑</span><span class="dexp" id="dexp"></span></button><button type="button" class="btn small colb" id="plbtn"><span>選手図鑑</span><span class="dexp" id="plp"></span></button><button type="button" class="btn small colb" id="achbtn"><span>称号</span><span class="dexp" id="achp"></span></button></div>`; dexBind(); plBind(); achBind(); }
const colP=p=>{ const m=String(p.textContent).match(/(\d+)／(\d+)/), b=p.closest('.colb'); if(m&&b) b.style.setProperty('--p',(+m[1]/Math.max(1,+m[2])*100).toFixed(1)+'%'); };
const PL_KEY='hk-pldex';
function plGet(){ try{ const d=JSON.parse(localStorage.getItem(PL_KEY)||'{}'); return d&&typeof d==='object'?d:{}; }catch(_){ return {}; } }
let PLCAT=null; const plCat=()=>PLCAT||(PLCAT=fetch(HKD+'data/playerdex.json?v=1').then(r=>r.ok?r.json():[]).catch(()=>[]));
const plKey=i=>{ const P=POOL[i]||[]; const j=P.find(m=>m[1]==='本業'), c=P.find(m=>m[1]==='正体開示'); return j?'j:'+j[2]:c?'c:'+c[2]:null; };
async function plRec(list){ const cat=await plCat(), has=new Set(cat.map(x=>x[0])), d=plGet(), nw=[];
  for(const i of list){ if(i==null||i<0||!F[i]) continue; const k=plKey(i); if(!k||!has.has(k)) continue; const x=d[k]||(d[k]={n:0,f:F[i][0]}); if(!x.n) nw.push([k.slice(2),F[i][0]]); x.n++; x.l=F[i][0]; }
  try{ localStorage.setItem(PL_KEY,JSON.stringify(d)); }catch(_){} plBind(); return nw; }
function plBind(){ const b=$('#plbtn'); if(!b) return; b.onclick=plOpen; plCat().then(c=>{ const d=plGet(), p=$('#plp'); if(p) p.textContent=c.filter(x=>d[x[0]]).length+'／'+c.length, colP(p); }); }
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
    $('#plclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); dl.scrollTop=0; } }); }
const ACH_KEY='hk-ach';
function achGet(){ try{ const a=JSON.parse(localStorage.getItem(ACH_KEY)||'{}'); return {got:{},fl:{},...(a&&typeof a==='object'?a:{})}; }catch(_){ return {got:{},fl:{}}; } }
function achPut(a){ try{ localStorage.setItem(ACH_KEY,JSON.stringify(a)); }catch(_){} }
function achFlag(k){ const a=achGet(); if(!a.fl[k]){ a.fl[k]=1; achPut(a); } }
const ACHS=!OLDP?[
 ['x1','はじめての1枚','はじめて呼び出した',s=>s.m>=1,'図鑑'],['x10','見習い収集家','10種類集めた',s=>s.m>=10],['x30','収集家','30種類集めた',s=>s.m>=30],['x100','百種の主','100種類集めた',s=>s.m>=100],['x300','歩く百科事典','300種類集めた',s=>s.m>=300],
 ['xs6','棚めぐり','6つの棚をうめた',s=>s.sh>=6],['xs12','全館制覇','すべての棚をうめた',s=>s.sh>=MC.length],['xa','小さな動物園','生きものを10種類集めた',s=>s.sc.a>=10],['xf','食いしん坊','食べもの・飲みものを10種類集めた',s=>s.sc.f>=10],['xt','道具箱','文具と道具を10種類集めた',s=>s.sc.s>=10],['xh','歴史の証人','歴史とできごとを5種類集めた',s=>s.sc.H>=5],
 ['xp','規格外','戦闘力10,000以上を呼び出した',s=>s.hi>=10000],['xl','能ある鷹','戦闘力500未満を呼び出した',s=>s.lo<500],
 ['th1','王座奪取','今日の王者になった',s=>s.r.th>=1,'王者'],['th5','王座の常連','今日の王者に5回なった',s=>s.r.th>=5],['th30','王の中の王','今日の王者に30回なった',s=>s.r.th>=30],['kl','大金星','王者の3分の1以下の戦闘力で勝った',s=>s.r.low],['kt','言葉の力','書いてある言葉で王者になった',s=>s.r.wd],
 ['df5','鉄壁','挑戦を5回しりぞけた',s=>s.r.df>=5],['dy1','歴代の王者','その日の最後の王者になった',s=>s.dy>=1],['dy7','七つの王冠','その日の最後の王者に7回なった',s=>s.dy>=7],
 ['d10','技マニア見習い','技図鑑を10種類集めた',s=>s.dex>=10,'技'],['d50','技マニア','技図鑑を50種類集めた',s=>s.dex>=50],['d100','技博士','技図鑑を100種類集めた',s=>s.dex>=100],['d200','技の生き字引','技図鑑を200種類集めた',s=>s.dex>=200],
 ['r1','激レアハンター','激レアの技を1つ見た',s=>s.rare>=1],['r10','激レア収集家','激レアの技を10種類見た',s=>s.rare>=10],['r30','激レア王','激レアの技を30種類見た',s=>s.rare>=30],
 ['kd','全系統制覇','打撃・召喚・連撃・守り・回復・縛る・鈍らせる・速さの技を、それぞれ1つ以上見た',s=>s.kinds>=8],['big','ド派手好き','とどめの必殺技を見た',s=>s.fl.big],['draw','痛み分け','引き分けを見た',s=>s.fl.draw],
 ['t1','予想屋デビュー','勝敗の予想を1回当てた',s=>s.th>=1,'予想'],['t10','予想屋','勝敗の予想を10回当てた',s=>s.th>=10],['ts3','三連単','勝敗の予想を3日続けて当てた',s=>s.ts>=3],['ts7','千里眼','勝敗の予想を7日続けて当てた',s=>s.ts>=7]]:[
 ['b1','初観戦','試合を1つ観戦した',s=>s.b>=1],['b10','常連客','試合を10観戦した',s=>s.b>=10],['b50','かぶりつき','試合を50観戦した',s=>s.b>=50],['b100','百科の虫','試合を100観戦した',s=>s.b>=100],['b500','生き字引','試合を500観戦した',s=>s.b>=500],
 ['u1','波乱の目撃者','番狂わせを1回見た',s=>s.u>=1],['u10','荒れる会場','番狂わせを10回見た',s=>s.u>=10],['u50','下馬評クラッシャー','番狂わせを50回見た',s=>s.u>=50],
 ['s5','連勝街道','5連勝を見た',s=>s.best>=5],['s10','無敵の目撃者','10連勝を見た',s=>s.best>=10],
 ['d10','技マニア見習い','技図鑑を10種類集めた',s=>s.dex>=10],['d50','技マニア','技図鑑を50種類集めた',s=>s.dex>=50],['d100','技博士','技図鑑を100種類集めた',s=>s.dex>=100],['d200','技の生き字引','技図鑑を200種類集めた',s=>s.dex>=200],
 ['r1','激レアハンター','激レアの技を1つ見た',s=>s.rare>=1],['r10','激レア収集家','激レアの技を10種類見た',s=>s.rare>=10],['r30','激レア王','激レアの技を30種類見た',s=>s.rare>=30],
 ['kd','全系統制覇','打撃・召喚・連撃・守り・回復・縛る・鈍らせる・速さの技を、それぞれ1つ以上見た',s=>s.kinds>=8],
 ['big','ド派手好き','とどめの必殺技を見た',s=>s.fl.big],['draw','痛み分け','引き分けを見た',s=>s.fl.draw],['night','深夜の観戦者','夜中の0時から4時に観戦した',s=>s.fl.night],
 ['t1','予想屋デビュー','勝敗の予想を1回当てた',s=>s.th>=1],['t10','予想屋','勝敗の予想を10回当てた',s=>s.th>=10],['ts3','三連単','勝敗の予想を3日続けて当てた',s=>s.ts>=3],['ts7','千里眼','勝敗の予想を7日続けて当てた',s=>s.ts>=7],
 ['p1','応援団入団','県の応援試合を1回した',s=>s.pt>=1],['p10','応援団長','県の応援試合を10回した',s=>s.pt>=10],['p50','名誉県民','県の応援試合を50回した',s=>s.pt>=50],['pk5','全国行脚','5つの都道府県を応援した',s=>s.pn>=5],['pk47','47都道府県制覇','47都道府県すべてを応援した',s=>s.pn>=47]];
/* 王座の記録（この端末だけ。hk-mrec = {th:王者になった回数, dy:{日付:その日の最後の王者だった自分の記事}, df:防いだ回数, low・wd:一度でもあれば1}） */
const mrGet=()=>{ let o=null; try{ o=JSON.parse(localStorage.getItem('hk-mrec')||'null'); }catch(_){} o=o&&typeof o==='object'&&!Array.isArray(o)?o:{}; if(!o.dy||typeof o.dy!=='object') o.dy={}; return o; };
const mrPut=o=>{ try{ localStorage.setItem('hk-mrec',JSON.stringify(o)); }catch(_){} mrDraw(); }, mrDays=o=>Object.keys(o.dy).length;
function mrDraw(){ const o=mrGet(), put=(q,n)=>{ const e=$(q); if(e) e.textContent=n.toLocaleString('ja-JP'); }; put('#mr1',mnList().length); put('#mr2',mrDays(o)); put('#mr3',+o.th||0); let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){} const e=$('#mrnm'); if(!e) return; e.hidden=!nm; e.innerHTML=nm?`<span>王座に刻む名前<b>${esc(nm)}</b></span><button type="button" class="btn small">消す</button>`:'';
  if(nm) e.querySelector('button').onclick=()=>{ try{ localStorage.removeItem('hk-name'); }catch(_){} mrDraw(); }; }   // 消すと、次の挑戦からは名前なし
const mrState=()=>{ if(OLDP) return {}; const o=mrGet(), L=mnList(), sc={}, P=L.map(e=>e[1][4]).filter(n=>n>0); for(const e of L){ const k=mcOf(e[0],e[1]); sc[k]=(sc[k]||0)+1; } return {m:L.length,sc,sh:MC.filter(m=>sc[m[0]]).length,hi:Math.max(0,...P),lo:Math.min(1e9,...P),dy:mrDays(o),r:o}; };
async function achState(){ const c=await dexCat(), d=dexGet(), a=achGet(); const seen=c.filter(x=>d[x[0]]);
  let th=0, ts=0; try{ const o=tdAll(); const days=Object.keys(o).filter(k=>o[k]&&o[k].hit).sort(); th=days.length; let run=0, prev=null; for(const k of days){ const t=Date.parse(k); run=prev!==null&&t-prev===864e5?run+1:1; prev=t; ts=Math.max(ts,run); } }catch(_){}
  const pc=(prefGet().c)||{}; return {...mrState(),b:rec.battles,u:rec.upsets,best:rec.best,dex:seen.length,rare:seen.filter(x=>x[2]===2).length,kinds:new Set(seen.map(x=>x[1]).filter(k=>['STRIKE','SUMMON','MULTI','GUARD','HEAL','BIND','SLOW','HASTE'].includes(k))).size,fl:a.fl,th,ts,pt:Object.values(pc).reduce((x,y)=>x+(+y||0),0),pn:Object.keys(pc).filter(k=>pc[k]>0).length}; }
async function achCheck(loud){ if(loud&&document.querySelector('.fell')){ setTimeout(()=>achCheck(true),500); return; } const st=await achState(), a=achGet(), now=jstDay(), nw=[];
  for(const [id,nm,,t] of ACHS) if(!a.got[id]&&t(st)){ a.got[id]=now; nw.push(nm); }
  if(nw.length){ achPut(a); if(loud) achToast(nw); } achBind(); }
function achToast(L){ const t=document.createElement('div'); t.className='achtoast'; t.innerHTML='<small>称号ゲット！</small>'+L.map(n=>'<b>「'+esc(n)+'」</b>').join(''); document.body.append(t); setTimeout(()=>t.remove(),3800); }
const achL=()=>ACHS;
function achBind(){ const b=$('#achbtn'); if(!b) return; b.onclick=achOpen; const a=achGet(), p=$('#achp'); if(p) p.textContent=achL(a).filter(x=>a.got[x[0]]).length+'／'+achL(a).length, colP(p); }
function achOpen(){ const a=achGet(); let dl=$('#achdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='achdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','称号'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const LS=achL(a), got=LS.filter(x=>a.got[x[0]]).length;
  dl.innerHTML=`<div class="dexh"><h2>称号</h2><button type="button" class="btn small" id="achclose">閉じる</button></div><div class="dexsum"><b>${got}</b>／${LS.length}</div><div class="dexbar"><i style="width:${(got/LS.length*100).toFixed(1)}%"></i></div>
    <ul class="achl">${LS.map(([id,nm,cd,,gp])=>`${gp?`<li class="ah">${gp}</li>`:''}<li class="${a.got[id]?'got':''}"><b>${esc(nm)}</b><small>${esc(cd)}${a.got[id]?'（'+esc(a.got[id].slice(5).replace('-','/'))+'）':''}</small></li>`).join('')}</ul>`;
  $('#achclose').onclick=()=>dl.close(); if(!dl.open) dl.showModal(); dl.scrollTop=0; }
setTimeout(()=>achCheck(false),1500);
const DEX_KEY='hk-mvdex';
function dexGet(){ try{ const d=JSON.parse(localStorage.getItem(DEX_KEY)||'{}'); return d&&typeof d==='object'?d:{}; }catch(_){ return {}; } }
function dexSee(nm){ if(!nm) return false; const d=dexGet(); const nw=!d[nm]; d[nm]=(d[nm]||0)+1; try{ localStorage.setItem(DEX_KEY,JSON.stringify(d)); }catch(_){} if(nw) setTimeout(dexBind,0); return nw; }
let DEXCAT=null; const dexCat=()=>DEXCAT||(DEXCAT=fetch(HKD+'data/movedex.json?v=4').then(r=>r.ok?r.json():[]).catch(()=>[]));
function dexBind(){ const b=$('#dexbtn'); if(!b) return; b.onclick=dexOpen; dexCat().then(c=>{ const d=dexGet(), n=c.filter(x=>d[x[0]]).length, p=$('#dexp'); if(p) (p.textContent=n+'／'+c.length,colP(p)); }); }
function dexOpen(){ dexCat().then(c=>{ const d=dexGet(); let dl=$('#dexdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='dexdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','技図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
    const K=[['STRIKE','打撃'],['SUMMON','召喚'],['MULTI','連撃'],['GUARD','守り'],['HEAL','回復'],['BIND','縛る'],['SLOW','鈍らせる'],['HASTE','速さ'],['*','そのほか']], T=['ふつう','めずらしい','激レア'];
    const kOf=x=>K.some(y=>y[0]===x[1])?x[1]:'*';
    let F={k:'',s:'got'}; try{ F={...F,...JSON.parse(localStorage.getItem('hk-dexf')||'{}')}; }catch(_){}   /* 絞り込み（この端末で覚える）。最初は「見た技」だけ */
    const got=c.filter(x=>d[x[0]]).length, rare=c.filter(x=>x[2]===2&&d[x[0]]).length, rareAll=c.filter(x=>x[2]===2).length;
    const chip=(grp,v,lab,n)=>`<button type="button" class="btn small dexf${F[grp]===v?' on':''}" data-g="${grp}" data-v="${v}" aria-pressed="${F[grp]===v}">${lab}${n!==undefined?`<small>${n}</small>`:''}</button>`;
    const pass=x=>(!F.k||kOf(x)===F.k)&&(F.s==='all'||(F.s==='got'&&d[x[0]])||(F.s==='not'&&!d[x[0]])||(F.s==='rare'&&x[2]===2));
    const L=c.filter(pass).sort((a,b)=>(d[b[0]]?1:0)-(d[a[0]]?1:0));
    const item=x=>d[x[0]]?`<li class="t${x[2]} got" title="${T[x[2]]}"><b>${esc(x[0])}</b><small>${d[x[0]]}回・${T[x[2]]}</small></li>`:`<li class="t${x[2]}" title="${T[x[2]]}"><b>？？？</b><small>${(K.find(y=>y[0]===kOf(x))||[])[1]||''}・${T[x[2]]}</small></li>`;
    const byTier=M=>[0,1,2].map(t=>{ const Q=M.filter(x=>x[2]===t); return Q.length?`<h4 class="dext t${t}">${T[t]}<small>${Q.length}</small></h4><ul>${Q.map(item).join('')}</ul>`:''; }).join('');
    const body=!L.length?`<p class="fsub">${F.s==='got'?'まだ見た技がありません。試合を観戦すると、ここに載っていきます':'該当する技はありません'}</p>`
      :F.k?byTier(L):K.map(([k,lab])=>{ const M=L.filter(x=>kOf(x)===k); return M.length?`<h3>${lab}<small>${M.length}</small></h3>${byTier(M)}`:''; }).join('');
    dl.innerHTML=`<div class="dexh"><h2>技図鑑</h2><button type="button" class="btn small" id="dexclose">閉じる</button></div>
      <div class="dexsum"><b>${got}</b>／${c.length}種類<span>激レア ${rare}／${rareAll}</span></div><div class="dexbar"><i style="width:${(got/Math.max(1,c.length)*100).toFixed(1)}%"></i></div>
      <div class="dexfl">${chip('s','got','見た技',got)}${chip('s','not','まだ',c.length-got)}${chip('s','rare','激レア',rareAll)}${chip('s','all','すべて',c.length)}</div>
      <div class="dexfl dexk">${chip('k','','全系統')}${K.map(([k,lab])=>{ const A=c.filter(x=>kOf(x)===k); return chip('k',k,lab,A.filter(x=>d[x[0]]).length+'／'+A.length); }).join('')}</div>
      <div class="dexlist">${body}</div>`;
    dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>{ F[b.dataset.g]=b.dataset.v; try{ localStorage.setItem('hk-dexf',JSON.stringify(F)); }catch(_){} dexOpen(); });
    $('#dexclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); dl.scrollTop=0; } }); }

/* ---------- 特集（𝕏で1日1試合ずつ投稿する企画の一覧。data/sp.json） ---------- */
let SPP=null;
const spLoad=()=>SPP||(SPP=fetch(HKD+'data/sp.json?v='+(VER||Date.now())).then(r=>r.ok?r.json():{list:[]}).catch(()=>({list:[]})));
const spNm=(m,s)=>esc(m['n'+s]||m[s].replace(/ \([^)]*\)$/,''));
const spMD=d=>d.replace(/-0?/g,'/');
function spRec(x,ta,tb){ const m=x&&(x.m||[]).find(y=>(y.a===ta&&y.b===tb)||(y.a===tb&&y.b===ta)); if(!m||!('w' in m)||m.d>jstDay()) return null;
  const draw=m.w===null||/引き分け|相打ち/.test(m.lab||''); return {w:draw?null:(m.w==='a'?m.a:m.b), nm:draw?'':spNm(m,m.w), d:m.d}; }
const spA=(t,h)=>'<a href="https://ja.wikipedia.org/wiki/'+encodeURIComponent(t.replace(/ /g,'_'))+'" target="_blank" rel="noopener">'+h+'</a>';
const spWhen=(x,t)=>({pre:'開催前',live:'開催中',done:'終了'})[spState(x,t)];
const spState=(x,t)=>t<x.start?'pre':t>x.end&&(x.kind!=='ko'||x.m.some(m=>m.r==='決勝'))?'done':'live';
async function spInit(){ const o=await spLoad(), t=jstDay(), L=o.list||[], b=$('#spbar'); if(!b) return;
  const live=L.filter(x=>spState(x,t)==='live'), pre=L.filter(x=>spState(x,t)==='pre').sort((p,q)=>p.start<q.start?-1:1), done=L.filter(x=>spState(x,t)==='done').sort((p,q)=>p.end<q.end?1:-1);
  const top=live[0]||pre[0]||done[0];
  if(top){ const S=live.length?live:[top];   /* 開催中が2つ以上なら、名前ごとに別のリンク（1つのリンクに行き先を2つ入れない） */
    b.innerHTML='特集：'+S.map(x=>'<a href="?sp='+encodeURIComponent(x.id)+'" data-id="'+esc(x.id)+'">'+esc(x.title)+'</a>').join('・')+'<small>'+spWhen(top,t)+(live.length?'':'　'+spMD(top.start)+'〜'+spMD(top.end))+'</small>';
    b.hidden=false; b.querySelectorAll('a').forEach(a=>a.onclick=e=>{ e.preventDefault(); spOpen(a.dataset.id); }); }
  const q=new URLSearchParams(location.search).get('sp'); if(q&&L.some(x=>x.id===q)) spOpen(q); }
async function spOpen(id){ const o=await spLoad(), t=jstDay(), L=o.list||[], x=L.find(y=>y.id===id)||L[0]; if(!x) return;
  let dl=$('#spdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='spdlg'; dl.className='dexdlg spdlg'; dl.setAttribute('aria-label','特集'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const M=x.m.filter(m=>m.d<=t), next=x.m.find(m=>m.d>t), kh=x.kind==='kh';
  const res=m=>(m.w?(m.w==='a'?spNm(m,'a'):spNm(m,'b'))+'の勝ち':'引き分け')+'（'+esc(m.lab)+'）';
  const row=m=>{ const hide=m.d===t&&!m.bye, side=s=>kh&&!m.ex?(s==='a'?'r':'w'):'';
    const nm=s=>'<span class="'+side(s)+(!hide&&m.w===s?' win':'')+'">'+(kh&&!m.ex?(s==='a'?'<span class="kb r">紅</span>':'<span class="kb w">白</span>'):'')+spNm(m,s)+'</span>';
    return '<li><small>'+spMD(m.d)+(kh?'　'+esc(m.r):'')+(hide?'　きょうの試合':'')+'</small><div class="spvs">'+nm('a')+' vs '+nm('b')+'</div>'
      +'<div class="spres"'+(hide?' hidden':'')+'>'+res(m)+'</div><div class="reads"><span>記事を読む</span>'+spA(m.a,spNm(m,'a')+' ↗')+spA(m.b,spNm(m,'b')+' ↗')+'</div>'+(m.bye?'':'<div class="trow"><a class="btn small spgo" href="?a='+encodeURIComponent(m.a)+'&b='+encodeURIComponent(m.b)+'">観戦</a>'+(hide?'<button type="button" class="btn small spshow">結果を見る</button>':'')+'</div>')+'</li>'; };
  let head='';
  if(kh&&M.length){ const P=x.m.filter(m=>!m.ex&&(m.d<t||(spState(x,t)==='done'))); const r=P.filter(m=>m.w==='a').length, w=P.filter(m=>m.w==='b').length, dr=P.filter(m=>!m.w).length;
    head='<div class="spsc"><span class="r"><span class="kb r">紅組</span> <b>'+r+'</b></span><span>−</span><span class="w"><b>'+w+'</b> <span class="kb w">白組</span></span></div><p class="fsub" style="text-align:center">'+(spState(x,t)==='done'?(r===w?'引き分け':(r>w?'紅組':'白組')+'の優勝')+(dr?'（引き分け'+dr+'）':''):'きのうまでの成績')+'</p>'; }
  else { const f=x.m.find(m=>m.r==='決勝'); if(f&&f.d<t&&f.w){ const ch=spNm(f,f.w), op=spNm(f,f.w==='a'?'b':'a'); head='<div class="spbox">🏆 優勝：<b>'+ch+'</b><br>決勝　'+op+'に'+esc(f.lab)+'</div>'; } }
  if(x.cmp&&t>=(x.cmpFrom||'2026-12-01')){ const c=x.cmp; head+='<div class="spbox">📢 '+esc(c.head)+'：<b>'+esc(c.main)+'</b><ul>'+c.rows.map(r=>'<li><span>'+esc(r[0])+'</span><span>'+esc(r[1])+'</span></li>').join('')+'</ul>'+(c.foot?'<p class="fsub">'+esc(c.foot)+'</p>':'')+'</div>'; }
  const groups=[]; for(const m of M){ const k=kh?'':m.r; let g=groups.find(y=>y[0]===k); if(!g) groups.push(g=[k,[]]); g[1].push(m); }
  const list=M.length?groups.reverse().map(([k,A])=>(k?'<h3>'+esc(k)+'</h3>':'')+'<ol class="spm">'+A.slice().reverse().map(row).join('')+'</ol>').join(''):'';
  dl.innerHTML='<div class="dexh"><h2>特集</h2><button type="button" class="btn small" id="spclose">閉じる</button></div>'
    +(L.length>1?'<div class="dexfl">'+L.map(y=>'<button type="button" class="btn small dexf'+(y===x?' on':'')+'" data-id="'+esc(y.id)+'" aria-pressed="'+(y===x)+'">'+esc(y.title)+'<small>'+spWhen(y,t)+'</small></button>').join('')+'</div>':'')
    +'<h3 class="sph">'+esc(x.title)+'</h3><p class="spst"><b>'+spWhen(x,t)+'</b>'+spMD(x.start)+'〜'+spMD(x.end)+'</p><p class="fsub">'+esc(x.sub)+'</p>'+head+spTree(x,M,t)+'<div class="dexlist">'+list+'</div>'
    +(next?'<p class="spnext">次の試合：'+spMD(next.d)+'（'+esc(x.tag)+' で毎日1試合）</p>':'');
  dl.querySelectorAll('.dexf').forEach(b=>b.onclick=()=>spOpen(b.dataset.id));
  dl.querySelectorAll('.spgo').forEach(b=>b.onclick=async e=>{ e.preventDefault(); const q=new URLSearchParams(b.getAttribute('href').slice(1));
    const a=await loadTitle(q.get('a')).catch(()=>-1), c=await loadTitle(q.get('b')).catch(()=>-1);
    if(a<0||c<0||BLOCK.has(a)||BLOCK.has(c)){ location.href=b.href; return; }
    dl.close(); sel[0]=a; sel[1]=c; renderPick(0); renderPick(1); updateFight(); ORIG={k:'sp',id:x.id,rec:spRec(x,F[a][1],F[c][1])}; startBattle([a,c]); });
  dl.querySelectorAll('.spshow').forEach(b=>b.onclick=()=>{ const li=b.closest('li'); li.querySelector('.spres').hidden=false; const m=M.find(y=>y.d===t);   /* 1つの特集で、1日の試合は1つ */ li.querySelectorAll('.spvs>span').forEach((s,k)=>{ if(m&&m.w===(k?'b':'a')) s.classList.add('win'); }); b.remove(); });
  $('#spclose').onclick=()=>dl.close(); if(!dl.open){ dl.showModal(); } dl.scrollTop=0; }
setTimeout(spInit,0);

/* 勝ち抜き戦の図。M：載せる試合、t：今日（今日の試合は勝ち負けを伏せる） */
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

/* ---------- 保留・通報・確認（判定できない記事の扱い） ---------- */
const HOLD={};            // 事件の疑いがあり、確認するまで対戦させない記事 {index: 理由}
const QIX={};
const FIXK={'標高':'e','高さ':'h','重さ':'m','面積':'a','人口':'p','長さ':'l','深さ':'d','速さ':'s'};
let FIX=null, FIXP=null, UNH=null;
function fixLoad(){ if(FIX) return Promise.resolve(); return FIXP||(FIXP=Promise.all([fetch(HKD+'data/fix.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({})),fetch(HKD+'data/unhold.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({}))]).then(([o,u])=>{ UNH=u||{}; FIX=o||{}; })); }
const unheld=(t,why)=>!!UNH&&(!!(UNH['記事']||{})[t]||!!(UNH['理由']||{})[String(why).replace(/（[^（）]*年[^（）]*）$/,'')]);   // 確かめて対戦に戻した記事
const FXNB=256, FXA={}, FXAP={};
function fixAuto(t){ const k=fnv(t)%FXNB; return FXAP[k]||(FXAP[k]=fetch(HKD+'data/fixa/'+k+'.json').then(r=>r.ok?r.json():{}).catch(()=>({})).then(o=>{ Object.assign(FXA,o); })); }
function register(rec){ const t=rec.f[1]; { const fc=FIX&&FIX[t]&&FIX[t]['記事の作成']; if(typeof fc==='string'&&/^\d{4}-\d{2}$/.test(fc)&&rec.gen) rec={...rec,gen:{...rec.gen,ct:fc}}; } if(rec.hold&&unheld(t,rec.hold)){ rec={...rec}; delete rec.hold; }
  { const fx=(FIX&&FIX[t])||FXA[t]?{...(FXA[t]||{}),...((FIX&&FIX[t])||{})}:null; if(fx){ rec.qt={...(rec.qt||{})}; const PN={e:'標高落とし',h:'急降下',m:'のしかかり',a:'領土拡大',p:'人海戦術',l:'全長包囲',d:'深淵送り'};
    for(const [p,d] of Object.entries(MAP)) if(Array.isArray(fx[d[2]])&&fx[d[2]].length) rec.ext=(rec.ext||[]).map(e=>e[0]===p?[e[0],e[1],fx[d[2]]]:e);
    if(Array.isArray(fx['主要作品'])&&fx['主要作品'].length){ rec.ext=(rec.ext||[]).map(e=>e[0]==='P800'?[e[0],e[1],fx['主要作品']]:e); }
    if('職業' in fx&&rec.gen){ rec.gen={...rec.gen}; if(typeof fx['職業']==='string'&&fx['職業']) rec.gen.job=fx['職業']; else delete rec.gen.job; }
    for(const [k,v] of Object.entries(fx)){ const q=FIXK[k]; if(!q) continue; if(typeof v==='number'&&v>0) rec.qt[q]=v; else if(v===null||typeof v==='number'){ delete rec.qt[q]; rec.f=rec.f.slice(); rec.f[7]=(rec.f[7]||[]).filter(m=>m[1]!==PN[q]); } } } } /* 振り分けは正式な記事名で（表示名は同名の別記事と重なることがある） */ if(TIX[t]!==undefined) return TIX[t]; const i=F.length;
  F.push(rec.f); TIX[t]=i; QIX[rec.f[2]]=i; EXT[i]=(rec.ext||[]).map(e=>e[0]!=='_m'&&Array.isArray(e[2])&&e[2].length>2?[e[0],e[1],e[2].slice(0,2),e[2].slice(2)]:e); if(rec.qt) QT[i]=rec.qt; if(rec.wp) WP[i]=rec.wp; if(rec.sn) SN[i]=rec.sn; if(rec.gen){ const g={...rec.gen}; if(Array.isArray(g.r)&&g.r.length>3){ g.ra=g.r.slice(3); g.r=g.r.slice(0,3); } GEN[i]=g; }   /* 一覧の事実・別名は先頭2件を本文に使い、残り（e[3]・ra）は脚注で見せる */ if(rec.hold) HOLD[i]=rec.hold;
  for(const [q,txt] of Object.entries(rec.rv||{})){ const j=QIX[q]; if(j!==undefined&&j!==i) RV[Math.min(i,j)+','+Math.max(i,j)]=txt; }
  CL[i]=rec.p?['Q5','ヒト']:(rec.gen&&rec.gen.c?[rec.gen.c,rec.gen.c]:undefined); prepMeta(i); SB[i]=rec.sb||0; SK[i]=rec.sk||null; SQ[i]=rec.sq||null; OM[i]=rec.om||0; POOL[i]=mvName(makePool(i)).map(m=>{ const t=(rec.sr||{})[m[1]]; if(t===undefined) return m; const c=[...m]; c[4]=t; return c; }); if(rec.hold||EXCL.has(t)) BLOCK.add(i); return i; }
const BLOCK=new Set();
function setCount(){ try{ document.getElementById('eyebrow').textContent='ひゃっかけんてん ／ '+N.toLocaleString('ja-JP')+'記事収録'; }catch(_){} }

/* ---------- 選手選び ---------- */
let sel=[null,null]; let streak={idx:null,n:0};
// ランダム：半分は人気記事から、半分は全記事から（振り分けファイルを1つ引いて、その中から選ぶ）
let NORAND=new Set();   // ランダムに出さない記事（tools/norand.py で作る）
async function rnd(ex,pop){ for(let k=0;k<12;k++){ let t;
    if((pop||Math.random()<0.5)&&POPULAR.length) t=POPULAR[Math.floor(Math.random()*POPULAR.length)];
    else { const b=await bucket(Math.floor(Math.random()*NB)); const ks=Object.keys(b); if(!ks.length) continue; t=ks[Math.floor(Math.random()*ks.length)]; }
    if(NORAND.has(t)) continue;
    const i=await loadTitle(t); if(i>=0&&!ex.includes(i)&&!BLOCK.has(i)&&!isChamp(i)&&!NORAND.has(F[i][1])) return i; }
  return ex.includes(0)?1:0; }
// 情報ボックス風：「所在地：静岡県」を、項目名と中身の2列に分ける
const ibx=t=>{ t=String(t); { const m=t.indexOf('：')<0&&t.match(/^(高さ|標高|体重|質量|面積|人口|全長|最大水深)(?=[約0-9０-９])/); if(m) t=m[1]+'：'+t.slice(m[1].length); else if(/^時速[約0-9]/.test(t)) t='速さ：'+t; } const k=t.indexOf('：'); return k>0&&k<16?'<span class="ik">'+esc(t.slice(0,k))+'</span><span>'+esc(t.slice(k+1))+'</span>':'<span class="ik">'+esc(t)+'</span>'; };
function fighterCard(i){ const f=F[i];
  return `<div class="fname"><strong>${esc(f[0])}</strong><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(f[1])}" target="_blank" rel="noopener">記事 ↗</a></div>
  ${pwTx(i)}<div class="fams" data-fi="${i}"></div>
  <details class="mvs"><summary>技の候補 ${POOL[i].length}個<span class="mvp">（${esc(POOL[i].slice(0,3).map(m=>m[8]||m[1]).join('・'))}${POOL[i].length>3?' など':''}）</span></summary>
  <ul class="moves">${POOL[i].map(m=>`<li><span class="mn">${esc(m[8]||m[1])}</span><span class="mf">${esc(m[3])}</span></li>`).join('')}</ul></details>`; }
const WIDE=()=>{ try{ return matchMedia('(min-width: 720px)').matches; }catch(_){ return false; } };
const PPK=[null,null]; let PPR=null;   // 県から選んだ記事（県と記事）。ほかの方法で選び直したら、県の選択は外れる
const ppOf=side=>{ const x=PPK[side]; return x&&x.i===sel[side]?x.p:''; };
const ppOpt=side=>{ const p=ppOf(side), R=PPR&&PPR[p]; if(!R) return ''; const nm=t=>esc(t.replace(/ \(.*\)$/,'')); return `<select data-pt="${side}" aria-label="${p}の記事"><option value="">記事を選ぶ</option>${PCATS.filter(c=>(R[c]||[]).length).map(c=>`<optgroup label="${c}">${R[c].map(t=>`<option value="${esc(t)}">${nm(t)}</option>`).join('')}</optgroup>`).join('')}</select>`; };
// 県 p の記事を1つ入れる。t がなければ、種類を等しい割合で選び、その中から選ぶ
async function ppPut(side,p,t){ const say=x=>{ const m=(side===0?$('#pickA'):$('#pickB')).querySelector('.pmsg'); if(m) m.textContent=x; }; PPR=await prefLoad(); const R=PPR[p]; if(!R){ PPR=null; renderPick(side); say('読み込めませんでした。もう一度選んでください'); return false; }
  const C=PCATS.filter(c=>(R[c]||[]).length); let bad=''; for(let k=0;k<(t?1:12);k++){ const L=R[C[Math.floor(Math.random()*C.length)]], x=t||L[Math.floor(Math.random()*L.length)]; let i=-1; try{ i=await loadTitle(x); }catch(_){}
    if(i<0||BLOCK.has(i)){ bad='この記事は、いまは選べません'; continue; } if(isChamp(i)){ bad='いまの王者なので、自由対戦には出せません'; continue; } if(i===sel[1-side]){ bad='相手と同じ記事です'; continue; }
    PPK[side]={p,t:x,i}; sel[side]=i; streak={idx:null,n:0}; renderPick(side); updateFight(); return true; }
  renderPick(side); say(bad||'読み込めませんでした。もう一度選んでください'); return false; }
const ppRnd=async(side,ex)=>{ const p=ppOf(side); if(p&&await ppPut(side,p)) return; sel[side]=await rnd(ex); };
function renderPick(side){ const el=side===0?$('#pickA'):$('#pickB'); const i=sel[side];
  el.innerHTML=`<div class="row"><span class="sgw"><input id="in${side}" placeholder="記事名の一部を入力（例：富士）" value="${i===null?'':esc(F[i][0])}" aria-label="${side===0?'青コーナー':'赤コーナー'}の記事" autocomplete="off"><ul class="sg" role="listbox" hidden></ul></span><button type="button" class="btn small" data-rnd="${side}">ランダム</button></div>
  <div class="ppk"><select data-pp="${side}" aria-label="${side===0?'青コーナー':'赤コーナー'}の都道府県"><option value="">都道府県から選ぶ</option>${PREFS.map(p=>`<option${ppOf(side)===p?' selected':''}>${p}</option>`).join('')}</select>${ppOpt(side)}</div>
  <div class="pmsg" aria-live="polite"></div>
  ${i===null?'<div class="empty">'+N.toLocaleString('ja-JP')+'記事から選べます。日本語版Wikipediaの記事名を入れてください。</div>':fighterCard(i)}`;
  famFill(el); const inp=el.querySelector('input'), dl=el.querySelector('.sg'); inp.addEventListener('focus',()=>{ liftInput(inp); setTimeout(()=>{ if(inp.value.trim()||document.activeElement!==inp) return; const L=wdList().slice(0,8).map(x=>x[0]).filter(t=>t!==champTitle()&&!(sel[1-side]!==null&&F[sel[1-side]][1]===t)); if(L.length){ OPT=new Set(L); showSugg(inp,dl,L); } },0); });
  { let keep=''; inp.addEventListener('focus',()=>{ if(sel[side]!==null&&inp.value.trim()===F[sel[side]][0]){ keep=inp.value; inp.value=''; updateFight(); } });
    inp.addEventListener('blur',()=>{ if(keep&&!inp.value.trim()&&sel[side]!==null){ inp.value=keep; updateFight(); } keep=''; }); } let tm=null, seq=0, OPT=new Set();
  inp.addEventListener('input',()=>{ updateFight(); clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++seq;
    try{ const list=await suggest(v,t=>t===champTitle()); if(my!==seq) return; OPT=new Set(list);
      showSugg(inp,dl,list);
      const note=el.querySelector('.pmsg'); if(note){ if(!list.length) note.textContent='「'+v+'」に合う収録記事が見つかりません'; else if(/見つかりません$/.test(note.textContent)) note.textContent=''; } }catch(_){} },250); });
  inp.addEventListener('change',async e=>{ const v=e.target.value.trim(); if(!v) return; const note=el.querySelector('.pmsg');
    if(!OPT.has(v)){ if(note) note.textContent='入力すると出てくる候補の中から選んでください（収録している記事だけが候補に出ます）'; return; }
    if(note) note.textContent='「'+v+'」を探しています…';
    let k=-1; try{ k=await loadTitle(v); }catch(_){ if(note) note.textContent='読み込めませんでした。通信状態を確かめて、もう一度入れてください。'; return; }
    if(k<0){ e.target.value=''; e.target.placeholder='「'+v+'」は収録していません'; if(note) note.textContent='「'+v+'」は収録していません。記事名が正確か確かめてください。一覧・曖昧さ回避のページや、事件・事故・災害など扱わない題材は入っていません。'; return; }
    if(BLOCK.has(k)){ e.target.value=''; e.target.placeholder='「'+v+'」は確認中のため選べません'; if(note) note.textContent='「'+v+'」は内容を確認中のため、いまは選べません。'; return; }
    if(isChamp(k)){ e.target.value=''; e.target.placeholder='「'+v+'」はいまの王者です'; if(note) note.textContent='「'+v+'」はいまの王者なので、自由対戦には出せません。戦わせたいときは、上の王座戦から挑んでください。'; return; }
    sel[side]=k; streak={idx:null,n:0}; renderPick(side); updateFight(); });
  { const a=el.querySelector('[data-pp]'), b=el.querySelector('[data-pt]'); a.onchange=()=>{ if(a.value) ppPut(side,a.value); else { PPK[side]=null; renderPick(side); updateFight(); } }; if(b) b.onchange=()=>{ if(b.value) ppPut(side,ppOf(side),b.value); }; }
  el.querySelector('[data-rnd]').onclick=async()=>{ await ppRnd(side,[sel[1-side]]); streak={idx:null,n:0}; renderPick(side); updateFight(); };
}
const pickOK=s=>{ const i=sel[s]; if(i===null) return false; const e=$('#in'+s); if(!e) return true; const v=e.value.trim(); return v===F[i][0]||v===F[i][1]; };   // 入力欄を書き換え中（選び直す途中）は未確定
function updateFight(){ if(sel[0]!==null&&sel[1]!==null&&F[sel[0]]&&F[sel[1]]&&F[sel[0]][0]===F[sel[1]][0]){ disamb(sel[0],sel[1]); renderPick(0); renderPick(1); }
  $('#fight').disabled=!(sel[0]!==null&&sel[1]!==null&&sel[0]!==sel[1]&&pickOK(0)&&pickOK(1));
  const n=k=>sel[k]===null?'？':esc(F[sel[k]][0]); $('#mu').innerHTML=`<span class="a">${n(0)}</span><span class="vs">VS</span><span class="b">${n(1)}</span>`; }
$('#omakase').onclick=async()=>{ await ppRnd(0,[]); await ppRnd(1,[sel[0]]); streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); };
$('#fight').onclick=()=>startBattle();
/* ---------- 都道府県を応援（試作） ---------- */
const PREFS='北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県'.split(' ');
const PCATS=['人物','名所','自然','名物・文化'];
let PREFR=null; function prefLoad(){ if(PREFR) return PREFR; const p=fetch(HKD+'data/pref/roster.json?v='+VER,VER?{}:{cache:'no-cache'}).then(r=>r.ok?r.json():{}).catch(()=>{ PREFR=null; return {}; }); if(VER) PREFR=p; return p; }   /* 版（VER）が分かる前は、保存分を確かめてから読む（使い回さない） */
const prefGet=()=>{ try{ return JSON.parse(localStorage.getItem('hk_pref'))||{}; }catch(_){ return {}; } };
const prefSet=o=>{ try{ localStorage.setItem('hk_pref',JSON.stringify(o)); }catch(_){} };
function prefDraw(){ const box=$('#pref'); if(!box) return; const o=prefGet(), n=o.p&&o.c?o.c[o.p]||0:0;
  box.innerHTML=`<div class="sechead"><h2>都道府県を応援</h2><span>ゆかりの県の記事で戦う</span></div><div id="pdby"></div><div class="pbd"><div class="pbh">いつもの応援試合</div></div>
    <select id="psel" aria-label="応援する都道府県"><option value="">都道府県を選ぶ</option>${PREFS.map(p=>`<option${o.p===p?' selected':''}>${p}</option>`).join('')}</select>
    <div class="trow"><button type="button" class="btn" id="pgo"${o.p?'':' disabled'}>応援試合</button></div>
    ${o.p?`<div class="fsub">${esc(o.p)}の応援：${n}試合</div>`:''}<div id="preps"></div><div id="pboard"></div>`;
  prefBoardLater(); derbyDraw();
  $('#psel').onchange=e=>{ const x=prefGet(); x.p=e.target.value||undefined; prefSet(x); prefDraw(); };
  $('#pgo').onclick=prefGo; }
let DBY=null, DBYJ=null, DSIDE=null, DCAT=null;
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
  else if(!DSIDE) body=`<div class="tdq">どっちにつく？ 代表を選んで出陣しよう<span class="nw">（1日1回）</span></div><div class="tdbtn"><button type="button" class="btn pa" data-side="${esc(j.a)}">${esc(j.a)}</button><button type="button" class="btn pb" data-side="${esc(j.b)}">${esc(j.b)}</button></div>`;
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
function derbyTail(O,won){ let t=won===null?`${O.p}は引き分け。`:won?`${O.p}の勝ち！`:`${O.p}、惜しくも敗れた。`; const j=DBYJ;   /* ダービーの合計に、この試合を足して出す（読んだのは試合の前なので） */
  if(j&&j.day===O.derby&&[j.a,j.b].includes(O.p)){ let wa=j.wa, wb=j.wb; if(O.fresh&&won!==null){ if((won===true)===(O.p===j.a)) wa++; else wb++; }   /* fresh：この試合で数えた（読み込み直しの再生では足さない） */ t+=`ダービーは ${j.a} ${wa}－${wb} ${j.b}`; } return t; }
function derbyDone(c){ try{ const O=c.orig, w=c.an.r.w, r=w===null?'d':w===c.ai?'w':'l'; if(derbyGet().day===O.derby) return; O.fresh=API&&!NOSTAT;
  try{ localStorage.setItem('hk_derby',JSON.stringify({day:O.derby,side:O.p,r,me:F[c.ai][0],op:F[c.bi][0]})); }catch(_){}
  if(API&&!NOSTAT) fetch(API+'/api/derby',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({day:O.derby,side:O.p,r}),keepalive:true}).catch(()=>{}); }catch(_){} }
function prefEv(k,p){ try{ if(!API||NOSTAT||!PREFS.includes(p)) return; fetch(API+'/api/pref/ev',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({k,p}),keepalive:true}).catch(()=>{}); }catch(_){} }
let PBD=null, PBIO=null, PBDJ=null;
function prefFetch(){ if(!API) return null; if(!PBD||Date.now()-PBD.t>60000){ PBD={t:Date.now(),p:fetch(API+'/api/pref').then(r=>r.ok?r.json():null).catch(()=>null)}; PBD.p.then(j=>{ if(j) PBDJ=j; }); } return PBD.p; }
// 共有の文の最後：県の勝ち負けと、その月の成績・順位（3県以上が試合をしていれば）
function prefTail(O,won){ const p=O.p; let t=won===null?`${p}は引き分け。`:won?`${p}の勝ち！`:`${p}、惜しくも敗れた。`;
  try{ const j=PBDJ; if(j&&Array.isArray(j.rows)){ const rows=j.rows.map(x=>({...x})); let me=rows.find(x=>x.p===p); if(!me){ me={p,w:0,l:0,c:0}; rows.push(me); } if(won===true) me.w++; else if(won===false) me.l++;
    const S=rows.map(x=>({...x,s:x.w-x.l})).sort((a,b)=>b.s-a.s||b.w-a.w||(a.p<b.p?-1:a.p>b.p?1:0)), rk=S.findIndex(x=>x.p===p)+1, mon=+String(j.m||'').slice(5,7);
    if(me.w+me.l) t+=`${mon?mon+'月':'今月'}は${me.w}勝${me.l}敗`+(S.length>=3?`（${rk}位）`:'')+'。'; } }catch(_){}
  return t; }   // 今月の県対抗（読み込みは1回。1分ごとに読み直す）
function prefBoardLater(){ const el=$('#pboard'); if(!el) return; if(PBD){ setTimeout(prefBoard,0); return; }   // 一度読んだら、描き直しのたびにすぐ出す
  if(!('IntersectionObserver' in window)){ setTimeout(prefBoard,0); return; }
  if(PBIO) PBIO.disconnect(); PBIO=new IntersectionObserver(es=>{ if(es.some(e=>e.isIntersecting)){ PBIO.disconnect(); PBIO=null; prefBoard(); } },{rootMargin:'200px'}); PBIO.observe(el); }
function prefReps(){ const el=$('#preps'), me=prefGet().p; if(!el||!me) return;   // 選んだ県の代表（種類ごとに上位3つ）
  prefLoad().then(R=>{ const r=R[me]||{}, el=$('#preps'); if(!el||prefGet().p!==me) return; const nm=t=>t.replace(/\s*\(.*\)$/,'');
    el.innerHTML=`<div class="pbd"><div class="pbh">${esc(me)}の代表</div><dl class="preps">${PCATS.filter(k=>(r[k]||[]).length).map(k=>`<dt>${k}</dt><dd>${r[k].slice(0,3).map(t=>esc(nm(t))).join('、')}</dd>`).join('')}</dl></div>`; }); }
function prefBoard(){ prefReps(); derbyDraw(); const el=$('#pboard'); if(!el||!API) return;
  prefFetch();
  PBD.p.then(j=>{ const el=$('#pboard'); if(!el||!j||!Array.isArray(j.rows)) return; const me=prefGet().p;
    const S=j.rows.map(x=>({...x,s:x.w-x.l})).sort((a,b)=>b.s-a.s||b.w-a.w||(a.p<b.p?-1:a.p>b.p?1:0)), rk=S.findIndex(x=>x.p===me);
    const T=S.slice(0,10); if(rk>=10){ if(rk>10) T.push(null); T.push(S[rk]); }   /* 間が空くときは「…」 */
    const mon=+String(j.m||'').slice(5,7);
    if(j.rows.reduce((n,x)=>n+(x.w||0)+(x.l||0),0)<100){ el.innerHTML=''; return; }   /* 試合が少ないうちは順位表を出さない */
    el.innerHTML=`<div class="pbd"><div class="pbh">${mon?mon+'月の':'今月の'}県対抗<small class="fsub">（勝ち越し順）</small></div>${S.length?`<ol>${T.map(x=>{ if(!x) return '<li class="pgap" aria-hidden="true">…</li>'; const i=S.indexOf(x); return `<li class="${x.p===me?'me':''}"><i>${i+1}</i><b>${esc(x.p)}</b><em>${x.s>0?'+'+x.s:x.s<0?'−'+(-x.s):'±0'}</em><span>${x.w}勝${x.l}敗${x.c?'・応援'+x.c:''}</span></li>`; }).join('')}</ol>`:`<p class="fsub">${mon?mon+'月の':'今月の'}県対抗が始まりました。最初に勝ち星をあげた県が1位になります。</p>`}</div>`; }); }
async function prefBattle(o){ o=o||{}; prefFetch(); /* 共有の文に県の成績を入れるため、試合のあいだに読んでおく */ const p=prefGet().p; if(!p) return; const btn=$('#pgo'); if(btn) btn.disabled=true;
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
async function prefGoOld(){ const o=prefGet(); if(!o.p) return; const btn=$('#pgo'); if(btn) btn.disabled=true;
  try{ const R=await prefLoad(); const pick=L=>L[Math.floor(Math.random()*L.length)];
    for(let k=0;k<20;k++){ const c=pick(PCATS), q=pick(PREFS.filter(p=>p!==o.p)); const A=(R[o.p]||{})[c]||[], B=(R[q]||{})[c]||[]; if(!A.length||!B.length) continue;
      const a=await loadTitle(pick(A)), b=await loadTitle(pick(B));
      if(a<0||b<0||a===b||BLOCK.has(a)||BLOCK.has(b)||isChamp(a)||isChamp(b)) continue;
      const x=prefGet(); x.c=x.c||{}; x.c[o.p]=(x.c[o.p]||0)+1; prefSet(x);   // 試作：応援した試合数はこの端末だけ
      ORIG={k:'pref',p:o.p,q,c}; startBattle([a,b]); return; } }
  finally{ prefDraw(); } }
{ const q=new URLSearchParams(location.search).get('pref'); if(q&&PREFS.includes(q)){ const x=prefGet(); x.p=q; prefSet(x); setTimeout(()=>{ try{ const day=new Date(Date.now()+9*3600e3).toISOString().slice(0,10), key=day+q; if(localStorage.getItem('hk-pin')!==key){ localStorage.setItem('hk-pin',key); prefEv('in',q); } }catch(_){} },0); setTimeout(()=>{ prefBattle({}); },300); } }
prefDraw();

/* ---------- 対戦 ---------- */
let timer=null, current=null, MODE=null;   // MODE：王座戦の挑戦なら {res, no}
function ringHead(m,c){ if(!m) return '<div class="ringhead">'+(c&&c.today?'今日の一戦':c&&c.orig&&c.orig.k==='fam'?'仲間さがしから':c&&c.orig&&c.orig.k==='mine'?'あなたの代表戦':c&&c.orig&&(c.orig.k==='scan'||c.orig.k==='watch')?'まず1戦':c&&c.orig&&c.orig.k==='dg'?'百科ダンジョン':c&&c.orig&&c.orig.k==='pref'&&c.orig.derby?'今日の県ダービー ／ '+esc(c.orig.p)+' 対 '+esc(c.orig.q)+' ／ '+esc(c.orig.c)+'対決':c&&c.orig&&c.orig.k==='pref'?esc(c.orig.p)+'の応援試合 ／ '+esc(c.orig.c)+'対決'+(c.orig.rev?'（仇討ち）':c.orig.n?'（'+(c.orig.n+1)+'戦目）':''):FREE?'自由対戦':'対戦')+'</div>';
  return `<div class="ringhead th">${m.replay?'王座戦の記録（'+esc(dt(m.res.at))+'）':'王座戦'} ／ ${m.res.field?fdNm(m.res.field)+'の':'第'+m.no+'代'}王者 ${esc(m.res.champ.display)} に ${esc(m.res.challenger.display)} が挑む</div>`; }
/* 入場の演出を消す。アニメを止めて中身を空にし、0.8秒は透明の覆いとして残して連打を受け止めてから取り除く */
function introGone(){ document.querySelectorAll('.intro').forEach(o=>{ if(o.dataset.gone) return; o.dataset.gone='1'; [o,...o.querySelectorAll('*')].forEach(x=>{ x.style.animation='none'; }); o.innerHTML=''; o.style.opacity='0'; o.style.background='transparent'; setTimeout(()=>o.remove(),800); }); }
const kmLast=r=>{ if(r.w===null) return null; const L=r.log.filter(l=>l.side>=0&&l.d>0), x=L[L.length-1]; return x&&x.mv&&x.mv[9]!==undefined&&x.hp&&x.hp[1-x.side]<=0?x:null; };
const kmTx=i=>{ const q=SQ[i], a=q.t.indexOf(q.k); return a<0?esc(q.t):esc(q.t.slice(0,a))+'<mark>'+esc(q.k)+'</mark>'+esc(q.t.slice(a+q.k.length)); };
const kmN=i=>SK[i][2]===1?'この記事だけ':fmt(SK[i][2])+'記事';
// 結果に残す決め手。相手の言葉のほうが多くの記事に出てくるときは、並べて見せる
function kmBox(ai,bi,r){ const x=kmLast(r); if(!x) return ''; const w=x.side===0?ai:bi, l=w===ai?bi:ai; if(!SQ[w]) return '';
  const cp=SK[w][2]&&SQ[l]&&SK[l][2]>SK[w][2]?[w,l]:SK[w][2]?[w]:[];
  return `<div class="kmb"><small>決め手</small><q>${kmTx(w)}</q><cite>Wikipedia「<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[w][1])}" target="_blank" rel="noopener">${esc(F[w][1])}</a>」（CC BY-SA 4.0）</cite>${cp.length?`<dl><dt>この言葉が出てくる記事</dt>${cp.map(i=>`<dd${i===w?' class="w"':''}><span>${esc(SQ[i].k)}</span><b>${kmN(i)}</b></dd>`).join('')}</dl>`:''}</div>`; }
/* 必殺技の見せ場。by が to に技 nm を出す。a→z：相手の体力の割合。still：動きを減らす設定なら、動かさずに1枚で出す */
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
function startBattle(pair){
  clearInterval(timer); if(window.__introT){ clearTimeout(window.__introT); window.__introT=null; } document.querySelectorAll('.intro').forEach(o=>o.remove()); skGone();
  const [ai,bi]=pair||sel; if(ai===null||bi===null||BLOCK.has(ai)||BLOCK.has(bi)) return;
  if(!pair&&(isChamp(ai)||isChamp(bi))){ fixChamp(); return; } const S0=MODE&&MODE.res&&MODE.res.strike?{i:ai,n:MODE.res.strike}:null, H0=MODE&&MODE.res&&MODE.res.field&&MODE.res.df?{[bi]:WEAR(MODE.res.df)}:undefined, an=analyze(ai,bi,false,S0,H0); current={ai,bi,an,mode:MODE,today:TODAYF,orig:ORIG}; MODE=null; TODAYF=null; ORIG=null; try{ history.replaceState(null,'',battleURL()+(current.orig&&current.orig.k==='sp'?'&from=sp:'+encodeURIComponent(current.orig.id):current.orig&&current.orig.derby?'&from=derby:'+[current.orig.derby,current.orig.p,current.orig.q,current.orig.c].map(encodeURIComponent).join(':'):'')); }catch(_){}
  const live=current.orig&&current.orig.k==='scan'&&current.orig.live||null, r=an.r, bigM=r.big||r.max; const ring=$('#ring'); ring.hidden=false; { const ld=LAND==='battle'&&LEAD1&&!current.mode&&!current.today; LEAD1=false; ring.classList.toggle('lead',ld); }   /* 共有リンクから来た最初の試合だけ、見出しのすぐ下に出す */
  // 脚注：技の元になった事実ごとに番号を振る（同じ記事の同じ事実は同じ番号）
  // 脚注の注釈：本文に書いていない一つを添える（呼ばれた記事の説明、身近なものとの比べ、記事が作られた年月）
  const fnNum=x=>{ const m=String(x).match(/([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億|万)?/); if(!m) return NaN; let v=parseFloat(m[1].replace(/,/g,'')); if(m[2]==='億') v*=1e8; else if(m[2]==='万') v*=1e4; return v; };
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
    else { const k=d.indexOf('：'); if(k>0){ const names=d.slice(k+1).replace(/\s*など.*$/,'').split(/[、・]/).map(x=>x.trim());   // 一覧の技：同じ事実の記録に説明があれば使う
        for(const e of (EXT[who]||[])) if(Array.isArray(e[2])) for(const x of e[2]) if(Array.isArray(x)&&x[1]&&names.includes(x[0])&&out.length<2) out.push(x[0]+'は「'+x[1]+'」。'); } }
    { const g=GEN[who]||{};   // 作り直し（2026-11）で足した情報：読み・同じ分類の記事数・別名と一覧の残り
      if(nm==='名前で殴る'&&g.y) out.push('読みは「'+g.y+'」。');
      if(nm==='正体開示'&&g.c&&g.cn>1) out.push('日本語版Wikipediaで「'+g.c+'」に分類される記事は約'+fnFmt(g.cn)+'件。');
      if(nm==='分身の術'&&g.ra&&g.ra.length) out.push('ほかの別名に'+g.ra.slice(0,6).map(x=>'「'+x+'」').join('')+'など。');
      const k=d.indexOf('：'); if(k>0&&!out.some(x=>x.startsWith('ほかに'))){ const shown=d.slice(k+1).replace(/\s*など.*$/,'').split(/[、・]/).map(x=>x.trim());
        const e=(EXT[who]||[]).find(e=>Array.isArray(e[3])&&e[3].length&&(e[2]||[]).some(x=>shown.includes(Array.isArray(x)?x[0]:x)));
        if(e) out.push('ほかに'+e[3].map(x=>Array.isArray(x)?x[0]:x).slice(0,6).join('、')+(e[1]>2+Math.min(6,e[3].length)?'など、全'+e[1]+'件':'')+'。'); } }
    if(!out.length&&nm==='同族召喚'&&isFinite(v)) out.push('Wikidataには、「'+F[who][0]+'」の一つとして登録された項目が'+fnFmt(v)+'件ある。');   // P31＝この記事 の項目数
    if(!out.length&&/ 対 /.test(d)){ const pq=d.slice(d.indexOf('：')+1).split(' 対 ').map(x=>x.trim()), [p,q]=pq.map(fnNum); if(p>0&&q>0){ const r=Math.max(p,q)/Math.min(p,q); if(/倍/.test(body||'')){ v=p; us=pq[0]; } else if(r>=1.05) out.push((p>=q?pq[0]+'は'+pq[1]:pq[1]+'は'+pq[0])+'の約'+fnFmt(r)+'倍。'); } }   // 比べ技：差を倍率で
    if(!out.length&&isFinite(v)){ const me=F[who][0];
      if(/^標高|^高さ/.test(d)&&/m$/.test(us)){ const ref=v>=1000||(v>=100&&me==='東京タワー')?(me==='東京スカイツリー'?['東京タワー（333m）',333]:['東京スカイツリー（634m）',634]):v>=100?['東京タワー（333m）',333]:['大人の身長（約1.7m）',1.7]; out.push(fnTimes(v,ref[1],ref[0])+'。'); }
      else if(/^面積/.test(d)&&/km²/.test(us)) out.push(v>=10000?fnTimes(v,2194,'東京都（約2,194km²）')+'。':'東京ドーム（約0.047km²）'+fnFmt(v/0.0467)+'個ぶん。');
      else if(/^人口/.test(d)) out.push(v>=55000?'満員の東京ドーム（約5万5千人）'+fnFmt(v/55000)+'杯ぶん。':'満員の東京ドーム（約5万5千人）の約'+fnFmt(v/55000*100)+'%。');
      else if(/^(体重|質量)/.test(d)){ const kg=/t/.test(mv[2])?v*1000:/kg/.test(mv[2])?v:v/1000; out.push('2Lのペットボトル約'+fnFmt(kg/2)+'本ぶん。'); }
      else if(nm==='長文で殴る') out.push('文庫本にすると約'+fnFmt(v/600)+'ページ（1ページ約600字）。');
      else if(nm==='注目の視線'){ const day=v/365; out.push('1日あたり約'+fnFmt(day)+'回。'+(day>=24?'約'+fnFmt(86400/day)+'秒に1回、誰かが開いている。':'')); }
      else if(nm==='年功序列'&&/年/.test(mv[2])){ const y=new Date().getFullYear()-v; if(y>0) out.push('いまから約'+fnFmt(y)+'年前。'); }
      else if(nm==='作品ラッシュ') out.push('1日1作ずつ追っても約'+(v>=60?fnFmt(v/30)+'か月':fnFmt(v)+'日')+'かかる。');
    }
    if(!out.length&&!fnCt.has(who)&&(mv.some(x=>x==='meta'||x==='wp')||fnSrc(d.replace(/^Wikidataでの/,''))!=='Wikidata')&&!/^記事の作成/.test(d)){ fnCt.add(who); const ct=GEN[who]&&GEN[who].ct; const m=ct&&String(ct).match(/^(\d{4})-(\d{2})/); if(m) out.push('この記事が日本語版Wikipediaに作られたのは'+m[1]+'年'+(+m[2])+'月。'); }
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
  const fnAsof=((document.querySelector('footer')||{}).textContent||'').match(/(\d{4}年\d+月\d+日)時点/);   // データの時点（フッターの記載から）
  const fnSrc=t=>/^(記事の|記事から|画像の数|見出し|閲覧|1年間の閲覧|言語版|カテゴリ|属するカテゴリ|リンク|被リンク|この記事へのリンク|外部リンク|相手の記事)/.test(t)?'日本語版Wikipedia':'Wikidata';
  if(ring.parentNode!==document.body) document.body.append(ring); ring.classList.toggle('thmode',!!current.mode);
  ring.innerHTML=`<div class="ringbar"><div class="ringctl"><button type="button" class="btn small" id="spd" aria-label="実況の速さを切り替える">速さ：${SPD_LB[spdGet()]}</button><button type="button" class="btn small" id="skip">結果に移動</button></div><button type="button" class="btn small ringx">閉じる</button></div>
  ${ringHead(current.mode,current)}${an.type&&an.type!=='normal'?`<div class="mtype"><b>${esc(an.tlabel||'')}</b></div>`:''}
  <div class="scoreboard" id="sb">
    <div class="sb A">${mnImg(ai)}${current.orig&&current.orig.k==='pref'?`<span class="ptag me">${esc(current.orig.p)}を応援中</span>`:''}<span class="nm">${oshiIs(ai)?'<i class="oshistar">★</i>':''}${esc(F[ai][0])}</span>${pwTx(ai)}${an.type==='kurabe'?`<span class="pips" id="pipA">${'<i></i>'.repeat(r.tick)}</span><span class="hpn" id="hpnA">0本</span>`:`<span class="hpbar"><i id="hpA" style="width:100%"></i></span>`}</div>
    <div class="tick" id="tk">0</div>
    <div class="sb B">${mnImg(bi)}${current.orig&&current.orig.k==='pref'?`<span class="ptag">${esc(current.orig.q)}</span>`:''}<span class="nm">${oshiIs(bi)?'<i class="oshistar">★</i>':''}${esc(F[bi][0])}</span>${pwTx(bi)}${an.type==='kurabe'?`<span class="pips" id="pipB">${'<i></i>'.repeat(r.tick)}</span><span class="hpn" id="hpnB">0本</span>`:`<span class="hpbar"><i id="hpB" style="width:100%"></i></span>`}</div>
  </div>
  ${oshiCheer(ai,bi,current.mode)}<div class="plan"><div><b>${esc(F[ai][0])}</b>の技：${pickMoves(ai,bi).map(m=>`<span>${esc(m[8]||m[1])}</span>`).join('')}</div><div><b>${esc(F[bi][0])}</b>の技：${pickMoves(bi,ai).map(m=>`<span>${esc(m[8]||m[1])}</span>`).join('')}</div></div>
  <div class="logbar"><h3>実況</h3></div>
  <ol class="log" id="log">${r.log.map(l=>{
    if(l.side<0) return `<li class="${l.kai?'kai':'sys'} hide"><span class="t"></span><div class="bub">${mark(l.s)}</div></li>`;
    const tgt=l.side===0?F[bi][0]:F[ai][0]; const rem=l.side===0?l.hp[1]:l.hp[0];
    return `<li class="${l.side===0?'A':'B'} hide"><span class="t">${l.t}</span><div class="bub"><div>${mark(l.mv&&l.mv[9]!==undefined&&SQ[l.side?bi:ai]?l.s.replace('「'+SQ[l.side?bi:ai].t+'」',''):l.s)}${fnOf(l)}</div>${l.d>0?`<div class="dmg"><b>−${l.d.toLocaleString('ja-JP')}</b>${esc(tgt)}</div>`:'<div class="dmg">ダメージなし</div>'}</div></li>`;}).join('')}</ol>
  <div id="res"></div><div class="ringend"><button type="button" class="btn ringx">トップに戻る</button></div>${FN.length?`<div class="fnl" id="fnl" hidden><h3>脚注</h3><ol>${FN.map((x,n)=>`<li id="fn${n+1}"><a class="fnb" href="#fnr${n+1}" aria-label="本文に戻る">^</a> <span class="fnc">${x.nt?`<span class="fnn">${esc(x.t)}。${esc(x.nt)}</span> `:''}“<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[x.who][1])}" target="_blank" rel="noopener">${esc(F[x.who][0])}</a>”. ${x.nt?'':esc(x.t)+'. '}${/^記事には/.test(x.nt||'')?'日本語版Wikipedia（CC BY-SA 4.0）':fnSrc(x.t)==='Wikidata'&&F[x.who][2]?`<a href="https://www.wikidata.org/wiki/${esc(F[x.who][2])}" target="_blank" rel="noopener">Wikidata ${esc(F[x.who][2])}</a>`:fnSrc(x.t)}${fnAsof?' ('+fnAsof[1]+'時点)':''}.</span></li>`).join('')}</ol></div>`:''}`;
  ring.scrollIntoView({behavior:'smooth',block:'start'}); settleTo(ring);
  const items=[...ring.querySelectorAll('#log li')]; let k=0;
  const trSync=(idx,now)=>{ const l=r.log[idx]; if(!l||!r.max) return; ['A','B'].forEach((s,j)=>{ const tr=$('#hptr'+s); if(!tr) return; const w=(l.hp[j]/r.max[j]*100)+'%';   // 白い残りは、減ったときは少し遅れて、増えたとき・飛ばしたときはすぐに追いつく
      if(now||parseFloat(tr.style.width)<=l.hp[j]/r.max[j]*100){ tr.style.transition='none'; tr.style.width=w; void tr.offsetWidth; tr.style.transition=''; } else setTimeout(()=>{ tr.style.width=w; },450); }); };
  ['A','B'].forEach(s=>{ const h=$('#hp'+s); if(h&&h.parentElement){ h.parentElement.classList.add('fxbar'); const t=document.createElement('b'); t.className='hptr'; t.id='hptr'+s; t.style.width='100%'; h.parentElement.prepend(t); h.style.width=t.style.width=(r.h0[s==='A'?0:1]/r.max[s==='A'?0:1]*100)+'%'; } });
  const dexRec=idx=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai||!l.mv) return false; if(an.type==='kurabe'&&l.mv[0]==='K') return false; return dexSee(l.mv[8]||l.mv[1]); };
  const fxHit=(idx,isNew)=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai) return; const sb=$('#sb'); if(!sb) return; const atk=l.side===0?'A':'B', def=l.side===0?'B':'A';
    const mv=l.mv&&(l.mv[8]||l.mv[1]); const tgtHp=l.side===0?l.hp[1]:l.hp[0]; const big=l.d>0&&r.max&&(tgtHp<=0||l.d>=bigM[l.side===0?1:0]*0.45);   // 大きな一撃：とどめか、相手の最大HPの45%以上
    const isk=!!(l.mv&&l.mv[9]!==undefined); if(isk){ sb.querySelectorAll('.cutin').forEach(e=>e.remove()); { const p=r.log.slice(0,idx).reverse().find(x=>x.hp), j=l.side===0?1:0; skShow({nm:mv,side:atk,fact:String(l.mv[2]||'').trim(),by:l.side===0?ai:bi,to:l.side===0?bi:ai,d:l.d,a:(p?p.hp:r.h0||r.max)[j]/r.max[j]*100,z:l.hp[j]/r.max[j]*100,still:reduce}); } }
    if(mv&&!isk){ sb.querySelectorAll('.cutin').forEach(e=>e.remove()); const c=document.createElement('div'); c.className='cutin '+atk+' k-'+String(l.mv[0]||'STRIKE')+(big?' big':'')+(big&&mv.length>=11?' xlong':big&&mv.length>=8?' long':'')+(reduce?' still':'');   /* 大技は真ん中に出し、長い技名は文字を小さくして見切れないように */ const fact=String(l.mv[2]||'').trim(); c.innerHTML='<span>'+(isNew?'<i class="dexnew">はじめて！</i>':'')+esc(mv)+'！'+(fact&&fact!==mv&&fact.length<=24?'<em>'+esc(fact)+'</em>':'')+'</span>';   /* 技の元になった事実を添える（作品ラッシュ！ 登録作品45件 など） */ sb.append(c); setTimeout(()=>c.remove(),big?1100:850); }
    if(l.d>0){ const box=sb.querySelector('.sb.'+def); if(box){ if(!reduce){ box.classList.remove('shake'); void box.offsetWidth; box.classList.add('shake'); }
        const n=document.createElement('span'); n.className='dmgfly'+(big?' big':''); n.textContent='−'+l.d.toLocaleString('ja-JP'); box.append(n); setTimeout(()=>n.remove(),900); }
      if(big&&tgtHp<=0) achFlag('big'); if((big||isk)&&!reduce){ ring.classList.remove('flash'); void ring.offsetWidth; ring.classList.add('flash');
        const box2=sb.querySelector('.sb.'+def); if(box2){ const o=document.createElement('span'); o.className='onom'; o.textContent=['ドゴォ！','バキィ！','ズドン！','ドーン！','メキィ！','グシャァ！'][(idx*7+l.d)%6]; box2.append(o); setTimeout(()=>o.remove(),1000); } } } };
  const setHP=idx=>{ const l=r.log[idx]; if(!l) return; 
    if(an.type==='kurabe'){ const w=[0,0]; for(let k=0;k<=idx;k++){ const x=r.log[k]; if(x&&x.side>=0&&!x.kai&&!x.sg) w[x.side]++; }
      ['A','B'].forEach((s,j)=>{ const ps=$('#pip'+s).children; for(let k=0;k<ps.length;k++) ps[k].classList.toggle('on',k<w[j]); $('#hpn'+s).textContent=w[j]+'本'; }); $('#tk').textContent=l.t; return; }
    $('#hpA').style.width=(l.hp[0]/r.max[0]*100)+'%'; $('#hpB').style.width=(l.hp[1]/r.max[1]*100)+'%'; $('#tk').textContent=l.t; };
  const finIdx=(()=>{ let f=-1; r.log.forEach((l,i)=>{ if(l.side>=0&&!l.kai&&l.d>0) f=i; }); return f; })(); let held=false;
  const stamp=()=>{ const sb=$('#sb'); if(!sb||sb.querySelector('.kostamp')) return; const s=document.createElement('div'); const up=an.upset||/番狂わせ/.test(an.tlabel||'');
    s.className='kostamp'+(r.w===null?' draw':up?' up':''); s.textContent=r.w===null?'引き分け':up?'番狂わせ！':'決着！'; { const oi=[ai,bi].find(oshiIs); if(oi!==undefined&&!(current.mode&&current.mode.replay)&&r.w!==null){ s.classList.add('oshi'); s.textContent=r.w===oi?'推し、勝利！':'推し、散る…'; if(r.w===oi) oshiTape(); } } sb.append(s); };
  ring.querySelectorAll('#log li.kai .bub').forEach(b=>{ b.innerHTML=b.innerHTML.replace(/^解説「([\s\S]*)」$/,'$1'); });
  const judgeSvg=f=>{ const eye={calm:'<circle cx="19" cy="25" r="2"/><circle cx="29" cy="25" r="2"/>',shock:'<circle cx="19" cy="25" r="3.6" fill="#fff" stroke="#111" stroke-width="1.6"/><circle cx="29" cy="25" r="3.6" fill="#fff" stroke="#111" stroke-width="1.6"/><circle cx="19" cy="25" r="1.3"/><circle cx="29" cy="25" r="1.3"/>',smug:'<path d="M15.5 25.5q3.5-2.5 7 0M25.5 25.5q3.5-2.5 7 0" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',sweat:'<circle cx="19" cy="25.5" r="1.7"/><circle cx="29" cy="25.5" r="1.7"/>',hype:'<path d="M16 23l4 2.5-4 2.5M32 23l-4 2.5 4 2.5" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'}[f];
    const brow={calm:'M15 19.5h7M26 19.5h7',shock:'M15 17q3.5-2.5 7-.5M26 16.5q3.5-2 7 .5',smug:'M15 20.5l7-1.5M26 18.5l7 2',sweat:'M15 18.5l7 1.5M26 20l7-1.5',hype:'M15 18q3.5-2 7 0M26 18q3.5-2 7 0'}[f];
    const mouth={calm:'<path d="M20 33q4 3 8 0" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',shock:'<ellipse cx="24" cy="34" rx="3" ry="3.6" fill="#7a1f2b"/>',smug:'<path d="M19.5 33.5q5 2.5 9-1.5" stroke="#111" stroke-width="2" fill="none" stroke-linecap="round"/>',sweat:'<path d="M19 34q1.7-1.6 3.4 0t3.4 0 3.4 0" stroke="#111" stroke-width="1.8" fill="none" stroke-linecap="round"/>',hype:'<path d="M18 31.5h12q0 7-6 7t-6-7z" fill="#7a1f2b" stroke="#111" stroke-width="1.5" stroke-linejoin="round"/>'}[f];
    const extra={sweat:'<path d="M36 17q2.5 3.5 0 5.5-2.5-2 0-5.5z" fill="#6cc4ff" stroke="#2a7ab8" stroke-width=".8"/>',hype:'<path d="M5 12l1.2 3 3 1.2-3 1.2L5 20.4l-1.2-3-3-1.2 3-1.2zM42 8l.9 2.2 2.2.9-2.2.9-.9 2.2-.9-2.2-2.2-.9 2.2-.9z" fill="#ffd400" stroke="#b38f00" stroke-width=".6"/>',shock:'<path d="M38 12l3-4M41 16l4-1M36 9l0-5" stroke="#111" stroke-width="1.6" stroke-linecap="round"/>'}[f]||'';
    return `<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="9" y="38" width="30" height="12" rx="4" fill="#fff" stroke="#111" stroke-width="1.5"/><path d="M14 38v10M19 38v10M24 38v10M29 38v10M34 38v10" stroke="#111" stroke-width="2.4"/><circle cx="24" cy="26" r="13" fill="#ffe0bd" stroke="#111" stroke-width="1.6"/><path d="M11.5 23q1-12 12.5-12.5Q36 11 36.5 23q-3-6-12.5-6.5Q14.5 17 11.5 23z" fill="#2b2b2b"/><circle cx="19" cy="25" r="4.6" fill="none" stroke="#8a6d3b" stroke-width="1.3"/><circle cx="29" cy="25" r="4.6" fill="none" stroke="#8a6d3b" stroke-width="1.3"/><path d="M23.6 25h.8" stroke="#8a6d3b" stroke-width="1.3"/><g fill="#111">${eye}</g><path d="${brow}" stroke="#111" stroke-width="1.8" stroke-linecap="round"/>${mouth}<circle cx="15.5" cy="31" r="2" fill="#ffb3b3" opacity=".7"/><circle cx="32.5" cy="31" r="2" fill="#ffb3b3" opacity=".7"/><path d="M27 42l6 3" stroke="#555" stroke-width="1.2"/><rect x="32" y="43" width="6" height="3.6" rx="1.8" fill="#c8c8c8" stroke="#111" stroke-width="1"/>${extra}</svg>`; };
  const judgeFace=(t,i)=>/[！!]{1}.*$|^[^。]*！/.test(t)&&/[！!]/.test(t)?'hype':/[？?]/.test(t)?'shock':/…|・・|ません。?$|かも/.test(t)?'sweat':/でしょう|です。?$|ます。?$|私/.test(t)?'smug':['calm','smug','calm','sweat'][i%4];
  ring.querySelectorAll('#log li.kai').forEach((li,i)=>{ const b=li.querySelector('.bub'); const t=b?b.textContent:''; const f=judgeFace(t,i);
    const j=document.createElement('span'); j.className='judge f-'+f; j.innerHTML=judgeSvg(f); li.prepend(j);
    if(b) b.insertAdjacentHTML('afterbegin','<span class="jname">百科審判員</span>'); });
  const fxKind=idx=>{ const l=r.log[idx]; if(!l||l.side<0||l.kai||!l.mv) return; const sb=$('#sb'); if(!sb) return; const atk=l.side===0?'A':'B', def=l.side===0?'B':'A';
    const A=sb.querySelector('.sb.'+atk), D=sb.querySelector('.sb.'+def); const kd=l.mv[0], desc=String(l.mv[3]||''), add=(box,cls,html,ms)=>{ if(!box) return; const e=document.createElement('span'); e.className=cls; e.innerHTML=html; box.append(e); setTimeout(()=>e.remove(),ms||1100); };
    const hl=String(l.s||'').match(/HPを([\d,]+)回復/); if(hl) add(A,'fxheal','＋'+hl[1]);
    if(kd==='SUMMON'){ const nm=(Array.isArray(l.mv[7])&&l.mv[7][0]&&l.mv[7][0][0])||String(l.mv[2]||'').split(/[と、,]/)[0].trim(); if(nm) add(A,'fxsum','<b>'+esc(nm)+'</b><i>加勢</i>',1300); }
    else if(kd==='MULTI'&&!reduce){ const n=Math.min(6,+((String(l.s||'').match(/(\d+)連撃/)||[])[1])||3); for(let j=1;j<n;j++) setTimeout(()=>{ if(D){ D.classList.remove('shake'); void D.offsetWidth; D.classList.add('shake'); } add(D,'fxjab','ドッ',500); },120*j); }
    else if(kd==='GUARD') add(A,'fxguard','受け流し',1000);
    else if(kd==='HASTE'){ add(A,'fxhaste','<i>ビュン！</i>加速！',1300); if(A){ A.classList.remove('fxfast'); void A.offsetWidth; A.classList.add('fxfast'); setTimeout(()=>A.classList.remove('fxfast'),1300); } }
    else if(kd==='SLOW'||kd==='BIND'){ const bd=kd==='BIND'; add(D,'fxslow'+(bd?' bind':''),bd?'<i>ギチッ</i>縛った！':'<i>ズーン…</i>鈍った…',1500); if(D){ const c=bd?'fxbound':'fxslowed'; D.classList.remove('fxbound','fxslowed'); void D.offsetWidth; D.classList.add(c); setTimeout(()=>D.classList.remove(c),1500); } }
    else if(an.type==='kurabe'&&kd==='K'){ const m=desc.match(/：(.+?) 対 (.+)$/); if(m){ const c=document.createElement('div'); c.className='fxcmp '+atk; c.innerHTML='<span class="w">'+esc(m[1])+'</span><span class="v">対</span><span class="l">'+esc(m[2])+'</span>'; sb.querySelectorAll('.fxcmp').forEach(e=>e.remove()); sb.append(c); setTimeout(()=>c.remove(),900); } } };
  const step=()=>{ if(document.querySelector('.hsk')) return; if(k===finIdx&&!held&&!reduce&&timer&&!(r.log[k].mv&&r.log[k].mv[9]!==undefined)){ held=true; clearInterval(timer); ring.classList.add('tension'); setTimeout(()=>{ ring.classList.remove('tension'); step(); timer=setInterval(step,window.__fnIv); },900); return; }
    if(k>=items.length){ clearInterval(timer); stamp(); showResult(); resHold(follow); return; }   /* 最後まで自動で追っていたら、決着の判を見せてから結果へ送る */ items[k].classList.remove('hide'); items[k].classList.add('pop'); setHP(k); trSync(k); { const nw=dexRec(k); if(nw){ const b=items[k].querySelector('.bub'); if(b) b.insertAdjacentHTML('afterbegin','<span class="dexnewl">はじめて見た技</span>'); } fxHit(k,nw); } fxKind(k); if(follow&&k) items[k].scrollIntoView({block:'nearest',behavior:'smooth'}); k++; };
  const reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let follow=true; const unf=()=>{ follow=false; }; ['wheel','touchmove','keydown'].forEach(ev=>addEventListener(ev,unf,{once:true,passive:true}));
  const noIntro=reduce||(live&&!live.first)||(current.orig&&current.orig.k==='dg'&&!current.orig.live);   /* ダンジョンの決戦は、着いてすぐの1回目だけ入場の演出から */
  const subOf=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; };
  let introT=null; const begin=()=>{ introT=null; window.__introT=null; introGone(); step(); window.__fnStep=step; window.__fnIv=reduce?350:spdIv(); timer=setInterval(step,window.__fnIv); };
  try{ const ae=document.activeElement; if(ae&&ae!==document.body&&ae.blur) ae.blur(); }catch(_){}
  if(noIntro) begin();
  else { const o=document.createElement('div'); o.className='intro';
    o.innerHTML=`<div class="inwrap"><div class="inbg"></div><div class="inA"><span class="cn">青コーナー${oshiIs(ai)?'　★推し':''}</span>${mnImg(ai)}<b>${esc(F[ai][0])}</b>${pwTx(ai)}${oshiIs(ai)?`<em class="innn">「${esc(oshiNN(ai))}」</em>`:''}${subOf(ai)?`<small>${esc(subOf(ai))}</small>`:''}</div><div class="inB"><span class="cn">赤コーナー${oshiIs(bi)?'　★推し':''}</span>${mnImg(bi)}<b>${esc(F[bi][0])}</b>${pwTx(bi)}${oshiIs(bi)?`<em class="innn">「${esc(oshiNN(bi))}」</em>`:''}${subOf(bi)?`<small>${esc(subOf(bi))}</small>`:''}</div><div class="inslash"></div><div class="inring"></div><div class="invs">VS</div><div class="inflash"></div></div>`;
    o.addEventListener('click',e=>{ e.preventDefault(); e.stopPropagation(); if(introT){ clearTimeout(introT); begin(); } }); document.body.append(o); introT=setTimeout(begin,1900); window.__introT=introT; }
  $('#spd').onclick=()=>{ const n=(spdGet()+1)%3; try{ localStorage.setItem(spdKey(),String(n)); }catch(_){} $('#spd').textContent='速さ：'+SPD_LB[n];
    window.__fnIv=reduce?350:spdIv(); if(timer&&current&&!current.shown&&k<items.length){ clearInterval(timer); timer=setInterval(step,window.__fnIv); } };
  $('#skip').onclick=()=>{ skGone(); { const p=document.querySelector('.reshold'); if(p){ p.remove(); const rs=$('#res'), fl=$('#fnl'); if(rs) rs.hidden=false; if(fl) fl.hidden=false; } }   /* 「結果を見る」が出ていれば、それも開く */ if(introT){ clearTimeout(introT); introT=null; window.__introT=null; introGone(); } clearInterval(timer); while(k<items.length){ items[k].classList.remove('hide'); dexRec(k); k++; } setHP(items.length-1); trSync(items.length-1,true); stamp(); showResult(); if(live){ resHold(); return; } { const rs=$('#res'); if(rs) rs.scrollIntoView({block:'start'}); } };
}
/* 実況の速さ（0 ゆっくり・1 ふつう・2 はやい） */
const SPD_LB=['ゆっくり','ふつう','はやい'], SPD_IV=[1800,1000,500];
const spdSc=()=>!!(current&&current.orig&&current.orig.live), spdKey=()=>spdSc()?'hk-speed-sc':'hk-speed';
function spdGet(){ const df=spdSc()?2:1; try{ const x=localStorage.getItem(spdKey()), v=+x; return x!==null&&v>=0&&v<=2?v:df; }catch(_){ return df; } }
function spdIv(){ return SPD_IV[spdGet()]; }
/* 実況が最後まで流れたら、結果の欄を隠して「結果を見る」を置く（押すと開く） */
function resHold(follow){ const lv=current&&current.orig&&current.orig.live; if(lv&&current.orig.k==='scan'){ scEnd(lv); return; } const rs=$('#res'), fl=$('#fnl'); if(!rs||!rs.innerHTML.trim()) return; rs.hidden=true; if(fl) fl.hidden=true;   /* 脚注も結果と一緒に開く */
  const p=document.createElement('p'); p.className='reshold'; p.style.cssText='text-align:center;margin:18px 0';
  p.innerHTML='<button type="button" class="btn big" id="resgo">結果を見る</button>'; rs.before(p);
  p.querySelector('#resgo').onclick=()=>{ p.remove(); rs.hidden=false; if(fl) fl.hidden=false; rs.scrollIntoView({behavior:'smooth',block:'start'}); };
  if(follow) setTimeout(()=>p.scrollIntoView({behavior:'smooth',block:'center'}),400); }
function showResult(){ try{ if(current&&OLDP) plRec([current.ai,current.bi]).then(nw=>{ if(!nw.length) return; const box=$('#ring .result'); if(!box||box.querySelector('.plnew')) return;
    box.insertAdjacentHTML('afterbegin','<div class="plnew"><i>選手図鑑に初登録</i>'+nw.map(([k,n])=>'<b>'+esc(k)+'</b><small>（'+esc(n)+'）</small>').join('')+'</div>'); }).catch(()=>{}); }catch(_){} try{ const h=new Date().getHours(); if(h<4) achFlag('night'); if(current&&current.an&&current.an.r&&current.an.r.w===null) achFlag('draw'); setTimeout(()=>achCheck(true),1800); }catch(_){}
  if(!current||current.shown) return; current.shown=true; { const fl=$('#fnl'); if(fl) fl.hidden=false; }   /* 脚注は決着のあとに出す（同じ行に続きがあるので // は使わない） */ if(current.mode&&TH_HOLD){ const h=TH_HOLD.msg; TH_HOLD=null; setTimeout(()=>loadThrone(h),0); } /* 王座戦の結果は、ここで王座の欄に出す */ if(current.today) setTimeout(()=>todayDone(current),0); if(current.orig&&current.orig.k==='watch') setTimeout(()=>bwDone(current),0);
  { const sb=$('#sb'), ww=current.an.r.w; if(sb){ sb.classList.add('done'); const tk=$('#tk'); if(tk) tk.textContent=ww===null?'引分':'決着';
      const A=sb.querySelector('.sb.A'), B=sb.querySelector('.sb.B'); if(ww!==null){ (ww===current.ai?A:B).classList.add('won'); (ww===current.ai?B:A).classList.add('lost'); } } }
  const {ai,bi,an}=current; const {r,upset,dec}=an; const w=r.w; const l=w===ai?bi:ai;
  rec.battles++; if(upset) rec.upsets++; if(!current.mode) addPlay();
  const M=current.mode; const DHO=dhOshiAfter(current,M);   /* 大物食い（今週のダークホースに送る）と推し選手の戦績 */
  if(M||current.orig&&current.orig.live) streak={idx:null,n:0};
  else if(w!==null){ if(streak.idx===w) streak.n++; else streak={idx:w,n:1}; rec.best=Math.max(rec.best,streak.n); } else streak={idx:null,n:0};
  saveRec(); renderRec();
  const nm=i=>i===null?'引き分け':F[i][0];
  const mv=(arr)=>arr.slice(0,3).map(d=>'【'+esc(d.move)+'】').join('')+(arr.length>3?'ほか'+(arr.length-3)+'つ':'');
  const decW=dec.filter(d=>d.alt!==w);   // 外すと勝者が変わるものだけ
  const byWho=i=>decW.filter(d=>d.who===i&&d.who!==d.alt);
  const lines=[];
  for(const i of (w===null?[ai,bi]:[w,l])){ const k=byWho(i); if(k.length) lines.push(`<b>${i===w?'決め手':'惜しかった'}</b>：${esc(F[i][0])}の${mv(k)}`); }
  for(const i of [ai,bi]){ const k=decW.filter(d=>d.who===i&&d.who===d.alt); if(!k.length) continue;
    lines.push(`<b>自滅</b>：${esc(F[i][0])}の${mv(k)}が裏目に出た`); }
  if(decW.some(d=>d.who===-1)) lines.push('<b>因縁</b>：初撃が、勝負を分けた');
  const spR=current&&current.orig&&current.orig.k==='sp'&&current.orig.rec, spMis=!!(spR&&spR.w!==(w===null?null:F[w][1]));
  const recMis=spMis||!!(M&&M.replay&&(()=>{ const x=M.res, recW=x.result==='win'||x.result==='late'?x.challenger.title:x.result==='lose'?x.champ.title:null; return recW!==(w===null?null:F[w][1]); })()); if(recMis) lines.length=0;
  const lastHit=[...r.log].reverse().find(x=>x.side>=0&&x.d>0); const lm=lastHit?(lastHit.s.match(/【(.+?)】/)||[])[1]:null;
  const key=decW.find(d=>d.who===w);
  // この試合で分かったこと：試合で実際に使われた事実だけを、記録どおりの書き方で出す（言い換えたり、推し量ったりしない）
  // 記事そのものの数字（文字数・閲覧数・カテゴリやリンクの数・作成日など）は、読んでも知識が増えないので出さない。対象そのものについての事実だけ
  const META_MV=new Set(['文字数マウント','人脈マウント','閲覧数マウント','カテゴリ数マウント','見出し数マウント','画像数マウント','リンク数マウント','長文で殴る','リンク網','注目の視線','カテゴリ包囲','見出し連打','リンク乱打','画像攻撃','外部リンク渡り','要出典','書きかけ指摘','古参の貫禄','分身の術','名前で殴る','百科事典の権威','事典掲載マウント','肩書きマウント']);   // 数だけで中身の分からないもの（載っている事典の数・肩書きの数）も出さない
  const facts=(()=>{ const nm=i=>F[i][0]; const out=[], seen=new Set(), per={};
    const add=(who,t,cap,rp)=>{ t=String(t||'').trim(); if(!t||seen.has(t)) return false; if(who!==null&&(per[who]||0)>=(cap||2)) return false; seen.add(t); out.push({who,t,rp}); if(who!==null) per[who]=(per[who]||0)+1; return true; };
    const VS=current.orig&&current.orig.k==='scan'&&current.orig.live?vsTop(ai,bi,r):null;   // 大きく見せる対決。知らせる先にもなるので、事実の1つとして入れておく
    if(VS&&add(null,VS.k+'：'+nm(ai)+' '+VS.v[0]+' ／ '+nm(bi)+' '+VS.v[1],0,{k:VS.k,it:[ai,bi].map((i,n)=>({t:F[i][1],n:nm(i),v:VS.v[n]}))})) out[0].vs=1;
    // 1. 試合で使われた比べ（どちらの数字かを書く）。比べ合いの数字は、計算したときの左右（ia/ib）で名前を付ける。画面の左右と逆のことがあるため
    if(an.kq) an.kq.filter(x=>!(VS&&VS.q===x.k)&&!['_sl','_pv','_ch','P106','P1343'].includes(x.k)).slice(0,2).forEach(x=>add(null,(RLAB[x.k]||x.k)+'：'+nm(x.ia)+' '+fmtR(x.k,x.a)+' ／ '+nm(x.ib)+' '+fmtR(x.k,x.b),0,{k:RLAB[x.k]||x.k,it:[{t:F[x.ia][1],n:nm(x.ia),v:fmtR(x.k,x.a)},{t:F[x.ib][1],n:nm(x.ib),v:fmtR(x.k,x.b)}]}));
    else for(const x of r.log){ if(!x.mv||x.side<0||!(x.d>0)||META_MV.has(x.mv[1])||!x.mv[3]) continue; const me=x.side===0?ai:bi, op=x.side===0?bi:ai; const t=x.mv[3];
      if(/^相手の/.test(t)) continue;
      const c=t.match(/^(.+?)：(.+) 対 (.+)$/); if(c&&!(VS&&c[1]===VS.k)&&out.filter(o=>o.who===null&&!o.vs).length<1) add(null,c[1]+'：'+nm(me)+' '+c[2]+' ／ '+nm(op)+' '+c[3],0,{k:c[1],it:[{t:F[me][1],n:nm(me),v:c[2]},{t:F[op][1],n:nm(op),v:c[3]}]}); }
    // 2. それぞれの記事の、対象そのものについての事実（技の候補全体から、中身の分かるものを順番に）
    const pri=m=>{ const t=m[3]||''; if(META_MV.has(m[1])&&m[1]!=='カテゴリ包囲') return 99; if(/^\S*\d[\d,]*件$/.test(t)) return 99;   // 「登録作品13件」のように数だけのものは出さない
      if(/^職業：/.test(t)) return 1; if(/^(生まれた場所|所在地|活動地)：/.test(t)) return 2; if(/^受賞：/.test(t)) return 3; if(/^(主要作品|代表作)/.test(t)) return 4;
      if(/^(所属|〜の一部|アーティスト：)/.test(t)) return 5; if(/^(生みの親|名前の由来|着想を得たもの|元ネタ)：/.test(t)) return 6; if(PLAIN.some(p=>p[1]===m[1])) return 7; if(/^構成要素：/.test(t)) return 8;
      if(m[1]==='カテゴリ包囲') return /（.+など）/.test(t)?9:99; if(m[0]==='SENIORITY') return 10; if(/^Wikidataでの分類：ヒト$/.test(t)) return 99; if(m[0]==='NAME'||/：.*対/.test(t)) return 99; return 8.5; };
    const prof=i=>(POOL[i]||[]).map(m=>({m,p:pri(m)})).filter(o=>o.p<99).sort((x,y)=>x.p-y.p).map(o=>{ const t=o.m[3];
      if(o.m[1]==='カテゴリ包囲'){ const c=t.match(/（(.+?)など）/); return c?'カテゴリ：'+c[1]:''; }
      // 場所は、名前だけだと分かりにくいことがある（「7区」など）。Wikidataの説明文を添える（「日本の都道府県」「〜の国」のように自明なものは省く）
      const pl=t.match(/^(所在地|活動地|生まれた場所)：(.+)$/), tg=Array.isArray(o.m[7])&&o.m[7][0];
      if(pl&&tg&&tg[0]===pl[2]&&tg[1]&&!/[都道府県国]$/.test(pl[2])&&!/^(日本の都道府県|.*の国|国|都市|市)$/.test(tg[1])) return t+'（'+tg[1]+'）'; return t; });
    const A=prof(ai), B=prof(bi); const rp1=(i,t)=>{ const m=t.match(/^(.+?)：(.+)$/); return {k:m?m[1]:'',it:[{t:F[i][1],n:nm(i),v:m?m[2]:t}]}; };
    A.slice(0,4).forEach(t=>add(ai,t,2,rp1(ai,t))); B.slice(0,4).forEach(t=>add(bi,t,2,rp1(bi,t)));   // 1記事2つまで（add の上限）
    return out; })();
  const fxa=f=>API&&f.rp?' data-fi="'+facts.indexOf(f)+'"':'';
  const ASOF=((document.querySelector('footer')||{}).textContent||'').match(/(\d{4}年\d+月\d+日)時点/);
  let title=w===null?'引き分け':`${F[w][0]}の勝ち`;
  if(M){ const x=M.res; title=x.result==='win'?`新王者誕生！ ${x.field?fdNm(x.field)+'の':'第'+(M.no+1)+'代'}王者 ${x.challenger.display}`:x.result==='late'?`${x.challenger.display}の勝ち。ただし王座はすでに${x.now?x.now.display:'別の記事'}へ`:x.gone?`${x.result==='draw'?'引き分け':x.champ.display+'の勝ち'}。ただし王座はすでに${x.now?x.now.display:'別の記事'}へ`:x.result==='draw'?`引き分け。王者${x.champ.display}の防衛`:`王者${x.champ.display}、${x.champ.defenses}度目の防衛`; if(M.replay) title='【記録】'+title; }
  const how=r.how||(r.kind==='KO'?`${r.tick}カウントでKO勝ち`:r.kind==='判定'?'判定勝ち':'相打ち');
  let share=w===null?`【百科拳典】${F[ai][0]}と${F[bi][0]}は${r.kind==='相打ち'?'相打ち':'引き分け'}。`:
    `【百科拳典】${F[w][0]}が${F[l][0]}に${how}。${an.tail?an.tail:key?`決め手は【${key.move}】。`:lm?`最後は【${lm}】。`:'最後は普通に殴って決着。'}${upset?'下馬評を覆す番狂わせ。':''}`;
  if(M){ const x=M.res; share=share.replace('【百科拳典】','【百科拳典 王座戦】')+(x.result==='win'?(x.field?`${fdNm(x.field)}の王者に。`:`第${M.no+1}代王者に。`):(x.result==='lose'||x.result==='draw')&&!x.gone?`王者は${x.champ.defenses}度目の防衛。`:''); }
  const TDY=current.today&&TD&&current.today.day===TD.day;
  if(TDY){ const me=tdLoad()[TD.day]||{}; const wi=w===null?null:(w===TD.a?0:1); const hit=(me.p===0||me.p===1)&&me.p===wi; const st=TD.day!==jstDay()?0:tdStreak({...tdAll(),[TD.day]:{...me,done:1,hit}});
    share=`【百科拳典 今日の一戦 ${mdJ(TD.day)}】${F[TD.a][0]} vs ${F[TD.b][0]}`+(me.p===0||me.p===1?`\n予想は${hit?'当たり！'+(st>1?`（${tdTitle(st)?tdTitle(st)+'・':''}${st}日連続）`:''):'外れ…'}`:'')+'\nあなたはどっちが勝つと思う？'; }
  if(current.orig&&current.orig.k==='watch') share=share.replace('【百科拳典】','【百科拳典 今日の王者】');
  const PRF=current.orig&&current.orig.k==='pref'?current.orig:null;
  if(PRF){ const me=F[ai][0], op=F[bi][0];
    share=w===null?`【百科拳典 都道府県を応援】${PRF.p}代表・${me}と${PRF.q}代表・${op}は引き分け。`
      :w===ai?`【百科拳典 都道府県を応援】${PRF.p}代表・${me}が、${PRF.q}代表・${op}に${PRF.rev?'勝って仇を討った！':'勝った！'}${PRF.n+1>=2?`（${PRF.p} ${PRF.n+1}連勝）`:''}`
      :`【百科拳典 都道府県を応援】${PRF.p}代表・${me}は、${PRF.q}代表・${op}に敗れた…。仇を討つ代表は次の試合で`;
    if(PRF.derby) share=`【百科拳典 今日の県ダービー】${PRF.p}の${me}${w===null?`と${PRF.q}の${op}は引き分け。`:w===ai?`が、${PRF.q}の${op}に勝った！`:`は、${PRF.q}の${op}に敗れた…`}`;
    share+=PRF.derby?`\n#県ダービー #${PRF.p}を応援`:`\nあなたの県も応援しよう #${PRF.p}を応援`; }
  // 名場面の1行を入れる（今日の一戦は予想の文のまま）
  const PRT=PRF?(PRF.derby?derbyTail(PRF,w===null?null:w===ai):prefTail(PRF,w===null?null:w===ai)):''; const SC=TDY?[]:scenes(r,ai,bi); let scI=0; const base=share;
  const mkShare=()=>{ if(!SC.length) return fitPost(base)+'\n'+DISC; const hd=PRF?(PRF.derby?'【百科拳典 今日の県ダービー】':'【百科拳典 '+PRF.p+'を応援】'):(base.match(/^【[^】]+】/)||['【百科拳典】'])[0], body=PRF?PRT+'\n'+(PRF.derby?'#県ダービー ':'')+'#'+PRF.p+'を応援':base.slice(hd.length), vs=hd+F[ai][0]+' vs '+F[bi][0], room=280-24-xlen(DISC)-1;
    const tl=(base.match(/(第\d+代王者に。|王者は\d+度目の防衛。)$/)||[''])[0], short=PRF?PRT:(w===null?'引き分け。':F[w][0]+'の勝ち。')+tl, x=SC[scI];
    const LN=[x.t,x.s], TL=[body,short], ORD=PRF?LN.map(ln=>[ln,body]):LN.flatMap(ln=>TL.map(tl=>[ln,tl]));   /* 県の応援は、県の名前と #◯◯を応援 を名場面の長さより優先する */
    for(const [ln,tail] of ORD){ const t=vs+'\n'+ln+'\n'+tail; if(xlen(t)<=room) return t+'\n'+DISC; }
    if(PRF){ const fx=vs+'\n\n'+body; let s=x.s; if(xlen(fx+s)>room){ while(s.length>2&&xlen(fx+s+'…」')>room) s=s.slice(0,-1); s=s.length>2?s+'…」':''; }   /* 名場面を縮める。入らなければ名場面なし */
      return (s?vs+'\n'+s+'\n'+body:vs+'\n'+body)+'\n'+DISC; }
    return fitPost(vs+'\n'+x.s+'\n'+short)+'\n'+DISC; };
  share=mkShare();
  const sh1=!TDY&&!M&&!current.orig&&LAND==='battle'&&!SH1_DONE; if(sh1) SH1_DONE=true;
  const SHAREURL=TDY?HK_SITE+'/?today=1'+(TD&&TD.day?'&d='+TD.day:''):PRF?HK_SITE+'/?pref='+encodeURIComponent(PRF.p):battleURL();
  const seen=new Map(); r.summoned.forEach(t=>seen.set(t[2],t));
  const gloss=[...seen.values()];
  const wHP=w===null?'':(w===ai?r.hp[0]:r.hp[1]);
  $('#res').innerHTML=`
  <div class="result">
    <div class="win">${esc(title)}${upset?'<span class="tagU">番狂わせ</span>':''}</div>${current.orig&&current.orig.k==='pref'?prefLine(current,w):''}
    ${w!==null&&streak.n>=2&&!(current.orig&&current.orig.k==='pref')?`<div class="sub">${esc(F[w][0])} ${streak.n}連勝中</div>`:''}
    ${recMis||spMis?'':kmBox(ai,bi,r)}${an.type==='kurabe'||recMis||kmLast(r)&&SQ[w]?'':lines.length?`<div class="keys">${lines.map(x=>`<div>${x}</div>`).join('')}</div>`:w===null?'':'<div class="sub">地力の勝利。</div>'}
    ${(()=>{ if(!M||!M.replay) return ''; const x=M.res; const recW=x.result==='win'||x.result==='late'?x.challenger.title:x.result==='lose'?x.champ.title:null; const calcW=w===null?null:F[w][1];
      return recW===calcW?'':`<div class="sub">※この挑戦は、判定の計算を直す前に記録されたものです。記録上は「${esc(recW?(recW===x.challenger.title?x.challenger.display:x.champ.display):'引き分け')}」の勝ちとして扱われていますが、いまの計算で再生すると結果が異なるため、決め手は出していません。</div>`; })()}${spMis?`<div class="sub">※特集の記録では「${spR.w?spR.nm+'の勝ち':'引き分け'}」（${spMD(spR.d)}）。その後の計算やデータの見直しで、いまは結果が変わっています。決め手は出していません。</div>`:''}
    ${facts.length||API?`<div class="facts">${facts.some(f=>!f.vs)?'<div class="fh">2つの記事から分かること</div>':''}${(()=>{ const cmp=facts.filter(f=>f.who===null), by=[ai,bi].map(i=>({i,L:facts.filter(f=>f.who===i)})).filter(g=>g.L.length);   // 比べは先に、あとは記事ごとにまとめる
      return (cmp.length?`<ul>${cmp.map(f=>`<li${f.vs?' class="dup"':''}${fxa(f)}>${ibx(f.t)}</li>`).join('')}</ul>`:'')+by.map(g=>`<div class="fwho">${esc(F[g.i][0])}</div><ul>${g.L.map(f=>`<li${fxa(f)}>${ibx(f.t)}</li>`).join('')}</ul>`).join(''); })()}<div class="fsrc">Wikidataと日本語版Wikipediaの記録${ASOF?'（'+ASOF[1]+'時点）':''}より。${API&&facts.some(f=>f.rp)?'<button type="button" class="fxgo" aria-pressed="false">違う点を知らせる</button>':''}${API?'<button type="button" class="fxbad">不適切な内容を知らせる</button>':''}</div><div class="fxhint" hidden>違うと思う行を押してください</div><div class="fxmsg" aria-live="polite"></div></div>`:''}
    ${dhLines(DHO)}${oshiOps(ai,bi,M)}<div class="reads"><span>記事を読む</span>${[ai,bi].map(i=>`<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(F[i][1])}" target="_blank" rel="noopener">${esc(F[i][0])} ↗</a>`).join('')}</div>
    ${FREE&&!TDY&&!M&&!(current.orig&&(current.orig.k==='pref'||current.orig.k==='watch'))?'<div class="reads nextops" id="nextops" hidden><span>次の相手</span></div>':''}
    <div class="share"><output id="share">${esc(share)}</output></div>
    <div class="share2"><a class="btn small" id="tw" target="_blank" rel="noopener" href="https://x.com/intent/tweet?text=${encodeURIComponent(share)}&url=${encodeURIComponent(SHAREURL)}">Xに投稿</a>${navigator.share?'<button type="button" class="btn small" id="nshare">共有</button>':'<button type="button" class="btn small" id="copy">コピー</button>'}<a class="url" href="${esc(SHAREURL)}">${PRF?'応援のURL':'この試合のURL'}</a></div>
    <div class="next">${TDY?`
      <button type="button" class="btn small" id="tdback">今日の一戦に戻る</button>`:M?`
      ${M.replay?`<div class="sub" style="flex-basis:100%">${esc(dt(M.res.at))}の試合の再生です。${THRONE&&THRONE.champ?'いまの王者は'+esc(THRONE.champ.display)+'。':''}</div>`:''}
      ${!OLDP?`<button type="button" class="btn big" id="thr">${M.replay?'いまの王者に挑む':M.res.result==='win'?'王座を見る':'次を撮る'}</button>`:`<button type="button" class="btn big" id="thr">${M.replay?'いまの王者に挑む':M.res.result==='win'?'新王者に挑む':OLDP?'別の記事で挑む':'別のモノで挑む'}</button>`}
      ${FREE?'<button type="button" class="btn" id="tofree">自由対戦へ</button>':''}`:current.orig&&current.orig.k==='pref'?(current.orig.derby?'<button type="button" class="btn big" id="todby">ダービーに戻る</button>':prefBtns(w===null?null:w===ai)):current.orig&&current.orig.k==='dg'?'<button type="button" class="btn big" id="todg">ダンジョンに戻る</button>':current.orig&&current.orig.k==='watch'?'<button type="button" class="btn big" id="bwcam">カメラを開く</button><button type="button" class="btn" id="toorig">もどる</button>':current.orig&&current.orig.k==='scan'?'<button type="button" class="btn" id="toorig">もどる</button>':`
      ${!FREE?'<button type="button" class="btn big" id="toscan">王者に挑む</button>':`${sh1?`<div class="sub" style="flex-basis:100%">${esc(F[w!==null?w:bi][0])}に、好きな記事で挑もう</div><button type="button" class="btn big" id="mychal">記事を選ぶ</button>`:w!==null?`<button type="button" class="btn big" id="cont">${esc(F[w][0])}に次の挑戦者</button>`:''}
      <button type="button" class="btn" id="again">別の組み合わせ</button>
      ${sh1?'':'<button type="button" class="btn" id="back">選び直す</button>'}`}
      ${current.orig&&current.orig.k==='fam'?'<button type="button" class="btn" id="toorig">一門に戻る</button>':current.orig&&current.orig.k==='mine'?'<button type="button" class="btn" id="toorig">代表戦に戻る</button>':current.orig&&current.orig.k==='sp'?'<button type="button" class="btn" id="toorig">特集に戻る</button>':''}`}
    </div>
    ${!TDY&&!M&&w!==null&&THRONE&&!isChamp(w)&&(OLDP||mnProof(F[w][1]))&&!(current.orig&&current.orig.k==='dg')?'<div class="next"><button type="button" class="btn" id="tothr">勝者で王者に挑む</button></div>':''}
  </div>
  ${false&&gloss.length?`<section class="card gloss" style="margin-top:12px"><h3>今日の登場人物・用語（Wikidataの説明文）</h3><dl>${gloss.map(([n,d,q])=>`<dt>${esc(n)}</dt><dd>${d?esc(d):'（説明文なし）'}<a href="https://www.wikidata.org/wiki/${q}" target="_blank" rel="noopener">${q} ↗</a></dd>`).join('')}</dl></section>`:''}
    <form class="repf" id="repf" hidden novalidate>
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
  </form>`;
  if(current.orig&&current.orig.k==='pref'){ const P=current.orig.p; let sent=false; ['tw','nshare','copy'].forEach(id=>{ const e=$('#'+id); if(e) e.addEventListener('click',()=>{ if(!sent){ sent=true; prefEv('sh',P); } }); }); }   // 1試合1回
  if(TDY){ const nb=document.createElement('nav'); nb.className='ringnext'; nb.setAttribute('aria-label','次の試合');
    nb.innerHTML=OLDP?'<button type="button" class="btn big" id="tofree">自由対戦で遊ぶ</button><button type="button" class="btn" id="topref">県を応援する</button>':'<button type="button" class="btn big" id="toscan">王者に挑む</button>'+(FREE?'<button type="button" class="btn" id="tofree">自由対戦で遊ぶ</button>':''); $('#ring').append(nb); }
  if($('#mychal')) $('#mychal').onclick=()=>{ const tg=w!==null?w:bi, sd=tg===ai?0:1; sel[sd]=tg; sel[1-sd]=null; renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const x=$('#in'+(1-sd)); if(x) x.focus({preventScroll:true}); },450); };
  if($('#nshare')) $('#nshare').onclick=e=>{ if(M&&!recMis){ cpGo(e.currentTarget,e.currentTarget.parentNode); return; } navigator.share({text:$('#share').textContent+'\n'+SHAREURL}).catch(()=>{}); };
  if($('#copy')) $('#copy').onclick=async e=>{ const t=$('#share').textContent+'\n'+SHAREURL; try{ await navigator.clipboard.writeText(t); e.target.textContent='コピーしました'; }catch(_){ const rg=document.createRange(); rg.selectNodeContents($('#share')); const s=getSelection(); s.removeAllRanges(); s.addRange(rg); e.target.textContent='選択しました'; } };
  // 次の相手：試合に出てきた記事のうち、収録していて対戦に出せるものを4つまで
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
  if($('#cont')) $('#cont').onclick=async()=>{ const keep=w; const side=keep===ai?0:1; sel[side]=keep; sel[1-side]=await rnd([keep]); renderPick(0); renderPick(1); updateFight(); startBattle(); };
  if(M&&!OLDP){ $('#thr').onclick=()=>{ const L=current.orig&&current.orig.live; if(L) L.go=M.res.result==='win'?'home':'again'; ringClose(); if(!L) $('#scan').scrollIntoView({block:'start'}); }; }
  else if(M){ $('#thr').onclick=()=>{ $('#throne').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const t=$('#chT'); if(t) t.focus({preventScroll:true}); },400); };
    }
  if($('#tofree')) $('#tofree').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); };
  if($('#tothr')) $('#tothr').onclick=()=>goThrone(F[w][1]);
  if($('#toscan')) $('#toscan').onclick=()=>$('#scan').scrollIntoView({block:'start'});
  if($('#topref')) $('#topref').onclick=()=>{ const p=$('#pref'); if(p) p.scrollIntoView({behavior:'smooth',block:'start'}); };
  if($('#tdback')) $('#tdback').onclick=()=>{ const c=$('#today .tdcal'); if(c) c.open=true; const t=c||$('#today'); t.scrollIntoView({block:'start'}); settleTo(t); };
  { const o=current.orig; if($('#toorig')&&o) $('#toorig').onclick=()=>o.k==='scan'||o.k==='watch'?$('#scan').scrollIntoView({block:'start'}):o.k==='fam'?openFam(o.key):o.k==='sp'?spOpen(o.id):openMine(); }
  if($('#bwcam')) $('#bwcam').onclick=()=>{ scAudio(); ringClose(); setTimeout(scSee,350); };
  if($('#todby')) $('#todby').onclick=()=>{ const d=$('#pref'); if(d) d.scrollIntoView({block:'start'}); };
  if($('#todg')) $('#todg').onclick=()=>{ const d=$('#dg'); if(!d) return; const m=d.closest('details'); if(m) m.open=true; d.scrollIntoView({block:'start'}); };
  if(current.orig&&current.orig.k==='pref'){ const O=current.orig;
    if($('#pwin')) $('#pwin').onclick=()=>prefBattle({a:ai,c:O.c,n:O.n+1});
    if($('#prev')) $('#prev').onclick=()=>prefBattle({b:bi,q:O.q,c:O.c,n:0,rev:F[ai][0],f:[...(O.f||[]),ai]});   // f：この相手に敗れた代表（仇討ちに二度は出さない）
    if($('#pnew')) $('#pnew').onclick=()=>prefBattle({}); }
  if($('#again')) $('#again').onclick=async()=>{ streak={idx:null,n:0}; sel[0]=await rnd([]); sel[1]=await rnd([sel[0]]); renderPick(0); renderPick(1); updateFight(); startBattle(); };
  if($('#back')) $('#back').onclick=()=>{ $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); };
  { const f=$('#repf'), msg=$('#res .fxmsg'), err=$('#rperr'), bad=$('#res .fxbad'); let st=null, t0=0;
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
      send({kind:rr==='fact'?'num':'bad',reason:rr,target:st.target,text:tx}); }); }
}

/* 初期表示：見本の対戦カード */
/* ---------- 王座戦 ---------- */
const API=(location.hostname.endsWith('github.io')?'https://hyakka-kenten-api.y-krn.workers.dev':HK_SITE);
let THRONE=null, CHOPT=new Set();
/* ---------- 仲間さがし ---------- */
const FAMK={p:n=>n+'の一門',c:n=>n+'が生んだもの',o:n=>n+'から名前をもらったもの',s:n=>/シリーズ$/.test(n)?n:n+'シリーズ',w:n=>n+'が戦った戦い'};
const FKIND={'親分召喚':'p','生みの親召喚':'c','本家召喚':'o','シリーズ召喚':'s','両陣営召喚':'w'};
let FAMNB=512, FEAT=[]; const FAMB={};
function famShard(key){ const k=fnv(key)%FAMNB; if(!FAMB[k]) FAMB[k]=fetch(HKD+'data/fam/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw 0; return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(()=>{ delete FAMB[k]; return {}; }); return FAMB[k]; }
async function famGet(key){ return (await famShard(key))[key]||null; }
function famKeys(i){ const out=[]; for(const m of F[i][7]||[]){ if(m[0]==='SUMMON'&&FKIND[m[1]]&&Array.isArray(m[7])) for(const t of m[7]) if(t[2]) out.push(FKIND[m[1]]+t[2]); } return [...new Set(out)]; }
const famChip=(g,big)=>`<button type="button" class="famchip${big?' big':''}" data-fam="${g.k}${esc(g.q)}">${esc(FAMK[g.k](g.n))}<b>${g.c}</b></button>`;
async function famFill(el){ const box=el.querySelector('.fams'); if(!box) return; const i=+box.dataset.fi; const keys=famKeys(i); if(!keys.length) return;
  const gs=(await Promise.all(keys.map(famGet))).filter(g=>g&&g.c>=2); if(!gs.length||!box.isConnected) return;
  box.innerHTML='<span class="fl">仲間</span>'+gs.map(g=>famChip(g)).join('');
  box.querySelectorAll('[data-fam]').forEach(b=>b.onclick=()=>openFam(b.dataset.fam,F[i][1])); }
const jpv=v=>v>=1e8?(Math.round(v/1e7)/10)+'億':v>=1e4?(Math.round(v/1e3)/10)+'万':v.toLocaleString('ja-JP');
async function openFam(key,cur){ const g=await famGet(key); const dlg=$('#famdlg'); if(!g||!dlg) return;
  dlg.innerHTML=`<div class="fhead"><div><div class="fk">仲間さがし</div><h3>${esc(FAMK[g.k](g.n))}</h3>${g.d?`<div class="fd">${esc(g.n)}：${esc(g.d)}</div>`:''}<div class="fc">${g.c}記事${g.c>g.m.length?`（よく読まれている${g.m.length}件を表示）`:'（よく読まれている順）'}</div>
  <div class="fsh"><a class="btn small" id="famtw" target="_blank" rel="noopener" href="https://x.com/intent/tweet?text=${encodeURIComponent(famText(g))}&url=${encodeURIComponent(famURL(key))}">Xに投稿</a>${navigator.share?'<button type="button" class="btn small" id="famshare">共有</button>':'<button type="button" class="btn small" id="famcopy">URLをコピー</button>'}</div></div><button type="button" class="btn small" id="famx" autofocus>閉じる</button></div>
  <ol class="flist">${g.m.map(m=>`<li${m[0]===cur?' class="cur"':''}><div class="fn"><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(m[0])}" target="_blank" rel="noopener">${esc(m[1])}</a>${m[2]?`<span class="fpv">年${jpv(m[2])}回</span>`:''}</div><div class="fb">${m[0]===champTitle()?'<span class="fch">王者（自由対戦には出せません）</span>':`<button type="button" class="btn small fa" data-t="${esc(m[0])}" data-n="${esc(m[1])}" data-s="0" aria-pressed="false">青コーナーへ</button><button type="button" class="btn small fbb" data-t="${esc(m[0])}" data-n="${esc(m[1])}" data-s="1" aria-pressed="false">赤コーナーへ</button>`}</div></li>`).join('')}</ol>
  <div class="fnote">Wikipedia（Wikidata）に書かれたつながりから見つけた仲間です。すべてを網羅しているわけではありません。</div>
  <div class="ffoot"><div class="fpair"><span class="pa"></span><span class="pv">vs</span><span class="pb"></span></div><div class="fgo">${FREE?'<button type="button" class="btn" id="famset">選んで閉じる</button>':''}<button type="button" class="btn big" id="famgo">この2つで対戦</button></div></div>`;
  // 選んでいる途中の組み合わせ（はじめは、いま自由対戦に入っている2記事）
  FP=[0,1].map(s=>sel[s]!==null&&sel[s]>=0&&!isChamp(sel[s])?{t:F[sel[s]][1],n:F[sel[s]][0]}:null);
  $('#famx').onclick=()=>dlg.close();
  if($('#famshare')) $('#famshare').onclick=()=>{ navigator.share({text:famText(g)+'\n'+famURL(key)}).catch(()=>{}); };
  if($('#famcopy')) $('#famcopy').onclick=async e=>{ try{ await navigator.clipboard.writeText(famURL(key)); e.target.textContent='コピーしました'; }catch(_){ e.target.textContent=famURL(key); } };
  dlg.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{ const s=+b.dataset.s, x={t:b.dataset.t,n:b.dataset.n};
    if(FP[1-s]&&FP[1-s].t===x.t) FP[1-s]=FP[s];   // 反対側に入っている記事なら、入れ替える
    FP[s]=x; famMark(); });
  if($('#famset')) $('#famset').onclick=()=>famApply(false); $('#famgo').onclick=()=>{ ORIG={k:'fam',key}; famApply(true); };
  famMark(); if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }
let FP=[null,null];
const famURL=key=>HK_SITE+'/?fam='+encodeURIComponent(key);
function famText(g){ const top=g.m.slice(0,3).map(m=>m[1]); return `【百科拳典 仲間さがし】${FAMK[g.k](g.n)}は${g.c}記事。${top.join('、')}${g.c>top.length?'…':''}
Wikipediaのつながりから見つけた仲間たち`; }
function famMark(){ const dlg=$('#famdlg'); if(!dlg) return;
  dlg.querySelectorAll('.flist li').forEach(li=>{ const b=li.querySelectorAll('[data-t]'); const t=b[0]?b[0].dataset.t:null;
    const a=!!(t&&FP[0]&&FP[0].t===t), r=!!(t&&FP[1]&&FP[1].t===t); li.classList.toggle('sa',a); li.classList.toggle('sb',r);
    b.forEach(x=>{ const on=+x.dataset.s===0?a:r; x.classList.toggle('on',on); x.setAttribute('aria-pressed',on); x.textContent=(+x.dataset.s===0?'青コーナー':'赤コーナー')+(on?'に決定':'へ'); }); });
  dlg.querySelector('.ffoot .pa').textContent='青コーナー：'+(FP[0]?FP[0].n:'未選択'); dlg.querySelector('.ffoot .pb').textContent='赤コーナー：'+(FP[1]?FP[1].n:'未選択');
  $('#famgo').disabled=!(FP[0]&&FP[1]); }
async function famApply(go){ const dlg=$('#famdlg');
  for(const s of [0,1]) if(FP[s]){ const i=await loadTitle(FP[s].t); if(i>=0) sel[s]=i; }
  if(dlg.open) dlg.close(); renderPick(0); renderPick(1); updateFight(); await fixChamp();
  if(go&&sel[0]!==null&&sel[1]!==null) startBattle(); else $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); ORIG=null; }
/* ---------- あなたの代表戦（入力はこの端末の中だけで使う） ---------- */
const MINE_K='hk_mine';
const mineLoad=()=>{ try{ return JSON.parse(localStorage.getItem(MINE_K)||'null'); }catch(_){ return null; } };
const mineSave=o=>{ try{ if(o) localStorage.setItem(MINE_K,JSON.stringify(o)); else localStorage.removeItem(MINE_K); }catch(_){} };
function todayJ(){ const d=new Date(Date.now()+9*3600e3); return {m:d.getUTCMonth()+1,d:d.getUTCDate()}; }
async function mineFind(v){ v=String(v||'').trim(); if(!v) return null; if(await inData(v)) return v;
  try{ const c=await suggest(v,null); return c[0]||null; }catch(_){ return null; } }
// 誕生日・出身地・同い年は、百科拳典に置いた索引（tools/build_bd.py で作る）から探す。外には問い合わせない
const gzj=u=>fetch(u).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); });
const BDF={}; const bdFile=p=>BDF[p]||(BDF[p]=gzj(HKD+'data/bd/'+p+'.json.gz?v='+VER).catch(e=>{ delete BDF[p]; throw e; }));
let BDM=null; const bdMeta=()=>BDM||(BDM=fetch(HKD+'data/bd/meta.json?v='+VER).then(r=>{ if(!r.ok) throw new Error(r.status); return r.json(); }).catch(e=>{ BDM=null; throw e; }));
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
function openMine(){ const dlg=$('#famdlg'); if(!dlg) return; const sv=mineLoad(); const o=sv||MINE_LAST||{}; const td=todayJ();
  const opt=(n,cur)=>Array.from({length:n},(_,k)=>`<option value="${k+1}"${+cur===k+1?' selected':''}>${k+1}</option>`).join('');
  dlg.setAttribute('aria-label','あなたの代表戦');
  dlg.innerHTML=`<div class="fhead"><div><h3>あなたの代表戦</h3></div><button type="button" class="btn small" id="famx" autofocus>閉じる</button></div>
  <form class="mform" id="mform">
    <div class="mtip">あなたにゆかりのある記事を、代表として戦わせます。入れたい項目だけで大丈夫です。</div>
    <label>誕生日</label><div class="mrow"><select id="mm" aria-label="誕生日の月"><option value="">－</option>${opt(12,o.m)}</select>月<select id="md" aria-label="誕生日の日"><option value="">－</option>${opt(31,o.d)}</select>日</div>
    <label for="my">生まれた年</label><div class="mrow"><input id="my" type="number" inputmode="numeric" min="1900" max="${new Date().getFullYear()}" placeholder="例：1990" value="${esc(o.y||'')}">年</div>
    <label for="mp">出身地</label><input id="mp" type="text" placeholder="例：札幌市" value="${esc(o.p||'')}" autocomplete="off">
    <label class="mkeep"><input type="checkbox" id="mkeep"${sv?' checked':''}>この端末に入力を覚えておく</label>
    <div class="mgo"><button type="submit" class="btn big" id="mfind">代表を探す</button></div><div class="mgo"><button type="button" class="btn small" id="mclr">入力を消す</button></div>
  </form>
  <div class="mst" id="mst"></div>
  <div id="mres" hidden></div>
  <div class="fnote">入力は記事を探すためだけに使い、百科拳典のサーバーには送りません。出身地が一覧にないときだけ、日本語版Wikipediaで探します。誕生日・生まれた年・出身地は、百科拳典に置いた一覧（Wikidataの生年月日・出生地と、1年間の閲覧数から作成）からこの端末の中で探します。</div>`;
  $('#famx').onclick=()=>dlg.close();
  const notCh=x=>x.t===champTitle();   // いまの王者は自由対戦に出せない（開いたあとに王座の情報が届くこともあるので、毎回たしかめる）
  let seq=0, ST=null;
  function cur(){ return {m:$('#mm').value,d:$('#md').value,y:$('#my').value.trim(),p:$('#mp').value.trim(),f:''}; }
  function keep(){ const v=cur(); mineSave($('#mkeep').checked&&(v.m||v.d||v.y||v.p||v.f)?v:null); }
  const bsub=x=>typeof x.y==='number'?ysJ(x.y)+'生まれ':'';
  function shareText(){ const r=ST.reps[ST.pick], why=$('#mwhy')&&$('#mwhy').checked;
    return fitPost(`【百科拳典】私の代表は${r.x.n}${why?'（'+MB[r.k].why(ST.v)+'）':''}。${+ST.v.m===td.m&&+ST.v.d===td.d?'同じ':'きょう'}${td.m}月${td.d}日生まれの${ST.opp.n}と対決！ あなたの代表は？`)+'\n'+DISC; }
  function draw(){ const {reps,pick,v,groups}=ST; const box=$('#mres');
    if(!reps.length){ box.innerHTML=''; return; }
    const r=reps[pick], opp=ST.opp; const sumL=[v.m&&v.d?v.m+'月'+v.d+'日':'',v.y?v.y+'年':'',v.p,v.f].filter(Boolean).join('・');
    box.innerHTML=`<div class="msum"><span>${esc(sumL)}</span><button type="button" class="btn small" id="medit">条件を変える</button></div>
    <div class="mcard">
      ${reps.length>1?`<div class="mpick" role="group" aria-label="代表を選ぶ">${reps.map((x,k)=>`<button type="button" data-k="${k}" aria-pressed="${k===pick}">${esc(MB[x.k].lab)}</button>`).join('')}</div>`:''}
      <div class="mduel"><div class="ma"><small>あなたの代表・${esc(MB[r.k].lab)}</small><b>${esc(r.x.n)}</b><small>${esc(bsub(r.x))}</small></div><span class="mvx">vs</span>
        <div class="mb"><small>${+v.m===td.m&&+v.d===td.d?'もう一人の':'きょう'}${td.m}月${td.d}日生まれ</small>${opp?`<b>${esc(opp.n)}</b><small>${esc(bsub(opp))}</small>${ST.opps.length>1?'<button type="button" class="mlink" id="mopp">相手を変える</button>':''}`:'<small>読み込めませんでした</small>'}</div></div>
      <div class="mact"><button type="button" class="btn big" id="mrepgo"${opp?'':' disabled'}>この対戦を見る</button></div><div class="mact"><button type="button" class="btn small" id="mshr" aria-expanded="false"${opp?'':' disabled'}>共有</button></div>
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
    const upd=()=>{ const t=shareText(); $('#mpv').textContent=t+'\n'+HK_SITE+'/?me=1'; $('#mtw').href='https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(HK_SITE+'/?me=1'); };
    $('#mshr').onclick=()=>{ const p=$('#mshp'); p.hidden=!p.hidden; $('#mshr').setAttribute('aria-expanded',!p.hidden); if(!p.hidden) upd(); };
    $('#mwhy').onchange=upd;
    $('#mrepgo').onclick=()=>{ if(!opp) return; const c=[r.x,opp].find(x=>notCh(x));   // 開いている間に王座が替わっていたら、探し直して知らせる
      if(c){ run().then(()=>{ const m=$('#mst'); m.textContent='「'+c.n+'」はいま王者になったので、自由対戦に出せません。王座戦で挑めます'; }); return; }
      FP=[{t:r.x.t,n:r.x.n},{t:opp.t,n:opp.n}]; ORIG={k:'mine'}; famApply(true); }; }
  async function run(){ const my=++seq; const v=cur(); keep(); MINE_LAST=v;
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
  if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; if(sv||MINE_LAST) run(); }
function mineInit(){ const b=$('#mineopen'); if(b) b.onclick=openMine; if(new URLSearchParams(location.search).has('me')) openMine(); if(new URLSearchParams(location.search).has('hall')) openHall();
  const dlg=$('#famdlg'); if(dlg) dlg.addEventListener('close',()=>dlg.setAttribute('aria-label','仲間さがし')); }
/* ---------- 今日の一戦 ---------- */
var TODAYF=null, TD=null, THOPEN=false, ORIG=null, MINE_LAST=null;
const TD_K='hk_today';
const TDON=()=>!!OLDP||LAND==='today', TDX={};   // TDX：過ぎた日の一戦を、共有URLから観たときの予想（連続の日数などには数えないので、残さない）
const tdRaw=k=>{ try{ const o=JSON.parse(localStorage.getItem(k)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const tdLoad=()=>({...TDX,...tdRaw(TD_K)});
const BW_K='hk-watch', tdAll=()=>{ const a=tdRaw(TD_K), b=tdRaw(BW_K), o={...a}; for(const d in b) if(b[d]&&b[d].done) o[d]=a[d]&&a[d].done&&(a[d].hit||!b[d].hit)?a[d]:b[d]; return o; };   // 今日の一戦と本日の大物の予想を、1日1つにまとめる
const tdSave=(o,k=TD_K)=>{ try{ if(k===TD_K&&TD&&TD.old){ if(o[TD.day]) TDX[TD.day]=o[TD.day]; return; } const ks=Object.keys(o).sort(); while(ks.length>60) delete o[ks.shift()]; localStorage.setItem(k,JSON.stringify(o)); }catch(_){} };
const jstDay=(off=0)=>new Date(Date.now()+9*3600e3-off*864e5).toISOString().slice(0,10);
const mdJ=d=>(+d.slice(5,7))+'月'+(+d.slice(8,10))+'日';
function tdDays(o){ let n=0; for(let k=0;k<400;k++){ const x=o[jstDay(k)]; if(x&&x.done) n++; else if(k===0) continue; else break; } return n; }   /* 今日の一戦を見た日の連続日数（今日まだなら昨日まで） */
function tdStreak(o){ let n=0; for(let k=0;k<400;k++){ const x=o[jstDay(k)]; if(x&&x.hit) n++; else if(k===0&&!(x&&x.done)) continue; else break; } return n; }
// 組み合わせ：日付から決める。人気の記事（POPULAR）と、収録記事からランダムに選んだ記事
let NRP=null; function norandGet(){ return NRP||(NRP=fetch(HKD+'data/norand.json?v='+VER).then(r=>r.ok?r.json():[]).catch(()=>{ NRP=null; return []; })); }
let HOLDS=null; function holdsGet(){ return HOLDS||(HOLDS=API?fetch(API+'/api/holds').then(r=>r.ok?r.json():{}).then(o=>Array.isArray(o.titles)?o.titles:[]).catch(()=>[]):Promise.resolve([])); }
async function todaySaved(day){ if(!API||day>jstDay()) return null;
  try{ const j=await fetch(API+'/api/today?d='+day).then(r=>r.ok?r.json():null); if(!j||!j.a||!j.b) return null;
    const one=async x=>{ const i=await loadTitle(x.title||x.name).catch(()=>-1); return i>=0&&(x.title?F[i][1]===x.title:F[i][0]===x.name)?i:-1; };   /* 記事名がない古い記録は、表示名が同じときだけ使う */
    const a=await one(j.a), b=await one(j.b); return a>=0&&b>=0&&a!==b?{day,a,b}:null; }catch(_){ return null; } }
async function todayPair(day){ const sv=await todaySaved(day); if(sv) return sv; const nr=await Promise.all([norandGet(),holdsGet()]).then(([a,h])=>new Set([...a,...h]));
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
async function todayInit(){ const box=$('#today'); if(!box||!TDON()) return; if(!POPULAR.length){ box.hidden=true; return; } if(!OLDP) $('#scan').before(box); box.hidden=false; const now=jstDay(), qd=LAND==='today'?TDD:'', day=/^20\d\d-\d\d-\d\d$/.test(qd)&&qd<now&&!isNaN(Date.parse(qd))?qd:now;
  try{ TD=await todayPair(day); }catch(_){ TD=null; } if(!TD){ box.hidden=true; return; } TD.old=day!==now&&!(tdRaw(TD_K)[day]||{}).done; box.classList.remove('tdload'); todayDraw();
  if(LAND==='today') box.scrollIntoView({behavior:OLDP?'smooth':'auto',block:'start'}); }
const TITLES=[[30,'生ける出典'],[14,'歩く百科事典'],[7,'百科の予言者'],[3,'目利き']];   // 連続的中の日数と称号
const tdTitle=n=>(TITLES.find(t=>n>=t[0])||[])[1]||'';
// 的中の記録は、ボクサーの戦績表にならう（当たり○・外れ●・予想なしの観戦は□・来なかった日は「－」）。格付けは今月の当たりの数で決まる
const KANJI=n=>{ const d='〇一二三四五六七八九'; if(n<10) return d[n]; if(n<20) return '十'+(n%10?d[n%10]:''); return d[Math.floor(n/10)]+'十'+(n%10?d[n%10]:''); };
const MON=['','一','二','三','四','五','六','七','八','九','十','十一','十二'];
const BANZUKE=[[27,'世界王者'],[24,'世界ランカー'],[21,'東洋太平洋王者'],[18,'日本王者'],[15,'日本ランカー'],[12,'A級ボクサー'],[9,'B級ボクサー'],[6,'C級ボクサー'],[3,'プロテスト合格'],[0,'練習生']];
const TDH={};   // 今日の一戦の記事の、ひとこと説明（記事名 → 文）
async function tdHint(i,sel){ const t=F[i][1]; let h=TDH[t];
  if(!h){ try{ const d=await fetch('https://ja.wikipedia.org/api/rest_v1/page/summary/'+encodeURIComponent(t.replace(/ /g,'_')),{headers:{'Api-User-Agent':'hyakka-kenten (+https://github.com/y-krn)'}}).then(r=>r.ok?r.json():null); if(!d) return;
      h=(d.description||'').trim();   // 短い説明（Wikidata）。なければ記事の冒頭の一文（日本語版Wikipedia・CC BY-SA 4.0。記事へのリンクとページ下の注記で出どころを示す）
      if(!h&&d.extract){ h=d.extract.replace(/（[^（）]*）|\([^()]*\)/g,'').split('。')[0]; h=h.replace(/^.{1,40}?(とは|は)、/,''); }
      h=h.trim(); if(!h) return; if(h.length>42) h=h.slice(0,40)+'…'; TDH[t]=h; }catch(_){ return; } }
  const e=$(sel); if(e) e.innerHTML='<a href="https://ja.wikipedia.org/wiki/'+encodeURIComponent(t.replace(/ /g,'_'))+'" target="_blank" rel="noopener">'+esc(h)+'</a>'; }
function tdCal(o){ const now=jstDay(), y=+now.slice(0,4), m=+now.slice(5,7), today=+now.slice(8,10), days=new Date(Date.UTC(y,m,0)).getUTCDate();
  let W=0,L=0,K=0,Y=0; const first=Object.keys(o).filter(k=>k.slice(0,7)===now.slice(0,7)&&o[k].done).sort()[0]; const d0=first?+first.slice(8,10):today;
  const cells=[]; for(let d=1;d<=days;d++){ const k=now.slice(0,8)+String(d).padStart(2,'0'), x=o[k];
    let mk='', c='';
    if(x&&x.done){ if(x.p===null||x.p===undefined){ mk='□'; c='kk'; K++; } else if(x.hit){ mk='○'; c='w'; W++; } else { mk='●'; c='l'; L++; } }
    else if(d<today&&d>=d0){ mk='－'; c='y'; Y++; }   // 初めて来た日より前は数えない
    cells.push(`<div class="hd${d===today?' now':''}"><span class="dn">${d}</span><span class="mk ${c}">${mk}</span></div>`); }
  const rank=(BANZUKE.find(b=>W>=b[0])||[])[1];
  const kachi=W>L&&W+L>=8;
  return `<details class="tdcal"><summary>戦績表　${m}月 ${W}勝${L}敗・${rank}</summary><div class="hoshi">
    <div class="hh"><div class="ht">百科拳典 予想戦績<br><b>${m}月</b></div><div class="hr">今月の格付け<b>${rank}</b></div></div>
    <div class="hg">${cells.join('')}</div>
    <div class="hf"><b>${W}勝${L}敗</b>${kachi?'<em class="belt">好調</em>':''}${Y?`<span>欠場 ${Y}</span>`:''}${K?`<span>観戦のみ ${K}</span>`:''}</div>
    <div class="hk">○当たり　●外れ　□予想なしで観戦　－欠場（来なかった日）　格付けは今月の当たりの数で上がります</div></div></details>`; }
let TMR=null;   // 当てた人だけに見せる、明日の人気の記事
async function tdTomorrow(){ if(TMR) return TMR; const d=jstDay(-1); try{ const x=await todayPair(d); TMR=x?{day:d,a:F[x.a][0]}:null; }catch(_){ TMR=null; } return TMR; }
function todayDraw(){ const box=$('#today'); if(!box||!TD) return; const {day,a,b}=TD; const o=tdLoad(), me=o[day]||{};
  const kind=i=>{ const c=(GEN[i]||{}).c||''; return c==='ヒト'?'人物':c; }; const cats=i=>((GEN[i]||{}).cc||[]).slice(0,2).join('・'); const nm=i=>F[i][0];
  let act;
  if(me.done){ const w=me.w; const res=w===null?'引き分け':esc(w===0?nm(a):nm(b))+'の勝ち';
    const st=TD.day===jstDay()?tdStreak(tdAll()):0;
    const ttl=me.hit?tdTitle(st):'';
    act=`<div class="tdres">結果：${res}${me.p!==undefined&&me.p!==null?`<br>あなたの予想は<b class="${me.hit?'hit':''}">${me.hit?'当たり！':'外れ'}</b>${me.hit&&st>1?`（${st}日連続）`:''}`:''}${ttl?`<br><span class="tdttl">称号「${esc(ttl)}」</span>`:''}</div>
      ${tdDays(tdAll())>1&&TD.day===jstDay()?`<div class="tddays"><b>${tdDays(tdAll())}</b>日連続で観戦中</div>`:''}${OLDP?'<div class="tdtmr" id="tdtmr">明日の一戦を少しだけ…</div>':''}
      <div class="tdrow"><button type="button" class="btn small" id="tdre">もう一度見る</button><a class="btn small" id="tdsh" target="_blank" rel="noopener">Xで共有</a></div>`; }
  else if(me.p===0||me.p===1||me.p===null) act=`<div class="tdrow">あなたの予想：<b>${me.p===null?'なし':esc(me.p===0?nm(a):nm(b))}</b><button type="button" class="btn" id="tdgo">観戦する</button></div>`;
  else act=`<div class="tdq">どっちが勝つ？</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${esc(nm(a))}</button><button type="button" class="btn pb" data-p="1">${esc(nm(b))}</button></div><div class="tdrow"><button type="button" class="mlink" id="tdno">予想せずに観戦する</button></div>`;
  box.innerHTML=`<div class="sechead"><h2>今日の一戦</h2><span>${mdJ(day)}の対戦</span></div>
    <div class="tdvs"><div class="tA"><b>${esc(nm(a))}</b>${pwTx(a)}<small class="tdk" id="tdka">${esc(TDH[F[a][1]]||kind(a)||cats(a))}</small></div><span class="tvx">vs</span><div class="tB"><b>${esc(nm(b))}</b>${pwTx(b)}<small class="tdk" id="tdkb">${esc(TDH[F[b][1]]||kind(b)||cats(b))}</small></div></div>${act}${OLDP&&Object.values(o).some(x=>x&&x.done)?tdCal(o):''}`;
  tdHint(a,'#tdka'); tdHint(b,'#tdkb');
  if($('#tdtmr')) tdTomorrow().then(x=>{ const e=$('#tdtmr'); if(!e) return; e.innerHTML=x?`${me.hit?'当てたあなたに、':''}明日の一戦を少しだけ：<b>${esc(x.a)}</b> が登場予定。相手は0時に発表`:''; if(!x) e.remove(); });
  box.hidden=false;
  const go=()=>{ if(isChamp(a)||isChamp(b)){ todayDraw(); return; } TODAYF={day}; startBattle([a,b]); };
  box.querySelectorAll('[data-p]').forEach(x=>x.onclick=()=>{ const o=tdLoad(); o[day]={p:+x.dataset.p}; tdSave(o); todayDraw(); go(); });
  if($('#tdno')) $('#tdno').onclick=()=>{ const o=tdLoad(); o[day]={p:null}; tdSave(o); todayDraw(); go(); };
  if($('#tdgo')) $('#tdgo').onclick=go;
  if($('#tdre')) $('#tdre').onclick=go;
  if($('#tdsh')) $('#tdsh').href=tdShareURL(day,a,b,me,o); }
/* 今日の一戦の共有（Wordle型）：ここ7日の当たり外れを絵文字の列にし、勝った記事は書かない（ネタばれにしない）。
   🟩当たり 🟥外れ ⬜予想なしで観戦 ⬛来なかった日（初めて来た日より前は並べない）。記事名は最後に置き、長いときは記事名から切る */
function tdGrid(o){ const first=Object.keys(o).filter(k=>o[k]&&o[k].done).sort()[0]; if(!first) return ''; let s='';
  for(let k=6;k>=0;k--){ const d=jstDay(k); if(d<first) continue; const x=o[d]; s+=x&&x.done?(x.p===null||x.p===undefined?'⬜':x.hit?'🟩':'🟥'):(k===0?'':'⬛'); } return s; }
function tdShareURL(day,a,b,me,o){ const st=day===jstDay()?tdStreak(tdAll()):0, md=(+day.slice(5,7))+'/'+(+day.slice(8,10));
  const mon=day.slice(0,7); let W=0,L=0; for(const [k,x] of Object.entries(o)) if(k.slice(0,7)===mon&&x&&x.done&&x.p!==null&&x.p!==undefined) (x.hit?W++:L++);
  const pr=me.p===null||me.p===undefined?'予想なしで観戦':'予想 '+(me.hit?'当たり🎯'+(st>1?'（'+st+'日連続）':''):'外れ');
  const t=tdWithQuote(`百科拳典 今日の一戦 ${md}\n${tdGrid(o)}\n${pr}・${+day.slice(5,7)}月 ${W}勝${L}敗\n${F[a][0]} vs ${F[b][0]}`,me.q)+'\n'+DISC;
  return 'https://x.com/intent/tweet?text='+encodeURIComponent(t)+'&url='+encodeURIComponent(HK_SITE+'/?today=1&d='+day); }
/* 名場面：決着の手番より前で、いちばん効いた一手の実況（「（…）」の前置きと、構えで軽減した後書きは省く） */
function tdQuote(r){ const c=[]; for(const l of (r&&r.log)||[]){ if(!l||!l.s||!l.mv||l.kai||l.side<0||l.t>=r.tick) continue;
    const s=l.s.replace(/^（[^）]*）/,'').replace(/\s*[^\s。！]*の構えで\d+軽減。?\s*$/,'').replace(/^[^【]{1,40}?の【(.+?)】！\s*/,'【$1】').trim(); if(s&&!c.some(x=>x[1]===s)) c.push([l.d||0,s]); }
  return c.sort((x,y)=>y[0]-x[0]).slice(0,5).map(x=>x[1]); }
/* 候補（効いた順）のうち、まるごと入る一文を選ぶ。入らなければ一番の候補を句読点で切る。それも短すぎれば付けない */
function tdWithQuote(base,q){ const room=280-24-xlen(DISC)-1; const L=Array.isArray(q)?q:(q?[q]:[]); if(!L.length||xlen(base)>=room) return fitPost(base); const left=room-xlen(base)-xlen('\n「」'); if(left<24) return base;
  let s=L.find(x=>xlen(x)<=left);
  if(!s){ let o=''; for(const c of L[0]){ if(xlen(o+c)>left-2) break; o+=c; } const k=Math.max(o.lastIndexOf('、'),o.lastIndexOf('！'),o.lastIndexOf('。')); if(k<10) return base; s=o.slice(0,k)+'…'; }
  return base+'\n「'+s+'」'; }
function todayDone(cur){ if(!TD||!cur.today||cur.today.day!==TD.day) return; setTimeout(()=>{ try{ const e=$('#dh'); if(e&&e.dataset.ok) dhDraw(); }catch(_){} },0); const o=tdLoad(), me=o[TD.day]||{p:null}; const w=cur.an.r.w;
  if(!Array.isArray(me.q)){ const q=tdQuote(cur.an.r); if(q.length){ me.q=q; o[TD.day]=me; tdSave(o); } }
  const wi=w===null?null:(w===TD.a?0:1); if(!me.done){ me.done=1; me.w=wi; me.hit=me.p!==null&&me.p!==undefined&&me.p===wi; o[TD.day]=me; tdSave(o); }
  todayDraw();
  const res=$('#res'); if(res&&me.p!==null&&me.p!==undefined){ const st=TD.old?0:tdStreak(tdAll()); const n=document.createElement('div'); n.className='tdnote';
    n.textContent='今日の一戦の予想は'+(me.hit?'当たり！'+(st>1?'（'+(tdTitle(st)?'称号「'+tdTitle(st)+'」・':'')+st+'日連続）':''):'外れでした'); (res.querySelector('.result')||res).prepend(n); const sh=document.createElement('p'); sh.className='tdnsh'; sh.innerHTML='<a class="btn small" target="_blank" rel="noopener" href="'+tdShareURL(TD.day,TD.a,TD.b,me,o)+'">予想を共有</a>'; n.after(sh); } }
function sgClose(except){ document.querySelectorAll('ul.sg:not([hidden]),ul.msug:not([hidden])').forEach(ul=>{ if(except&&ul.parentElement.contains(except)) return; ul.hidden=true; const i=ul.parentElement.querySelector('input'); if(i) i.setAttribute('aria-expanded','false'); }); }
addEventListener('scroll',()=>{ document.querySelectorAll('ul.sg:not([hidden])').forEach(ul=>{ const i=ul.parentElement.querySelector('input'); if(!i) return; const r=i.getBoundingClientRect(); if(r.bottom<0||r.top>innerHeight) sgClose(); }); },{passive:true});
document.addEventListener('pointerdown',e=>{ if(!e.target.closest('.sgw')) sgClose(); },true);
async function famToday(){ try{ const d=await fetch(HKD+'data/fam/featured.json?v='+VER).then(r=>r.json()); FAMNB=d.nb||512; FEAT=d.featured||[]; }catch(_){ return; }
  const z=$('#zukan'); if(z&&FEAT.length){ const day=Math.floor((Date.now()+9*3600e3)/86400e3); const pickF=n=>FEAT[(n%FEAT.length+FEAT.length)%FEAT.length];
    let k=hash('fam'+day), other=false; const draw=()=>{ const f=pickF(k); const g={k:f[0][0],q:f[0].slice(1),n:f[1],c:f[2]};
      z.querySelector('.today').innerHTML=`<button type="button" class="famcard" data-fam="${g.k}${esc(g.q)}"><small>${other?'こんな一門も':'今日の一門'}</small><b>${esc(FAMK[g.k](g.n))}</b><span>${g.c}記事 ›</span></button>`; z.querySelector('[data-fam]').onclick=()=>openFam(f[0]); };
    z.innerHTML=`<h3>仲間さがし</h3><p class="fsub">Wikipediaのつながりから、意外な仲間を探す</p><div class="today"></div><div class="frow"><button type="button" class="flink" id="famrnd">ほかの一門を見る</button></div>`;
    z.hidden=false; draw(); $('#famrnd').onclick=()=>{ k=Math.floor(Math.random()*1e9); other=true; draw(); }; }
  const dlg=$('#famdlg'); if(dlg) dlg.addEventListener('click',e=>{ if(e.target===dlg) dlg.close(); });
  const q=new URLSearchParams(location.search).get('fam'); if(q&&/^[pcosw]Q\d+$/.test(q)) openFam(q); }
const DISC='※Wikipediaの記述をもとにした架空の試合です。実在の国・団体・人物の優劣を示すものではありません';
// Xの文字数（日本語などは2、英数字は1。URLは23として数える）に収まるよう、本文を切り詰める
const xlen=s=>[...s].reduce((n,c)=>n+(c.codePointAt(0)<0x1100?1:2),0);
function fitPost(s){ const room=280-24-xlen(DISC)-1; if(xlen(s)<=room) return s; let o=''; for(const c of s){ if(xlen(o+c)>room-2) break; o+=c; } return o+'…'; }
// みんなの対戦数。自由対戦は1戦ごとに送らず、この端末で数えておいて、数分おきとページを離れるときにまとめて送る
var ALL=null; const PEND_KEY='hk-plays';
function pend(){ try{ return Math.max(0,parseInt(localStorage.getItem(PEND_KEY)||'0',10)||0); }catch(_){ return 0; } }
function setPend(n){ try{ localStorage.setItem(PEND_KEY,String(Math.max(0,n))); }catch(_){} }
const PENDK_KEY='hk-plays-k';
function pendK(){ try{ const o=JSON.parse(localStorage.getItem(PENDK_KEY)||'{}'); return o&&typeof o==='object'?o:{}; }catch(_){ return {}; } }
function setPendK(o){ try{ localStorage.setItem(PENDK_KEY,JSON.stringify(o)); }catch(_){} }
const PRES_KEY='hk-pres';   // 送る前の試合結果 [勝った記事, 負けた記事, 応援した県]
function presGet(){ try{ const a=JSON.parse(localStorage.getItem(PRES_KEY)||'[]'); return Array.isArray(a)?a:[]; }catch(_){ return []; } }
function presSet(a){ try{ localStorage.setItem(PRES_KEY,JSON.stringify(a.slice(-30))); }catch(_){} }
function presAdd(){ try{ const c=current; if(!c||!c.an||!c.an.r) return; const w=c.an.r.w, p=c.orig&&c.orig.k==='pref'?c.orig.p:'';
  if(w===null){ if(p) presSet([...presGet(),['','',p]]); return; }
  presSet([...presGet(),[F[w][1],F[w===c.ai?c.bi:c.ai][1],p]]); }catch(_){} }
function prefRefresh(){ if(!API) return; flushPlays(false); const go=()=>{ derbyFetch(true); PBD={t:Date.now(),p:fetch(API+'/api/pref?t='+Date.now()).then(r=>r.ok?r.json():null).catch(()=>null)}; PBD.p.then(j=>{ if(j) PBDJ=j; }); prefDraw(); }; setTimeout(go,1500); setTimeout(go,6000); }   /* 送った結果の書き込みが遅れたときのため、少しあとにもう一度 */
let FL1=false;   // その回の最初の1試合は、すぐ送る（𝕏などのアプリの中のブラウザは、閉じたときに送れないことがあるため）
function addPlay(){ if(current&&current.orig&&(current.orig.k==='dg'||current.orig.live)) return; if(!FL1){ FL1=true; setTimeout(()=>flushPlays(false),1500); } presAdd(); if(current&&current.orig&&current.orig.k==='pref'){ if(current.orig.derby) derbyDone(current); setTimeout(prefRefresh,0); } setPend(pend()+1); { const c=current||{}, O=c.orig||{}, k=c.today?'t':O.k==='pref'?(O.derby?'y':'p'):({mine:'m',fam:'f',dh:'h',watch:'w'})[O.k]||''; if(k){ const o=pendK(); o[k]=(o[k]||0)+1; setPendK(o); } } if(ALL){ ALL.plays++; renderRec(); } }
function setAll(d){ if(d&&d.count){ ALL={plays:d.count.plays+pend(),throne:d.count.throne}; renderRec(); } }
/* 王座戦の挑戦に添える、端末の種類（スマホか）と来た元の種類。計測なしの端末では添えない */
function statTag(){ if(NOSTAT) return {}; let s='other', mob=0; try{ s=sessionStorage.getItem('hk-src')||'other'; }catch(_){} try{ mob=matchMedia('(pointer: coarse)').matches?1:0; }catch(_){} return {s,mob}; }
function flushPlays(beacon){ const n=Math.min(30,pend()); if(!n||!API||NOSTAT) return; const o=pendK(), k={}; let left=n; for(const x of ['t','m','f','d','p','y','h','w']){ const v=Math.min(left,Math.max(0,o[x]|0)); if(v){ k[x]=v; left-=v; } }
  const pr=presGet().slice(0,n), today=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
  let dn={d:today,n:0}; try{ const x=JSON.parse(localStorage.getItem('hk-dayn')||'null'); if(x&&x.d===today) dn=x; }catch(_){}
  const rs=[1,2,4,10].filter(v=>dn.n<v&&dn.n+n>=v), mob=(()=>{ try{ return matchMedia('(pointer: coarse)').matches?1:0; }catch(_){ return 0; } })();
  let src='other'; try{ src=sessionStorage.getItem('hk-src')||'other'; }catch(_){}
  const body=JSON.stringify({n,k,r:pr,client:clientId(),rs,mob,s:src}); let ok=false;
  try{ if(beacon&&navigator.sendBeacon) ok=navigator.sendBeacon(API+'/api/plays',new Blob([body],{type:'text/plain'}));
    else { fetch(API+'/api/plays',{method:'POST',headers:{'Content-Type':'text/plain'},body,keepalive:true}).catch(()=>{}); ok=true; } }catch(_){}
  if(ok){ try{ localStorage.setItem('hk-dayn',JSON.stringify({d:today,n:dn.n+n})); }catch(_){} presSet(presGet().slice(pr.length)); setPend(pend()-n); const o2=pendK(); for(const x in k) o2[x]=Math.max(0,(o2[x]|0)-k[x]); setPendK(o2); } }
setInterval(()=>flushPlays(false),120000);
addEventListener('visibilitychange',()=>{ if(document.visibilityState==='hidden') flushPlays(true); });
addEventListener('pagehide',()=>flushPlays(true));   // 画面を閉じたときも（送った分は差し引くので、二重には数えない）
addEventListener('pagehide',()=>flushPlays(true));
// ブラウザごとの番号（個人を表すものではない乱数。挑戦回数の上限を、同じ回線の他人と分けて数えるためだけに使う）
/* 来た元の印（?via=yt など。英小文字・数字・ハイフンで20字まで）。読み込んだときに一度だけ読み、アドレスからは消す */
const VIA=(()=>{ try{ const v=(new URLSearchParams(location.search).get('via')||'').toLowerCase(); return /^[a-z0-9-]{1,20}$/.test(v)?v:''; }catch(_){ return ''; } })();
/* 枠の中で開かれているとき、枠を置いたサイトの名前 */
function frHost(){ try{ if(window.top===window) return ''; const a=location.ancestorOrigins, h=a&&a.length?new URL(a[a.length-1]).hostname.toLowerCase():''; return h===location.hostname?'':h; }catch(_){ return ''; } }
/* 来た元の種類（このタブで最初に開いたときの来た元。対戦数を送るときに使う。タブを閉じると消える） */
try{ if(!sessionStorage.getItem('hk-src')){ let h=''; try{ h=document.referrer?new URL(document.referrer).hostname.toLowerCase():''; }catch(_){} if(h===location.hostname) h=''; if(!h) h=frHost();
  sessionStorage.setItem('hk-src',window.HK_ORIGIN||/(^|\.)plicy\.net$/.test(h)?'plicy':/(^|\.)waiwai\.town$/.test(h)?'waiwai':/^(tsukuge|gameyard|aipicks|tsukutta|protopedia)$/.test(VIA)?VIA:/(^|\.)tsukuge\.com$/.test(h)?'tsukuge':/(^|\.)play-game-yard\.com$/.test(h)?'gameyard':/(^|\.)aipicks\.jp$/.test(h)?'aipicks':/(^|\.)tsukutta\.app$/.test(h)?'tsukutta':/(^|\.)protopedia\.net$/.test(h)?'protopedia':/^yt(-|$)/.test(VIA)||/(^|\.)(youtube\.com|youtu\.be)$|^com\.google\.android\.youtube$/.test(h)?'yt':!h?'direct':/freegame-mugen\.jp$/.test(h)?'mugen':/(^|\.)(t\.co|x\.com|twitter\.com)$|^com\.twitter\.android$/.test(h)?'x':/(google|bing|yahoo|duckduckgo)\./.test(h)?'search':'other'); } }catch(_){}
// 名場面：実況の行に点を付けて、いちばん点の高い1行（同じ点なら早い行）。t は共有にそのまま使う形、s は縮めた形
//   その試合でしか出ない中身（第三の記事の名前・数字）がある行を優先し、決まり文句の審判員の一言は、ほかにないときだけ使う
function scenes(r,ai,bi){ const L=[], nm=[F[ai][0],F[bi][0]], third=[...new Set(((r&&r.summoned)||[]).map(t=>String(t[0]||'').replace(/\s*\(.*\)$/,'')).filter(x=>x&&!nm.includes(x)))];
  ((r&&r.log)||[]).forEach((l,k)=>{ const s=String(l.s||'').replace(/\s+[^。]*の構えで[0-9]+軽減。$/,'').trim(); if(!s) return; let t=s, sh=s, sc=2;
    if(l.kai){ t=sh='審判員「'+s.replace(/^解説「([\s\S]*)」$/,'$1')+'」'; sc=1; }
    else if(l.side<0){ if(/^【|倍$/.test(s)) return; t=sh='「'+s+'」'; }
    else { if(l.mv&&l.mv[0]==='SUMMON') sc+=2; const m=s.match(/^.+?の(【[^】]+】)[！。]\s*([\s\S]+)$/); t='「'+s+'」'; sh=m?m[1]+m[2]:t; }
    if(!l.kai){ if(third.some(n=>s.includes(n))) sc+=3; if(/[0-9０-９]/.test(s)) sc+=1; if(/桁/.test(s)) sc+=2;
      if(/……が、|気まずい|なかった|以上である|前に出続け|受け止めた|編集合戦|所要時間|熱い拍手/.test(s)) sc+=3; }
    const n=[...sh].length; if(n>60) sc-=5; else if(n>50) sc-=1; if(n<14) sc-=3;
    L.push({t,s:sh,sc,k}); });
  return L.filter(x=>x.sc>0).sort((a,b)=>b.sc-a.sc||a.k-b.k).slice(0,1); }
let SH1_DONE=false;
let LEAD1=true;   // 共有リンクから来た最初の試合を、画面の上（見出しのすぐ下）に出すのは1回だけ   // 共有リンクから来た最初の試合の入口は1回だけ
const TDD=(()=>{ try{ return new URLSearchParams(location.search).get('d')||''; }catch(_){ return ''; } })();
const FREE=HKF;   // 自由対戦の入口を出すか。戻すときは true にする
const LAND=(()=>{ try{ const q=new URLSearchParams(location.search); return q.has('pref')?'pref':q.has('today')?'today':q.has('c')?'c':q.has('hall')?'hall':(q.has('a')&&q.has('b'))?'battle':[...q.keys()].filter(k=>!['nostat','v','via'].includes(k)).length?'other':'top'; }catch(_){ return 'other'; } })();   // 入ってきたときのURLで決める（あとで書き換わる前）
if(VIA){ try{ const u=new URL(location.href); u.searchParams.delete('via'); history.replaceState(history.state,'',u.pathname+u.search+u.hash); }catch(_){} }
function sendVisit(){ if(!API||NOSTAT) return; try{ const day=new Date(Date.now()+9*3600000).toISOString().slice(0,10); if(localStorage.getItem('hk-vday')===day) return;
    const fresh=!localStorage.getItem('hk-cid'); let ref=''; try{ const h=document.referrer?new URL(document.referrer).hostname:''; if(h&&h!==location.hostname) ref=h.toLowerCase(); }catch(_){} if(!ref&&window.HK_ORIGIN) ref=location.hostname.toLowerCase(); if(!ref) ref=frHost(); if(VIA) ref='via-'+VIA;
    const mob=(()=>{ try{ return matchMedia('(pointer: coarse)').matches; }catch(_){ return false; } })();
    const prev=localStorage.getItem('hk-vday'), dd=prev?Math.round((Date.parse(day)-Date.parse(prev))/864e5):0, ret=fresh?'new':dd===1?'d1':dd>=2&&dd<=7?'w':'long';
    fetch(API+'/api/visit',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({ref,mob,fresh,ret,land:LAND}),keepalive:true}).then(r=>{ if(r.ok) localStorage.setItem('hk-vday',day); }).catch(()=>{}); }catch(_){} }
const STP_K='hk-step';
function stp(k,f){ if(!API||NOSTAT||HKBOT) return; try{ const d=jstDay(); let o=JSON.parse(localStorage.getItem(STP_K)||'null'); if(!o||o.d!==d||!Array.isArray(o.s)) o={d,s:[],n:0};
  const K=['open']; if(k) K.push(k); if(f){ o.n=(+o.n||0)+1; K.push('fight'); if(o.n>=2) K.push('fight2'); if(o.n>=5) K.push('fight5'); } if(['watch','fight'].every(x=>o.s.includes(x)||K.includes(x))) K.push('wf');
  const N=K.filter(x=>!o.s.includes(x)); if(!N.length&&!f) return; o.s.push(...N); localStorage.setItem(STP_K,JSON.stringify(o));
  if(N.length) fetch(API+'/api/step',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({k:N,...statTag()}),keepalive:true}).catch(()=>{}); }catch(_){} }
const HKBOT=(()=>{ try{ return !!navigator.webdriver||/bot|crawl|spider|slurp|headless|lighthouse|preview|facebookexternalhit|embedly|python|curl|wget/i.test(navigator.userAgent||''); }catch(_){ return true; } })();
{ if(!HKBOT){ const EV=['pointerdown','keydown','touchstart','wheel']; const go=e=>{ if(e&&e.isTrusted===false) return; if(document.visibilityState!=='visible') return; EV.forEach(x=>removeEventListener(x,go,true)); sendVisit(); stp(); };
    EV.forEach(e=>addEventListener(e,go,{capture:true,passive:true})); } }
function clientId(){ try{ let c=localStorage.getItem('hk-cid'); if(!/^[a-z0-9]{16,40}$/.test(c||'')){ const a=new Uint8Array(12); crypto.getRandomValues(a); c=[...a].map(x=>x.toString(16).padStart(2,'0')).join(''); localStorage.setItem('hk-cid',c); } return c; }catch(_){ return ''; } }
function battleURL(){ const base=HK_SITE+(window.HK_ORIGIN?'/':location.pathname); if(!current) return base;
  if(current.mode&&current.mode.res&&current.mode.res.id) return base+'?c='+current.mode.res.id;
  return base+'?a='+encodeURIComponent(F[current.ai][1])+'&b='+encodeURIComponent(F[current.bi][1]); }
// 共有URLから開いたとき：その試合を再生する。うまくいかなければ false
async function openShared(){ const q=new URLSearchParams(location.search);
  if(q.get('c')&&API){ try{ const [,x]=await Promise.all([loadThrone(), fetch(API+'/api/challenge/'+encodeURIComponent(q.get('c'))).then(r=>r.json())]); if(x.error) return false;
      const [a,b]=await Promise.all([loadTitle(x.challenger.title), loadTitle(x.champ.title)]); if(a<0||b<0) return false;
      MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]);   // 再生を先に始めて、自由対戦の欄はあとから埋める
      const [c,d]=await Promise.all([rnd([a,b]),rnd([a,b])]); sel[0]=c; sel[1]=d===c?await rnd([a,b,c]):d; renderPick(0); renderPick(1); updateFight(); return true; }catch(_){ return false; } }
  const ta=q.get('a'), tb=q.get('b'); if(!ta||!tb) return false;
  const [,ia,ib]=await Promise.all([loadThrone(), loadTitle(ta).catch(()=>-1), loadTitle(tb).catch(()=>-1)]);
  const ids=[ia,ib]; const why=[], hat=[];
  for(const s of [0,1]){ const i=ids[s], t=[ta,tb][s];
    if(i<0) why[s]='「'+t+'」は収録していないので、別の記事にしました';
    else if(BLOCK.has(i)) why[s]='「'+t+'」は確認中なので、別の記事にしました';
    else { sel[s]=i; if(F[i][1]!==t) hat[s]='（「'+t+'」から転送）'; } }   // Wikipediaと同じ書き方で、転送されたことを添える
  for(const s of [0,1]) if(why[s]) sel[s]=await rnd([sel[1-s]]);
  renderPick(0); renderPick(1); updateFight();
  for(const s of [0,1]) if(why[s]||hat[s]){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n){ n.textContent=why[s]||hat[s]; n.classList.toggle('hat',!why[s]); } }
  if(!FREE&&(why[0]||why[1])) scIdle(`「${why[0]?ta:tb}」の対戦は開けませんでした\nかわりに、今日の王者に挑めます`);
  if(!why[0]&&!why[1]){ const ch=isChamp(sel[0])||isChamp(sel[1]); { const f=q.get('from')||''; if(f.startsWith('sp:')){ const id=f.slice(3); let rec=null; try{ rec=spRec(((await spLoad()).list||[]).find(y=>y.id===id),F[sel[0]][1],F[sel[1]][1]); }catch(_){} ORIG={k:'sp',id,rec}; } else if(f.startsWith('derby:')){ const [d,p,qq,c]=f.slice(6).split(':').map(x=>{ try{ return decodeURIComponent(x); }catch(_){ return ''; } }); if(d===jstDay()&&PREFS.includes(p)&&PREFS.includes(qq)&&PCATS.includes(c)){ ORIG={k:'pref',p,q:qq,c,n:0,rev:null,f:[],derby:d}; derbyFetch(); } } } startBattle(ch?[sel[0],sel[1]]:undefined);   // 王者が出ている共有の対戦も、観戦はできる
    if(ch) for(const s of [0,1]) if(isChamp(sel[s])){ const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n) n.textContent='いまの王者です'; } }
  return true; }
const isChamp=i=>!!(THRONE&&i!==null&&i>=0&&F[i]&&F[i][1]===THRONE.champ.title);
async function fixChamp(){ for(const s of [0,1]){ if(isChamp(sel[s])){ sel[s]=await rnd([sel[1-s]]); renderPick(s); const n=$(s===0?'#pickA':'#pickB').querySelector('.pmsg'); if(n) n.textContent='いまの王者は自由対戦に出せないので、入れ替えました'; } } updateFight(); }
const dt=s=>{ try{ const d=new Date(s); return (d.getMonth()+1)+'/'+d.getDate()+' '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'); }catch(_){ return ''; } };
const RES={win:'<span class="r-win">王座奪取</span>',lose:'防衛',draw:'引き分け（防衛）',late:'ひと足遅れ'};
function goThrone(t){ if(!OLDP) return shGo(t); try{ thTick(true); }catch(_){} const th=$('#throne'); if(!th) return; th.scrollIntoView({behavior:'smooth',block:'start'});
  const inp=$('#chT'); if(!inp) return; if(t&&t!==champTitle()){ inp.value=t; CHOPT=new Set([t]); inp.dispatchEvent(new Event('change')); }
  if(!OLDP){ const a=$('#chp [aria-pressed=true]'), p=a&&a.parentNode; if(p) p.scrollLeft=a.offsetLeft-p.offsetLeft-8; return; }
  setTimeout(()=>{ (t&&$('#chf button')&&!$('#chf button').disabled?$('#chN'):inp).focus({preventScroll:true}); },400); }
function renderThrone(d,msg){ const el=$('#throne'); if(!d){ el.hidden=true; return; } THRONE=d; const c=d.champ; el.hidden=false; try{ const o=oshiGet(), x=o.R[o.cur]; if(x&&!x.df&&c&&c.title===o.cur&&c.defenses>=1) setTimeout(oshiDraw,0); }catch(_){}
  let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  el.innerHTML=`<div class="sechead"><h2>王座戦</h2><span>いまの王者に挑み、勝てば王座を奪う</span></div>
  <div class="crown">第${d.reignNo}代王者</div>
  <div class="champ">${esc(c.display)}<a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(c.title)}" target="_blank" rel="noopener">記事 ↗</a></div>
  <div class="thpw" id="thpw"></div>
  <div class="meta">防衛 <b>${c.defenses}</b>回 ／ 王座を取った人：<b>${esc(c.holder)}</b> ／ ${esc(dt(c.started_at))}から在位</div>
  <div class="hallgo"><button type="button" class="btn small" id="hallopen">王者の殿堂 ▶</button></div>
  ${OLDP?'<form id="chf">':`<form id="chf" class="mn"><b>挑むモノを選ぶ</b><div id="chp"></div><input type="hidden" id="chT"><button type="button" class="btn" id="chgo" hidden>モノを撮る</button>`}${OLDP?`<span class="sgw"><input id="chT" placeholder="記事名（一部でも可）" autocomplete="off" aria-label="挑戦する記事名"><ul class="sg" id="sgT" role="listbox" hidden></ul></span>`:''}
    <input id="chN" class="nm" maxlength="16" placeholder="名前（任意）" value="${esc(nm)}" aria-label="名前"><button type="submit" class="btn" disabled>挑戦する</button></form>
  <div class="meta thn">${OLDP?'勝てば、あなたの記事が次の王者。同じ組み合わせで挑めるのは1回だけです。':'撮ったモノだけが挑める'}</div>
  <div class="msg" id="chM">${msg||''}</div>
  <details class="thx" id="thx"${THOPEN?' open':''}><summary>最近の挑戦</summary><ol>${d.recent.map(x=>`<li><a class="rp" href="?c=${x.id}" data-c="${x.id}">${esc(x.display)}${x.cdisplay?' 対 '+esc(x.cdisplay):''}</a> <span class="who">（${esc(x.name)}・${esc(dt(x.at))}）</span> … ${RES[x.result]||''}</li>`).join('')||'<li>まだ挑戦はありません</li>'}</ol></details>`;
  $('#thx').addEventListener('toggle',e=>{ THOPEN=e.target.open; }); loadTitle(c.title).then(i=>{ const e=$('#thpw'); if(e&&THRONE&&THRONE.champ.title===c.title) e.innerHTML=pwTx(i); }).catch(()=>{}); $('#hallopen').onclick=()=>openHall(); thBackShow(); if(!new URLSearchParams(location.search).get('c')) thBack(d);
  if(!OLDP){ $('#chT').addEventListener('change',thPick); $('#chgo').onclick=()=>{ $('#scan').scrollIntoView({block:'start'}); if($('#scopen')) $('#scopen').click(); }; $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); }; el.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); replayChallenge(+a.dataset.c); }); thPick(); return; }
  const inp=$('#chT'), dl=$('#sgT'); inp.addEventListener('focus',()=>liftInput(inp)); let tm=null, sq=0;
  const chk=()=>{ $('#chf button').disabled=!CHOPT.has(inp.value.trim()); };
  inp.addEventListener('change',chk);
  inp.addEventListener('input',()=>{ chk(); clearTimeout(tm); const v=inp.value.trim(); if(!v) return; tm=setTimeout(async()=>{ const my=++sq;
    try{ const list=await suggest(v,t=>t===champTitle()); if(my!==sq) return; CHOPT=new Set(list); chk();
      showSugg(inp,dl,list); }catch(_){} },250); });
  $('#chf').onsubmit=e=>{ e.preventDefault(); doChallenge(); };
  el.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); replayChallenge(+a.dataset.c); }); }
// 王者の殿堂：防衛5回以上の王者を称える札と、記録、歴代王者
const HALL_MIN=5, HALL_LEG=10, HIS_N=20;   /* 歴代王者は直近20代だけ最初に出す */   // 防衛5回で殿堂入り、10回で伝説の王者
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
  const row=x=>`<details class="hl-row"><summary><span class="nm">${esc(x.display)}</span><span class="dn">防衛 <b>${x.defenses}</b>回</span></summary>
    <div class="sub">第${x.id}代王者${x.ended_at?'':'・在位中'} ／ 在位 ${esc(span(x.started_at,end(x)))}（${esc(ymd(x.started_at))}〜${x.ended_at?esc(ymd(x.ended_at)):''}） ／ 王座を取った人：${esc(x.holder)}</div>
    <div class="lk">${rp(x.cid,'王座を取った試合 ▶')}${x.ended_by?(x.lostcid?rp(x.lostcid,esc(x.ended_by)+'に敗れた試合 ▶'):'<span>'+esc(x.ended_by)+'に敗れる</span>'):''}</div></details>`;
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
  ${leg.length?`<div class="hl-sec"><h4 class="leg">👑 伝説の王者</h4>${leg.map(plq).join('')}</div>`:''}<div class="hl-sec"><h4>🏛 殿堂入り</h4>${fame.map(row).join('')||`<p class="hl-none">${leg.length?'防衛5〜9回の王者はいません。':'まだ殿堂入りした王者はいません。'}</p>`}
    ${cur&&left>0?`<p class="hl-none">いまの王者 <b>${esc(cur.display)}</b> は、あと${left}回防衛すれば${cur.defenses<HALL_MIN?'殿堂入り':'伝説の王者'}。</p>`:''}</div>
  ${rec.length?`<div class="hl-sec"><h4>記録</h4><dl class="hl-rec">${rec.map(([a,b])=>`<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl></div>`:''}
  <div class="hl-sec"><h4>歴代王者</h4><ol class="hl-his">${R.map((x,i)=>`<li value="${x.id}"${i>=HIS_N?' hidden':''}>${x.cid?rp(x.cid,nm(x)):nm(x)}${x.defenses>=HALL_LEG?' 👑':x.defenses>=HALL_MIN?' 🏛':''} <span class="who">防衛${x.defenses}回・${esc(span(x.started_at,end(x)))}${x.ended_at?'':'・在位中'}${x.ended_by?' ／ '+(x.lostcid?rp(x.lostcid,esc(x.ended_by)+'に敗れる'):esc(x.ended_by)+'に敗れる'):''}</span></li>`).join('')}</ol>${R.length>HIS_N?`<div class="hl-all"><button type="button" class="btn small" id="hlall">すべて見る（${R.length}代）</button></div>`:''}</div>
  <div class="fnote">試合の名前を押すと、その試合を見られます。🏛は殿堂入り、👑は伝説の王者です。</div>`;
  $('#famx').onclick=()=>dlg.close();
  dlg.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); dlg.close(); HALLRET=true; replayChallenge(+a.dataset.c); });
  const ha=dlg.querySelector('#hlall'); if(ha) ha.onclick=()=>{ dlg.querySelectorAll('.hl-his li[hidden]').forEach(li=>li.hidden=false); ha.parentNode.remove(); };
  if(!dlg.open) dlg.showModal(); dlg.scrollTop=0; }
// 記録された挑戦を、その場で再生する
async function replayChallenge(id){ try{ const x=await fetch(API+'/api/challenge/'+id).then(r=>r.json()); if(x.error) return;
  const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return; MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); }catch(_){} }
// keep=true なら、入力中の記事名・名前・カーソル位置を残したまま描き直す
function renderKeep(d,msg){ const t=$('#chT'), n=$('#chN'); const prev={t:t?t.value:'',n:n?n.value:'',f:document.activeElement&&document.activeElement.id};
  renderThrone(d,msg); const t2=$('#chT'), n2=$('#chN'); if(t2){ t2.value=prev.t; t2.dispatchEvent(new Event('change')); } if(n2&&prev.n) n2.value=prev.n;
  if(prev.f==='chT'&&t2) t2.focus({preventScroll:true}); else if(prev.f==='chN'&&n2) n2.focus({preventScroll:true}); }
{ const base=renderThrone; renderThrone=function(d,msg){ const el=$('#throne'), ring=$('#ring');
    const below=ring&&!ring.hidden&&(el.compareDocumentPosition(ring)&Node.DOCUMENT_POSITION_FOLLOWING); const r0=below?ring.getBoundingClientRect().top:null;
    base(d,msg);
    if(r0!==null&&r0<innerHeight&&r0>-ring.offsetHeight){ const dy=ring.getBoundingClientRect().top-r0; if(Math.abs(dy)>1) scrollBy(0,dy); } }; }
async function loadThrone(msg,keep){ if(!OLDP) return shLoad(); if(!API) return; try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); setAll(d); if(d&&d.champ){ keep?renderKeep(d,msg):renderThrone(d,msg); fixChamp(); } }catch(_){} }
// 王者が変わっていたら、王座戦欄を新しくする（30秒ごと・タブに戻ったとき）
async function refreshThrone(){ if(!API||document.hidden||!THRONE) return; if(TH_HOLD&&Date.now()-TH_HOLD.at<300000) return; /* 試合中は王座の欄を変えない（5分たったら戻す） */ try{ const d=await fetch(API+'/api/throne').then(r=>r.json()); setAll(d); if(!d||!d.champ) return;
  const o=THRONE.champ; if(d.champ.id===o.id&&d.champ.defenses===o.defenses) return;
  const busy=$('#chf button')&&$('#chf button').disabled&&$('#chM')&&/挑戦しています/.test($('#chM').textContent); if(busy) return;
  renderKeep(d,d.champ.id!==o.id?'王者が「'+esc(d.champ.display)+'」に変わりました'+(d.champ.holder&&!/^(初代|（非表示）|名無しの挑戦者)$/.test(d.champ.holder)?'（'+esc(d.champ.holder.replace(/(さん|様|さま)$/,''))+'さんの挑戦）':''):($('#chM')?$('#chM').innerHTML:'')); fixChamp(); }catch(_){} }
// 重さの呼び方：生き物とキャラクターは「体重」、それ以外は「質量」
const LIVE_RE=/^ヒト$|^架空の人$|タクソン|^犬種$|^猫種$|^(馬|ヒツジ|牛)の品種$|^イヌ$|動物の個体|宇宙犬|サーカスの象|ポケモン|ウルトラビースト|ヒスイのすがた|キャラクター|登場人物|ゆるキャラ|^架空の人型|ミュータント|ウーキー|サーヴァント|ホムンクルス|プロレス/;
const massFix=i=>{ if(!POOL[i]||(CL[i]&&LIVE_RE.test(CL[i][1]||''))) return; POOL[i]=POOL[i].map(m=>m&&m[1]==='のしかかり'&&/^体重/.test(String(m[3]||''))?m.map((x,k)=>(k===2||k===3)&&typeof x==='string'?x.replace(/^体重/,'質量'):x):m); };
for(let i=0;i<F.length;i++) massFix(i);
{ const reg0=register; register=function(rec){ const i=reg0(rec); if(i>=0) massFix(i); return i; }; }
let TH_LAST=Date.now(), TH_ACT=Date.now(), TH_SEEN=true, TH_HOLD=null;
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
  const b=document.createElement('div'); b.className='thback'; b.innerHTML=THB.lines.map(x=>'<p>'+x+'</p>').join('')+(THB.btn&&OLDP?'<button type="button" class="btn small">いまの王者に挑む</button>':'');
  h.after(b); const k=b.querySelector('button'); if(k) k.onclick=()=>{ const t=$('#chf'); if(t) t.scrollIntoView({block:'center'}); }; }   // TH_HOLD：試合のあとに出す結果 {msg, at}
function thTick(force){ if(document.hidden||(!TH_SEEN&&!force)||Date.now()-TH_ACT>600000) return; if(!force&&Date.now()-TH_LAST<120000) return; TH_LAST=Date.now(); refreshThrone(); }
['pointerdown','keydown','scroll','touchstart'].forEach(e=>addEventListener(e,()=>{ const idle=Date.now()-TH_ACT>600000; TH_ACT=Date.now(); if(idle) thTick(true); },{passive:true}));
try{ new IntersectionObserver(es=>{ TH_SEEN=es.some(e=>e.isIntersecting); if(TH_SEEN) thTick(); }).observe($('#throne')); }catch(_){}
setInterval(()=>thTick(),15000);
let TH_HID=0; document.addEventListener('visibilitychange',()=>{ if(document.hidden){ TH_HID=Date.now(); return; } thTick(TH_HID&&Date.now()-TH_HID>60000); }); document.addEventListener('toggle',e=>{ if(e.target&&e.target.id==='thx'&&e.target.open) thTick(true); },true);
const reBtn=d=>d.now&&d.now.title!==d.challenger.title?`<span class="rechal"><button type="button" class="btn small" data-t="${esc(d.challenger.title)}">新王者に挑む</button></span>`:'';
document.addEventListener('click',async e=>{ const b=e.target.closest&&e.target.closest('.rechal button'); if(!b) return; const t=b.dataset.t; b.disabled=true; TH_HOLD=null; await loadThrone(null,true); CHOPT.add(t); const i=$('#chT'); if(i) i.value=t; doChallenge(); });
async function doChallenge(){ const t=$('#chT').value.trim(), name=$('#chN').value.trim(), m=$('#chM'), btn=$('#chf button');
  if(!t){ m.className='msg err'; m.textContent=OLDP?'挑戦する記事名を入れてください':'挑むモノを選んでください'; return; }
  if(!CHOPT.has(t)){ m.className='msg err'; m.textContent='入力すると出てくる候補の中から選んでください（収録している記事だけが候補に出ます）'; return; }
  try{ localStorage.setItem('hk-name',name); }catch(_){}
  btn.disabled=true; m.className='msg'; m.textContent='「'+t+'」で挑戦しています…';
  let d; try{ const r=await fetch(API+'/api/challenge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,name,reign:THRONE&&THRONE.champ?THRONE.champ.id:0,client:clientId(),proof:mnProof(t),...statTag()})}); d=await r.json(); }
  catch(_){ btn.disabled=false; m.className='msg err'; m.textContent='送れませんでした。通信状態を確かめてください。'; return; }
  btn.disabled=false;
  if(d.error&&d.changed){ await loadThrone(null,true); const m2=$('#chM'); m2.className='msg err'; m2.textContent=d.error; return; }
  if(d.error){ m.className='msg err'; m.textContent=d.error;
    if(d.known&&d.known.id){ const a=document.createElement('a'); a.href='?c='+d.known.id; a.textContent=' その試合を見る'; a.className='rp'; a.onclick=e=>{ e.preventDefault(); replayChallenge(d.known.id); }; m.appendChild(a); }
    return; }
  { const o=OLDP?null:mrGet(); myChAdd(d); if(o&&d.result==='win'){ o.th=(+o.th||0)+1; mrPut(o); } }
  const msg=d.result==='win'?`<span class="msg win">${esc(d.challenger.display)}が${esc(d.champ.display)}を倒し、新王者になりました！（${esc(d.how||'')}）</span>`:
    d.result==='late'?`${esc(d.challenger.display)}は勝ちましたが、ひと足先に別の挑戦者が${esc(d.champ.display)}を倒していました。いまの王者は${esc(d.now?d.now.display:'別の記事')}です。`+reBtn(d):d.gone?`${esc(d.challenger.display)}は${esc(d.champ.display)}${d.result==='draw'?'と引き分け':'に敗れました'}。ただ、この直前に${esc(d.champ.display)}は別の挑戦者に倒されていたため、防衛には数えません。いまの王者は${esc(d.now?d.now.display:'別の記事')}です。`+reBtn(d):
    d.result==='draw'?`${esc(d.challenger.display)}は引き分け。王者${esc(d.champ.display)}の防衛です。`:`${esc(d.champ.display)}の防衛（${d.champ.defenses}回目）。${esc(d.challenger.display)}は敗れました。`;
  // 対戦の中身をリングで見せる（同じ計算なので、サーバーと同じ結果になる）
  try{ const ae=document.activeElement; if(ae&&ae.blur) ae.blur(); }catch(_){}
  let shown=false; m.className='msg'; m.textContent='試合開始。結果は、試合のあとでここに出ます。';
  try{ const a=await loadTitle(d.challenger.title), b=await loadTitle(d.champ.title); if(a>=0&&b>=0){ TH_HOLD={msg,at:Date.now()}; MODE={res:d,no:d.reignNo||(THRONE?THRONE.reignNo:1)}; await kbClosed(); startBattle([a,b]); shown=true; } }catch(_){}
  if(!shown){ TH_HOLD=null; await loadThrone(msg); } }
// スマホのキーボードが閉じきるのを待つ（最大0.7秒）
function kbClosed(){ const vv=window.visualViewport; if(!TOUCH||!vv) return Promise.resolve();
  return new Promise(res=>{ const t0=Date.now(); const ck=()=>{ if(vv.height>innerHeight-80||Date.now()-t0>700) res(); else setTimeout(ck,60); }; ck(); }); }
// なめらかなスクロールが途中で止まったときに、位置を直す
function settleTo(el){ let touched=false; const mark=()=>{ touched=true; }; ['touchstart','wheel','keydown'].forEach(e=>addEventListener(e,mark,{once:true,passive:true}));
  setTimeout(()=>{ ['touchstart','wheel','keydown'].forEach(e=>removeEventListener(e,mark)); if(touched||!el.isConnected||el.hidden) return;
    const want=parseFloat(getComputedStyle(el).scrollMarginTop)||0; if(Math.abs(el.getBoundingClientRect().top-want)>40) el.scrollIntoView({block:'start'}); },1000); }

// ---- 百科ダンジョン（試作） ----
let DG=null;   // {day, me（自分の選手）, pos（いまいる記事）, floor, path:[{t, ev}], seen:Set}
// 扉に出さない記事：年・日付・一覧と、どこからでもつながる大きすぎる記事
const DG_NG=/^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国|^\d+年の|^(昭和|平成|令和|大正|明治)$/;   /* tools/links_build.py の HUB と同じ */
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
function xWeight(s){ let n=0; for(const ch of s.replace(/https?:\/\/\S+/g,'x'.repeat(23))){ const c=ch.codePointAt(0); n+=(c<=4351||(c>=8192&&c<=8205)||(c>=8208&&c<=8223)||(c>=8242&&c<=8247))?1:2; } return n; }
function xFit(s,max=280){ if(xWeight(s)<=max) return s; const L=s.split('\n'), k=L.findIndex(x=>x.includes(' → ')); if(k<0) return s;
  let t=L[k].split(' → '); const head=t[0], tail=t[t.length-1]; let mid=t.slice(1,-1);
  while(mid.length){ mid.splice(Math.floor(mid.length/2),1); L[k]=[head,...mid.slice(0,Math.ceil(mid.length/2)),'…',...mid.slice(Math.ceil(mid.length/2)),tail].join(' → '); if(xWeight(L.join('\n'))<=max) return L.join('\n'); }
  L[k]=head+' → … → '+tail; if(xWeight(L.join('\n'))<=max) return L.join('\n'); L.splice(k,1); return L.join('\n'); }
function dgShare(...a){ return xFit(dgShare0(...a)); }
function dgShare0(day,path,end){ const md=day.slice(5).replace(/^0?(\d+)-0?(\d+)$/,'$1/$2'); return `百科ダンジョン ${md}\n${path[0].t}から潜って ${dgLine(path,end)}\n${path.map(p=>DGE[p.ev]).join('')}\n${path.map(p=>p.t).join(' → ')}\n${HK_SITE}/`; }
function dgStart(i,practice){ DG={day:jstDay(),practice:!!practice,me:i,pos:i,floor:1,path:[{t:F[i][1],ev:'start'}],seen:new Set([F[i][1]])}; dgFloor(); }   // 記録は最初の勝負がついたときから（扉が出る前に止まっても、今日の挑戦は使わない）
async function dgFloor(){ const box=$('#dgbox'); box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgst">扉を探しています…</div>`;
  let doors; try{ doors=await dgDoors(); }catch(_){ doors=null; } if(!DG) return;
  if(!doors){ box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgres">扉を開けませんでした（通信を確かめてください）</div><button type="button" class="btn big dgin" id="dgretry">もう一度</button>`; $('#dgretry').onclick=()=>dgFloor(); return; }
  if(!doors.length){ dgEnd('🧱 この先に扉がない',undefined,'dead'); return; }
  box.innerHTML=`<div class="dgst">${dgHead()}</div><div class="dgq">どの扉に入る？</div><div class="dgdoors">${doors.map((d,k)=>`<button type="button" class="btn dgd" data-k="${k}"><span>🚪 <b>${esc(F[d][0])}</b><br>${dgClue(d)}</span></button>`).join('')}</div><div class="trow"><button type="button" class="btn small" id="dgquit">引き返す</button></div>`;
  box.querySelectorAll('.dgd').forEach(b=>b.onclick=()=>dgFight(doors[+b.dataset.k]));
  $('#dgquit').onclick=()=>dgEnd('🏳️ 引き返した',undefined,'quit'); }
function dgPlay(){ setPend(pend()+1); const o=pendK(); o.d=(o.d||0)+1; setPendK(o); if(ALL){ ALL.plays++; renderRec(); } }   // ダンジョンの1戦を数える
function dgFight(d){ dgPlay(); const me=DG.me, an=analyze(me,d), r=an.r, w=r.w;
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
  const wb=$('#dgw'); if(wb) wb.onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle([me,d]); }; }
function dgEnd(msg,foe,end){ const box=$('#dgbox'), pr=DG.practice; dgSave(true,end);
  const share=dgShare(DG.day,DG.path,end), me=DG.me;
  box.innerHTML=`<div class="dgfl">${dgLine(DG.path,end)}</div><div class="dgres lose">${msg}</div><div class="dgpath">${dgPath(DG.path)}</div>${pr?'':'<button type="button" class="btn big dgin" id="dgcopy">'+dgShareLab()+'</button>'}<div class="dgsub">${foe!==undefined?`<button type="button" class="btn small" id="dgw">観戦</button>`:''}<button type="button" class="btn small" id="dgagain">閉じる</button></div>`;
  if($('#dgcopy')) $('#dgcopy').onclick=()=>dgCopy(share);
  if($('#dgw')) $('#dgw').onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle([me,foe]); };
  $('#dgagain').onclick=()=>{ DG=null; dgInit(); }; }
// スマホでは共有の画面を開き、パソコンではコピーする。ボタンの名前もそれに合わせる
const dgShareLab=()=>navigator.share&&TOUCH?'結果を共有':'結果をコピー';
async function dgCopy(share){ try{ if(navigator.share&&TOUCH) await navigator.share({text:share}); else { await navigator.clipboard.writeText(share); const b=$('#dgcopy'); if(b) b.textContent='コピーしました'; } }catch(_){} }
// 入口：今日のお題（1日1回の挑戦）と、練習（何度でも。記録に残らない）
async function dgInit(){ try{ await dgInit0(); }catch(e){ const box=$('#dgbox'); if(box) box.textContent='準備できませんでした。ページを読み込み直してください。'; } }
/* ---- 目的地へのリンクたどり ---- */
const DG2_MAX=10, DG2_DOORS=6;
let DG2=null;   // {day, s（入口の記事名）, goal, gi, walk, near:Set（目的地にリンクしている記事）, pos, me, path:[{t,ev}], seen:Set}
const dg2Rec=()=>{ try{ const o=JSON.parse(localStorage.getItem('hk-dg2')||'{}'); return o.day===jstDay()?o:null; }catch(_){ return null; } };
const dg2Save=(end)=>{ if(!DG2) return; try{ localStorage.setItem('hk-dg2',JSON.stringify({day:DG2.day,s:DG2.s,goal:DG2.goal,path:DG2.path,me:F[DG2.me][1],end:end||''})); }catch(_){} };
const dg2Hops=path=>path.filter(p=>p.ev==='step'||p.ev==='goal'||p.ev==='back').length;
const DG2E={start:'🏁',step:'🚪',goal:'🏆',back:'↩️'};
const dg2Path=path=>path.map((p,k)=>`${k?`<span class="dgn">${k}</span>`:''}${DG2E[p.ev]||'🚪'}${esc(p.t)}`).join(' → ');
const dg2Line=o=>{ const n=dg2Hops(o.path); return o.end==='win'?`${n}リンクで到着！ 決戦も勝利`:o.end==='lose'?`${n}リンクで到着！ 決戦は惜しくも敗れた`:o.end==='draw'?`${n}リンクで到着！ 決戦は引き分け`:o.end==='over'?`${DG2_MAX}リンクで届かず`:`${n}リンクで中断`; };
function dg2Share(o){ return xFit(dg2Share0(o)); }
function dg2Share0(o){ const md=o.day.slice(5).replace(/^0?(\d+)-0?(\d+)$/,'$1/$2'), n=dg2Hops(o.path), arr=['win','lose','draw'].includes(o.end);
  const head=arr?`${o.s} から ${o.goal} へ：${n}リンクで到着！`:`${o.s} から ${o.goal} へ：${dg2Line(o)}`;
  const fin=arr?`
決戦：${o.end==='win'?'勝利':o.end==='draw'?'引き分け':'惜しくも敗れた'}（相棒：${o.me}）`:'';
  return `百科ダンジョン ${md}
${head}
${o.path.map(p=>DG2E[p.ev]||'🚪').join('')}
${o.path.map(p=>p.t).join(' → ')}${fin}
${HK_SITE}/`; }
/* リンクのつながり（data/l。Releases から配る）：1ファイルに振り分け4つ分。記事の番号 = 振り分け番号×1024 + data/t の並び順 */
const TLIST={}, LFILE={};
function tlist(k){ if(!TLIST[k]) TLIST[k]=fetch(HKD+'data/t/'+k+'.json.gz?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).text()); }).catch(e=>{ delete TLIST[k]; throw e; }); return TLIST[k]; }
function lfile(j){ if(!LFILE[j]) LFILE[j]=fetch(HKD+'data/l/'+j+'.bin?v='+VER).then(async r=>{ if(!r.ok) throw new Error(r.status); const b=new Uint8Array(await r.arrayBuffer()); let p=0;
    const rd=()=>{ let x=0, s=1, c; do{ c=b[p++]; x+=(c&0x7f)*s; s*=128; }while(c&0x80); return x; };
    const out=[]; for(let q=0;q<4;q++){ const n=rd(), rows=new Array(n); for(let i=0;i<n;i++){ const m=rd(), L=new Array(m); let prev=-1; for(let z=0;z<m;z++){ prev=prev+1+rd(); L[z]=prev; } rows[i]=L; } out.push(rows); } return out; }).catch(e=>{ delete LFILE[j]; throw e; }); return LFILE[j]; }
async function tid(t){ const k=fnv(t)%NB, T=await tlist(k), i=T.indexOf(t); return i<0?-1:(k<<10)|i; }
async function linkIds(t){ const k=fnv(t)%NB, T=await tlist(k), i=T.indexOf(t); if(i<0) return []; const f=await lfile(k>>2); return (f[k&3]||[])[i]||[]; }
async function idTitle(id){ const T=await tlist(id>>10); return T[id&1023]; }
/* 今日のお題（data/dg/YYYY-MM.json。つながりと一緒に前もって作ってある）：入口の候補と、目的地までの最短の道の候補。
   ここでは「入口のままでは目的地に勝てず、道中のどれかの記事なら勝てる」最初のものを選ぶ（誰が開いても同じになる） */
async function dg2Puzzle(day){ const j=await fetch(HKD+'data/dg/'+day.slice(0,7)+'.json?v='+VER).then(r=>r.ok?r.json():null).catch(()=>null); const opts=j&&j[day]; if(!opts) return null;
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
const dg2Head=()=>`<div class="dgfl">${dg2Hops(DG2.path)}／${DG2_MAX}リンク</div><div>目的地：<b>${esc(F[DG2.gi][0])}</b>　${dgClue(DG2.gi)}</div><div>いまいる記事：<b>${esc(F[DG2.pos][0])}</b>　${dgClue(DG2.pos)}</div><div class="dgpath">${dg2Path(DG2.path)}</div>`;
async function dg2Start(i0,walk,near,o){ const wid=await Promise.all(walk.map(t=>tid(t))); DG2={day:jstDay(),s:F[i0][1],goal:walk[walk.length-1],gi:TIX[walk[walk.length-1]],gid:wid[wid.length-1],walk,wid,near,pos:i0,me:i0,path:[{t:F[i0][1],ev:'start'}],seen:new Set([F[i0][1]]),trail:[]};
  if(o){ const D=DG2; DG2=null;   /* 保存した道のりを、手元でたどり直してから置き換える（読み込みの途中で、ほかの呼び出しと混ざらないように） */
    for(const p of o.path.slice(1)){ if(p.ev==='goal') break; const i=await loadTitle(p.t).catch(()=>-1); if(i<0) return false;
      if(p.ev==='back') D.trail.pop(); else D.trail.push(D.pos); D.pos=i; D.seen.add(p.t); }
    D.path=o.path; const me=o.me?await loadTitle(o.me).catch(()=>-1):-1; if(me>=0) D.me=me; DG2=D;
    if(o.path[o.path.length-1].ev==='goal'){ dg2Save(''); dg2Arrive(DG2.gi); return true; } }
  dg2Save(''); dg2Floor(); return true; }
async function dg2Floor(){ const box=$('#dgbox'); box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgst">扉を探しています…</div>`;
  if(dg2Hops(DG2.path)>=DG2_MAX){ dg2End('over'); return; }
  let doors; try{ doors=await dg2Doors(); }catch(_){ doors=null; } if(!DG2) return;
  if(!doors){ box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgres">扉を開けませんでした（通信を確かめてください）</div><button type="button" class="btn big dgin" id="dgretry">もう一度</button>`; $('#dgretry').onclick=()=>dg2Floor(); return; }
  const canBack=DG2.trail.length>0, backB=canBack?`<button type="button" class="btn small" id="dgback">1つ戻る（${esc(F[DG2.trail[DG2.trail.length-1]][0])}・1リンク使う）</button>`:'';
  if(!doors.length){ if(!canBack){ dg2End('quit','🧱 この先に扉がない'); return; }
    box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgres">🧱 この先に扉がない</div><div class="trow">${backB}</div>`; $('#dgback').onclick=dg2Back; return; }
  box.innerHTML=`<div class="dgst">${dg2Head()}</div><div class="dgq">どの扉に進む？</div><div class="dgdoors">${doors.map((d,k)=>`<button type="button" class="btn dgd" data-k="${k}"><span>${F[d][1]===DG2.goal?'🏆':'🚪'} <b>${esc(F[d][0])}</b><br>${dgClue(d)}</span></button>`).join('')}</div><div class="trow">${backB}</div>`;
  box.querySelectorAll('.dgd').forEach(b=>b.onclick=()=>dg2Go(doors[+b.dataset.k]));
  if($('#dgback')) $('#dgback').onclick=dg2Back; }
/* 1つ前の記事に戻る（1リンク使う） */
function dg2Back(){ if(!DG2||!DG2.trail.length) return; const p=DG2.trail.pop(); DG2.path.push({t:F[p][1],ev:'back'}); DG2.pos=p; dg2Save(''); dg2Floor(); }
function dg2Go(d){ DG2.seen.add(F[d][1]);
  if(F[d][1]===DG2.goal){ DG2.path.push({t:F[d][1],ev:'goal'}); dg2Arrive(d); return; }
  DG2.trail.push(DG2.pos); DG2.path.push({t:F[d][1],ev:'step'}); DG2.pos=d; dg2Save(''); dg2Floor(); }
/* 目的地での決戦：連れてきた選手と、目的地の記事で1回だけ */
/* 到着の場面：着いたことを祝ってから、決戦の相棒を選ぶ */
async function dg2Arrive(g){ dg2Save(''); const box=$('#dgbox'), n=dg2Hops(DG2.path), best=Math.max(1,DG2.walk.length-1);
  const names=[...new Set(DG2.path.filter(p=>p.ev!=='goal').map(p=>p.t))], ids=[];
  for(const t of names){ const i=await loadTitle(t).catch(()=>-1); if(i>=0&&!BLOCK.has(i)&&!ids.includes(i)) ids.push(i); }
  if(!ids.includes(DG2.me)) ids.unshift(DG2.me);
  box.innerHTML=`<div class="dgarr"><div class="dgtro" aria-hidden="true">🏆</div><div class="dgfl">到着！</div><div class="dgq">${esc(F[g][0])}</div><div class="dgst">${n<=best?'<b>最短ルート！</b> ':''}${n}リンクで到着${n>best?`（最短は${best}リンク）`:''}</div></div><div class="dgpath">${dg2Path(DG2.path)}</div><div class="dgq">決戦の相棒を選ぶ</div><div class="dgdoors">${ids.map(i=>`<button type="button" class="btn dgd dgme" data-i="${i}"><span><b>${esc(F[i][0])}</b></span></button>`).join('')}</div>`;
  box.querySelectorAll('.dgme').forEach(b=>b.onclick=()=>{ DG2.me=+b.dataset.i; dg2Final(g); });
  try{ box.scrollIntoView({block:'start',behavior:'smooth'}); }catch(_){} }
function dg2Final(g){ dgPlay(); const me=DG2.me, an=analyze(me,g), r=an.r, w=r.w; const how=r.how||(r.kind==='KO'?r.tick+'カウントでKO':r.kind==='判定'?'判定':r.kind||''); const dm=(an.dec||[]).find(x=>x.who===w&&x.move); const key=dm?`。決め手は【${esc(dm.move)}】`:'';
  const end=w===me?'win':w===null?'draw':'lose';
  const n=dg2Hops(DG2.path), arr=`<div class="dgres1">🏆 <b>${esc(F[g][0])}</b>に到着（${n}リンク）</div>`;
  dg2End(end, arr+(end==='win'?`<div>決戦：相棒の<b>${esc(F[me][0])}</b>が勝利！<div class="dgc">${esc(how)}${key}</div></div>`:end==='draw'?`<div>決戦：引き分け</div>`:`<div>決戦：相棒の<b>${esc(F[me][0])}</b>は惜しくも敗れた<div class="dgc">相手の${esc(how)}${key}</div></div>`), [me,g]);
  MODE=null; ORIG={k:'dg',live:1}; startBattle([me,g]); }
function dg2End(end,msg,pair){ dg2Save(end); const o=dg2Rec()||{day:DG2.day,s:DG2.s,goal:DG2.goal,path:DG2.path,me:F[DG2.me][1],end}; const share=dg2Share(o), box=$('#dgbox');
  box.innerHTML=`<div class="dgfl">${esc(dg2Line(o))}</div>${msg?`<div class="dgres${end==='over'||end==='quit'?' lose':''}">${msg}</div>`:end==='over'?`<div class="dgres lose">⌛ ${DG2_MAX}リンクで目的地に届かなかった</div>`:''}<div class="dgpath">${dg2Path(o.path)}</div><button type="button" class="btn big dgin" id="dgcopy">${dgShareLab()}</button><div class="dgsub">${pair?`<button type="button" class="btn small" id="dgw">決戦を観戦</button>`:''}<button type="button" class="btn small" id="dgagain">閉じる</button></div>`;
  $('#dgcopy').onclick=()=>dgCopy(share);
  if($('#dgw')) $('#dgw').onclick=()=>{ MODE=null; ORIG={k:'dg'}; startBattle(pair); };
  $('#dgagain').onclick=()=>{ DG2=null; dgInit(); }; }
async function dgInit0(){ const box=$('#dgbox'); if(!box) return; return dg2Init(); }
async function dg2Init(){ const box=$('#dgbox'); if(!POPULAR.length){ box.textContent='今日のお題を用意できませんでした。'; return; } const day=jstDay();
  const o=dg2Rec(); if(o&&o.end){ box.innerHTML=`<div class="dgfl">今日は ${esc(dg2Line(o))}</div><div class="dgst">${esc(o.s)} から ${esc(o.goal)} へ</div><div class="dgpath">${dg2Path(o.path)}</div><button type="button" class="btn big dgin" id="dgcopy">${dgShareLab()}</button><div class="dgst">次のお題は明日</div>`; $('#dgcopy').onclick=()=>dgCopy(dg2Share(o)); return; }
  if(o&&!o.end){ box.innerHTML='<div class="dgst">続きを用意しています…</div>';   /* 途中で離れていたら、続きから */
    const pz=await dg2Puzzle(day).catch(()=>null);
    if(pz&&F[pz.i0][1]===o.s&&pz.walk[pz.walk.length-1]===o.goal&&Array.isArray(o.path)&&o.path.length&&o.path[0].t===o.s&&await dg2Start(pz.i0,pz.walk,new Set(),o).catch(()=>false)) return;
    o.end='quit'; try{ localStorage.setItem('hk-dg2',JSON.stringify(o)); }catch(_){} return dg2Init(); }
  box.innerHTML='<div class="dgst">今日のお題を用意しています…</div>';
  const pz=await dg2Puzzle(day).catch(()=>null); const t0=pz?pz.i0:-1, gi=pz?pz.gi:-1, walk=pz?pz.walk:null;
  if(gi<0){ box.innerHTML='<div class="dgst">今日のお題を用意できませんでした。少しあとで開き直してください。</div>'; return; }
  box.innerHTML=`<div class="dgst">今日のお題</div><div class="dgq">${esc(F[t0][0])} から ${esc(F[gi][0])} へ</div><div class="dgst">目的地：${dgClue(gi)}</div><button type="button" class="btn big dgin" id="dgtoday">出発する</button><div class="dgst">リンクの扉をたどって、${DG2_MAX}リンク以内に目的地へ。途中の記事を相棒にして、目的地の記事と1回だけ決戦する。1日1回</div>`;
  $('#dgtoday').onclick=()=>dg2Start(t0,walk,new Set()); }
async function dgInit0_old(){ const box=$('#dgbox'); if(!box) return; if(!POPULAR.length){ box.textContent='今日のお題を用意できませんでした。'; return; } const day=jstDay();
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

/* ---------- 今週のダークホース・推し選手（2026-12-19 試作） ---------- */
const DH_RATIO=10, DH_MAXPV=10000;   // 相手が10倍以上読まれていて、自分は年間1万回未満のときの勝ちを「大物食い」として数える（サーバーも同じ値）
const pvOf=i=>{ const m=META[i]; return m&&m.pv>0?m.pv:0; };
const gkOf=(w,l)=>{ const a=pvOf(w), b=pvOf(l); return a>0&&b>0&&a<DH_MAXPV&&b>=a*DH_RATIO?b/a:0; };
const mdS=s=>+String(s).slice(5,7)+'/'+ +String(s).slice(8,10);
function dhSend(w,l){ if(!API||NOSTAT||!OLDP) return Promise.resolve(null); let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  return fetch(API+'/api/dh',{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify({w:F[w][1],l:F[l][1],nm}),keepalive:true}).then(r=>r.ok?r.json():null).catch(()=>null); }
const OSHI_KEY='hk-oshi';
const oshiIs=i=>{ try{ return i!==null&&i!==undefined&&!!F[i]&&F[i][1]===oshiGet().cur; }catch(_){ return false; } };
// 異名：記事の事実（分類・職業・場所・閲覧数）から作る。記事ごとに1つに決まる
function oshiNick(i){ const P=POOL[i]||[], j=P.find(m=>m[1]==='本業'), c=P.find(m=>m[1]==='正体開示'), cut=t=>String(t||'').replace(/（.*?）|\(.*?\)/g,'').trim();
  const kind=cut((j||c||[])[2]); let pl=''; for(const m of P){ const x=String(m[3]||'').match(/^(所在地|生まれた場所|活動地)：(.+)$/); if(x){ pl=cut(x[2]); break; } }
  const pv=pvOf(i), L=[];
  if(pl&&kind) L.push(pl+'が生んだ'+kind,pl+'から来た'+kind); if(kind) L.push(kind+'界の暴れん坊',kind+'の名を背負う者',kind+'の星');
  if(pl) L.push(pl+'の刺客',pl+'の最終兵器'); if(pv) L.push(pv<1e4?'年間'+jn(pv)+'回の伏兵':'年間'+jn(pv)+'回の人気者'); if(!L.length) L.push('百科事典からの挑戦者');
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
function oshiGet(){ try{ const o=JSON.parse(localStorage.getItem(OSHI_KEY)||'null'); if(o&&typeof o==='object'&&o.R){ for(const x of Object.values(o.R)) if(x&&typeof x.nn==='string') x.nn=x.nn.replace(/の皮をかぶった何か$/,'の名を背負う者').replace(/^自称・最強の(.+)$/,'$1の星').replace(/^百科事典の迷い子$/,'百科事典からの挑戦者'); return o; } }catch(_){} return {cur:'',R:{}}; }
function oshiPut(o){ try{ localStorage.setItem(OSHI_KEY,JSON.stringify(o)); }catch(_){} }
const OSHI_T=[['w1','初勝利','はじめて勝った',x=>x.w>=1],['w10','二桁勝利','10勝した',x=>x.w>=10],['w30','歴戦の雄','30勝した',x=>x.w>=30],
  ['r3','三連勝','3連勝した',x=>(x.br||0)>=3],['r5','負け知らず','5連勝した',x=>(x.br||0)>=5],['ko','KOアーティスト','KO勝ちを5回した',x=>(x.ko||0)>=5],
  ['gk','大物食い','10倍以上読まれている記事に勝った',x=>(x.gk||0)>=1],['gk100','ジャイアントキリング','100倍以上読まれている記事に勝った',x=>(x.gm||0)>=100],
  ['up','下馬評破り','番狂わせで勝った',x=>(x.up||0)>=1],['l10','不屈','10敗しても看板を下ろさなかった',x=>x.l>=10],
  ['dh','ダークホース','今週のダークホースに載った',x=>!!x.dh],['ch','王者','王座戦で王座を取った',x=>!!x.ch]];
// 人気の推し（大物食いに入れない閲覧数）は、大物食い・ジャイアントキリング・ダークホースの代わりに、挑戦を受けて立つ側の称号
const OSHI_YK=DH_RATIO;   // 閲覧数が自分の10分の1以下の記事を「挑戦者」とみる（大物食いの裏返し）
const oshiBig=x=>(x.pv||0)>=DH_MAXPV;
const ykOf=(me,op)=>{ const a=pvOf(me), b=pvOf(op); return a>=DH_MAXPV&&b>0&&b*OSHI_YK<=a; };
const OSHI_TB=OSHI_T.map(a=>a[0]==='gk'?['yk','横綱相撲','閲覧数が10分の1以下の挑戦者を迎え撃ち、10勝した',x=>(x.yk||0)>=10]
  :a[0]==='gk100'?['ykr','土つかず','閲覧数が10分の1以下の挑戦者に、負けも引き分けもなく10連勝した',x=>(x.ykb||0)>=10]
  :a[0]==='dh'?['df','防衛','王者として王座を守った',x=>!!x.df]:a);
const oshiTL=x=>oshiBig(x)?OSHI_TB:OSHI_T;
function oshiTitles(x){ const nw=[]; x.t=x.t||{}; for(const [id,nm,,f] of oshiTL(x)) if(!x.t[id]&&f(x)){ x.t[id]=jstDay(); nw.push(nm); } return nw; }
// 試合の結果を推しの戦績に足す。同じ相手との勝敗は1回だけ（何度戦わせても結果は同じなので、連打で戦績を稼げないように）
function oshiNote(c,res){ const o=oshiGet(), t=o.cur, x=t&&o.R[t]; if(!x||!c||!c.an||!c.an.r) return null;
  const me=[c.ai,c.bi].find(i=>F[i]&&F[i][1]===t); if(me===undefined) return null; const op=me===c.ai?c.bi:c.ai, ot=F[op][1], w=c.an.r.w;
  if(!x.nn) x.nn=oshiNick(me); if(pvOf(me)) x.pv=pvOf(me); const out={x,me,op,dup:!!x.o[ot],nw:[]}; if(out.dup){ oshiPut(o); return out; }
  const k=w===null?'d':w===me?'w':'l'; x.o[ot]=k; out.k=k;
  if(k==='w'){ x.w++; x.run=(x.run||0)+1; x.br=Math.max(x.br||0,x.run); if(c.an.r.kind==='KO') x.ko=(x.ko||0)+1; if(c.an.upset) x.up=(x.up||0)+1;
    const g=gkOf(me,op); if(g){ x.gk=(x.gk||0)+1; x.gm=Math.max(x.gm||0,g); } if(ykOf(me,op)){ x.yk=(x.yk||0)+1; x.ykrun=(x.ykrun||0)+1; x.ykb=Math.max(x.ykb||0,x.ykrun); }
    const s=pvOf(op)/Math.max(1,pvOf(me))*(c.an.upset?2:1);   /* 名勝負：相手が自分より何倍読まれているか（番狂わせは2倍に見る）の大きい勝ち、上位3つ */
    x.b=[...(x.b||[]),{o:ot,od:F[op][0],s,u:c.an.upset?1:0,day:jstDay()}].sort((a,b)=>b.s-a.s).slice(0,3); }
  else { x.run=0; if(ykOf(me,op)){ x.ykrun=0; if(k==='l') out.kin=1; } if(k==='l') x.l++; else x.dr++; }
  if(res&&res.result==='win'&&res.challenger&&res.challenger.title===t) x.ch=1;
  out.nw=oshiTitles(x); oshiPut(o); return out; }
function oshiSet(i){ const o=oshiGet(), t=F[i][1], x=o.R[t]||{d:F[i][0],since:jstDay(),o:{},w:0,l:0,dr:0,t:{},b:[]}; if(!x.nn) x.nn=oshiNick(i); if(pvOf(i)) x.pv=pvOf(i); delete o.R[t]; o.R[t]=x; o.cur=t;
  const ks=Object.keys(o.R); for(const k of ks.slice(0,Math.max(0,ks.length-20))) delete o.R[k];   /* 前の推しの記録は、最近の20記事まで残す（戻せば続きから） */
  oshiPut(o); const c=current; if(c&&c.an&&(c.ai===i||c.bi===i)&&!(c.mode&&c.mode.replay)) oshiNote(c,c.mode&&c.mode.res); oshiDraw(); oshiCeremony(x); }
// 次の目標：まだ取っていない称号のうち、近いものから1つ（推しで何をすればいいかを、カードの上で分かるように）
const OSHI_G=[['w1','1勝する',x=>[x.w,1]],['gk','10倍以上読まれている記事に勝つ',x=>[x.gk||0,1]],['r3','3連勝する',x=>[x.run||0,3]],['w10','10勝する',x=>[x.w,10]],
  ['up','番狂わせで勝つ',x=>[x.up||0,1]],['dh','今週のダークホースに載る',null],['ko','KO勝ちを5回する',x=>[x.ko||0,5]],['r5','5連勝する',x=>[x.run||0,5]],
  ['gk100','100倍以上読まれている記事に勝つ',null],['ch','王座戦で王座を取る',null],['w30','30勝する',x=>[x.w,30]]];
const OSHI_GB=[['w1','1勝する',x=>[x.w,1]],['yk','挑戦者を迎え撃って10勝する',x=>[x.yk||0,10]],['r3','3連勝する',x=>[x.run||0,3]],['w10','10勝する',x=>[x.w,10]],
  ['up','番狂わせで勝つ',x=>[x.up||0,1]],['ko','KO勝ちを5回する',x=>[x.ko||0,5]],['r5','5連勝する',x=>[x.run||0,5]],['ykr','挑戦者に負けずに10連勝する',x=>[x.ykrun||0,10]],
  ['ch','王座戦で王座を取る',null],['df','王者として王座を守る',null],['w30','30勝する',x=>[x.w,30]]];
function oshiNext(x){ for(const [id,txt,f] of (oshiBig(x)?OSHI_GB:OSHI_G)){ if(x.t&&x.t[id]||id==='dh'&&!OLDP) continue; const T=oshiTL(x).find(a=>a[0]===id); const pr=f?f(x):null; return {nm:T?T[1]:'',txt,pr}; } return null; }
const OSHI_PVQ=new Set();   // 閲覧数を読み込み中の推し
function oshiDraw(){ const el=$('#oshi'); if(!el) return; const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(!x){ el.hidden=true; el.innerHTML=''; return; }
  if(x.pv===undefined&&!OSHI_PVQ.has(o.cur)){ const t=o.cur; OSHI_PVQ.add(t); loadTitle(t).then(i=>{ const o2=oshiGet(), y=o2.R[t]; if(!y) return; y.pv=i>=0?pvOf(i):0; oshiTitles(y); oshiPut(o2); if(o2.cur===t) oshiDraw(); }).catch(()=>{}); }
  if(THRONE&&THRONE.champ&&THRONE.champ.title===o.cur&&THRONE.champ.defenses>=1&&!x.df){ x.df=1; oshiTitles(x); oshiPut(o); }
  const TL=oshiTL(x).filter(a=>OLDP||a[0]!=='dh'||x.t&&x.t.dh), got=TL.filter(a=>x.t&&x.t[a[0]]), n=Object.keys(x.o).length, nx=oshiNext(x); el.hidden=false;
  el.innerHTML=`<div class="sechead"><h2>推し選手</h2><span>看板の記事に、戦績がたまっていく</span></div>
  ${x.nn?`<div class="oshi-nn">「${esc(x.nn)}」</div>`:''}<div class="oshi-nm">${esc(x.d)}</div>
  <div class="oshi-rec"><b>${x.w}</b>勝<b>${x.l}</b>敗${x.dr?`<b>${x.dr}</b>分`:''}<small>${n}記事と対戦・${esc(mdS(x.since))}から推し</small></div>${oshiBig(x)?`<div class="fsub">年間${jn(x.pv)}回読まれる人気記事。閲覧数が10分の1以下の記事を挑戦者として迎え、受けて立つ側</div>`:''}
  ${nx?`<div class="oshi-goal"><div class="og-h">次の目標</div><div class="og-t">${esc(nx.txt)}<small>称号「${esc(nx.nm)}」</small></div>${nx.pr?`<div class="og-bar" aria-label="${nx.pr[0]}／${nx.pr[1]}"><i style="width:${Math.min(100,nx.pr[0]/nx.pr[1]*100).toFixed(0)}%"></i><span>${Math.min(nx.pr[0],nx.pr[1])}／${nx.pr[1]}</span></div>`:''}</div>`:''}
  <div class="oshi-acts"><button type="button" class="btn big" id="oshigo">${oshiBig(x)?'挑戦者を迎え撃つ':'大物に挑ませる'}</button>
  <div class="go">${FREE?'<button type="button" class="btn" id="oshipick">相手を選ぶ</button>':''}<button type="button" class="btn" id="oshith">王座に挑ませる</button></div></div>
  <div class="oshi-msg fsub" aria-live="polite"></div>
  ${x.b&&x.b.length?`<details class="oshi-all"><summary>名勝負 ${x.b.length}</summary><div>${x.b.map((b,k)=>`<div class="oshi-b"><span>vs <b>${esc(b.od)}</b>${b.u?'<small>番狂わせ</small>':''}</span><button type="button" class="btn small" data-ob="${k}">観戦</button></div>`).join('')}</div></details>`:''}
  <details class="oshi-all"><summary>称号 ${got.length}／${TL.length}</summary><ul>${TL.map(a=>`<li class="${x.t&&x.t[a[0]]?'got':''}"><b>${esc(a[1])}</b><small>${esc(a[2])}</small></li>`).join('')}</ul></details>
  <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(o.cur)}" target="_blank" rel="noopener">${esc(x.d)} ↗</a></div>`;
  $('#oshigo').onclick=()=>oshiGo(false); if($('#oshipick')) $('#oshipick').onclick=()=>oshiGo(true); $('#oshith').onclick=()=>oshiThrone();
  el.querySelectorAll('[data-ob]').forEach(b=>b.onclick=async()=>{ const m=x.b[+b.dataset.ob]; if(m) pairGo(o.cur,m.o,el.querySelector('.oshi-msg')); }); }
// 王座に挑ませる：王座戦の欄を開き、挑戦する記事に推しを入れる（名前を入れて「挑戦する」は自分で押す）
function oshiThrone(){ const o=oshiGet(), note=$('#oshi .oshi-msg'); if(!o.cur) return; if(THRONE&&THRONE.champ&&THRONE.champ.title===o.cur){ if(note) note.textContent='推しは、いまの王者です'; return; } if(note) note.textContent=''; goThrone(o.cur); }
// 2つの記事を読み込んで、自由対戦の枠に入れて戦わせる（名勝負・ダークホースの観戦）
async function pairGo(a,b,note,from){ const say=t=>{ if(note) note.textContent=t; }; say('読み込んでいます…');
  let i=-1, j=-1; try{ [i,j]=await Promise.all([loadTitle(a),loadTitle(b)]); }catch(_){}
  if(i<0||j<0||BLOCK.has(i)||BLOCK.has(j)) return say('読み込めませんでした'); if(isChamp(i)||isChamp(j)) return say(FREE?'いまの王者が出る試合なので、自由対戦では観られません':'いまの王者が出る試合なので、いまは観られません');
  say(''); sel[0]=i; sel[1]=j; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); if(from) ORIG={k:from}; startBattle(); }
async function oshiGo(pick){ const o=oshiGet(), x=o.R[o.cur], note=$('#oshi .oshi-msg'), say=t=>{ if(note) note.textContent=t; }; if(!x) return;
  let me=-1; try{ me=await loadTitle(o.cur); }catch(_){} if(me<0||BLOCK.has(me)) return say('推しの記事を読み込めませんでした'); if(isChamp(me)) return say(FREE?'いまの王者なので、自由対戦には出られません':'いまの王者なので、ここでは戦えません');
  if(pick){ say(''); sel[0]=me; sel[1]=null; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); setTimeout(()=>{ const e=$('#in1'); if(e) e.focus({preventScroll:true}); },450); return; }
  say('相手を探しています…'); let op=-1;   /* 相手：よく読まれている記事から、まだ戦っていないものを選ぶ（大物食いの機会） */
  if(oshiBig(x)){ for(let k=0;k<20&&op<0;k++){ let i=-1; try{ i=await rnd([me]); }catch(_){} if(i>=0&&i!==me&&!x.o[F[i][1]]&&!BLOCK.has(i)&&!isChamp(i)&&ykOf(me,i)) op=i; } }   /* 人気の推し：閲覧数が10分の1以下の記事から、まだ戦っていない挑戦者を選ぶ */
  else for(let k=0;k<12&&op<0;k++){ const t=POPULAR[Math.floor(Math.random()*POPULAR.length)]; if(!t||t===o.cur||x.o[t]||NORAND.has(t)) continue; try{ const i=await loadTitle(t); if(i>=0&&i!==me&&!BLOCK.has(i)&&!isChamp(i)) op=i; }catch(_){} }
  if(op<0){ try{ op=await rnd([me]); }catch(_){} } if(op<0) return say('相手を読み込めませんでした');
  say(''); sel[0]=me; sel[1]=op; streak={idx:null,n:0}; renderPick(0); renderPick(1); updateFight(); startBattle(); }
// 試合が終わったとき：大物食いならダークホースに送り、推しが出ていれば戦績に足す
function dhOshiAfter(c,M){ const D={}; if(!c||!c.an||!c.an.r||(M&&M.replay)) return D; const w=c.an.r.w;
  if(w!==null){ const l=w===c.ai?c.bi:c.ai, g=gkOf(w,l); if(g){ D.gk=g; D.w=w; D.l=l;
    dhSend(w,l).then(j=>{ const s=$('#dhst'); if(!s||current!==c||!j||!j.ok||!OLDP) return; s.innerHTML='<a href="#dh" class="dh-go">'+(j.rank?'今週のダークホース '+j.rank+'位':'今週のダークホースへ')+'</a>'; DHJ=null; }); } }
  try{ D.oshi=oshiNote(c,M&&M.res); }catch(_){} if(D.oshi) setTimeout(oshiDraw,0); return D; }
function dhLines(D){ let h=''; if(!D) return h;
  if(D.gk) h+=`<div class="sub dh-hit">🐎 大物食い！ 年間${jn(pvOf(D.w))}回読まれる${esc(F[D.w][0])}が、${jn(pvOf(D.l))}回の${esc(F[D.l][0])}を倒した <span id="dhst"></span></div>`;
  const X=D.oshi; if(X){ const x=X.x, k=X.dup?'':X.k, ML={w:['勝った！','推しが勝つと、なぜか自分が誇らしい','勝利。看板に恥じない戦いでした'],l:['敗れた。','それでも、看板は下ろさない','負けた。推しは、負けても推し'],d:['引き分け。','推しは、倒れていない']}[k];
    const msg=X.dup?'この相手との勝敗は記録ずみ':X.kin?'挑戦者の金星<small>見事な挑戦でした。横綱にも負ける日はある</small>':ML[0]+'<small>'+esc(ML[1+hash('or/'+F[X.op][1])%(ML.length-1)])+'</small>';
    h+=`<div class="oshi-res${k==='w'?' win':k==='l'?' lose':''}"><div class="or-h"><span class="or-rib">★推し</span>${esc(F[X.me][0])}${x.nn?`<small>「${esc(x.nn)}」</small>`:''}</div><div class="or-m">${msg}</div><div class="or-rec">通算 <b>${x.w}</b>勝<b>${x.l}</b>敗${x.dr?`<b>${x.dr}</b>分`:''}</div>${X.nw.length?`<div class="or-t">${X.nw.map(n=>`<span>🏆 ${esc(n)}</span>`).join('')}</div>`:''}${(()=>{ const nx=oshiNext(x); return nx?`<div class="or-nx">次の目標：${esc(nx.txt)}${nx.pr?`（${Math.min(nx.pr[0],nx.pr[1])}／${nx.pr[1]}）`:''}</div>`:''; })()}<div class="or-go"><button type="button" class="btn small oshi-back">推しのカードへ</button></div></div>`; }
  return h; }
// 推しにする：記事へのリンクと見分けられるよう、記事名は上に出し、その下に「★ 推しにする」のボタン（青・赤の2つ）
function oshiOps(ai,bi,M){ if(M&&M.replay) return ''; const cur=oshiGet().cur; if(!cur&&!OLDP) return '';
  const one=(i,c)=>`<div class="oo ${c}"><span class="oo-n">${esc(F[i][0])}</span>${F[i][1]===cur?'<span class="oo-cur">★ 推し</span>':BLOCK.has(i)?'':`<button type="button" class="btn small" data-oshi="${i}">★ 推しにする</button>`}</div>`;
  return `<div class="oshiops">${one(ai,'A')}${one(bi,'B')}</div>`; }
let DHJ=null;
// 今日の一戦をまだ見ていない人には、今日の組み合わせの行を伏せる（予想の前に勝敗が分からないように）
const dhHide=r=>{ try{ if(typeof TD==='undefined'||!TD||TD.day!==jstDay()) return false; const me=tdLoad()[TD.day]||{}; if(me.done) return false;
  const p=new Set([F[TD.a][1],F[TD.b][1]]); return p.has(r.t)&&p.has(r.bt); }catch(_){ return false; } };
const dhMask=k=>`<div class="dh-row"><span class="dh-rk">${k+1}</span><div class="dh-b"><div><b>今日の一戦から</b></div><div class="dh-s">今日の一戦を観ると開く</div></div></div>`;
async function dhDraw(fresh){ const el=$('#dh'); if(!el||!API) return; let j=null;
  try{ j=await fetch(API+'/api/dh'+(fresh||!DHJ?'?t='+Date.now():'')).then(r=>r.ok?r.json():null); }catch(_){}
  if(!j||!j.rows){ if(!el.dataset.ok) el.innerHTML='<div class="fsub">読み込めませんでした</div>'; return; } DHJ=j; el.dataset.ok=1;
  let nm=''; try{ nm=localStorage.getItem('hk-name')||''; }catch(_){}
  const row=(r,k)=>`<div class="dh-row"><span class="dh-rk">${k+1}</span><div class="dh-b"><div><b>${esc(r.d)}</b><small class="nw">年間${jn(r.pv)}回</small></div><div class="dh-g"><b>${jn(Math.round(r.g))}倍</b>の相手、${esc(r.bd)}<span class="nw">（年間${jn(r.bpv)}回）</span>に勝った</div><div class="dh-s">倒した大物 ${r.n}　<span class="nw">見つけた人：${esc(r.who)}</span></div></div><button type="button" class="btn small" data-dh="${k}">観戦</button></div>`;
  const P=j.prev&&j.prev.rows||[];
  el.innerHTML=`<div class="sechead"><h2>今週のダークホース</h2><span>あまり読まれていない記事の大物食い</span></div>
  <div class="dh-wk">${esc(mdS(j.week))}〜${esc(mdS(j.end))}　自分より何倍も読まれている相手に勝った、格差の大きい順</div>
  <div>${j.rows.length?j.rows.map((r,k)=>dhHide(r)?dhMask(k):row(r,k)).join(''):'<p class="fsub">今週はまだいません。あまり読まれていない記事で、よく読まれている記事に勝つと載ります。</p>'}</div>
  ${P.length?`<div class="dh-prev"><div class="dh-fh">先週のダークホース</div>${P.map((r,k)=>`<div>${k+1}位 <b>${esc(r.d)}</b>　${jn(Math.round(r.g))}倍の${esc(r.bd)}に勝った　見つけた人：${esc(r.who)}</div>`).join('')}</div>`:''}
  <div class="oshi-msg fsub" aria-live="polite"></div>
  <label class="dh-name">見つけた人として載る名前<input id="dhN" maxlength="16" placeholder="名無し" value="${esc(nm)}" autocomplete="off"></label>`;
  el.querySelectorAll('[data-dh]').forEach(b=>b.onclick=()=>{ const r=j.rows[+b.dataset.dh]; if(r) pairGo(r.t,r.bt,el.querySelector('.oshi-msg'),'dh'); });
  $('#dhN').onchange=e=>{ const v=e.target.value.trim(); try{ if(v) localStorage.setItem('hk-name',v); else localStorage.removeItem('hk-name'); }catch(_){} };
  const o=oshiGet(), x=o.cur&&o.R[o.cur]; if(x&&!x.dh&&j.rows.some(r=>r.t===o.cur)){ x.dh=1; oshiTitles(x); oshiPut(o); oshiDraw(); } }
{ const d=$('#dhx'); if(d) d.addEventListener('toggle',()=>{ if(d.open) dhDraw(); }); }
document.addEventListener('click',e=>{ const t=e.target; if(!t||!t.closest) return;
  const a=t.closest('[data-oshi]'); if(a){ e.preventDefault(); const i=+a.dataset.oshi; if(!F[i]) return; oshiSet(i); const r=a.closest('.oshiops'); if(r&&current){ const g=document.getElementById('ring'), st=g?g.scrollTop:0, y0=r.getBoundingClientRect().top; r.outerHTML=oshiOps(current.ai,current.bi,current.mode);
    const fix=()=>{ const n=g&&g.querySelector('.oshiops'); if(n) g.scrollTop=st+(n.getBoundingClientRect().top-y0)+(g.scrollTop-st); }; fix(); requestAnimationFrame(fix); } return; }
  if(t.closest('.oshi-back')){ e.preventDefault(); oshiDraw(); const o=$('#oshi'); if(o) o.scrollIntoView({behavior:'smooth',block:'start'}); return; }
  const g=t.closest('.dh-go'); if(g){ e.preventDefault(); const d=$('#dh'); if(d){ const x=$('#dhx'); if(x) x.open=true; d.scrollIntoView({behavior:'smooth',block:'start'}); dhDraw(true); } } });
oshiDraw();

/* ---------- 試合のレイヤー：開く・閉じる・戻る操作 ---------- */
let RINGPUSH=false, RINGQ='', RINGIGN=false, HALLRET=false;
const RINGT0=/ ― 百科拳典$/.test(document.title)?"百科拳典（ひゃっかけんてん）｜Wikipediaの記事どうしが事実で戦うブラウザゲーム":document.title;   // 閉じたときのページの題名（共有リンクから来たときは、試合の題名になっているので戻す）
try{ history.scrollRestoration='manual'; }catch(_){}
const ringEl=()=>document.getElementById('ring');
const ringOn=()=>{ const r=ringEl(); return !!(r&&!r.hidden); };
const ringBase=()=>{ const u=new URL(location.href); ['a','b','c','today','d','from'].forEach(k=>u.searchParams.delete(k)); return u.pathname+u.search; };
// pop：戻る操作で閉じたとき（履歴はもう戻っている）
function ringClose(pop){ const r=ringEl(); if(!r||r.hidden) return; try{ clearInterval(timer); }catch(_){} try{ introGone(); fellGone(); skGone(); }catch(_){} r.hidden=true; r.classList.remove('lead'); document.title=RINGT0;
  if(HALLRET){ HALLRET=false; setTimeout(()=>openHall(),400); }
  { const L=current&&current.orig&&current.orig.live; if(L&&L.done){ const f=L.done; L.done=null; setTimeout(f,0); } }   // 大物との試合を閉じたら、カメラへ戻る
  if(pop) return; if(RINGPUSH){ RINGPUSH=false; RINGIGN=true; history.back(); } else { try{ history.replaceState(null,'',ringBase()); }catch(_){} } }
{ const sb=startBattle; startBattle=function(...a){ let pushed=false;
    if(!RINGPUSH){ try{ const here=location.pathname+location.search, base=ringBase(); if(here!==base) history.replaceState(null,'',base); history.pushState({hk:'ring'},'',here); RINGPUSH=pushed=true; }catch(_){} }
    const out=sb.apply(this,a); RINGQ=location.search; try{ if(current&&F[current.ai]&&F[current.bi]) document.title=F[current.ai][0]+' vs '+F[current.bi][0]+' ― 百科拳典'; }catch(_){}
    if(pushed&&!ringOn()){ RINGPUSH=false; RINGIGN=true; history.back(); }   // 試合が始まらなかったときは、積んだ履歴を戻す
    return out; }; }
addEventListener('popstate',()=>{ if(RINGIGN){ RINGIGN=false; return; } if(RINGPUSH&&ringOn()&&location.search!==RINGQ){ RINGPUSH=false; ringClose(true); } });
document.addEventListener('click',e=>{ const b=e.target&&e.target.closest&&e.target.closest('.ringx'); if(b){ e.preventDefault(); ringClose(); } });
// トップの欄へ移るときは、先に覆いを閉じる。覆いそのものへ移るときは、覆いのいちばん上へ
{ const siv=Element.prototype.scrollIntoView; Element.prototype.scrollIntoView=function(...a){ const r=ringEl();
    if(r&&!r.hidden){ if(this===r){ r.scrollTo({top:0}); return; } if(!r.contains(this)) ringClose(); }
    return siv.apply(this,a); }; }

/* ---------- 下から出るシート（dialog）：ブラウザの戻るで閉じる ---------- */
{ const sm=HTMLDialogElement.prototype.showModal; let n=0;
  HTMLDialogElement.prototype.showModal=function(...a){ const r=sm.apply(this,a); const d=this;
    try{ if(!d._hkst){ const st={hkdlg:++n}; history.pushState(st,'',location.href); d._hkst=st;
      d.addEventListener('close',()=>{ const st0=d._hkst; d._hkst=null; if(d._hkpop){ d._hkpop=false; return; }
        setTimeout(()=>{ try{ if(history.state&&history.state.hkdlg===st0.hkdlg) history.back(); }catch(_){} },0); },{once:true}); } }catch(_){}
    return r; };
  addEventListener('popstate',()=>{ const ds=[...document.querySelectorAll('dialog[open]')].filter(d=>d._hkst); const d=ds[ds.length-1]; if(d){ d._hkpop=true; d.close(); } }); }

renderRec();
(async()=>{ try{
  const [m,ex]=await Promise.all([fetch(HKD+'data/meta.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.json()), fetch(HKD+'data/exclude.json?t='+Date.now(),{cache:'no-store'}).then(r=>r.ok?r.json():[]).catch(()=>[])]);
  N=m.n-(m.hold||0); NB=m.nb; VER=m.build||m.asof; wdDraw(); POPULAR=m.popular||[]; EXCL=new Set(ex); setCount(); famToday(); mineInit(); todayInit(); dgInit();
  const nrP=Promise.all([norandGet(),holdsGet()]).then(([a,h])=>{ NORAND=new Set([...a,...h]); }).catch(()=>{});
  const shared=await openShared(); { const r=$('#ring'); if(r&&r.dataset.pre&&!current){ r.hidden=true; r.innerHTML=''; r.classList.remove('lead'); } } if(shared) return;   // サーバーが書き込んだ試合のはじまりは、再生できなかったときは消す
  const [x,y]=await Promise.all([rnd([],1),rnd([],1)]); await nrP;   // 2記事を同時に読む。ランダムに出さない記事に当たっていたら引き直す
  sel[0]=NORAND.has(F[x][1])?await rnd([y],1):x; sel[1]=(y===sel[0]||NORAND.has(F[y][1]))?await rnd([sel[0]],1):y;
}catch(e){ $('#pickA').innerHTML='<div class="empty">記事データを読み込めませんでした。ページを再読み込みしてください。</div>'; return; }
  renderPick(0); renderPick(1); updateFight(); loadThrone(); })();
/* ---------- モノを撮って、本日の大物を倒す（2026-12-24 試作） ---------- */
/* ---------- 拾った言葉（この端末だけ。hk-words = {記事名:[表示名, 初めて拾った日, 最後に拾った時刻]}） ---------- */
const WD_KEY='hk-words', WD_MAX=3000; let WDSEL='', WDCLR=false, MCSEL='';
const wdGet=()=>{ try{ const o=JSON.parse(localStorage.getItem(WD_KEY)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const wdList=()=>Object.entries(wdGet()).filter(e=>Array.isArray(e[1])).sort((a,b)=>(b[1][2]||0)-(a[1][2]||0));
// 初めて拾った言葉なら true
function wdAdd(t,nm,pf,pw,sh){ const o=wdGet(), h=Object.prototype.hasOwnProperty.call(o,t)&&Array.isArray(o[t])&&o[t][3]?o[t]:null, nw=!h; o[t]=[nm,nw?jstDay():h[1],Date.now(),pf,pw,VER,sh||h&&h[6]||(TIX[t]>=0?MC_V+mcRule(t,GEN[TIX[t]]):'')]; const ks=Object.keys(o); if(ks.length>WD_MAX){ ks.sort((a,b)=>(o[a][3]?1:0)-(o[b][3]?1:0)||(o[a][2]||0)-(o[b][2]||0)); for(const k of ks.slice(0,ks.length-WD_MAX)) delete o[k]; } try{ localStorage.setItem(WD_KEY,JSON.stringify(o)); }catch(_){} wdDraw(); return nw; }
/* 図鑑：撮ったモノだけを並べる（hk-words の4つ目に、サーバーが付けた「撮った証し」がある記事）。写真は hk-mono に小さくして残す */
const MN_KEY='hk-mono', MN_MAX=200, MN_GOAL=[10,30,50,100,200,300,500];
const mnGet=()=>{ try{ const o=JSON.parse(localStorage.getItem(MN_KEY)||'{}'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }catch(_){ return {}; } };
const mnProof=t=>{ const x=wdGet()[t]; return Array.isArray(x)&&typeof x[3]==='string'?x[3]:''; }, mnList=()=>wdList().filter(e=>e[1][3]);
function mnSave(o){ const W=wdGet(), at=t=>W[t]?W[t][2]||0:0, ks=Object.keys(o).filter(t=>W[t]).sort((a,b)=>at(b)-at(a)); let n=Math.min(MN_MAX,ks.length);
  for(;;){ try{ localStorage.setItem(MN_KEY,JSON.stringify(Object.fromEntries(ks.slice(0,n).map(t=>[t,o[t]])))); return; }catch(_){ if(!n) return; n=n>>1; } } }   // 端末の空きが足りなければ、古い写真から減らす
function mnPut(t,c){ try{ const k=document.createElement('canvas'); k.width=k.height=128; const x=k.getContext('2d'); x.imageSmoothingQuality='high'; x.drawImage(c,0,0,128,128); mnSave({...mnGet(),[t]:k.toDataURL('image/jpeg',.7)}); }catch(_){} }
const mnPic=(P,t,nm)=>`<span class="ph">${/^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(P[t]||'')?`<img src="${P[t]}" alt="">`:`<i>${esc([...nm][0]||'')}</i>`}</span>`;
const mnPw=x=>`<span class="pwt">${x[4]>0&&x[5]===VER?`戦闘力<br><b>${scNum(x[4])}</b>`:''}</span>`;   // データが新しくなったら測り直す
async function mnFill(L){ if(mnFill.on||!VER) return; const need=L.filter(([t,x])=>!(x[4]>0&&x[5]===VER)||mcNeed(t,x)).slice(0,60); if(!need.length) return; mnFill.on=true; const got={};
  for(const [t] of need){ try{ const i=await loadTitle(t); if(i>=0) got[t]=[scPw(i),MC_V+mcRule(t,GEN[i])]; }catch(_){} } mnFill.on=false; if(!Object.keys(got).length) return; const o=wdGet(); for(const t in got) if(o[t]){ o[t][4]=got[t][0]; o[t][5]=VER; if(mcNeed(t,o[t])) o[t][6]=got[t][1]; } wdPut(o); const dl=$('#wddlg'); if(dl&&dl.open) wdOpen(); wdDraw(); }
/* 図鑑の棚 */
const MC=[["f","食べもの・飲みもの","食品|弁当|おにぎり|飯|パン|食パン|メロンパン|あんパン|クロワッサン|ベーグル|ドーナツ|サンドイッチ|ハンバーガー|ホットドッグ|ピザ|パスタ|スパゲッティ|うどん|蕎麦|ラーメン|カップ麺|カップヌードル|インスタントラーメン|焼きそば|素麺|カレーライス|カレー|牛丼|寿司|刺身|天ぷら|豚カツ|から揚げ|フライドチキン|フライドポテト|ポテトチップス|コロッケ|ハンバーグ|ステーキ|焼肉|焼き鳥|餃子|焼売|中華まん|たこ焼き|お好み焼き|おでん|味噌汁|スープ|シチュー|サラダ|オムライス|チャーハン|納豆|豆腐|油揚げ|漬物|梅干し|キムチ|海苔|鶏卵|卵|ゆで卵|目玉焼き|卵焼き|食肉|牛肉|豚肉|鶏肉|ハム|ソーセージ|ベーコン|蒲鉾|竹輪|魚肉ソーセージ|チーズ|バター|マーガリン|ヨーグルト|牛乳|クリーム (食品)|アイスクリーム|ソフトクリーム|かき氷|ゼリー|ケーキ|ショートケーキ|チョコレート|クッキー|ビスケット|クラッカー (食品)|煎餅|飴|キャンディ|チューインガム|グミ|ポップコーン|スナック菓子|菓子|和菓子|大福|団子|どら焼き|たい焼き|羊羹|饅頭|餅|カステラ|ホットケーキ|ワッフル|マカロン|シュークリーム|醤油|味噌|塩|砂糖|コショウ|酢|みりん|マヨネーズ|ケチャップ|マスタード|ワサビ|唐辛子|七味唐辛子|ソース (調味料)|ウスターソース|油脂|サラダ油|オリーブ・オイル|ごま油|蜂蜜|ジャム|ピーナッツバター|小麦粉|米|玄米|もち米|ダイズ|アズキ|種実類|アーモンド|ラッカセイ|クルミ|カシューナッツ|リンゴ|バナナ|ウンシュウミカン|オレンジ|レモン|ライム|グレープフルーツ|ブドウ|イチゴ|メロン|スイカ|モモ|ナシ|カキノキ|サクランボ|キウイフルーツ|パイナップル|マンゴー|アボカド|ブルーベリー|果物|野菜|トマト|ミニトマト|キュウリ|ナス|ピーマン|パプリカ|キャベツ|レタス|ハクサイ|ホウレンソウ|コマツナ|ブロッコリー|カリフラワー|ダイコン|ニンジン|ゴボウ|タマネギ|ネギ|ニンニク|ショウガ|ジャガイモ|サツマイモ|サトイモ|ナガイモ|カボチャ|トウモロコシ|枝豆|もやし|シイタケ|エノキタケ|ブナシメジ|エリンギ|マイタケ|キノコ|レンコン|アスパラガス|セロリ|パセリ|水|ミネラルウォーター|茶|緑茶|麦茶|烏龍茶|紅茶|抹茶|ほうじ茶|コーヒー|缶コーヒー|カフェ・オ・レ|カプチーノ|ココア|ジュース|炭酸飲料|コーラ (飲料)|コカ・コーラ|サイダー|ラムネ (清涼飲料)|スポーツドリンク|栄養ドリンク|清涼飲料水|豆乳|ビール|発泡酒|ワイン|日本酒|焼酎|ウイスキー|カクテル|酒|梅酒|缶詰|レトルト食品|冷凍食品|インスタント食品|シリアル食品|コーンフレーク|オートミール|ふりかけ|ティーバッグ|サプリメント|タピオカ|サラダドレッシング|丼物|カスタードプディング"],["k","台所と食器","箸|割り箸|スプーン|フォーク (食器)|ナイフ|食器|茶碗|皿|椀|マグカップ|コップ|ワイングラス|ジョッキ|急須|ポット|魔法瓶|水筒|弁当箱|やかん|鍋|土鍋|圧力鍋|フライパン|中華鍋|玉子焼き鍋|包丁|まな板|ざる|ボウル|しゃもじ|お玉杓子|フライ返し|トング|泡立て器|おろし器|ピーラー|計量カップ|計量スプーン|栓抜き|缶切り|コルクスクリュー|茶筅|すり鉢|菜箸|アルミ箔|クッキングシート|たわし|スポンジ|お盆|重箱|徳利|猪口|ストロー|ペットボトル|瓶|缶|アルミ缶|ミルクカートン|紙コップ|爪楊枝|落とし蓋|流し台|焜炉|七輪|コーヒーミル|コーヒーフィルター|調理|タイマー|ホットプレート|グラス (食器)|コースター (食器)|食品用ラップフィルム"],["h","家具と日用品","椅子|机|テーブル (家具)|炬燵|ソファ|ベンチ|座布団|クッション|ベッド|布団|枕|毛布|マットレス|本棚|棚|箪笥|押入れ|引き出し|食器棚|下駄箱|鏡|カーテン|ブラインド|障子|襖|畳|絨毯|マット|ごみ箱|ゴミ袋|箒|塵取り|雑巾|モップ|バケツ|洗濯ばさみ|洗濯板|ハンガー|物干し|洗剤|合成洗剤|柔軟剤|漂白剤|石鹸|シャンプー|リンス|歯ブラシ|歯磨剤|歯間ブラシ|デンタルフロス|タオル|手拭|ティッシュペーパー|トイレットペーパー|綿棒|剃刀|櫛|ブラシ|爪切り|耳掻き|化粧品|口紅|香水|クリーム (基礎化粧品)|日焼け止め|便器|便所|日本の便所|浴槽|風呂|シャワー|蛇口|洗面器|花瓶|植木鉢|ろうそく|線香|蚊取り線香|マッチ|ライター|段ボール|箱|籠|平安伸銅工業|仏壇|位牌|絆創膏|包帯|錠剤|体温計|体重計|マスク|殺虫剤|消臭剤|救急箱|カレンダー|時計|掛時計|目覚まし時計|砂時計|灰皿|たばこ|電子たばこ|おむつ|哺乳瓶|乳母車|額縁|風鈴|うちわ|扇子|湯たんぽ|懐炉|鍵|南京錠|錠前|窓|消火器|ウェットティッシュ|医薬品|扉|寝具"],["e","家電と機械","テレビ|テレビ受像機|薄型テレビ|パーソナルコンピュータ|ノートパソコン|スマートフォン|携帯電話|フィーチャーフォン|固定電話|電話機|電話|ファクシミリ|プリンター|複写機|イメージスキャナ|ディスプレイ (コンピュータ)|キーボード (コンピュータ)|マウス (コンピュータ)|タッチパッド|ルーター|無線LAN|USBフラッシュドライブ|ハードディスクドライブ|ソリッドステートドライブ|SDメモリーカード|光ディスク|コンパクトディスク|DVD|ACアダプタ|二次電池|充電器|乾電池|電池|リチウムイオン二次電池|電線|配線用差込接続器|テーブルタップ|リモコン|冷蔵庫|洗濯機|衣類乾燥機|電子レンジ|オーブン|オーブンレンジ|オーブントースター|トースター|炊飯器|電気ポット|コーヒーメーカー|ミキサー (調理器具)|フードプロセッサー|食器洗い機|掃除機|掃除用ロボット|ルンバ|エア・コンディショナー|扇風機|サーキュレータ|電気ストーブ|ストーブ|石油ストーブ|ファンヒーター|加湿器|空気清浄機|除湿機|アイロン|ヘアドライヤー|電動歯ブラシ|ミシン|照明|電球|LED照明|蛍光灯|懐中電灯|ランプ (照明器具)|ランタン|電気スタンド|カメラ|デジタルカメラ|一眼レフカメラ|ミラーレス一眼カメラ|インスタントカメラ|ビデオカメラ|レンズ|写真レンズ|三脚|スピーカー|ヘッドフォン|マイクロフォン|ラジオ|ラジオカセットレコーダー|レコードプレーヤー|音響機器|アンプ (音響機器)|スマートスピーカー|ゲーム機|ニンテンドーDS|Nintendo Switch|PlayStation 4|PlayStation 5|ゲームコントローラ|ゲームボーイ|ゲームパッド|電卓|ロボット|自動販売機|現金自動預け払い機|火災報知機|インターホン|給湯器|換気扇|プロジェクタ|顕微鏡|望遠鏡|双眼鏡|血圧計|3Dプリンター|集積回路|プリント基板|太陽電池|マッサージチェア|タブレット (コンピュータ)|電動機|内燃機関|無人航空機"],["s","文具と道具","鉛筆|色鉛筆|シャープペンシル|ボールペン|万年筆|サインペン|蛍光ペン|マジックインキ|筆|筆ペン|クレヨン|絵具|消しゴム|修正液|定規|三角定規|分度器|コンパス|はさみ|カッターナイフ|接着剤|瞬間接着剤|スティックのり|セロハンテープ|粘着テープ|ガムテープ|マスキングテープ|ステープラー|クリップ|画鋲|付箋|ノートブック|手帳|メモ帳|紙|折り紙|封筒|切手|はがき|年賀状|印章|朱肉|筆箱|ファイル (文具)|文房具|本|辞典|教科書|雑誌|漫画|新聞|絵本|文庫本|地図|栞|黒板|ホワイトボード|チョーク|地球儀|そろばん|硯|墨|紙幣|硬貨|貨幣|五円硬貨|十円硬貨|百円硬貨|五百円硬貨|クレジットカード|ICカード|Suica|PASMO|名刺|領収書|ドライバー (工具)|ねじ|釘|槌|鋸|ペンチ|レンチ|モンキーレンチ|六角棒スパナ|電気ドリル|やすり|紙やすり|メジャー (測定機器)|水準器|鉋|鑿|斧|鎌|鍬|シャベル|じょうろ|熊手|軍手|梯子|ロープ|紐|糸|針|安全ピン|輪ゴム|ゴム|工具|道具|ホース|台車|鎖|結束バンド|刷毛|磁石|方位磁針|秤|温度計|試験管|ビーカー|フラスコ|注射器|聴診器|糊 (文具)|バインダー (文房具)|ニッパー (工具)|ドリル (工具)|ボタン (服飾)|ワイヤーロープ|フェルトペン"],["w","身につけるもの","被服|シャツ|Tシャツ|ワイシャツ|ポロシャツ|ブラウス|セーター|カーディガン|スウェット|ジャケット|ダウンジャケット|背広|ベスト|ズボン|ジーンズ|半ズボン|ショートパンツ|スカート|ワンピース|ドレス|和服|浴衣|帯|羽織|袴|法被|パジャマ|エプロン|割烹着|白衣|学生服|セーラー服|制服|下着|ブラジャー|靴下|ストッキング|タイツ|レギンス|水着|レインコート|靴|スニーカー|革靴|ブーツ|長靴|ハイヒール|パンプス|サンダル|スリッパ|草履|下駄|足袋|上履き|帽子|野球帽|麦わら帽子|ニット帽|ヘルメット|手袋|スカーフ|ネクタイ|ボウ|ベルト (服飾)|ハンカチ|傘|眼鏡|サングラス|コンタクトレンズ|腕時計|スマートウォッチ|Apple Watch|指輪|ネックレス|イヤリング|ピアス|ブレスレット|バッジ|ヘアピン|鞄|リュックサック|ランドセル|トートバッグ|マイバッグ運動|レジ袋|巾着|風呂敷|スーツケース|財布|キーホルダー|ストラップ|お守り|数珠|杖|靴べら|サスペンダー|宝石|ゴーグル|パーカー (衣類)|コート (衣服)|ストール (衣服)|ブローチ (装身具)|かつら (装身具)|襟巻き"],["p","遊びと楽器","玩具|ぬいぐるみ|人形|雛祭り|フィギュア|テディベア|レゴ|積木|ブロック|プラモデル|ガンプラ|トミカ|プラレール|鉄道模型|ラジコン|ルービックキューブ|ジグソーパズル|パズル|けん玉|独楽|ヨーヨー|めんこ|ビー玉|おはじき|お手玉|凧|紙飛行機|シャボン玉|風船|花火|線香花火|トランプ|タロット|百人一首|花札|将棋|囲碁|碁石|チェス|オセロ (ボードゲーム)|麻雀|麻雀牌|サイコロ|ボードゲーム|トレーディングカード|ポケモンカードゲーム|トレーディングカードゲーム|こけし|だるま|招き猫|赤べこ|ボール|サッカーボール|バスケットボール|バレーボール|テニスボール|ゴルフ|野球ボール|バット (野球)|野球|ラケット|テニス|卓球|バドミントン|クラブ (ゴルフ用具)|スケートボード|スキー板|スキー|スノーボード|サーフィン|鉄亜鈴|バーベル|ヨーガ|縄跳び|フライングディスク|竹刀|釣り竿|ルアー|リール (釣具)|テント|寝袋|楽器|ギター|エレクトリック・ギター|アコースティック・ギター|クラシック・ギター|エレクトリックベース|ウクレレ|ヴァイオリン|チェロ|ピアノ|グランドピアノ|アップライトピアノ|電子ピアノ|キーボード (楽器)|電子オルガン|オルガン|アコーディオン|ハーモニカ|リコーダー|フルート|クラリネット|サクソフォーン|トランペット|トロンボーン|ホルン|ドラムセット|太鼓|和太鼓|カスタネット|タンバリン|トライアングル|木琴|鉄琴|マリンバ|三味線|箏|尺八|オカリナ|オルゴール|メトロノーム|レコード|楽譜|絵画|油彩|水彩|版画|浮世絵|書道|掛軸|彫刻|銅像|仏像|仮面|写真|ポスター|トロフィー|メダル|カプセルトイ|ガシャポン|ブランコ|すべり台|シーソー|ジャングルジム|鉄棒|砂場|陶磁器|土偶|盆栽|ミニカー (玩具)|UNO (ゲーム)|かるた|グラブ (野球)"],["v","乗りもの","自動車|乗用車|軽自動車|セダン|スポーツカー|スポーツ・ユーティリティ・ビークル|ミニバン|電気自動車|ハイブリッドカー|貨物自動車|ダンプカー|トラックミキサ|バス (交通機関)|路線バス|タクシー|救急車|消防車|パトロールカー|オートバイ|スクーター|原動機付自転車|自転車|ロードバイク|マウンテンバイク|電動アシスト自転車|三輪車|一輪車|キックスケーター|車椅子|電車|鉄道車両|新幹線|蒸気機関車|機関車|電気機関車|地下鉄|路面電車|モノレール|索道|ケーブルカー|飛行機|航空機|旅客機|ヘリコプター|気球|熱気球|飛行船|船|帆船|ヨット|旅客船|フェリー|漁船|ボート|カヌー|カヤック|潜水艦|ロケット|スペースシャトル|建設機械|油圧ショベル|ブルドーザー|クレーン|フォークリフト|トラクター|馬車|人力車|タイヤ|車輪|ナンバープレート|ショッピングカート|エレベーター|エスカレーター|そり|観覧車|ローラーコースター|メリーゴーラウンド|ステアリング・ホイール|コンバインハーベスター"],["b","建物と街","建築物|住宅|家屋|一軒家|マンション|アパート|超高層建築物|塔|城|天守|寺院|神社|鳥居|教会|教会堂|灯籠|狛犬|五重塔|学校|学校施設|病院|図書館|博物館|美術館|水族館|動物園|体育館|野球場|スタジアム|コンビニエンスストア|スーパーマーケット|百貨店|レストラン|喫茶店|居酒屋|銀行|郵便局|交番|警察署|消防署|工場|倉庫|駐車場|ガソリンスタンド|鉄道駅|プラットホーム|線路 (鉄道)|踏切|空港|港湾|灯台|消火栓|橋|吊橋|横断歩道橋|トンネル|道路|高速道路|交差点|横断歩道|歩道|交通信号機|道路標識|カーブミラー|街灯|電柱|マンホール|マンホールの蓋|郵便ポスト|公衆電話|電話ブース|バス停留所|看板|旗|国旗|公園|噴水|階段|屋根|瓦|煉瓦|壁|塀|石垣|柵|門|煙突|床|天井|柱|ベランダ|バルコニー|廊下|玄関|庭園|日本庭園|庭|墓|墓石|地蔵菩薩|ダム|水門|風車|風力原動機|風力発電|水車|鉄塔|送電塔|アスファルト|コンクリート|プール|サウナ|温泉|温室|ビニールハウス|農地|田|畑|牧場|暖簾|提灯|東京タワー|東京スカイツリー|姫路城|東大寺|清水寺|鹿苑寺|市街地|都市|商店街|エッフェル塔|自由の女神像 (ニューヨーク)|廃墟|地下街|観光地"],["a","生きもの","動物|哺乳類|イヌ|柴犬|ネコ|ウサギ|ハムスター|モルモット|ネズミ|リス|ウマ|ウシ|ブタ|ヤギ|ヒツジ|ニワトリ|ひよこ|アヒル|ガチョウ|スズメ|カラス|鳩|ツバメ|ハクチョウ|カモ|カモメ|サギ|ペンギン|フクロウ|鷲|インコ|セキセイインコ|オウム|ブンチョウ|ツル|フラミンゴ|クジャク|ダチョウ|鳥類|サル|ニホンザル|ゴリラ|チンパンジー|クマ|ヒグマ|ジャイアントパンダ|レッサーパンダ|キツネ|タヌキ|シカ|ニホンジカ|イノシシ|ライオン|トラ|ヒョウ|チーター|オオカミ|ゾウ|キリン|サイ|カバ|シマウマ|ラクダ|カンガルー|コアラ|カピバラ|アルパカ|イルカ|クジラ|アザラシ|アシカ|ラッコ|カメ|ヘビ|トカゲ|ニホンヤモリ|ヤモリ科|イモリ科|カエル|ワニ|魚類|キンギョ|ニシキゴイ|コイ|メダカ|熱帯魚|サメ|エイ|マグロ|サケ|サバ|アジ|イワシ|サンマ|マダイ|フグ|ウナギ|クマノミ|タツノオトシゴ|クラゲ|イカ|タコ|エビ|カニ|ザリガニ|アメリカザリガニ|ヤドカリ|貝|アサリ|ハマグリ|カキ (貝)|ホタテガイ|サザエ|ヒトデ|ウニ|サンゴ|昆虫|カブトムシ|クワガタムシ|チョウ|モンシロチョウ|アゲハチョウ科|ガ|セミ|トンボ|バッタ|カマキリ|コオロギ|ハチ|ミツバチ|スズメバチ|アリ|テントウムシ|ホタル|ハエ|カ|ゴキブリ|クモ|ダンゴムシ|オカダンゴムシ|ムカデ|ミミズ|カタツムリ|ナメクジ|恐竜|ティラノサウルス|羽毛|巣|化石|クモの網|鷹|鯛"],["g","草木と花","植物|観葉植物|花|ブーケ|木|葉|草本|雑草|芝|苔|コケ植物|シダ植物|多肉植物|サボテン|サクラ|ソメイヨシノ|ウメ|カエデ|イチョウ|マツ|スギ|ヒノキ|竹|竹林|ササ|ヤナギ|ヤシ|ツバキ|サザンカ|ツツジ|サツキ|アジサイ|バラ|チューリップ|ヒマワリ|タンポポ|コスモス|キク|アサガオ|ユリ|スイセン属|ヒガンバナ|シロツメクサ|パンジー|ペチュニア|マリーゴールド|カーネーション|ガーベラ|ラン科|コチョウラン|ラベンダー|ローズマリー|バジル|ミント|ハーブ|シソ|フジ (植物)|ボタン (植物)|シャクヤク|ハス|スイレン属|ススキ|エノコログサ|オオバコ|ドクダミ|オジギソウ|ポトス|モンステラ属|サンセベリア|ガジュマル|アロエ|セイヨウキヅタ|ポインセチア|シクラメン|アヤメ|カキツバタ|ハナミズキ|キンモクセイ|ジンチョウゲ|サルスベリ|ムクゲ|ハイビスカス|ブーゲンビリア|四つ葉のクローバー|種子|果実|ドングリ|松かさ|落葉性|紅葉|切り株|根|切り花|ドライフラワー|華道|森林|街路樹|垣根|クリスマスツリー|ナズナ|スギナ|オリーブ|藻類|海藻|イネ|コムギ"],["n","空と大地","空|雲|積乱雲|巻雲|太陽|月|満月|天の川|虹|夕焼け|日の出|日没|雨|雪|雪だるま|氷|氷柱|霜|霧|雷|オーロラ|影|光|山|富士山|火山|丘|谷|崖|川|湖|池|沼|滝|海|波|砂浜|海岸|島|岩石|石|砂|土壌|泥|水たまり|砂漠|洞窟|氷河|火|炎|焚き火|煙|琵琶湖|鉱物|石英|黒曜石|地平線|水平線|風景|地球|惑星|流星|日食|桜島|草原|湿原|干潟|サンゴ礁|恒星"],["P","人物",""],["H","歴史とできごと",""],["W","作品",""]], MC_V='2', MC_T=new Map(MC.flatMap(([k,,l])=>l.split('|').map(t=>[t,k])));
const mcOf=(t,x)=>MC_T.get(t)||String(x&&x[6]||'').slice(-1)||'x', mcNm=k=>k==='!'?'王者になったもの':(MC.find(m=>m[0]===k)||[0,'そのほか'])[1], mcNeed=(t,x)=>!MC_T.has(t)&&(!x[6]||x[6].length>1&&x[6][0]!==MC_V);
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
function mcRule(t,g){ g=g||{}; const m=t.match(/^(.+) \((.+)\)$/), b=m?m[1]:t, c=g.c||'', C=(g.cc||[]).filter(x=>!/^パラメータ|^参照方法$|^正確性$/.test(x)); if(c==='ヒト') return 'P';
  if(/戦争|戦い|合戦|内戦|事件|内乱|反乱|革命|条約|一揆|政変|歴史上の|時代$|幕府|王朝|帝国|クーデター|かつて存在した国/.test(c)||/の(乱|変|戦い|役)$/.test(b)) return 'H'; if(/漫画|アニメ|映画|ドラマ|番組|楽曲|アルバム|シングル|小説|文学作品|戯曲|物語|随筆|童話|ゲーム作品|コンピュータゲーム|フランチャイズ|架空|登場人物|キャラクター/.test(c)) return 'W'; if(MC_R[0][1].test(c)||m&&MC_R[0][1].test(m[2])) return 'x';
  for(const x of C) if(MC_T.has(x)) return MC_T.get(x); for(let i=1;i<b.length-1;i++) if(MC_T.has(b.slice(i))) return MC_T.get(b.slice(i));
  if(/タクソン|生物の一般名/.test(c)) return C.some(x=>MC_R[11][1].test(x))?'g':'a';
  for(const x of [c,...C,m?m[2]:'']) if(x) for(const [k,r] of MC_R) if(k!=='x'&&r.test(x)) return k; return 'x'; }
const mnGrid=(L,on)=>{ const P=mnGet(), K=wlGet(), Y={}; for(const [d,t] of Object.entries(mrGet().dy).sort()) Y[t]=+d.slice(5,7)+'/'+ +d.slice(8,10); return `<div class="mn-g">${L.map(([t,x])=>`<a href="#words" role="button" data-wd="${esc(t)}" aria-pressed="${t===on}">${mnPic(P,t,x[0])}${Y[t]?`<em class="kg y">👑${Y[t]}</em>`:K[t]&&K[t].b&&K[t].b.length?'<em class="kg">王者</em>':''}<span class="t">${esc(x[0])}</span>${mnPw(x)}</a>`).join('')}</div>`; };
function wdDraw(){ const el=$('#wdbox'); if(!el||OLDP) return; thPick(); mrDraw(); const L=mnList(), n=L.length, one=L.find(e=>e[0]===WDSEL), top=L.slice(0,8), g=MN_GOAL.find(x=>x>n); if(one&&!top.includes(one)) top.splice(top.length-1,1,one);
  el.innerHTML=`<div class="sechead"><h2>図鑑</h2><span>${n?`${n}種類${g?`　${g}種類まで、あと${g-n}`:''}`:'かざしたものが、写真つきでここに残る'}</span></div>${n&&g?`<div class="mn-bar" aria-hidden="true"><i style="width:${n/g*100}%"></i></div>`:''}${n?mnGrid(top,WDSEL):''}${one?`<div class="wd-act"><div class="wd-top">${mnPic(mnGet(),one[0],one[1][0])}<div><b>${esc(one[1][0])}</b><small>${mcNm(mcOf(one[0],one[1]))}<br>${esc(String(one[1][1]).replace(/^(\d+)-0?(\d+)-0?(\d+)$/,'$1/$2/$3'))} に見つけた</small>${dyMine()&&DAY.champ.title===one[0]?'<small class="sh-t">今日の王者</small>':''}${Object.entries(mrGet().dy).filter(e=>e[1]===one[0]).slice(-3).map(e=>`<small class="sh-t">${mdJ(e[0])}の王者</small>`).join('')}${one[1][4]>0?`<span class="pwt">戦闘力 <b>${scNum(one[1][4])}</b></span>`:''}${wlLine(one[0])}</div></div>${wlCard(one[0])}
    ${DAY&&DAY.champ.title===one[0]?'':DAY&&DAY.met.includes(one[0])?'<button type="button" class="btn big" disabled>挑戦ずみ</button>':'<button type="button" class="btn big" id="wdbk">王者に挑む</button>'}${FREE?'<button type="button" class="btn" id="wdfr">自由対戦に出す</button>':''}<div class="fsub" id="wdmsg" aria-live="polite"></div>
    <div class="reads"><span>記事を読む</span><a href="https://ja.wikipedia.org/wiki/${encodeURIComponent(one[0])}" target="_blank" rel="noopener">${esc(one[1][0])} ↗</a></div></div>`:''}${n?`<div><button type="button" class="btn small" id="wdall">すべて見る</button></div>`:''}`;
  wdBind(el); el.querySelectorAll('.wl [data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shReplay(a.dataset.c); }); mnFill(top); if($('#wdall')) $('#wdall').onclick=()=>{ MCSEL=''; wdOpen(); }; if(!one) return; const t=one[0], say=x=>{ const m=$('#wdmsg'); if(m) m.textContent=x; };
  const use=async f=>{ say('読み込んでいます…'); let i=-1; try{ i=await loadTitle(t); }catch(_){ return say('読み込めませんでした。もう一度押してください'); } if(i<0||BLOCK.has(i)) return say('この記事は、いまは出せません'); say(''); f(i); };
  if($('#wdfr')) $('#wdfr').onclick=()=>use(async i=>{ if(isChamp(i)) return say('いまの王者なので、自由対戦には出せません'); sel[0]=i; streak={idx:null,n:0}; if(!pickOK(1)||sel[1]===i) sel[1]=await rnd([i]); renderPick(0); renderPick(1); updateFight(); $('#setup').scrollIntoView({behavior:'smooth',block:'start'}); });
  if($('#wdbk')) $('#wdbk').onclick=()=>bkGo(t); }
function wdBind(el,after){ el.querySelectorAll('[data-wd]').forEach(a=>a.onclick=e=>{ e.preventDefault(); WDSEL=after||WDSEL!==a.dataset.wd?a.dataset.wd:''; wdDraw(); if(after) after(); }); }
function wdOpen(){ let dl=$('#wddlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='wddlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','図鑑'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const L=mnList(), G={}; for(const e of L) (G[mcOf(e[0],e[1])]=G[mcOf(e[0],e[1])]||[]).push(e); { const k=L.filter(e=>wlKing(e[0])); if(k.length) G['!']=k; } if(MCSEL&&!G[MCSEL]) MCSEL='';
  const V=MCSEL?G[MCSEL]:L, K=['!',...MC.map(m=>m[0]),'x'].filter(k=>G[k]), no=MC.filter(m=>!G[m[0]]), one=V.find(e=>e[0]===WDSEL), y=dl.scrollTop, x='<button type="button" class="btn small" id="wdx">閉じる</button>';
  dl.innerHTML=(MCSEL?`<div class="dexh"><h2>${mcNm(MCSEL)}</h2><div class="mc-b"><button type="button" class="btn small" id="mcb">戻る</button>${x}</div></div><div class="dexsum" style="margin-bottom:12px"><b>${V.length}</b>種類</div>${mnGrid(V,WDSEL)}`
    :`<div class="dexh"><h2>図鑑</h2>${x}</div><div class="dexsum"><b>${L.length}</b>種類</div>${K.map(k=>`<section class="mc"><a class="mc-h" href="#words" role="button" data-mc="${k}"><b>${mcNm(k)}</b><span>${G[k].length}種類 ›</span></a>${mnGrid(G[k].slice(0,4),WDSEL)}</section>`).join('')}${no.length?`<div class="mc-no"><b>まだ空の棚</b>${no.map(m=>`<span>${m[1]}</span>`).join('')}</div>`:''}`)
    +`<div class="wd-f" style="margin-top:20px">${one?`<button type="button" class="btn small" id="wd1">選んだものを消す</button>`:''}${MCSEL?'':`<button type="button" class="btn small" id="wdcl">${WDCLR?'本当にすべて消す':'すべて消す'}</button>`}</div>`; dl.scrollTop=y;
  const go=k=>{ const from=MCSEL; MCSEL=k; WDCLR=false; wdOpen(); dl.scrollTop=0; const h=k?$('#mcb'):dl.querySelector(`[data-mc="${from}"]`); if(h){ if(!k) h.scrollIntoView({block:'center'}); h.focus({preventScroll:true}); } };
  dl.querySelectorAll('[data-mc]').forEach(a=>a.onclick=e=>{ e.preventDefault(); go(a.dataset.mc); }); if($('#mcb')) $('#mcb').onclick=()=>go(''); mnFill(MCSEL?V:L.filter(([t,x])=>mcNeed(t,x)||G[mcOf(t,x)].slice(0,4).some(e=>e[0]===t)));
  wdBind(dl,()=>{ WDCLR=false; dl.close(); $('#words').scrollIntoView({block:'start'}); }); $('#wdx').onclick=()=>{ WDCLR=false; dl.close(); };
  if($('#wd1')) $('#wd1').onclick=()=>{ const o=wdGet(), w=wlGet(); delete o[WDSEL]; delete w[WDSEL]; lsJ('hk-wl',w); WDSEL=''; wdPut(o); mnSave(mnGet()); emPut(Object.fromEntries(Object.entries(emGet()).filter(e=>o[e[0]]))); wdDraw(); mnList().length?wdOpen():dl.close(); };
  if($('#wdcl')) $('#wdcl').onclick=()=>{ if(!WDCLR){ WDCLR=true; $('#wdcl').textContent='本当にすべて消す'; return; } WDCLR=false; WDSEL=''; wdPut({}); lsJ('hk-wl',{}); mnSave({}); emPut({}); wdDraw(); dl.close(); }; if(!dl.open) dl.showModal(); }
/* 王座戦：挑むモノを写真から選ぶ。選んだ記事名は隠した欄（#chT）に入れ、挑戦の仕組みは今までと同じものを使う */
function thPick(){ const b=$('#chp'), f=$('#chT'); if(!b||!f) return; const L=mnList().filter(e=>e[0]!==champTitle()).slice(0,60), box=b.firstElementChild, x=box?box.scrollLeft:0; for(const e of L) CHOPT.add(e[0]); if(!L.some(e=>e[0]===f.value)) f.value='';
  const go=$('#chgo'), n=$('#chN'), k=$('#chf button[type=submit]'); go.hidden=!!L.length; n.hidden=k.hidden=!L.length; k.disabled=!f.value;
  b.innerHTML=L.length?mnGrid(L,f.value):''; if(b.firstElementChild) b.firstElementChild.scrollLeft=x;
  b.querySelectorAll('[data-wd]').forEach(a=>a.onclick=e=>{ e.preventDefault(); f.value=a.dataset.wd; thPick(); }); }
/* 今日の王者。DAY = /api/day の中身 {k:日付の印, seed:最初の王者, champ:いまの王者, recent:最近の試合, met:いまの王者ともう戦った記事}
   hk-fdk = [{r:王者の番号, k:日付の印, t:記事名, n:表示名, df:最後に見た防衛の回数}] この端末から送り出した王者 */
const FDL=[["sengoku","戦国武将"],["kassen","合戦と乱"],["dino","恐竜と古代の生きもの"],["tentai","天体"],["shiro","城"],["yokai","妖怪"],["meiga","名画と彫刻"],["ijin","歴史の偉人"],["yama","山"],["isan","世界の建造物"],["mukashi","昔話と物語"],["genso","元素"]], fdNm=k=>/^d\d/.test(k)?mdJ(k.slice(1)):(FDL.find(x=>x[0]===k)||[0,''])[1];   // FDL：前の「分野の王座」の試合のリンクを開いたときの名前
const SH_KEY='hk-fdk'; let DAY=null, DAYAT=0, SHN=[], DYF='';
const shMy=()=>{ const L=lsJ(SH_KEY); return Array.isArray(L)?L.filter(x=>x&&x.r>0&&/^d\d/.test(x.k)):[]; }, shPut=L=>lsJ(SH_KEY,L.slice(-24)), dyMine=()=>!!(DAY&&DAY.champ.id&&shMy().some(x=>x.r===DAY.champ.id));
async function dyGet(re){ if(DAY&&!re) return DAY; const d=await fetch(API+'/api/day').then(r=>r.json()); if(!d.champ) throw new Error('day'); DAY=d; DAYAT=Date.now(); return d; }
// 王者が替わったときの写し（old：いま倒した王者は、続けては挑めない）
function dyTo(c,old){ if(!c) return; if(c.k!==DAY.k) DAY={k:c.k,seed:'',champ:c,recent:[],met:[]}; else if(c.id!==DAY.champ.id||c.title!==DAY.champ.title) DAY={...DAY,champ:c,met:old?[old]:[]}; else DAY.champ=c; }
async function shLoad(){ if(!API) return; try{ await dyGet(true); }catch(_){ return; } scHeadUp(); wdDraw(); shNews(); dyPast(); }
const shGo=t=>{ if(t&&mnProof(t)) return bkGo(t); $('#scan').scrollIntoView({behavior:'smooth',block:'start'}); };
/* きのうまでの、その日の最後の王者 */
async function dyPast(all){ const el=$('#throne'); if(!el||OLDP) return; if(!dyPast.L||dyPast.d!==DAY.k){ try{ const d=await fetch(API+'/api/day/past').then(r=>r.json()); dyPast.L=d.list||[]; dyPast.d=DAY.k; }catch(_){ return; } }
  const L=dyPast.L, me=mrGet().dy, P=mnGet(); el.hidden=!L.length; if(!L.length) return; el.innerHTML=`<div class="sechead"><h2>歴代の王者</h2></div><ol class="dy-p">${L.slice(0,all?60:7).map(c=>{ const my=me[c.k.slice(1)]===c.title; return `<li><small>${fdNm(c.k)}</small>${my?mnPic(P,c.title,c.display):''}<div><b>${esc(c.display)}</b><small>${[my?'あなた':dyWho(c),c.no>2?`${esc(c.seed)}から${c.no}代目`:c.no===2?`${esc(c.seed)}を倒した`:c.defenses?'だれにも負けなかった':'',c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).map((x,j)=>`<span>${j?'・':''}${x}</span>`).join('')}</small></div></li>`; }).join('')}</ol>${!all&&L.length>7?'<div><button type="button" class="btn small" id="dypa">すべて見る</button></div>':''}`; if($('#dypa')) $('#dypa').onclick=()=>dyPast(true); }
const dyWho=c=>c.own&&c.holder&&c.holder!=='名無しの挑戦者'?esc(c.holder):'';
const wlGet=()=>{ const o=lsJ('hk-wl'); return o&&typeof o==='object'&&!Array.isArray(o)?o:{}; }, wlOf=t=>{ const x=wlGet()[t]; return x&&Array.isArray(x.b)?x:null; }, wlKing=t=>{ const x=wlOf(t); return !!(x&&x.b.length); };
function wlAdd(t,f){ const o=wlGet(), x=o[t]&&Array.isArray(o[t].b)?o[t]:{w:0,l:0,d:0,b:[]}; f(x); o[t]=x; lsJ('hk-wl',o); }
const wlFight=(t,d)=>wlAdd(t,x=>{ if(d.result==='win'){ x.w++; x.b=[[d.champ.display,DAY.k.slice(1),d.id],...x.b].slice(0,20); } else if(d.result!=='late') x.l++; });
function wlCard(t){ const x=wlOf(t); if(!x||!x.b.length) return ''; return `<div class="wl"><b>倒した王者</b>${x.b.slice(0,5).map(([n,k,id])=>`<p><a class="rp" href="?c=${esc(id)}" data-c="${esc(id)}">${esc(n)}</a><small>${mdJ(k)}</small></p>`).join('')}${x.w>5?`<p><small>ほか${x.w-5}組</small></p>`:''}</div>`; }
const wlLine=t=>{ const x=wlOf(t); return x&&x.w+x.l?`<small>${x.w}勝${x.l}敗${x.d?`・防衛${x.d}回`:''}</small>`:''; };
/* 自分のモノのその後。ほかの人の挑戦をしりぞけた・敗れた、を1回ずつ知らせる。だれも挑んでいなければ、何も出さない */
async function shNews(){ if(shNews.on) return; const L=shMy(); if(!L.length) return; shNews.on=true;
  try{ const d=await fetch(API+'/api/field/reigns?ids='+L.map(x=>x.r).join(',')).then(r=>r.json()), by=new Map((d.list||[]).map(r=>[r.id,r])), N=[], keep=[], dy={}; let df=0;
    if(!Array.isArray(d.list)) return;
    for(const x of shMy()){ const r=by.get(x.r); if(!r){ if(!L.some(y=>y.r===x.r)) keep.push(x); continue; } const up=r.defenses-(x.df||0);   // 読んでいる間に取った王座は、そのまま残す
      if(up>0){ df+=up; wlAdd(x.t,y=>{ y.d+=up; }); } if(r.st==='on'&&DAY&&x.k<DAY.k){ dy[x.k.slice(1)]=x.t; N.push({...x,st:'crown',up,df:r.defenses}); } else if(r.st==='on'){ if(up>0) N.push({...x,st:'def',up,df:r.defenses,beat:r.beat}); keep.push({...x,df:r.defenses}); } else N.push({...x,st:'lost',up,df:r.defenses,by:r.by,ch:r.ch}); }
    shPut(keep); if(df||Object.keys(dy).length){ const o=mrGet(); o.df=(+o.df||0)+df; Object.assign(o.dy,dy); mrPut(o); achCheck(true); } if(N.length){ const o={crown:0,lost:1,def:2}; SHN=[...N,...SHN.filter(x=>!N.some(y=>y.r===x.r))].sort((a,b)=>o[a.st]-o[b.st]); shNewsDraw(); } }catch(_){} finally{ shNews.on=false; } }
function shNewsDraw(){ const el=$('#shnews'); if(!el) return; el.hidden=!SHN.length; if(!SHN.length) return; const P=mnGet(), df=x=>x.df?`・防衛${x.df}回`:'', T={crown:x=>[fdNm(x.k)+'の王者！','最後まで守り抜いた'+df(x)],lost:x=>[`${esc(x.by)}に敗れた`,fdNm(x.k)+'の王座'+df(x)],def:x=>{ const B=(x.beat||[]).slice(0,Math.min(2,x.up)).map(y=>esc(y.n)); return [`${B.join('・')||'挑戦者'}${x.up>B.length&&B.length?`ほか${x.up-B.length}組`:''}をしりぞけた`,fdNm(x.k)+'の王者'+df(x)]; }};
  el.innerHTML=`<div class="sechead"><h2>あなたの王者</h2></div>${SHN.slice(0,4).map((x,j)=>{ const [a,b]=T[x.st](x); return `<div class="sh-n ${x.st}">${mnPic(P,x.t,x.n)}<div><small>${esc(x.n)}</small><b>${a}</b><small>${b}</small>${(()=>{ const id=x.st==='lost'?x.ch:x.st==='def'&&x.beat&&x.beat[0]?x.beat[0].id:''; return x.st==='lost'||id?`<div class="sh-b">${x.st==='lost'&&DAY&&x.k===DAY.k?`<button type="button" class="btn small" data-sn="${j}">取り返す</button>`:''}${id?`<button type="button" class="btn small" data-sr="${esc(id)}">試合を見る</button>`:''}</div>`:''; })()}</div></div>`; }).join('')}${SHN.length>4?`<div class="fsub">ほか${SHN.length-4}件</div>`:''}<div><button type="button" class="btn small" id="shnx">閉じる</button></div>`;
  $('#shnx').onclick=()=>{ SHN=[]; el.hidden=true; }; el.querySelectorAll('[data-sn]').forEach(b=>b.onclick=()=>scSee()); el.querySelectorAll('[data-sr]').forEach(b=>b.onclick=()=>shReplay(b.dataset.sr)); }
async function shReplay(id){ try{ const x=await fetch(API+'/api/challenge/'+id).then(r=>r.json()); if(x.error) return; const a=await loadTitle(x.challenger.title), b=await loadTitle(x.champ.title); if(a<0||b<0) return; const w=$('#wddlg'); if(w&&w.open) w.close(); MODE={res:x,no:x.reignNo,replay:true}; startBattle([a,b]); }catch(_){} }
document.addEventListener('visibilitychange',()=>{ if(!document.hidden&&!OLDP&&Date.now()-DAYAT>60000&&!ringOn()) shLoad(); });
const wdPut=o=>{ try{ localStorage.setItem(WD_KEY,JSON.stringify(o)); }catch(_){} };
// PLiCy の版：スキャンが動かないので、記録だけを今までどおりページの下に出す
if(LAND==='pref') $('#prefx').hidden=false; if(FREE) $('#setupx').hidden=false;
if(OLDP){ $('#shnews').remove(); $('#offs').before($('#recx')); $('#recb').className='card'; $('#recb').style.padding='16px'; $('#oshi').className='card'; for(const q of ['.moreh','#prefx','#dhx']) $(q).hidden=false; const w=$('#words'), f=$('#offs'), p=$('.sub'), o=$('#oshi'), r=$('#setup'), x=$('#setupx'), d=$('#today'), th=$('#throne'); if(w) w.remove(); if(f) f.hidden=false; if(d&&r&&th){ d.after(r); r.after(th); if(o) r.after(o); } if(x) x.remove(); if(p) p.textContent='Wikipediaの記事が、事実だけで殴り合う。'; } else wdDraw();
let SCS=null, SCA=null, SCT=0;   // カメラの映像・音・撮影の回（閉じたら進めて、前の回を止める）
// 拡大・縮小。z：見た目の倍率、n：カメラに任せた倍率、d：残りを画面で拡大する倍率（写真と文字の読み取りも、この倍率で切り抜く）、c：変わった回数
let SCZ={z:1,n:1,d:1,c:0,lo:1,hi:3};
function scZoomOn(tr){ let k=null, b=1; try{ k=(tr.getCapabilities?tr.getCapabilities():{}).zoom; b=tr.getSettings().zoom||1; }catch(_){} if(!k||!(k.max>k.min)) k=null; SCZ={z:1,n:1,d:1,c:0,lo:k?Math.min(1,k.min/b):1,hi:k?Math.max(3,Math.min(5,k.max/b)):3,k,b,tr,busy:false}; }
function scZoomTo(z,end){ const Z=SCZ; Z.z=Math.max(Z.lo,Math.min(Z.hi,z)); if(Math.abs(Z.z-1)<.04) Z.z=1; scZoomDraw(); if(Z.k&&(end||Z.z<Z.n)) scZoomCam(Z); }
async function scZoomCam(Z){ if(Z.busy) return; Z.busy=true; try{ for(let n;Z===SCZ&&Z.k&&(n=Math.max(Z.k.min,Math.min(Z.k.max,Z.z*Z.b)))!==Z.n*Z.b;){ await Z.tr.applyConstraints({advanced:[{zoom:n}]}); Z.n=n/Z.b; if(Z===SCZ) scZoomDraw(); } }catch(_){ Z.k=null; Z.lo=Math.min(1,Z.n); if(Z===SCZ) scZoomTo(Math.max(Z.z,Z.n)); } Z.busy=false; }
function scZoomDraw(){ const Z=SCZ, v=$('#scan .sc-cam video'); if(!v||v.paused) return; const d=Math.max(1,Z.z/Z.n), e=$('#scan .sc-zm'); Z.d=d; Z.c++; v.style.transform=d>1?`scale(${d})`:''; e.textContent=Z.z===1?'':Z.z.toFixed(1)+'×';
  if(LKS) LKS.clear(); }
function scPinch(cam,v){ let l=0, z=1; const len=t=>Math.hypot(t[0].clientX-t[1].clientX,t[0].clientY-t[1].clientY)||1, o={passive:false};
  cam.addEventListener('touchstart',e=>{ if(e.touches.length===2){ if(e.cancelable) e.preventDefault(); l=v.paused?0:len(e.touches); z=SCZ.z; } },o);
  cam.addEventListener('touchmove',e=>{ if(e.touches.length<2) return; if(e.cancelable) e.preventDefault(); if(l&&!v.paused) scZoomTo(z*len(e.touches)/l); },o);
  for(const t of ['touchend','touchcancel']) cam.addEventListener(t,e=>{ if(l&&e.touches.length<2){ l=0; scZoomTo(SCZ.z,true); } });
  cam.addEventListener('gesturestart',e=>e.preventDefault()); }
const scWait=ms=>new Promise(r=>setTimeout(r,ms));
// 見分けたときの「ピッ」。音はボタンを押したときに用意しておく（あとからでは鳴らせない端末がある）
function scAudio(){ try{ SCA=SCA||new (window.AudioContext||window.webkitAudioContext)(); if(SCA.state==='suspended') SCA.resume(); }catch(_){} }
function scBeep(){ try{ const t=SCA.currentTime, o=SCA.createOscillator(), g=SCA.createGain(); o.type='square'; o.frequency.value=2000; g.gain.setValueAtTime(.12,t); g.gain.setValueAtTime(.12,t+.09); g.gain.linearRampToValueAtTime(0,t+.11); o.connect(g).connect(SCA.destination); o.start(t); o.stop(t+.12); }catch(_){} try{ navigator.vibrate&&navigator.vibrate(60); }catch(_){} }
function scStop(){ SCT++; const g=$('#scdlg'); if(g&&g.open) g.close(); if(SCS){ SCS.getTracks().forEach(t=>t.stop()); SCS=null; } }
const scNum=n=>n.toLocaleString('ja-JP');
// 王者の残りの体力。cut：いま付けた傷（赤い所）も見せる
const wearBar=(n,cut)=>{ const a=WEAR(n)*100; return `<span class="wear" role="img" aria-label="王者の体力 ${Math.round(a)}%"><i style="width:${a}%"></i>${cut?`<u style="width:${WEAR(n-1)*100-a}%"></u>`:''}</span>`; };
function scHead(){ const c=DAY&&DAY.champ, my=dyMine(); if(c&&TIX[c.title]===undefined) loadTitle(c.title).then(i=>{ if(i>=0) scHeadUp(); }).catch(()=>{});
  return `<div class="sechead"><h2>今日の王者</h2><span id="scdy">${DAY?fdNm(DAY.k):''}</span></div><div class="sc-boss${my?' my':''}">${c?`${my?mnPic(mnGet(),c.title,c.display):''}<b style="font-size:min(${Math.floor(76/Math.max(...fellNm(c.display).map(x=>x.length)))}vw,40px)">${fellNm(c.display).map(esc).join('<wbr>')}</b>${TIX[c.title]>=0?pwTx(TIX[c.title]):'<span class="pwt">　</span>'}${c.defenses?wearBar(c.defenses):''}<small>${[my?'あなたの王座':dyWho(c),c.no>1?c.no+'代目':'',c.defenses?`防衛${c.defenses}回`:''].filter(Boolean).join('・')}</small>`:'<b>　</b><span class="pwt">　</span>'}</div>`; }
const scRec=()=>{ const R=DAY?DAY.recent.slice(0,3):[]; return R.length?`<b>最近の試合</b>${R.map(x=>`<p><a class="rp" href="?c=${x.id}" data-c="${x.id}">${esc(x.display)} 対 ${esc(x.cdisplay)}</a><small>${RES[x.result]||''}　${x.name&&x.name!=='名無しの挑戦者'?esc(x.name)+'・':''}${esc(dt(x.at))}</small></p>`).join('')}`:''; };
const scHeadUp=()=>{ const e=$('#scan .sc-boss'), r=$('#scrc'); if(!e) return; const d=document.createElement('div'); d.innerHTML=scHead(); e.replaceWith(d.querySelector('.sc-boss')); $('#scdy').textContent=d.querySelector('#scdy').textContent; if(r){ r.innerHTML=scRec(); r.querySelectorAll('[data-c]').forEach(a=>a.onclick=e=>{ e.preventDefault(); shReplay(a.dataset.c); }); } };
const bwLb=()=>(tdRaw(BW_K)[jstDay()]||{}).done?'もう一度観る':'まず1戦観る';
function scIdle(msg,pic){ const er=/\n/.test(msg||''); const el=$('#scan'); if(!el) return; el.innerHTML=scHead()+`${er?scEr(msg,pic):`<div class="sc-msg" aria-live="polite">${esc(msg||'')}</div>`}${HKF?`<div class="hkqr"><svg viewBox="-3 -3 35 35" role="img" aria-label="スマホで開くQRコード"><path d="M-3-3h35v35h-35z" fill="#fff"/><path stroke="#000" d="M0 0.5h7m2 0h1m5 0h2m2 0h1m2 0h7m-29 1h1m5 0h1m1 0h1m1 0h1m2 0h1m1 0h1m1 0h4m1 0h1m5 0h1m-29 1h1m1 0h3m1 0h1m4 0h1m2 0h1m3 0h1m3 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m2 0h2m4 0h2m2 0h1m2 0h1m1 0h3m1 0h1m-29 1h1m1 0h3m1 0h1m1 0h3m1 0h1m2 0h5m2 0h1m1 0h3m1 0h1m-29 1h1m5 0h1m3 0h3m1 0h2m2 0h2m2 0h1m5 0h1m-29 1h7m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h7m-17 1h7m1 0h1m-21 1h1m1 0h1m1 0h1m1 0h1m2 0h2m2 0h2m4 0h2m3 0h1m2 0h1m-27 1h1m1 0h3m1 0h1m2 0h2m1 0h2m2 0h1m2 0h1m1 0h2m1 0h1m2 0h1m-29 1h2m1 0h1m1 0h5m1 0h1m2 0h1m1 0h2m2 0h3m1 0h1m1 0h3m-29 1h3m4 0h1m1 0h2m1 0h3m2 0h2m1 0h1m3 0h1m2 0h1m-28 1h1m1 0h5m2 0h2m3 0h1m2 0h1m1 0h2m1 0h1m2 0h1m1 0h2m-29 1h1m1 0h4m1 0h3m3 0h1m3 0h1m3 0h2m2 0h1m2 0h1m-27 1h1m1 0h6m1 0h2m1 0h1m3 0h1m2 0h1m1 0h3m1 0h2m-26 1h1m3 0h1m3 0h3m2 0h4m1 0h2m1 0h2m1 0h1m-27 1h2m3 0h3m2 0h1m2 0h4m1 0h1m1 0h2m2 0h1m1 0h2m-28 1h4m4 0h3m8 0h1m1 0h1m2 0h2m1 0h1m-29 1h1m1 0h1m1 0h4m2 0h1m1 0h2m8 0h1m1 0h1m2 0h2m-28 1h2m2 0h1m2 0h1m3 0h1m2 0h1m1 0h2m2 0h1m3 0h1m1 0h1m-28 1h1m5 0h1m1 0h2m1 0h1m3 0h1m1 0h1m2 0h5m-17 1h1m1 0h1m2 0h1m2 0h2m1 0h2m3 0h1m1 0h3m-29 1h7m2 0h1m1 0h2m1 0h1m4 0h2m1 0h1m1 0h2m1 0h2m-29 1h1m5 0h1m2 0h3m1 0h3m1 0h2m1 0h1m3 0h2m2 0h1m-29 1h1m1 0h3m1 0h1m1 0h5m1 0h1m1 0h1m3 0h5m2 0h2m-29 1h1m1 0h3m1 0h1m2 0h1m1 0h1m2 0h1m1 0h3m5 0h1m1 0h3m-29 1h1m1 0h3m1 0h1m1 0h1m5 0h1m1 0h1m1 0h1m4 0h3m2 0h1m-29 1h1m5 0h1m2 0h2m3 0h4m1 0h2m1 0h2m3 0h1m-28 1h7m1 0h1m1 0h1m4 0h3m1 0h2m1 0h1m4 0h2"/></svg><div><b>スマホで読み取って、カメラをかざす</b><small>このパソコンのカメラなら、下の「大画面でゲームを遊ぶ」から</small></div></div>`:`<div id="hkout"><button type="button" class="btn big" id="scopen">${HKB?'カメラで遊ぶ':'カメラを開く'}</button></div>`}<button type="button" class="btn${HKF?' big':''}" id="scbw">${bwLb()}</button><div class="wd-f"><button type="button" class="btn small" id="scob">写真を選ぶ</button><input type="file" id="scobf" accept="image/*" hidden>${bkList().length?'<button type="button" class="btn small" id="scbk">図鑑から選ぶ</button>':''}</div><div class="sc-msg">写真を画像AIに送って調べることがあります　<a href="${HKD}privacy.html"${HKD?' target="_blank" rel="noopener"':''} style="color:inherit;white-space:nowrap">データの扱い</a></div><div class="sh-r" id="scrc"></div>`; scHeadUp(); if(er){ scBuzz(); const r=el.querySelector('.sc-er').getBoundingClientRect(); if(r.top<0||r.bottom>innerHeight) el.querySelector('.sc-er').scrollIntoView({block:'center'}); }
  $('#scob').onclick=()=>{ scAudio(); $('#scobf').click(); }; $('#scobf').onchange=e=>{ const f=e.target.files[0]; if(f) scObFile(f); };
  if($('#scopen')) $('#scopen').onclick=()=>HKB?hkOut():scSee(); $('#scbw').onclick=()=>bwOpen(); if($('#scbk')) $('#scbk').onclick=()=>bkOpen(); }
/* まず1戦観る：用意したモノと本日の大物の試合を、予想してから観る。モノは日替わりで、みんな同じ。勝つ日と負ける日が半々になるように選ぶ */
const BW_L=['ノートパソコン','自転車','自動販売機','ギター','椅子','時計','ラーメン','リモコン','スプーン','消火器','洗濯機','電子レンジ','鏡','手袋','電球','冷蔵庫','鉛筆','枕','扇風機','おにぎり','マグカップ','ぬいぐるみ'];
let BWP=null; async function bwPair(){ const d=jstDay(); if(BWP&&BWP.d===d) return BWP; const y=await dyGet(), b=await loadTitle(y.seed||y.champ.title); if(b<0) return null; const want=hash('bw/'+d)%2===1; let one=null;
  for(const t of [...BW_L].sort((x,y)=>hash('bw/'+d+'/'+x)-hash('bw/'+d+'/'+y)).slice(0,10)){ const i=await loadTitle(t).catch(()=>-1); if(i<0||i===b||BLOCK.has(i)) continue; const x={d,a:i,b}; one=one||x; if((analyze(i,b).r.w===i)===want){ one=x; break; } }
  return BWP=one; }
async function bwOpen(){ const my=++SCT, el=$('#scan'), m=el.querySelector('.sc-msg'); if(m) m.textContent='対戦を準備しています…'; $('#scbw').disabled=true; let x=null; try{ x=await bwPair(); }catch(_){} if(my!==SCT) return; if(!x) return scIdle('読み込めませんでした\n通信の状態を確かめて、もう一度試してください');
  const me=tdRaw(BW_K)[x.d]||{}, go=p=>{ if(!me.done){ const o=tdRaw(BW_K); o[x.d]={p}; tdSave(o,BW_K); } scIdle(); MODE=null; ORIG={k:'watch',d:x.d}; stp('watch'); startBattle([x.a,x.b]); }; if(me.done) return go(me.p);
  const nm=i=>esc(F[i][0]).replace(/・/g,'・<wbr>'); el.innerHTML=`<div class="sechead"><h2>まず1戦</h2><span>${mdJ(x.d)}の対戦</span></div><div class="pdby bw"><div class="tdvs"><div class="tA"><b>${nm(x.a)}</b>${pwTx(x.a)}</div><span class="tvx">vs</span><div class="tB"><b>${nm(x.b)}</b>${pwTx(x.b)}</div></div><div class="tdq">どっちが勝つ？</div><div class="tdbtn"><button type="button" class="btn pa" data-p="0">${nm(x.a)}</button><button type="button" class="btn pb" data-p="1">${nm(x.b)}</button></div></div><div class="wd-f"><button type="button" class="btn small" id="bwno">予想せずに観る</button><button type="button" class="btn small" id="bwx">戻る</button></div>`;
  el.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>go(+b.dataset.p)); $('#bwno').onclick=()=>go(null); $('#bwx').onclick=()=>scIdle(); el.scrollIntoView({block:'nearest'}); }
function bwDone(c){ const d=c.orig.d, o=tdRaw(BW_K), me=o[d]||{p:null}, w=c.an.r.w, wi=w===null?null:w===c.ai?0:1; if(!me.done){ o[d]={p:me.p,w:wi,done:1,hit:me.p!==null&&me.p!==undefined&&me.p===wi}; tdSave(o,BW_K); achCheck(true); const b=$('#scbw'); if(b) b.textContent='もう一度観る'; }
  const y=o[d], st=d===jstDay()?tdStreak(tdAll()):0, res=$('#res .result'); if(!res||y.p===null||y.p===undefined) return; const n=document.createElement('div'); n.className='tdnote'; n.textContent='予想は'+(y.hit?'当たり！'+(st>1?'（'+(tdTitle(st)?'称号「'+tdTitle(st)+'」・':'')+st+'日連続）':''):'外れでした'); res.prepend(n); }
const bkList=()=>{ const f=new Set(DAY?[DAY.champ.title,...DAY.met]:[]); return mnList().filter(e=>!f.has(e[0])); };
const bkPic=t=>new Promise(ok=>{ const p=mnGet()[t]; if(!/^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(p||'')) return ok(null); const im=new Image(); im.onload=()=>{ const c=document.createElement('canvas'); c.width=im.width; c.height=im.height; c.getContext('2d').drawImage(im,0,0); ok(c); }; im.onerror=()=>ok(null); im.src=p; });
/* 図鑑から、今日の王者に挑む */
async function bkGo(t){ const x=wdGet()[t]; if(!Array.isArray(x)||!x[3]) return; scAudio(); scStop(); scIdle(); const my=++SCT, pic=await bkPic(t), w={w:x[0],k:t,pic,proof:x[3],shelf:'',bk:1}; if(my!==SCT||await scPick(w,t,{_ph:true},my)||my!==SCT) return;
  scIdle(); if(w.go!=='again'||!bkList().length) return;
  for(let k=0;k<40&&RINGIGN;k++) await scWait(50);   // 試合を閉じたときの「履歴を1つ戻る」が届く前に開くと、その戻るで閉じてしまう
  await scWait(30); if(my===SCT&&!ringOn()&&!document.querySelector('dialog[open]')) bkOpen(); }
function bkOpen(){ let dl=$('#bkdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='bkdlg'; dl.className='dexdlg'; dl.setAttribute('aria-label','図鑑から選ぶ'); document.body.append(dl); dl.addEventListener('click',e=>{ if(e.target===dl) dl.close(); }); }
  const L=bkList(); dl.innerHTML=`<div class="dexh"><h2>図鑑から選ぶ</h2><button type="button" class="btn small" id="bkx">閉じる</button></div><div class="dexsum" style="margin-bottom:12px"><b>${L.length}</b>種類が挑める</div>${mnGrid(L)}`;
  $('#bkx').onclick=()=>dl.close(); dl.querySelectorAll('[data-wd]').forEach(a=>{ a.removeAttribute('aria-pressed'); a.onclick=e=>{ e.preventDefault(); dl.close(); bkGo(a.dataset.wd); }; }); if(!dl.open) dl.showModal(); dl.scrollTop=0; mnFill(L); }
/* モノを見分ける：まん中の正方形を1枚撮り、端末の目か画像AIが答えた名前の記事で1戦する。写真はどこにも残さない */
const SC_OB='モノや文字に向けてください', SC_NO={paper:'文字が読めませんでした\n文字を大きく、まん中に写してください',person:'人は呼び出せません\nほかのものを写してください',none:'何が写っているか分かりません\n明るい所で、大きく写してください'};
const scSq=(src,w,h,d=1)=>{ const z=Math.min(w,h)/d, c=document.createElement('canvas'), x=c.getContext('2d'); c.width=c.height=512; x.imageSmoothingQuality='high'; x.drawImage(src,(w-z)/2,(h-z)/2,z,z,0,0,512,512); return c; };
// 写真 → {w:名前, k, title:記事名} か、{say:伝える言葉, off:今日はもう使えない}
const EY_V=3; let EYW=null, EYR=false, EYN=0; const EYQ=new Map();
function eyOn(){ if(EYW!==null||navigator.connection&&navigator.connection.saveData) return; const off=()=>{ if(EYW) EYW.terminate(); EYW=false; EYR=false; EYQ.forEach(f=>f(null)); EYQ.clear(); };
  try{ EYW=hkWorker('lib/eye/worker.mjs?v='+EY_V+'&w=1'); EYW.onerror=off; EYW.onmessage=e=>{ const d=e.data; if(d.ready) EYR=true; else if(d.dead) off(); else { const f=EYQ.get(d.id); EYQ.delete(d.id); if(f) f(d.r); } }; }catch(_){ EYW=false; } }
// 写真 → {sure:自信がある, loose:たぶん合っている, titles:記事名}。使えないときと、3秒で終わらないときは null
function eyLook(c){ if(!EYR) return Promise.resolve(null); const k=document.createElement('canvas'), x=k.getContext('2d',{willReadFrequently:true}), id=++EYN; k.width=k.height=224; x.imageSmoothingQuality='high'; x.drawImage(c,0,0,224,224); const px=x.getImageData(0,0,224,224).data;
  return new Promise(f=>{ EYQ.set(id,f); setTimeout(()=>{ if(EYQ.delete(id)) f(null); },3000); EYW.postMessage({id,px},[px.buffer]); }); }
const EY_NM=new Set(["弁当","パン","カップ麺","カップヌードル","インスタントラーメン","レトルト食品","冷凍食品","インスタント食品","缶詰","チョコレート","クッキー","ビスケット","クラッカー (食品)","煎餅","飴","キャンディ","チューインガム","グミ","スナック菓子","ポテトチップス","菓子","和菓子","アイスクリーム","ソフトクリーム","ヨーグルト","チーズ","牛乳","醤油","マヨネーズ","ケチャップ","ソース (調味料)","ウスターソース","ミネラルウォーター","茶","緑茶","麦茶","烏龍茶","紅茶","コーヒー","缶コーヒー","ジュース","炭酸飲料","コーラ (飲料)","コカ・コーラ","サイダー","スポーツドリンク","栄養ドリンク","清涼飲料水","ビール","発泡酒","ワイン","日本酒","焼酎","ウイスキー","酒","シリアル食品","ふりかけ","サプリメント","ペットボトル","瓶","缶","アルミ缶","ミルクカートン","箱","段ボール","レジ袋","ゴミ袋","洗剤","合成洗剤","柔軟剤","漂白剤","シャンプー","リンス","歯磨剤","化粧品","香水","殺虫剤","消臭剤","医薬品","錠剤","たばこ","ポスター","本","辞典","教科書","雑誌","漫画","新聞","絵本","文庫本","看板","ぬいぐるみ","フィギュア","人形","玩具","レゴ","プラモデル","ゲーム機","ゲームコントローラ","ミニカー (玩具)","トレーディングカード","ボードゲーム","自動車","乗用車","軽自動車","セダン","スポーツカー","スポーツ・ユーティリティ・ビークル","ミニバン","オートバイ","スクーター","原動機付自転車","建築物","塔","城","寺院","神社","橋","超高層建築物","スニーカー","腕時計","コンビニエンスストア","レストラン","銅像"]);   // 名前まで聞く種類
const EM_KEY='hk-look', EM_SAME=.86, EM_NEAR=.7, EM_MAX=200;   // {記事名:[特徴,「ちがう」で選んだ,時刻]}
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
async function scName0(c,e){ const nm=!!e&&e.sure&&EY_NM.has(e.titles[0]); if(e&&e.sure&&!nm){ const r=await scAskAI(c,0,e.titles); if(!r.say) return r; } const r=await scAsk2(c); if(nm&&r.say||r.off&&e&&e.loose){ const q=await scAskAI(c,0,e.titles); if(!q.say) return q; } if(!r.off||!e) return r; return {say:'見分けられませんでした\nよくあるモノを、大きく写してください'}; }
async function scAskAI(c,n,eye,more){ let d, st=0; const ac=new AbortController(), tm=setTimeout(()=>ac.abort(),n?14000:7000);   // たまに返事が止まる（約100回に2回）ので、7秒で一度だけ頼み直す
  try{ const r=await fetch(API+'/api/see',{method:'POST',signal:ac.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(eye?{eye,client:clientId()}:{img:c.toDataURL('image/jpeg',.8).split(',')[1],client:clientId(),...(more?{more:1}:{})})}); st=r.status; d=await r.json(); }catch(_){ if(!n&&ac.signal.aborted) return scAskAI(c,1,eye,more); return {say:'つながりませんでした\n通信の状態を確かめて、もう一度試してください'}; } finally{ clearTimeout(tm); }
  if(st===429||d.error==='off') return {off:true,say:`今日はもう、モノを見分けられません\n${bkList().length?'文字を写すか、「図鑑から選ぶ」で挑めます':`「${bwLb()}」で対戦を楽しめます`}`}; if(st!==200) return {say:'見分けられませんでした\nもう一度試してください'};
  if(d.kind!=='thing'||!d.names.length) return {say:SC_NO[d.kind]||SC_NO.none,re:d.kind==='paper'}; const H=Array.isArray(d.hits)?d.hits:[], h=H[0];
  return h?{...h,k:h.title,alt:H.slice(1),shelf:MC.some(m=>m[0]===d.shelf)?d.shelf:''}:{say:`「${String(d.names[0]).replace(/\s+/g,' ')}」の記事が見つかりません\nほかのものを写してください`,re:1}; }
/* 文字：カメラの映像を、端末の中で読み続ける（lib/ocr/worker.mjs）。映像はどこにも送らない。部品（約7MB）はカメラを開いてから裏で読み込む */
let OCW=null, OCR=false, OCN=0, LKS=null;   // LKS：いま付いているリンク
const OCQ=new Map(), OCNO=new Set('賞味期限 消費期限 食塩相当量 栄養成分 栄養成分表示 原材料 原材料名 名称 内容量 保存方法 製造者 販売者 製造所 限定 期間限定 無添加 着色 着色料 無着色 香料 個包装 要冷蔵 要冷凍 冷蔵 冷凍 エネルギー タンパク質 たんぱく質 脂質 炭水化物 糖質 糖類 ナトリウム カルシウム マグネシウム カロリー アレルゲン 旨み 旨味 コク 高品質 増量 新発売 税込 無料 写真 国産 国内製造 国内産 開封 保存 調理 調理例 電子レンジ kcal net the and with new best before made'.split(' '));   // 包みに書かれた、売り文句や成分
// 短い言葉・ありふれた言葉は、商品の名前の一部や説明のことが多い
const ocWeak=w=>w.k.length<4||/^[a-z0-9]+$/.test(w.k)||MC_T.has(w.w)||MC_T.has(w.w.replace(/[ぁ-ゖ]/g,c=>String.fromCharCode(c.charCodeAt(0)+96)));
const OC_ON=new Set('本 雑誌 絵本 文庫本 漫画 辞典 教科書 新聞 地図 紙 ノートブック カレンダー ポスター 看板 道路標識 ホワイトボード 黒板 テレビ 薄型テレビ ノートパソコン スマートフォン ディスプレイ_(コンピュータ) タブレット_(コンピュータ) 書道 掛軸'.split(' ').map(t=>t.replace('_',' ')));   // 言葉が主役のことが多いもの：言葉のほうを選手にする
async function scRead(w,sq){ if(!ocWeak(w)) return scWord(w); const r=await scName(sq,scAsk2); if(!r.say&&!OC_ON.has(r.title)) return {...r,sq:1}; const q=await scWord(w); return q.say&&!r.say?{...r,sq:1}:q; }
const ocAsk=(m,tr)=>new Promise(f=>{ if(!OCW) return f(null); const id=++OCN; OCQ.set(id,f); OCW.postMessage({id,...m},tr||[]); });
function ocOn(){ if(OCW!==null||typeof DecompressionStream==='undefined'||navigator.connection&&navigator.connection.saveData) return; const off=v=>{ if(OCW) OCW.terminate(); OCW=v; OCR=false; OCQ.forEach(f=>f(null)); OCQ.clear(); };
  try{ OCW=hkWorker('lib/ocr/worker.mjs?v='+VER+'&w=6&e='+EY_V); OCW.onerror=()=>off(false); OCW.onmessage=e=>{ const d=e.data, f=OCQ.get(d.id); if(f){ OCQ.delete(d.id); f(d.ok?d:null); } };
    ocAsk({type:'load',base:HKD||new URL('./',location.href).href.replace(/[?#].*$/,'')}).then(r=>{ if(r) OCR=true; else if(OCW) off(null); }); }catch(_){ OCW=false; } }
/* 青いリンク。位置は、正方形の映像の左上を0・右下を1とした数。映像が動いた分（S.g）を引いた所でおぼえておき、描くときに足す */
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
// 言葉の写真：囲んだ言葉のまわりを、正方形に切り抜く
function ocPic(v,w,vw=v.videoWidth,vh=v.videoHeight,top=.25,d=1){ const z=Math.min(vw,vh)/d, k=z/w.W, X=w.q.map(p=>p[0]*k), Y=w.q.map(p=>p[1]*k+z*top), n=Math.min(z,Math.max((Math.max(...X)-Math.min(...X))*1.12,(Math.max(...Y)-Math.min(...Y))*1.5,z*.35)), at=A=>Math.max(0,Math.min(z-n,(Math.max(...A)+Math.min(...A)-n)/2)), c=document.createElement('canvas'), x=c.getContext('2d'); c.width=c.height=512; x.imageSmoothingQuality='high'; x.drawImage(v,(vw-z)/2+at(X),(vh-z)/2+at(Y),n,n,0,0,512,512); return c; }
// 選んだ写真：まん中の正方形の文字を全部読み、いちばん大きく写った言葉を選ぶ。なければ null（モノとして見分ける）
async function ocShot(im,my){ ocOn(); for(let k=0;k<80&&OCW&&!OCR&&my===SCT;k++) await scWait(100); if(!OCR||my!==SCT) return null; const vw=im.width, vh=im.height, z=Math.min(vw,vh), W=Math.min(1280,z), F=document.createElement('canvas'), S=document.createElement('canvas'), px=(c,n)=>{ c.width=c.height=n; const x=c.getContext('2d'); x.imageSmoothingQuality='high'; x.drawImage(im,(vw-z)/2,(vh-z)/2,z,z,0,0,n,n); return x.getImageData(0,0,n,n).data; }, a=px(F,W), s=px(S,512);
  const r=await ocAsk({type:'read',all:true,full:a,W,H:W,small:s,w:512,h:512},[a.buffer,s.buffer]); for(const l of r&&r.all||[]) for(const w of [...l.words].sort((p,q)=>q.k.length-p.k.length)){ if(w.p<.6||OCNO.has(w.k)||Math.hypot(w.q[3][0]-w.q[0][0],w.q[3][1]-w.q[0][1])<W*.045) continue; const t=await ocAsk({type:'title',k:w.k}); if(t&&t.title!==null) return {w:w.w,k:w.k,q:w.q,W}; } return null; }
// 読んだ言葉 → 記事と「撮った証し」。送るのは、選んだ言葉だけ
async function scWord(w){ let d, st=0; try{ const r=await fetch(API+'/api/see',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({word:w.k,client:clientId()})}); st=r.status; d=await r.json(); }catch(_){ return {say:'つながりませんでした\n通信の状態を確かめて、もう一度試してください'}; }
  if(st===429) return {say:'今日はもう、文字を読めません\nまた明日、写してください'}; const h=d.hits&&d.hits[0]; return h?{...h,k:h.title,shelf:'',txt:1}:{say:st===404?`「${w.w}」は呼び出せません\nほかのものを写してください`:'読み取れませんでした\nもう一度試してください'}; }
// よそのサイトの枠の中（HKFR）と、そこでカメラを止められているか（HKB）。HKPP：許可を聞く道具（iPhone の Safari にはない）
const HKFR=!window.HK_ORIGIN&&window.top!==window, HKPP=document.permissionsPolicy||document.featurePolicy;
let HKB=HKFR&&!!HKPP&&!HKPP.allowsFeature('camera');
// 本家を新しいタブで開く。開けない枠なら、本家へ行く道をその場に出す
function hkOut(){ stp('try'); const u=HK_SITE+'/'+(NOSTAT?'?nostat=1':''); let w=null; try{ w=window.open(u,'_blank'); }catch(_){} if(w){ try{ w.opener=null; }catch(_){} return; }
  const el=$('#hkout'); let tk=false; try{ tk=[...location.ancestorOrigins].some(o=>/\/\/(www\.)?tsukuge\.com(:\d+)?$/.test(o)); }catch(_){}
  el.innerHTML=`<div class="hkqr">${matchMedia('(pointer: coarse)').matches?'':'<svg viewBox="-3 -3 31 31" role="img" aria-label="スマホで開くQRコード"><path d="M-3-3h31v31h-31z" fill="#fff"/><path d="M0 0h7v1h-7zM8 0h2v1h-2zM11 0h3v1h-3zM18 0h7v1h-7zM0 1h1v1h-1zM6 1h1v1h-1zM8 1h2v1h-2zM11 1h3v1h-3zM18 1h1v1h-1zM24 1h1v1h-1zM0 2h1v1h-1zM2 2h3v1h-3zM6 2h1v1h-1zM8 2h4v1h-4zM13 2h1v1h-1zM18 2h1v1h-1zM20 2h3v1h-3zM24 2h1v1h-1zM0 3h1v1h-1zM2 3h3v1h-3zM6 3h1v1h-1zM11 3h3v1h-3zM15 3h2v1h-2zM18 3h1v1h-1zM20 3h3v1h-3zM24 3h1v1h-1zM0 4h1v1h-1zM2 4h3v1h-3zM6 4h1v1h-1zM8 4h1v1h-1zM11 4h1v1h-1zM14 4h1v1h-1zM16 4h1v1h-1zM18 4h1v1h-1zM20 4h3v1h-3zM24 4h1v1h-1zM0 5h1v1h-1zM6 5h1v1h-1zM10 5h1v1h-1zM14 5h1v1h-1zM18 5h1v1h-1zM24 5h1v1h-1zM0 6h7v1h-7zM8 6h1v1h-1zM10 6h1v1h-1zM12 6h1v1h-1zM14 6h1v1h-1zM16 6h1v1h-1zM18 6h7v1h-7zM10 7h1v1h-1zM13 7h1v1h-1zM16 7h1v1h-1zM0 8h1v1h-1zM3 8h6v1h-6zM11 8h1v1h-1zM14 8h4v1h-4zM20 8h1v1h-1zM22 8h3v1h-3zM0 9h1v1h-1zM2 9h1v1h-1zM4 9h1v1h-1zM7 9h3v1h-3zM12 9h4v1h-4zM17 9h1v1h-1zM19 9h5v1h-5zM0 10h1v1h-1zM2 10h2v1h-2zM6 10h4v1h-4zM11 10h1v1h-1zM13 10h1v1h-1zM15 10h3v1h-3zM20 10h2v1h-2zM24 10h1v1h-1zM0 11h2v1h-2zM3 11h1v1h-1zM7 11h3v1h-3zM12 11h1v1h-1zM15 11h2v1h-2zM18 11h1v1h-1zM20 11h5v1h-5zM0 12h1v1h-1zM4 12h1v1h-1zM6 12h1v1h-1zM9 12h1v1h-1zM11 12h2v1h-2zM14 12h1v1h-1zM16 12h1v1h-1zM18 12h2v1h-2zM24 12h1v1h-1zM0 13h2v1h-2zM3 13h2v1h-2zM10 13h1v1h-1zM12 13h1v1h-1zM14 13h3v1h-3zM20 13h1v1h-1zM23 13h1v1h-1zM0 14h3v1h-3zM4 14h3v1h-3zM9 14h2v1h-2zM12 14h1v1h-1zM14 14h2v1h-2zM18 14h1v1h-1zM20 14h5v1h-5zM0 15h1v1h-1zM2 15h1v1h-1zM4 15h2v1h-2zM9 15h2v1h-2zM12 15h1v1h-1zM14 15h1v1h-1zM16 15h4v1h-4zM21 15h2v1h-2zM24 15h1v1h-1zM0 16h1v1h-1zM2 16h1v1h-1zM4 16h4v1h-4zM9 16h1v1h-1zM11 16h3v1h-3zM15 16h6v1h-6zM22 16h2v1h-2zM8 17h1v1h-1zM10 17h3v1h-3zM16 17h1v1h-1zM20 17h1v1h-1zM22 17h2v1h-2zM0 18h7v1h-7zM8 18h1v1h-1zM10 18h2v1h-2zM14 18h1v1h-1zM16 18h1v1h-1zM18 18h1v1h-1zM20 18h1v1h-1zM24 18h1v1h-1zM0 19h1v1h-1zM6 19h1v1h-1zM8 19h1v1h-1zM11 19h1v1h-1zM13 19h1v1h-1zM15 19h2v1h-2zM20 19h1v1h-1zM23 19h2v1h-2zM0 20h1v1h-1zM2 20h3v1h-3zM6 20h1v1h-1zM8 20h1v1h-1zM11 20h2v1h-2zM14 20h7v1h-7zM0 21h1v1h-1zM2 21h3v1h-3zM6 21h1v1h-1zM8 21h1v1h-1zM10 21h6v1h-6zM17 21h2v1h-2zM23 21h2v1h-2zM0 22h1v1h-1zM2 22h3v1h-3zM6 22h1v1h-1zM9 22h3v1h-3zM13 22h1v1h-1zM15 22h3v1h-3zM20 22h5v1h-5zM0 23h1v1h-1zM6 23h1v1h-1zM10 23h2v1h-2zM14 23h1v1h-1zM17 23h1v1h-1zM19 23h2v1h-2zM22 23h3v1h-3zM0 24h7v1h-7zM8 24h1v1h-1zM12 24h1v1h-1zM16 24h1v1h-1zM21 24h1v1h-1zM24 24h1v1h-1z"/></svg>'}<div><b>${tk?'このページの「別のタブで遊ぶ」から、カメラで遊べます':'ブラウザで開くと、カメラで遊べます'}</b><a href="${u}" target="_blank" rel="noopener">${location.host}</a></div></div><button type="button" class="btn big" id="hkcp">リンクをコピー</button>`;
  const a=el.querySelector('a'), b=$('#hkcp'); a.onclick=e=>{ e.preventDefault(); e.stopPropagation(); b.click(); };
  b.onclick=async()=>{ let ok=false; try{ await navigator.clipboard.writeText(u); ok=true; }catch(_){ try{ const t=document.createElement('textarea'); t.value=u; t.readOnly=true; t.style.cssText='position:fixed;top:0;left:0;opacity:0'; document.body.append(t); t.select(); ok=document.execCommand('copy'); t.remove(); }catch(_){} }
    b.textContent=ok?'コピーしました':'コピーできませんでした'; el.querySelector('b').textContent=ok?'アドレス欄に貼り付けて開く':'ブラウザで、このアドレスを開く'; };
  el.scrollIntoView({block:'center'}); }
async function scSee(){ if(HKF){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return; } if(HKB){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return; } const t0=performance.now(); stp('try'); scAudio(); eyOn(); ocOn(); LKS=null; const el=$('#scan'), my=++SCT;
  el.innerHTML=scHead()+'<div class="sc-cam"><video playsinline muted autoplay></video><div class="lks"></div><span class="sc-zm" aria-hidden="true"></span><div class="sc-txt" id="sctx" aria-live="polite">準備しています…</div></div><button type="button" class="btn big" id="scsh" disabled>撮る</button><div><button type="button" class="btn small" id="scx">閉じる</button></div>';
  $('#scx').onclick=()=>{ scStop(); scIdle(); }; const v=el.querySelector('video'), cam=el.querySelector('.sc-cam'), tx=$('#sctx'), b=$('#scsh'); el.scrollIntoView({block:'start'});
  try{ if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) throw new Error('none');
    if(!SCS||!SCS.getTracks().some(t=>t.readyState==='live')){ const st=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:1920},height:{ideal:1080}}}); if(my!==SCT){ st.getTracks().forEach(t=>t.stop()); return; } SCS=st; scZoomOn(st.getVideoTracks()[0]); }
    v.srcObject=SCS; await v.play().catch(()=>{}); while(my===SCT&&!v.videoWidth) await scWait(50); }
  catch(e){ if(my!==SCT) return; scStop(); if(HKFR&&!HKPP&&(e.message==='none'||e.name==='NotAllowedError'&&performance.now()-t0<800)){ HKB=true; scIdle(); hkOut(); return; } scIdle(e&&e.name==='NotAllowedError'?'カメラが許可されていません\nブラウザの設定で許可するか、写真を選んでください':e&&e.name==='NotFoundError'?'カメラが見つかりません\nスマホで開くか、撮った写真を選んでください':'このブラウザではカメラが使えません\n写真を選ぶか、SafariやChromeで開いてください'); return; }
  if(my!==SCT) return; dyGet().then(()=>scHeadUp()).catch(()=>{}); stp('cam'); tx.textContent=SC_OB; b.disabled=false; scPinch(cam,v); scZoomDraw(); lkStart(v,cam,tx,my,l=>shot(l));
  // l：押したリンク。なければ「撮る」
  async function shot(l){ if(b.disabled) return; b.disabled=true; stp(l?'link':'shot'); scAudio(); v.pause(); const W=l?null:lkMid(), k=LKS.best(l||W), sq=scSq(k.c,k.c.width,k.c.width); let c=l||W?lkPic(k,l||W):sq; tx.hidden=false; LKS.hold=1e15; if(l){ l.e.classList.add('hit'); cam.classList.add('lkgo'); tx.textContent=l.w; loadTitle(l.t).catch(()=>{}); } else { cam.classList.add('on'); tx.textContent=W?W.w:'見分けています…'; }
    const r=l?await lkAsk(l,c):W?await scRead(W,sq):await scName(c); if(r.sq) c=sq; if(my!==SCT) return; cam.classList.remove('on');
    if(r.say){ if(r.off){ scStop(); scIdle(r.say); return; } tx.innerHTML=scEr(r.say); scBuzz(); } else { tx.textContent=r.w; if(await scPick({...r,pic:c,...(l?{fix:1}:{})},r.title,c,my)) return; }
    if(my!==SCT) return; cam.classList.remove('lkgo'); LKS.clear(); LKS.hold=tx.querySelector('.sc-er')?performance.now()+4000:0; v.play().catch(()=>{}); if(SCZ.d!==Math.max(1,SCZ.z/SCZ.n)) scZoomDraw(); b.disabled=false; }
  b.onclick=()=>shot(); }
async function scShot(f){ const b=new Uint8Array(await f.arrayBuffer()), v=new DataView(b.buffer), n=b.length;
  const read=o=>{ try{ const le=b[o]===0x49, u2=p=>v.getUint16(p,le), u4=p=>v.getUint32(p,le); if(!(le&&b[o+1]===0x49||b[o]===0x4d&&b[o+1]===0x4d)||u2(o+2)!==42) return false;
      const ifd=q=>{ const R=new Map(), c=u2(q); for(let k=0;k<c&&k<300;k++){ const e=q+2+k*12; R.set(u2(e),e); } return R; };
      const str=e=>{ if(e===undefined||u2(e+2)!==2) return ''; const c=u4(e+4), a=c>4?o+u4(e+8):e+8; return String.fromCharCode(...b.subarray(a,a+Math.min(c,64))).replace(/\0[\s\S]*$/,'').trim(); };
      const A=ifd(o+u4(o+4)), x=A.get(0x8769); if(x===undefined) return false; const B=ifd(o+u4(x+8)), t=B.get(0x829a); if(t===undefined) return false; const r=o+u4(t+8);
      return !!(str(A.get(0x10f))||str(A.get(0x110)))&&/^(19|20)\d\d:\d\d:\d\d /.test(str(B.get(0x9003)))&&u4(r)>0&&u4(r+4)>0; }catch(_){ return false; } };
  const id=(p,t)=>[...t].every((c,k)=>b[p+k]===c.charCodeAt(0));
  if(b[0]===0xff&&b[1]===0xd8){ for(let p=2;p+4<n&&b[p]===0xff;){ const k=b[p+1]; if(k===0xda) break; const z=v.getUint16(p+2); if(k===0xe1&&id(p+4,'Exif\0\0')) return read(p+10); p+=2+z; } return false; }
  for(let p=b.indexOf(0x45);p>=0&&p<n-14;p=b.indexOf(0x45,p+1)) if(id(p,'Exif\0\0')&&read(p+6)||id(p,'EXIF')&&(read(p+8)||id(p+8,'Exif\0\0')&&read(p+14))) return true;   // HEIC・WebP など
  return false; }
async function scObFile(f){ stp('photo'); eyOn(); const my=++SCT, el=$('#scan'); let c=null, im=null;
  try{ im=await createImageBitmap(f); c=scSq(im,im.width,im.height); c._ph=true; if(my!==SCT) return; }catch(_){ if(my===SCT) scIdle('写真を開けませんでした\n別の写真を選んでください'); return; }
  try{ if(!await scShot(f).catch(()=>false)){ if(my===SCT) scIdle('保存した画像は呼び出せません\n自分で撮った、元の写真を選んでください',c); return; } if(my!==SCT) return;
    el.innerHTML=scHead()+'<div class="sc-pv"></div><div class="sc-txt" id="sctx" aria-live="polite">見分けています…</div>'; el.querySelector('.sc-pv').append(c); el.querySelector('.sc-pv').scrollIntoView({block:'center'});
    const sq=c, W=await ocShot(im,my).catch(()=>null); if(my!==SCT) return; if(W){ c=ocPic(im,W,im.width,im.height,0); c._ph=true; const e=el.querySelector('.sc-pv canvas'); if(e) e.replaceWith(c); $('#sctx').textContent=W.w; }
    const r=W?await scRead(W,sq):await scName(c); if(my!==SCT) return; if(r.sq) c=sq; if(r.say) return scIdle(r.say,c); if(await scPick({...r,pic:c},r.title,c,my)) return; if(my===SCT) scIdle(); }
  catch(_){ if(my===SCT) scIdle('見分けられませんでした\nもう一度試してください',c); } }
// ピッ → 今日の王者と1戦 → カメラへ戻る。カメラは試合の画面の裏で開いたまま待つ。王座を見に行くときと、写真・図鑑で断るときは true を返して、この回を終える
async function scPick(w,t,F,my){ const tx=$('#sctx')||$('#scan .sc-msg'), say=x=>{ if(F._ph){ scIdle(x,w.pic); return true; } if(tx) tx.innerHTML=scEr(x); scBuzz(); return false; }, fix=!w.bk&&!w.txt&&!w.fix, ng=async()=>{ const h=await scNg(w,t,my); if(my!==SCT) return true; if(h) return scPick({...h,k:h.title,pic:w.pic,v:w.v,fix:1},h.title,F,my); if(F._ph){ scIdle(); return true; } if(tx) tx.textContent=SC_OB; return false; }, nx=w.bk?'ほかのものを選んでください':'ほかのものを写してください';
  scBeep(); if(tx) tx.textContent=w.w; let i=-1; try{ [i]=await Promise.all([loadTitle(t),dyGet()]); }catch(_){}
  if(my!==SCT) return true; if(i<0||!DAY) return say('読み込めませんでした\n通信の状態を確かめて、もう一度試してください'); if(BLOCK.has(i)) return say(`「${w.w}」は、いま使えません\n${nx}`);
  const name=F_name(i), p=scPw(i), own=wdGet()[t], isNew=!w.bk&&!!w.proof&&!(own&&own[3]), add=()=>{ if(!w.proof||w.bk) return; wdAdd(t,name,w.proof,p,w.shelf); mnPut(t,w.pic); if(!w.txt&&w.v) emSave(t,w.v,w.fix); wdDraw(); };
  if(fix&&(t===DAY.champ.title||DAY.met.includes(t))){ if(await scSame(name,t===DAY.champ.title?'いまの王者です':'もう王者と戦いました',w.pic)) return ng(); if(my!==SCT) return true; add(); if(F._ph){ scIdle(); return true; } if(tx) tx.textContent=SC_OB; return false; }
  if(t===DAY.champ.title||DAY.met.includes(t)) add();
  if(t===DAY.champ.title) return say(`「${name}」は、いまの王者です\n${nx}`); if(DAY.met.includes(t)) return say(`「${name}」は、もう王者と戦いました\n${nx}`);
  const cam=!!$('#scan .sc-cam'), L={name,p,isNew,t,cam,nx:cam?'次を撮る':w.bk?'次を選ぶ':'次を撮る',go:'',ng:fix}; let d; if(fix){ if(await scCall(L,w.pic)==='ng') return my!==SCT||ng(); if(my!==SCT) return true; add(); d=await dyAsk(t,w.proof); } else { add(); [d]=await Promise.all([dyAsk(t,w.proof||mnProof(t)),scCall(L,w.pic)]); } if(L.off) L.off(); if(my!==SCT) return true;
  if(d.error){ if(d.known) DAY.met.push(t); scHeadUp(); return say(/。/.test(d.error)?d.error.replace('。','\n'):d.error+'\n'+nx); }
  stp('',1); const win=d.result==='win', S=shMy(), old=S.find(x=>x.r===d.champ.id), b=await loadTitle(d.champ.title).catch(()=>-1); if(old){ if(win) S.splice(S.indexOf(old),1); else if(!d.gone) old.df=(old.df||0)+1; }   // 自分どうしの試合は、あとで知らせない
  if(win){ if(d.reign) S.push({r:d.reign,k:d.field,t,n:name,df:0}); const o=mrGet(); o.th=(+o.th||0)+1; if(w.txt) o.wd=1; if(b>=0&&p*3<=scPw(b)) o.low=1; mrPut(o); } shPut(S); wlFight(t,d);
  const key=d.field+'/'+d.champ.id; Object.assign(L,{d,win,foe:d.champ.display,first:DYF!==key}); DYF=key; dyTo(d.cur,win?d.champ.title:''); if(!win&&DAY.champ.id===d.champ.id) DAY.met.push(t); if(my!==SCT) return true;
  if(b>=0) await new Promise(done=>{ L.done=done; MODE={res:d,no:d.reignNo}; ORIG={k:'scan',live:L}; startBattle([i,b]); if(!ringOn()) done(); }); else L.go='home';
  w.go=L.go; dyGet(true).then(()=>scHeadUp()).catch(()=>{}); if(my!==SCT) return true; wdDraw(); if(L.go==='home'){ scStop(); scIdle(); $('#scan').scrollIntoView({block:'start'}); return true; } scHeadUp(); if(tx) tx.textContent=SC_OB; return false; }
// 挑戦を送る。送る間に王者が替わっていたら、新しい王者に1回だけ挑み直す
async function dyAsk(t,proof,re){ let d, name=''; try{ name=localStorage.getItem('hk-name')||''; }catch(_){} const c=DAY.champ;
  try{ d=await fetch(API+'/api/field/challenge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t,field:DAY.k,champ:{no:c.no,title:c.title},name,client:clientId(),proof,...statTag()})}).then(r=>r.json()); }catch(_){ return {error:'つながりませんでした。通信の状態を確かめて、もう一度試してください'}; }
  if(d.changed&&d.champ){ dyTo(d.champ); return re||d.champ.title===t?{error:`王者が「${d.champ.display}」に替わりました`}:dyAsk(t,proof,1); } return d; }
/* 戦闘力：記事の基礎の力と技の強さから出す目安。重みは、身近な言葉204個×大物31体の実際の試合に合わせて決めた（2026-12-25）。数字で上回って負ける試合が16〜19%と多かったブラックホール・鳴門海峡・ハッブル宇宙望遠鏡は、相手から外した（2026-12-27。残り28体では全体の約6%、いちばん多いストーンヘンジで約12%）。勝敗の計算には使わない */
const SC_W=[0.015,0.08601,0.04553,0.03355,-0.00633,-0.14433,0.02927,-0.12168,0.00397,0.01111,-0.04309,0.00717,0.00219,0.05078,0.38754];   // 最後の1つは必殺技の珍しさ（SK）
function scPw(i){ const P=(POOL[i]||[]).filter(m=>m[3]), v=P.map(m=>m[4]).sort((a,b)=>b-a), k=t=>P.reduce((a,m)=>m[0]===t?Math.max(a,m[4]):a,0), x=[...F[i][3].slice(0,4),v.slice(0,5).reduce((a,b)=>a+b,0),Math.min(12,v.length),...['STRIKE','MULTI','SUMMON','GUARD','BIND','HEAL','HASTE','SLOW'].map(k),SK[i]?SK[i][1]:2], s=x.reduce((a,b,j)=>a+b*SC_W[j],0); return Math.max(100,Math.round(10**(s-1.22))); }
/* 音：名前が出るときの上がる3音と、エラーの低い2音。カメラを開いたときに用意した音の出口を使う */
function scTone(L,v){ try{ const t0=SCA.currentTime; for(const [d,f,n,ty] of L){ const o=SCA.createOscillator(), g=SCA.createGain(), t=t0+d; o.type=ty||'square'; o.frequency.value=f; g.gain.setValueAtTime(v,t); g.gain.linearRampToValueAtTime(0,t+n); o.connect(g).connect(SCA.destination); o.start(t); o.stop(t+n+.02); } }catch(_){} }
/* モノを呼び出す演出。終わるか、押されたら次へ進む */
function scCall(L,pic){ document.querySelectorAll('.call').forEach(e=>e.remove()); let still=false; try{ still=matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  const N=L.name.length<9?[L.name]:fellNm(L.name), top=Math.max(...N.map(x=>x.length)), e=document.createElement('div'), tg=L.isNew?'はじめて！':''; e.className='call'+(L.p>=8000?' t3':L.p>=2500?' t2':''); e.setAttribute('aria-hidden','true');
  const g=tg?`<span class="ctg">${tg}</span>`:''; e.innerHTML=`<div class="cbg"></div><div class="cbx">${pic?`<div class="cph">${g}</div>`:g}<b style="font-size:min(${Math.floor(86/top)}vw,76px)">${N.map(esc).join('<br>')}</b><div class="cpw">戦闘力 <i>${still?scNum(L.p):'0'}</i></div>${L.ng?'<button type="button" class="btn small cng">ちがう</button>':''}</div><div class="cfl"></div>`; if(L.ng) e.classList.add('ask');
  if(pic){ const c=document.createElement('canvas'); c.width=pic.width; c.height=pic.height; c.getContext('2d').drawImage(pic,0,0); e.querySelector('.cph').prepend(c); }
  document.body.append(e); const n=e.querySelector('.cpw i'), t0=performance.now(); if(!still){ n.style.minWidth=(scNum(L.p).length*.66)+'em'; n.style.textAlign='right'; const up=()=>{ if(!e.isConnected) return; const k=Math.max(0,Math.min(1,(performance.now()-t0-850)/600)); n.textContent=scNum(Math.round(L.p*(1-(1-k)**3))); if(k<1) requestAnimationFrame(up); }; up(); }
  scTone([[.55,523,.12],[.67,659,.12],[.79,L.p>=2500?1047:784,.3]],.07); const T=[setTimeout(()=>{ if(e.isConnected&&L.p>=8000) oshiTape(); },700),setTimeout(()=>{ n.textContent=scNum(L.p); },1500)];   // 描画が間引かれる端末でも、数字は必ず出し切る
  if(L.ng){ e.removeAttribute('aria-hidden'); L.off=()=>{ e.classList.add('bye'); setTimeout(()=>e.remove(),260); }; return new Promise(ok=>{ const go=()=>{ e.querySelector('.cng').style.visibility='hidden'; e.onclick=null; ok(); }; T.push(setTimeout(go,3000)); const cut=()=>{ T.forEach(clearTimeout); document.querySelectorAll('.oshi-tape').forEach(x=>x.remove()); n.textContent=scNum(L.p); }; e.onclick=()=>{ cut(); go(); }; e.querySelector('.cng').onclick=v=>{ v.stopPropagation(); cut(); e.remove(); ok('ng'); }; }); }
  return new Promise(ok=>{ T.push(setTimeout(ok,2350),setTimeout(()=>e.remove(),2650)); e.onclick=()=>{ T.forEach(clearTimeout); e.remove(); document.querySelectorAll('.oshi-tape').forEach(x=>x.remove()); ok(); }; }); }
/* 名前の選び直し。下から出る1枚の紙。閉じる・戻るは「撮り直す」と同じ */
function scAsk(html,pic,set){ let dl=$('#scdlg'); if(!dl){ dl=document.createElement('dialog'); dl.id='scdlg'; dl.className='dexdlg'; document.body.append(dl); } dl.innerHTML=`<div class="ng"><div class="ngp"></div>${html}</div>`; if(pic){ const c=document.createElement('canvas'); c.width=pic.width; c.height=pic.height; c.getContext('2d').drawImage(pic,0,0); dl.querySelector('.ngp').append(c); }
  return new Promise(ok=>{ dl.onclose=()=>ok(null); set(dl,v=>{ dl.onclose=null; dl.close(); ok(v); }); if(!dl.open) dl.showModal(); }); }
const scSame=(name,why,pic)=>scAsk(`<b class="ngh" role="alert">「${esc(name)}」は、<br>${why}</b><button type="button" class="btn big" data-n="">次を撮る</button><div><button type="button" class="btn small" data-n="1">ちがう</button></div>`,pic,(dl,go)=>{ dl.setAttribute('aria-label','撮ったモノ'); dl.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>go(b.dataset.n)); });
async function scNg(w,t,my){ if(w.mem) emDrop(t); return scAsk('<b class="ngh" aria-live="polite">見直しています…</b><div class="ngl"></div><div><button type="button" class="btn small" id="ngx">撮り直す</button></div>',w.pic,async(dl,go)=>{ dl.setAttribute('aria-label','名前を選び直す'); dl.querySelector('#ngx').onclick=()=>go(null);
  const r=await scAskAI(w.pic,0,null,true), H=[], S=new Set([t]); if(my!==SCT||!dl.open||!dl.querySelector('.ngl')) return; for(const h of [...(r.say?[]:[r,...r.alt]),...(w.alt||[])]) if(!S.has(h.title)&&H.length<4){ S.add(h.title); H.push(h); }
  dl.querySelector('.ngh').textContent=H.length?'どれですか？':'ほかの名前が見つかりません'; const l=dl.querySelector('.ngl'); l.innerHTML=H.map((h,i)=>`<button type="button" class="btn" data-i="${i}">${esc(h.title.replace(/ \(.*$/,''))}</button>`).join(''); l.querySelectorAll('[data-i]').forEach(b=>b.onclick=()=>go(H[+b.dataset.i])); }); }
/* エラーの札。x は「理由\n次にすること」。pic があれば、どの写真のことかも出す */
const scEr=(x,pic)=>{ const [a,b]=String(x).split('\n'); return `<div class="sc-er${pic?' p':''}" role="alert">${pic?`<img src="${pic.toDataURL('image/jpeg',.7)}" alt="">`:''}<span><b>${esc(a)}</b>${esc(b||'')}</span></div>`; };
const scBuzz=()=>{ scTone([[0,196,.12,'sawtooth'],[.15,147,.22,'sawtooth']],.06); try{ navigator.vibrate&&navigator.vibrate([60,60,60]); }catch(_){} };
const fellGone=()=>document.querySelectorAll('.fell').forEach(e=>e.remove());
/* 大きな名前の折り返し：文字の種類が変わる所のうち、まん中に近い所で2行に分ける */
const fellNm=n=>{ if(n.length<7) return [n]; const k=c=>/[ァ-ヶー]/.test(c)?1:/[ぁ-ん]/.test(c)?2:/[・\s]/.test(c)?3:/[一-龠々]/.test(c)?4:5, m=n.length/2; let b=Math.ceil(m), g=n.length*.22; for(let i=2;i<n.length-1;i++) if(k(n[i])!==k(n[i-1])&&k(n[i])!==3&&Math.abs(i-m)<g){ g=Math.abs(i-m); b=i; } return [n.slice(0,b),n.slice(b)]; };
const FCROWN='<svg viewBox="0 0 120 80"><defs><linearGradient id="fcg" x2="0" y2="1"><stop offset="0" stop-color="#fff6b0"/><stop offset=".45" stop-color="#ffcf1f"/><stop offset="1" stop-color="#e08600"/></linearGradient></defs><g stroke="#3a0206" stroke-width="5" stroke-linejoin="round"><path fill="url(#fcg)" d="M14 66 6 22l27 18L60 8l27 32 27-18-8 44z"/><rect x="12" y="60" width="96" height="15" rx="4" fill="url(#fcg)"/><circle cx="6" cy="19" r="6" fill="#ff3b5c"/><circle cx="60" cy="8" r="7.5" fill="#ff3b5c"/><circle cx="114" cy="19" r="6" fill="#ff3b5c"/></g><path fill="#e3122b" stroke="#3a0206" stroke-width="3" d="m60 36 9 11-9 11-9-11z"/><g fill="#2a6bff" stroke="#3a0206" stroke-width="2"><circle cx="33" cy="67.5" r="4"/><circle cx="87" cy="67.5" r="4"/></g><circle cx="60" cy="67.5" r="4" fill="#18c26b" stroke="#3a0206" stroke-width="2"/></svg>';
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
/* 王者に挑んだ試合の共有画像。cpInfo：絵と文の中身 → cpDraw：絵 → cpGo：共有 */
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
/* 2つの記事の対決：両方に記録のある項目から、差のいちばん大きいものを1つ。記事そのものの数字（文字数・閲覧数など）は使わない */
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
/* 戦闘力の札。どの画面でも同じ形で出す */
const pwTx=i=>i>=0&&F[i]&&POOL[i]?`<span class="pwt">戦闘力 <b>${scNum(scPw(i))}</b></span>`:'';
const mnImg=i=>{ const p=mnGet()[F[i][1]]; return /^data:image\/jpeg;base64,[A-Za-z0-9+\/=]+$/.test(p||'')?`<img class="mnp" src="${p}" alt="">`:''; };   // 自分が撮ったモノなら、その写真を添える
const F_name=i=>F[i][0];
document.addEventListener('visibilitychange',()=>{ if(document.hidden&&SCS){ const on=!!$('#scan video'); scStop(); if(on) scIdle(); } });
scIdle(); if(HKF) $('#setupx').open=true;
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
})();
