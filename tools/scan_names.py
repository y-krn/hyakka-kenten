# 「スキャン」の辞書を作る：物に書いてある言葉・画像AIが答えたモノの名前 → 記事（data/sn/）
#   使い方: zstd -dc red-*.tsv.zst | python3 tools/scan_names.py <配布データの置き場所>
#     標準入力：転送ページの一覧（正本 Releases の red-*.tsv.zst。「別名\t記事名」）。「しょうゆ」「箱ティッシュ」のような別名から記事を引くため
#   出すもの
#     data/sn/f.bin        言葉が辞書にあるか（と、よく読まれている度合い）だけを端末の中で調べる表（XORフィルタ。まちがえるのは約8千回に1回）
#     data/sn/m.json       小箱の番号を決める種（サーバーは f.bin を使わず、これで辞書だけを引く）
#     data/sn/<0〜1023>.json.gz  言葉 → 記事名（記事名と同じときは 0。人物だけは [記事名]）。読み取った言葉を確かめるときに1つだけ読む
#   入れるもの：年間1,000回以上読まれている記事の名前と別名。保留・対戦から外した記事・ランダムに出さない記事は入れない
#     人物：1900年より前に生まれ、年間1万回以上読まれている人だけ（名札などから、同名の別人に結びつかないように）。別名は4文字以上。画像AIの答えからは引かない（[ ] で見分ける）
#     「配慮」の印がある記事のうち、1869年までの合戦・乱・戦争（応仁の乱など）は入れる（OLD・WAR）
#     存命の人物、災害・痛ましい事件・病気・差別、いま信仰されている神仏・宗教団体、政党は入れない（SKIP・TRAGIC・NOT_P）
#   言葉のそろえ方（fold）は lib/ocr/names.mjs と同じにする。片方を直したら、もう片方も直す
import sys, os, re, json, gzip, math, struct, unicodedata
D = sys.argv[1]; OUT = os.path.join(D, 'sn'); os.makedirs(OUT, exist_ok=True)
MINPV, NS = 1000, 1024
# 見た目がそっくりな文字・小さい「ゃゅょっ」・旧字体をそろえる（カメラで読むと入れ替わりやすい）
SM = str.maketrans('ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ口二力夕卜八工三へべぺり一―—‐−-–〜~' + '步值內戶黃綠產强眞曾吳每說硏德靑淸敎變單發氣處國學會來萬圓寶龍髙﨑濱邊邉澤櫻齋齊嶋藏冨惠榮廣鐵驛縣區圖讀賣醫藥體聲豐壽麥麵鹽醬燒雞鷄黑點檢險顯應廳關觀歡權齒號歲當黨傳轉團彈戰獸禪稻穗穩隱遙搖謠祿錄緣歷曆增屬觸獨濕濟劑齡舊壞懷繪擴殼覺樂寬卷圈僞戲據擧虛峽狹曉薰徑莖溪經繼輕缺儉劍獻效恆鑛碎雜慘絲實寫釋收從澁縱肅敍奬將稱證乘剩疊淨讓釀囑寢愼盡粹醉隨髓數靜攝專淺潛纖踐錢搜插爭莊裝騷臟墮對帶滯擇擔膽癡晝蟲鑄聽遞燈盜屆貳惱腦霸廢拜拂佛竝餠寳彌默譯與豫餘樣賴亂覽兩獵壘勵禮靈爐勞灣',   # うしろは旧字体→新字体
                   'あいうえおつやゆよわアイウエオツヤユヨワカケロニカタトハエミヘベペリーーーーーーーーー' + '歩値内戸黄緑産強真曽呉毎説研徳青清教変単発気処国学会来万円宝竜高崎浜辺辺沢桜斎斉島蔵富恵栄広鉄駅県区図読売医薬体声豊寿麦麺塩醤焼鶏鶏黒点検険顕応庁関観歓権歯号歳当党伝転団弾戦獣禅稲穂穏隠遥揺謡禄録縁歴暦増属触独湿済剤齢旧壊懐絵拡殻覚楽寛巻圏偽戯拠挙虚峡狭暁薫径茎渓経継軽欠倹剣献効恒鉱砕雑惨糸実写釈収従渋縦粛叙奨将称証乗剰畳浄譲醸嘱寝慎尽粋酔随髄数静摂専浅潜繊践銭捜挿争荘装騒臓堕対帯滞択担胆痴昼虫鋳聴逓灯盗届弐悩脳覇廃拝払仏並餅宝弥黙訳与予余様頼乱覧両猟塁励礼霊炉労湾')
PUN = re.compile(r"[\s・･=!?'’‘\"“”.,、。☆★♪♡♥*:;/|_()\[\]「」『』【】〈〉《》<>…‥]+")
def fold(t): return PUN.sub('', unicodedata.normalize('NFKC', t).lower()).translate(SM)
def h12(k, seed):
    a, b = (0x811c9dc5 ^ seed) & 0xffffffff, (0x9747b28c ^ seed) & 0xffffffff
    u = k.encode('utf-16-le')
    for i in range(0, len(u), 2):
        c = u[i] | u[i + 1] << 8
        a = (a ^ c) * 0x01000193 & 0xffffffff
        b = (b + c) * 0x5bd1e995 & 0xffffffff; b ^= b >> 15
    return a, b
