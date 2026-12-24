import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  acceptFriendRequest,
  deleteFriendRequest,
  listFriendRequests,
  isValidSiteName,
  searchUserBySiteName,
  sendFriendRequest,
  SITE_NAME_MAX_LENGTH,
} from '../../api/friendApi.js';
import { useFriendReturnPath } from '../../hooks/useReturnTo.js';
import { notifyFriendsChanged } from '../../hooks/useFriendsChanged.js';
import { useAlert } from '../AlertDialog.jsx';
import { CheckIcon, CloseIcon, SearchIcon } from '../icons.jsx';
import FriendList from './FriendList.jsx';
import RequestBadge from './RequestBadge.jsx';

const TABS = [
  { id: 'list', label: '친구 목록' },
  { id: 'search', label: '친구 찾기' },
  { id: 'requests', label: '친구 요청' },
];

const SEARCH_DELAY_MS = 350; // 입력을 멈추고 이만큼 지나면 검색

const pillBase =
  'inline-flex h-10 shrink-0 items-center justify-center gap-1 rounded-full px-4 text-[15px] font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-60';
const pillFilled = `${pillBase} bg-brown text-white hover:bg-brown-hover`;
const textButton =
  'h-10 shrink-0 rounded-full px-3 text-[15px] text-ink-soft transition hover:text-ink focus-visible:outline-2 focus-visible:outline-brown disabled:cursor-wait disabled:opacity-60';

/**
 * 친구 관리 팝업 (사이드 메뉴 "친구 관리", 2026-12-24 "친구 추가"에서 바뀜)
 * [친구 목록] 닉네임을 누르면 친구 마이페이지로, 친구 삭제
 * [친구 찾기] 드루어리 닉네임(site_name, 한글 2~10자)을 정확히 입력해 검색 → 친구 추가 / 요청됨 / 친구
 * [친구 요청] 받은 요청(거절·수락), 보낸 요청(요청 취소)
 * - 친구 목록에서 친구를 누르고 뒤로 가면 팝업이 친구 목록 탭으로 다시 열린다 (openFriendPage)
 * - initialTab: 처음 열 탭. 메뉴는 친구 목록, [친구 추가하기] 버튼은 친구 찾기
 */
