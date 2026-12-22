import { useMemo, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import { PencilIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import ComicSlider from '../components/main/ComicSlider.jsx';
import DiaryCalendar from '../components/diary/DiaryCalendar.jsx';
import DiarySlider from '../components/main/DiarySlider.jsx';
import EmotionDonut from '../components/main/EmotionDonut.jsx';
import FriendNewsList from '../components/main/FriendNewsList.jsx';
import TodayComment from '../components/main/TodayComment.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import useWriteDiary from '../hooks/useWriteDiary.js';
import { selectDiary } from '../store/diarySlice.js';
import { formatMonthDayWeekday, startOfWeek, todayKey } from '../utils/date.js';

const sectionTitle = 'font-serif text-[22px] font-bold text-ink xl:text-[24px]';

/**
 * 메인 화면 (/)
 * 넓은 화면(xl, 1280px 이상): 2열
 *   [나의 일기 슬라이드] [달력 + 오늘의 코멘트]   ← 슬라이드는 정사각형
 *   [한주 만화 슬라이드] [이달의 감정 + 친구 소식]   ← 감정 + 친구 목록 높이 = 만화 슬라이드 높이
 * 그보다 좁으면 1열로 쌓는다.
 */
export default function MainPage() {
  const navigate = useNavigate();
  const dispatch = useDispatch();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const selectedDate = useSelector((state) => state.diary.selectedDate);
  const [comicCreateOpen, setComicCreateOpen] = useState(false);
  const [comicCount, setComicCount] = useState(0); // 내 한주 만화 개수 (불러오기 전에는 0)
  // 달력에서 일기 있는 날을 누르면 나의 일기 슬라이드가 그 일기로 이동한다.
  // 그림 일기는 그림만 보여 주고(누르면 상세), 글로만 쓴 일기만 글 패널을 띄운다.
  const [diaryTextOpen, setDiaryTextOpen] = useState(false);
  const openDiaryText = (diary) => {
    dispatch(selectDiary(diary.id));
    setDiaryTextOpen(!diary.imageUrl);
  };
  const diaryWeeks = useMemo(() => {
    const weeks = new Map();
    for (const diary of diaries) {
      if (diary.status !== 'completed') continue;
      const monday = startOfWeek(diary.date);
      const week = weeks.get(monday) || { count: 0, latestDate: diary.date };
      week.count += 1;
      if (diary.date > week.latestDate) week.latestDate = diary.date;
      weeks.set(monday, week);
    }
    return [...weeks.entries()].sort(([a], [b]) => b.localeCompare(a));
  }, [diaries]);
  const selectedWeek = selectedDate ? diaryWeeks.find(([monday]) => monday === startOfWeek(selectedDate))?.[1] : null;
  const latestWeek = diaryWeeks[0]?.[1] ?? null;
  const comicDiaryCount = selectedWeek?.count ?? latestWeek?.count ?? 0;
  const comicInitialDate = selectedWeek?.count ? selectedDate : latestWeek?.latestDate ?? selectedDate;

  // 일기 쓰기 (미래 날짜·이미 쓴 날·그림 생성 횟수 확인 후 이동)
  const { write: handleWrite, checking: checkingQuota } = useWriteDiary(diaries);

  return (
    <MainLayout>
      {/* 나의 일기 목록을 불러오는 중·실패 안내 */}
      {!loaded && <DiaryLoadState compact status={status} error={error} onRetry={retry} />}
      <div className="grid gap-x-11 gap-y-12 xl:grid-cols-[minmax(0,1.43fr)_minmax(0,1fr)] xl:gap-y-14">
        {/* 나의 일기 */}
        <section aria-labelledby="my-diary-title" className="flex flex-col">
          <div className="mb-5 flex h-12 items-center gap-3">
            <h2 id="my-diary-title" className={`shrink-0 ${sectionTitle}`}>
              나의 일기
            </h2>
            {/* 달력·슬라이드에서 고른 날짜 (오늘의 코멘트도 이 날짜의 코멘트) */}
            <p className="mr-auto min-w-0 truncate font-serif text-[15px] text-ink sm:ml-2 sm:text-[16px] lg:text-[17px]">
              {formatMonthDayWeekday(selectedDate)}
            </p>
            <button
              type="button"
              onClick={() => handleWrite(todayKey())}
              disabled={checkingQuota}
              className="inline-flex h-12 shrink-0 items-center gap-2 rounded-full bg-brown px-5 text-[16px] font-semibold text-white shadow-[0_4px_12px_rgba(59,42,32,0.2)] transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
            >
              <PencilIcon className="h-[18px] w-[18px]" />
              {checkingQuota ? '확인 중…' : '일기 쓰기'}
            </button>
          </div>
          {/* 일기 그림은 정사각형(1:1) */}
          <DiarySlider
            onWrite={handleWrite}
            className="aspect-square"
            textOpen={diaryTextOpen}
            onTextClose={() => setDiaryTextOpen(false)}
          />
        </section>

        {/* 달력 + 오늘의 코멘트 */}
        <div className="flex flex-col gap-7 xl:gap-5">
          {/* xl: 달력이 남는 높이를 채워 → 오늘의 코멘트 아래 끝 = 왼쪽 정사각형 그림 아래 끝 */}
          <section aria-label="달력" className="xl:flex-1">
            <DiaryCalendar onWrite={handleWrite} onDiaryOpen={openDiaryText} headingId="calendar-title" />
          </section>
          <TodayComment />
        </div>

        {/* 한주 만화 */}
        <section aria-labelledby="comic-title" className="flex flex-col">
          <div className="mb-5 flex min-h-12 flex-wrap items-center gap-x-3 gap-y-2">
            <h2 id="comic-title" className={sectionTitle}>
              한주 만화
            </h2>
            {/* 만화가 하나라도 있을 때만 제목 옆에 버튼·안내 (없으면 상자 안에 같은 버튼이 있음) */}
            {comicCount > 0 && (
            <>
            <button
              type="button"
              onClick={() => setComicCreateOpen(true)}
              disabled={comicDiaryCount < 2}
              className="rounded-full bg-brown sm:ml-2 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-not-allowed disabled:opacity-45"
            >
              한주만화 그리기
            </button>
            <p className="text-sm text-ink-soft">
              {comicDiaryCount >= 2
                ? `${comicDiaryCount}개의 일기가 쌓였어요! 한주만화를 그려보세요!`
                : '한주만화는 일기를 2개 이상 작성해야 만들 수 있어요!'}
            </p>
            </>
            )}
            <button
              type="button"
              onClick={() => navigate('/mypage?tab=comics')}
              className="ml-auto rounded text-[16px] text-ink underline underline-offset-4 hover:text-ink-soft focus-visible:outline-2 focus-visible:outline-brown"
            >
              전체 보기
            </button>
          </div>
          <ComicSlider
            className="aspect-square"
            createOpen={comicCreateOpen}
            initialDate={comicInitialDate}
            onCreateClose={() => setComicCreateOpen(false)}
            diaryCount={comicDiaryCount}
            onCreateRequest={() => setComicCreateOpen(true)}
            onCountChange={setComicCount}
          />
        </section>

        {/* 이달의 감정 + 친구 소식 (xl: 둘을 합친 높이 = 왼쪽 한주 만화 높이, 친구 소식이 남는 높이를 채움) */}
        <div className="flex flex-col gap-12 xl:gap-6">
          {/* 이달의 감정: 달력·슬라이드에서 고른 날짜의 달 기준, 일기 수가 바뀌면 다시 불러옴 */}
          <section aria-labelledby="emotion-title">
            {/* 제목 줄 높이·간격을 옆의 "한주 만화" 제목 줄(48px + 아래 20px)과 같게 → 제목과 상자 위끝이 나란히 */}
            <div className="mb-5 flex h-12 items-center">
              <h2 id="emotion-title" className={sectionTitle}>
                이달의 감정
              </h2>
            </div>
            <EmotionDonut month={(selectedDate ?? todayKey()).slice(0, 7)} refreshKey={diaries.length} />
          </section>

          {/* 친구 소식 (친구의 일기 + 한주 만화 완성 + 친구 수락) */}
          <section aria-labelledby="friend-title" className="flex flex-col xl:flex-1">
            <div className="mb-5 flex h-12 items-center xl:mb-2 xl:h-9">
              <h2 id="friend-title" className={sectionTitle}>
                친구 소식
              </h2>
            </div>
            <FriendNewsList className="xl:flex-1" />
          </section>
        </div>
      </div>

      <ChatbotButton />
    </MainLayout>
  );
}
