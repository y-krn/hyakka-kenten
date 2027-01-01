# 8ビットにした目で特徴を作り直す（頭は、実際に端末で動く目に合わせて学ばせる）
import sys; sys.path.insert(0,'/home/user/lab/src'); from emb import *; import onnxruntime as ort; from onnxruntime.quantization import quantize_dynamic,QuantType
from concurrent.futures import ProcessPoolExecutor
F='/home/user/lab/onnx/ti16b.onnx'; Q_='/home/user/lab/onnx/ti16b.q.onnx'; s=None
def f(L):
    global s
    if s is None: o=ort.SessionOptions(); o.intra_op_num_threads=1; s=ort.InferenceSession(Q_,o)
    return np.concatenate([s.run(None,{'x':pic(p,224).transpose(2,0,1)[None]})[0] for p in L])
if __name__=='__main__':
    m=Vit('Ti_16').eval(); torch.onnx.export(m,(torch.zeros(1,3,224,224),),F,input_names=['x'],output_names=['f'],opset_version=17,dynamo=False); quantize_dynamic(F,Q_,weight_type=QuantType.QInt8,per_channel=True)
    S=json.load(open('/home/user/lab/oi/sets.json'))
    with ProcessPoolExecutor(4) as ex:
        for k in ['big','clutter','person','text','texttrain','en','train']:
            L=['/home/user/lab/'+(x['f'] if 'f' in x else 'img/'+x['k'][1]+'.jpg') for x in S[k]]; keep=[i for i,p in enumerate(L) if os.path.exists(p)]; L=[L[i] for i in keep]
            np.savez(O+f'q8_{k}.npz',i=keep,e=np.concatenate(list(ex.map(f,[L[i:i+100] for i in range(0,len(L),100)])))); print(k,flush=True)
