import { useCallback, useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { NavLink, useLocation, useMatch } from 'react-router-dom';
import { listFriendRequests } from '../../api/friendApi.js';
import { signOut } from '../../api/supabaseClient.js';
import { selectDisplayName, selectEmail } from '../../store/authSlice.js';
import { useAlert } from '../AlertDialog.jsx';
import FriendAddModal from '../friend/FriendAddModal.jsx';
import RequestBadge from '../friend/RequestBadge.jsx';
import { LogoutIcon, UserIcon, UserPlusIcon } from '../icons.jsx';

// 모바일·태블릿(1024px 미만): 하단 고정 바의 탭(아이콘 위, 글자 아래) / 1024px 이상: 오른쪽 메뉴의 한 줄
const itemClass =
  'flex w-full flex-col items-center gap-1 rounded-lg px-2 py-1.5 text-[12px] text-ink transition hover:bg-slide/60 focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-60 lg:w-auto lg:flex-row lg:gap-3 lg:py-2 lg:text-[17px]';

/** 오른쪽 메뉴 (모바일·태블릿에서는 화면 아래 고정 바, 닉네임·이메일은 숨김) */
export default function SideMenu() {
  const showAlert = useAlert();
  const displayName = useSelector(selectDisplayName);
  const email = useSelector(selectEmail);
  const onFriendPage = Boolean(useMatch('/friends/:friendId'));
  const [signingOut, setSigningOut] = useState(false);
  const [friendOpen, setFriendOpen] = useState(false);
  const [requestCount, setRequestCount] = useReceivedRequestCount(friendOpen);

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
    <aside className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-side pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(59,42,32,0.06)] lg:static lg:z-auto lg:w-[268px] lg:shrink-0 lg:border-l lg:border-t-0 lg:pb-0 lg:shadow-none">
      <nav
        aria-label="사용자 메뉴"
        className="px-2 py-1.5 sm:px-8 lg:sticky lg:top-0 lg:px-[34px] lg:py-0 lg:pt-[54px]"
      >
        {/* 내 닉네임·이메일: 오른쪽 메뉴 위쪽. 모바일·태블릿 하단 바에서는 숨김 */}
        {/* 1줄: "닉네임님"  2줄: 가입한 이메일
            닉네임이 길면 닉네임만 말줄임(…)으로 줄이고 "님"은 항상 보이게 한다.
            CSS로만 잘리므로 스크린리더는 전체 닉네임을 읽고, 마우스를 올리면 title로 전체가 보인다. */}
        <div className="mb-6 hidden border-b border-line px-2 pb-6 text-[18px] text-ink lg:block">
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
        <ul className="grid grid-cols-3 gap-1 lg:flex lg:flex-col lg:gap-5">
          <li>
            <button
              type="button"
              className={itemClass}
              aria-haspopup="dialog"
              onClick={() => setFriendOpen(true)}
              aria-label={requestCount > 0 ? `친구 추가, 받은 친구 요청 ${requestCount}개` : undefined}
            >
              {/* 모바일·태블릿 하단 바: 아이콘 오른쪽 위에 숫자 */}
              <span className="relative">
                <UserPlusIcon />
                {requestCount > 0 && <RequestBadge count={requestCount} className="absolute -top-1 left-2.5 inline-flex lg:hidden" />}
              </span>
              친구 추가
              {/* 1024px 이상 오른쪽 메뉴: 글자 옆에 숫자 */}
              {requestCount > 0 && <RequestBadge count={requestCount} className="hidden lg:-ml-1.5 lg:inline-flex" />}
            </button>
          </li>
          <li>
            {/* 지금 마이페이지면 배경색으로 선택 표시 */}
            <NavLink
              to="/mypage"
              // 친구 마이페이지(/friends/:id)도 마이페이지 › 친구 목록에서 들어가므로 같이 표시
              className={({ isActive }) =>
                `${itemClass} ${isActive || onFriendPage ? 'bg-slide font-bold hover:bg-slide' : ''}`
              }
            >
              <UserIcon />
              마이페이지
            </NavLink>
          </li>
          <li>
            <button type="button" className={itemClass} onClick={handleSignOut} disabled={signingOut}>
              <LogoutIcon />
              {signingOut ? '로그아웃 중…' : '로그아웃'}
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
