from truth import *; from truth2 import *
O='/home/user/lab/oi/'; N=json.load(open(O+'t2id.json')); random.seed(5); E=collections.defaultdict(set); by=collections.defaultdict(list)
for l in open(O+'tr2.csv'): a,b=l.rstrip().split(','); E[a].add(N[b])
for a,c in E.items():
    for n in c: by[n].append(a)
S=json.load(open(O+'sets.json')); had={x['k'][1] for s in('train','train2') for x in S[s]}; used=set(); W=[]
for n in sorted(by,key=lambda n:len(by[n])):
    L=[k for k in by[n] if k not in used and k not in had]; random.shuffle(L)
    for k in L[:80]: used.add(k); W.append({'k':['train',k],'cls':n})
C={a:b for a,b in csv.reader(open(O+'class-descriptions-boxable.csv'))}; BX=collections.defaultdict(set)
for r in csv.reader(open(O+'train-annotations-bbox.csv')):
    if r[0] in used and C.get(r[2]) in T: BX[r[0]].add(C[r[2]])
for x in W: x['ok']=sorted({t for c in E[x['k'][1]] for t in T2[c]}|{t for c in BX[x['k'][1]] for t in T[c]})
random.shuffle(W); S['train3']=W; print(len(by),len(W)); json.dump(S,open(O+'sets.json','w'),ensure_ascii=False)
