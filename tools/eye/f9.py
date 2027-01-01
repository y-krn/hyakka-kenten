# 種類ごとの確かさ（学習に使わなかった4分の1と試験の写真）と、ほかの写真での言い過ぎを調べる
import sys; sys.argv=['x','hold.pt']; from f8 import *
X2,M2,i2=fdat('ctrain'); h=np.arange(len(X2))%4==OFF; XH=np.concatenate([X,X2[h]]); MH=np.concatenate([M,M2[h]]); th2=det(XH)<th; P=prob(net,mu,XH)
f=P[:,B:]; a=f.argmax(1); o,c,j,fp=dec(P); res={}
for g in (.3,.35,.4,.45,.5):
    for t in (.3,.35,.4):
        k=(c>=g)&th2; q=k&(fp>=t); print(g,t,'決めた%.2f 細かい%.3f 正%.3f'%(k.mean(),q.mean(),(MH[np.arange(len(P)),j]>0)[q].mean()),end=' | ')
    r=[]
    for s in ['big','clutter','wide','person']:
        it=[S[s][i] for i in np.load(E+f'q8_{s}.npz')['i']]; oo,cc,_,_=dec(prob(net,mu,F[s])); kk=(cc>=g)&(TT[s]<th); r.append('%s %.0f(%.0f)'%(s,kk.mean()*100,np.mean([TI[a] in x.get('ok',[]) for a,x,q in zip(oo,it,kk) if q] or [0])*100))
    print(r)
q=(c>=.35)&th2&(fp>=.35); st=[]
for n,t in enumerate(FT):
    y=MH[:,B+n]>0; s=q&(j==B+n); par=NEW[t][0]; rel=[(MH[i,AN[IX2[par]]].any()) for i in np.where(s)[0]]; bad=collections.Counter(TI[k] if k<B else FT[k-B] for i in np.where(s&~y)[0] for k in np.where(M2x[i])[0]) if 0 else collections.Counter(FT[k-B] if k>=B else TI[k] for i in np.where(s&~y)[0] for k in np.where(MH[i]>0)[0])
    st.append((t,int(y.sum()),int(s.sum()),int((s&y).sum()),bad.most_common(3)))
pickle.dump(st,open(E+'fst.pkl','wb'))
print('正しさ6割未満',[x for x in st if x[2]>=3 and x[3]/x[2]<.6]); print('ほとんど答えない',[(x[0],x[1],x[2]) for x in st if x[2]<3])