export default function FriendAddModal({ open, initialTab = 'list', onClose, requestCount = 0, onRequestCountChange }) {
  const dialogRef = useRef(null);
  const navigate = useNavigate();
  const friendReturnPath = useFriendReturnPath(); // 메인에서 열었으면 메인, 마이페이지에서 열었으면 마이페이지
  const location = useLocation();

  function openFriendPage(friendId) {
    onClose();
    // 지금 화면에 표시를 남겨 두면 브라우저 뒤로 가기로 돌아왔을 때 SideMenu가 팝업을 다시 연다
    navigate(location.pathname + location.search, {
      replace: true,
      state: { ...location.state, reopenFriendList: true },
    });
    // backToFriendList: 친구 마이페이지의 "< 친구 목록" 버튼으로 돌아갈 때도 다시 열기
    navigate(`/friends/${friendId}`, { state: { from: friendReturnPath, backToFriendList: true } });
  }

  const [selectedTab, setTab] = useState(null); // 아직 탭을 누르지 않았으면 null → initialTab
  const tab = selectedTab ?? initialTab;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  // 닫으면 고른 탭을 잊는다 → 열 때마다 initialTab부터
  useEffect(() => {
    if (!open) setTab(null);
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="friend-add-title"
      className="app-dialog m-auto w-[calc(100%-32px)] max-w-[640px] rounded-[20px] border border-line bg-card p-0 text-ink shadow-[0_12px_40px_rgba(59,42,32,0.18)]"
      // Esc 등으로 닫힐 때. 닫자마자 다시 열면 늦게 도착한 close 이벤트가 새로 연 팝업을 비우지 않도록, 실제로 닫혀 있을 때만 처리
      onClose={(event) => {
        if (!event.currentTarget.open) onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose(); // 바깥(배경) 클릭
      }}
    >
      {open && (
        <div className="px-5 pb-8 pt-7 sm:px-8 sm:pt-9">
          <div className="flex items-center justify-between">
            <h2 id="friend-add-title" className="font-serif text-[22px] font-bold sm:text-[26px]">
              친구 관리
            </h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="닫기"
              className="-mr-2 flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown"
            >
              <CloseIcon className="h-6 w-6" />
            </button>
          </div>

          {/* 탭 */}
          <div role="tablist" aria-label="친구 관리" className="mt-7 grid grid-cols-3 border-b border-line">
            {TABS.map((item) => {
              const selected = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  id={`friend-tab-${item.id}`}
                  aria-selected={selected}
                  aria-controls={`friend-panel-${item.id}`}
                  aria-label={item.id === 'requests' && requestCount > 0 ? `${item.label}, 받은 요청 ${requestCount}개` : undefined}
                  onClick={() => setTab(item.id)}
                  className={`-mb-px h-14 whitespace-nowrap border-b-2 text-[16px] transition focus-visible:outline-2 focus-visible:outline-brown sm:text-[19px] ${
                    selected ? 'border-brown font-bold text-ink' : 'border-transparent text-ink-soft hover:text-ink'
                  }`}
                >
                  {item.label}
                  {/* 받은 친구 요청 수 (오른쪽 메뉴 '친구 관리' 옆 숫자와 같은 모양) */}
                  {item.id === 'requests' && requestCount > 0 && (
                    <RequestBadge count={requestCount} className="ml-1 inline-flex align-[2px] sm:ml-1.5 sm:align-[3px]" />
                  )}
                </button>
              );
            })}
          </div>

          <div
            role="tabpanel"
            id={`friend-panel-${tab}`}
            aria-labelledby={`friend-tab-${tab}`}
            className="min-h-[360px] pt-7"
          >
            {tab === 'list' && (
              <ListPanel
                onSelect={openFriendPage}
                onAdd={() => setTab('search')}
              />
            )}
            {tab === 'search' && <SearchPanel onGoRequests={() => setTab('requests')} />}
            {tab === 'requests' && <RequestsPanel onReceivedCountChange={onRequestCountChange} />}
          </div>
        </div>
      )}
    </dialog>
  );
}

/** 드루어리 닉네임. 아직 닉네임을 정하지 않은 사용자는 안내 문구 */
function UserName({ user }) {
  if (!user.siteName) {
    return <p className="min-w-0 truncate text-[17px] text-ink-soft sm:text-[18px]">닉네임 설정 전</p>;
  }
  return (
    <p className="min-w-0 truncate text-[17px] font-medium text-ink sm:text-[18px]" title={user.siteName}>
      {user.siteName}
    </p>
  );
}

function Row({ children }) {
  return <li className="flex min-h-[80px] items-center justify-between gap-3 border-b border-line py-3 last:border-b-0">{children}</li>;
}

