# 種類を外す（言い過ぎが見つかったもの）。fpos.json（細かい印のある写真）も作り直す
import json,csv,sys; sys.path.insert(0,'src'); from f4 import OUT
O='oi/'; d=json.load(open(O+'dead.json')); n=[t for t in open(sys.argv[1]).read().strip().split('|')]; print('知らない名前',[t for t in n if t not in OUT]); d=sorted(set(d)|set(n)); json.dump(d,open(O+'dead.json','w'),ensure_ascii=False)
N={a:b.lower() for a,b in csv.reader(open(O+'oidv7-class-descriptions.csv'))}; dd=set(d); C={c for t,(p,v) in OUT.items() if t not in dd for c in v}; ID={a for a,b in N.items() if b in C}
json.dump(sorted({l.split(',')[0] for l in open(O+'trall.csv') if l.rstrip().split(',')[1] in ID}),open(O+'fpos.json','w')); print('外した',len(dd))
