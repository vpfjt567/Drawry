// 날짜 계산·표시 도우미. 날짜는 'YYYY-MM-DD' 문자열(dateKey)로 주고받는다. (시간대 문제 방지)

const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];

/** Date → 'YYYY-MM-DD' (브라우저 현지 시간 기준) */
export function toDateKey(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/** 'YYYY-MM-DD' → Date (현지 시간 0시) */
export function fromDateKey(key) {
  const [y, m, d] = key.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function todayKey() {
  return toDateKey(new Date());
}

/** 오늘로부터 n일 전/후의 dateKey (음수면 과거) */
export function addDays(key, days) {
  const date = fromDateKey(key);
  date.setDate(date.getDate() + days);
  return toDateKey(date);
}

/** 'YYYY-MM-DD' 형식이고 실제로 있는 날짜인지 */
export function isValidDateKey(key) {
  if (typeof key !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(key)) return false;
  return toDateKey(fromDateKey(key)) === key;
}

/** 오늘 이후(미래) 날짜인지. dateKey는 문자열 비교로 순서를 알 수 있다. */
export function isFuture(key) {
  return key > todayKey();
}

/** '12월 3일 목요일' */
export function formatMonthDayWeekday(key) {
  const date = fromDateKey(key);
  return `${date.getMonth() + 1}월 ${date.getDate()}일 ${WEEKDAYS[date.getDay()]}요일`;
}

/** '2026년 12월 3일' */
export function formatFullDate(key) {
  const date = fromDateKey(key);
  return `${date.getFullYear()}년 ${date.getMonth() + 1}월 ${date.getDate()}일`;
}

/** '12.3' */
export function formatShortDate(key) {
  const date = fromDateKey(key);
  return `${date.getMonth() + 1}.${date.getDate()}`;
}

/** 'YYYY-MM' */
export function toMonthKey(key) {
  return key.slice(0, 7);
}

export function addMonths(monthKey, months) {
  const [y, m] = monthKey.split('-').map(Number);
  const date = new Date(y, m - 1 + months, 1);
  return toDateKey(date).slice(0, 7);
}

/**
 * 달력에 그릴 날짜 칸 목록 (일요일 시작, 앞뒤 달 날짜 포함, 7의 배수 개)
 * @returns {{ key: string, day: number, inMonth: boolean }[]}
 */
export function getCalendarDays(monthKey) {
  const [y, m] = monthKey.split('-').map(Number);
  const first = new Date(y, m - 1, 1);
  const start = new Date(first);
  start.setDate(1 - first.getDay());

  const lastDay = new Date(y, m, 0).getDate();
  const cellCount = Math.ceil((first.getDay() + lastDay) / 7) * 7;

  return Array.from({ length: cellCount }, (_, i) => {
    const date = new Date(start);
    date.setDate(start.getDate() + i);
    return { key: toDateKey(date), day: date.getDate(), inMonth: date.getMonth() === m - 1 };
  });
}

export { WEEKDAYS };

/**
 * 주말 글자색 (일반 달력처럼 일요일 빨강, 토요일 파랑). 평일이면 빈 문자열.
 * 요일 번호(0=일 ... 6=토) 또는 'YYYY-MM-DD'를 받는다.
 */
export function weekendTextClass(dayOrKey) {
  const weekday = typeof dayOrKey === 'number' ? dayOrKey : fromDateKey(dayOrKey).getDay();
  if (weekday === 0) return 'text-[#d4493b]';
  if (weekday === 6) return 'text-[#3a6fc4]';
  return '';
}

/** 그 날짜가 속한 주의 월요일 (주는 월~일) */
export function startOfWeek(key) {
  const day = fromDateKey(key).getDay(); // 0=일 ... 6=토
  return addDays(key, day === 0 ? -6 : 1 - day);
}

const WEEK_ORDINALS = ['첫째', '둘째', '셋째', '넷째', '다섯째'];

/**
 * 몇 월 몇째 주인지. 목요일이 속한 달·주를 기준으로 센다.
 * (그 주의 목요일이 그 달의 1~7일이면 첫째 주, 8~14일이면 둘째 주 …)
 * 예: 2026-11-30(월)~12-06(일) → 목요일 12-03 → { month: 12, week: 1, label: '12월 첫째 주' }
 */
export function getWeekOfMonth(key) {
  const thursday = fromDateKey(addDays(startOfWeek(key), 3));
  const month = thursday.getMonth() + 1;
  const week = Math.ceil(thursday.getDate() / 7);
  return { year: thursday.getFullYear(), month, week, label: `${month}월 ${WEEK_ORDINALS[week - 1]} 주` };
}

/** 기간 표시: "2026.11.30 – 12.6" (해가 바뀌면 끝 날짜에도 연도) */
export function formatDateRange(startKey, endKey) {
  const start = fromDateKey(startKey);
  const end = fromDateKey(endKey);
  const head = `${start.getFullYear()}.${start.getMonth() + 1}.${start.getDate()}`;
  const tail =
    start.getFullYear() === end.getFullYear()
      ? `${end.getMonth() + 1}.${end.getDate()}`
      : `${end.getFullYear()}.${end.getMonth() + 1}.${end.getDate()}`;
  return `${head} – ${tail}`;
}
