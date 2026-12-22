import { ChevronLeftIcon, ChevronRightIcon } from '../icons.jsx';

/**
 * 좌우 버튼으로 넘기는 공통 슬라이드. (아래 점 표시는 일기가 많아지면 너무 길어져 2026-12-22에 뺐다)
 * 현재 위치(index)는 부모가 관리한다. index가 -1이면 슬라이드 대신 emptyContent를 보여 준다.
 * 카드 높이는 className으로 정한다. (예: aspect-[757/531], 또는 flex-1)
 */
export default function Slider({
  label,
  items,
  index,
  renderItem,
  emptyContent = null,
  onPrev,
  onNext,
  canPrev,
  canNext,
  className = '',
}) {
  const isEmpty = index < 0 || items.length === 0;

  return (
    <div
      role="region"
      aria-roledescription="carousel"
      aria-label={label}
      className={`relative overflow-hidden rounded-[20px] bg-slide ${className}`}
    >
      {isEmpty ? (
        <div className="absolute inset-0 flex items-center justify-center p-8">{emptyContent}</div>
      ) : (
        <div
          // absolute: 슬라이드 내용이 카드 높이를 늘리지 않게 한다 (카드 높이는 부모가 aspect/flex로 정함)
          className="absolute inset-0 flex transition-transform duration-500 ease-out motion-reduce:transition-none"
          style={{ transform: `translateX(-${index * 100}%)` }}
        >
          {items.map((item, i) => (
            <div
              key={item.id}
              role="group"
              aria-roledescription="slide"
              aria-label={`${i + 1} / ${items.length}`}
              aria-hidden={i !== index}
              className="h-full w-full shrink-0"
            >
              {renderItem(item, i === index)}
            </div>
          ))}
        </div>
      )}

      <ArrowButton side="left" label="이전" onClick={onPrev} disabled={!canPrev} />
      <ArrowButton side="right" label="다음" onClick={onNext} disabled={!canNext} />
    </div>
  );
}

function ArrowButton({ side, label, onClick, disabled }) {
  const Icon = side === 'left' ? ChevronLeftIcon : ChevronRightIcon;
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      // 1024px 미만: 그림을 덜 가리게 작게(36px)·반투명 흰색·가장자리에서 8px. 1024px 이상은 58px 흰색, 가장자리에서 16px
      className={`absolute top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full bg-white text-ink max-lg:bg-white/70 shadow-[0_4px_14px_rgba(59,42,32,0.12)] transition hover:scale-105 hover:bg-white focus-visible:outline-2 focus-visible:outline-brown disabled:pointer-events-none disabled:opacity-0 lg:h-[58px] lg:w-[58px] ${
        side === 'left' ? 'left-2 lg:left-4' : 'right-2 lg:right-4'
      }`}
    >
      <Icon className="h-4 w-4 lg:h-5 lg:w-5" strokeWidth={2.2} />
    </button>
  );
}
