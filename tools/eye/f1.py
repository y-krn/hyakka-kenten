import sys,csv,collections,json,subprocess,pickle
O='/home/user/lab/oi/'; ids=set(l.split(',',1)[0] for l in open(O+'train-annotations-bbox.csv')); print(len(ids),flush=True)
N={a:b for a,b in csv.reader(open(O+'oidv7-class-descriptions.csv'))}; C=collections.Counter(); V=collections.Counter(); o=open(O+'trall.csv','w')
p=subprocess.Popen(['curl','-sS','https://storage.googleapis.com/openimages/v7/oidv7-train-annotations-human-imagelabels.csv'],stdout=subprocess.PIPE,text=True)
for l in p.stdout:
    a=l.rstrip().split(',')
    if a[3] in('1.0','1') and a[0] in ids: C[a[2]]+=1; o.write(a[0]+','+a[2]+'\n')
o.close()
for sp in('val','test'):
    for r in csv.reader(open(O+f'oidv7-{sp}-annotations-human-imagelabels.csv')):
        if r[3] in('1.0','1'): V[r[2]]+=1
json.dump({N[k]:[k,C[k],V[k]] for k in N},open(O+'cnt.json','w'),ensure_ascii=False)
v=[C[k] for k in N]; print([sum(x>=t for x in v) for t in(10,20,40,80,200)], [sum(C[k]>=20 and V[k]>=5 for k in N)])
