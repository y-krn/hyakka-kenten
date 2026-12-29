import sys,json,os,numpy as np,onnxruntime as ort; sys.path.insert(0,'/home/user/lab/src'); from emb import pic; from concurrent.futures import ThreadPoolExecutor
S=json.load(open('oi/sets.json')); F=json.load(open('oi/fsets.json')); D={s:S[s] for s in('big','clutter','wide','person','text','en')}; D['fresh']=F.get('fresh',[]); D['fine']=F['ctest']+F['fumb'][:8]; so=ort.SessionOptions(); so.intra_op_num_threads=1
f={'new':'eye/eye.onnx','old':'/tmp/old.onnx'}[sys.argv[1]]; Q=ort.InferenceSession(f,so); m=[]; P=[]
with ThreadPoolExecutor(2) as t:
    for s,L in D.items():
        L=[x for x in L if os.path.exists(x['f'] if 'f' in x else 'img/'+x['k'][1]+'.jpg')]; R=list(t.map(lambda x:Q.run(None,{'x':pic(x['f'] if 'f' in x else 'img/'+x['k'][1]+'.jpg',224).transpose(2,0,1)[None]}),L)); P+=[r[0][0] for r in R]; m+=[{'s':s,'t':float(r[1][0]),'ok':x.get('ok') or x.get('fine') or ([x['word']] if 'word' in x else [])} for r,x in zip(R,L)]
P=np.array(P,np.float32); P.tofile(f'/tmp/p_{sys.argv[1]}.bin'); json.dump({'k':P.shape[1],'m':m},open(f'/tmp/p_{sys.argv[1]}.json','w'))
