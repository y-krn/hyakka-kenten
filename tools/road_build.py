#!/usr/bin/env python3
# 「リンクで仲間を呼ぶ」のデータを作る：モノの記事 → 本文に出てくるリンク先と、そのつながりが書かれた1文
#   使い方: python3 tools/road_build.py <正本の置き場所> <配布データの data> lib/road
#     正本（Releases の src-…）の links-*.tsv.zst・red-*.tsv.zst・text-*.jsonl.zst と、配布データ（data-…）の a・t・l を使う。zstandard と numpy が必要
#   ・はじめのモノは tools/shelf.txt の記事。その行き先からも、もう1つ先までたどれるようにする（2リンク）
#   ・関連項目や一覧だけにあるリンクは使わない。本文の1文で、つながりが読めるものだけを残す
#   ・出力：lib/road/0〜63.json.gz（記事名の fnv を64で割った余り）= {記事名:[[行き先, 1文, 種類], …良い順]}
#   本文の引用なので、画面では出典（日本語版Wikipedia・CC BY-SA 4.0）を必ず添える
import re, math, json, gzip, sys, io, os, glob, collections
from multiprocessing import Pool
import numpy as np, zstandard
SRC, DATA, OUT = sys.argv[1:4]
NB, NF, KMAX, NMAX = 4096, 64, 4, 12
HUB = re.compile(r'^(紀元前)?\d+年(代)?$|^\d+月\d+日$|^\d+月$|^(紀元前)?\d+世紀$|一覧|^日本$|^アメリカ合衆国$|^東京都$|^ウィキ|^Wikipedia|^ISBN|^国際標準|典拠|^世界の国|^\d+年の|^(昭和|平成|令和|大正|明治)$|コトバンク|^ヒト$|^人間$|^男性$|^女性$|天皇|皇后|皇太子|親王|^戦[前後]$')
NGC = re.compile(r'言語|現代語|方言|文字|識別子|辞典|百科事典|ウェブサイト|周期的に流れる|^世紀$|^十年紀$|^年$|単位|データベース|曖昧さ|雑誌$|新聞$|出版社|ウィキ|日本の元号|語族|仮名|漢字$|学術誌|規格|企業|会社|事業者|疾患|病$|症$|性行為|犯罪|テロ')
GENERIC = re.compile(r'^(英語|語源|商標|登録商標|略語|略称|俗語|特許|法律|政府|国|都市|歴史|文化|社会|生活|人|世界|研究|科学|技術|工業|産業|経済|会社|企業|商品|製品|材料|素材|原料|道具|機械|装置|形状|色|動物|植物|生物|言葉|名称|ブランド|メーカー|日本人|西洋|東洋|製造|生産|貿易|輸入|輸出|販売|家庭|子供|成人|学校|時代|料理|食品|食材|食物|飲料|文章|文学|小説|漫画|アニメ|映画|テレビ|写真|画像|音楽|作品|脚注|書籍|雑誌|新聞|インターネット|通信|情報|デザイン|構造|エネルギー|温度|圧力|体積|質量|重量|長さ|面積|速度|左右|伝統|助数詞|和製英語|.*学)$')
KINDS = [('人', r'^ヒト$'),
 ('作品', r'漫画|アニメ|映画|小説|作品|楽曲|ゲーム|絵画|番組|シリーズ|架空|登場人物|キャラクター|戯曲|童話|オペラ|音楽グループ|アルバム'),
 ('歴史', r'時代|戦争|戦い|戦闘|事件|王朝|文明|革命|運動|祭|歴史|帝国|災害|事故|王国|条約|協定|計画|伝説|神話|神$|妖怪|宗教|宗派|教派|儀式|行事|記念日'),
 ('場所', r'国$|の国|都市|市$|町$|村$|区$|県$|州$|自治体|地域|島|山$|山脈|川$|湖|海|建造物|建築|城$|宮$|寺$|神社|駅|首都|遺跡|大陸|集落|行政|公園|博物館|美術館|塔$|橋$|砂漠'),
 ('自然', r'タクソン|生物|品種|元素|化合物|化学|現象|天体|惑星|鉱物|物質|ホルモン|ビタミン|理論|法則|細胞|器官')]
