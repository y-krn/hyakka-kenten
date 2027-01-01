from st import *; import torch,torch.nn as nn,torch.nn.functional as Fn
torch.set_num_threads(4); SETS=['big','clutter','person','text','en']; bt=lab('b32')
sm=bt@bt.T; 
def teach(tr='train',t=100):
    e=get('b32',tr)[0]; mid=nz(get('b32','train')[0]).mean(0)*.5; A=(nz(e)-mid)@bt.T*t; A-=A.max(1,keepdims=True); A=np.exp(A); return (A/A.sum(1,keepdims=True)).astype(np.float32)
def fit(X,Y,seed=0,hid=768,ep=12,drop=.3):
    torch.manual_seed(seed); X=torch.tensor(X,dtype=torch.float32); mu=X.mean(0); X=X-mu; Y=torch.tensor(Y)
    net=nn.Sequential(nn.Linear(X.shape[1],hid),nn.GELU(),nn.Dropout(drop),nn.Linear(hid,Y.shape[1])); opt=torch.optim.AdamW(net.parameters(),1e-3,weight_decay=.05); sch=torch.optim.lr_scheduler.OneCycleLR(opt,3e-3,total_steps=ep*(len(X)//256+1))
    for e in range(ep):
        pm=torch.randperm(len(X))
        for i in range(0,len(X),256): b=pm[i:i+256]; l=Fn.cross_entropy(net(X[b]),Y[b]); opt.zero_grad(); l.backward(); opt.step(); sch.step()
    return net.eval(),mu
def ev(P,T,name,G,th,tgs=(.9,.875,.85),v=1):
    c={}; ok={}; t={}
    for s in P:
        it=[S[s][i] for i in np.load(E+f'{name}_{s}.npz')['i']]; o=P[s].argmax(1); c[s]=(P[s]*G[o]).sum(1)*(o<len(TITLES)); t[s]=T[s]<th; ok[s]=np.array([(TITLES+['人'])[a] in x['ok'] if x.get('ok') else (TITLES+['人'])[a]==x.get('word') for a,x in zip(o,it)])
    out={'top1':(ok['big'].mean().round(3),ok['clutter'].mean().round(3))}
    for tg in tgs:
        o=np.argsort(-c['big']); o=o[t['big'][o]]; a=np.cumsum(ok['big'][o])/np.arange(1,len(o)+1); w=np.where(a>=tg)[0]; w=w[w>=20]
        if not len(w): out[tg]=None; continue
        g=c['big'][o[w[-1]]]; out[tg]=' '.join('%s%.0f(%.0f)'%(s,((c[s]>=g)&t[s]).mean()*100,ok[s][(c[s]>=g)&t[s]].mean()*100) for s in P)+' g=%.3f'%g
    return out
if __name__=='__main__':
    n='q8'; F={s:nz(get(n,s)[0])*20 for s in SETS+['train','texttrain']}; det=logreg(F['texttrain'],F['train'][:4000]); th=np.quantile(det(F['train'][4000:8000]),.95); T={s:det(F[s]) for s in SETS}
    for t in (60,100):
        net,mu=fit(F['train'],teach(t=t)); P={s:net(torch.tensor(F[s],dtype=torch.float32)-mu).softmax(1).detach().numpy() for s in SETS}
        for g in (.9,.94,.97,1.1): G=(sm>=g)|np.eye(len(sm),dtype=bool); print(t,g,int(G.sum(1).max()),ev(P,T,n,G,th))
