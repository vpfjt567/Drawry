import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { NavLink, useLocation, useMatch } from 'react-router-dom';
import { listFriendRequests } from '../../api/friendApi.js';
import { signOut } from '../../api/supabaseClient.js';
import { selectDisplayName, selectEmail } from '../../store/authSlice.js';
import { useAlert } from '../AlertDialog.jsx';
import FriendAddModal from '../friend/FriendAddModal.jsx';
import { OPEN_FRIEND_ADD_EVENT } from '../main/FriendNewsList.jsx';
import RequestBadge from '../friend/RequestBadge.jsx';
import { ChevronLeftIcon, ChevronRightIcon, LogoutIcon, UserIcon, UserPlusIcon } from '../icons.jsx';

// 모바일·태블릿(1024px 미만): 하단 고정 바의 탭(아이콘 위, 글자 아래) / 1024px 이상: 오른쪽 메뉴의 한 줄
const itemClass =
  'press flex w-full flex-col items-center gap-1 rounded-lg px-2 py-1.5 text-[12px] text-ink transition hover:bg-slide/60 focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-60 lg:w-auto lg:flex-row lg:gap-5 lg:py-2 lg:text-[17px]';

// 1024px 이상에서 접은 상태: 아이콘만 가운데, 글자는 마우스를 올리면 왼쪽 말풍선으로
// itemClass의 lg:w-auto·lg:py-2와 부딪히지 않도록 !(우선 적용)를 붙인다 → 항상 44×44 정사각형
const collapsedItemClass = 'group relative lg:h-11! lg:w-11! lg:justify-center lg:px-0! lg:py-0!';
// 말풍선은 마우스를 올릴 때만 0.15초 동안 나타나고, 그 밖에는 바로 숨는다(duration-0).
// 펼친 상태에서 접는 순간 글자가 말풍선으로 바뀌며 서서히 사라지는 잔상이 보이지 않게 하려는 것.
const tooltipClass =
  'lg:pointer-events-none lg:absolute lg:right-full lg:top-1/2 lg:mr-3 lg:-translate-y-1/2 lg:whitespace-nowrap lg:rounded-md lg:bg-ink lg:px-2.5 lg:py-1 lg:text-[13px] lg:font-normal lg:text-white lg:opacity-0 lg:shadow-md lg:transition-opacity lg:duration-0 lg:group-hover:opacity-100 lg:group-hover:duration-150 lg:group-focus-visible:opacity-100 lg:group-focus-visible:duration-150';

const COLLAPSED_KEY = 'drewary:side_menu_collapsed';

/** 접힘 상태를 브라우저에 기억 (새로고침·페이지 이동 후에도 유지). 저장소를 못 쓰면 펼친 상태 */
function useCollapsed() {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(COLLAPSED_KEY) === '1';
    } catch {
      return false;
    }
  });
  function toggle() {
    setCollapsed((current) => {
      const next = !current;
      try {
        window.localStorage.setItem(COLLAPSED_KEY, next ? '1' : '0');
      } catch {
        // 저장 실패는 무시 (이번 화면에서만 적용)
      }
      return next;
    });
  }
  return [collapsed, toggle];
}

/**
 * 오른쪽 메뉴 (모바일·태블릿에서는 화면 아래 고정 바, 닉네임·이메일은 숨김)
 * 1024px 이상: 맨 위 버튼으로 접기/펼치기. 접으면 폭 76px에 아이콘만 (닉네임은 첫 글자 동그라미)
 */
