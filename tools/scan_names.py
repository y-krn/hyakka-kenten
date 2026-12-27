# 「スキャン」の辞書を作る：物に書いてある言葉 → 記事（data/sn/）
#   使い方: zstd -dc red-*.tsv.zst | python3 tools/scan_names.py <配布データの置き場所>
#     標準入力：転送ページの一覧（正本 Releases の red-*.tsv.zst。「別名\t記事名」）。「しょうゆ」「箱ティッシュ」のような別名から記事を引くため
#   出すもの
#     data/sn/f.bin        言葉が辞書にあるか（と、よく読まれている度合い）だけを端末の中で調べる表（XORフィルタ。まちがえるのは約8千回に1回）
#     data/sn/<0〜1023>.json.gz  言葉 → 記事名（記事名と同じときは 0）。読み取った言葉を確かめるときに1つだけ読む
#   入れるもの：年間1,000回以上読まれている記事の名前と別名。人物・保留・対戦から外した記事・ランダムに出さない記事は入れない
#   言葉のそろえ方（fold）は lib/ocr/worker.mjs と同じにする。片方を直したら、もう片方も直す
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
J = lambda f: json.load(open(os.path.join(D, f), encoding='utf-8'))
nor, ex = set(J('norand.json')), set(J('exclude.json')); nb = J('meta.json')['nb']
pv = {}
for k in range(nb):
    for t, r in json.loads(gzip.open(os.path.join(D, 'a', f'{k}.json.gz')).read()).items():
        if r.get('p') or r.get('hold') or r['f'][5] == '配慮' or t in nor or t in ex: continue
        m = next((e for e in (r.get('ext') or []) if e[0] == '_m'), None); v = (m[5] if m and len(m) > 5 and m[5] else 0) or 0
        if v >= MINPV: pv[t] = v
K = {}
def put(name, t, rank):
    k = fold(name)
    if not k or k.isdigit(): return
    o = K.get(k)
    if o is None or (rank, -pv[t]) < (o[1], -pv[o[0]]): K[k] = (t, rank)
for t in pv: put(t, t, 0)
red = [l.rstrip('\n').split('\t')[:2] for l in sys.stdin.buffer.read().decode('utf-8').splitlines() if '\t' in l]
red = [(a, b) for a, b in red if b in pv]
for a, b in red: put(a, b, 1)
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
for k in keys: t = K[k][0]; sh[h12(k, seed)[0] % NS][k] = 0 if t == k else t
tot = 0
for i, o in enumerate(sh):
    b = gzip.compress(json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode(), 9, mtime=0); tot += len(b); open(os.path.join(OUT, f'{i}.json.gz'), 'wb').write(b)
print(f'スキャンの辞書：{n}語（種 {seed}）、表 {os.path.getsize(os.path.join(OUT, "f.bin")) // 1024}KB、言葉→記事 {tot // 1048576}MB・1つ平均 {tot // NS // 1024}KB')
