import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { selectDiary } from '../../store/diarySlice.js';
import useOpenDiaryDraft from '../../hooks/useOpenDiaryDraft.js';
import { formatMonthDayWeekday } from '../../utils/date.js';
import { PencilIcon } from '../icons.jsx';
import Slider from './Slider.jsx';

/**
 * 나의 일기 슬라이드. 달력과 같은 "선택된 일기(selectedDiaryId)"를 본다.
 * - 슬라이드를 넘기면 → 달력의 선택 날짜도 그 일기의 날짜로 이동
 * - 달력에서 일기 있는 날을 누르면 → 그 일기 상세 화면으로 이동 (슬라이드는 그대로)
 * - 슬라이드의 일기를 누르면 → 그 일기 상세 화면으로 이동
 * - 선택한 날짜에 일기가 없으면 빈 화면을 보여 주고, 좌우 버튼은 앞뒤로 가장 가까운 일기로 이동
 */
export default function DiarySlider({ onWrite, className = '' }) {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const openDiaryDraft = useOpenDiaryDraft();
  const { diaries, selectedDiaryId, selectedDate } = useSelector((state) => state.diary);

  const index = diaries.findIndex((diary) => diary.id === selectedDiaryId);
  const prevDiary = index >= 0 ? diaries[index - 1] : diaries.findLast((diary) => diary.date < selectedDate);
  const nextDiary = index >= 0 ? diaries[index + 1] : diaries.find((diary) => diary.date > selectedDate);

  const go = (diary) => diary && dispatch(selectDiary(diary.id));

  return (
    <Slider
      label="나의 일기"
      items={diaries}
      index={index}
      className={className}
      canPrev={Boolean(prevDiary)}
      canNext={Boolean(nextDiary)}
      onPrev={() => go(prevDiary)}
      onNext={() => go(nextDiary)}
      onSelect={(i) => go(diaries[i])}
      renderItem={(diary, isCurrent) => (
        <button
          type="button"
          tabIndex={isCurrent ? 0 : -1}
          onClick={() => diary.status === 'draft' ? openDiaryDraft(diary) : navigate(`/diary/${diary.id}`)}
          aria-label={`${formatMonthDayWeekday(diary.date)} ${diary.status === 'draft' ? '임시 저장 일기 이어 쓰기' : '일기 보기'}`}
          className="block h-full w-full cursor-pointer text-left focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-brown"
        >
          <figure className="relative h-full w-full">
            {diary.status === 'draft' && (
              <span className="absolute left-5 top-5 z-10 h-3 w-3 rounded-full bg-brown ring-2 ring-white" aria-hidden="true" />
            )}
            {diary.imageUrl ? (
              <img
                src={diary.imageUrl}
                alt={`${formatMonthDayWeekday(diary.date)} 일기 그림: ${diary.title}`}
                className="h-full w-full object-cover"
                draggable={false}
              />
            ) : (
              // 그림이 아직 없는 일기 (백엔드에 그림 저장이 생기기 전까지)
              <div className="flex h-full w-full flex-col items-center justify-center gap-2 px-6 text-center">
                <p className="font-serif text-[20px] text-ink">{diary.title || formatMonthDayWeekday(diary.date)}</p>
                <p className="text-[15px] text-ink-soft">아직 그림이 없어요.</p>
              </div>
            )}
          </figure>
        </button>
      )}
      emptyContent={
        <div className="text-center">
          <p className="font-serif text-[20px] text-ink">{formatMonthDayWeekday(selectedDate)}</p>
          <p className="mt-2 text-[15px] text-ink-soft">아직 이 날의 일기가 없어요.</p>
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
