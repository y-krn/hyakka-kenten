# 頭を学ばせる：1回目は SigLIP 2 の答え＋人の印（2万枚）、2回目は1回目の頭の答え＋人の印（全部）, os
from e5 import *; import os,pickle,warnings; from truth2 import *; warnings.filterwarnings('ignore')
CL=json.load(open('/home/user/lab/oi/cls.json')); BXT={t for v in T.values() for t in v}
PP=set(json.load(open('/home/user/lab/oi/ppl.json')))   # 人が主役の写真は、記事名のうしろに足した「人」の枠に入れ、答えない
def oks(s,i):
    if S[s][i]['k'][1] in PP: return [len(TITLES)]
    x=S[s][i]; return [IX[t] for t in x['ok']] if 'ok' in x else [IX[a] for n in CL.get(x['k'][1],[]) for a in T[n]]
def lay(y,s,ix,mix):
    y=np.c_[y,np.zeros(len(y),np.float32)] if y.shape[1]==len(TITLES) else y.copy()
    for k,i in enumerate(ix):
        o=oks(s,i)
        if o: q=np.full(y.shape[1],1e-7,np.float32); q[o]=y[k][o]+.02/len(o); y[k]=(1-mix)*y[k]+mix*q/q.sum()
    return y
n='q8'; F={s:nz(get(n,s)[0])*20 for s in SETS+['wide','texttrain']}; tr={s:(nz(np.load(E+f'q8_{s}.npz')['e']).astype(np.float32)*20,np.load(E+f'q8_{s}.npz')['i']) for s in ['train','train2','train3'] if os.path.exists(E+f'q8_{s}.npz')}
det=logreg(F['texttrain'],tr['train'][0][:4000]); th=np.quantile(det(tr['train'][0][4000:8000]),.95); TT={s:det(F[s]) for s in SETS+['wide']}
def prob(net,mu,X):
    with torch.inference_mode(): return np.concatenate([net(torch.tensor(X[i:i+4096],dtype=torch.float32)-mu).softmax(1).numpy() for i in range(0,len(X),4096)])
def show(net,mu,tag,g=.95):
    P={s:prob(net,mu,F[s]) for s in SETS+['wide']}; G=np.eye(len(sm)+1,dtype=bool); G[:-1,:-1]|=sm>=g; r=ev(P,TT,n,G,th,(.92,.9,.875,.85)); print(tag,g); [print('   ',a,b) for a,b in r.items()]; sys.stdout.flush(); return P
if __name__=='__main__':
    mix=.6; X1,i1=tr['train']; Y1=lay(teach('train'),'train',i1,mix); n1,m1=fit(X1,Y1,ep=10); show(n1,m1,'1回目')
    if len(tr)>1:
        X=[X1];Y=[Y1]
        for s in tr:
            if s!='train': X.append(tr[s][0]); Y.append(lay(prob(n1,m1,tr[s][0]),s,tr[s][1],mix))
        X=np.concatenate(X); Y=np.concatenate(Y); print(X.shape); hid=int(sys.argv[1]) if len(sys.argv)>1 else 1024; n2,m2=fit(X,Y,hid=hid,ep=10,drop=.2); P=show(n2,m2,'2回目'); show(n2,m2,'2回目 仲間なし',1.1)
        torch.save((n2,m2),E+'head.pt'); pickle.dump((P,TT,th),open(E+'head.pkl','wb'))
