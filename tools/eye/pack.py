# 端末の目を1つのファイルにまとめる：ViT-Ti/16 ＋ 記事名（と「人」）を答える頭 ＋ 文字の写真を見つける重み
from e7 import *; from net import Vit; import gzip; from onnxruntime.quantization import quantize_dynamic,QuantType
SURE,LOOSE=.30,.18; O_='/home/user/lab/eye/'; net,mu0=torch.load(E+'head.pt',weights_only=False); z=det(np.zeros((1,192)))[0]; W=det(np.eye(192))-z
class M(nn.Module):
    def __init__(s): super().__init__(); s.v=Vit('Ti_16'); s.h=net; s.mu=nn.Parameter(mu0); s.w=nn.Parameter(torch.tensor(W,dtype=torch.float32)[:,None]); s.z=float(z)
    def forward(s,x): f=s.v(x); f=f/f.norm(dim=1,keepdim=True)*20; return s.h(f-s.mu).softmax(1),(f@s.w)[:,0]+s.z
if __name__=='__main__':
    f=O_+'full.onnx'; torch.onnx.export(M().eval(),(torch.zeros(1,3,224,224),),f,input_names=['x'],output_names=['p','t'],opset_version=17,dynamo=False); quantize_dynamic(f,O_+'eye.onnx',weight_type=QuantType.QInt8,per_channel=True)
    N={i:[int(j) for j in np.where(sm[i]>=.95)[0] if j!=i] for i in range(len(TITLES))}
    json.dump({'titles':TITLES,'near':{i:v for i,v in N.items() if v},'sure':SURE,'loose':LOOSE,'text':round(float(th),3)},open(O_+'eye.json','w'),ensure_ascii=False,separators=(',',':'))
    d=open(O_+'eye.onnx','rb').read(); open(O_+'eye.onnx.gz','wb').write(gzip.compress(d,9,mtime=0)); print(len(d),os.path.getsize(O_+'eye.onnx.gz'),os.path.getsize(O_+'eye.json'))
