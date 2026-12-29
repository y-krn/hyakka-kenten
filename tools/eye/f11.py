# ふつうの写真（学習に使った7.7万枚）で、細かい名前を言い過ぎる種類を探す
from f7 import *; import csv; W_=sys.argv[1]   # 引数は λ（f7.py hold λ のあとに動かす）
net,mu,FT_=torch.load(E+f'ord{W_}.pt',weights_only=False); ids=[];X=[]
for s in tr: q=np.arange(len(tr[s][1]))%4==2; X.append(tr[s][0][q]); ids+=[S[s][i]['k'][1] for i in tr[s][1][q]]
X=np.concatenate(X); P=prob(net,mu,X); a=np.zeros((len(P),B),np.float32); pa=PA.numpy(); np.add.at(a.T,pa,P.T); o=a.argmax(1); f=P[:,B:]*(pa[B:][None]==o[:,None]); j=f.argmax(1); fp=f.max(1); k=(a.max(1)>=.4)&(o<B-1)
N={a_:b.lower() for a_,b in csv.reader(open('/home/user/lab/oi/oidv7-class-descriptions.csv'))}; C={c:t for t,(p,v) in OUT.items() for c in v}; I=set(ids); H=collections.defaultdict(set)
for l in open('/home/user/lab/oi/trall.csv'):
    q=l.rstrip().split(',')
    if q[0] in I and N.get(q[1]) in C: H[q[0]].add(C[N[q[1]]])
g=np.array([FT[x] in H[i] for x,i in zip(j,ids)]); hs=np.array([sum(FT[x] in H[i] for i in ids) if 0 else 0 for x in range(len(FT))]); al=collections.Counter(t for i in ids for t in H[i])
for t in(.35,.45,.55,.65): q=k&(fp>=t); print(t,'ふつうの写真で細かく答えた%.3f 印あり%.2f'%(q.mean(),g[q].mean()))
q=k&(fp>=.45); R=[]
for x,t in enumerate(FT): z=q&(j==x); R.append((t,int(z.sum()),int((z&g).sum()),al[t]))
pickle.dump((R,[(ids[i],FT[j[i]],bool(g[i])) for i in np.where(q)[0]]),open(E+'over'+W_+'.pkl','wb'))
print('言い過ぎ',[r for r in sorted(R,key=lambda r:r[2]/max(1,r[1])) if r[1]>=4 and r[2]/r[1]<.5])

XF,MF,_=fdat('ctest'); XH,MH,_=fdat('ctrain'); h=np.arange(len(XH))%4==OFF; XF=np.concatenate([XF,XH[h]]); MF=np.concatenate([MF,MH[h]]); P=prob(net,mu,XF); a=np.zeros((len(P),B),np.float32); np.add.at(a.T,pa,P.T); o=a.argmax(1); f=P[:,B:]*(pa[B:][None]==o[:,None]); j=f.argmax(1); k=(a.max(1)>=.4)&(o<B-1); kn=MF[:,B:].any(1); ok=MF[np.arange(len(j)),B+j]>0
for t in(.25,.35,.45,.55): q=k&(f.max(1)>=t); print(t,'細かい写真：正解%.2f 答えの正しさ%.2f'%((q&ok)[kn].mean(),ok[q].mean()))
