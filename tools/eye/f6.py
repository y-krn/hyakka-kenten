# 細かい種類の写真の特徴
import sys; from q8 import *
if __name__=='__main__':
    S=json.load(open('/home/user/lab/oi/fsets.json'))
    with ProcessPoolExecutor(4) as ex:
        for k in sys.argv[1:]:
            L=['/home/user/lab/img/'+x['k'][1]+'.jpg' for x in S[k]]; keep=[i for i,p in enumerate(L) if os.path.exists(p)]; L=[L[i] for i in keep]
            np.savez(O+f'q8_{k}.npz',i=keep,id=[S[k][i]['k'][1] for i in keep],e=np.concatenate(list(ex.map(f,[L[i:i+100] for i in range(0,len(L),100)])))); print(k,len(L),flush=True)
