/* 言葉のそろえ方と、名前 → 記事名の引き方。スキャンの読み取り（worker.mjs）と、サーバー（worker/src/index.js。画像AIの答えた名前や、端末が読んだ言葉から記事を引く）の両方で使う
   ・辞書は data/sn/（tools/scan_names.py が作る）。そろえ方（fold）は scan_names.py と同じにする。片方を直したら、もう片方も直す */
const FROM = 'ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ口二力夕卜八工三へべぺり一―—‐−-–〜~' + '步值內戶黃綠產强眞曾吳每說硏德靑淸敎變單發氣處國學會來萬圓寶龍髙﨑濱邊邉澤櫻齋齊嶋藏冨惠榮廣鐵驛縣區圖讀賣醫藥體聲豐壽麥麵鹽醬燒雞鷄黑點檢險顯應廳關觀歡權齒號歲當黨傳轉團彈戰獸禪稻穗穩隱遙搖謠祿錄緣歷曆增屬觸獨濕濟劑齡舊壞懷繪擴殼覺樂寬卷圈僞戲據擧虛峽狹曉薰徑莖溪經繼輕缺儉劍獻效恆鑛碎雜慘絲實寫釋收從澁縱肅敍奬將稱證乘剩疊淨讓釀囑寢愼盡粹醉隨髓數靜攝專淺潛纖踐錢搜插爭莊裝騷臟墮對帶滯擇擔膽癡晝蟲鑄聽遞燈盜屆貳惱腦霸廢拜拂佛竝餠寳彌默譯與豫餘樣賴亂覽兩獵壘勵禮靈爐勞灣',   // うしろは旧字体→新字体
  TO = 'あいうえおつやゆよわアイウエオツヤユヨワカケロニカタトハエミヘベペリーーーーーーーーー' + '歩値内戸黄緑産強真曽呉毎説研徳青清教変単発気処国学会来万円宝竜高崎浜辺辺沢桜斎斉島蔵富恵栄広鉄駅県区図読売医薬体声豊寿麦麺塩醤焼鶏鶏黒点検険顕応庁関観歓権歯号歳当党伝転団弾戦獣禅稲穂穏隠遥揺謡禄録縁歴暦増属触独湿済剤齢旧壊懐絵拡殻覚楽寛巻圏偽戯拠挙虚峡狭暁薫径茎渓経継軽欠倹剣献効恒鉱砕雑惨糸実写釈収従渋縦粛叙奨将称証乗剰畳浄譲醸嘱寝慎尽粋酔随髄数静摂専浅潜繊践銭捜挿争荘装騒臓堕対帯滞択担胆痴昼虫鋳聴逓灯盗届弐悩脳覇廃拝払仏並餅宝弥黙訳与予余様頼乱覧両猟塁励礼霊炉労湾';
const FM = new Map([...FROM].map((c, i) => [c, TO[i]])), PUN = /[\s・･=!?'’‘"“”.,、。☆★♪♡♥*:;/|_()\[\]「」『』【】〈〉《》<>…‥]/;
export const foldc = c => PUN.test(c) ? '' : FM.get(c) || c;   // 1文字ずつ（NFKC と小文字化のあと）
// 言葉が入っている小箱の番号
export function boxNo(k, seed) { let a = (0x811c9dc5 ^ seed) >>> 0; for (let i = 0; i < k.length; i++) a = Math.imul(a ^ k.charCodeAt(i), 0x01000193) >>> 0; return a % 1024; }
const kata = x => x.replace(/[ぁ-ゖ]/g, c => String.fromCharCode(c.charCodeAt(0) + 96)), hira = x => x.replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 96));
const fold = x => [...x.normalize('NFKC').toLowerCase()].map(foldc).join('');
// 身近なモノの表：名前 → 記事名。先に names（手で決めた組）、次に記事名そのもの・括弧の前・そのかな違い。先に入れたものを優先する
export function monoMap(names, titles) {
  const m = new Map(), put = (w, t) => { const k = w.normalize('NFKC').toLowerCase(); if (!m.has(k)) m.set(k, t); }, base = t => t.replace(/ \(.*$/, '');
  for (const [w, t] of names) put(w, t);
  for (const t of titles) put(t, t);
  for (const t of titles) put(base(t), t);
  for (const t of titles) { put(hira(base(t)), t); put(kata(base(t)), t); }
  return m;
}
// モノの名前 → 記事名（なければ null）。身近なモノの表にあればそれを、なければ辞書を引く。box(番号) は小箱の中身を返す。「ヤカン」でも「やかん」でも引けるように、かなは3通り試す
export async function thing(w, seed, box, mono) {
  const h = mono && mono.get(w.normalize('NFKC').toLowerCase().trim()); if (h) return h;
  for (const x of new Set([w, hira(w), kata(w)])) {
    const k = fold(x); if (!k) continue;
    const o = await box(boxNo(k, seed)), t = Object.prototype.hasOwnProperty.call(o, k) && !Array.isArray(o[k]) ? o[k] || k : null;   // 人物（[記事名]）は、モノの名前からは引かない
    if (t !== null && !/[。!！?？☆★♪]/.test(t)) return t;   // 「ティッシュ。」のような作品名は、モノではないので飛ばす
  }
  return null;
}
