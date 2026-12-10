import { useEffect, useMemo, useState } from 'react';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { listDiaryCalendar } from '../../api/diaryApi.js';
import { groupDiariesByDate } from '../../store/diarySlice.js';
import {
  addMonths,
  formatMonthDayWeekday,
  getCalendarDays,
  isFuture,
  todayKey,
  toMonthKey,
  WEEKDAYS,
} from '../../utils/date.js';
import { useAlert } from '../AlertDialog.jsx';
import { ChevronLeftIcon, ChevronRightIcon, PlusIcon } from '../icons.jsx';

/**
 * 달력. 날짜 칸을 누르면
 * - 일기가 있는 날: 그 일기 상세 화면으로 이동 (/diary/:id)
 * - 오늘·지난날(일기 없음): 일기 쓰기 화면으로 이동
 * - 오늘 이후: "아직 쓸 수 없어요" 알림창
 */
export default function DiaryCalendar({ onWrite, headingId }) {
  const navigate = useNavigate();
  const showAlert = useAlert();
  const { diaries, selectedDate } = useSelector((state) => state.diary);
  const [calendarDiaries, setCalendarDiaries] = useState([]);

  const today = todayKey();
  const currentMonth = toMonthKey(today);
  const [viewMonth, setViewMonth] = useState(toMonthKey(selectedDate));

  useEffect(() => {
    let active = true;
    const [year, month] = viewMonth.split('-').map(Number);
    const dateFrom = `${viewMonth}-01`;
    const dateTo = `${viewMonth}-${String(new Date(year, month, 0).getDate()).padStart(2, '0')}`;

    listDiaryCalendar(dateFrom, dateTo)
      .then((items) => {
        if (active) setCalendarDiaries(items);
      })
      .catch((error) => {
        if (active) console.error('[Drewary] 달력 일기 조회 실패', error);
      });

    return () => {
      active = false;
    };
  }, [viewMonth]);

  // 슬라이드를 넘겨 다른 달의 일기가 선택되면 달력도 그 달로 이동
  useEffect(() => {
    setViewMonth(toMonthKey(selectedDate));
  }, [selectedDate]);

  const days = useMemo(() => getCalendarDays(viewMonth), [viewMonth]);
  const [year, month] = viewMonth.split('-').map(Number);
  const diariesByDate = useMemo(() => {
    const monthPrefix = `${viewMonth}-`;
    const monthDiaries = diaries.filter((diary) => diary.date.startsWith(monthPrefix));
    const itemsById = new Map(monthDiaries.map((diary) => [diary.id, diary]));
    calendarDiaries.forEach((diary) => itemsById.set(diary.id, diary));
    return groupDiariesByDate([...itemsById.values()]);
  }, [calendarDiaries, diaries, viewMonth]);

  function handleDayClick(key) {
    if (isFuture(key)) {
      showAlert({
        title: '아직 일기를 쓸 수 없어요',
        message: `${formatMonthDayWeekday(key)}은 아직 오지 않은 날이에요. 오늘이나 지난 날짜를 선택해 주세요.`,
      });
      return;
    }
    const diary = diariesByDate[key]?.[0];
    if (diary) navigate(`/diary/${diary.id}`);
    else onWrite(key);
  }

  // xl(2열): 달력이 부모 높이(= 왼쪽 정사각형 일기 그림에 맞춘 높이)를 채운다.
  // 주(week) 줄이 남는 높이를 나눠 갖고, 날짜 칸 높이는 24~64px 안에서 늘고 줄어든다.
  return (
    <div className="flex h-full flex-col">
      <div className="mb-5 flex h-12 items-center justify-between">
        <h2 id={headingId} className="font-serif text-[22px] font-bold text-ink lg:text-[24px]" aria-live="polite">
          {year}년 {month}월
        </h2>
        <div className="flex gap-2">
          <MonthButton label="이전 달" onClick={() => setViewMonth(addMonths(viewMonth, -1))}>
            <ChevronLeftIcon className="h-4 w-4" strokeWidth={2.2} />
          </MonthButton>
          <MonthButton
            label="다음 달"
            onClick={() => setViewMonth(addMonths(viewMonth, 1))}
            disabled={viewMonth >= currentMonth} // 이번 달 이후로는 넘어가지 않음
          >
            <ChevronRightIcon className="h-4 w-4" strokeWidth={2.2} />
          </MonthButton>
        </div>
      </div>

      <div className="flex flex-1 flex-col rounded-[20px] border border-line bg-card px-3 py-5 sm:px-5 xl:py-4">
        <div role="grid" aria-labelledby={headingId} className="flex flex-1 flex-col">
          <div role="row" className="grid grid-cols-7 gap-x-1.5 sm:gap-x-2">
            {WEEKDAYS.map((weekday) => (
              <div key={weekday} role="columnheader" className="pb-2 text-center text-[14px] text-ink xl:pb-1">
                {weekday}
              </div>
            ))}
          </div>

          {chunk(days, 7).map((week) => (
            <div key={week[0].key} role="row" className="mt-1.5 grid grid-cols-7 gap-x-1.5 sm:gap-x-2 xl:mt-1 xl:min-h-0 xl:flex-1">
              {week.map((day) => (
                <DayCell
                  key={day.key}
                  day={day}
                  today={today}
                  selected={day.key === selectedDate}
                  diaries={diariesByDate[day.key]}
                  onClick={() => handleDayClick(day.key)}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function DayCell({ day, today, selected, diaries, onClick }) {
  const isToday = day.key === today;

  // 다른 달 날짜: 숫자만 흐리게
  if (!day.inMonth) {
    return (
      <div role="gridcell" className="flex flex-col items-center">
        <span className="flex h-7 items-center text-[14px] text-[#C9BBA8]">{day.day}</span>
      </div>
    );
  }

  const future = isFuture(day.key);
  const diary = diaries?.[0]; // 날짜당 1개
  const label = `${formatMonthDayWeekday(day.key)}${isToday ? ' (오늘)' : ''}${selected ? ' (선택됨)' : ''}, ${
    diary ? `일기: ${diary.title}, 자세히 보기` : future ? '아직 쓸 수 없는 날' : '일기 없음, 일기 쓰기'
  }`;

  let boxClass = 'border border-dashed border-dash hover:border-ink-soft'; // 지난날(일기 없음)
  if (diary) boxClass = 'bg-slide overflow-hidden';
  else if (isToday) boxClass = 'border-2 border-dashed border-brown';
  else if (future) boxClass = 'border border-dashed border-dash/70 cursor-not-allowed';

  return (
    <div role="gridcell" className="flex flex-col items-center xl:min-h-0 xl:justify-center">
      <span
        className={`flex h-7 w-7 items-center justify-center rounded-full text-[14px] ${
          isToday ? 'bg-brown font-bold text-white' : future ? 'text-ink-soft/70' : 'text-ink'
        }`}
      >
        {day.day}
      </span>
      <button
        type="button"
        onClick={onClick}
        aria-label={label}
        aria-disabled={future || undefined}
        className={`group relative mt-1.5 flex aspect-square w-full max-w-[64px] xl:mt-1 xl:aspect-auto xl:min-h-[24px] xl:max-h-[64px] xl:flex-1 items-center justify-center rounded-[10px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown ${boxClass} ${
          selected ? 'ring-2 ring-brown ring-offset-2 ring-offset-card' : ''
        }`}
      >
        {diary?.imageUrl && <img src={diary.imageUrl} alt="" className="h-full w-full object-cover" draggable={false} />}
        {/* 그림이 없는 일기는 썸네일 대신 점으로 표시 */}
        {diary && !diary.imageUrl && <span className="h-1.5 w-1.5 rounded-full bg-ink" aria-hidden="true" />}
        {!diary && isToday && <PlusIcon className="h-4 w-4 text-ink" strokeWidth={2.2} />}
        {!diary && !isToday && !future && (
          <PlusIcon className="h-4 w-4 text-ink-soft opacity-0 transition group-hover:opacity-100 group-focus-visible:opacity-100" />
        )}
      </button>
    </div>
  );
}

function MonthButton({ label, onClick, disabled = false, children }) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className="flex h-10 w-10 items-center justify-center rounded-[10px] bg-slide text-ink transition hover:bg-[#E6D8C8] focus-visible:outline-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-40"
    >
      {children}
    </button>
  );
}

function chunk(list, size) {
  return Array.from({ length: Math.ceil(list.length / size) }, (_, i) => list.slice(i * size, i * size + size));
}
