import { useCallback, useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { listFriends } from '../api/friendApi.js';
import FriendComicTab from '../components/comic/FriendComicTab.jsx';
import DiaryCalendar from '../components/diary/DiaryCalendar.jsx';
import FriendMenu from '../components/friend/FriendMenu.jsx';
import useFriendsChanged from '../hooks/useFriendsChanged.js';
import { useFriendReturnPath } from '../hooks/useReturnTo.js';
import { ChevronLeftIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import ProfileCard from '../components/profile/ProfileCard.jsx';
import ProfileTabs, { ProfileTabPanel } from '../components/profile/ProfileTabs.jsx';

const TABS = [
  { id: 'diary', label: '일기' },
  { id: 'comics', label: '한주 만화' },
];

/**
 * 친구 마이페이지 (/friends/:friendId, 한주 만화 탭은 ?tab=comics)
 * < 친구 목록 (팝업에서 왔을 때) 또는 < 메인, < 마이페이지
 * [닉네임                   ✓ 친구 ▾]  ← 누르면 "친구 삭제"
 * [일기 | 한주 만화]
 * 일기: 친구의 공개 일기 달력 (보기 전용). 일기를 누르면 친구 일기 상세로
 * 한주 만화: 친구가 공개한 한주 만화 (GET /friends/{id}/weekly-comics), 누르면 한주 만화 팝업
 * 친구 이름은 GET /friends 목록에서 찾는다 (친구가 아니면 "친구가 아니에요")
 */
export default function FriendProfilePage() {
  const { friendId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const backTo = useFriendReturnPath(); // 연 곳 (메인 또는 마이페이지)
  // 친구 관리 팝업의 친구 목록에서 왔으면 돌아가서 팝업을 다시 연다 (layout/SideMenu.jsx)
  const fromFriendList = Boolean(location.state?.backToFriendList);
  const backState = fromFriendList ? { reopenFriendList: true } : null;
  // 팝업에서 왔으면 "< 친구 목록", 메인 친구 소식에서 왔으면 "< 메인", 그 밖에는 "< 마이페이지"
  const backLabel = fromFriendList ? '친구 목록' : backTo.split('?')[0] === '/' ? '메인' : '마이페이지';
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get('tab') === 'comics' ? 'comics' : 'diary';
  const [state, setState] = useState({ status: 'loading', friend: null }); // loading | done | notFound | error

  const load = useCallback(() => {
    setState({ status: 'loading', friend: null });
    listFriends()
      .then((friends) => {
        const friend = friends.find((item) => item.user.id === friendId);
        setState(friend ? { status: 'done', friend } : { status: 'notFound', friend: null });
      })
      .catch((error) => {
        console.error('[Drewary] 친구 정보 실패', error);
        setState({ status: 'error', friend: null });
      });
  }, [friendId]);
  useEffect(load, [load]);
  // 친구 관리 팝업에서 이 친구를 삭제하면 "친구가 아니에요"로 바꾼다 (다른 친구를 삭제했으면 화면은 그대로)
  useFriendsChanged(() => {
    listFriends()
      .then((friends) => {
        if (!friends.some((item) => item.user.id === friendId)) setState({ status: 'notFound', friend: null });
      })
      .catch((error) => console.error('[Drewary] 친구 정보 실패', error));
  });

  return (
    <MainLayout>
      <div className="mx-auto max-w-[820px]">
        <Link
          to={backTo}
          state={backState}
          className="-ml-2 mb-5 inline-flex h-10 items-center gap-2 rounded-full px-2 text-[16px] text-ink-soft transition hover:text-ink focus-visible:outline-2 focus-visible:outline-brown lg:mb-6 lg:text-[17px]"
        >
          <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          {backLabel}
        </Link>

        {state.status === 'done' ? (
          <>
            <ProfileCard
              name={state.friend.user.siteName || '닉네임 설정 전'}
              trailing={
                <FriendMenu
                  key={friendId}
                  friendId={friendId}
                  name={state.friend.user.siteName || '이 친구'}
                  // 친구가 아니면 이 화면을 볼 수 없으므로 들어온 곳(메인·마이페이지)으로 돌아간다
                  onRemoved={() => navigate(backTo, { replace: true, state: backState })}
                />
              }
            />

            <div className="mt-10">
              <ProfileTabs
                tabs={TABS}
                value={tab}
                idPrefix="friend"
                // state를 같이 넘겨야 탭을 바꿔도 들어온 곳("< 메인")을 잊지 않는다
                onChange={(id) => setSearchParams(id === 'diary' ? {} : { tab: id }, { replace: true, state: location.state })}
              />
              {tab === 'diary' ? (
                <ProfileTabPanel id="diary" idPrefix="friend">
                  <DiaryCalendar size="large" friendId={friendId} headingId="friend-calendar-title" />
                </ProfileTabPanel>
              ) : (
                <ProfileTabPanel id="comics" idPrefix="friend">
                  <FriendComicTab friendId={friendId} />
                </ProfileTabPanel>
              )}
            </div>
          </>
        ) : (
          <div
            role={state.status === 'loading' ? 'status' : 'alert'}
            className="flex flex-col items-center gap-4 rounded-[20px] border border-line bg-card px-6 py-16 text-center"
          >
            {state.status === 'loading' && <p className="text-[16px] text-ink-soft">친구 정보를 불러오는 중…</p>}
            {state.status === 'notFound' && (
              <>
                <p className="text-[16px] text-ink">친구가 아니거나 찾을 수 없는 사용자예요.</p>
                <Link to={backTo} state={backState} className="text-[15px] text-ink underline underline-offset-4">
                  돌아가기
                </Link>
              </>
            )}
            {state.status === 'error' && (
              <>
                <p className="text-[16px] text-accent">친구 정보를 불러오지 못했어요.</p>
                <button
                  type="button"
                  onClick={load}
                  className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
                >
                  다시 시도
                </button>
              </>
            )}
          </div>
        )}
      </div>
      <ChatbotButton />
    </MainLayout>
  );
}
