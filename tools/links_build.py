# リンクのつながりを作る（百科ダンジョン用）：区画ごとのリンク先（正本の links-*.tsv から1列目と3列目以降を取り出したもの）から、
#   1) サイトに置くつながりのファイル data/l/NNNN.bin（1,024個。1つに振り分け4つ分）
#   2) 毎日のお題 data/dg/YYYY-MM.json（今日から DAYS 日分）
# を作る。記事の番号は「振り分け番号 × 1024 ＋ data/t の並び順」（ページ側の data/t と同じ並び）
# つながりは上限なし。収録している記事どうしだけ（転送ページは転送先に読み替える）
import sys, os, json, gzip, glob, datetime, hashlib
import numpy as np
D, OUT = sys.argv[1], sys.argv[2]; DAYS = int(os.environ.get('DAYS', '180'))
NB = 4096
def fnv(t):   # ページ側の fnv と同じ（UTF-16 の単位で数える）
    h = 0x811c9dc5
    for ch in t:
        o = ord(ch)
        for u in ([o] if o < 0x10000 else [0xD800 + ((o - 0x10000) >> 10), 0xDC00 + ((o - 0x10000) & 0x3FF)]):
            h ^= u; h = (h * 0x01000193) & 0xFFFFFFFF
    return h
T = [json.load(gzip.open(f'data/t/{k}.json.gz')) for k in range(NB)]
ID = {}
for k in range(NB):
    for i, t in enumerate(T[k]):
        assert fnv(t) % NB == k, ('振り分けが合わない', t)
        ID[t] = (k << 10) | i
order = [(k << 10) | i for k in range(NB) for i in range(len(T[k]))]; N = len(order)
idmap = np.full(NB << 10, -1, dtype=np.int32); idmap[np.array(order)] = np.arange(N, dtype=np.int32)   # 記事の番号 → 0〜N-1 の通し番号
print('収録している記事（data/t）', N, flush=True)
red = {}
for f in sorted(glob.glob(D + '/red_*.tsv.gz')):   # 毎回同じ結果になるように、読む順を決める（同じ転送ページが2つの区画にあるときは、先に読んだほう）
    for line in gzip.open(f, 'rt', encoding='utf-8'):
        a, _, b = line.rstrip('\n').partition('\t')
        if b in ID: red.setdefault(a, ID[b])
adj = {}
for f in sorted(glob.glob(D + '/links_*.tsv.gz')):
    for line in gzip.open(f, 'rt', encoding='utf-8'):
        p = line.rstrip('\n').split('\t'); s = ID.get(p[0])
        if s is None: continue
        S = set()
        for x in p[1:]:
            j = ID.get(x)
            if j is None: j = red.get(x)
            if j is not None and j != s: S.add(j)
        adj[s] = np.array(sorted(S), dtype=np.int32)
E_ = sum(len(v) for v in adj.values()); print('つながり', E_, flush=True)
# 1) サイトに置くファイル：data/l/NNNN.bin（振り分け 4j〜4j+3）。各振り分け：記事数（可変長整数）、記事ごとに「本数・番号の差分」
def venc(a):   # 可変長整数（7ビットずつ、続きがあれば上の1ビットを立てる）をまとめて作る
    a = np.asarray(a, dtype=np.uint64); n = 1 + (a >= 1 << 7) + (a >= 1 << 14) + (a >= 1 << 21) + (a >= 1 << 28)
    pos = np.cumsum(n) - n; out = np.zeros(int(n.sum()), dtype=np.uint8)
    for b in range(5):
        m = n > b
        if not m.any(): break
        out[pos[m] + b] = (((a[m] >> np.uint64(7 * b)) & np.uint64(0x7f)) | ((n[m] > b + 1).astype(np.uint64) << np.uint64(7))).astype(np.uint8)
    return out.tobytes()
