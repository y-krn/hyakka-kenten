import sys; sys.argv=['x']; from get import *; from emb import *; from net import texts,SigTxt
L=json.load(open('/home/user/lab/oi/umb.json')); C=[[('train',k) for k in L[i:i+200]] for i in range(0,len(L),200)]
with ThreadPoolExecutor(8) as t: list(t.map(many,C))
L=[k for k in L if os.path.exists('img/'+k+'.jpg')]; print(len(L),flush=True)
e=run(SigImg('siglip2_b32_256').eval(),['/home/user/lab/img/'+k+'.jpg' for k in L],3); W=['a japanese oil-paper umbrella (wagasa)','a chinese paper parasol','a black umbrella','a colorful rain umbrella','a beach umbrella','a patio umbrella','a folded umbrella','a lace parasol','a transparent plastic umbrella','people with umbrellas in the rain']
t=texts(SigTxt('siglip2_b32_256').eval(),W); e=e/np.linalg.norm(e,axis=1,keepdims=True); p=e@t.T; np.savez('emb/umb.npz',id=L,p=p); a=p.argmax(1); print({w:int((a==i).sum()) for i,w in enumerate(W)})
