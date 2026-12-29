import csv,random,json,collections,sys
sys.path.insert(0,'/home/user/lab/src'); from truth import *
random.seed(7); O='/home/user/lab/oi/'
N={a:b for a,b in csv.reader(open(O+'class-descriptions-boxable.csv'))}
def load(fs):
    I=collections.defaultdict(list)
    for sp,f in fs:
        r=csv.reader(open(O+f)); h=next(r); ix={k:i for i,k in enumerate(h)}
        for x in r:
            a=(float(x[ix['XMax']])-float(x[ix['XMin']]))*(float(x[ix['YMax']])-float(x[ix['YMin']]))
            I[(sp,x[0])].append((N.get(x[ix['LabelName']],'?'),a,x[ix['IsGroupOf']],x[ix['IsDepiction']]))
    return I
def main():
    E=load([('validation','validation-annotations-bbox.csv'),('test','test-annotations-bbox.csv')])
    per=lambda b:max([a for n,a,*_ in b if n in PERSON],default=0)
    big=collections.defaultdict(list);clut=[];ppl=[]
    for k,b in E.items():
        m=[(a,n) for n,a,g,d in b if n in T and g!='1' and d!='1']; p=per(b)
        if p>=.4 and not m: ppl.append({'k':k}); continue
        if not m: continue
        a,n=max(m)
        ok=sorted({t for x,y in m if x>=a*.5 for t in T[y]})
        if a>=.3 and p<.1: big[n].append({'k':k,'cls':n,'ok':ok})
        elif .04<=a<.3 and p<.1 and len({y for _,y in m})>=2: clut.append({'k':k,'cls':n,'ok':ok})
    A=[x for n in big for x in random.sample(big[n],min(3,len(big[n])))]; random.shuffle(A)
    print(len(big),len(A),len(clut),len(ppl))
    S={'big':A[:600],'clutter':random.sample(clut,300),'person':random.sample(ppl,150)}
    Tn=load([('train','train-annotations-bbox.csv')]); print('train',len(Tn))
    by=collections.defaultdict(list)
    for k,b in Tn.items():
        m=[(a,n) for n,a,*_ in b if a>.08]
        if m: by[max(m)[1]].append(k)
    tr=[k for n in by for k in random.sample(by[n],min(45,len(by[n])))]; random.shuffle(tr)
    S['train']=[{'k':k} for k in tr[:20000]]; print({k:len(v) for k,v in S.items()})
    json.dump(S,open(O+'sets.json','w'),ensure_ascii=False)

# 練習用の写真を増やす（前の2万枚と重ならないもの）
S=json.load(open(O+'sets.json')); had={x['k'][1] for x in S['train']}; Tn=load([('train','train-annotations-bbox.csv')]); by=collections.defaultdict(list); random.seed(9)
for k,b in Tn.items():
    m=[(a,n) for n,a,*_ in b if a>.08]
    if m and k[1] not in had: by[max(m)[1]].append(k)
tr=[k for n in by for k in random.sample(by[n],min(110,len(by[n])))]; random.shuffle(tr); S['train2']=[{'k':k} for k in tr[:40000]]; print(len(tr)); json.dump(S,open(O+'sets.json','w'),ensure_ascii=False)
