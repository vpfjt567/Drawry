import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { listFriendDiaryFeed } from '../../api/friendApi.js';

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
 * 친구의 일기 목록.
 * 넓은 화면(xl, 1280px 이상)에서는 목록 상자 높이를 옆의 "한주 만화" 슬라이드와 똑같이 맞춘다.
 *  - 목록이 짧아도(예: 3개) 상자는 같은 높이를 유지하고,
 *  - 칸 높이는 상자 높이의 1/5 → 항상 5개가 꽉 차게 보이고, 6번째부터는 상자 안에서 스크롤된다.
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
    <span
      aria-label={otherYear ? `${year}년 ${month}월 ${day}일` : `${month}월 ${day}일`}
      className="flex h-[52px] w-[52px] shrink-0 flex-col items-center justify-center rounded-xl bg-slide leading-none"
    >
      <span className={`text-ink-soft ${otherYear ? 'text-[10px] tracking-tight' : 'text-[11px]'}`}>
        {otherYear ? `${year}.${month}` : `${month}월`}
      </span>
      <span className="mt-1 font-serif text-[22px] text-ink">{day}</span>
    </span>
  );
}

export default function FriendDiaryList({ className = '' }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [friendDiaries, setFriendDiaries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    listFriendDiaryFeed()
      .then((items) => {
        if (active) setFriendDiaries(items);
      })
      .catch((loadError) => {
        if (active) setError(loadError?.message || '친구의 일기를 불러오지 못했어요.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [retryKey]);

  return (
    <div className={`relative rounded-[20px] border border-line bg-card ${className}`}>
      {/* 440px = 칸 84px × 5 + 구분선 1px × 4 + 위아래 여백 16px */}
      <div className="thin-scrollbar max-h-[440px] overflow-y-auto px-3 py-2 xl:absolute xl:inset-0 xl:max-h-none">
        {loading ? (
          <p role="status" className="flex h-full min-h-[200px] items-center justify-center text-[15px] text-ink-soft">
            친구의 일기를 불러오는 중이에요…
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
        ) : friendDiaries.length === 0 ? (
          <p className="flex h-full min-h-[200px] items-center justify-center text-[15px] text-ink-soft">
            아직 친구의 공개 일기가 없어요.
          </p>
        ) : (
          <ul className="divide-y divide-line xl:grid xl:h-full xl:auto-rows-[20%]">
            {friendDiaries.map((item) => (
              <li key={item.id} className="xl:min-h-0">
                <button
                  type="button"
                  onClick={() => navigate(`/friends/${item.authorId}/diaries/${item.id}`, {
                    state: { from: location.pathname + location.search },
                  })}
                  className="flex h-[84px] w-full items-center gap-4 rounded-xl px-3 text-left transition hover:bg-slide/50 focus-visible:outline-2 focus-visible:outline-brown xl:h-full"
                >
                  <DateBadge dateKey={item.diaryDate} />
                  <span className="min-w-0">
                    <span className="block text-[14px] text-ink-soft">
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
