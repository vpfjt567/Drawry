import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { selectDiary } from '../../store/diarySlice.js';
import { formatMonthDayWeekday } from '../../utils/date.js';
import { isLargeFont, toCssFontFamily } from '../../api/fontApi.js';
import { PencilIcon } from '../icons.jsx';
import Slider from './Slider.jsx';
import FadeImage from '../FadeImage.jsx';

/**
 * 나의 일기 슬라이드. 달력과 같은 "선택된 일기(selectedDiaryId)"를 본다.
 * - 슬라이드를 넘기면 → 달력의 선택 날짜도 그 일기의 날짜로 이동
 * - 달력에서 일기 있는 날을 누르면 → 슬라이드가 그 일기로 이동한다 (그림 일기·글 일기 모두 표지만 보여 준다)
 * - 슬라이드의 일기를 누르면 → 그 일기 상세 화면으로 이동
 * - 선택한 날짜에 일기가 없으면 빈 화면을 보여 주고, 좌우 버튼은 앞뒤로 가장 가까운 일기로 이동
 * - 그림 없이 글로만 쓴 일기: 베이지 바탕 가운데에 제목 + 짧은 선 + 본문 2줄 (일기에 고른 글씨체로)
 */
export default function DiarySlider({ onWrite, className = '' }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const { diaries, selectedDiaryId, selectedDate } = useSelector((state) => state.diary);
  const completedDiaries = diaries.filter((diary) => diary.status !== 'draft');
  // 고른 날짜에 임시저장만 있으면 빈 화면 문구를 바꾼다 (버튼을 누르면 이어쓰기 확인 창이 뜬다)
  const hasDraft = diaries.some((diary) => diary.status === 'draft' && diary.date === selectedDate);

  const index = completedDiaries.findIndex((diary) => diary.id === selectedDiaryId);
  const prevDiary = index >= 0 ? completedDiaries[index - 1] : completedDiaries.findLast((diary) => diary.date < selectedDate);
  const nextDiary = index >= 0 ? completedDiaries[index + 1] : completedDiaries.find((diary) => diary.date > selectedDate);

  const go = (diary) => {
    if (!diary) return;
    dispatch(selectDiary(diary.id));
  };

  return (
    <Slider
      label="나의 일기"
      items={completedDiaries}
      index={index}
      className={className}
      canPrev={Boolean(prevDiary)}
      canNext={Boolean(nextDiary)}
      onPrev={() => go(prevDiary)}
      onNext={() => go(nextDiary)}
      onSelect={(i) => go(completedDiaries[i])}
      renderItem={(diary, isCurrent) => (
        <button
          type="button"
          tabIndex={isCurrent ? 0 : -1}
          onClick={() => navigate(`/diary/${diary.id}`)}
          aria-label={`${formatMonthDayWeekday(diary.date)} 일기 보기`}
          className="block h-full w-full cursor-pointer text-left focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-brown"
        >
          <figure className="relative h-full w-full">
            {diary.imageUrl ? (
              <FadeImage
                src={diary.imageUrl}
                alt={`${formatMonthDayWeekday(diary.date)} 일기 그림: ${diary.title}`}
                className="h-full w-full object-cover"
                draggable={false}
              />
            ) : (
              // 글로만 쓴 일기 (날짜는 위 "나의 일기" 옆에 있으므로 넣지 않음. 좌우 여백은 화살표와 겹치지 않게)
              <TextOnlyCover diary={diary} />
            )}
          </figure>
        </button>
      )}
      emptyContent={
        <div className="text-center">
          <p className="font-serif text-[20px] text-ink">{formatMonthDayWeekday(selectedDate)}</p>
          <p className="mt-2 text-[15px] text-ink-soft">
            {hasDraft ? (
              <>
                {/* 모바일(640px 미만)에서는 두 줄로 */}
                쓰다 만 일기가 있어요. <br className="sm:hidden" />
                이어서 써 보세요.
              </>
            ) : (
              '아직 이 날의 일기가 없어요.'
            )}
          </p>
          <button
            type="button"
            onClick={() => onWrite(selectedDate)}
            className="mt-5 inline-flex h-11 items-center gap-2 rounded-full bg-brown px-5 text-[15px] font-medium text-white transition hover:bg-brown-hover"
          >
            <PencilIcon className="h-4 w-4" />이 날의 일기 쓰기
          </button>
        </div>
      }
    />
  );
}

/** 일기에 고른 글씨체 (없으면 기본 글씨체). 나눔펜처럼 작게 보이는 글씨체는 조금 크게 */
function diaryFontStyle(diary) {
  if (!diary.fontFamily) return { style: undefined, large: false };
  return { style: { fontFamily: toCssFontFamily(diary.fontFamily) }, large: isLargeFont(diary.fontFamily) };
}

/** 글로만 쓴 일기의 슬라이드 표지 (날짜는 위 "나의 일기" 옆에 있으므로 넣지 않음. 좌우 여백은 화살표와 겹치지 않게) */
function TextOnlyCover({ diary }) {
  const { style, large } = diaryFontStyle(diary);
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 px-[72px] text-center lg:gap-4 lg:px-[104px]">
      <p
        style={style}
        className={`font-serif leading-[1.35] font-bold text-ink ${large ? 'text-[30px] lg:text-[40px]' : 'text-[24px] lg:text-[32px]'}`}
      >
        {diary.title || formatMonthDayWeekday(diary.date)}
      </p>
      <span className="h-px w-7 bg-ink-soft/40 lg:w-8" aria-hidden="true" />
      <p
        style={style}
        className={`line-clamp-2 text-ink-soft ${large ? 'text-[20px] leading-[1.6] lg:text-[23px]' : 'text-[15px] leading-[1.7] lg:text-[17px] lg:leading-[1.8]'}`}
      >
        {diary.content}
      </p>
    </div>
  );
}