KINDS = [(k, re.compile(r)) for k, r in KINDS]; KN = [k for k, _ in KINDS] + ['ほか']
STRIP = re.compile(r'^(また|なお|しかし|一方|そのため|さらに|ただし|例えば|たとえば|このため|ちなみに|特に|もっとも|そして|しかしながら|加えて|他にも|他に|ほかに|とくに|実際|従って|したがって|まず|次に|そこで|だが|ところが|以来|その後|このほか|これに対し|それに対し|当初|やがて)、|^また(?=[ァ-ヶ一-龠])|^（\d{4}年\d{1,2}月）')
CLEAN = re.compile(r'（[^（）]{1,8}版）|\([^()]{1,8}版\)|\[[^\[\]]{0,40}\]|（[a-z]{2}:[^（）]*）|\([a-z]{2}:[^()]*\)|（[^（）]*語[:：][^（）]*）|\([^()]*語[:：][^()]*\)|（[a-z]{2}）|\([a-z]{2}\)')
BAD = re.compile(r'\^|https?:|閲覧|ISBN|脚注|出典|ウィキ|\||»|→|参照|節を|^[）」』】、・,.＝]|記事|後述|前述|上述|既述|[左右上下]図|画像|写真[はの左右]|図[はの]|^\d+[.．]?\s|書房|[:：]\s|特許')
SENS = re.compile(r'死体|遺体|自殺|殺人|殺害|殺し|虐|強姦|性的|性器|睾丸|精子|自慰|売春|差別|オウム|麻薬|覚醒剤|大麻|被害|犠牲|死亡|拷問|処刑|死刑|奴隷|戦犯|原爆|ナチ|ヒトラー|容疑|逮捕|窒息|発がん|発癌|感染|慰安|震災|テロ|障害者|民族浄化')
END = re.compile(r'(る|た|い|だ|す|う|く|つ|む|ぶ|ぐ|ぬ|か|ん|説もある)。$')
GOOD = re.compile(r'最初|発祥|由来|初めて|世界一|最古|最大|唯一|伝説|禁止|有名|愛|発明|考案|名付け|もともと|元々|珍し|驚|皇帝|王|将軍|戦|魔|神|宇宙|大流行|贈|献上|好[みんき]|発見|伝わ|伝え|開発|誕生')
def fnv(t):
    h = 0x811c9dc5
    for u in memoryview(t.encode('utf-16-le')).cast('H'): h = ((h ^ u) * 0x01000193) & 0xffffffff
    return h
def base(t): return re.sub(r' \(.*\)$', '', t)
def kind(c, t):
    if NGC.search(c): return None
    for x, L in ((c, KINDS), (base(t), KINDS[2:4])):   # 分類の言葉、なければ記事名の終わり方
        for k, r in L:
            if x and c != 'ヒト' and r.search(x) or k == '人' and x == 'ヒト': return KN.index(k)
    return len(KINDS)
CL = lambda ch: 1 if re.match('[ァ-ヶー]', ch) else 2 if re.match('[一-龠々]', ch) else 3 if re.match('[A-Za-z0-9]', ch) else 0
def whole(z, k):   # 別の言葉の一部（シューストリングの「リン」など）でない
    p = z.find(k)
    while p >= 0:
        a, b = p, p + len(k)
        if not (a and CL(z[a]) and CL(z[a-1]) == CL(z[a])) and not (b < len(z) and CL(z[b-1]) and CL(z[b]) == CL(z[b-1])): return True
        p = z.find(k, p + 1)
    return False
