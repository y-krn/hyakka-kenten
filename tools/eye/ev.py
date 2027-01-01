import sys,json,numpy as np; sys.path.insert(0,'/home/user/lab/src'); from truth import *
E='/home/user/lab/emb/'; S=json.load(open('/home/user/lab/oi/sets.json')); IX={t:i for i,t in enumerate(TITLES)}
nz=lambda a:a/np.linalg.norm(a,axis=-1,keepdims=True)
def lab(n): a=np.load(E+f'txt_{n}.npz')['a']; return nz(nz(a).mean(0))
def get(n,s): z=np.load(E+f'{n}_{s}.npz'); return z['e'],[S[s][i] for i in z['i']]
def logreg(P,N,l2=1e-2,it=300):   # 文字の写真を見つける重み
    X=np.r_[P,N]; y=np.r_[np.ones(len(P)),np.zeros(len(N))]; w=np.where(y>0,.5/len(P),.5/len(N)); m=X.mean(0); sd=X.std(0)+1e-6; Z=(X-m)/sd; b=np.zeros(Z.shape[1]+1); Z1=np.c_[Z,np.ones(len(Z))]; v=0
    for _ in range(it): p=1/(1+np.exp(-Z1@b)); g=Z1.T@(w*(p-y))+l2*np.r_[b[:-1],0]*.1; v=.9*v+g; b-=.5*v
    return lambda Q:np.c_[(Q-m)/sd,np.ones(len(Q))]@b
def decide(V,B,mid,same):
    A=(nz(V)-mid)@B.T; o=np.argsort(-A,1)[:,:12]; R=[]
    G=B@B.T
    for i in range(len(A)):
        t=o[i]; k=1
        while k<11 and G[t[0],t[k]]>=same: k+=1
        R.append((t[0],A[i,t[0]]-A[i,t[k]],A[i,t[0]]))
    return R
def report(name,B,X,Ttr,Ntr,same,quiet=False,targets=(.95,.9)):
    """X: set名→(視覚ベクトル(ラベル空間), 文字検出に使う特徴)"""
    mid=nz(Ntr[0]).mean(0)*.5; det=logreg(Ttr[1],Ntr[1][:4000]); D={}
    for s in ['big','clutter','person','text']:
        V,F=X[s]; it=get(name.split('+')[0],s)[1]; r=decide(V,B,mid,same); D[s]=(r,det(F),it)
    trn=np.sort(det(Ntr[1][4000:8000] if len(Ntr[1])>5000 else Ntr[1])); 
    ok={s:np.array([TITLES[r[0]] in x['ok'] for r,x in zip(D[s][0],D[s][2])]) for s in ['big','clutter']}; gap={s:np.array([r[1] for r in D[s][0]]) for s in D}
    th=np.quantile(trn,.95); out={'top1big':ok['big'].mean(),'top1clut':ok['clutter'].mean()}
    allok=np.r_[ok['big'],ok['clutter']]; ag=np.r_[gap['big'],gap['clutter']]; at=np.r_[D['big'][1],D['clutter'][1]]<th
    for tg in targets:
        g=next((g for g in np.sort(ag) if allok[(ag>=g)&at].mean()>=tg and allok[(ag>=g)&at].size),9)
        q={}
        for s in ['big','clutter']: m=(gap[s]>=g)&(D[s][1]<th); q[s]=(round(m.mean()*100,1),round(ok[s][m].mean()*100,1) if m.any() else None)
        q['人を何かと決めた%']=round(((gap['person']>=g)&(D['person'][1]<th)).mean()*100,1)
        word=np.array([r[0]==IX[x['word']] for r,x in zip(D['text'][0],D['text'][2])]); tm=(gap['text']>=g); kd=np.array([x['kind'] for x in D['text'][2]])
        q['文字：対策なしで書いた言葉に']=[int((word&tm&(kd==k)).sum()) for k in 'abcd']; q['対策あり']=[int((word&tm&(D['text'][1]<th)&(kd==k)).sum()) for k in 'abcd']; q['文字対策ありで何か決めた']=int((tm&(D['text'][1]<th)).sum()); q['gap']=float(g); q['th']=float(th); out[tg]=q
    if not quiet:
        print("##",name,"top1",round(out["top1big"],3),round(out["top1clut"],3))
        for t in targets: print("  ",t,{k:(str(v) if isinstance(v,tuple) else v) for k,v in out[t].items()})
    return out,D,ok,gap,th
