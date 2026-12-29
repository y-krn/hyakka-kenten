# 人の印のうち、大きい目も「その種類らしい」と見たものだけを残す（その種類の名前が、全種類の中で上から3つ以内）
from f4 import OUT; import json,numpy as np,collections,sys
O='oi/'; F=json.load(open(O+'fsets.json')); z=np.load('emb/ftxt.npz'); T=list(z['t']); ow=z['ow']; IX={t:i for i,t in enumerate(T)}
u=lambda a:a/np.linalg.norm(a,axis=1,keepdims=True); en,ja=u(z['en']),u(z['ja']); out={}
def sim(e): 
    s=e@en.T; m=np.full((len(e),len(T)),-9,np.float32); np.maximum.at(m.T,ow,s.T); return .6*m+.4*(e@ja.T)
E={k:np.load(f'emb/b32q_{k}.npz') for k in ('ftest','ftrain','fpool')}; mu=np.concatenate([sim(u(E[k]['e'])) for k in ('ftrain','fpool')]).mean(0)
import torch
Xa=np.concatenate([u(E[k]['e']) for k in E]).astype(np.float32); ids=[str(i) for k in E for i in E[k]['id']]; LB={x['k'][1]:[IX[t] for t in x['fine'] if t in IX] for k in E for x in F[k]}
mm=Xa.mean(0); Xa=torch.tensor((Xa-mm)*30); Ya=torch.zeros(len(ids),len(T)); 
for j,i in enumerate(ids): Ya[j,LB[i]]=1/max(1,len(LB[i]))
rk={}; fo=torch.arange(len(ids))%3; torch.set_num_threads(4)
for v in range(3):   # 残り2/3の印で学ばせた簡単な分類器が、その写真を何番目に挙げるか（一部の間違った印に引きずられにくい）
    w=torch.nn.Linear(768,len(T)); op=torch.optim.AdamW(w.parameters(),3e-3,weight_decay=.3); tri=torch.where(fo!=v)[0]
    for e in range(5):
        pm=tri[torch.randperm(len(tri))]
        for i in range(0,len(pm),512): b=pm[i:i+512]; l=torch.nn.functional.cross_entropy(w(Xa[b]),Ya[b]); op.zero_grad(); l.backward(); op.step()
    te=torch.where(fo==v)[0]; 
    with torch.no_grad(): q=w(Xa[te])
    r_=(-q).argsort(1).argsort(1).numpy()
    for j,i in enumerate(te.tolist()): rk[ids[i]]=r_[j]
for k in E:
    S={x['k'][1]:x for x in F[k]}; m=sim(u(E[k]['e']))-mu*.7; r=(-m).argsort(1).argsort(1); L=[]; n=0
    for j,i in enumerate(E[k]['id']):
        x=S[str(i)]; g=[t for t in x['fine'] if t in IX and (r[j,IX[t]]<3 or rk[str(i)][IX[t]]<3 or r[j,IX[t]]<12 and rk[str(i)][IX[t]]<12)]; n+=len(x['fine'])
        if g: L.append({**x,'fine':g,'all':x['fine'],'top':T[int(m[j].argmax())]})
    out[k]=L; print(k,len(S),'→',len(L))
tr=out['ftrain']+out['fpool']; c=collections.Counter(t for x in tr for t in x['fine']); print('種類',len(c),np.percentile(list(c.values()),[1,5,10,25,50]),[t for t in T if c[t]<15])
F['ctest']=out['ftest']; F['ctrain']=tr; json.dump(F,open(O+'fsets.json','w'),ensure_ascii=False)