def qual(s, k, srcs):
    s = CLEAN.sub('', s).strip(); s = STRIP.sub('', STRIP.sub('', s)).strip(); n = len(s)
    if not 14 <= n <= 74 or not END.search(s) or BAD.search(s) or SENS.search(s) or not whole(s, k): return None
    if s.count(' ') + s.count('　') >= 2 or '。' in s[:-1]: return None
    if any(s.count(a) != s.count(b) for a, b in ('（）', '()', '「」', '『』', '""')): return None
    if s.count('・') + s.count('、') > 5: return None
    q = 1 + (.6 if any(a in s for a in srcs) else 0) + (.3 if n <= 50 else 0) + (.6 if GOOD.search(s) else 0) - (.5 if s.count('、') + s.count('・') >= 4 else 0)
    if re.match(r'(これ|それ|この|その|あの|同|彼|前者|後者|ここ|そこ|こう|そう|以上|以下|他|ほか|どちら|両|いずれ)', s): q -= 1
    if re.search(r'など(が|の|に|で|も|を|、|と|は)', s): q -= .35
    return q, s
def rd(f): return io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, 'rb')), encoding='utf-8', newline='\n')
def src1(a):
    i, S = a; L, T = {}, {}
    for l in rd(f'{SRC}/links-{i:05d}.tsv.zst'):
        if l[:l.find('\t')] in S: p = l.rstrip('\n').split('\t'); L[p[0]] = p[2:]
    for l in rd(f'{SRC}/text-{i:05d}.jsonl.zst'):
        k = l.find('", "q"')
        if k > 0 and (t := json.loads(l[6:k+1])) in S: T[t] = json.loads(l)['text']
    return L, T
def red1(i): return dict(l.rstrip('\n').split('\t', 1) for l in rd(f'{SRC}/red-{i:05d}.tsv.zst'))
def tl1(k): return [(t, (k << 10) | i) for i, t in enumerate(json.load(gzip.open(f'{DATA}/t/{k}.json.gz')))]
def info1(a):
    k, W = a; D = json.load(gzip.open(f'{DATA}/a/{k}.json.gz')); o = {}
    for t in W:
        r = D.get(t)
        if not r or r.get('hold'): continue
        m = next((e for e in r['ext'] if e[0] == '_m'), None); o[t] = ((m[5] or 0) if m and len(m) > 5 else 0, (r.get('gen') or {}).get('c', ''))
    return o
def deg1(j):   # リンクされている数と、記事ごとの行き先
    b = np.fromfile(f'{DATA}/l/{j}.bin', dtype=np.uint8); e = np.flatnonzero((b & 0x80) == 0); st = np.r_[0, e[:-1] + 1]; n = e - st + 1; v = np.zeros(len(e), np.int64)
    for k in range(5): m = n > k; v[m] |= (b[st[m] + k].astype(np.int64) & 0x7f) << (7 * k)
    A, p, all_ = {}, 0, []
    for q in range(4):
        N = int(v[p]); p += 1
        for i in range(N):
            m = int(v[p]); p += 1
            if m: d = (np.cumsum(v[p:p+m] + 1) - 1).astype(np.int32); all_.append(d); p += m; A[((4*j+q) << 10) | i] = d
    d = np.concatenate(all_); u, c = np.unique(d, return_counts=True); W = deg1.want
    return u, c, {k: x for k, x in A.items() if k in W} if W else {}
deg1.want = None
def pick(a):   # 1つの記事の行き先を、良い順に
    s, tx, links, alias = a; srcs = {x for x in [base(s)] + alias if len(x) >= 2 or CL(x[0]) == 2}; ky = collections.defaultdict(set)
    for x, t, kd in links:
        for k in {base(t), base(x)}:
            if (len(k) >= 3 or len(k) == 2 and re.fullmatch('[一-龠々]+|[ァ-ヶー]+', k)) and not any(k in y or y == k for y in srcs): ky[k].add((t, kd))
    if not ky: return s, []
    rx = re.compile('|'.join(sorted(map(re.escape, ky), key=len, reverse=True))); best = {}
    for z in re.split('(?<=。)|\n', tx):
        if len(z) > 140: continue
        for k in set(rx.findall(z)):
            r = qual(z, k, srcs)
            if r:
                for t, kd in ky[k]:
                    if t not in best or r[0] > best[t][0]: best[t] = (*r, kd)
    out = []
    for t, (q, z, kd) in best.items():
        pv, dg, mu, sh = pick.I[t][0], pick.DG.get(t, 0), t in pick.MU.get(s, ()), t in pick.S; lp = math.log10(pv + 10)
        if lp < 3: continue
        out.append((min(lp, 4.8) * .9 - max(0, math.log10(dg + 1) - 2.3) * .75 + q + (.6 if mu else 0) - (.6 if sh else 0) + [.3, .3, .3, 0, 0, -.4][kd], t, z, kd))
    out.sort(reverse=True); g = collections.Counter(); r = []; used = set()
    for _, t, z, kd in out:
        if g[kd] < KMAX and z not in used and len(r) < NMAX: g[kd] += 1; used.add(z); r.append([t, z, kd])
    return s, r
