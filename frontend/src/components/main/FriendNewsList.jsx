import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listFriendNews, markFriendNewsRead } from '../../api/friendApi.js';
import { getWeekOfMonth } from '../../utils/date.js';
import { UserCheckIcon } from '../icons.jsx';

/** ISO timestamp → '30분 전', '1시간 전', '어제' */
function formatTimeAgo(createdAt) {
  const minutesAgo = Math.max(0, Math.floor((Date.now() - new Date(createdAt).getTime()) / 60000));
  if (minutesAgo < 1) return '방금 전';
  if (minutesAgo < 60) return `${minutesAgo}분 전`;
  const hours = Math.floor(minutesAgo / 60);
  if (hours < 24) return `${hours}시간 전`;
  const days = Math.floor(hours / 24);
  return days === 1 ? '어제' : `${days}일 전`;
}

/**
 * 친구 소식 목록 (예전 "친구의 일기"). 친구의 새 일기·한주 만화 완성·친구 수락을 최신순으로 섞어 보여 준다.
 * - 알림은 notifications 테이블에서 읽지 않은 항목만 가져온다.
 *
 * 넓은 화면(xl, 1280px 이상)에서는 위의 "이달의 감정"과 합친 높이가 옆의 "한주 만화" 슬라이드와 같도록, 남는 높이를 채운다.
 *  - 목록이 짧아도(예: 3개) 상자는 같은 높이를 유지하고,
 *  - 칸 높이는 상자 높이의 1/4 → 항상 4개가 꽉 차게 보이고, 5번째부터는 상자 안에서 스크롤된다.
 * 좁은 화면(1280px 미만)에서는 칸 높이를 84px로 고정하고, 상자를 5칸 높이(440px)까지만 키운다 → 6번째부터 스크롤.
 * 그래서 상자 자체는 높이를 만들지 않고(absolute), 부모 행(row)의 높이를 따라간다.
 */
/**
 * 일기 날짜 표시 (시안: 둥근 네모 안에 "12월" 작게, 날짜 숫자 크게)
 * 지난 날짜 일기도 쓸 수 있어서, 올해가 아닌 일기는 위쪽을 "2025.12"처럼 연도까지 보여 준다.
 */
function DateBadge({ dateKey }) {
  const [year, month, day] = (dateKey ?? '').split('-').map(Number);
  if (!year || !month || !day) return null;
  const otherYear = year !== new Date().getFullYear();
  return (
    <CalendarBadge
      year={year}
      month={month}
      label={otherYear ? `${year}년 ${month}월 ${day}일` : `${month}월 ${day}일`}
    >
      {day}
    </CalendarBadge>
  );
}

/** 한주 만화 주차 표시: "12월" 작게, "3주" 크게 (주 이름은 한주 만화 팝업과 같은 규칙: 월~일, 목요일 기준) */
function WeekBadge({ weekKey }) {
  if (!weekKey) return null;
  const { year, month, week, label } = getWeekOfMonth(weekKey);
  const otherYear = year !== new Date().getFullYear();
  return (
    <CalendarBadge year={year} month={month} label={otherYear ? `${year}년 ${label}` : label}>
      {week}주
    </CalendarBadge>
  );
}

/** 날짜·주차 상자 공통 모양: 52px 둥근 네모, 위에 월(올해가 아니면 "2025.12"), 아래에 큰 글씨 */
function CalendarBadge({ year, month, label, children }) {
  const otherYear = year !== new Date().getFullYear();
  return (
    <span
      aria-label={label}
      className="flex h-[52px] w-[52px] shrink-0 flex-col items-center justify-center rounded-xl bg-slide leading-none"
    >
      <span className={`text-ink-soft ${otherYear ? 'text-[10px] tracking-tight' : 'text-[11px]'}`}>
        {otherYear ? `${year}.${month}` : `${month}월`}
      </span>
      <span className="mt-1 font-serif text-[22px] text-ink">{children}</span>
    </span>
  );
}

/** 소식 종류: 스크린리더용 이름, 왼쪽 아이콘 */
const NEWS_TYPES = {
  diary: { label: '일기' },
  comic: { label: '한주 만화' },
  friend: { label: '친구', Icon: UserCheckIcon },
};

/** 왼쪽 상자: 일기는 날짜, 한주 만화는 주차, 친구는 아이콘 (모두 같은 크기·색) */
function NewsBadge({ item }) {
  if (item.type === 'diary') return <DateBadge dateKey={item.diaryDate} />;
  if (item.type === 'comic') return <WeekBadge weekKey={item.weekStartDate} />;
  const { Icon } = NEWS_TYPES[item.type];
  return (
    <span aria-hidden="true" className="flex h-[52px] w-[52px] shrink-0 items-center justify-center rounded-xl bg-slide text-ink">
      <Icon className="h-[22px] w-[22px]" strokeWidth={1.6} />
    </span>
  );
}

/** 오른쪽 메뉴의 친구 추가 팝업 열기 (layout/SideMenu.jsx가 이 이벤트를 듣는다) */
export const OPEN_FRIEND_ADD_EVENT = 'drewary:open-friend-add';
function openFriendAdd() {
  window.dispatchEvent(new Event(OPEN_FRIEND_ADD_EVENT));
}

