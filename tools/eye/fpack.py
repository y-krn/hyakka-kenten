# 細かい種類も答える端末の目を1つのファイルにまとめる
from f7 import *; from net import Vit; import gzip; from onnxruntime.quantization import quantize_dynamic,QuantType
SURE,LOOSE,KIND=.40,.25,.50; O_='/home/user/lab/eye/'; net,mu0,FT_=torch.load(E+'fine.pt',weights_only=False); assert FT_==FT; z=det(np.zeros((1,192)))[0]; W=det(np.eye(192))-z
class Mo(nn.Module):
    def __init__(s): super().__init__(); s.v=Vit('Ti_16'); s.h=net; s.mu=nn.Parameter(mu0); s.w=nn.Parameter(torch.tensor(W,dtype=torch.float32)[:,None]); s.z=float(z)
    def forward(s,x): f=s.v(x); f=f/f.norm(dim=1,keepdim=True)*20; return s.h(f-s.mu).softmax(1),(f@s.w)[:,0]+s.z
f=O_+'full.onnx'; torch.onnx.export(Mo().eval(),(torch.zeros(1,3,224,224),),f,input_names=['x'],output_names=['p','t'],opset_version=17,dynamo=False); quantize_dynamic(f,O_+'eye.onnx',weight_type=QuantType.QInt8,per_channel=True)
N={i:[int(j) for j in np.where(sm[i]>=.95)[0] if j!=i] for i in range(len(TITLES))}
json.dump({'titles':TITLES,'near':{i:v for i,v in N.items() if v},'fine':FT,'up':PA[B:].tolist(),'sure':SURE,'loose':LOOSE,'kind':KIND,'text':round(float(th),3)},open(O_+'eye.json','w'),ensure_ascii=False,separators=(',',':'))
d=open(O_+'eye.onnx','rb').read(); open(O_+'eye.onnx.gz','wb').write(gzip.compress(d,9,mtime=0)); print(len(FT),len(d),os.path.getsize(O_+'eye.onnx.gz'),os.path.getsize(O_+'eye.json'))
g=collections.defaultdict(list); [g[NEW[t][0]].append(t) for t in FT]; R=[t for t in TITLES if t in g]
open('/home/user/pv/tools/fine.txt','w').write('# 端末の目（lib/eye/）だけが知っている細かい種類。1行に「大きな名前<タブ>細かい記事名|…」。大きな名前は tools/shelf.txt の記事。mk_site.py が worker/src/mono.mjs に写す\n# 写真で6割以上当たると確かめた種類だけを入れてある。変えるときは、端末の目も鍛え直す（tools/eye/README.md）\n'+''.join(f'{p}\t{"|".join(g[p])}\n' for p in R))