def slots(a, b, S):
    x = (b ^ a >> 9) * 0x85ebca6b & 0xffffffff; m = ((a ^ b >> 7) * 0x9e3779b1 & 0xffffffff) ^ b
    return a % S, S + b % S, 2 * S + x % S, m >> 11 & 0x1fff
# 記事の分類（gen.c）で外すもの。作品（漫画・映画など）と寺社の建物は外さない
SKIP = re.compile('暴力団|差別|自殺|強制収容|拷問|症候群|難病|疾患|病気|疾病|感染症|障害|腫瘍|癌|新宗教|宗教|^カルト|アダルト|ポルノ|性風俗|性行為|性的|火災|山火事|災害|事故|事件|殺人|殺害|虐殺|虐待|テロ|公害|地震|津波|台風|噴火|飢饉|^神$|天神|国津神|神名|^男神|^女神|水神|方位神|菩薩|明王|如来|仏の|仏教の|仏教$|仏教用語|神道の|ヒンドゥー教の|道教の|教の教派|宗派|教義|イスラム|イスラーム|政党|政治団体')
WORK = re.compile('漫画|アニメ|映画|ドラマ|番組|小説|文学|楽曲|アルバム|シングル|ゲーム|ライトノベル|著作|作品|音楽|バンド|シリーズ|企業|学校|博物館|トレーニング')
TRAGIC = re.compile(r'(火災|事件|事故|虐殺|震災|地震|津波|空襲|墜落|沈没|自殺|死刑|処刑|誘拐|拷問|台風|暴動|爆撃|爆破|症候群|癌|虐待|テロ|テロ事件|心中)(\s*\(.*\))?$|における死刑|強制収容所')
KAMI = re.compile('^(日本の神|三貴神|天津神|国津神|日本神話の神|ヒンドゥー教の神|仏教の神.*|.*の新宗教)$')
NOT_P, NOT_C = re.compile('天皇$|皇后$|皇太后$|親王$|内親王$'), re.compile('教祖|新宗教|預言者|使徒|戦犯|殺人犯|テロリスト|暴力団|独裁者')
NOT_T = set('イエス・キリスト|釈迦|ムハンマド・イブン＝アブドゥッラーフ|ファーティマ・ハトゥン|聖母マリア|モーセ|アブラハム|空海|最澄|親鸞|日蓮|法然|道元|栄西|一遍|蓮如|孔子|ヨシフ・スターリン|毛沢東|ウラジーミル・レーニン|ベニート・ムッソリーニ|ハインリヒ・ヒムラー|東條英機|フランシスコ・フランコ|昭和天皇|ナチス・ドイツ|国民社会主義ドイツ労働者党|ハーケンクロイツ|親衛隊 (ナチス)|ゲシュタポ|靖国神社|クー・クラックス・クラン'.split('|'))
def person(r, v):   # 言葉から呼び出せる人物か
    f, g = r['f'], r.get('gen') or {}
    return bool(r.get('p') and v >= 10000 and f[8] and f[8] < 1900 and not NOT_P.search(f[1]) and f[1] not in NOT_T and not NOT_C.search(' '.join([g.get('c', ''), g.get('job', '')] + (g.get('cc') or []))))
def skip(r):        # 言葉からもモノからも呼び出さない記事か
    g = r.get('gen') or {}; c = g.get('c', '')
    return r['f'][1] in NOT_T or not WORK.search(c) and bool(SKIP.search(c) or TRAGIC.search(r['f'][1]) or any(KAMI.match(x) for x in g.get('cc') or []))
# 「配慮」の印がある記事は、1869年までの合戦・乱・戦争だけを入れる（応仁の乱・関ヶ原の戦いなど）
OLD, WAR = re.compile(r'^歴史上の出来事（(紀元前)?(\d+)年）'), re.compile('の戦い|合戦|の乱|の変$|の役$|の陣$|戦争|征伐$|平定$|攻め$|大返し$|^元寇$|十字軍|革命$|の擾乱$')
def old(f): m = OLD.match(f[6] or ''); return bool(m and (m[1] or int(m[2]) <= 1869) and WAR.search(f[1]) and not re.search('虐殺|奴隷', f[1]))
J = lambda f: json.load(open(os.path.join(D, f), encoding='utf-8'))
nor, ex = set(J('norand.json')), set(J('exclude.json')); nb = J('meta.json')['nb']
def read(k):
    o = []
    for t, r in json.loads(gzip.open(os.path.join(D, 'a', f'{k}.json.gz')).read()).items():
        if r.get('hold') or r['f'][5] == '配慮' and not old(r['f']) or t in nor or t in ex: continue
        m = next((e for e in (r.get('ext') or []) if e[0] == '_m'), None); v = (m[5] if m and len(m) > 5 and m[5] else 0) or 0
        if v < MINPV or (not person(r, v) if r.get('p') else skip(r)): continue
        o.append((t, v, bool(r.get('p'))))
    return o
