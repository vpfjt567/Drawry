import { useSelector } from 'react-redux';
import { formatMonthDayWeekday } from '../../utils/date.js';

/**
 * 오늘의 코멘트: 달력·슬라이드에서 선택한 일기의 AI 코멘트.
 * 상자 높이는 2줄로 고정하고, 2줄이 넘으면 상자 안에서 스크롤된다.
 */
export default function TodayComment() {
  const { diaries, selectedDiaryId, selectedDate } = useSelector((state) => state.diary);
  const diary = diaries.find((item) => item.id === selectedDiaryId);

  return (
    <section aria-labelledby="comment-title">
      <div className="mb-5 flex h-12 items-center justify-between gap-3 xl:mb-3">
        <h2 id="comment-title" className="font-serif text-[22px] font-bold text-ink lg:text-[24px]">
          오늘의 코멘트
        </h2>
        <span className="shrink-0 text-[15px] text-ink lg:text-[16px]">{formatMonthDayWeekday(selectedDate)}</span>
      </div>

      <div className="rounded-[20px] border border-line bg-card py-5 pl-6 pr-3 lg:py-6 lg:pl-7 xl:py-5">
        {/* 2줄(line-height 30px × 2) 높이 고정 + 넘치면 스크롤. tabIndex로 키보드 스크롤도 가능 */}
        <p
          tabIndex={0}
          aria-label="AI 코멘트"
          className="thin-scrollbar h-[60px] overflow-y-auto pr-3 text-[16px] leading-[30px] text-dark focus-visible:outline-2 focus-visible:outline-brown lg:text-[17px]"
        >
          {diary
            ? diary.comment || 'AI 코멘트는 곧 만나볼 수 있어요.' // 일기 API에 아직 AI 코멘트가 없음
            : '이 날의 일기를 쓰면 AI가 따뜻한 코멘트를 남겨 줄 거예요.'}
        </p>
      </div>
    </section>
  );
}
