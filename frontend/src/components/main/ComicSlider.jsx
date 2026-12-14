import { useCallback, useEffect, useState } from 'react';
import { listWeeklyComics } from '../../api/weeklyComicApi.js';
import { formatShortDate } from '../../utils/date.js';
import ComicModal from '../comic/ComicModal.jsx';
import WeeklyComicCreateModal from '../comic/WeeklyComicCreateModal.jsx';
import Slider from './Slider.jsx';

/** 한주 만화 슬라이드 (최신 주가 첫 번째). 만화를 누르면 한주 만화 팝업이 열린다 */
export default function ComicSlider({ className = '', createOpen, initialDate, onCreateClose }) {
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
        onSelect={setIndex}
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
              <img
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
          ) : (
            <p className="text-[15px] text-ink-soft">
              {loading ? '한주 만화를 불러오는 중…' : '아직 한주 만화가 없어요. 일기를 모아 만화를 만들어 보세요.'}
            </p>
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
