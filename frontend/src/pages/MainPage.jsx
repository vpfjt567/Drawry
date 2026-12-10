import { useAlert } from '../components/AlertDialog.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import { PencilIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/main/ChatbotButton.jsx';
import ComicSlider from '../components/main/ComicSlider.jsx';
import DiaryCalendar from '../components/diary/DiaryCalendar.jsx';
import DiarySlider from '../components/main/DiarySlider.jsx';
import FriendDiaryList from '../components/main/FriendDiaryList.jsx';
import TodayComment from '../components/main/TodayComment.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import useWriteDiary from '../hooks/useWriteDiary.js';
import { todayKey } from '../utils/date.js';

const sectionTitle = 'font-serif text-[22px] font-bold text-ink xl:text-[24px]';

/**
 * 메인 화면 (/)
 * 넓은 화면(xl, 1280px 이상): 2열
 *   [나의 일기 슬라이드] [달력 + 오늘의 코멘트]   ← 슬라이드는 정사각형
 *   [한주 만화 슬라이드] [친구의 일기]             ← 친구 목록 높이 = 만화 슬라이드 높이
 * 그보다 좁으면 1열로 쌓는다.
 */
export default function MainPage() {
  const showAlert = useAlert();
  const { diaries, status, error, loaded, retry } = useMyDiaries();

  // 일기 쓰기 (미래 날짜·이미 쓴 날·그림 생성 횟수 확인 후 이동)
  const { write: handleWrite, checking: checkingQuota } = useWriteDiary(diaries);

  return (
    <MainLayout>
      {/* 나의 일기 목록을 불러오는 중·실패 안내 (한주 만화·친구의 일기는 아직 mock) */}
      {!loaded && <DiaryLoadState compact status={status} error={error} onRetry={retry} />}
      <div className="grid gap-x-11 gap-y-12 xl:grid-cols-[minmax(0,1.43fr)_minmax(0,1fr)] xl:gap-y-14">
        {/* 나의 일기 */}
        <section aria-labelledby="my-diary-title" className="flex flex-col">
          <div className="mb-5 flex h-12 items-center justify-between gap-3">
            <h2 id="my-diary-title" className={sectionTitle}>
              나의 일기
            </h2>
            <button
              type="button"
              onClick={() => handleWrite(todayKey())}
              disabled={checkingQuota}
              className="inline-flex h-12 items-center gap-2 rounded-full bg-brown px-5 text-[16px] font-semibold text-white shadow-[0_4px_12px_rgba(59,42,32,0.2)] transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
            >
              <PencilIcon className="h-[18px] w-[18px]" />
              {checkingQuota ? '확인 중…' : '일기 쓰기'}
            </button>
          </div>
          {/* 일기 그림은 정사각형(1:1) */}
          <DiarySlider onWrite={handleWrite} className="aspect-square" />
        </section>

        {/* 달력 + 오늘의 코멘트 */}
        <div className="flex flex-col gap-7">
          {/* xl: 달력이 남는 높이를 채워 → 오늘의 코멘트 아래 끝 = 왼쪽 정사각형 그림 아래 끝 */}
          <section aria-label="달력" className="xl:flex-1">
            <DiaryCalendar onWrite={handleWrite} headingId="calendar-title" />
          </section>
          <TodayComment />
        </div>

        {/* 한주 만화 */}
        <section aria-labelledby="comic-title" className="flex flex-col">
          <div className="mb-5 flex h-12 items-center justify-between">
            <h2 id="comic-title" className={sectionTitle}>
              한주 만화
            </h2>
            {/* 한주 만화 전체 페이지가 생기면 그 페이지로 이동 */}
            <button
              type="button"
              onClick={() => showAlert({ title: '준비 중이에요', message: '한주 만화 전체 보기는 곧 만나볼 수 있어요.' })}
              className="rounded text-[16px] text-ink underline underline-offset-4 hover:text-ink-soft focus-visible:outline-2 focus-visible:outline-brown"
            >
              전체 보기
            </button>
          </div>
          <ComicSlider className="aspect-[757/531]" />
        </section>

        {/* 친구의 일기 */}
        <section aria-labelledby="friend-title" className="flex flex-col">
          <div className="mb-5 flex h-12 items-center">
            <h2 id="friend-title" className={sectionTitle}>
              친구의 일기
            </h2>
          </div>
          <FriendDiaryList className="xl:flex-1" />
        </section>
      </div>

      <ChatbotButton />
    </MainLayout>
  );
}
