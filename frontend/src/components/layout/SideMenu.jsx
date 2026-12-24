
import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { NavLink, useLocation, useMatch, useNavigate } from 'react-router-dom';
import { listFriendRequests } from '../../api/friendApi.js';
import { signOut } from '../../api/supabaseClient.js';
import { selectDisplayName, selectEmail } from '../../store/authSlice.js';
import { useAlert } from '../AlertDialog.jsx';
import FriendAddModal from '../friend/FriendAddModal.jsx';
import { OPEN_FRIEND_ADD_EVENT } from '../main/FriendNewsList.jsx';
import RequestBadge from '../friend/RequestBadge.jsx';
import {
  ChevronLeftIcon,
  ChevronRightIcon,
  LogoutIcon,
  UserIcon,
  UsersIcon,
} from '../icons.jsx';

// 모바일·태블릿(1024px 미만): 하단 고정 바의 탭(아이콘 위, 글자 아래)
// 1024px 이상: 오른쪽 메뉴의 한 줄
const itemClass =
  'press flex w-full flex-col items-center gap-1 rounded-lg px-2 py-1.5 text-[12px] text-ink transition hover:bg-slide/60 focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-60 lg:w-auto lg:flex-row lg:gap-5 lg:py-2 lg:text-[17px]';

// 1024px 이상에서 접은 상태: 아이콘만 가운데, 글자는 마우스를 올리면 왼쪽 말풍선으로
const collapsedItemClass =
  'group relative lg:h-11! lg:w-11! lg:justify-center lg:px-0! lg:py-0!';

// 말풍선은 마우스를 올릴 때만 0.15초 동안 나타남
const tooltipClass =
  'lg:pointer-events-none lg:absolute lg:right-full lg:top-1/2 lg:mr-3 lg:-translate-y-1/2 lg:whitespace-nowrap lg:rounded-md lg:bg-ink lg:px-2.5 lg:py-1 lg:text-[13px] lg:font-normal lg:text-white lg:opacity-0 lg:shadow-md lg:transition-opacity lg:duration-0 lg:group-hover:opacity-100 lg:group-hover:duration-150 lg:group-focus-visible:opacity-100 lg:group-focus-visible:duration-150';

// 펼친 메뉴 내용의 폭을 고정
const openContentClass = 'lg:ml-[34px] lg:w-[199px]';
// 버튼으로 펼칠 때만 서서히 나타난다 (처음부터 열려 있으므로, 화면을 옮길 때마다 깜빡이지 않게)
const openFadeClass = 'lg:transition-opacity lg:duration-200 lg:starting:opacity-0';

// 접힘 상태를 이 탭에서만 기억한다 (저장소를 쓸 수 없는 브라우저면 기억하지 않고 펼친 상태로 시작)
const COLLAPSED_KEY = 'drewary:side-menu-collapsed';

function readCollapsed() {
  try {
    return sessionStorage.getItem(COLLAPSED_KEY) === 'true';
  } catch {
    return false;
  }
}

function saveCollapsed(collapsed) {
  try {
    sessionStorage.setItem(COLLAPSED_KEY, String(collapsed));
  } catch {
    // 저장하지 못해도 이 화면에서는 그대로 동작한다
  }
}

/**
 * 오른쪽 메뉴 접힘 상태
 * 처음에는 펼친 상태 (2026-12-21). 접으면 화면을 옮기거나 새로고침해도 접힌 채로 유지하고, 탭을 새로 열면 다시 펼친 상태로 시작한다.
 * toggled: 이 화면에서 접기/펼치기 버튼을 누른 적이 있는지
 */
function useCollapsed() {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [toggled, setToggled] = useState(false);

  const toggle = () => {
    setToggled(true);
    setCollapsed(!collapsed);
    saveCollapsed(!collapsed);
  };

  return [collapsed, toggle, toggled];
}

/**
 * 오른쪽 메뉴
 * 모바일·태블릿에서는 화면 아래 고정 바
 * 1024px 이상에서는 오른쪽 사이드바. 접으면 배경과 경계를 숨기고 화살표만 남긴다.
 */
