/* ぴったりの記事がないモノの名前 → もっと大きな名前の記事（洗濯かご → 籠）。日本語の名前は、いちばんうしろの言葉がそのモノ自身を表す（折りたたみ椅子 → 椅子）
   ・引くのは、手で決めた「～皿」の表（TAILS）と、身近なモノの表（monoMap）だけ。辞書全体からは引かない（曲や会社に化けるため）
   ・いちばん長い言葉を選ぶ。かなだけの短い言葉は、別の言葉の切れはしのことが多いので、字の種類が変わる所でしか切らない（コンパス → バス にしない） */
const kind = c => /[ァ-ヶー]/.test(c) ? 'k' : /[ぁ-ゖ]/.test(c) ? 'h' : /[a-z0-9]/.test(c) ? 'a' : 'j';
const FAKE = /^(おもちゃ|玩具|模型|造花|ぬいぐるみ)の/;   // 「おもちゃの車」は、車ではなくおもちゃ
export function tail(w, mono, tails) {
  const s = w.normalize('NFKC').toLowerCase().replace(/\s+/g, ''), f = s.match(FAKE); if (f) return mono.get(f[1]) || f[1];
  for (let i = 1; i < s.length; i++) {
    const x = s.slice(i), t = tails.get(x) || (x.length > 1 ? mono.get(x) : null); if (!t) continue;
    if (!tails.has(x) && kind(s[i - 1]) === kind(x[0]) && /^[ァ-ヶーぁ-ゖa-z0-9]+$/.test(x) && x.length < 3) continue;
    return t;
  }
  return null;
}
