#!/usr/bin/env python3
# 必殺技のもとになる「記事の本文の1文」を選ぶ（2026-12-31 試作。いまは preview だけが使う）
#   使い方: python3 tools/quote_build.py <配布データの置き場所> <正本の本文 text-*.jsonl.zst の置き場所> <出力 .json.gz>
#     出力：{記事名: [技の名前, その言葉が本文に出てくる記事の数, 言葉, 本文の1文]}。tools/stat_build.mjs が読んで、必殺技（sk・sq）にする
#   決め方：記事に書かれた事実（材料・由来・発明した人など）のうち、自分の本文にも出てくる言葉だけを候補にし、
#     その言葉が出てくる記事が、Wikipedia全体の中でいちばん少ないものを選ぶ。画面に出す記事の数と、必殺技の強さが、同じ1つの数から決まる
#     撮れるモノと王者の候補で、事実がないか、ありふれた事実しかないときは、本文の目を引く文（世界最古・唯一・語源など）から言葉を選び、その言葉を技の名前にする（技の名前は ''）
#     手で作った必殺技（tools/hissatsu.txt）があるモノは、stat_build.mjs がそちらを使う
#   python3 tools/quote_build.py count <正本の本文の置き場所> <出力 .json.gz> … hissatsu.txt の7列目（数える言葉）が出てくる記事の数だけを数える（約1分）
#   対象：年1,000回以上読まれている記事と、撮れるモノ・王者の候補
#   1文は書き換えない。長いときは「…」で前後を省く。本文の引用なので、画面では出典（日本語版Wikipedia・CC BY-SA 4.0）を必ず添える
#   要るもの：pip install pyahocorasick zstandard
import sys, os, re, io, math, json, gzip, glob, collections, multiprocessing as mp
import ahocorasick, zstandard
HERE = os.path.dirname(os.path.abspath(__file__)); PVMIN, MAX, NP = 1000, 64, 4
rows = lambda f: [l.rstrip('\n').split('\t') for l in open(os.path.join(HERE, f), encoding='utf8') if l.strip() and l[0] != '#']
bare = lambda t: re.sub(r'\s*[（(][^（）()]*[）)]$', '', str(t))
lab = lambda x: bare(x[0] if isinstance(x, list) else x)
NOMOVE = {'百科事典の権威', '正体開示', '本業', '総力戦', '同族召喚', '肖像ラッシュ', '多言語詠唱'}   # 言葉が本文の別の話に当たりやすいもの・中身の事実ではないもの
SENS = re.compile('事件|空襲|暗殺|爆撃|襲撃|の死|ショック|窃盗|ヴァンダリズム|火災|攻囲|包囲|遭難|クーデター|コミューン|処刑|戦争$|占領|題材とした')
# 引用しない文：痛ましい話・個人の不名誉・一覧やリンクの寄せ集め
BAD = re.compile('死亡|死去|死者|自殺|殺害|殺人|殺さ|虐殺|虐待|惨殺|処刑|遺体|逮捕|容疑|起訴|有罪|懲役|不倫|離婚|強姦|性的|性行為|売春|奴隷|差別|蔑称|癌|がん患|被災|犠牲|テロ|誘拐|拷問|自爆|切腹|戦死|病死|急死|没し|https?://|閲覧。|ISBN|\\[\\[|\\]\\]|{{|}}|出典|参照|^\\^|脚注|一覧|頁|[Pp]p?\\.\\s*\\d|新書|出版|書店|写真）|ポータル|Help:|視聴できない|ご覧ください|→#')
HINT = {'K': '用|特徴|時代|使', 'S': '作|材|原料|由来|発明|発見|設計|開発|製|登場|属|含|師|父|母|生まれ|語源|名', 'C': '子|作品|弟子', 'L': '面|位置|沿|隣'}
KANA = re.compile('[ァ-ヶー]'); SENT = re.compile('(?<=。)')
def moves():
    M = {}
    for m in re.finditer(r"^ (P\d+):\['([A-Z])','([^']+)'", open(os.path.join(HERE, 'page_src.html'), encoding='utf8').read(), re.M): M[m[1]] = (m[3], m[2])
    return M
def cands(a):
    fs, M, MUST = a; T = {}; TI = set()
    for f in fs:
        for t, r in json.load(gzip.open(f)).items():
            TI.add(bare(t))
            pv = next((e[5] for e in r.get('ext') or [] if e[0] == '_m' and len(e) > 5), 0) or 0
            if pv < PVMIN and t not in MUST: continue
            me = bare(t); c = {}
            def add(mv, k, x):
                n = lab(x)
                if mv in NOMOVE or len(n) < 2 or n in t or me in n and len(n) <= len(me) + 1 or SENS.search(str(n)) or re.fullmatch(r'[\d,.]+', n): return
                c.setdefault(n, (mv, k))
            for e in r.get('ext') or []:
                if e[0] in M and isinstance(e[2], list):
                    for x in e[2]: add(M[e[0]][0], M[e[0]][1], x)
            for m in r['f'][7]:
                if len(m) > 7 and isinstance(m[7], list):
                    for x in m[7]: add(m[1], 'S', x)
            g = (r.get('gen') or {}).get('loc')
            if g: add('地元召喚', 'L', g[0])
            if c: T[t] = [(n, *v) for n, v in c.items()]
    return T, TI
