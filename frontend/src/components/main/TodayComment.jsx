import { useSelector } from 'react-redux';

/**
 * 오늘의 코멘트: 달력·슬라이드에서 선택한 일기의 AI 코멘트.
 * 상자 높이는 4줄로 고정하고(1280~1439px 화면은 3줄), 넘치면 상자 안에서 스크롤된다.
 * 1280~1439px에서는 달력 날짜 칸이 최소 크기라 4줄을 넣으면 오른쪽이 왼쪽 일기 그림보다 길어져서 3줄로 줄인다.
 */
export default function TodayComment() {
  const { diaries, selectedDate } = useSelector((state) => state.diary);
  const diary = diaries.find((item) => item.date === selectedDate);

  return (
    <section aria-labelledby="comment-title">
      {/* 날짜는 "나의 일기" 제목 옆에 표시한다 */}
      <div className="mb-5 flex h-12 items-center xl:mb-2 xl:h-9">
        <h2 id="comment-title" className="font-serif text-[22px] font-bold text-ink lg:text-[24px]">
          오늘의 코멘트
        </h2>
      </div>

      <div className="flex items-center gap-4 rounded-[20px] border border-line bg-card py-5 pl-5 lg:py-6 lg:pl-6 xl:gap-3 xl:py-4">
        {/* 일기 감정에 맞는 드로리 표정 (일기 상세와 같은 그림). 일기가 없거나 분석 전이면 평온 */}
        <img
          src={`/img/drori/${diary?.emotionCategory ?? 'calm'}.svg`}
          alt={diary?.emotion ? `오늘의 감정: ${diary.emotion}` : ''}
          className="h-[84px] w-[84px] shrink-0 object-contain xl:max-[1439px]:h-[72px] xl:max-[1439px]:w-[72px]"
          draggable={false}
        />
        {/* 4줄(line-height 28px × 4, 1280~1439px는 × 3) 높이 고정 + 넘치면 스크롤. tabIndex로 키보드 스크롤도 가능 */}
        {/* 스크롤바는 카드 오른쪽 끝에 붙고, 위아래 여백은 카드 안쪽 여백(py)이 대신한다 */}
        <p
          tabIndex={0}
          aria-label="AI 코멘트"
          className="thin-scrollbar h-[112px] min-w-0 flex-1 overflow-y-auto [--scrollbar-gap:0px] xl:max-[1439px]:h-[84px] pr-6 lg:pr-7 text-[16px] leading-[28px] text-dark focus-visible:outline-2 focus-visible:outline-brown lg:text-[17px]"
        >
          {diary
            ? diary.comment || 'AI 코멘트는 곧 만나볼 수 있어요.'
            : '이 날의 일기를 쓰면 AI가 따뜻한 코멘트를 남겨 줄 거예요.'}
        </p>
      </div>
    </section>
  );
}
