import { useEffect, useRef, useState } from 'react';
import { formatDateRange, getWeekOfMonth } from '../../utils/date.js';
import { downloadImage } from '../../utils/downloadImage.js';
import { ChevronLeftIcon, ChevronRightIcon, CloseIcon, ImageIcon } from '../icons.jsx';
import { useAlert } from '../AlertDialog.jsx';
import FadeImage from '../FadeImage.jsx';
import { requestImageRefresh } from '../../utils/imageRefresh.js';

/**
 * 한주 만화 팝업 (메인 "한주 만화" 슬라이드를 누르면 열림)
 * 12월 첫째 주 만화                         [×]
 * 2026.11.30 – 12.6
 * [<]        [만화 그림]                   [>]   ← 메인 슬라이드와 같은 순서(최신 주가 처음, 오른쪽이 지난주)
 * [심볼] 이번 주 이야기 / 요약
 * 몇째 주인지는 목요일이 속한 주를 기준으로 센다 (getWeekOfMonth).
 */
export default function ComicModal({ comics, index, onIndexChange, onClose, onVisibilityChange, onDelete, onRegenerate }) {
  const dialogRef = useRef(null);
  const showAlert = useAlert();
  const [savingImage, setSavingImage] = useState(false);
  const [changingVisibility, setChangingVisibility] = useState(false);
  const open = index !== null && Boolean(comics[index]);
  const comic = open ? comics[index] : null;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  const canPrev = open && index > 0;
  const canNext = open && index < comics.length - 1;

  async function saveImage() {
    if (!comic?.imageUrl || savingImage) return;
    setSavingImage(true);
    try {
      await downloadImage(comic.imageUrl, `drawry-weekly-${comic.startDate}`);
      showAlert({ title: '그림 저장 완료!', message: '그림 다운로드를 시작했어요. 기기의 다운로드 목록을 확인해 주세요.' });
    } catch {
      requestImageRefresh(); // 주소가 만료됐으면 새로 받아서, 다시 누르면 저장되게
      showAlert({ title: '그림을 저장하지 못했어요', message: '그림을 불러올 수 없어요. 잠시 후 다시 시도해 주세요.' });
    } finally {
      setSavingImage(false);
    }
  }

  async function toggleVisibility() {
    if (changingVisibility) return;
    setChangingVisibility(true);
    try {
      await onVisibilityChange(comic, !comic.visibility);
    } finally {
      setChangingVisibility(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="comic-modal-title"
      className="app-dialog m-auto w-[calc(100%-32px)] max-w-[852px] rounded-[20px] border border-line bg-card p-0 text-ink shadow-[0_12px_40px_rgba(59,42,32,0.18)]"
      // Esc 등으로 닫힐 때. 닫자마자 다시 열면 늦게 도착한 close 이벤트가 새로 연 팝업을 비우지 않도록, 실제로 닫혀 있을 때만 처리
      onClose={(event) => {
        if (!event.currentTarget.open) onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose(); // 바깥(배경) 클릭
      }}
      onKeyDown={(event) => {
        if (event.key === 'ArrowLeft' && canPrev) onIndexChange(index - 1);
        if (event.key === 'ArrowRight' && canNext) onIndexChange(index + 1);
      }}
    >
      {comic && (
        <div className="px-5 pb-6 pt-6 sm:px-8 sm:pb-8 sm:pt-8">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 id="comic-modal-title" className="font-serif text-[22px] font-bold sm:text-[26px]">
                {getWeekOfMonth(comic.startDate).label} 만화
              </h2>
              <p className="mt-1.5 font-serif text-[15px] text-ink-soft sm:text-[16px]">
                {formatDateRange(comic.startDate, comic.endDate)}
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="닫기"
              className="-mr-2 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
            >
              <CloseIcon className="h-6 w-6" />
            </button>
          </div>

          {onVisibilityChange && (
            <div className="mt-2 flex justify-end">
              <div className="flex items-center gap-2.5 text-[14px] text-ink-soft">
                <span id="comic-visibility-label">친구에게 공개</span>
                <button
                  type="button"
                  role="switch"
                  aria-checked={comic.visibility}
                  aria-labelledby="comic-visibility-label"
                  disabled={changingVisibility}
                  onClick={toggleVisibility}
                  className={`relative h-7 w-12 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:opacity-60 ${comic.visibility ? 'bg-brown' : 'bg-dash'}`}
                >
                  <span aria-hidden="true" className={`absolute left-0.5 top-0.5 h-6 w-6 rounded-full bg-white shadow-[0_1px_3px_rgba(59,42,32,0.25)] transition-transform ${comic.visibility ? 'translate-x-5' : 'translate-x-0'}`} />
                </button>
              </div>
            </div>
          )}

          {/* 만화 그림 + 이전·다음 주 */}
          {/* 생성된 2×2 한주만화 전체가 잘리지 않도록 정사각형으로 표시한다. */}
          <div className="relative mt-6 aspect-square overflow-hidden rounded-xl bg-slide">
            {comic.imageUrl ? (
              <FadeImage
                src={comic.imageUrl}
                alt={`한주 만화: ${comic.title}`}
                className="h-full w-full object-contain"
                draggable={false}
              />
            ) : (
              <p className="flex h-full items-center justify-center text-[16px] text-ink-soft">아직 만화가 없어요.</p>
            )}
            <NavButton side="left" label="이전 만화" disabled={!canPrev} onClick={() => onIndexChange(index - 1)} />
            <NavButton side="right" label="다음 만화" disabled={!canNext} onClick={() => onIndexChange(index + 1)} />
          </div>

          {/* 이번 주 이야기 */}
          <section aria-labelledby="comic-story-title" className="mt-6 flex gap-4 rounded-2xl bg-[#F6F0E8] px-5 py-5 sm:px-6">
            <img
              src="/img/drawy.png"
              alt=""
              className="h-12 w-12 shrink-0 rounded-full border border-line bg-white object-contain p-1.5"
            />
            <div className="min-w-0">
              <h3 id="comic-story-title" className="text-[15px] font-bold text-brown sm:text-[16px]">
                이번 주 이야기
              </h3>
              <p className="mt-1.5 text-[15px] leading-[1.75] text-dark sm:text-[17px]">
                {comic.story || '이번 주 이야기는 곧 만나볼 수 있어요.'}
              </p>
            </div>
          </section>

          {(onVisibilityChange || onDelete || onRegenerate) && (
            <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
              {onRegenerate && (
                <button
                  type="button"
                  onClick={() => onRegenerate(comic)}
                  className="rounded-full border border-line bg-white px-4 py-2 text-sm text-ink transition hover:bg-slide"
                >
                  다시 그리기
                </button>
              )}
              {onVisibilityChange && comic.imageUrl && (
                <button
                  type="button"
                  onClick={saveImage}
                  disabled={savingImage}
                  className="inline-flex items-center gap-1.5 rounded-full border border-line bg-white px-4 py-2 text-sm text-ink transition hover:bg-slide disabled:opacity-60"
                >
                  <ImageIcon className="h-4 w-4" />
                  {savingImage ? '저장 중…' : '그림 저장하기'}
                </button>
              )}
              {onDelete && (
                <button
                  type="button"
                  onClick={() => onDelete(comic)}
                  className="rounded-full border border-red-200 bg-white px-4 py-2 text-sm text-red-700 transition hover:bg-red-50"
                >
                  삭제
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </dialog>
  );
}

function NavButton({ side, label, disabled, onClick }) {
  const Icon = side === 'left' ? ChevronLeftIcon : ChevronRightIcon;
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      // 1024px 미만: 메인 슬라이드 화살표와 같게 작게(36px)·반투명 흰색·가장자리에서 8px. 1024px 이상은 48px 흰색, 가장자리에서 16px
      className={`absolute top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full bg-white text-ink max-lg:bg-white/70 shadow-[0_2px_8px_rgba(59,42,32,0.12)] transition hover:bg-paper-strong focus-visible:outline-2 focus-visible:outline-brown disabled:cursor-default disabled:text-ink-soft/40 disabled:hover:bg-white lg:h-12 lg:w-12 ${
        side === 'left' ? 'left-2 lg:left-4' : 'right-2 lg:right-4'
      }`}
    >
      <Icon className="h-4 w-4 lg:h-5 lg:w-5" strokeWidth={2.2} />
    </button>
  );
}
