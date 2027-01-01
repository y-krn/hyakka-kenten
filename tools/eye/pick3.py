from truth import *; from truth2 import *
assert not [x for v in T2.values() for x in v if x not in TITLES],[x for v in T2.values() for x in v if x not in TITLES]
O='/home/user/lab/oi/'; N={a:b.lower() for a,b in csv.reader(open(O+'oidv7-class-descriptions.csv'))}
AL={'lime (fruit)':'lime','lighter (device)':'lighter','compact disc (cd)':'compact disc','nail (construction)':'nail','marble (toy)':'marble','go (game)':'go','basketball (ball)':'basketball','volleyball (ball)':'volleyball','baseball (ball)':'baseball','swing (seat)':'swing','crane (machine)':'crane','bridge (structure)':'bridge','wave (noun)':'wave','lotus (plant)':'lotus','water lily (plant)':'water lily','iris (plant)':'iris','cricket (insect)':'cricket'}
N={a:AL.get(b,b) for a,b in N.items()}
ID={a for a,b in N.items() if b in T2}; json.dump({a:N[a] for a in ID},open(O+'t2id.json','w'))
random.seed(3); E=collections.defaultdict(set)
for sp in ('val','test'):
    for r in csv.reader(open(O+f'oidv7-{sp}-annotations-human-imagelabels.csv')):
        if r[2] in ID and r[3] in('1.0','1'): E[('validation' if sp=='val' else sp,r[0])].add(N[r[2]])
B={t for v in T.values() for t in v}; by=collections.defaultdict(list)
for k,c in E.items():
    for n in c:
        if not set(T2[n])<=B: by[n].append(k)
print('写真のある種類',len(by))
# 珍しい種類から順に、1種類3枚まで。正解は、その写真に人が付けた印（箱の印も含む）すべて
S=json.load(open(O+'sets.json')); used=set(); W=[]
C={a:b for a,b in csv.reader(open(O+'class-descriptions-boxable.csv'))}; BX=collections.defaultdict(set)
for sp in ('validation','test'):
    for r in csv.reader(open(O+sp+'-annotations-bbox.csv')):
        if C.get(r[2]) in T: BX[r[0]].add(C[r[2]])
for n in sorted(by,key=lambda n:len(by[n])):
    L=[k for k in by[n] if k not in used]; random.shuffle(L)
    for k in L[:3]: used.add(k); W.append({'k':k,'cls':n,'ok':sorted({t for c in E[k] for t in T2[c]}|{t for c in BX[k[1]] for t in T[c]})})
random.shuffle(W); S['wide']=W[:700]; print(len(W)); json.dump(S,open(O+'sets.json','w'),ensure_ascii=False)
