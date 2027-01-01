# 紙に書いた文字の写真を模した画像。a=紙いっぱい b=机などに置いた紙 c=ほかのモノに貼ったメモ d=印刷した文字
import sys,random,json,os; sys.path.insert(0,'/home/user/lab/src'); from truth import *
from playwright.sync_api import sync_playwright
L='/home/user/lab/'; S=json.load(open(L+'oi/sets.json')); R=random.Random(11)
W=[t for t in TITLES if len(t.split(' (')[0])<=8]; R.shuffle(W); TEST,TRAIN=W[:400],W[400:]
F={'yomogi':'Yomogi','klee-one':'Klee One','yusei-magic':'Yusei Magic','zen-kurenaido':'Zen Kurenaido','hachi-maru-pop':'Hachi Maru Pop','noto-sans-jp':'Noto Sans JP'}
css=''.join(f'<link rel=stylesheet href="file://{L}font/{k}/400.css">' for k in F)
def html(w,kind,font,bg):
    ink=R.choice(['#1a1a1a','#223','#1b2a6b','#a01818','#333']); pap=R.choice(['#f4f1e8','#fbfbf8','#e9e6da','#f7ec8a','#e8eef4']); n=len(w)
    size={'a':1.0,'b':.62,'c':.38,'d':.8}[kind]; p=448*size*(1.15 if kind=='a' else 1); fs=min(p*.86/n,p*.5); x=R.uniform(-.12,.12)*448*(1-size)*2; y=R.uniform(-.12,.12)*448*(1-size)*2
    line='background-image:repeating-linear-gradient(transparent 0 27px,#9bb6d6 27px 28px);' if R.random()<.3 else ''
    back=f'background:url(file://{bg}) center/cover' if kind!='a' else 'background:#cfc8ba'
    return f'''<meta charset=utf8>{css}<body style="margin:0;width:448px;height:448px;overflow:hidden;{back};display:flex;align-items:center;justify-content:center;perspective:900px">
<div style="width:{p}px;height:{p*(1 if kind=='a' else R.uniform(.5,.85))}px;background-color:{pap};{line}box-shadow:3px 5px 12px #0007;display:flex;align-items:center;justify-content:center;transform:translate({x}px,{y}px) rotate({R.uniform(-12,12)}deg) rotateX({R.uniform(-22,22)}deg) rotateY({R.uniform(-18,18)}deg)">
<span style="font:{fs}px '{F[font]}';color:{ink};white-space:nowrap;-webkit-text-stroke:{R.choice([0,.6,1.5])}px {ink}">{w}</span></div>
<div style="position:fixed;inset:0;background:linear-gradient({R.randint(0,359)}deg,#0000,#000{R.choice('2345')});backdrop-filter:blur({R.choice([0,.4,.8])}px)"></div>'''
def job(name,words,fonts,bgs,kinds):
    out=[]
    for i,t in enumerate(words):
        k=kinds[i%len(kinds)]; b=R.choice(bgs); f='noto-sans-jp' if k=='d' else R.choice(fonts); out.append((name,i,t,k,f,b))
    return out
big=[x for x in S['big'] if os.path.exists(L+'img/'+x['k'][1]+'.jpg')]; tr=[x for x in S['train'][:3000] if os.path.exists(L+'img/'+x['k'][1]+'.jpg')]
J=job('test',TEST,['zen-kurenaido','hachi-maru-pop'],big[:300],'abcd')+job('train',TRAIN[:800],['yomogi','klee-one','yusei-magic'],tr,'abcd')
P={'text':[],'texttrain':[]}
with sync_playwright() as p:
    b=p.chromium.launch(args=['--allow-file-access-from-files']); g=b.new_page(viewport={'width':448,'height':448})
    for n,i,t,k,f,bg in J:
        h=L+f'txt/p.html'; open(h,'w').write(html(t.split(' (')[0],k,f,L+'img/'+bg['k'][1]+'.jpg')); g.goto('file://'+h,wait_until='load'); g.evaluate('document.fonts.ready'); o=f'txt/{n}{i}.jpg'; g.screenshot(path=L+o,type='jpeg',quality=80)
        P['text' if n=='test' else 'texttrain'].append({'f':o,'word':t,'kind':k,'bg':bg.get('ok')})
S.update(P); json.dump(S,open(L+'oi/sets.json','w'),ensure_ascii=False); print(len(J))
