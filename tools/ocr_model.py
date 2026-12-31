# 「スキャン」の文字の読み取りモデルを作る（lib/ocr/ の det.onnx.gz・rec.onnx.gz・chars.txt）
#   使い方: python3 tools/ocr_model.py <rapidocr の wheel> <出す場所>
#     wheel は pip download rapidocr==3.10.1 --no-deps で取る（中に PP-OCRv6 small の ONNX が入っている。PaddleOCR、Apache-2.0）
#   すること（読み取りの計算は変えず、配る大きさだけを小さくする。31MB → 約5MB）
#     ・読める文字を 18,708字から、Wikipediaの記事名と別名に出てくる 約6,000字（tools/ocr_chars.txt）に絞る。中国語の字に読み違えることも減る
#     ・大きい重みを8ビットで持ち、使うときに元の形に戻す
#   2026-12-24 に模擬ラベル各200枚で比べて、正しさは元のモデルと同じだった（文字の高さ28〜64画素で100%、16〜28画素で92%）
#   必要なもの：pip install onnx numpy
import sys, os, zipfile, hashlib, gzip, collections
import numpy as np, onnx
from onnx import numpy_helper as nh, helper as oh, version_converter as vc
WHL, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
SHA = {'PP-OCRv6_det_small.onnx': '090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f',
       'PP-OCRv6_rec_small.onnx': '6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884'}
def load(name):
    b = zipfile.ZipFile(WHL).read('rapidocr/models/' + name)
    if hashlib.sha256(b).hexdigest() != SHA[name]: raise SystemExit(name + ' の中身が、確かめたものと違います')
    return vc.convert_version(onnx.load_from_string(b), 13), onnx.load_from_string(b)
def tidy(m):   # 何もしない段（Identity）と、途中の形の覚え書きを除く
    g = m.graph; mp = {}; outs = {o.name for o in g.output}; keep = []
    for n in g.node:
        for i, x in enumerate(n.input):
            while x in mp: x = mp[x]
            n.input[i] = x
        if n.op_type == 'Identity' and n.output[0] not in outs: mp[n.output[0]] = n.input[0]
        else: keep.append(n)
    del g.node[:]; g.node.extend(keep); del g.value_info[:]
def q8(m):
    g = m.graph; use = collections.defaultdict(list)
    for n in g.node:
        for i, x in enumerate(n.input): use[x].append(n)
    new, dq = [], []
    for t in list(g.initializer):
        a = nh.to_array(t)
        if a.dtype != np.float32 or a.size < 1024 or a.ndim < 2: new.append(t); continue
        n = use[t.name][0]; ax = 1 if (n.op_type == 'MatMul' and a.ndim == 2) or n.op_type == 'ConvTranspose' else 0
        r = np.abs(a).max(axis=tuple(k for k in range(a.ndim) if k != ax)); s = np.where(r > 0, r / 127, 1).astype(np.float32)
        sh = [1] * a.ndim; sh[ax] = -1; b = np.clip(np.round(a / s.reshape(sh)), -127, 127).astype(np.int8)
        new += [nh.from_array(b, t.name + '_q'), nh.from_array(s, t.name + '_s'), nh.from_array(np.zeros(len(s), np.int8), t.name + '_z')]
        dq.append(oh.make_node('DequantizeLinear', [t.name + '_q', t.name + '_s', t.name + '_z'], [t.name], axis=ax))
    del g.initializer[:]; g.initializer.extend(new); old = list(g.node); del g.node[:]; g.node.extend(dq + old)
def save(m, name):
    onnx.checker.check_model(m); b = gzip.compress(m.SerializeToString(), 9, mtime=0); open(os.path.join(OUT, name), 'wb').write(b); print(name, len(b) // 1024, 'KB')
det, _ = load('PP-OCRv6_det_small.onnx'); tidy(det); q8(det); save(det, 'det.onnx.gz')
rec, src = load('PP-OCRv6_rec_small.onnx'); ch = next(x.value for x in src.metadata_props if x.key == 'character').split('\n')
want = set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ocr_chars.txt'), encoding='utf-8').read())
idx = [0] + [i + 1 for i, c in enumerate(ch) if c in want] + [len(ch) + 1]   # 0 は「文字なし」、最後は空白
for t in rec.graph.initializer:
    a = nh.to_array(t)
    if a.shape and a.shape[-1] == len(ch) + 2: t.CopyFrom(nh.from_array(a[..., idx].copy(), t.name))
o = rec.graph.output[0].type.tensor_type.shape.dim[2]; o.ClearField('dim_param'); o.dim_value = len(idx)
del rec.metadata_props[:]; tidy(rec); q8(rec); save(rec, 'rec.onnx.gz')
open(os.path.join(OUT, 'chars.txt'), 'w', encoding='utf-8').write(''.join(ch[i - 1] for i in idx[1:-1])); print('読める文字', len(idx) - 2)
