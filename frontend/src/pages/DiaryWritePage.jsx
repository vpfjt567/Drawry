import { Link, useSearchParams } from 'react-router-dom';
import MainLayout from '../components/layout/MainLayout.jsx';
import { formatFullDate, isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/**
 * 일기 쓰기 (/diary/new?date=YYYY-MM-DD)
 * 지금은 자리만 만들어 둔 화면. 작성 화면 시안이 나오면 구현한다.
 */
export default function DiaryWritePage() {
  const [searchParams] = useSearchParams();
  const requested = searchParams.get('date');
  const date = isValidDateKey(requested) ? requested : todayKey();
  const future = isFuture(date);

  return (
    <MainLayout>
      <section
        aria-labelledby="write-title"
        className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center sm:px-10"
      >
        <p className="text-[15px] text-ink-soft">{formatFullDate(date)}</p>
        <h1 id="write-title" className="mt-2 font-serif text-[28px] font-bold text-ink">
          {future ? '아직 쓸 수 없는 날이에요' : '일기 쓰기'}
        </h1>
        <p className="mt-4 text-[16px] leading-[1.7] text-ink-soft">
          {future ? '오늘이나 지난 날짜를 선택해 주세요.' : '일기 작성 화면은 준비 중이에요.'}
        </p>
        <Link
          to="/"
          className="mt-8 inline-flex h-12 items-center rounded-full bg-brown px-6 text-[16px] font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
        >
          메인으로 돌아가기
        </Link>
      </section>
    </MainLayout>
  );
}
