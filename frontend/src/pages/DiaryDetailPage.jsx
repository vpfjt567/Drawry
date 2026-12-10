import { useState } from 'react';
import { useDispatch } from 'react-redux';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import { ChevronLeftIcon, LockIcon, PencilIcon, TrashIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/main/ChatbotButton.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import useReturnTo from '../hooks/useReturnTo.js';
import { removeDiary } from '../store/diarySlice.js';
import { formatFullDate, fromDateKey, WEEKDAYS } from '../utils/date.js';

const pillClass =
  'inline-flex h-11 items-center gap-2 rounded-full border border-line bg-card px-4 text-[15px] transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown sm:px-5 sm:text-[16px]';

/**
 * 일기 상세 (/diary/:diaryId)
 * [<] 날짜                          [수정하기] [삭제하기]
 * ┌ 제목                      (친구 비공개) ┐
 * │ 본문 (공책 줄)                          │
 * │ 그림 (정사각형)                         │
 * │ 오늘의 코멘트                           │
 * └─────────────────────────────────────────┘
 * 없는 일기면 메인으로.
 */
export default function DiaryDetailPage() {
  const { diaryId } = useParams();
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const back = useReturnTo(); // 연 화면(메인·마이페이지)으로 돌아가기
  const showAlert = useAlert();
  const confirm = useConfirm();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const diary = diaries.find((item) => item.id === diaryId);
  const [deleting, setDeleting] = useState(false);

  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }
  // 삭제 직후에는 이전 화면으로 이동 중이므로 다시 이동하지 않는다
  if (!diary) return deleting ? null : <Navigate to={back.returnTo} replace />;

  async function handleDelete() {
    if (deleting) return;
    const ok = await confirm({
      title: '일기를 삭제할까요?',
      message: '삭제한 일기와 그림은 되돌릴 수 없어요.',
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!ok) return;
    setDeleting(true);
    try {
      await dispatch(removeDiary(diary.id)).unwrap();
      navigate(back.returnTo, { replace: true });
    } catch (deleteError) {
      console.error('[Drewary] 일기 삭제 실패', deleteError);
      showAlert({ title: '삭제하지 못했어요', message: deleteError?.message || '잠시 후 다시 시도해 주세요.' });
      setDeleting(false);
    }
  }

  const weekday = WEEKDAYS[fromDateKey(diary.date).getDay()];
  const isPrivate = diary.visibility === false; // visibility false = 친구 비공개

  return (
    <MainLayout>
      <div className="mx-auto w-full max-w-[768px]">
        {/* 머리: 뒤로 + 날짜 / 수정하기·삭제하기 */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 lg:mb-8">
          <div className="flex items-center gap-2 sm:gap-3">
            <Link
              to={back.returnTo}
              aria-label={back.label}
              className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
            >
              <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
            </Link>
            <p className="text-[16px] text-ink-soft sm:text-[18px]">
              {formatFullDate(diary.date)} {weekday}요일
            </p>
          </div>
          <div className="ml-auto flex gap-2.5">
            <Link to={`/diary/${diary.id}/edit`} state={back.state} className={`${pillClass} text-ink hover:border-ink-soft`}>
              <PencilIcon className="h-[18px] w-[18px]" />
              수정하기
            </Link>
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className={`${pillClass} text-accent hover:border-accent/50 disabled:cursor-wait disabled:opacity-60`}
            >
              <TrashIcon className="h-[18px] w-[18px]" />
              {deleting ? '삭제 중…' : '삭제하기'}
            </button>
          </div>
        </div>

        <article
          aria-labelledby="detail-title"
          className="rounded-[20px] border border-line bg-card px-5 py-8 sm:px-10 sm:py-10 lg:px-[52px] lg:py-[52px]"
        >
          {/* 제목 + 친구 비공개 라벨 (비공개일 때만) */}
          <div className="flex items-start justify-between gap-4">
            <h1 id="detail-title" className="min-w-0 break-keep font-serif text-[28px] font-bold leading-snug text-ink sm:text-[34px]">
              {diary.title || formatFullDate(diary.date)}
            </h1>
            {isPrivate && (
              <span className="mt-1.5 inline-flex shrink-0 items-center gap-1.5 rounded-full bg-slide px-3.5 py-1.5 text-[14px] text-ink-soft sm:mt-2.5 sm:text-[15px]">
                <LockIcon className="h-4 w-4" />
                친구 비공개
              </span>
            )}
          </div>

          {/* 본문: 글자 줄마다 공책 줄이 맞춰지고, 짧으면 빈 줄로 4줄까지 채운다 */}
          <p className="ruled-lines mt-6 whitespace-pre-wrap break-words font-serif text-[17px] text-dark sm:mt-8 sm:text-[19px]">
            {diary.content}
          </p>

          {/* 그림 */}
          <div className="mt-8 aspect-square overflow-hidden rounded-xl bg-slide">
            {diary.imageUrl ? (
              <img
                src={diary.imageUrl}
                alt={`${diary.title || '일기'} 그림`}
                className="h-full w-full object-cover"
                draggable={false}
              />
            ) : (
              <p className="flex h-full items-center justify-center px-6 text-center text-[16px] text-ink-soft">
                아직 그림이 없어요.
              </p>
            )}
          </div>

          {/* 오늘의 코멘트 */}
          <section
            aria-labelledby="detail-comment-title"
            className="mt-9 flex gap-4 rounded-2xl bg-[#F6F0E8] px-5 py-6 sm:px-6"
          >
            <img
              src="/img/drewary-symbol.png"
              alt=""
              className="h-12 w-12 shrink-0 rounded-full border border-line bg-white object-contain p-1.5"
            />
            <div className="min-w-0">
              <h2 id="detail-comment-title" className="text-[15px] font-bold text-brown sm:text-[16px]">
                오늘의 코멘트
              </h2>
              <p className="mt-1.5 text-[15px] leading-[1.75] text-dark sm:text-[16px]">
                {diary.comment || 'AI 코멘트는 곧 만나볼 수 있어요.'}
              </p>
            </div>
          </section>
        </article>
      </div>

      <ChatbotButton />
    </MainLayout>
  );
}
