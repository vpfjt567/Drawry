import { useEffect, useMemo, useRef, useState } from 'react';
import { groupDiariesByDate } from '../../store/diarySlice.js';
import {
  addMonths,
  formatFullDate,
  formatMonthDayWeekday,
  fromDateKey,
  getCalendarDays,
  isFuture,
  todayKey,
  toMonthKey,
  WEEKDAYS,
  weekendTextClass,
} from '../../utils/date.js';
import { CalendarIcon, ChevronDownIcon, ChevronLeftIcon, ChevronRightIcon, PencilIcon } from '../icons.jsx';
import FadeImage from '../FadeImage.jsx';

/**
 * 일기 쓰기·수정 화면 오른쪽 위의 날짜 선택 버튼 + 펼쳐지는 달력.
 * - 일기가 있는 날은 숫자 아래 점(•), 임시 저장만 있는 날은 메인 달력처럼 연필로 표시
 * - disableExisting(쓰기 화면): 완성된 일기가 있는 날은 고를 수 없음. 임시 저장은 이어 쓸 수 있으므로 고를 수 있음
 * - 오늘 이후 날짜와 다음 달 이후로는 고를 수 없음
 * - 날짜를 고르면 onSelect(dateKey)를 부르고 달력을 닫는다. (쓰기/수정 이동은 부모가 결정)
 * - 바깥 클릭·Esc로 닫힘
 */
