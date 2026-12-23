import { useCallback, useEffect, useState } from 'react';
import { listWeeklyComics } from '../../api/weeklyComicApi.js';
import { formatShortDate } from '../../utils/date.js';
import ComicModal from '../comic/ComicModal.jsx';
import WeeklyComicCreateModal from '../comic/WeeklyComicCreateModal.jsx';
import Slider from './Slider.jsx';
import FadeImage from '../FadeImage.jsx';
import { mergeImageUrls, useImageRefresh } from '../../utils/imageRefresh.js';

/**
 * 한주 만화 슬라이드 (최신 주가 첫 번째). 만화를 누르면 한주 만화 팝업이 열린다
 * 만화가 없으면 상자 안에 드로리 + 안내 + [한주만화 그리기] 버튼 (위쪽 제목 줄 버튼은 메인에서 숨김)
 * - diaryCount: 이번 주 저장 완료 일기 수
 * - onCreateRequest: [한주만화 그리기]를 눌렀을 때
 * - onCountChange: 만화 개수를 불러오면 알려 줌 (메인 제목 줄 버튼 표시 여부)
 */
export default function ComicSlider({
  className = '',
  createOpen,
  initialDate,
  onCreateClose,
  diaryCount = 0,
  onCreateRequest,
  onCountChange,
}) {
  const [comics, setComics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [index, setIndex] = useState(0);
  const [modalIndex, setModalIndex] = useState(null); // 팝업에서 보고 있는 만화 (null이면 닫힘)

  const loadComics = useCallback(async () => {
    setLoading(true);
    try {
      setComics(await listWeeklyComics());
      setError(false);
      setIndex(0);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadComics();
  }, [loadComics]);

  // 그림 주소가 만료되면 보던 만화는 그대로 두고 주소만 새로 받는다
  useImageRefresh(async () => {
    const fresh = await listWeeklyComics();
    setComics((items) => mergeImageUrls(items, fresh));
  });

  useEffect(() => {
    const refreshAfterDelete = () => loadComics();
    window.addEventListener('drawry:weekly-comics-changed', refreshAfterDelete);
    return () => window.removeEventListener('drawry:weekly-comics-changed', refreshAfterDelete);
  }, [loadComics]);

  useEffect(() => {
    if (!loading && !error) onCountChange?.(comics.length);
  }, [comics.length, loading, error, onCountChange]);

  return (
    <>
      <Slider
        label="한주 만화"
        items={comics}
        index={comics.length ? index : -1}
        className={className}
        canPrev={index > 0}
        canNext={index < comics.length - 1}
        onPrev={() => setIndex((i) => Math.max(0, i - 1))}
        onNext={() => setIndex((i) => Math.min(comics.length - 1, i + 1))}
        renderItem={(comic, isCurrent) => (
          <button
            type="button"
            tabIndex={isCurrent ? 0 : -1}
            onClick={() => setModalIndex(comics.indexOf(comic))}
            aria-label={`${formatShortDate(comic.startDate)} ~ ${formatShortDate(comic.endDate)} 한주 만화 크게 보기`}
            aria-haspopup="dialog"
            className="block h-full w-full cursor-zoom-in focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-brown"
          >
            <figure className="relative h-full w-full">
              <FadeImage
                src={comic.imageUrl}
                alt={`한주 만화: ${comic.title}`}
                className="h-full w-full object-contain"
                draggable={false}
              />
              <figcaption className="absolute left-4 top-4 max-w-[calc(100%-32px)] truncate rounded-full bg-white/85 px-3 py-1 text-[14px] text-ink backdrop-blur-sm">
                {/* 기간(날짜)만 표시. 만화 제목은 그림 대체 텍스트(alt)에만 남긴다 */}
                <span className="font-semibold">
                  {formatShortDate(comic.startDate)} ~ {formatShortDate(comic.endDate)}
                </span>
              </figcaption>
            </figure>
          </button>
        )}
        emptyContent={
          error ? (
            <div className="text-center">
              <p className="text-[15px] text-ink-soft">한주 만화를 불러오지 못했어요.</p>
              <button type="button" onClick={loadComics} className="mt-2 text-sm text-brown underline underline-offset-4">다시 시도</button>
            </div>
          ) : loading ? (
            <p className="text-[15px] text-ink-soft">한주 만화를 불러오는 중…</p>
          ) : (
            <div className="flex flex-col items-center gap-1.5 px-6 text-center">
              <img src="/img/drori/joy.svg" alt="" className="mb-1 h-20 w-20 object-contain" draggable={false} />
              <p className="text-[16px] text-ink">아직 한주 만화가 없어요</p>
              <p className="text-[14px] text-ink-soft">
                {`이번 주에 하루 일기 ${diaryCount}개가 쌓였어요!`}
                {diaryCount < 2 && ' 일기가 2개 이상인 지난 주도 선택할 수 있어요.'}
              </p>
              <button
                type="button"
                onClick={onCreateRequest}
                className="mt-3 rounded-full bg-brown px-5 py-2.5 text-[14px] font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-45"
              >
                한주만화 그리기
              </button>
            </div>
          )
        }
      />
      <ComicModal
        comics={comics}
        index={modalIndex}
        onIndexChange={setModalIndex}
        onClose={() => {
          // 팝업에서 본 주로 메인 슬라이드도 맞춘다
          if (modalIndex !== null) setIndex(modalIndex);
          setModalIndex(null);
        }}
      />
      <WeeklyComicCreateModal
        open={createOpen}
        initialDate={initialDate}
        onClose={onCreateClose}
        onSaved={(comic) => {
          setComics((items) => [comic, ...items.filter((item) => item.id !== comic.id && item.startDate !== comic.startDate)]);
          onCreateClose();
          setModalIndex(0);
        }}
      />
    </>
  );
}
