# 印の間違いを除くと減るので、候補の写真を足す（1種類につき、あと90枚まで）
from f4 import OUT; import csv,json,random,collections
random.seed(6); O='oi/'; N={a:b.lower() for a,b in csv.reader(open(O+'oidv7-class-descriptions.csv'))}; C={c:t for t,(p,v) in OUT.items() for c in v}; ID={a:C[b] for a,b in N.items() if b in C}
S=json.load(open(O+'sets.json')); F=json.load(open(O+'fsets.json')); X={x['k'][1] for s in('big','clutter','person','wide') for x in S[s]}|{x['k'][1] for s in('ftest','ftrain') for x in F[s]}
P=collections.defaultdict(set)
for r in csv.reader(open(O+'trall.csv')):
    if r[1] in ID and r[0] not in X: P[r[0]].add(ID[r[1]])
by=collections.defaultdict(list)
for k in sorted(P):
    for t in P[k]: by[t].append(k)
tr=set()
for t in sorted(by,key=lambda t:len(by[t])):
    random.shuffle(by[t]); n=sum(k in tr for k in by[t])
    for k in by[t]:
        if n>=90: break
        if k not in tr: tr.add(k); n+=1
F['fpool']=[{'k':['train',k],'fine':sorted(P[k])} for k in tr]; random.shuffle(F['fpool']); json.dump(F,open(O+'fsets.json','w'),ensure_ascii=False); print(len(tr))
