import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSelector } from 'react-redux';
import { useLocation, useNavigate } from 'react-router-dom';
import { listDiaryCalendar } from '../../api/diaryApi.js';
import { listFriendDiaries } from '../../api/friendApi.js';
import { useCurrentPath } from '../../hooks/useReturnTo.js';
import useOpenDiaryDraft from '../../hooks/useOpenDiaryDraft.js';
import { groupDiariesByDate } from '../../store/diarySlice.js';
import {
  addMonths,
  formatMonthDayWeekday,
  getCalendarDays,
  isFuture,
  todayKey,
  toMonthKey,
  WEEKDAYS,
  weekendTextClass,
} from '../../utils/date.js';
import { useAlert } from '../AlertDialog.jsx';
import EmotionStatsBar from './EmotionStatsBar.jsx';
import { ChevronLeftIcon, ChevronRightIcon, ImageIcon, PencilIcon, PlusIcon, TextLinesIcon } from '../icons.jsx';
import FadeImage from '../FadeImage.jsx';
import { mergeImageUrls, useImageRefresh } from '../../utils/imageRefresh.js';

/**
 * 달력. 날짜 칸을 누르면
 * - 일기가 있는 날: 그 일기 상세 화면으로 이동 (/diary/:id)
 * - 오늘·지난날(일기 없음): 일기 쓰기 화면으로 이동
 * - 오늘 이후: "아직 쓸 수 없어요" 알림창
 *
 * size
 * - 'main' (기본): 메인 화면. xl에서 부모 높이를 채우고, 선택한 일기 날짜에 테두리 표시
 * - 'large': 마이페이지. 디자인은 같고 날짜 칸만 크게(최대 116px). 높이는 내용만큼
 *
 * showEmotionStats: 제목 옆에 '이달의 감정' 표시 (마이페이지, 내 달력에서만)
 *
 * friendId가 있으면 친구 마이페이지 달력 (보기 전용)
 * - 친구의 공개 일기만 표시 (GET /friends/{id}/diaries)
 * - 일기가 있는 날: 친구 일기 상세(/friends/:friendId/diaries/:diaryId)로 이동
 * - 일기가 없는 날: 누를 수 없음 (점선·+ 없이 빈 칸). 텍스트 일기는 내 달력처럼 글 줄 3개
 */
/**
 * onDiaryOpen: 넘기면 내 일기가 있는 날을 눌렀을 때 상세 화면 대신 이 함수를 부른다 (메인: 나의 일기 슬라이드에 글 보기)
 */
