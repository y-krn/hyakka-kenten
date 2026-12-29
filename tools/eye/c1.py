# 人の印の間違いを除くため、大きい目（SigLIP 2）で写真を見直す
import sys,time; sys.path.insert(0,'/home/user/lab/src'); from emb import *; import onnxruntime as ort; from concurrent.futures import ProcessPoolExecutor
s=None
def f(L):
    global s
    if s is None: o=ort.SessionOptions(); o.intra_op_num_threads=1; s=ort.InferenceSession('/home/user/lab/onnx/b32.q.onnx',o)
    n=s.get_inputs()[0].name; return np.concatenate([s.run(None,{n:pic(p,256).transpose(2,0,1)[None]})[0] for p in L])
if __name__=='__main__':
    S=json.load(open('/home/user/lab/oi/fsets.json')); lim=int(sys.argv[2]) if len(sys.argv)>2 else None; k=sys.argv[1]; ids=[x['k'][1] for x in S[k]][:lim]; ids=[i for i in ids if os.path.exists(f'/home/user/lab/img/{i}.jpg')]; t=time.time()
    with ProcessPoolExecutor(4) as ex: e=[]; 
    with ProcessPoolExecutor(4) as ex:
        for n,r in enumerate(ex.map(f,[[f'/home/user/lab/img/{i}.jpg' for i in ids[j:j+50]] for j in range(0,len(ids),50)])):
            e.append(r)
            if n%40==0: print(n*50,round(time.time()-t),flush=True)
    np.savez(f'/home/user/lab/emb/b32q_{k}.npz',id=ids,e=np.concatenate(e)); print('済',len(ids),round(time.time()-t))
