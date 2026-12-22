import { useState } from 'react';
import { Link } from 'react-router-dom';
import { isLargeFont, toCssFontFamily } from '../../api/fontApi.js';
import { ChevronLeftIcon, ImageIcon, LockIcon } from '../icons.jsx';
import { formatFullDate, fromDateKey, WEEKDAYS } from '../../utils/date.js';
import FadeImage from '../FadeImage.jsx';
import { useAlert } from '../AlertDialog.jsx';

export const detailPillClass =
  'inline-flex h-11 items-center gap-2 rounded-full border border-line bg-card px-4 text-[15px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:px-5 sm:text-[16px]';

export default function DiaryDetailContent({
  diary,
  backTo = '/',
  backLabel = '메인으로 돌아가기',
  headerActions = null,
  showPrivateStatus = true,
  showAiReview = true,
}) {
  const showAlert = useAlert();
  const [savingImage, setSavingImage] = useState(false);
  const weekday = WEEKDAYS[fromDateKey(diary.date).getDay()];
  const isPrivate = diary.visibility === false;
  const fontFamily = diary.fontFamily ? toCssFontFamily(diary.fontFamily) : null;
  const largeFont = diary.fontFamily ? isLargeFont(diary.fontFamily) : false; // 나눔펜처럼 작게 보이는 글씨체는 크게

  async function saveDiaryImage() {
    if (!diary.imageUrl || savingImage) return;
    setSavingImage(true);
    try {
      const response = await fetch(diary.imageUrl);
      if (!response.ok) throw new Error('Image download failed');
      const image = await response.blob();
      if (!image.type.startsWith('image/')) throw new Error('Invalid image response');
      const extension = ({ 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif', 'image/avif': 'avif' })[image.type] || 'jpg';
      const imageUrl = URL.createObjectURL(image);
      const link = document.createElement('a');
      link.href = imageUrl;
      link.download = `drawry-${diary.date || diary.id}.${extension}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(imageUrl), 1000);
      showAlert({ title: '그림 저장 완료!', message: '그림 다운로드를 시작했어요. 기기의 다운로드 목록을 확인해 주세요.' });
    } catch {
      showAlert({ title: '그림을 저장하지 못했어요', message: '그림을 불러올 수 없어요. 잠시 후 다시 시도해 주세요.' });
    } finally {
      setSavingImage(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-[820px]">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 lg:mb-8">
        <div className="flex items-center gap-2 sm:gap-3">
          <Link
            to={backTo}
            aria-label={backLabel}
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </Link>
          <p className="text-[16px] text-ink-soft sm:text-[18px]">
            {formatFullDate(diary.date)} {weekday}요일
          </p>
        </div>
        {headerActions && <div className="ml-auto flex gap-2.5">{headerActions}</div>}
      </div>

      <article
        aria-labelledby="detail-title"
        className="rounded-[20px] border border-line bg-card px-5 py-8 sm:px-12 sm:py-11"
      >
        <div className="flex items-start justify-between gap-4">
          <h1
            id="detail-title"
            style={fontFamily ? { fontFamily } : undefined}
            className={`min-w-0 break-keep font-serif font-bold leading-snug text-ink ${largeFont ? 'text-[36px] sm:text-[42px]' : 'text-[28px] sm:text-[34px]'}`}
          >
            {diary.title || formatFullDate(diary.date)}
          </h1>
          {showPrivateStatus && isPrivate && (
            <span className="mt-1.5 inline-flex shrink-0 items-center gap-1.5 rounded-full bg-slide px-3.5 py-1.5 text-[14px] text-ink-soft sm:mt-2.5 sm:text-[15px]">
              <LockIcon className="h-4 w-4" />
              친구 비공개
            </span>
          )}
        </div>

        {/* 순서: 제목 → 그림 → 일기글. 텍스트 일기(그림 없음)는 그림 영역 없이 제목 바로 아래에 일기글 */}
        {diary.hasImage !== false && (
          <div className="mt-6 aspect-square sm:mt-8 overflow-hidden rounded-xl bg-slide">
            {diary.imageUrl ? (
              <FadeImage
                src={diary.imageUrl}
                alt={`${diary.title || '일기'} 그림`}
                className="h-full w-full object-cover"
                draggable={false}
              />
            ) : (
              <p className="flex h-full items-center justify-center px-6 text-center text-[16px] text-ink-soft">
                그림을 불러오지 못했어요.
              </p>
            )}
          </div>
        )}

        <p
          // 텍스트 일기는 그림 영역이 없어서, 공책 줄을 최소 8줄까지 그어 빈 곳을 채운다 (그림 일기는 기본 4줄)
          style={{
            ...(fontFamily ? { fontFamily } : {}),
            ...(diary.hasImage === false ? { minHeight: 'calc(var(--line) * 8)' } : {}),
          }}
          className={`ruled-lines whitespace-pre-wrap break-words font-serif text-dark ${diary.hasImage === false ? 'mt-6 sm:mt-8' : 'mt-8'} ${largeFont ? 'text-[24px] sm:text-[27px]' : 'text-[17px] sm:text-[19px]'}`}
        >
          {diary.content}
        </p>

        {showAiReview && (
          <section
            aria-labelledby="detail-comment-title"
            className="mt-9 flex gap-4 rounded-2xl bg-[#F6F0E8] px-5 py-6 sm:px-6"
          >
            {/* 일기 감정에 맞는 드로리 표정 (public/img/drori/{감정}.svg, 분석 전이면 평온). 흰 동그라미 없이 그림만 */}
            <img
              src={`/img/drori/${diary.emotionCategory ?? 'calm'}.svg`}
              alt={diary.emotion ? `감정: ${diary.emotion}` : ''}
              className="h-[76px] w-[76px] shrink-0 object-contain sm:h-24 sm:w-24"
              draggable={false}
            />
            <div className="min-w-0">
              <h2 id="detail-comment-title" className="text-[15px] font-bold text-brown sm:text-[16px]">
                오늘의 코멘트
              </h2>
              <p className="mt-1.5 text-[15px] leading-[1.75] text-dark sm:text-[16px]">
                {diary.comment || '오늘 이야기 잘 읽었어. 들려줘서 고마워!'}
              </p>
            </div>
          </section>
        )}

        {/* 나의 일기에 저장된 그림이 있을 때만 다운로드 버튼을 표시한다. */}
        {showAiReview && diary.hasImage !== false && diary.imageUrl && (
          <div className="mt-4 flex justify-end">
            <button type="button" onClick={saveDiaryImage} disabled={savingImage} className={`${detailPillClass} text-ink hover:border-ink-soft disabled:opacity-60`}>
              <ImageIcon className="h-[18px] w-[18px]" />
              {savingImage ? '저장 중…' : '그림 저장하기'}
            </button>
          </div>
        )}
      </article>
    </div>
  );
}
