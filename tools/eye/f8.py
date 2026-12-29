from f7 import *; import csv
net,mu,FT_=torch.load(E+(sys.argv[1] if len(sys.argv)>1 else 'fine.pt'),weights_only=False); assert FT_==FT
n1,m1=torch.load(E+'head.pt',weights_only=False); G=np.eye(B,dtype=bool); G[:-1,:-1]|=sm>=.95; pa=PA.numpy(); FA=set(FT)
def ag(p): o=np.zeros((len(p),B),np.float32); np.add.at(o.T,pa,p.T); return o
print('大きな名前（前→今）  決めた割合・正解')
for s in ['big','clutter','wide','person','text','en']:
    it=[S[s][i] for i in np.load(E+f'q8_{s}.npz')['i']]; r=[]
    for p in (prob(n1,m1,F[s]),ag(prob(net,mu,F[s]))):
        o=p.argmax(1); c=(p*G[o]).sum(1)*(o<B-1)
        for g in(.30,.18): k=(c>=g)&(TT[s]<th); r.append('%.0f%%(%.0f)'%(k.mean()*100,np.mean([TI[a] in x['ok'] if x.get('ok') else TI[a]==x.get('word') for a,x,q in zip(o,it,k) if q] or [0])*100))
    print(s,r)
X,M,ii=fdat('ctest'); P0=prob(net,mu,X); A=ag(P0); o=A.argmax(1); c=(A*G[o]).sum(1)*(o<B-1); tx=det(X)<th
AN=np.zeros((B,K),bool); AN[pa,np.arange(K)]=True
def dec(P,sure=.30):
    A=ag(P); o=A.argmax(1); c=(A*G[o]).sum(1)*(o<B-1); f=P.copy(); f[:,:B]=0; f=f*AN[o]; j=f.argmax(1); return o,c,j,f[np.arange(len(P)),j]
o,c,j,fp=dec(P0); np_=M[:,B-1]>0; k=(c>=.30)&tx; ok=np.array([M[i,a]>0 for i,a in enumerate(j)]); pk=np.array([M[i][AN[a]].any() or M[i,a]>0 for i,a in enumerate(o)])
print('細かい種類の試験',len(X),'人が主役',np_.sum(),' 端末で決めた',k.mean().round(3),'大きな名前の正しさ',pk[k].mean().round(3))
for t in (.2,.3,.4,.5,.6):
    for r in (0,.5):
        q=k&(fp>=t)&(fp>=r*A[np.arange(len(A)),o]); print(t,r,'細かい名前まで %.3f 正しさ %.3f'%(q.mean(),ok[q].mean()),end=' | ')
    print()
f1=F['big']; 
for s in('big','clutter','wide'):
    P=prob(net,mu,F[s]); oo,cc,jj,ff=dec(P); q=(cc>=.3)&(TT[s]<th)&(ff>=.4); print(s,'細かい名前を答えた',q.mean().round(3),collections.Counter(TI[a] for a in oo[q]).most_common(12))
