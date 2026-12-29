from fine import R; from f4 import OUT; import json,numpy as np; from net import *; import csv
m=SigTxt('siglip2_b32_256').eval(); T=list(OUT); en=[OUT[t][1] for t in T]; W=[e.split(' (')[0] for v in en for e in v]
a=np.mean([texts(m,[p.format(w) for w in W]) for p in('a photo of {}','{}')],0); j=np.mean([texts(m,[p.format(t.split(' (')[0]) for t in T]) for p in('{}','{}の写真')],0)
ow=np.repeat(np.arange(len(T)),[len(v) for v in en]); np.savez('emb/ftxt.npz',en=a,ja=j,ow=ow,t=T); print(a.shape,j.shape)
