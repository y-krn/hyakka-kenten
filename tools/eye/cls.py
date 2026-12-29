import sys; sys.path.insert(0,'/home/user/lab/src'); exec(open('/home/user/lab/src/pick.py').read().replace('\nmain()\n','\n'))
Tn=load([('train','train-annotations-bbox.csv')]); S=json.load(open(O+'sets.json')); C={}
for s in ('train','train2'):
    for x in S[s]:
        b=Tn[tuple(x['k'])]; m=[(a,n) for n,a,*_ in b if n in T and a>.08]; q=max(m)[0] if m else 0
        C[x['k'][1]]=sorted({n for a,n in m if a>=q*.5})
json.dump(C,open(O+'cls.json','w')); print(len(C),sum(1 for v in C.values() if v))