const FRIEND_ADD_BUTTON_CLASS =
  'mt-1 inline-flex h-9 items-center gap-1.5 rounded-full border border-line bg-card px-4 text-[13px] text-ink transition hover:bg-slide focus-visible:outline-2 focus-visible:outline-brown';


/** 누르면 갈 곳 */
function newsPath(item) {
  if (item.type === 'diary') return `/friends/${item.authorId}/diaries/${item.id}`;
  if (item.type === 'comic') return `/friends/${item.authorId}?tab=comics`;
  return `/friends/${item.authorId}`;
}

export default function FriendNewsList({ className = '' }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [news, setNews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    listFriendNews()
      .then((items) => {
        if (!active) return;
        setNews(items);
      })
      .catch((loadError) => {
        if (active) setError(loadError?.message || '친구 소식을 불러오지 못했어요.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [retryKey]);

  // 다른 창·탭을 보다가 돌아오면 새 소식을 조용히 다시 불러온다 ("불러오는 중" 없이, 실패하면 보던 목록 유지)
  useEffect(() => {
    let active = true;
    let requesting = false; // focus와 visibilitychange가 함께 일어나도 한 번만 요청
    async function refresh() {
      if (requesting || document.visibilityState !== 'visible') return;
      requesting = true;
      try {
        const items = await listFriendNews();
        if (!active) return;
        setNews(items);
        setError(null);
      } catch (refreshError) {
        console.error('[Drewary] 친구 소식 새로고침 실패', refreshError);
      } finally {
        requesting = false;
      }
    }
    window.addEventListener('focus', refresh);
    document.addEventListener('visibilitychange', refresh); // 휴대폰에서 다른 앱을 보다가 돌아올 때
    return () => {
      active = false;
      window.removeEventListener('focus', refresh);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  async function openNews(item) {
    try {
      await markFriendNewsRead(item.notificationId);
      setNews((current) => current.filter((newsItem) => newsItem.notificationId !== item.notificationId));
    } catch (readError) {
      // 읽음 저장에 실패하면 다음 조회 때 다시 노출되도록 둔다.
      console.error('[Drewary] 친구 소식 읽음 처리 실패', readError);
    }
    navigate(newsPath(item), {
      state: { from: location.pathname + location.search },
    });
  }

  return (
    <div className={`relative rounded-[20px] border border-line bg-card ${className}`}>
      {/* 440px = 칸 84px × 5 + 구분선 1px × 4 + 위아래 여백 16px */}
      <div className="thin-scrollbar max-h-[440px] overflow-y-auto px-3 py-2 xl:absolute xl:inset-0 xl:max-h-none">
        {loading ? (
          <p role="status" className="flex h-full min-h-[200px] items-center justify-center text-[15px] text-ink-soft">
            친구 소식을 불러오는 중이에요…
          </p>
        ) : error ? (
          <div role="alert" className="flex min-h-[200px] flex-col items-center justify-center gap-3 px-4 text-center">
            <p className="text-[15px] text-ink-soft">{error}</p>
            <button
              type="button"
              onClick={() => setRetryKey((key) => key + 1)}
              className="rounded-full border border-line px-4 py-2 text-[14px] text-ink hover:bg-slide"
            >
              다시 시도
            </button>
          </div>
        ) : news.length === 0 ? (
          <div className="flex h-full min-h-[200px] flex-col items-center justify-center gap-1.5 px-4 text-center">
            <p className="text-[15px] text-ink-soft">아직 친구 소식이 없어요.</p>
            {/* 새 사용자는 처음에 항상 이 화면을 보므로 무엇을 하면 되는지 안내 + 바로 친구 추가 팝업 */}
            <p className="text-[13px] text-ink-soft/80">친구를 추가하면 친구의 일기와 만화 소식을 볼 수 있어요.</p>
            <button type="button" onClick={openFriendAdd} className={`${FRIEND_ADD_BUTTON_CLASS} mt-2`}>
              친구 추가하기
            </button>
          </div>
        ) : (
          <ul className="divide-y divide-line xl:grid xl:h-full xl:auto-rows-[calc(100%/4)]">
            {news.map((item) => (
              <li key={`${item.type}-${item.id}`} className="xl:min-h-0">
                <button
                  type="button"
                  onClick={() => openNews(item)}
                  className="flex h-[84px] w-full items-center gap-4 rounded-xl px-3 text-left transition hover:bg-slide/50 focus-visible:outline-2 focus-visible:outline-brown xl:h-full"
                >
                  <NewsBadge item={item} />
                  <span className="min-w-0">
                    <span className="block truncate text-[14px] text-ink-soft">
                      {/* 종류는 화면에 보이지 않고 스크린리더만 읽는다 (왼쪽 상자·아랫줄 문장으로 구분) */}
                      <span className="sr-only">{NEWS_TYPES[item.type].label}, </span>
                      {item.name} · {formatTimeAgo(item.createdAt)}
                    </span>
                    <span className="mt-0.5 block truncate text-[17px] font-normal text-dark">{item.title}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