def edge(s, i, n):   # 「ミステリ」が「ミステリー」の一部、などは別の言葉とみなす
    a, b = s[i - 1:i], s[i + len(n):i + len(n) + 1]
    return not (KANA.match(n[0]) and a and KANA.match(a) or KANA.match(n[-1]) and b and KANA.match(b) or n[0].isascii() and n[0].isalnum() and a.isascii() and a.isalnum() or n[-1].isascii() and n[-1].isalnum() and b.isascii() and b.isalnum())
def clip(s, i, n):   # 言葉を残して、読点の切れ目で縮める
    if len(s) <= MAX: return s
    a, b = 0, len(s); cut = [m.end() for m in re.finditer('、', s)]
    if b > MAX:
        e = [c for c in cut if i + len(n) <= c - 1 and c - a <= MAX]
        if e: b = e[-1] - 1
        else:
            st = [c for c in cut if c <= i]; a = st[-1] if st else max(0, i - 24)
            if b - a > MAX:
                e = [c for c in cut if i + len(n) <= c - 1 and c - a <= MAX]; b = e[-1] - 1 if e else min(b, max(a + MAX, i + len(n) + 8))
                if b - a > MAX + 12: a = max(a, i - 24); b = min(b, max(a + MAX, i + len(n)))
    return ('…' if a else '') + s[a:b] + ('…' if b < len(s) else '')
def quote(text, L):   # 言葉ごとに、いちばんよい1文を選ぶ（はじめのほうにあり、技の中身に近い文）
    out = {}; S = SENT.split(text[:60000])
    for k, s in enumerate(S):
        s = s.strip()
        if len(s) < 12 or s[-1:] != '。' or len(s) > 400: continue
        hit = [x for x in L if x[0] in s]
        if not hit or BAD.search(s) or len(re.findall(r'\s', s)) >= 4 or s.count('「') != s.count('」'): continue
        for n, mv, kd in hit:
            i = s.find(n)
            while i >= 0 and not edge(s, i, n): i = s.find(n, i + 1)
            if i < 0: continue
            sc = (2 if re.search(HINT.get(kd, '$^'), s[max(0, i - 25):i + len(n) + 25]) else 0) - min(3, k / 15) - (1 if len(s) > MAX else 0)
            if n not in out or sc > out[n][0]: out[n] = (sc, clip(s, i, n))
    return {n: v[1] for n, v in out.items()}
# 目を引く文から言葉を選ぶ
WOW = [(3, '世界最|世界一|世界初|世界で初めて|世界で最も|史上初|史上最|ギネス'), (2, '最古|最大|最小|最長|最速|最強|最も|唯一|日本初|日本最|初めて|発祥|国宝|世界遺産'), (1, '由来|語源|紀元前|発明|伝説|神話|皇帝|国王|女王|将軍|宇宙|起源|献上|考案'), (.5, r'\d{2,}')]
WOW = [(w, re.compile(p)) for w, p in WOW]; CONJ = re.compile('^(また|この|これ|それ|しかし|なお|その|同|ただ|一方|そして|さらに|特に|例えば|ほか|以下|上記|前述|前者|後者|）|\\W)')
KJ = re.compile('[一-鿿々]'); HIRA = re.compile('^[ぁ-ゖー]+$'); PLAIN = re.compile(r'^[\d,.年月日時分秒世紀前後半頃代約\s]+$|^(ヨーロッパ|アメリカ|アジア|アフリカ|日本語|英語|フランス|ドイツ|イタリア|イギリス)')
def terms(s, t):   # 文の中の、記事の名前になっている言葉（長いものから）
    o = []; i = 0
    while i < len(s) - 2:
        for n in range(min(20, len(s) - i), 2, -1):
            w = s[i:i + n]
            if w in TI and w not in t and not HIRA.match(w) and not PLAIN.match(w) and edge(s, i, w) and not (KJ.match(w[0]) and i and KJ.match(s[i - 1])) and not (KJ.match(w[-1]) and i + n < len(s) and KJ.match(s[i + n])) and not SENS.search(w):
                o.append((i, w)); i += n - 1; break
        i += 1
    return o
