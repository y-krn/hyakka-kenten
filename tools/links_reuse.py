#!/usr/bin/env python3
# 百科ダンジョンのつながりとお題を、前の配布データから使い回す（配布データを作るときの「使い回し」。tools/links_build.py の代わり）
#   使い方: python3 tools/links_reuse.py <前の配布データの data> <作っている data>
#   つながり（data/l）：前のファイルを読み、記事の番号を「記事名」経由で新しい data/t の並びに付け替えて書き直す
#     （記事の番号は「振り分け番号 × 1024 ＋ data/t の並び順」なので、記事を足す・外すと同じ区画の番号がずれる）
#     外した記事はつながりから消える。足した記事は、つながりなし（次にゼロから作り直すまで、ほかの記事の扉に出ない）
#   お題（data/dg）：前のものを使う（決まっていたお題が変わらない）。ランダムに出さない記事などになった記事が入った道だけ外す
#   使い回せないとき（お題の残りが少ない、お題に使える道が残らない日がある）は、終了コード 3 で終わる。呼ぶ側はゼロから作る
import sys, os, json, gzip, glob, datetime, re, shutil
import numpy as np
OLD, OUT = sys.argv[1], sys.argv[2]
NB = 4096
MIN_DAYS = int(os.environ.get('MIN_DAYS', '60'))   # お題が、今日から少なくともこの日数ぶん残っていること
HUB = re.compile(r'^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国|^\d+年の|^(昭和|平成|令和|大正|明治)$')   # links_build.py と同じ
def give_up(why): print('使い回せない：', why, flush=True); sys.exit(3)
T0 = [json.load(gzip.open(f'{OLD}/t/{k}.json.gz')) for k in range(NB)]
T1 = [json.load(gzip.open(f'{OUT}/t/{k}.json.gz')) for k in range(NB)]
NEW = {t: (k << 10) | i for k in range(NB) for i, t in enumerate(T1[k])}
remap = np.full(NB << 10, -1, dtype=np.int64)   # 前の番号 → 新しい番号（なくなった記事は -1）
for k in range(NB):
    for i, t in enumerate(T0[k]): remap[(k << 10) | i] = NEW.get(t, -1)
moved = sum(1 for k in range(NB) if T0[k] != T1[k])
print('記事 前', sum(map(len, T0)), '今', len(NEW), '並びが変わった区画', moved, flush=True)
# お題の確かめ（つながりを書く前に。使い回せないなら早く諦める）
today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
DG = {}
for f in sorted(glob.glob(f'{OLD}/dg/*.json')): DG[os.path.basename(f)] = json.load(open(f))
days = sorted(d for m in DG.values() for d in m)
last = days[-1] if days else ''
if not last or (datetime.date.fromisoformat(last) - today).days < MIN_DAYS: give_up(f'お題の残りが少ない（最後の日 {last}、今日 {today}、{MIN_DAYS}日ぶんは要る）')
ng = set(json.load(open(f'{OUT}/norand.json'))) | set(json.load(open(f'{OUT}/exclude.json')))
for f in sorted(glob.glob(f'{OUT}/a/*.json.gz')):
    for t, r in json.load(gzip.open(f)).items():
        if r.get('hold'): ng.add(t)
ok = lambda t: t in NEW and t not in ng and not HUB.search(t)
cut = 0   # 道のりに使えなくなった記事が入った道は外す（外した結果、その日の候補がなくなるなら使い回さない）
for m in DG.values():
    for d in list(m):
        if d < today.isoformat(): continue
        keep = []
        for o in m[d]:
            if not ok(o['s']): cut += len(o['g']); continue
            g = [w for w in o['g'] if all(map(ok, w))]; cut += len(o['g']) - len(g)
            if g: keep.append({**o, 'g': g})
        if not keep: give_up(f'{d} のお題に使える道が残らない')
        m[d] = keep
print('お題：使えなくなった記事が入った道を外した', cut, '本', flush=True)
# つながりを読む
def vdec(b):   # 可変長整数を全部読む（links_build.py の venc の逆）
    a = np.frombuffer(b, dtype=np.uint8); end = np.flatnonzero(a < 128)
    start = np.r_[0, end[:-1] + 1]; pos = np.arange(len(a)) - np.repeat(start, end - start + 1)
    return np.add.reduceat((a & 0x7f).astype(np.uint64) << (7 * pos).astype(np.uint64), start).astype(np.int64)
adj = {}
for j in range(NB // 4):
    v = vdec(open(f'{OLD}/l/{j}.bin', 'rb').read()); p = 0
    for k in range(4 * j, 4 * j + 4):
        n = int(v[p]); p += 1
        if n != len(T0[k]): give_up(f'前のつながりと前の data/t が合わない（区画 {k}）')
        for i in range(n):
            c = int(v[p]); p += 1
            if c:
                L = np.cumsum(v[p:p + c] + 1) - 1; p += c
                s = remap[(k << 10) | i]
                if s < 0: continue
                L = remap[L]; L = np.unique(L[(L >= 0) & (L != s)])
                if len(L): adj[int(s)] = L.astype(np.int32)
    if p != len(v): give_up(f'つながりのファイル {j} の読み残し')
print('つながり', sum(len(x) for x in adj.values()), flush=True)
# 書く（links_build.py と同じ形）
def venc(a):
    a = np.asarray(a, dtype=np.uint64); n = 1 + (a >= 1 << 7) + (a >= 1 << 14) + (a >= 1 << 21) + (a >= 1 << 28)
    pos = np.cumsum(n) - n; out = np.zeros(int(n.sum()), dtype=np.uint8)
    for b in range(5):
        m = n > b
        if not m.any(): break
        out[pos[m] + b] = (((a[m] >> np.uint64(7 * b)) & np.uint64(0x7f)) | ((n[m] > b + 1).astype(np.uint64) << np.uint64(7))).astype(np.uint8)
    return out.tobytes()
os.makedirs(OUT + '/l', exist_ok=True); EMPTY = np.zeros(0, dtype=np.int32); tot = 0
for j in range(NB // 4):
    parts = []
    for k in range(4 * j, 4 * j + 4):
        seq = [np.array([len(T1[k])])]
        for i in range(len(T1[k])):
            L = adj.get((k << 10) | i, EMPTY); seq.append(np.array([len(L)])); seq.append(np.diff(np.r_[-1, L]) - 1)
        parts.append(venc(np.concatenate(seq)))
    b = b''.join(parts); open(f'{OUT}/l/{j}.bin', 'wb').write(b); tot += len(b)
print('つながりのファイル', NB // 4, '個', tot, 'バイト', flush=True)
shutil.rmtree(OUT + '/dg', ignore_errors=True); os.makedirs(OUT + '/dg')
for f, m in DG.items(): json.dump(m, open(f'{OUT}/dg/{f}', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('お題を使い回した', len(days), '日ぶん（最後の日', last, '）', flush=True)