def layer(S, R, rev, ID, NG, DEG, P0):
    global deg1
    L, T = {}, {}
    with Pool() as p:
        for a, b in p.imap_unordered(src1, [(i, S) for i in range(15)]): L.update(a); T.update(b)
        W = collections.defaultdict(set)
        for s in L:
            for x in L[s]:
                t = R.get(x, x)
                if t in ID and t not in NG and not HUB.search(t) and not GENERIC.match(t): W[fnv(t) % NB].add(t)
        I = {}
        for o in p.imap_unordered(info1, list(W.items()), chunksize=32): I.update(o)
    KD = {t: kind(c, t) for t, (pv, c) in I.items() if pv >= 990}; LK = {s: [(x, t, KD[t]) for x in L[s] for t in [R.get(x, x)] if t != s and KD.get(t) is not None] for s in T}
    MU = {s: {t for t in {b for _, b, _ in LK[s]} if (m := DEG[1].get(ID[t])) is not None and (j := np.searchsorted(m, ID[s])) < len(m) and m[j] == ID[s]} for s in LK}
    pick.I, pick.DG, pick.MU, pick.S = I, {t: int(DEG[0][ID[t]]) for t in KD}, MU, P0
    with Pool() as p: return dict(p.imap_unordered(pick, [(s, T[s], LK[s], rev.get(s, [])) for s in T], chunksize=16))
if __name__ == '__main__':
    S = {t for l in open(os.path.dirname(os.path.abspath(__file__)) + '/shelf.txt', encoding='utf-8') if l.strip() and l[0] != '#' for t in l.rstrip('\n').split('\t')[2].split('|')}
    R, ID, DG, A = {}, {}, np.zeros(1 << 22, np.int64), {}
    with Pool() as p:
        for r in p.imap(red1, range(15)): R.update(r)
        for r in p.imap_unordered(tl1, range(NB), chunksize=64): ID.update(r)
    PVOK = set(ID.values()); deg1.want = PVOK
    with Pool() as p:
        for u, c, a in p.imap_unordered(deg1, range(NB // 4), chunksize=8): DG[u] += c; A.update(a)
    rev = collections.defaultdict(list)
    for a, b in R.items(): rev[b].append(a)
    NG = set(json.load(open(DATA + '/norand.json'))) | set(json.load(open(DATA + '/exclude.json')))
    r1 = layer(S, R, rev, ID, NG, (DG, A), S); S2 = {t for v in r1.values() for t, _, _ in v} - S
    print('はじめのモノ', len(r1), '行き先が3つ以上', sum(len(v) > 2 for v in r1.values()), '1リンク目で会える記事', len({t for v in r1.values() for t, _, _ in v}), flush=True)
    r2 = layer(S2, R, rev, ID, NG, (DG, A), S); al = {**r2, **r1}; al = {s: v for s, v in al.items() if v}
    print('2リンク目の入口', len(r2), '3つ以上', sum(len(v) > 2 for v in r2.values()), '会える記事の合計', len({t for v in al.values() for t, _, _ in v}))
    F = [{} for _ in range(NF)]
    for s in sorted(al): F[fnv(s) % NF][s] = al[s]
    os.makedirs(OUT, exist_ok=True); n = 0
    for i, o in enumerate(F):
        b = gzip.compress(json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode(), 9, mtime=0); n += len(b); open(f'{OUT}/{i}.json.gz', 'wb').write(b)
    print('大きさ', n)
