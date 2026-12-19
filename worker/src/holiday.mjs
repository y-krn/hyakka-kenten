// 日本の休日（土日・祝日・振替休日・国民の休日）を判定する
//  - サーバー（Worker）は朝の通知の時刻を決めるのに使う（休日は 9時、ほかは 7時）
//  - GitHub Actions の通知ワークフローも、取りこぼし用の予定実行が早く送らないように使う
//    `node worker/src/holiday.mjs` で、日本時間のきょうの朝の通知の時刻（9 か 7）を出す
//  春分・秋分の日は計算式（1980〜2099年に使える近似）。法律が変わったらここを直す

// その年の m 月の、n 回目の月曜日の日付
function nthMonday(y, m, n) {
  const w = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
  return 1 + ((8 - w) % 7) + (n - 1) * 7;
}

// その年の祝日（振替休日・国民の休日を含まない）を "M-D" の集合で返す
function baseHolidays(y) {
  const s = new Set(['1-1', '2-11', '2-23', '4-29', '5-3', '5-4', '5-5', '8-11', '11-3', '11-23']);
  s.add('1-' + nthMonday(y, 1, 2));    // 成人の日
  s.add('7-' + nthMonday(y, 7, 3));    // 海の日
  s.add('9-' + nthMonday(y, 9, 3));    // 敬老の日
  s.add('10-' + nthMonday(y, 10, 2));  // スポーツの日
  const k = y - 1980, q = Math.floor(k / 4);
  s.add('3-' + Math.floor(20.8431 + 0.242194 * k - q));   // 春分の日
  s.add('9-' + Math.floor(23.2488 + 0.242194 * k - q));   // 秋分の日
  return s;
}

const cache = {};
// その年の休日（祝日・振替休日・国民の休日）を "M-D" の集合で返す
function holidays(y) {
  if (cache[y]) return cache[y];
  const base = baseHolidays(y), all = new Set(base);
  const key = t => (t.getUTCMonth() + 1) + '-' + t.getUTCDate();
  for (let t = new Date(Date.UTC(y, 0, 1)); t.getUTCFullYear() === y; t = new Date(t.getTime() + 86400000)) {
    // 振替休日：日曜の祝日のあと、最初の祝日でない日
    if (base.has(key(t)) && t.getUTCDay() === 0) {
      let u = new Date(t.getTime() + 86400000);
      while (base.has(key(u))) u = new Date(u.getTime() + 86400000);
      all.add(key(u));
    }
    // 国民の休日：前後の日が祝日にはさまれた平日
    const p = new Date(t.getTime() - 86400000), n = new Date(t.getTime() + 86400000);
    if (!base.has(key(t)) && t.getUTCDay() !== 0 && base.has(key(p)) && base.has(key(n))) all.add(key(t));
  }
  return (cache[y] = all);
}

// 日本時間のその時刻（ミリ秒）が、土日か休日なら true
export function isOffDay(ms) {
  const t = new Date((ms ?? Date.now()) + 9 * 3600000);
  const w = t.getUTCDay();
  return w === 0 || w === 6 || holidays(t.getUTCFullYear()).has((t.getUTCMonth() + 1) + '-' + t.getUTCDate());
}

// 朝の通知の時刻（日本時間の時）：休日は 9時、ほかは 7時
export function morningHour(ms) { return isOffDay(ms) ? 9 : 7; }

// node で直接動かしたときは、きょうの朝の通知の時刻を出す（ワークフローの門番が使う）
if (typeof process !== 'undefined' && process.argv?.[1]?.endsWith('holiday.mjs')) console.log(morningHour(Date.now()));
