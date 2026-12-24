import { useCallback, useEffect, useState } from 'react';
import { listFriends, removeFriend } from '../../api/friendApi.js';
import useFriendsChanged, { notifyFriendsChanged } from '../../hooks/useFriendsChanged.js';
import { useAlert, useConfirm } from '../AlertDialog.jsx';

/**
 * 친구 목록 (친구 목록 페이지 /mypage/friends와 친구 관리 팝업의 "친구 목록" 탭에서 같이 쓴다)
 * [닉네임 ................ 친구 삭제]
 * - 친구 삭제: 확인창 → DELETE /friends/{id} → 목록에서 뺌
 * - onSelect(friendId): 닉네임을 눌렀을 때 / onAdd: 친구가 없을 때 나오는 [친구 추가하기]
 * - onCountChange(count): 친구 수가 바뀔 때 (불러오기 전·실패면 null)
 */
export default function FriendList({ onSelect, onAdd, onCountChange }) {
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [state, setState] = useState({ status: 'loading', friends: [] }); // loading | done | error
  const [removingId, setRemovingId] = useState(null);

  // silent: 이미 보이는 목록을 그대로 둔 채 다시 불러온다 (실패해도 목록 유지)
  const load = useCallback((silent = false) => {
    if (!silent) setState({ status: 'loading', friends: [] });
    listFriends()
      .then((friends) => setState({ status: 'done', friends }))
      .catch((error) => {
        console.error('[Drewary] 친구 목록 실패', error);
        if (!silent) setState({ status: 'error', friends: [] });
      });
  }, []);
  useEffect(() => load(), [load]);
  useFriendsChanged(() => load(true));

  const count = state.status === 'done' ? state.friends.length : null;
  useEffect(() => {
    onCountChange?.(count);
  }, [count, onCountChange]);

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
      notifyFriendsChanged(); // 뒤에 보이는 화면(마이페이지 친구 수 등)도 맞춤
    } catch (error) {
      console.error('[Drewary] 친구 삭제 실패', error);
      showAlert({ title: '삭제하지 못했어요', message: error.message || '잠시 후 다시 시도해 주세요.' });
    } finally {
      setRemovingId(null);
    }
  }

  if (state.status === 'loading') {
    return (
      <p className="py-12 text-center text-[15px] text-ink-soft" role="status">
        친구 목록을 불러오는 중…
      </p>
    );
  }
  if (state.status === 'error') {
    return (
      <div className="flex flex-col items-center gap-4 py-12" role="alert">
        <p className="text-[15px] text-accent">친구 목록을 불러오지 못했어요.</p>
        <button
          type="button"
          onClick={() => load()}
          className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
        >
          다시 시도
        </button>
      </div>
    );
  }
  if (state.friends.length === 0) {
    return (
      <div className="flex flex-col items-center gap-4 py-12 text-center">
        <p className="text-[15px] leading-[1.7] text-ink-soft">
          아직 친구가 없어요.
          <br />
          닉네임으로 친구를 찾아 일기와 만화를 함께 나눠 보세요.
        </p>
        <button
          type="button"
          onClick={onAdd}
          className="h-10 rounded-full bg-brown px-5 text-[15px] font-semibold text-white transition hover:bg-brown-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown"
        >
          친구 추가하기
        </button>
      </div>
    );
  }
  return (
    <ul className="divide-y divide-line">
      {state.friends.map((friend) => (
        <li key={friend.user.id} className="flex items-center gap-3 py-1">
          <button
            type="button"
            onClick={() => onSelect(friend.user.id)}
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
  );
}
