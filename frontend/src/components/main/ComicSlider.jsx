import { useState } from 'react';
import { useSelector } from 'react-redux';
import { formatShortDate } from '../../utils/date.js';
import ComicModal from '../comic/ComicModal.jsx';
import Slider from './Slider.jsx';

/** 한주 만화 슬라이드 (최신 주가 첫 번째). 만화를 누르면 한주 만화 팝업이 열린다 */
export default function ComicSlider({ className = '' }) {
  const comics = useSelector((state) => state.diary.comics);
  const [index, setIndex] = useState(0);
  const [modalIndex, setModalIndex] = useState(null); // 팝업에서 보고 있는 만화 (null이면 닫힘)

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
                className="h-full w-full object-cover"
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
        emptyContent={<p className="text-[15px] text-ink-soft">한 주 동안 일기를 쓰면 만화가 만들어져요.</p>}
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
    </>
  );
}