export default function DiaryCalendar({
  onWrite,
  onDiaryOpen,
  headingId,
  size = 'main',
  friendId = null,
  showEmotionStats = false,
}) {
  const fill = size === 'main'; // 메인: xl에서 부모 높이 채우기
  const readOnly = Boolean(friendId);
  const navigate = useNavigate();
  // 친구 마이페이지를 연 곳. 친구 일기를 보고 돌아와도 "< 메인"과 친구 목록 팝업 다시 열기를 잊지 않게 넘김
  const { from: friendFrom, backToFriendList } = useLocation().state ?? {};
  const currentPath = useCurrentPath(); // 상세 화면에서 "뒤로"를 누르면 이 화면(메인·마이페이지)으로 돌아옴
  const openDiaryDraft = useOpenDiaryDraft();
  const showAlert = useAlert();
  const { diaries: myDiaries, selectedDate } = useSelector((state) => state.diary);
  const diaries = readOnly ? EMPTY : myDiaries; // 친구 달력에는 내 일기를 섞지 않음
  const [calendarDiaries, setCalendarDiaries] = useState([]);

  const today = todayKey();
  const currentMonth = toMonthKey(today);
  const [viewMonth, setViewMonth] = useState(toMonthKey(readOnly ? today : selectedDate));

  const loadMonth = useCallback(() => {
    const [year, month] = viewMonth.split('-').map(Number);
    const dateFrom = `${viewMonth}-01`;
    const dateTo = `${viewMonth}-${String(new Date(year, month, 0).getDate()).padStart(2, '0')}`;
    return readOnly ? listFriendDiaries(friendId, dateFrom, dateTo) : listDiaryCalendar(dateFrom, dateTo);
  }, [viewMonth, readOnly, friendId]);

  useEffect(() => {
    let active = true;
    setCalendarDiaries([]);
    loadMonth()
      .then((items) => {
        if (active) setCalendarDiaries(items);
      })
      .catch((error) => {
        if (active) console.error('[Drewary] 달력 일기 조회 실패', error);
      });

    return () => {
      active = false;
    };
  }, [loadMonth]);

  // 그림 주소가 만료되면 주소만 새로 받는다
  useImageRefresh(async () => {
    const fresh = await loadMonth();
    setCalendarDiaries((items) => mergeImageUrls(items, fresh));
  });

  // 슬라이드를 넘겨 다른 달의 일기가 선택되면 달력도 그 달로 이동 (친구 달력은 제외)
  useEffect(() => {
    if (!readOnly) setViewMonth(toMonthKey(selectedDate));
  }, [selectedDate, readOnly]);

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
    if (readOnly) {
      const friendDiary = diariesByDate[key]?.[0];
      if (friendDiary) navigate(`/friends/${friendId}/diaries/${friendDiary.id}`, { state: { from: currentPath, friendFrom, backToFriendList } });
      return;
    }
    if (isFuture(key)) {
      showAlert({
        title: '아직 일기를 쓸 수 없어요',
        message: `${formatMonthDayWeekday(key)}은 아직 오지 않은 날이에요. 오늘이나 지난 날짜를 선택해 주세요.`,
      });
      return;
    }
    const diary = diariesByDate[key]?.[0];
    if (diary?.status === 'draft') openDiaryDraft(diary, currentPath);
    else if (diary && onDiaryOpen) onDiaryOpen(diary);
    else if (diary) navigate(`/diary/${diary.id}`, { state: { from: currentPath } });
    else onWrite(key);
  }

  // xl(2열): 달력이 부모 높이(= 왼쪽 정사각형 일기 그림에 맞춘 높이)를 채운다.
  // 주(week) 줄이 남는 높이를 나눠 갖고, 날짜 칸 높이는 24~64px 안에서 늘고 줄어든다.
  return (
    <div className={`flex flex-col ${fill ? 'h-full' : ''}`}>
      <div className="mb-5 flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-3">
        <h2 id={headingId} className="shrink-0 font-serif text-[22px] font-bold text-ink lg:text-[24px]" aria-live="polite">
          {year}년 {month}월
        </h2>
        {showEmotionStats && !readOnly && (
          // 좁은 화면에서는 제목·화살표 아랫줄로 내려간다
          <EmotionStatsBar
            month={viewMonth}
            className="order-last basis-full sm:order-none sm:flex-1 sm:basis-auto sm:justify-center"
          />
        )}
        <div className="flex shrink-0 gap-2">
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

      <div
        className={`flex flex-1 flex-col rounded-[20px] border border-line bg-card px-3 py-5 ${
          fill ? 'sm:px-5 xl:py-3' : 'sm:px-8 sm:py-7'
        }`}
      >
        <div role="grid" aria-labelledby={headingId} className="flex flex-1 flex-col">
          <div role="row" className={`grid grid-cols-7 ${fill ? 'gap-x-1.5 sm:gap-x-2' : 'gap-x-1.5 sm:gap-x-2.5'}`}>
            {WEEKDAYS.map((weekday, index) => (
              <div
                key={weekday}
                role="columnheader"
                className={`pb-2 text-center ${weekendTextClass(index) || 'text-ink'} ${fill ? 'text-[14px] xl:pb-1' : 'text-[14px] sm:text-[15px]'}`}
              >
                {weekday}
              </div>
            ))}
          </div>

          {chunk(days, 7).map((week) => (
            <div
              key={week[0].key}
              role="row"
              className={`grid grid-cols-7 ${
                fill ? 'mt-1.5 gap-x-1.5 sm:gap-x-2 xl:mt-1 xl:min-h-0 xl:flex-1' : 'mt-2 gap-x-1.5 sm:mt-4 sm:gap-x-2.5'
              }`}
            >
              {week.map((day) => (
                <DayCell
                  key={day.key}
                  day={day}
                  today={today}
                  selected={fill && day.key === selectedDate}
                  fill={fill}
                  diaries={diariesByDate[day.key]}
                  readOnly={readOnly}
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

function DayCell({ day, today, selected, diaries, onClick, fill, readOnly }) {
  const isToday = day.key === today;

  // 다른 달 날짜: 숫자만 흐리게
  if (!day.inMonth) {
    return (
      <div role="gridcell" className="flex flex-col items-center">
        <span className={`flex h-7 items-center text-[14px] text-[#C9BBA8] ${fill ? 'xl:h-6 xl:text-[13px]' : ''}`}>
          {day.day}
        </span>
      </div>
    );
  }

  const future = isFuture(day.key);
  const weekend = weekendTextClass(day.key); // 일요일 빨강, 토요일 파랑
  const diary = diaries?.[0]; // 날짜당 1개
  const sizeClass = fill
    ? 'max-w-[64px] xl:mt-1 xl:aspect-auto xl:min-h-[24px] xl:max-h-[64px] xl:flex-1'
    : 'max-w-[116px] sm:mt-2';
  const dayNumber = (
    <span
      className={`flex h-7 w-7 items-center justify-center rounded-full text-[14px] ${fill ? 'xl:h-6 xl:w-6 xl:text-[13px]' : ''} ${
        isToday
          ? 'bg-brown font-bold text-white'
          : future
            ? weekend ? `${weekend} opacity-60` : 'text-ink-soft/70'
            : weekend || 'text-ink'
      }`}
    >
      {day.day}
    </span>
  );

  // 친구 달력에서 일기가 없는 날: 누를 수 없는 빈 칸
  if (readOnly && !diary) {
    return (
      <div role="gridcell" aria-label={`${formatMonthDayWeekday(day.key)}${isToday ? ' (오늘)' : ''}, 일기 없음`} className="flex flex-col items-center">
        {dayNumber}
        <div className={`mt-1.5 aspect-square w-full rounded-[10px] border border-line ${sizeClass}`} />
      </div>
    );
  }
  const label = `${formatMonthDayWeekday(day.key)}${isToday ? ' (오늘)' : ''}${selected ? ' (선택됨)' : ''}, ${
    diary?.status === 'draft' ? `임시 저장된 일기: ${diary.title || '제목 없음'}, 이어 쓰기` : diary ? `일기: ${diary.title || '제목 없음'}, 자세히 보기` : future ? '아직 쓸 수 없는 날' : '일기 없음, 일기 쓰기'
  }`;

  const isDraft = diary?.status === 'draft';
  // 친구의 그림 일기인데 그림 주소만 못 받은 경우. 내 달력 데이터에는 그림 저장 경로(hasImage)가 없어 구분할 수 없다
  const imageMissing = readOnly && Boolean(diary?.hasImage) && !diary.imageUrl;
  let boxClass = 'border border-dashed border-dash hover:border-ink-soft'; // 지난날(일기 없음), 임시저장
  if (diary && !isDraft) boxClass = 'bg-slide overflow-hidden';
  else if (isToday) boxClass = 'border-2 border-dashed border-brown';
  else if (future) boxClass = 'border border-dashed border-dash/70 cursor-not-allowed';

  return (
    <div role="gridcell" className={`flex flex-col items-center ${fill ? 'xl:min-h-0 xl:justify-center' : ''}`}>
      {dayNumber}
      <button
        type="button"
        onClick={onClick}
        aria-label={label}
        aria-disabled={future || undefined}
        className={`group relative mt-1.5 flex aspect-square w-full items-center justify-center rounded-[10px] transition ${sizeClass} focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown ${boxClass} ${
          selected ? 'ring-2 ring-brown ring-offset-2 ring-offset-card' : ''
        }`}
      >
        {diary && !isDraft && diary.imageUrl && <FadeImage src={diary.imageUrl} alt="" className="h-full w-full object-cover" draggable={false} />}
        {/* 임시저장(내 달력)은 점선 칸에 연한 연필, 그림 없이 글로만 쓴 일기는 베이지 칸에 글 줄 3개 */}
        {isDraft && !readOnly && <PencilIcon className="h-4 w-4 text-ink-soft opacity-75" strokeWidth={1.6} />}
        {diary && !isDraft && !diary.imageUrl && !imageMissing && <TextLinesIcon className="h-5 w-5 text-ink" strokeWidth={1.8} />}
        {/* 그림 일기인데 그림을 못 불러온 날은 그림 아이콘 */}
        {imageMissing && <ImageIcon className="h-5 w-5 text-ink-soft" strokeWidth={1.6} />}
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

const EMPTY = [];

function chunk(list, size) {
  return Array.from({ length: Math.ceil(list.length / size) }, (_, i) => list.slice(i * size, i * size + size));
}
