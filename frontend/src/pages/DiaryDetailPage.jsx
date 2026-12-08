import { Link, Navigate, useParams } from 'react-router-dom';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { formatFullDate } from '../utils/date.js';

/**
 * 일기 상세 (/diary/:diaryId)
 * 지금은 자리만 만들어 둔 화면. 상세 화면 시안이 나오면 구현한다.
 * 없는 일기면 메인으로.
 */
export default function DiaryDetailPage() {
  const { diaryId } = useParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const diary = diaries.find((item) => item.id === diaryId);

  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }
  if (!diary) return <Navigate to="/" replace />;

  return (
    <MainLayout>
      <section
        aria-labelledby="detail-title"
        className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center sm:px-10"
      >
        <p className="text-[15px] text-ink-soft">{formatFullDate(diary.date)}</p>
        <h1 id="detail-title" className="mt-2 font-serif text-[28px] font-bold text-ink">
          {diary.title}
        </h1>
        <p className="mt-4 text-[16px] leading-[1.7] text-ink-soft">일기 상세 화면은 준비 중이에요.</p>
        <div className="mt-8 flex justify-center gap-3">
          <Link
            to="/"
            className="inline-flex h-12 items-center rounded-full border-[1.5px] border-brown px-6 text-[16px] text-ink transition hover:bg-brown/5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
          >
            메인으로
          </Link>
          <Link
            to={`/diary/${diary.id}/edit`}
            className="inline-flex h-12 items-center rounded-full bg-brown px-6 text-[16px] font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
          >
            수정하기
          </Link>
        </div>
      </section>
    </MainLayout>
  );
}