export default function DatePicker({ value, diaries, onSelect, disableExisting = false }) {
  const [open, setOpen] = useState(false);
  const [viewMonth, setViewMonth] = useState(toMonthKey(value));
  const rootRef = useRef(null);
  const buttonRef = useRef(null);
  const panelRef = useRef(null);

  const today = todayKey();
  const currentMonth = toMonthKey(today);
  const diariesByDate = useMemo(() => groupDiariesByDate(diaries), [diaries]);
  const days = useMemo(() => getCalendarDays(viewMonth), [viewMonth]);
  const [year, month] = viewMonth.split('-').map(Number);

  // 열 때마다 선택된 날짜의 달을 보여 주고, 선택된 날짜(없으면 첫 날짜)에 포커스
  useEffect(() => {
    if (!open) return;
    const target =
      panelRef.current?.querySelector('[aria-pressed="true"]') ?? panelRef.current?.querySelector('button[data-day]');
    target?.focus();
  }, [open]);

  // 바깥 클릭·Esc로 닫기
  useEffect(() => {
    if (!open) return undefined;
    function handlePointerDown(event) {
      if (!rootRef.current?.contains(event.target)) setOpen(false);
    }
    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    }
    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  function toggle() {
    if (!open) setViewMonth(toMonthKey(value));
    setOpen(!open);
  }

  function choose(key) {
    setOpen(false);
    buttonRef.current?.focus();
    if (key !== value) onSelect(key);
  }

  const weekday = WEEKDAYS[fromDateKey(value).getDay()];

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={toggle}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`날짜 선택: ${formatFullDate(value)} ${weekday}요일`}
        // 640px 미만: 390px 화면에서 "일기 쓰기"와 한 줄에 들어가도록 글자 13px·여백·아이콘을 줄인다
        className={`inline-flex h-11 items-center gap-[5px] rounded-full border bg-card px-3 text-[13px] text-ink transition hover:border-ink-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:h-12 sm:gap-2.5 sm:px-5 sm:text-[16px] ${
          open ? 'border-brown ring-1 ring-brown' : 'border-line'
        }`}
      >
        <CalendarIcon className="h-4 w-4 sm:h-[18px] sm:w-[18px]" />
        <span>
          {formatFullDate(value)} {weekday}요일
        </span>
        <ChevronDownIcon className={`h-3.5 w-3.5 transition sm:h-4 sm:w-4 ${open ? 'rotate-180' : ''}`} strokeWidth={2} />
      </button>

      {open && (
        <div
          ref={panelRef}
          role="dialog"
          aria-label="날짜 선택"
          className="absolute right-0 top-[calc(100%+12px)] z-30 w-[360px] max-w-[calc(100vw-32px)] rounded-[20px] border border-line bg-card p-5 shadow-[0_16px_40px_rgba(59,42,32,0.16)] sm:px-6 sm:pb-[22px] sm:pt-6"
        >
          <div className="flex items-center justify-between">
            <MonthButton label="이전 달" onClick={() => setViewMonth(addMonths(viewMonth, -1))}>
              <ChevronLeftIcon className="h-[18px] w-[18px]" strokeWidth={2.2} />
            </MonthButton>
            <p className="font-serif text-[20px] font-bold text-ink" aria-live="polite">
              {year}년 {month}월
            </p>
            <MonthButton
              label="다음 달"
              onClick={() => setViewMonth(addMonths(viewMonth, 1))}
              disabled={viewMonth >= currentMonth} // 이번 달 이후로는 넘어가지 않음
            >
              <ChevronRightIcon className="h-[18px] w-[18px]" strokeWidth={2.2} />
            </MonthButton>
          </div>

          <div role="grid" aria-label={`${year}년 ${month}월`} className="mt-4">
            <div role="row" className="grid grid-cols-7">
              {WEEKDAYS.map((name, index) => (
                <div key={name} role="columnheader" className={`pb-[7px] text-center text-[13px] ${weekendTextClass(index) || 'text-ink-soft'}`}>
                  {name}
                </div>
              ))}
            </div>
            {chunk(days, 7).map((week) => (
              <div key={week[0].key} role="row" className="grid grid-cols-7 py-[3px]">
                {week.map((day) => (
                  <div key={day.key} role="gridcell" className="flex justify-center">
                    {day.inMonth ? (
                      <DayButton
                        day={day}
                        isToday={day.key === today}
                        selected={day.key === value}
                        hasDiary={Boolean(diariesByDate[day.key]?.some((diary) => diary.status !== 'draft'))}
                        hasDraft={Boolean(diariesByDate[day.key]?.some((diary) => diary.status === 'draft'))}
                        thumbnailUrl={diariesByDate[day.key]?.[0]?.imageUrl}
                        disableExisting={disableExisting}
                        onClick={() => choose(day.key)}
                      />
                    ) : (
                      // 앞뒤 달 날짜: 흐리게 표시만
                      <span className="flex h-10 w-10 items-center justify-center text-[13px] text-[#CFC2B1]">
                        {day.day}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function DayButton({ day, isToday, selected, hasDiary, hasDraft, thumbnailUrl, disableExisting, onClick }) {
  const future = isFuture(day.key);
  const label = `${formatMonthDayWeekday(day.key)}${isToday ? ' (오늘)' : ''}${
    hasDiary ? ', 일기 있음' : hasDraft ? ', 임시 저장된 일기 있음' : future ? ', 아직 쓸 수 없는 날' : ''
  }`;

  const weekend = weekendTextClass(day.key); // 일요일 빨강, 토요일 파랑
  let tone = `${weekend || 'text-ink'} hover:bg-slide`;
  if (selected) tone = 'bg-brown font-bold text-white';
  else if (future) tone = `cursor-not-allowed ${weekend || 'text-ink-soft/50'}`;

  return (
    <button
      type="button"
      data-day
      onClick={onClick}
      disabled={future || (disableExisting && hasDiary)}
      aria-label={label}
      aria-pressed={selected}
      aria-current={isToday ? 'date' : undefined}
      className={`relative flex h-10 w-10 items-center justify-center rounded-full text-[15px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-50 ${tone} ${
        isToday && !selected ? 'font-bold' : ''
      }`}
    >
      {thumbnailUrl && <FadeImage src={thumbnailUrl} alt="" className="absolute inset-0 h-full w-full rounded-full object-cover" draggable={false} />}
      <span className={`relative z-10 ${thumbnailUrl ? 'font-bold text-white drop-shadow-[0_1px_2px_rgba(0,0,0,0.9)]' : ''}`}>
        {day.day}
      </span>
      {hasDiary && !thumbnailUrl && (
        <span
          aria-hidden="true"
          className={`absolute bottom-1 h-1 w-1 rounded-full ${selected ? 'bg-white' : 'bg-ink'}`}
        />
      )}
      {hasDraft && !hasDiary && (
        <PencilIcon
          className={`absolute bottom-0.5 h-2.5 w-2.5 ${selected ? 'text-white' : 'text-ink-soft'}`}
          strokeWidth={2}
        />
      )}
    </button>
  );
}

function MonthButton({ label, onClick, disabled = false, children }) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className="flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:text-ink-soft/40 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}

function chunk(list, size) {
  return Array.from({ length: Math.ceil(list.length / size) }, (_, i) => list.slice(i * size, i * size + size));
}
