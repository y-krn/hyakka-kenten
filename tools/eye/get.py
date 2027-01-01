import json,io,os,sys,urllib.request,ssl
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
from PIL import Image
D='/home/user/lab/img/'; os.makedirs(D,exist_ok=True)
S=json.load(open('/home/user/lab/oi/sets.json'))
def g(k):
    f=D+k[1]+'.jpg'
    if os.path.exists(f): return 1
    for _ in range(3):
        try:
            b=urllib.request.urlopen(f'https://open-images-dataset.s3.amazonaws.com/{k[0]}/{k[1]}.jpg',timeout=30).read()
            im=Image.open(io.BytesIO(b)); im.draft('RGB',(640,640)); im=im.convert('RGB'); s=448/min(im.size)
            if s<1: im=im.resize((round(im.width*s),round(im.height*s)),Image.BICUBIC)
            im.save(f,quality=88); return 1
        except Exception as e: err=e
    return 0
def many(c):
    with ThreadPoolExecutor(12) as t: return sum(t.map(g,c))
if __name__=='__main__':
    L=[x['k'] for n in ['big','clutter','person','train'] for x in S[n]]; C=[L[i:i+200] for i in range(0,len(L),200)]
    with ProcessPoolExecutor(4) as p:
        n=0
        for r in p.map(many,C): n+=r; print(n,flush=True)
