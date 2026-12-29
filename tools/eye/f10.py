# 厳しい測り方：外した種類の写真に細かい名前を答えたら、まちがいに数える
import sys; sys.argv=['x','hold.pt']; from f8 import *
def strict(s,keep=None):
    U=FS['fumb']; L=[x for x in (FS[s]+(U[8:] if s=='ctrain' else U[:8])) if x['k'][1] in FEAT]; return np.array([[t in FT and t in x['fine'] or False for t in FT] for x in L]),[x for x in L]
X2,M2,i2=fdat('ctrain'); R=[]
for s,XX,sel in (('ctest',X,slice(None)),('ctrain',X2,np.arange(len(X2))%4==OFF)):
    ms,L=strict(s); assert len(ms)==len(XX); R.append((XX[sel],ms[sel],[x for x,q in zip(L,np.arange(len(L))%4==OFF if s=='ctrain' else np.ones(len(L),bool)) if q]))
for nm,(XX,ms,L) in zip(('試験','取り置き'),R):
    P=prob(net,mu,XX); o,c,j,fp=dec(P); tx=det(XX)<th; kn=ms.any(1); par=np.array([any(OUT[t][0]==TI[a] or t==TI[a] for t in x['fine']) for x,a in zip(L,o)])
    for g in(.35,.4):
        for t in(.3,.35,.4,.45,.5):
            k=(c>=g)&tx; q=k&(fp>=t); ok=ms[np.arange(len(P)),np.maximum(j-B,0)]&(j>=B)
            print(nm,g,t,'覚えた種類の写真%d枚：細かく正解%.0f%% 大きく正解%.0f%% 細かくまちがい%.0f%% 大きくまちがい%.0f%% 迷い%.0f%%'%(kn.sum(),*[100*v[kn].mean() for v in (q&ok,k&~q&par,q&~ok,k&~q&~par,~k)]),'| 覚えていない種類%d枚：細かく答えた%.0f%% 大きく正解%.0f%%'%((~kn).sum(),100*q[~kn].mean(),100*(k&~q&par)[~kn].mean()),'| 細かい答え全体の正しさ%.0f%%'%(100*ok[q].mean()))
