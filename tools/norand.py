# ランダム（初期表示・ランダムボタン・おまかせ）に出さない記事を選ぶ。今日の一戦・百科ダンジョンの扉の候補からも外れる。
#   対戦から外すわけではなく、自分で名前を入れれば選べる。
#   ・性的な内容の記事
#   ・転送ページ（Wikidata が記事ではなく転送ページにつながっているもの。RED を渡したとき）
# あわせて、長くなった記事から切り出された一部（「浜崎あゆみのディスコグラフィ」「らき☆すたの登場人物」など）と一覧の記事（「〜一覧」・年表）を
#   data/exclude.json に書き出し、対戦そのものから外す（収録していない扱い。名前を入れても選べない）。exclude.json に手で足した記事はそのまま残す
#   性的指向・LGBT・医学一般は対象にしない。言葉の一部だけが一致する誤検出（サセックス、ピエロ、官能基 など）は避ける。
#   python3 tools/norand.py data  → data/norand.json（記事名の一覧）
import json, gzip, glob, re, os, sys
D = sys.argv[1] if len(sys.argv) > 1 else 'data'
K = r'(?<![ァ-ヶー])'   # 直前がカタカナでない（「サセックス」「ピエロ」などを避ける）
# 「セックス」は、地名（サセックス・エセックス・ミドルセックス・ウェセックス）と、性の多様性・衣服の言葉（インターセックス・ユニセックス）だけを避ける。
#   （以前は直前・直後がカタカナなら全部避けていて、オーラルセックス・セックスレスなどがすり抜けていた）
SX = r'(?<!サ)(?<!エ)(?<!ミドル)(?<!ウェ)(?<!インター)(?<!ユニ)セックス'
# 分類（Wikidataの種類）・カテゴリ・職業やジャンルに、これが含まれていたら外す
META = re.compile(r'AV女優|AV男優|ポルノ|アダルトゲーム|アダルトアニメ|アダルトビデオ|アダルト映画|成人向け|成人映画|ピンク映画|官能小説|エロゲ|エロ漫画|エロアニメ|エロ本|'
                  r'性風俗|風俗店|風俗嬢|ソープランド|売春|買春|援助交際|BDSM|フェティシズム|性行為|性交|近親相姦|性具|ストリップティーズ|ストリップ劇場|ストリッパー|'
                  r'ヌード写真|セクシー女優|性行動|エロティシズム|フェラチオ|クンニリングス|オーラルセックス|人間の陰茎|' + SX + r'')   # 性行動〜人間の陰茎：2026-11-29 イラマチオがすり抜けてダンジョンの目的地になった
# 記事名に、これが含まれていたら外す
TITLE = re.compile(r'性交|体位|射精|自慰|オナニー|マスターベーション|フェラチオ|クンニ|獣姦|潮吹き|性具|バイブレータ|張形|アナル(?!ログ|ライ|ゴ)|オーガズム|'
                   r'陰茎|陰核|陰唇|陰部|陰毛|恥丘|膣|精液|乳首|性感|ペニスバンド|ラブホテル|ソープランド|売春|買春|援助交際|ポルノ|アダルト|AV女優|AV男優|18禁|'
                   r'成人映画|ピンク映画|性風俗|フェティシズム|BDSM|SMプレイ|エロゲ|エロ漫画|エロ本|官能小説|セクシー女優|性欲|乳房縛り|性器ピアス|ペニスフェンシング|手コキ|パイズリ|お掃除フェラ|イラマチオ|巨根|女性器|男性器|陰裂|勃起|^乳房$|淫夢|性的興奮|^性器$|生殖器|巨乳|性的倒錯|^裸$|縊死|マイル・ハイ・クラブ|' + SX + r'|' + K + r'エロ(?![ァ-ヶーイスン])')