export default function SideMenu() {
  const [collapsed, toggleCollapsed] = useCollapsed();
  const showAlert = useAlert();
  const displayName = useSelector(selectDisplayName);
  const email = useSelector(selectEmail);
  const onFriendPage = Boolean(useMatch('/friends/:friendId'));
  const [signingOut, setSigningOut] = useState(false);
  const [friendOpen, setFriendOpen] = useState(false);
  const [requestCount, setRequestCount] = useReceivedRequestCount(friendOpen);

  // 다른 화면(친구 소식의 "친구 추가하기" 등)에서 친구 추가 팝업을 열 수 있게
  useEffect(() => {
    const open = () => setFriendOpen(true);
    window.addEventListener(OPEN_FRIEND_ADD_EVENT, open);
    return () => window.removeEventListener(OPEN_FRIEND_ADD_EVENT, open);
  }, []);

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await signOut(); // AuthListener가 SIGNED_OUT을 받아 /login 으로 보낸다
    } catch (error) {
      console.error('[Drewary] 로그아웃 실패', error);
      showAlert({ title: '로그아웃하지 못했어요', message: '잠시 후 다시 시도해 주세요.' });
      setSigningOut(false);
    }
  }

  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-40 border-t border-line bg-side pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(59,42,32,0.06)] lg:static lg:z-auto lg:shrink-0 lg:border-l lg:border-t-0 lg:pb-0 lg:shadow-none lg:transition-[width] lg:duration-200 lg:ease-out ${
        collapsed ? 'lg:w-[76px]' : 'lg:w-[268px]'
      }`}
    >
      <nav
        id="side-menu"
        aria-label="사용자 메뉴"
        className={`px-2 py-1.5 sm:px-8 lg:sticky lg:top-0 lg:py-0 lg:pt-4 ${collapsed ? 'lg:px-3' : 'lg:px-[34px]'}`}
      >
        {/* 접기/펼치기 버튼 (1024px 이상에서만) */}
        <div className={`mb-[14px] hidden h-10 lg:flex ${collapsed ? 'justify-center' : 'justify-end'}`}>
          <button
            type="button"
            onClick={toggleCollapsed}
            aria-expanded={!collapsed}
            aria-controls="side-menu"
            aria-label={collapsed ? '메뉴 펼치기' : '메뉴 접기'}
            title={collapsed ? '메뉴 펼치기' : '메뉴 접기'}
            className={`flex h-10 w-10 items-center justify-center rounded-full text-ink-soft transition hover:bg-slide hover:text-ink focus-visible:outline-2 focus-visible:outline-brown ${
              collapsed ? '' : '-mr-2'
            }`}
          >
            {collapsed ? (
              <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
            ) : (
              <ChevronRightIcon className="h-5 w-5" strokeWidth={2.2} />
            )}
          </button>
        </div>

        {/* 접었을 때: 닉네임 첫 글자 동그라미 (마우스를 올리면 닉네임·이메일) */}
        {collapsed && (
          <div className="mb-6 hidden justify-center border-b border-line pb-6 lg:flex">
            <span
              title={email ? `${displayName}님\n${email}` : `${displayName}님`}
              className="flex h-11 w-11 items-center justify-center rounded-full bg-slide font-serif text-[18px] font-bold text-ink"
            >
              {displayName?.charAt(0) || '?'}
            </span>
          </div>
        )}
        {/* 내 닉네임·이메일: 오른쪽 메뉴 위쪽. 모바일·태블릿 하단 바에서는 숨김 */}
        {/* 1줄: "닉네임님"  2줄: 가입한 이메일
            닉네임이 길면 닉네임만 말줄임(…)으로 줄이고 "님"은 항상 보이게 한다.
            CSS로만 잘리므로 스크린리더는 전체 닉네임을 읽고, 마우스를 올리면 title로 전체가 보인다. */}
        <div className={`mb-6 hidden border-b border-line px-2 pb-6 text-[18px] text-ink ${collapsed ? '' : 'lg:block'}`}>
          <p className="flex min-w-0 whitespace-nowrap">
            <span className="min-w-0 truncate font-bold" title={displayName}>
              {displayName}
            </span>
            <span className="shrink-0 text-ink-soft">님</span>
          </p>
          {/* 가입한 이메일. 소셜 제공자가 이메일을 주지 않았으면 줄 자체를 숨긴다. 길면 말줄임 */}
          {email && (
            <p className="mt-1 truncate text-[14px] text-ink-soft" title={email}>
              {email}
            </p>
          )}
        </div>
        <ul className={`grid grid-cols-3 gap-1 lg:flex lg:flex-col ${collapsed ? 'lg:items-center lg:gap-4' : 'lg:gap-5'}`}>
          <li>
            <button
              type="button"
              className={`${itemClass} ${collapsed ? collapsedItemClass : ''}`}
              aria-haspopup="dialog"
              onClick={() => setFriendOpen(true)}
              aria-label={requestCount > 0 ? `친구 추가, 받은 친구 요청 ${requestCount}개` : undefined}
            >
              {/* 모바일·태블릿 하단 바: 아이콘 오른쪽 위에 숫자 */}
              <span className="relative">
                <UserPlusIcon />
                {requestCount > 0 && (
                  <RequestBadge
                    count={requestCount}
                    className={`absolute -top-1 left-2.5 inline-flex ${collapsed ? '' : 'lg:hidden'}`}
                  />
                )}
              </span>
              <span className={collapsed ? tooltipClass : ''}>친구 추가</span>
              {/* 1024px 이상 펼친 메뉴: 글자 옆에 숫자 (접으면 아이콘 위 숫자) */}
              {requestCount > 0 && !collapsed && <RequestBadge count={requestCount} className="hidden lg:-ml-1.5 lg:inline-flex" />}
            </button>
          </li>
          <li>
            {/* 지금 마이페이지면 배경색으로 선택 표시 */}
            <NavLink
              to="/mypage"
              // 친구 마이페이지(/friends/:id)도 마이페이지 › 친구 목록에서 들어가므로 같이 표시
              // 지금 페이지 표시: 1024px 이상 오른쪽 메뉴는 배경 없이 굵은 글씨만 (1024px 미만 하단 바는 배경색)
              className={({ isActive }) =>
                `${itemClass} ${collapsed ? collapsedItemClass : ''} ${
                  isActive || onFriendPage ? 'bg-slide font-bold lg:bg-transparent lg:hover:bg-slide/60' : ''
                }`
              }
            >
              {/* 1024px 이상 오른쪽 메뉴(펼침·접힘 모두): 친구 추가 아이콘의 +처럼 사람 아이콘 오른쪽 아래에 작은 MY */}
              <span className="relative">
                <UserIcon />
                <span
                  aria-hidden="true"
                  className="absolute -bottom-1 -right-2.5 hidden rounded-sm bg-side px-px text-[8px] font-extrabold leading-none tracking-tight text-ink lg:block"
                >
                  MY
                </span>
              </span>
              <span className={collapsed ? tooltipClass : ''}>마이페이지</span>
            </NavLink>
          </li>
          <li>
            <button
              type="button"
              className={`${itemClass} ${collapsed ? collapsedItemClass : ''}`}
              onClick={handleSignOut}
              disabled={signingOut}
            >
              <LogoutIcon />
              <span className={collapsed ? tooltipClass : ''}>{signingOut ? '로그아웃 중…' : '로그아웃'}</span>
            </button>
          </li>
        </ul>
      </nav>
      <FriendAddModal
        open={friendOpen}
        onClose={() => setFriendOpen(false)}
        requestCount={requestCount}
        onRequestCountChange={setRequestCount}
      />
    </aside>
  );
}

/**
 * 받은 친구 요청 수 (GET /friends/requests?type=received, 대기 중인 요청만 옴).
 * 팝업 안에서 수락·거절하면 팝업이 setCount로 바로 고친다.
 * 실시간 알림 API가 없어서 이럴 때 다시 센다: 처음, 페이지를 옮길 때, 브라우저 창으로 돌아올 때, 친구 추가 팝업을 닫을 때(수락·거절 반영)
 */
function useReceivedRequestCount(modalOpen) {
  const { pathname } = useLocation();
  const [count, setCount] = useState(0);

  const refresh = useCallback(() => {
    listFriendRequests('received')
      .then((items) => setCount(items.length))
      .catch((error) => console.error('[Drewary] 받은 친구 요청 수 조회 실패', error)); // 실패하면 이전 숫자 유지
  }, []);

  useEffect(() => {
    if (!modalOpen) refresh();
  }, [pathname, modalOpen, refresh]);

  useEffect(() => {
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, [refresh]);

  return [count, setCount];
}
