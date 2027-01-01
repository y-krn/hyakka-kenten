# 細かい種類も答える頭を学ばせる。大きな名前だけの写真は「大きな名前＋その中の細かい種類」の合計で比べるので、互いにけんかしない
import contextlib,io,sys; FW=.6; OFF=1; LAM=.35
from e7 import *; from f4 import OUT,N as NEW
NEW['和傘']=['傘',[]]
DEAD=set(json.load(open('/home/user/lab/oi/dead.json'))) if __import__('os').path.exists('/home/user/lab/oi/dead.json') else set()
for t in DEAD: NEW.pop(t,None)
TI=TITLES+['人']; FT=list(NEW); B=len(TI); IX2={**IX,'人':B-1,**{t:B+i for i,t in enumerate(FT)}}; PA=torch.tensor(list(range(B))+[IX[NEW[t][0]] for t in FT]); K=B+len(FT)
FS=json.load(open('/home/user/lab/oi/fsets.json'))
def agg(lp): return torch.full((len(lp),B),-1e9).scatter_reduce(1,PA.expand(len(lp),-1),lp,'amax') if 0 else _lse(lp)
def _lse(lp):
    m=lp.max(1,keepdim=True)[0]; return (torch.zeros(len(lp),B).index_add(1,PA,(lp-m).exp())+1e-12).log()+m
def people():
    f='/home/user/lab/oi/fppl2.json'
    if os.path.exists(f): return set(json.load(open(f)))
    C={a:b for a,b in csv.reader(open('/home/user/lab/oi/class-descriptions-boxable.csv'))}; ids={x['k'][1] for s in ('ctest','ctrain') for x in FS[s]}; p=collections.Counter(); m=collections.Counter(); PN={'Person','Man','Woman','Boy','Girl','Human face','Human body','Human head'}
    for sp in('train','validation','test'):
        for r in csv.reader(open(f'/home/user/lab/oi/{sp}-annotations-bbox.csv')):
            if r[0] in ids: a=(float(r[5])-float(r[4]))*(float(r[7])-float(r[6])); n=C.get(r[2]); D=p if n in PN else m; D[r[0]]=max(D[r[0]],a) if (n in PN or n in T) else D[r[0]]
    o=[k for k in ids if p[k]>=.4 and m[k]<.25]; json.dump(o,open(f,'w')); return set(o)
FEAT={}
def fdat(s):
    if not FEAT:
        for k in ('ftest','ftrain','fpool','fumb'):
            z=np.load(E+f'q8_{k}.npz'); FEAT.update(zip(z['id'].tolist(),z['e']))
    U=[x for x in FS['fumb']]; L=[x for x in (FS[s]+(U[8:] if s=='ctrain' else U[:8])) if x['k'][1] in FEAT]; pp=people(); X=nz(np.stack([FEAT[x['k'][1]] for x in L])).astype(np.float32)*20; M=np.zeros((len(X),K),np.float32)
    for j,x in enumerate(L): M[j,[IX2['人']] if x['k'][1] in pp and '和傘' not in x['fine'] else [IX2[t] for t in x['fine'] if t in IX2] or [IX[OUT[t][0]] for t in x['fine']]]=1   # 外した種類の写真は「大きな名前だけ」が正解だと教える
    k=M.sum(1)>0; return X[k],M[k],np.array([x['k'][1] for x in L])[k]
def fit2(X,Y,XF,MF,YF,hid=1024,ep=10,drop=.2,soft=.3,seed=0,NK=None):
    torch.manual_seed(seed); mu=torch.tensor(X).mean(0); X=torch.tensor(np.concatenate([X,XF]))-mu; n0=len(Y); pw=torch.cat([torch.tensor(Y[:,B-1]>.5),torch.tensor(MF[:,B-1]>0)]); Y=torch.tensor(np.concatenate([Y,YF])); MF=torch.tensor(MF)
    net=nn.Sequential(nn.Linear(X.shape[1],hid),nn.GELU(),nn.Dropout(drop),nn.Linear(hid,K)); opt=torch.optim.AdamW(net.parameters(),1e-3,weight_decay=.05); st=ep*(len(X)//256+1); sch=torch.optim.lr_scheduler.OneCycleLR(opt,3e-3,total_steps=st)
    for e in range(ep):
        pm=torch.randperm(len(X))
        for i in range(0,len(X),256):
            b=pm[i:i+256]; lp=net(X[b]).log_softmax(1); c=-(Y[b]*_lse(lp)).sum(1); f=b>=n0; w=torch.ones(len(b)); w[f]=soft; w[pw[b]]=4
            c=c+NK[b]*LAM*-(Y[b]*lp[:,:B]).sum(1); l=(c*w).sum()   # 細かい種類の印がない普通の写真は、ひかえめに「大きな名前だけ」も正解だと教える（新幹線をTGVと言わないように）
            if f.any(): l=l-(torch.logsumexp(lp[f]+(MF[b[f]-n0]+1e-9).log(),1)).sum()*FW
            l=l/len(b); opt.zero_grad(); l.backward(); opt.step(); sch.step()
        
    return net.eval(),mu
if __name__=='__main__':
    n1,m1=torch.load(E+'head.pt',weights_only=False)   # いまの頭（先生役）
    X=[];Y=[]; nk=[]; nd={b for a,b in ()}; hv=json.load(open('/home/user/lab/oi/fpos.json')); hv=set(hv)
    for s in tr:
        k=np.array([S[s][i]['k'][1] not in hv for i in tr[s][1]]); X.append(tr[s][0]); Y.append(lay(prob(n1,m1,tr[s][0]),s,tr[s][1],.6)); nk.append(k)
    XF,MF,_=fdat('ctrain'); YF=prob(n1,m1,XF); print(XF.shape,len(FT)); hold=len(sys.argv)>1; q=np.arange(len(XF))%4!=OFF if hold else np.ones(len(XF),bool); XF,MF,YF=XF[q],MF[q],YF[q]
    if len(sys.argv)>2:   # ふつうの写真も4分の1を取り置く：引数は λ
        LAM=float(sys.argv[2]); q=[np.arange(len(x))%4!=2 for x in X]; X=[x[z] for x,z in zip(X,q)]; Y=[y[z] for y,z in zip(Y,q)]; nk=[y[z] for y,z in zip(nk,q)]
    net,mu=fit2(np.concatenate(X),np.concatenate(Y),XF,MF,YF,NK=torch.tensor(np.concatenate(nk+[np.zeros(len(XF),bool)]).astype(np.float32))); torch.save((net,mu,FT),E+((f'ord{sys.argv[2]}.pt' if len(sys.argv)>2 else 'hold.pt') if hold else 'fine.pt'))
