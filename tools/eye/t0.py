import sys; sys.path.insert(0,'/home/user/lab/src'); from net import *; from truth import *
import numpy as np
for n in ['siglip2_b16_256']:
    m=SigTxt(n).eval(); W=[t.split(' (')[0] for t in TITLES]
    a=[texts(m,[p.format(w) for w in W]) for p in ('{}','{}の写真','a photo of {}')]
    np.savez(f'/home/user/lab/emb/txt_{n[8:11]}.npz',a=np.stack(a)); print(n,a[0].shape,flush=True)