def wow(text, t):
    out = []
    for k, s in enumerate(SENT.split(text[:40000])):
        s = s.strip()
        if not 16 <= len(s) <= 160 or s[-1] != '。' or BAD.search(s) or len(re.findall(r'\s', s)) >= 3 or s.count('「') != s.count('」') or '（英語版' in s: continue
        v = sum(w for w, p in WOW if p.search(s))
        if v < 1: continue
        v += (.8 if bare(t) in s else 0) - (.8 if CONJ.match(s) else 0) - (1 if len(s) > MAX else 0) - min(1.5, k / 60) - (.7 if re.search('ない。$|あるが、', s) else 0)
        ws = terms(s, t)
        if ws: out.append((round(v, 2), [(w, clip(s, i, w)) for i, w in ws]))
    return sorted(out, key=lambda x: -x[0])[:6]
def lines(f):
    for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, 'rb')), encoding='utf8'):
        yield json.loads(l)
A = T = MUST = TI = None
def find(f):   # 1回目：自分の本文から文を探す
    Q, W, n = {}, {}, 0
    for o in lines(f):
        t = o['t']; n += 1
        if t in T:
            q = quote(o['text'], T[t])
            if q: Q[t] = q
        if t in MUST:
            q = wow(o['text'], t)
            if q: W[t] = q
    return n, Q, W
def count(f):   # 2回目：その言葉が出てくる記事を数える
    C = collections.Counter()
    for o in lines(f): C.update({v for _, v in A.iter(o['text'])})
    return C
def texts(X):
    S = sorted(glob.glob(os.path.join(X, 'text-*.jsonl.zst')))
    if len(S) != 15: sys.exit('本文の区画が足りません：%d' % len(S))
    return S
def tally(K, S):   # 言葉 → 出てくる記事の数
    global A
    A = ahocorasick.Automaton(); C = collections.Counter()
    for k, w in enumerate(K): A.add_word(w, k)
    A.make_automaton()
    with mp.get_context('fork').Pool(NP) as p:
        for c in p.imap_unordered(count, S): C.update(c)
    return {K[k]: v for k, v in C.items()}
if __name__ == '__main__' and sys.argv[1] == 'count':
    K = sorted({r[6] for r in rows('hissatsu.txt') if len(r) > 6 and r[6]}); c = tally(K, texts(sys.argv[2])) if K else {}
    with gzip.open(sys.argv[3], 'wt', encoding='utf8') as f: json.dump(c, f, ensure_ascii=False)
    print('数えた言葉', len(c), '/', len(K))
elif __name__ == '__main__':
    D, X, OUT = sys.argv[1:4]
    MUST = {t for r in rows('shelf.txt') for t in r[2].split('|')} | {t for r in rows('fine.txt') for t in r[1].split('|')} | {t for r in rows('fields.txt') for t in r[3].split('|')} | {r[0] for r in rows('daily.txt')}
    M = moves(); F = sorted(glob.glob(os.path.join(D, 'a', '*.json.gz'))); T = {}; TI = set()
    S = texts(X)
    with mp.Pool(NP) as p:
        for c, ti in p.map(cands, [(F[k::NP * 4], M, MUST) for k in range(NP * 4)]): T.update(c); TI |= ti
    print('対象の記事', len(T), flush=True); N, Q, W = 0, {}, {}; ctx = mp.get_context('fork')
    with ctx.Pool(NP) as p:
        for n, q, w in p.imap_unordered(find, S): N += n; Q.update(q); W.update(w)
    K = sorted({n for q in Q.values() for n in q} | {w for v in W.values() for _, L in v for w, _ in L}); print('1文のある記事', len(Q), '言葉', len(K), flush=True); cnt = tally(K, S); O = {}
    for t, q in Q.items():
        mv = {x[0]: x[1] for x in T[t]}; n = min(q, key=lambda n: (cnt.get(n, 1), n)); O[t] = [mv[n], cnt.get(n, 1), n, q[n]]
    for t, v in W.items():
        if t in O and O[t][1] <= 300: continue
        b = None
        for sc, L in v:   # 目を引く文ほど、めずらしい言葉ほどよい
            w, s = min(L, key=lambda x: cnt.get(x[0], 1)); c = cnt.get(w, 1); z = sc - .5 * abs(math.log10(c) - 1.3)
            if c <= 3000 and (b is None or z > b[0]): b = (z, ['', c, w, s])
        if b and (t not in O or b[1][1] < O[t][1]): O[t] = b[1]
    with gzip.open(OUT, 'wt', encoding='utf8', compresslevel=6) as f: json.dump({'n': N, 'q': O}, f, ensure_ascii=False, separators=(',', ':'))
    print('本文', N, '1文が見つかった記事', len(O), '撮れるモノなど', len(MUST & O.keys()), '/', len(MUST))
