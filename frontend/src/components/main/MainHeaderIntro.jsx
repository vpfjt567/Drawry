import { useMemo } from 'react';
import { useSelector } from 'react-redux';
import useMyDiaries from '../../hooks/useMyDiaries.js';
import { selectDisplayName } from '../../store/authSlice.js';
import { addDays, todayKey, toMonthKey } from '../../utils/date.js';

/**
 * 공통 화면 로고 아래: 한 줄 소개 + 나의 기록 요약 칩 (2026-12-15 시안 C, MainLayout의 모든 페이지)
 * 물감 장식 색은 로고의 세 가지 물감색(빨강·노랑·초록)에서 가져왔다.
 */
function PaintDot({ className }) {
  return <span aria-hidden="true" className={`inline-block h-2.5 rounded-full opacity-85 ${className}`} />;
}

export default function MainHeaderIntro() {
  const name = useSelector(selectDisplayName);
  // 나의 일기 목록 (이미 불러왔으면 다시 부르지 않고 저장된 값을 쓴다)
  const { diaries, loaded } = useMyDiaries();

  // 이번 달에 쓴 일기 수, 오늘(또는 어제)까지 며칠째 이어 쓰는 중인지 (임시저장 제외)
  const { monthCount, streak } = useMemo(() => {
    const today = todayKey();
    const dates = new Set(diaries.filter((d) => d.status !== 'draft').map((d) => d.date));
    const thisMonth = toMonthKey(today);
    const count = [...dates].filter((date) => toMonthKey(date) === thisMonth).length;
    // 오늘 아직 안 썼으면 어제부터 센다 (오늘 쓰기 전에도 연속 기록이 끊겨 보이지 않게)
    let day = dates.has(today) ? today : addDays(today, -1);
    let run = 0;
    while (dates.has(day)) {
      run += 1;
      day = addDays(day, -1);
    }
    return { monthCount: count, streak: run };
  }, [diaries]);

  const month = new Date().getMonth() + 1;

  return (
    <div className="mt-3 flex flex-col items-center gap-3 px-4 lg:mt-3.5 lg:gap-3.5">
      <div className="flex items-center gap-3 sm:gap-4">
        <span className="hidden gap-1.5 sm:flex">
          <PaintDot className="w-[26px] bg-[#f15f45]" />
          <PaintDot className="w-[18px] bg-[#f6a81c]" />
        </span>
        <p className="font-serif text-[16px] text-ink-soft lg:text-[18px]">오늘의 이야기를, 한 장의 그림으로</p>
        <span className="hidden gap-1.5 sm:flex">
          <PaintDot className="w-[18px] bg-[#f6a81c]" />
          <PaintDot className="w-[26px] bg-[#4aa88e]" />
        </span>
      </div>

      {/* 일기 목록을 불러온 뒤에만 숫자를 보여 준다 (0편으로 잠깐 보였다 바뀌지 않게) */}
      {loaded && (
        <p className="flex items-center gap-2.5 rounded-full border border-line bg-card/75 px-[18px] py-2 text-[13px] text-ink sm:text-[14px]">
          <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-full bg-[#4aa88e]" />
          {monthCount > 0 ? (
            <span>
              {name}님의 {month}월 기록 <b className="font-bold">{monthCount}편</b>
              {streak >= 2 && <> · {streak}일째 이어 쓰는 중</>}
            </span>
          ) : (
            <span>{name}님, {month}월의 첫 일기를 그려 볼까요?</span>
          )}
        </p>
      )}
    </div>
  );
}