/* ------------------------------------------------------------------ 친구 목록 */
function ListPanel({ onSelect, onAdd }) {
  const [count, setCount] = useState(null);
  return (
    <div>
      {count > 0 && (
        <p className="mb-2 text-[15px] text-ink-soft">
          친구 <span className="font-medium text-ink">{count}</span>
        </p>
      )}
      {/* 줄 안쪽 여백만큼 밖으로 빼서 닉네임 왼쪽 끝을 위 글자와 맞춤 */}
      <div className="-mx-3 sm:-mx-4">
        <FriendList onSelect={onSelect} onAdd={onAdd} onCountChange={setCount} />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 친구 찾기 */
function SearchPanel({ onGoRequests }) {
  const showAlert = useAlert();
  const [query, setQuery] = useState('');
  const [result, setResult] = useState({ status: 'idle', users: [] }); // idle | invalid | loading | done | error
  const [sending, setSending] = useState(false);
  const requestIdRef = useRef(0);

  // 입력을 멈추면 검색 (늦게 도착한 이전 검색 결과는 버린다)
  // 닉네임 일부(한글 2~10자)로 검색한다
  useEffect(() => {
    const keyword = query.trim();
    const requestId = ++requestIdRef.current;
    if (!keyword) {
      setResult({ status: 'idle', users: [] });
      return undefined;
    }
    const timer = setTimeout(async () => {
      if (!isValidSiteName(keyword)) {
        setResult({ status: 'invalid', users: [] });
        return;
      }
      setResult((prev) => ({ ...prev, status: 'loading' }));
      try {
        const users = await searchUserBySiteName(keyword);
        if (requestId === requestIdRef.current) setResult({ status: 'done', users });
      } catch (error) {
        console.error('[Drewary] 친구 검색 실패', error);
        if (requestId === requestIdRef.current) setResult({ status: 'error', users: [] });
      }
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [query]);

  async function handleAdd(user) {
    setSending(true);
    try {
      await sendFriendRequest(user.siteName);
      setResult((prev) => ({
        ...prev,
        users: prev.users.map((item) => (item.id === user.id ? { ...item, friendshipStatus: 'pending_sent' } : item)),
      }));
    } catch (error) {
      console.error('[Drewary] 친구 요청 실패', error);
      showAlert({ title: '친구 요청을 보내지 못했어요', message: error.message });
    } finally {
      setSending(false);
    }
  }

  return (
    <div>
      <label htmlFor="friend-search" className="text-[16px] font-medium text-ink">
        닉네임
      </label>
      <div className="relative mt-3">
        <SearchIcon className="pointer-events-none absolute left-5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-soft" />
        <input
          id="friend-search"
          type="search"
          autoFocus
          autoComplete="off"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          maxLength={SITE_NAME_MAX_LENGTH}
          placeholder="닉네임을 입력해주세요(2자 이상)"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          className="h-14 w-full rounded-xl border border-line bg-white pl-13 pr-4 text-[17px] text-ink outline-none transition placeholder:text-ink-soft/60 focus:border-brown focus:ring-1 focus:ring-brown"
        />
      </div>

      {result.status !== 'idle' && (
        <div className="mt-7" aria-live="polite">
          {result.status === 'loading' ? (
            <p className="text-[15px] text-ink-soft">검색 중…</p>
          ) : result.status === 'invalid' ? (
            <p className="text-[15px] text-ink-soft">검색어는 한글 2~10자로 입력해 주세요.</p>
          ) : result.status === 'error' ? (
            <p className="text-[15px] text-ink-soft">검색하지 못했어요. 잠시 후 다시 시도해 주세요.</p>
          ) : (
            <>
              <p className="text-[15px] text-ink-soft">
                검색 결과 <span className="font-medium text-ink">{result.users.length}</span>
              </p>
              {result.users.length === 0 ? (
                <p className="py-10 text-center text-[15px] text-ink-soft">검색 결과가 없어요.</p>
              ) : (
                <ul className="mt-1">
                  {result.users.map((user) => (
                    <Row key={user.id}>
                      <UserName user={user} />
                      <SearchAction user={user} sending={sending} onAdd={handleAdd} onGoRequests={onGoRequests} />
                    </Row>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

/** 검색 결과 오른쪽 버튼: 관계에 따라 친구 추가 / 요청됨 / 친구 */
function SearchAction({ user, sending, onAdd, onGoRequests }) {
  switch (user.friendshipStatus) {
    case 'friends':
      return (
        <span className="inline-flex h-10 shrink-0 items-center gap-1 rounded-full bg-slide px-4 text-[15px] text-ink-soft">
          <CheckIcon className="h-4 w-4" />
          친구
        </span>
      );
    case 'pending_sent':
      return (
        <span className="inline-flex h-10 shrink-0 items-center rounded-full border border-ink px-4 text-[15px] text-ink">
          요청됨
        </span>
      );
    case 'pending_received':
      // 상대가 먼저 요청한 경우: 친구 요청 탭에서 수락
      return (
        <button type="button" onClick={onGoRequests} className={pillFilled}>
          요청 확인
        </button>
      );
    case 'self':
      return <span className="shrink-0 px-2 text-[15px] text-ink-soft">나</span>;
    default:
      return (
        <button type="button" onClick={() => onAdd(user)} disabled={sending} className={pillFilled}>
          친구 추가
        </button>
      );
  }
}

/* ------------------------------------------------------------------ 친구 요청 */
function RequestsPanel({ onReceivedCountChange }) {
  const showAlert = useAlert();
  const [state, setState] = useState({ status: 'loading', received: [], sent: [] }); // loading | done | error
  const [busyId, setBusyId] = useState(null); // 처리 중인 friendshipId

  const load = useCallback(async () => {
    setState((prev) => ({ ...prev, status: 'loading' }));
    try {
      const [received, sent] = await Promise.all([listFriendRequests('received'), listFriendRequests('sent')]);
      setState({ status: 'done', received, sent });
      onReceivedCountChange?.(received.length); // 탭·메뉴 숫자도 최신 목록에 맞춤
    } catch (error) {
      console.error('[Drewary] 친구 요청 목록 실패', error);
      setState((prev) => ({ ...prev, status: 'error' }));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // 수락·거절·취소 모두 끝나면 목록에서 뺀다
  async function run(request, list, action, failTitle) {
    setBusyId(request.friendshipId);
    try {
      await action(request.friendshipId);
      setState((prev) => ({
        ...prev,
        [list]: prev[list].filter((item) => item.friendshipId !== request.friendshipId),
      }));
      // 받은 요청을 수락·거절하면 탭·메뉴 숫자도 바로 하나 줄인다
      if (list === 'received') onReceivedCountChange?.((count) => Math.max(0, count - 1));
      if (action === acceptFriendRequest) notifyFriendsChanged(); // 뒤에 보이는 화면의 친구 수도 맞춤
    } catch (error) {
      console.error(`[Drewary] ${failTitle}`, error);
      showAlert({ title: failTitle, message: error.message });
    } finally {
      setBusyId(null);
    }
  }

  if (state.status === 'loading') return <p className="text-[15px] text-ink-soft">불러오는 중…</p>;
  if (state.status === 'error') {
    return (
      <div className="py-10 text-center">
        <p className="text-[15px] text-ink-soft">친구 요청을 불러오지 못했어요.</p>
        <button type="button" onClick={load} className={`${pillFilled} mt-4`}>
          다시 시도
        </button>
      </div>
    );
  }

  return (
    <div>
      <section aria-labelledby="received-title">
        <h3 id="received-title" className="text-[15px] text-ink-soft">
          받은 요청 <span className="font-medium text-ink">{state.received.length}</span>
        </h3>
        {state.received.length === 0 ? (
          <p className="py-6 text-[15px] text-ink-soft">받은 친구 요청이 없어요.</p>
        ) : (
          <ul className="mt-1">
            {state.received.map((request) => {
              const busy = busyId === request.friendshipId;
              return (
                <Row key={request.friendshipId}>
                  <UserName user={request.user} />
                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => run(request, 'received', deleteFriendRequest, '거절하지 못했어요')}
                      className={textButton}
                    >
                      거절
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => run(request, 'received', acceptFriendRequest, '수락하지 못했어요')}
                      className={pillFilled}
                    >
                      수락
                    </button>
                  </div>
                </Row>
              );
            })}
          </ul>
        )}
      </section>

      <section aria-labelledby="sent-title" className="mt-8">
        <h3 id="sent-title" className="text-[15px] text-ink-soft">
          보낸 요청 <span className="font-medium text-ink">{state.sent.length}</span>
        </h3>
        {state.sent.length === 0 ? (
          <p className="py-6 text-[15px] text-ink-soft">보낸 친구 요청이 없어요.</p>
        ) : (
          <ul className="mt-1">
            {state.sent.map((request) => (
              <Row key={request.friendshipId}>
                <UserName user={request.user} />
                <button
                  type="button"
                  disabled={busyId === request.friendshipId}
                  onClick={() => run(request, 'sent', deleteFriendRequest, '요청을 취소하지 못했어요')}
                  className={textButton}
                >
                  요청 취소
                </button>
              </Row>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
