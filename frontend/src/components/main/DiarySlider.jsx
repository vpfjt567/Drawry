import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { selectDiary } from '../../store/diarySlice.js';
import { formatMonthDayWeekday } from '../../utils/date.js';
import { isLargeFont, toCssFontFamily } from '../../api/fontApi.js';
import { CloseIcon, PencilIcon } from '../icons.jsx';
import Slider from './Slider.jsx';
import FadeImage from '../FadeImage.jsx';

/**
 * 나의 일기 슬라이드. 달력과 같은 "선택된 일기(selectedDiaryId)"를 본다.
 * - 슬라이드를 넘기면 → 달력의 선택 날짜도 그 일기의 날짜로 이동
 * - 달력에서 일기 있는 날을 누르면 → 슬라이드가 그 일기로 이동한다
 *   그림 일기: 그림만 보여 주고, 그림을 누르면 상세 화면으로 간다
 *   글로만 쓴 일기: 일기 글이 아래에서 올라온다 (textOpen). X로 닫고, [자세히 보기]로 상세 화면에 간다
 * - 슬라이드의 일기를 누르면 → 그 일기 상세 화면으로 이동
 * - 선택한 날짜에 일기가 없으면 빈 화면을 보여 주고, 좌우 버튼은 앞뒤로 가장 가까운 일기로 이동
 * - 그림 없이 글로만 쓴 일기: 베이지 바탕 가운데에 제목 + 짧은 선 + 본문 2줄 (일기에 고른 글씨체로)
 */
export default function DiarySlider({ onWrite, className = '', textOpen = false, onTextClose }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const { diaries, selectedDiaryId, selectedDate } = useSelector((state) => state.diary);
  const completedDiaries = diaries.filter((diary) => diary.status !== 'draft');
  // 고른 날짜에 임시저장만 있으면 빈 화면 문구를 바꾼다 (버튼을 누르면 이어쓰기 확인 창이 뜬다)
  const hasDraft = diaries.some((diary) => diary.status === 'draft' && diary.date === selectedDate);

  const index = completedDiaries.findIndex((diary) => diary.id === selectedDiaryId);
  const prevDiary = index >= 0 ? completedDiaries[index - 1] : completedDiaries.findLast((diary) => diary.date < selectedDate);
  const nextDiary = index >= 0 ? completedDiaries[index + 1] : completedDiaries.find((diary) => diary.date > selectedDate);

  // 좌우로 넘기면 달력에서 띄운 글 패널은 닫는다
  const go = (diary) => {
    if (!diary) return;
    onTextClose?.();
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
        <div className="relative h-full w-full">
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
        {/* 일기 글 패널: 달력에서 고른 일기의 글을 그림 위로 슬라이드해서 보여 준다 */}
        {isCurrent && !diary.imageUrl && (
          <DiaryTextPanel
            diary={diary}
            open={textOpen}
            onClose={onTextClose}
            onDetail={() => navigate(`/diary/${diary.id}`)}
          />
        )}
        </div>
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

/** 그림 위로 아래에서 올라오는 일기 글 패널 (좌우 화살표·아래 점과 겹치지 않게 안쪽 여백을 둔다) */
function DiaryTextPanel({ diary, open, onClose, onDetail }) {
  const { style: fontStyle, large } = diaryFontStyle(diary);
  return (
    <div
      aria-hidden={!open}
      inert={!open}
      className={`absolute inset-0 flex flex-col bg-card/95 px-[76px] pt-8 pb-14 backdrop-blur-sm transition-transform duration-500 ease-out motion-reduce:transition-none lg:px-[96px] lg:pt-10 lg:pb-16 ${
        open ? 'translate-y-0' : 'pointer-events-none translate-y-full'
      }`}
    >
      <button
        type="button"
        onClick={onClose}
        aria-label="일기 글 닫기"
        className="absolute top-4 right-4 flex h-10 w-10 items-center justify-center rounded-full text-ink-soft transition hover:bg-slide hover:text-ink focus-visible:outline-2 focus-visible:outline-brown"
      >
        <CloseIcon className="h-5 w-5" />
      </button>
      <p className="text-[14px] text-ink-soft lg:text-[15px]">{formatMonthDayWeekday(diary.date)}</p>
      <h3
        style={fontStyle}
        className={`mt-1 font-serif leading-snug font-bold break-keep text-ink ${large ? 'text-[28px] lg:text-[36px]' : 'text-[22px] lg:text-[28px]'}`}
      >
        {diary.title || formatMonthDayWeekday(diary.date)}
      </h3>
      <span className="mt-3 h-px w-8 shrink-0 bg-ink-soft/40" aria-hidden="true" />
      {/* 본문: 길면 패널 안에서 스크롤 */}
      <p
        style={fontStyle}
        className={`mt-4 min-h-0 flex-1 overflow-y-auto pr-1 font-serif break-words whitespace-pre-wrap text-ink ${large ? 'text-[20px] leading-[1.7] lg:text-[23px]' : 'text-[15px] leading-[1.85] lg:text-[17px]'}`}
      >
        {diary.content}
      </p>
      <div className="mt-4 flex shrink-0 items-center gap-3">
        <button
          type="button"
          onClick={onDetail}
          className="h-10 rounded-full bg-brown px-4 text-[14px] font-medium text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
        >
          자세히 보기
        </button>
      </div>
    </div>
  );
}
