import { useEffect, useState } from 'react';
import { formatDateRange, getWeekOfMonth } from '../../utils/date.js';
import ComicModal from './ComicModal.jsx';
import FadeImage from '../FadeImage.jsx';

/**
 * 한주 만화 모아 보기 (마이페이지 "한주 만화" 탭). 3열(모바일 2열), 최신 주가 처음.
 * 만화를 누르면 한주 만화 팝업이 열리고, 팝업 안에서 다른 주로 넘길 수 있다.
 */
export default function ComicGrid({
  comics,
  emptyMessage = '한 주 동안 일기를 쓰면 만화가 만들어져요.',
  onVisibilityChange,
  onDelete,
  onRegenerate,
  openComicId = null,
  onModalOpened,
}) {
  const [modalIndex, setModalIndex] = useState(null);

  useEffect(() => {
    if (!openComicId) return;
    const index = comics.findIndex((comic) => comic.id === openComicId);
    if (index >= 0) {
      setModalIndex(index);
      onModalOpened?.();
    }
  }, [openComicId, comics, onModalOpened]);

  if (comics.length === 0) {
    return (
      // px-6: 상자 양쪽 여백, break-keep: 단어 중간에서 끊지 않는다. 문구는 줄바꿈(<br>)이 들어간 요소도 받을 수 있다
      <p className="flex min-h-[240px] items-center justify-center break-keep rounded-[20px] border border-line bg-card px-6 text-center text-[15px] leading-relaxed text-ink-soft">
        <span>{emptyMessage}</span>
      </p>
    );
  }

  return (
    <>
      <ul className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 sm:gap-2">
        {comics.map((comic, index) => (
          <li key={comic.id}>
            <button
              type="button"
              onClick={() => setModalIndex(index)}
              aria-haspopup="dialog"
              aria-label={`${getWeekOfMonth(comic.startDate).label} 만화 (${formatDateRange(comic.startDate, comic.endDate)}) 크게 보기`}
              className="block aspect-square w-full cursor-zoom-in overflow-hidden bg-slide transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
            >
              {comic.imageUrl ? (
                <FadeImage src={comic.imageUrl} alt="" className="h-full w-full object-contain" draggable={false} />
              ) : (
                <span className="flex h-full items-center justify-center text-[14px] text-ink-soft">만화 준비 중</span>
              )}
            </button>
          </li>
        ))}
      </ul>
      <ComicModal
        comics={comics}
        index={modalIndex}
        onIndexChange={setModalIndex}
        onClose={() => setModalIndex(null)}
        onVisibilityChange={onVisibilityChange}
        onDelete={onDelete}
        onRegenerate={onRegenerate ? (comic) => { setModalIndex(null); onRegenerate(comic); } : undefined}
      />
    </>
  );
}
