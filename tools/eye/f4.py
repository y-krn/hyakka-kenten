from fine import R; from fix import M,A; import json,collections; from truth import TITLES
DROP={'水城','オオツチグモ','エランド','バレエシューズ','スリッポン','足ひれ','棒付きキャンディ','撈麺','チキンナゲット','除雪車','バスケット','アイスティー','乗馬靴','掘削装置','跳開橋環'}
c={k.lower():v for k,v in json.load(open('oi/cnt.json')).items()}; T=set(TITLES); OUT=collections.defaultdict(lambda:[None,[]])
P={'乗りもの':'自動車','機械':'道具'}
for a,t,p in R:
    if a.lower() not in c or t in DROP: continue
    if t not in A: t=M.get(t)
    if not t: continue
    p=P.get(p,p); OUT[t][0]=p; OUT[t][1].append(a.lower())
N={t:v for t,v in OUT.items() if t not in T}
if __name__=='__main__':
    json.dump(OUT,open('oi/fine0.json','w'),ensure_ascii=False)
    n=lambda t:(sum(c[a][1] for a in N[t][1]),sum(c[a][2] for a in N[t][1]))
    print(len(OUT),len(N),'学習+試験<40',[(t,n(t)) for t in N if sum(n(t))<40]); print(sum(n(t)[0] for t in N))
    print(json.dumps(list(N),ensure_ascii=False,separators=(',',':')))