IGNORE = re.compile(r'ロマンポルノ|ポルノグラフィティ|セックスシンボル')   # セックスシンボルは人気の人物・キャラクターに付く呼び名なので、手がかりにしない   # 映画史の一ジャンル・バンド名なので、手がかりにしない
# 女性器〜淫夢：2026-11-30 実際の閲覧数に変えると、よく調べられる体の部位の記事などが人気記事の一覧に入り、自由対戦のランダムに出た
ALLOW = {'ポルノグラフィティ', 'セックス・ピストルズ', 'Fate/stay night', 'ベッド'}   # 一般に広く知られていて、ランダムに出ても差し支えないもの（ベッドは、用途に「性行動」があって当たってしまう）
# 切り出された一部：「（親の記事名）の◯◯」で、親の記事も収録されているもの。事実がほとんどなく、記事の長さだけで親に勝ってしまうことがある
#   「〜の歴史」は、それ自体が題材として成り立つ記事が多いので外さない
SPLIT = re.compile(r'^(.+?)の(ディスコグラフィー?|作品|作品一覧|登場人物|登場人物一覧|キャラクター一覧|年表|受賞リスト|受賞記録|受賞歴|受賞とノミネート|出演作品|映像作品|サウンドトラック|楽曲一覧|エピソード一覧|各話リスト|シングル一覧|アルバム一覧|ライブアルバム|カバー曲)(?: \(.+\))?$')
# 一覧の記事：「〜一覧」で終わるもの（括弧の補足つきも）、Wikidataの分類が年表のもの。作品（映画・曲など）は除く
#   （2026-11-23：「攻殻機動隊 S.A.C.シリーズの登場人物」が王座を取った。親の記事がない一覧はすり抜けていたので、親の有無は問わないことにした）
#   「〜リスト」で終わる記事は人物・用語も多い（フランツ・リスト、連結リスト など）ので、型では外さず、exclude.json に手で足す
LIST = re.compile(r'一覧(?: \(.+\))?$')
DISCO = re.compile(r'.+[のー・ ](?:[^の・ ]{1,6}盤)?ディスコグラフィー?$')   # 「◯◯・ディスコグラフィー」「◯◯の国内盤ディスコグラフィー」など（言葉そのものの記事「ディスコグラフィ」は残す）
LISTC = {'年表', '架空の年表'}
WORKC = re.compile(r'映画|小説|漫画|楽曲|シングル|アルバム|著作|ゲーム|テレビ|ドラマ|書籍|戯曲|アニメ|番組|絵画|作品$|文学|曲$|写真|彫刻|ラジオ|ウェブシリーズ|フレスコ|トリプティック|定期刊行物')
files = sorted(glob.glob(os.path.join(D, 'a', '*.json.gz')))
ALLT = set()
for f in files: ALLT.update(json.loads(gzip.open(f).read()).keys())
out = []; split = []
for f in files:
    for t, r in json.loads(gzip.open(f).read()).items():
        if t in ALLOW: continue
        g = r.get('gen', {})
        if SPLIT.match(t) or DISCO.match(t) or ((LIST.search(t) or (g.get('c') or '') in LISTC) and not WORKC.search(g.get('c') or '')): split.append(t); continue
        meta = [g.get('c') or ''] + list(g.get('cc', [])) + [x for e in r.get('ext', []) if e[0] != '_m' and isinstance(e[2], list) for x in e[2] if isinstance(x, str)]
        sig = {m for m in meta if META.search(m) and not IGNORE.search(m)}
        # 人物は、手がかりが2つ以上あるときだけ（過去に一度だけ関わった俳優などを外さないため）
        if TITLE.search(t) or len(sig) >= (2 if r.get('p') else 1): out.append(t)
# 転送ページ：Wikidata の項目が、記事ではなく転送ページ（一覧の中の項目など）につながっているもの。例：アブリボン → ポケモンの一覧 (722-809)
#   題材としては成り立つものが多いので対戦からは外さず、ランダムに出さない（今日の一戦の片方は全記事からくじで選ぶので、ここで外す）。2026-12-04
#   RED に正本の転送の表（red-*.tsv.zst。1列目が転送ページの名前）の置き場所を渡したときだけ
RED = os.environ.get('RED'); nred = 0
if RED:
    import subprocess
    R = set()
    for f in sorted(glob.glob(os.path.join(RED, 'red-*.tsv.zst'))):
        for l in subprocess.run(['zstd', '-dc', f], capture_output=True, check=True).stdout.decode('utf-8').splitlines():
            R.add(l.split('\t', 1)[0])
    have = set(out)
    for t in sorted(ALLT & R):
        if t not in have and t not in ALLOW: out.append(t); nred += 1
    print('転送の表', len(R), '件。そのうち記事データにある転送ページをランダムに出さない', nred)
out.sort()
json.dump(out, open(os.path.join(D, 'norand.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('ランダムに出さない記事', len(out))
EX = os.path.join(D, 'exclude.json')
old = json.load(open(EX)) if os.path.exists(EX) else []
ex = sorted(set(old) | set(split))   # 手で足した記事も、以前の型で外した記事も残す（データを作り直して型に当たらなくなっても、勝手に戻さない）
json.dump(ex, open(EX, 'w'), ensure_ascii=False, separators=(',', ':'))
print('対戦から外す記事（exclude.json）', len(ex), '（うち切り出された一部', len(split), '）')