from multiprocessing import get_context
pv, PP = {}, set()
with get_context('fork').Pool() as p:
    for t, v, h in (x for L in p.imap(read, range(nb), 32) for x in L):
        pv[t] = v
        if h: PP.add(t)
K = {}
def put(name, t, rank):
    k = fold(name)
    if not k or k.isdigit(): return
    o = K.get(k)
    if o is None or (rank, -pv[t]) < (o[1], -pv[o[0]]): K[k] = (t, rank)
for t in pv: put(t, t, 3 if t in PP else 0)   # 人物は、ほかに同じ名前の記事がないときだけ
red = [l.rstrip('\n').split('\t')[:2] for l in sys.stdin.buffer.read().decode('utf-8').splitlines() if '\t' in l]
red = [(a, b) for a, b in red if b in pv]
for a, b in red:
    if b not in PP: put(a, b, 1)
    elif len(fold(a)) >= 4: put(a, b, 4)
# 「メリット (シャンプー)」のような名前は、括弧の前でも引けるように（その名前の記事がないときだけ）。括弧の中が物や事がらの種類のものだけ（人・作品・土地などは、物に書いてある言葉と食い違う）
GOOD = re.compile('食品|飲料|菓子|料理|調味料|香辛料|野菜|果物|たばこ|酒|ビール|ウイスキー|カクテル|洗剤|シャンプー|化粧|石鹸|薬|家電|電化製品|楽器|道具|工具|文具|文房具|玩具|家具|食器|容器|衣類|衣服|服飾|履物|布|織物|繊維|材料|素材|金属|鉱物|宝石|植物|動物|魚|鳥|昆虫|生物|細菌|単位|化学|物理|数学|医学|解剖|統計|経済|法律|会計|電気|電子|機械|工学|建築|土木|印刷|放送|通信|写真|音楽|美術|スポーツ|野球|将棋|囲碁|麻雀|アプリケーション|ソフトウェア|コンピュータ|プログラミング|天体|衛星|探査機|ロケット|自動車|オートバイ|スーパーマーケット|チェーンストア|コンビニ|飲食店|百貨店|出版社|電機メーカー|商品|製品|日本$')
par = {}
for name, t in [(t, t) for t in pv] + red:
    m = re.match(r'^(.+?) \((.+)\)$', name)
    if m and pv[t] >= 3000 and GOOD.search(m[2]) and '選手' not in m[2] and 'キャラ' not in m[2]:
        k = fold(m[1])
        if k and k not in K and (k not in par or pv[t] > pv[par[k]]): par[k] = t
for k, t in par.items(): K[k] = (t, 2)
# XORフィルタ：3つの場所の値を掛け合わせると（XOR）、下13ビットが言葉の印、上3ビットがよく読まれている度合い（0〜7）になる
keys = list(K); n = len(keys); S = int(n * 1.23 / 3) + 32
for seed in range(1, 50):
    H = [slots(*h12(k, seed), S) for k in keys]; cnt = [0] * (3 * S); xr = [0] * (3 * S)
    for i, (a, b, c, _) in enumerate(H):
        for s in (a, b, c): cnt[s] += 1; xr[s] ^= i
    st = [s for s in range(3 * S) if cnt[s] == 1]; order = []
    while st:
        s = st.pop()
        if cnt[s] != 1: continue
        i = xr[s]; order.append((i, s))
        for q in H[i][:3]:
            cnt[q] -= 1; xr[q] ^= i
            if cnt[q] == 1: st.append(q)
    if len(order) == n: break
else: raise SystemExit('フィルタを作れませんでした')
A = [0] * (3 * S)
for i, s in reversed(order):
    a, b, c, fp = H[i]; tier = max(0, min(7, int((math.log10(pv[K[keys[i]][0]]) - 3) * 3)))
    A[s] = 0; A[s] = (tier << 13 | fp) ^ A[a] ^ A[b] ^ A[c]
open(os.path.join(OUT, 'f.bin'), 'wb').write(struct.pack('<4I', 0x314b4853, n, S, seed) + struct.pack(f'<{3 * S}H', *A))
json.dump({'seed': seed}, open(os.path.join(OUT, 'm.json'), 'w'))   # モノを見分けるスキャンは、文字の読み取りの部品なしで辞書だけを引く
sh = [{} for _ in range(NS)]
for k in keys: t = K[k][0]; sh[h12(k, seed)[0] % NS][k] = [t] if t in PP else 0 if t == k else t
tot = 0
for i, o in enumerate(sh):
    b = gzip.compress(json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode(), 9, mtime=0); tot += len(b); open(os.path.join(OUT, f'{i}.json.gz'), 'wb').write(b)
print(f'スキャンの辞書：{n}語・人物 {len(PP)}人（種 {seed}）、表 {os.path.getsize(os.path.join(OUT, "f.bin")) // 1024}KB、言葉→記事 {tot // 1048576}MB・1つ平均 {tot // NS // 1024}KB')