export default function SideMenu() {
  const [collapsed, toggleCollapsed, toggled] = useCollapsed();
  const openClass = `${openContentClass} ${toggled ? openFadeClass : ''}`;

  const showAlert = useAlert();
  const displayName = useSelector(selectDisplayName);
  const email = useSelector(selectEmail);

  const onFriendPage = Boolean(useMatch('/friends/:friendId'));

  const [signingOut, setSigningOut] = useState(false);
  const [friendOpen, setFriendOpen] = useState(false);
  const [friendTab, setFriendTab] = useState('list'); // 친구 관리 팝업을 열 때 처음 보일 탭

  const [requestCount, setRequestCount] = useReceivedRequestCount(friendOpen);

  // 다른 화면에서 친구 관리 팝업 열기: [친구 추가하기] 버튼은 친구 찾기 탭, 마이페이지 친구 수는 친구 목록 탭(detail.tab)
  useEffect(() => {
    const open = (event) => {
      setFriendTab(event.detail?.tab ?? 'search');
      setFriendOpen(true);
    };

    window.addEventListener(OPEN_FRIEND_ADD_EVENT, open);

    return () => {
      window.removeEventListener(OPEN_FRIEND_ADD_EVENT, open);
    };
  }, []);

  // 친구 목록에서 친구를 보고 뒤로 왔으면 팝업을 친구 목록 탭으로 다시 연다.
  // 표시는 바로 지워서, 팝업을 닫고 새로고침해도 다시 열리지 않게 한다
  const location = useLocation();
  const navigate = useNavigate();
  useEffect(() => {
    if (!location.state?.reopenFriendList) return;
    const { reopenFriendList, ...state } = location.state;
    setFriendTab('list');
    setFriendOpen(true);
    navigate(location.pathname + location.search, { replace: true, state });
  }, [location, navigate]);

  // 로그아웃
  async function handleSignOut() {
    setSigningOut(true);

    try {
      await signOut();
      // AuthListener가 SIGNED_OUT을 받아 /login으로 이동
    } catch (error) {
      console.error('[Drewary] 로그아웃 실패', error);

      showAlert({
        title: '로그아웃하지 못했어요',
        message: '잠시 후 다시 시도해 주세요.',
      });

      setSigningOut(false);
    }
  }

  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-40 border-t border-line bg-side pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(59,42,32,0.06)] lg:relative lg:z-auto lg:shrink-0 lg:border-t-0 lg:pb-0 lg:shadow-none lg:transition-[width] lg:duration-200 lg:ease-out ${
        collapsed
          ? 'lg:w-0 lg:border-l-0 lg:bg-transparent'
          : 'lg:w-[268px] lg:border-l'
      }`}
    >
      <nav
        id="side-menu"
        aria-label="사용자 메뉴"
        className={`px-2 py-1.5 sm:px-8 lg:sticky lg:top-0 lg:px-0 lg:py-0 lg:pt-4 ${
          collapsed ? 'lg:z-50' : ''
        }`}
      >
        {/* 접기/펼치기 버튼. nav가 sticky라서 화면을 내려도 (접은 상태 포함) 오른쪽 위에 따라온다.
            absolute로 오른쪽 끝에서 8px에 두어야 메뉴 폭이 바뀌는 동안 화살표가 밀리지 않는다 */}
        <div className="mb-[14px] hidden h-10 lg:flex">
          <button
            type="button"
            onClick={toggleCollapsed}
            aria-expanded={!collapsed}
            aria-controls="side-menu"
            aria-label={collapsed ? '메뉴 펼치기' : '메뉴 접기'}
            title={collapsed ? '메뉴 펼치기' : '메뉴 접기'}
            className="absolute right-2 top-4 flex h-10 w-10 items-center justify-center rounded-full text-ink-soft transition hover:bg-slide hover:text-ink focus-visible:outline-2 focus-visible:outline-brown"
          >
            {collapsed ? (
              <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
            ) : (
              <ChevronRightIcon className="h-5 w-5" strokeWidth={2.2} />
            )}
          </button>
        </div>

        {/* 닉네임 및 이메일 */}
        <div
          className={`mb-6 hidden border-b border-line px-2 pb-6 text-[18px] text-ink ${
            collapsed ? '' : `lg:block ${openClass}`
          }`}
        >
          <p className="flex min-w-0 whitespace-nowrap">
            <span
              className="min-w-0 truncate font-bold"
              title={displayName}
            >
              {displayName}
            </span>

            <span className="shrink-0 text-ink-soft">님</span>
          </p>

          {/* 이메일이 존재하는 경우에만 표시 */}
          {email && (
            <p
              className="mt-1 truncate text-[14px] text-ink-soft"
              title={email}
            >
              {email}
            </p>
          )}
        </div>

        {/* 메뉴 목록 */}
        <ul
          className={`grid grid-cols-3 gap-1 lg:flex-col ${
            collapsed
              ? 'lg:hidden'
              : `lg:flex lg:gap-5 ${openClass}`
          }`}
        >
          {/* 친구 관리 (친구 목록·찾기·요청) */}
          <li>
            <button
              type="button"
              className={`${itemClass} ${
                collapsed ? collapsedItemClass : ''
              }`}
              aria-haspopup="dialog"
              onClick={() => {
                setFriendTab('list');
                setFriendOpen(true);
              }}
              aria-label={
                requestCount > 0
                  ? `친구 관리, 받은 친구 요청 ${requestCount}개`
                  : undefined
              }
            >
              {/* 모바일·태블릿: 아이콘 위에 숫자 표시 */}
              <span className="relative">
                <UsersIcon />

                {requestCount > 0 && (
                  <RequestBadge
                    count={requestCount}
                    className={`absolute -top-1.5 left-4 inline-flex ${
                      collapsed ? '' : 'lg:hidden'
                    }`}
                  />
                )}
              </span>

              <span className={collapsed ? tooltipClass : ''}>
                친구 관리
              </span>

              {/* 데스크톱 펼친 상태: 메뉴 글자 옆에 숫자 */}
              {requestCount > 0 && !collapsed && (
                <RequestBadge
                  count={requestCount}
                  className="hidden lg:-ml-1.5 lg:inline-flex"
                />
              )}
            </button>
          </li>

          {/* 마이페이지 */}
          <li>
            <NavLink
              to="/mypage"
              className={({ isActive }) =>
                `${itemClass} ${
                  collapsed ? collapsedItemClass : ''
                } ${
                  isActive || onFriendPage
                    ? 'bg-slide font-bold lg:bg-transparent lg:hover:bg-slide/60'
                    : ''
                }`
              }
            >
              {/* 사람 아이콘 오른쪽 아래 MY 표시 */}
              <span className="relative">
                <UserIcon />

                <span
                  aria-hidden="true"
                  className="absolute -bottom-1 -right-2.5 hidden rounded-sm bg-side px-px text-[8px] font-extrabold leading-none tracking-tight text-ink lg:block"
                >
                  MY
                </span>
              </span>

              <span className={collapsed ? tooltipClass : ''}>
                마이페이지
              </span>
            </NavLink>
          </li>

          {/* 로그아웃 */}
          <li>
            <button
              type="button"
              className={`${itemClass} ${
                collapsed ? collapsedItemClass : ''
              }`}
              onClick={handleSignOut}
              disabled={signingOut}
            >
              <LogoutIcon />

              <span className={collapsed ? tooltipClass : ''}>
                {signingOut ? '로그아웃 중…' : '로그아웃'}
              </span>
            </button>
          </li>
        </ul>
      </nav>

      {/* 친구 관리 모달 */}
      <FriendAddModal
        open={friendOpen}
        initialTab={friendTab}
        onClose={() => setFriendOpen(false)}
        requestCount={requestCount}
        onRequestCountChange={setRequestCount}
      />
    </aside>
  );
}

/**
 * 받은 친구 요청 수
 * GET /friends/requests?type=received
 *
 * 처음 진입, 페이지 이동, 브라우저 포커스 복귀,
 * 친구 관리 팝업 닫기 시 요청 수를 다시 조회한다.
 */
function useReceivedRequestCount(modalOpen) {
  const { pathname } = useLocation();

  const [count, setCount] = useState(0);

  const refresh = useCallback(() => {
    listFriendRequests('received')
      .then((items) => setCount(items.length))
      .catch((error) => {
        console.error(
          '[Drewary] 받은 친구 요청 수 조회 실패',
          error
        );
      });
  }, []);

  // 페이지 이동 및 모달 상태 변경 시 갱신
  useEffect(() => {
    if (!modalOpen) {
      refresh();
    }
  }, [pathname, modalOpen, refresh]);

  // 브라우저 창으로 돌아왔을 때 갱신
  useEffect(() => {
    window.addEventListener('focus', refresh);

    return () => {
      window.removeEventListener('focus', refresh);
    };
  }, [refresh]);

  return [count, setCount];
}
