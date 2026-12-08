/**
 * 나의 일기 목록을 불러오는 중이거나 실패했을 때 보여 주는 안내.
 * - compact: 메인 화면 위쪽에 한 줄로 (화면 구성은 그대로 둔 채)
 * - 기본: 쓰기·수정·상세 화면 가운데 카드
 */
export default function DiaryLoadState({ status, error, onRetry, compact = false }) {
  const failed = status === 'failed';
  const message = failed
    ? error?.message || '일기를 불러오지 못했어요.'
    : '일기를 불러오고 있어요…';

  if (compact) {
    return (
      <div
        role={failed ? 'alert' : 'status'}
        className={`mb-8 flex flex-wrap items-center justify-between gap-3 rounded-2xl border px-5 py-3 text-[15px] ${
          failed ? 'border-accent/30 bg-accent/5 text-accent' : 'border-line bg-card text-ink-soft'
        }`}
      >
        <span>{message}</span>
        {failed && <RetryButton onClick={onRetry} />}
      </div>
    );
  }

  return (
    <div
      role={failed ? 'alert' : 'status'}
      className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center sm:px-10"
    >
      <p className={`text-[16px] leading-[1.7] ${failed ? 'text-accent' : 'text-ink-soft'}`}>{message}</p>
      {failed && (
        <div className="mt-6">
          <RetryButton onClick={onRetry} />
        </div>
      )}
    </div>
  );
}

function RetryButton({ onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="h-10 rounded-full bg-brown px-5 text-[15px] font-medium text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
    >
      다시 시도
    </button>
  );
}
