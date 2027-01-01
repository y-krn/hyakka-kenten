import sys; sys.path.insert(0,'/home/user/lab/src'); exec(open('/home/user/lab/src/pick.py').read().replace('\nmain()\n','\n'))
# 人が主役の写真：人の箱が4割以上で、それより大きいモノの箱がない
Tn=load([('train','train-annotations-bbox.csv')]); S=json.load(open(O+'sets.json')); P=[]
for s in ('train','train2','train3'):
    for x in S[s]:
        b=Tn.get(tuple(x['k'])) or []; p=max([a for n,a,*_ in b if n in PERSON],default=0); m=max([a for n,a,*_ in b if n in T],default=0)
        if p>=.4 and m<.25: P.append(x['k'][1])
json.dump(P,open(O+'ppl.json','w')); print(len(P))
