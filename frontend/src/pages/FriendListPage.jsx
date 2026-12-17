import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { listFriends, removeFriend } from '../api/friendApi.js';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import { ChevronLeftIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import { OPEN_FRIEND_ADD_EVENT } from '../components/main/FriendNewsList.jsx';

/**
 * 친구 목록 (/mypage/friends) — 마이페이지의 친구 수를 누르면
 * < 친구 목록 N
 * [닉네임 ................ 친구 삭제]  ← 닉네임(site_name)만 보여 준다
 * - 친구 삭제: 확인창 → DELETE /friends/{id} → 목록에서 뺌
 * - 닉네임: 친구 마이페이지(/friends/:friendId)로 이동
 */
export default function FriendListPage() {
  const navigate = useNavigate();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [state, setState] = useState({ status: 'loading', friends: [] }); // loading | done | error
  const [removingId, setRemovingId] = useState(null);

  const load = useCallback(() => {
    setState({ status: 'loading', friends: [] });
    listFriends()
      .then((friends) => setState({ status: 'done', friends }))
      .catch((error) => {
        console.error('[Drewary] 친구 목록 실패', error);
        setState({ status: 'error', friends: [] });
      });
  }, []);
  useEffect(load, [load]);

  async function handleRemove(friend) {
    if (removingId) return;
    const name = friend.user.siteName || '이 친구';
    const ok = await confirm({
      title: '친구를 삭제할까요?',
      message: `${name}님과 더 이상 서로의 일기를 볼 수 없어요.`,
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!ok) return;
    setRemovingId(friend.user.id);
    try {
      await removeFriend(friend.user.id);
      setState((current) => ({ ...current, friends: current.friends.filter((item) => item.user.id !== friend.user.id) }));
    } catch (error) {
      console.error('[Drewary] 친구 삭제 실패', error);
      showAlert({ title: '삭제하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
    } finally {
      setRemovingId(null);
    }
  }

  return (
    <MainLayout>
      <div className="mx-auto max-w-[820px]">
        {/* 머리: 뒤로(마이페이지) + 제목 + 친구 수 */}
        <div className="mb-6 flex items-center gap-2 sm:gap-3 lg:mb-8">
          <Link
            to="/mypage"
            aria-label="마이페이지로 돌아가기"
            className="-ml-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
          >
            <ChevronLeftIcon className="h-5 w-5" strokeWidth={2.2} />
          </Link>
          <h1 className="font-serif text-[26px] font-bold text-ink lg:text-[30px]">
            친구 목록
            {state.status === 'done' && <span className="ml-2.5 font-normal">{state.friends.length}</span>}
          </h1>
        </div>

        <div className="rounded-[20px] border border-line bg-card px-3 py-3 sm:px-8 sm:py-4">
          {state.status === 'loading' ? (
            <p className="py-12 text-center text-[15px] text-ink-soft" role="status">
              친구 목록을 불러오는 중…
            </p>
          ) : state.status === 'error' ? (
            <div className="flex flex-col items-center gap-4 py-12" role="alert">
              <p className="text-[15px] text-accent">친구 목록을 불러오지 못했어요.</p>
              <button
                type="button"
                onClick={load}
                className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
              >
                다시 시도
              </button>
            </div>
          ) : state.friends.length === 0 ? (
            <div className="flex flex-col items-center gap-4 py-12 text-center">
              <p className="text-[15px] leading-[1.7] text-ink-soft">
                아직 친구가 없어요.
                <br />
                닉네임으로 친구를 찾아 일기와 만화를 함께 나눠 보세요.
              </p>
              {/* 오른쪽 메뉴의 친구 추가 팝업을 바로 연다 (layout/SideMenu.jsx가 이 이벤트를 듣는다) */}
              <button
                type="button"
                onClick={() => window.dispatchEvent(new Event(OPEN_FRIEND_ADD_EVENT))}
                className="h-10 rounded-full bg-brown px-5 text-[15px] font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
              >
                친구 추가하기
              </button>
            </div>
          ) : (
            <ul className="divide-y divide-line">
              {state.friends.map((friend) => (
                <li key={friend.user.id} className="flex items-center gap-3 py-1">
                  <button
                    type="button"
                    onClick={() => navigate(`/friends/${friend.user.id}`)}
                    className="group min-w-0 flex-1 rounded-xl px-3 py-2.5 text-left transition hover:bg-slide/60 focus-visible:outline-2 focus-visible:outline-brown sm:px-4"
                  >
                    <span
                      className={`block truncate text-[17px] font-semibold group-hover:underline group-hover:underline-offset-4 sm:text-[18px] ${
                        friend.user.siteName ? 'text-ink' : 'text-ink-soft'
                      }`}
                    >
                      {friend.user.siteName || '닉네임 설정 전'}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRemove(friend)}
                    disabled={removingId === friend.user.id}
                    aria-label={`${friend.user.siteName || '이 친구'} 친구 삭제`}
                    className="shrink-0 rounded-lg px-3 py-2 text-[15px] text-ink-soft transition hover:bg-slide/60 hover:text-ink focus-visible:outline-2 focus-visible:outline-brown disabled:opacity-50 sm:text-[16px]"
                  >
                    {removingId === friend.user.id ? '삭제하는 중…' : '친구 삭제'}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <ChatbotButton />
    </MainLayout>
  );
}
