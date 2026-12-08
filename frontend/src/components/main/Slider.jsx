import { ChevronLeftIcon, ChevronRightIcon } from '../icons.jsx';

const MAX_DOTS = 10; // 이보다 많으면 점 대신 "3 / 12" 표시

/**
 * 좌우 버튼 + 점 표시가 있는 공통 슬라이드.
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
  onSelect,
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

      {items.length > 1 && (
        <div className="absolute inset-x-0 bottom-5 flex justify-center">
          {items.length <= MAX_DOTS ? (
            <div className="flex items-center gap-2">
              {items.map((item, i) => (
                <button
                  key={item.id}
                  type="button"
                  aria-label={`${i + 1}번째로 이동`}
                  aria-current={i === index}
                  onClick={() => onSelect(i)}
                  className={`h-2 rounded-full transition-all ${
                    i === index ? 'w-7 bg-ink' : 'w-2 bg-[#D8CABA] hover:bg-ink-soft'
                  }`}
                />
              ))}
            </div>
          ) : (
            <span className="rounded-full bg-white/85 px-3 py-1 text-[13px] text-ink">
              {isEmpty ? '-' : index + 1} / {items.length}
            </span>
          )}
        </div>
      )}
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
      className={`absolute top-1/2 flex h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-white text-ink shadow-[0_4px_14px_rgba(59,42,32,0.12)] transition hover:scale-105 focus-visible:outline-2 focus-visible:outline-brown disabled:pointer-events-none disabled:opacity-0 lg:h-[58px] lg:w-[58px] ${
        side === 'left' ? 'left-4' : 'right-4'
      }`}
    >
      <Icon className="h-5 w-5" strokeWidth={2.2} />
    </button>
  );
}
