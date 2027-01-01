import numpy as np,torch,torch.nn as nn,torch.nn.functional as F
DL='/home/user/lab/dl/'
class Att(nn.Module):
    def __init__(s,d,h): super().__init__(); s.h=h; s.q=nn.Linear(d,d); s.k=nn.Linear(d,d); s.v=nn.Linear(d,d); s.o=nn.Linear(d,d)
    def forward(s,q,x):
        B,N,D=x.shape; f=lambda t:t.reshape(B,-1,s.h,D//s.h).transpose(1,2)
        a=(f(s.q(q))@f(s.k(x)).transpose(-1,-2)/(D//s.h)**.5).softmax(-1); return s.o((a@f(s.v(x))).transpose(1,2).reshape(B,-1,D))
class Mlp(nn.Module):
    def __init__(s,d,m): super().__init__(); s.a=nn.Linear(d,m); s.b=nn.Linear(m,d)
    def forward(s,x): return s.b(F.gelu(s.a(x),approximate=s.ap))
class Blk(nn.Module):
    def __init__(s,d,h,m): super().__init__(); s.n1=nn.LayerNorm(d,eps=1e-6); s.at=Att(d,h); s.n2=nn.LayerNorm(d,eps=1e-6); s.ml=Mlp(d,m)
    def forward(s,x): y=s.n1(x); x=x+s.at(y,y); return x+s.ml(s.n2(x))
T=lambda a:torch.tensor(np.asarray(a,dtype=np.float32))
def lin(l,k,b,inn=1):
    k=np.asarray(k); b=np.asarray(b); l.weight.data=T(k.reshape(l.in_features,l.out_features).T.copy()); l.bias.data=T(b.reshape(-1))
def ln(l,g,p): l.weight.data=T(g(p+'/scale')); l.bias.data=T(g(p+'/bias'))
def att(a,g,p):
    for m,n in ((a.q,'query'),(a.k,'key'),(a.v,'value'),(a.o,'out')): lin(m,g(f'{p}/{n}/kernel'),g(f'{p}/{n}/bias'))
def mlp(m,g,p): lin(m.a,g(p+'/Dense_0/kernel'),g(p+'/Dense_0/bias')); lin(m.b,g(p+'/Dense_1/kernel'),g(p+'/Dense_1/bias'))
class Vit(nn.Module):   # ImageNet-21k（AugReg）
    def __init__(s,f,res=224):
        super().__init__(); z=np.load(DL+f+'-i21k-300ep-lr_0.001-aug_none-wd_0.03-do_0.0-sd_0.0.npz'); k=z['embedding/kernel']; s.res=res; s.mean=.5; P,_,_,D=k.shape
        s.pe=nn.Conv2d(3,D,P,P); s.pe.weight.data=T(k.transpose(3,2,0,1)); s.pe.bias.data=T(z['embedding/bias']); s.cls=nn.Parameter(T(z['cls'])); s.pos=nn.Parameter(T(z['Transformer/posembed_input/pos_embedding']))
        s.b=nn.ModuleList()
        for i in range(12):
            e=f'Transformer/encoderblock_{i}'; g=lambda n:z[n]; b=Blk(D,D//64,4*D); b.ml.ap='none'; ln(b.n1,g,e+'/LayerNorm_0'); ln(b.n2,g,e+'/LayerNorm_2'); att(b.at,g,e+'/MultiHeadDotProductAttention_1'); mlp(b.ml,g,e+'/MlpBlock_3'); s.b.append(b)
        s.nm=nn.LayerNorm(D,eps=1e-6); ln(s.nm,lambda n:z[n],'Transformer/encoder_norm'); s.D=D
    def forward(s,x):
        x=s.pe(x).flatten(2).transpose(1,2); x=torch.cat([s.cls.expand(x.shape[0],-1,-1),x],1)+s.pos
        for b in s.b: x=b(x)
        return s.nm(x)[:,0]
class SigImg(nn.Module):
    def __init__(s,f,res=256):
        super().__init__(); z=np.load(DL+f+'.npz'); g=lambda n:z['params/img/'+n]; k=g('embedding/kernel'); P,_,_,D=k.shape; s.res=res; s.D=D
        s.pe=nn.Conv2d(3,D,P,P); s.pe.weight.data=T(k.transpose(3,2,0,1)); s.pe.bias.data=T(g('embedding/bias')); s.pos=nn.Parameter(T(g('pos_embedding')))
        s.b=blocks(g,'Transformer',D); s.nm=nn.LayerNorm(D,eps=1e-6); ln(s.nm,g,'Transformer/encoder_norm')
        s.probe=nn.Parameter(T(g('MAPHead_0/probe'))); s.ma=Att(D,D//64); att(s.ma,g,'MAPHead_0/MultiHeadDotProductAttention_0'); s.mn=nn.LayerNorm(D,eps=1e-6); ln(s.mn,g,'MAPHead_0/LayerNorm_0'); s.mm=Mlp(D,4*D); s.mm.ap='none'; mlp(s.mm,g,'MAPHead_0/MlpBlock_0')
    def forward(s,x):
        x=s.pe(x).flatten(2).transpose(1,2)+s.pos
        for b in s.b: x=b(x)
        x=s.nm(x); y=s.ma(s.probe.expand(x.shape[0],-1,-1),x); return (y+s.mm(s.mn(y)))[:,0]
def blocks(g,p,D):
    L=nn.ModuleList(); e=p+'/encoderblock'; C={}
    def G(n):
        if n not in C: C[n]=g(n)
        return C[n]
    for i in range(12):
        h=lambda n:G(n)[i]; b=Blk(D,D//64,4*D); b.ml.ap='none'; ln(b.n1,h,e+'/LayerNorm_0'); ln(b.n2,h,e+'/LayerNorm_1'); att(b.at,h,e+'/MultiHeadDotProductAttention_0'); mlp(b.ml,h,e+'/MlpBlock_0'); L.append(b)
    return L
class SigTxt(nn.Module):
    def __init__(s,f):
        super().__init__(); z=np.load(DL+f+'.npz'); g=lambda n:z['params/txt/'+n]; D=768; s.E=T(g('Embed_0/embedding')); s.pos=nn.Parameter(T(g('pos_embedding'))); s.b=blocks(g,'Encoder_0',D); s.nm=nn.LayerNorm(D,eps=1e-6); ln(s.nm,g,'Encoder_0/encoder_norm'); s.hd=nn.Linear(D,768); lin(s.hd,g('head/kernel'),g('head/bias'))
    def forward(s,i):
        x=s.E[i]+s.pos
        for b in s.b: x=b(x)
        return s.hd(s.nm(x)[:,-1])
def texts(m,L):
    import sentencepiece as sp
    t=sp.SentencePieceProcessor(DL+'gemma_tokenizer.model'); O=[]
    for i in range(0,len(L),64):
        A=[]
        for x in L[i:i+64]: q=(t.encode(x.lower())+[1])[:64]; A.append(q+[0]*(64-len(q)))
        with torch.no_grad(),torch.autocast("cpu",torch.bfloat16): O.append(m(torch.tensor(A)).float())
    return F.normalize(torch.cat(O),dim=1).numpy()
