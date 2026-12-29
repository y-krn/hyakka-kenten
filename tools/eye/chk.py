# できたファイルそのもので試験する
from e5 import *; import pickle,onnxruntime as ort; from emb import pic; from concurrent.futures import ThreadPoolExecutor
so=ort.SessionOptions(); so.intra_op_num_threads=1; Q=ort.InferenceSession('/home/user/lab/eye/eye.onnx',so); J=json.load(open('/home/user/lab/eye/eye.json')); P0,_,_=pickle.load(open(E+'head.pkl','rb')); G=np.eye(len(sm)+1,dtype=bool); G[:-1,:-1]|=sm>=.95; NN=TITLES+['人']; out={}
for s in SETS+['wide']:
    ix=np.load(E+f'q8_{s}.npz')['i']; L=[S[s][i] for i in ix]
    with ThreadPoolExecutor(4) as t: R=list(t.map(lambda x:Q.run(None,{'x':pic('/home/user/lab/'+(x['f'] if 'f' in x else 'img/'+x['k'][1]+'.jpg'),224).transpose(2,0,1)[None]}),L))
    p=np.concatenate([r[0] for r in R]); t=np.concatenate([r[1] for r in R]); o=p.argmax(1); c=(p*G[o]).sum(1)*(o<len(TITLES)); w=np.array([NN[a] in x['ok'] if x.get('ok') else NN[a]==x.get('word') for a,x in zip(o,L)]); out[s]=(p,t)
    print(s,len(L),' '.join('%s 決めた%.0f%% 正しい%.0f%%'%(k,d.mean()*100,w[d].mean()*100 if d.any() else 0) for k in('sure','loose') for d in [(c>=J[k])&(t<J['text'])]),'頭だけのときと同じ %.2f'%(o==P0[s].argmax(1)).mean())
pickle.dump(out,open(E+'chk.pkl','wb'))
