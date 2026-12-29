# 細かい種類の写真を選ぶ：学習は1種類60枚まで、試験は val/test から4枚まで（足りない種類は学習用から分ける）
from f4 import OUT; import csv,json,random,collections
random.seed(5); O='oi/'; N={a:b.lower() for a,b in csv.reader(open(O+'oidv7-class-descriptions.csv'))}
C={c:t for t,(p,v) in OUT.items() for c in v}; ID={a:C[b] for a,b in N.items() if b in C}
S=json.load(open(O+'sets.json')); TE={x['k'][1] for s in('big','clutter','person','wide') for x in S[s]}
P=collections.defaultdict(set); src={}
for r in csv.reader(open(O+'trall.csv')):
    if r[1] in ID and r[0] not in TE: P[r[0]].add(ID[r[1]]); src[r[0]]='train'
for sp in('val','test'):
    for r in csv.reader(open(O+f'oidv7-{sp}-annotations-human-imagelabels.csv')):
        if r[2] in ID and r[3] in('1','1.0') and r[0] not in TE: P[r[0]].add(ID[r[2]]); src[r[0]]='validation' if sp=='val' else 'test'
by=collections.defaultdict(lambda:[[],[]])
for k in sorted(P):
    for t in P[k]: by[t][src[k]!='train'].append(k)
te,tr=set(),collections.Counter(); F=[]; G=[]
for t in sorted(by,key=lambda t:len(by[t][0])+len(by[t][1])):
    a,b=by[t]; random.shuffle(a); random.shuffle(b)
    q=[k for k in b if k not in te and k not in tr][:4]
    if len(q)<3: q+=[k for k in a if k not in te and k not in tr][:3-len(q)]
    for k in q: te.add(k); F.append({'k':[src[k],k],'fine':sorted(P[k]),'t':t})
    n=sum(1 for k in a+b if k in tr)
    for k in (a+b if len(a)<60 else a):
        if n>=60: break
        if k in te or k in tr: continue
        tr[k]=1; n+=1; G.append({'k':[src[k],k],'fine':sorted(P[k])})
G=[x for x in G if x['k'][1] not in te]; random.shuffle(G); random.shuffle(F)
json.dump({'ftest':F,'ftrain':G},open(O+'fsets.json','w'),ensure_ascii=False); print(len(by),len(F),len(G))