os.makedirs(OUT + '/l', exist_ok=True); tot = 0; EMPTY = np.zeros(0, dtype=np.int32)
for j in range(NB // 4):
    parts = []
    for k in range(4 * j, 4 * j + 4):
        seq = [np.array([len(T[k])])]
        for i in range(len(T[k])):
            L = adj.get((k << 10) | i, EMPTY); seq.append(np.array([len(L)])); seq.append(np.diff(np.r_[-1, L]) - 1)
        parts.append(venc(np.concatenate(seq)))
    b = b''.join(parts); open(f'{OUT}/l/{j}.bin', 'wb').write(b); tot += len(b)
print('つながりのファイル', NB // 4, '個', tot, 'バイト', flush=True)
# 2) 毎日のお題：入口（よく読まれている記事）から、最短3〜4リンクの、よく知られた記事を目的地の候補にする
#   （よく知られた記事どうしは近いので、4〜5リンクにすると候補がほとんどなくなる。ゲームは10リンクまで）
#   道筋には、ゲームで扉に出ない記事（日付・年・一覧など。ページ側の DG_NG と同じ）と、ランダムに出さない記事・扱わない記事・確認中の記事を通さない
#   入口と目的地には、政治・犯罪・事件・宗教団体などの題材と、記事名に罵り言葉があるものを使わない
#   目的地は、日本語版でリンクされている数が GOAL_INL 以上の記事のうち、閲覧数が上位 GOAL_TOP のものから選ぶ。入口も START_INL 以上にする
#     （閲覧数は検索用ダンプの人気度から作った値で、一時的に跳ね上がる記事がある。リンクされている数は跳ね上がらない）
#   同じ目的地・同じ入口は GAP 日のあいだ使わない
#   入口と目的地は「何であるか（Wikidata の分類）」がはっきりした具体的なものにする（2026-12-02）。分類のない記事（性的興奮・裸・縊死など）と、
#     体の部位・病気・死に方・文字などの抽象的な分類（ABSTRACT）は使わない。道筋の途中は今までどおり（ランダムに出さない記事などだけ通さない）
indptr = np.zeros(N + 1, dtype=np.int64); cnt = np.zeros(N, dtype=np.int64)
for s, L in adj.items(): cnt[idmap[s]] = len(L)
indptr[1:] = np.cumsum(cnt); indices = np.zeros(int(indptr[-1]), dtype=np.int32)
for s, L in adj.items():
    a = indptr[idmap[s]]; indices[a:a + len(L)] = idmap[L]
del adj
import re
GOAL_TOP, GOAL_INL, START_INL, GAP = 5000, 300, 100, 30
HUB = re.compile(r'^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^\d+世紀$|一覧|^日本$|^日本語$|^英語$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|^バーチャル国際典拠|^典拠管理|^世界の国|^\d+年の|^(昭和|平成|令和|大正|明治)$')
THEME = re.compile(r'政治家|議員|首相|大臣|大統領|政党|選挙|犯罪|事件|テロ|殺人|死刑|カルト|オウム真理教|新宗教|宗教団体|暴力団|戦争犯罪|強制収容所|ナチ')
SWEAR = re.compile(r'(?i)fuck|shit|bitch|クソ|死ね')
ABSTRACT = re.compile(r'解剖学|病気|疾患|症状|徴候|自殺|死因|字母|アルファベット|発音記号|時間の単位|性行為|性行動|性的指向|複数のトピックが混合')
meta = json.load(open('data/meta.json'))
ng = set(json.load(open('data/norand.json'))) | set(json.load(open('data/exclude.json')))
CLS, PV, INL, BADT = {}, {}, {}, set()
for f in sorted(glob.glob('data/a/*.json.gz')):
    for t, r in json.load(gzip.open(f)).items():
        if r.get('hold'): ng.add(t)
        g = r.get('gen') or {}; CLS[t] = g.get('c', '')
        m = next((e for e in (r.get('ext') or []) if e[0] == '_m' and len(e) > 5), None); PV[t] = (m[5] or 0) if m else 0; INL[t] = (m[3] or 0) if m else 0   # 閲覧数と、リンクされている数（500で頭打ち）
        if THEME.search(' '.join([g.get('c') or '', *(g.get('cc') or [])])) or SWEAR.search(t) or not g.get('c') or ABSTRACT.search(g.get('c') or ''): BADT.add(t)   # 入口と目的地に使わない
ok_end = lambda t: t in ID and t not in ng and t not in BADT and not HUB.search(t)
POP = [t for t in meta.get('popular', []) if ok_end(t) and INL.get(t, 0) >= START_INL]
GOALS = sorted((t for t in PV if ok_end(t) and INL.get(t, 0) >= GOAL_INL), key=lambda t: (-PV[t], t))[:GOAL_TOP]; GOALD = {int(idmap[ID[t]]) for t in GOALS}
NGD = np.array(sorted({int(idmap[ID[t]]) for t in ng if t in ID} | {int(idmap[ID[t]]) for t in ID if HUB.search(t)}), dtype=np.int64)
print('入口の候補', len(POP), '目的地の候補', len(GOALS), '道筋に通さない記事', len(NGD), '題材・分類で外した記事', len(BADT), flush=True)
title = lambda d: T[order[d] >> 10][order[d] & 1023]
H = lambda s: int(hashlib.sha1(s.encode()).hexdigest()[:8], 16)
def bfs(src, maxd=4):
    dist = np.full(N, -1, dtype=np.int8); par = np.full(N, -1, dtype=np.int32); dist[NGD] = -2; dist[src] = 0; f = np.array([src], dtype=np.int32)
    for d in range(1, maxd + 1):
        st = indptr[f]; ln = indptr[f + 1] - st; tl = int(ln.sum())
        if tl == 0: break
        rep = np.repeat(f, ln); off = np.repeat(st - np.cumsum(np.r_[0, ln[:-1]]), ln) + np.arange(tl); nb = indices[off]
        m = dist[nb] == -1; nb = nb[m]; rep = rep[m]
        u, first = np.unique(nb, return_index=True); dist[u] = d; par[u] = rep[first]; f = u
    return dist, par
def path(par, g):
    p = [g]
    while par[p[-1]] >= 0: p.append(int(par[p[-1]]))
    return [title(x) for x in reversed(p)]
def cand(job):   # 入口 s から、その日の目的地の候補（最短の道）を、くじの順に40本まで。使った日の決まりはあとで見る
    day, s = job
    dist, par = bfs(int(idmap[ID[s]]))
    cs = [int(d) for d in np.nonzero((dist == 3) | (dist == 4))[0] if int(d) in GOALD]
    cs.sort(key=lambda d: H(f'dg-goal/{day}/{title(d)}')); out = []
    for g in cs:
        p = path(par, g)
        if CLS.get(p[-1]) and CLS.get(p[-1]) in (CLS.get(p[0]), CLS.get(p[1])): continue   # 目的地は、入口・最初の一歩と違う分類（近すぎるお題を避ける）
        out.append(p)
        if len(out) >= 40: break
    return job, out
os.makedirs(OUT + '/dg', exist_ok=True)
jst = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9); months = {}; used = {}   # used：記事名 → 最後に入口か目的地に使った日（何日目）
DAYL = [(jst + datetime.timedelta(days=k)).strftime('%Y-%m-%d') for k in range(DAYS)]
startof = lambda day, a: POP[H(f'dg-start/{day}/{a}') % len(POP)]
# 先に、各日の入口のくじの最初の PRE 本ぶんを、CPU の数だけ並べて探しておく（たいていの日はこれで足りる。足りない日は、あとでその場で探す）
import multiprocessing as mp
PRE = 6; jobs = sorted({(day, startof(day, a)) for day in DAYL for a in range(PRE)})
with mp.get_context('fork').Pool(os.cpu_count() or 1) as pool: CACHE = dict(pool.map(cand, jobs, chunksize=4))
print('先に探した入口', len(jobs), 'CPU', os.cpu_count(), flush=True)
for k, day in enumerate(DAYL):
    opts = []
    fresh = lambda t: k - used.get(t, -GAP) >= GAP
    for a in range(12):
        if len(opts) >= 4: break   # 入口は4つまで（あとで tools/dg_win.mjs が、決戦で勝てる相棒がいない道を外す。外しても残るように多めに）
        s = startof(day, a)
        if any(o['s'] == s for o in opts) or not fresh(s): continue
        if (day, s) not in CACHE: CACHE[(day, s)] = cand((day, s))[1]
        G = []
        for p in CACHE[(day, s)]:
            if not fresh(p[-1]) or any(p[-1] == q[-1] for o in opts for q in o['g']) or any(p[-1] == q[-1] for q in G): continue
            G.append(p)
            if len(G) >= 8: break
        if G: opts.append({'s': s, 'g': G}); used[s] = k
    for o in opts:   # ページは、各入口の候補を前から試して最初に条件に合う目的地を使う。どれが使われても困らないように、候補の目的地はすべて使った扱いにする
        for q in o['g']: used[q[-1]] = k
    months.setdefault(day[:7], {})[day] = opts
    if k % 20 == 0: print(day, [(o['s'], len(o['g']), len(o['g'][0]) - 1, o['g'][0][-1]) for o in opts], flush=True)
print('探した入口 全部で', len(CACHE), flush=True)
for m, v in months.items(): json.dump(v, open(f'{OUT}/dg/{m}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('お題', DAYS, '日分', flush=True)
