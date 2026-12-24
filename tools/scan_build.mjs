// 「スキャン」の戦闘力のものさし（data/scan.json）を作る：決まった64体の記事の記録と、それぞれの戦闘力
//   使い方: node tools/scan_build.mjs <配布データの置き場所>（配布データを作り直したら、これも作り直す）
//   戦闘力の式は、画面の scPower（tools/mk_site.py の 209）と同じにする
//   訂正表（fix.json・fixa）に載っている記事は選ばない（ここでは記録を直さずに入れるため）
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import zlib from 'node:zlib'; import { fileURLToPath, pathToFileURL } from 'node:url';
const ROOT=path.join(path.dirname(fileURLToPath(import.meta.url)),'..'), R=path.join(ROOT,'data')+'/', D=path.resolve(process.argv[2]||R)+'/';
// エンジンは analyze を書き出していないので、写しに足して読む（中身は変えない）
const tmp=path.join(fs.mkdtempSync(path.join(os.tmpdir(),'scan-')),'eng.mjs'); fs.writeFileSync(tmp,fs.readFileSync(path.join(ROOT,'worker/src/engine.mjs'),'utf8')+'\nexport {analyze};\n');
const E=await import(pathToFileURL(tmp)); const meta=JSON.parse(fs.readFileSync(D+'meta.json'));
E.setup({base:'file:///data/',nb:meta.nb,ver:meta.build,excl:JSON.parse(fs.readFileSync(R+'exclude.json')),fetch:async u=>{ const p=u.replace('file:///data/','').split('?')[0]; for(const b of [R,D]) try{ return new Response(fs.readFileSync(b+p)); }catch(_){} return new Response('',{status:404}); }});
const J=f=>JSON.parse(fs.readFileSync(f)); const fix=J(R+'fix.json'),fa={}; for(const x of fs.readdirSync(R+'fixa')) Object.assign(fa,J(R+'fixa/'+x));
const nor=new Set(J(D+'norand.json')),ex=new Set(J(R+'exclude.json'));
const fam=`サグラダ・ファミリア ハイスクール!奇面組 トヨタ自動車 ジョジョの奇妙な冒険 孤独のグルメ_(テレビドラマ) ハリー・ポッターシリーズ アポロ計画 Google YouTube ドラゴンボール 名探偵コナン_(アニメ) スター・ウォーズシリーズ ポケットモンスター ワイルド・スピードシリーズ 東京都 渡る世間は鬼ばかり ウィキペディア 進撃の巨人 葬送のフリーレン 半沢直樹 男はつらいよ トイ・ストーリー ゴールドシップ 新世紀エヴァンゲリオン M-1グランプリ 千と千尋の神隠し ドラゴンクエストシリーズ 北斗の拳 有馬記念 美味しんぼ 機動戦士ガンダム 大河ドラマ`.split(' ').map(x=>x.replace(/_/g,' '));
const evc=`味噌汁 コーヒー 毛布 納豆 バナナ カップヌードル ポテトチップス 電子レンジ ボールペン 消しゴム 傘 靴下 カレーライス マグカップ 豆腐 うどん 冷蔵庫 洗濯機 自転車 枕 歯ブラシ 石鹸 トイレットペーパー 牛乳 おにぎり たこ焼き リンゴ 掃除機 眼鏡 椅子 羊羹 こたつ 腕時計 ホチキス 段ボール 輪ゴム 鉛筆 醤油 寿司 ラーメン プリン スリッパ 冷やし中華 コンニャク`.split(' ');
const ok=async t=>{ const i=await E.loadOne(t); return i>=0&&!E.info(i).blocked&&!fix[t]&&!fa[t]&&!nor.has(t)&&!ex.has(t); };
const P=[]; for(const [l,g] of [[fam,'f'],[evc,'e']]){ let n=0; for(const t of l){ if(n>=32)break; if(!await ok(t)){console.log('外す',t);continue;} P.push([t,g]); n++; } console.log(g,n); }
const id=[]; for(const [t] of P) id.push(await E.loadOne(t));
const score=x=>{ let s=0,n=0; for(const p of id){ if(p===x) continue; const r=E.analyze(x,p,true).r; const w=r.w===null?.5:r.w===x?1:0; const k=r.hp[0]/r.max[0]-r.hp[1]/r.max[1]; s+=w*.75+(.5+Math.max(-1,Math.min(1,k))/2)*.25; n++; } return s/n; };
const rec={}; for(const [t] of P){ let k=0; const o=JSON.parse(zlib.gunzipSync(fs.readFileSync(D+'a/'+fnv(t)%meta.nb+'.json.gz'))); rec[t]=o[t]; } function fnv(t){ let h=0x811c9dc5; for(let k=0;k<t.length;k++){ h^=t.charCodeAt(k); h=Math.imul(h,0x01000193)>>>0; } return h>>>0; }
const miss2=P.filter(([t])=>!rec[t]).length; const pw=s=>Math.round(10**(2+2*s)); const js=JSON.stringify({ver:meta.build,list:P.map(([t,g],k)=>[t,g,pw(score(id[k]))]),rec}).replace(/"所属先：/g,'"〜の一部：'); if(miss2) throw new Error('記録が見つからない記事：'+miss2); console.log('data/scan.json',js.length); fs.writeFileSync(path.join(ROOT,'data/scan.json'),js);
