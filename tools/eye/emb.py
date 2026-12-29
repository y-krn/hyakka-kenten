import sys,os,json,numpy as np,torch
sys.path.insert(0,'/home/user/lab/src'); from net import *; from PIL import Image
from torch.utils.data import DataLoader,Dataset
O='/home/user/lab/emb/'; os.makedirs(O,exist_ok=True)
def pic(f,res):
    im=Image.open(f).convert('RGB'); s=min(im.size); l=(im.width-s)//2; t=(im.height-s)//2
    return np.asarray(im.crop((l,t,l+s,t+s)).resize((res,res),Image.BICUBIC if s<res else Image.LANCZOS),np.float32)/127.5-1
class DS(Dataset):
    def __init__(s,L,r): s.L=L; s.r=r
    def __len__(s): return len(s.L)
    def __getitem__(s,i): return torch.from_numpy(pic(s.L[i],s.r).transpose(2,0,1).copy())
def run(m,L,nt):
    torch.set_num_threads(nt); o=[]
    with torch.inference_mode(),torch.autocast("cpu",torch.bfloat16):
        for n,x in enumerate(DataLoader(DS(L,m.res),64,num_workers=2)):
            o.append(m(x).float().numpy())
            if n%20==0: print(n*64,len(L),flush=True)
    return np.concatenate(o)
MK={'b32':lambda:SigImg('siglip2_b32_256'),'b16':lambda:SigImg('siglip2_b16_256'),'s32':lambda:Vit('S_32'),'ti16':lambda:Vit('Ti_16'),'s16':lambda:Vit('S_16')}
if __name__=='__main__':
    name,sets,nt=sys.argv[1],sys.argv[2].split(','),int(sys.argv[3]); m=MK[name]().eval(); S=json.load(open('/home/user/lab/oi/sets.json'))
    for s in sets:
        L=['/home/user/lab/'+(x['f'] if 'f' in x else 'img/'+x['k'][1]+'.jpg') for x in S[s]]; keep=[i for i,f in enumerate(L) if os.path.exists(f)]; print(name,s,len(keep))
        np.savez(O+f'{name}_{s}.npz',i=keep,e=run(m,[L[i] for i in keep],nt).astype(np.float32))
