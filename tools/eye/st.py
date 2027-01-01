# 小さい目：特徴 → 大きい目(b32)の写真ベクトルへの写し（リッジ回帰）で、記事名と比べられるようにする
from ev import *
def student(n,teach='b32',lam=None):
    f,_=get(n,'train'); F=nz(f); zt=np.load(E+f'{teach}_train.npz'); zs=np.load(E+f'{n}_train.npz'); assert (zt['i'][:len(zs['i'])]==zs['i']).all()
    Y=nz(zt['e'][:len(F)]); mF=F.mean(0); sd=F.std(0); mY=Y.mean(0); Z=(F-mF)/sd; best=None; k=len(Z)*9//10
    for l in (30,100,300,1000,3000):
        W=np.linalg.solve(Z[:k].T@Z[:k]+l*np.eye(Z.shape[1]),Z[:k].T@(Y[:k]-mY)); c=(nz(Z[k:]@W+mY)*Y[k:]).sum(1).mean()
        if best is None or c>best[0]: best=(c,l,W)
    print(n,'教師との近さ',best[:2]); return (lambda q:(nz(q)-mF)/sd@best[2]+mY),F
