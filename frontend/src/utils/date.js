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
