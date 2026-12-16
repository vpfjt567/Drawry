import { useEffect, useState } from 'react';
import { getEmotionStats } from '../../api/diaryApi.js';

/**
 * 마이페이지 달력 제목 옆 '이달의 감정' (GET /diaries/emotion-stats)
 * - 그 달에 나온 감정만 많은 순서로 드로리 얼굴 + 횟수로 보여 준다
 * - 가장 많은 감정은 배경을 칠해 강조
 * - month: 'YYYY-MM' (달력에서 보고 있는 달, 달을 넘기면 다시 불러옴)
 */
export default function EmotionStatsBar({ month, className = '' }) {
  const [state, setState] = useState({ status: 'loading', stats: null });

  useEffect(() => {
    let active = true;
    setState({ status: 'loading', stats: null });
    getEmotionStats(month)
      .then((stats) => {
        if (active) setState({ status: 'done', stats });
      })
      .catch((error) => {
        console.error('[Drewary] 감정 통계 조회 실패', error);
        if (active) setState({ status: 'error', stats: null });
      });
    return () => {
      active = false;
    };
  }, [month]);

  const monthNumber = Number(month.slice(5, 7));
  const { status, stats } = state;
  const shown = stats ? stats.items.filter((item) => item.count > 0).sort((a, b) => b.count - a.count) : [];
  const top = stats?.items.find((item) => item.category === stats.topCategory);

  return (
    <div
      role="group"
      aria-label={`${monthNumber}월의 감정`}
      className={`flex min-w-0 items-center gap-3 ${className}`}
    >
      <span className="shrink-0 text-[13px] text-ink-soft">{monthNumber}월의 감정</span>

      {status === 'loading' && <span className="h-9 w-40 animate-pulse rounded-full bg-slide" aria-hidden="true" />}

      {status === 'error' && <span className="text-[13px] text-ink-soft">불러오지 못했어요</span>}

      {status === 'done' && shown.length === 0 && (
        <span className="text-[13px] text-ink-soft">아직 감정 기록이 없어요</span>
      )}

      {status === 'done' && shown.length > 0 && (
        <ul className="flex min-w-0 flex-wrap items-center gap-1.5" aria-label={top ? `가장 많은 감정: ${top.label}` : undefined}>
          {shown.map((item) => {
            const isTop = item.category === stats.topCategory;
            return (
              <li
                key={item.category}
                title={`${item.label} ${item.count}번`}
                className={`flex h-9 items-center gap-1 rounded-full pl-1 pr-2.5 text-[13px] ${
                  isTop ? 'bg-slide font-semibold text-ink' : 'text-ink-soft'
                }`}
              >
                <img
                  src={`/img/drori/${item.category}.svg`}
                  alt=""
                  className={`${isTop ? 'h-8 w-8' : 'h-7 w-7'} shrink-0 object-contain`}
                  draggable={false}
                />
                <span className="sr-only">{item.label}</span>
                <span aria-label={`${item.count}번`}>{item.count}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
