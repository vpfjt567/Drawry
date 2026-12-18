import { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { getDiaryImageUsage } from '../api/diaryApi.js';
import { listFriends } from '../api/friendApi.js';
import WeeklyComicTab from '../components/comic/WeeklyComicTab.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import { ChevronLeftIcon, SettingsIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import DiaryCalendar from '../components/diary/DiaryCalendar.jsx';
import ProfileCard from '../components/profile/ProfileCard.jsx';
import ProfileTabs, { ProfileTabPanel } from '../components/profile/ProfileTabs.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import useWriteDiary from '../hooks/useWriteDiary.js';
import { selectDisplayName } from '../store/authSlice.js';

const TABS = [
  { id: 'diary', label: '나의 일기' },
  { id: 'comics', label: '한주 만화' },
];

/**
 * 나의 마이페이지 (/mypage, 한주 만화 탭은 /mypage?tab=comics)
 * [이름] [계정 설정]          [친구 수 | 토큰(남은 그림 생성 횟수)]
 * [나의 일기 | 한주 만화]
 * 나의 일기: 메인과 같은 달력(크게) / 한주 만화: 한주 만화 3열 모아 보기
 * 친구 마이페이지도 ProfileCard·ProfileTabs·DiaryCalendar·ComicGrid를 같이 쓴다.
 */
export default function MyPage() {
  const navigate = useNavigate();
  const name = useSelector(selectDisplayName);
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const { write } = useWriteDiary(diaries);
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get('tab') === 'comics' ? 'comics' : 'diary';
  const [friendCount, setFriendCount] = useState(null);
  const [tokens, setTokens] = useState(null); // 오늘 남은 그림 생성 횟수

  useEffect(() => {
    let ignore = false;
    listFriends()
      .then((friends) => !ignore && setFriendCount(friends.length))
      .catch((err) => console.error('[Drewary] 친구 수를 불러오지 못했어요', err));
    getDiaryImageUsage()
      .then((usage) => !ignore && setTokens(usage.remaining))
      .catch((err) => console.error('[Drewary] 그림 생성 횟수를 불러오지 못했어요', err));
    return () => {
      ignore = true;
    };
  }, []);

  return (
    <MainLayout>
      <div className="mx-auto max-w-[820px]">
        {/* 메인으로 돌아가기 (친구 마이페이지의 "< 친구 목록"과 같은 모양) */}
        <Link
          to="/"
          className="-ml-2 mb-5 inline-flex h-10 items-center gap-2 rounded-full px-2 text-[16px] text-ink-soft transition hover:text-ink focus-visible:outline-2 focus-visible:outline-brown lg:mb-6 lg:text-[17px]"
        >
          <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          메인
        </Link>
        <ProfileCard
          name={name}
          action={
            <Link
              to="/mypage/settings"
              className="inline-flex h-10 items-center gap-1.5 rounded-full border border-line bg-white px-4 text-[15px] text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
            >
              <SettingsIcon className="h-[18px] w-[18px]" />
              계정 설정
            </Link>
          }
          stats={[
            // 누르면 친구 목록 (/mypage/friends)
            { label: '친구', value: friendCount ?? '–', onClick: () => navigate('/mypage/friends') },
            { label: '토큰', value: tokens ?? '–' },
          ]}
        />

        <div className="mt-10">
          <ProfileTabs
            tabs={TABS}
            value={tab}
            idPrefix="mypage"
            onChange={(id) => setSearchParams(id === 'diary' ? {} : { tab: id }, { replace: true })}
          />
          {tab === 'diary' ? (
            <ProfileTabPanel id="diary" idPrefix="mypage">
              {!loaded && <DiaryLoadState compact status={status} error={error} onRetry={retry} />}
              <DiaryCalendar size="large" onWrite={write} headingId="mypage-calendar-title" />
            </ProfileTabPanel>
          ) : (
            <ProfileTabPanel id="comics" idPrefix="mypage">
              <WeeklyComicTab />
            </ProfileTabPanel>
          )}
        </div>
      </div>
      <ChatbotButton />
    </MainLayout>
  );
}
