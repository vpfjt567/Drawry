import { useEffect, useState } from 'react';
import { getEmotionStats } from '../../api/diaryApi.js';
import { emotionColor } from '../../utils/emotionColors.js';

const RADIUS = 80;
const STROKE = 28;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
// 범례는 도넛 양옆에 나눠 놓는다: 많은 순서대로 왼쪽·오른쪽을 번갈아 채움 (1등 왼쪽, 2등 오른쪽 …)
// 감정은 최대 8가지라 한쪽에 4줄이면 모두 들어가고, 4줄 높이가 도넛 높이보다 낮아서 박스 높이는 늘 같다.
// 상자가 좁으면(340px 미만, index.css) 도넛을 위로 올리고 범례 두 칸을 아래에 놓는다.

/**
 * 메인 화면 '이달의 감정' (GET /diaries/emotion-stats)
 * - 도넛 차트를 가운데에 두고, 도넛 안에는 가장 많이 느낀 감정의 드로리 표정
 * - 범례는 도넛 양옆에 감정 이름·비율로 보여 줌 (감정이 늘어도 박스 높이는 그대로)
 * - 도넛 조각에 마우스를 올리면 "기쁨 8일" 표시
 * - month: 'YYYY-MM', refreshKey: 바뀌면 다시 불러옴 (일기를 새로 쓰거나 지웠을 때)
 */
export default function EmotionDonut({ month, refreshKey, className = '' }) {
  const [state, setState] = useState({ status: 'loading', stats: null });
  const [reloadCount, setReloadCount] = useState(0);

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
  }, [month, refreshKey, reloadCount]);

  const monthNumber = Number(month.slice(5, 7));
  const { status, stats } = state;
  const shown = stats ? stats.items.filter((item) => item.count > 0).sort((a, b) => b.count - a.count) : [];
  const total = shown.reduce((sum, item) => sum + item.count, 0);
  const topCategory = stats?.topCategory ?? 'calm';

  // 도넛 조각: 많은 순으로 12시 방향부터 시계 방향. 조각이 2개 이상이면 사이에 2px 틈
  const gap = shown.length > 1 ? 2 : 0;
  let offset = 0;
  const segments = shown.map((item) => {
    const length = (item.count / (total || 1)) * CIRCUMFERENCE;
    const segment = { ...item, start: offset, length: Math.max(length - gap, 0.5) };
    offset += length;
    return segment;
  });

  const percent = (count) => Math.round((count / (total || 1)) * 100);
  const leftItems = shown.filter((_, i) => i % 2 === 0);
  const rightItems = shown.filter((_, i) => i % 2 === 1);

  const legendList = (items, side) => (
    <ul className={`emotion-donut-list emotion-donut-list-${side} flex w-full max-w-[132px] min-w-0 flex-col gap-1.5`}>
      {items.map((item) => (
        <li key={item.category} className="flex h-5 min-w-0 items-center gap-1.5 text-[13px] text-dark">
          <span
            aria-hidden="true"
            className="h-2.5 w-2.5 shrink-0 rounded-full"
            style={{ backgroundColor: emotionColor(item.category) }}
          />
          <span className="min-w-0 truncate">{item.label}</span>
          <span className="ml-auto shrink-0 whitespace-nowrap tabular-nums text-ink-soft">{percent(item.count)}%</span>
        </li>
      ))}
    </ul>
  );

  const donut = (
    <div className="emotion-donut-chart relative h-[96px] w-[96px] shrink-0">
      <svg viewBox="0 0 200 200" className="h-full w-full -rotate-90" role="img" aria-label={`${monthNumber}월 감정 비율`}>
        <circle cx="100" cy="100" r={RADIUS} fill="none" stroke="var(--color-slide)" strokeWidth={STROKE} />
        {status === 'done' &&
          segments.map((segment) => (
            <circle
              key={segment.category}
              cx="100"
              cy="100"
              r={RADIUS}
              fill="none"
              stroke={emotionColor(segment.category)}
              strokeWidth={STROKE}
              strokeDasharray={`${segment.length} ${CIRCUMFERENCE}`}
              strokeDashoffset={-segment.start}
              className="transition-[stroke-dasharray] duration-500"
            >
              <title>{`${segment.label} ${percent(segment.count)}%`}</title>
            </circle>
          ))}
      </svg>
      <img
        src={`/img/drori/${shown.length ? topCategory : 'calm'}.svg`}
        alt=""
        className={`emotion-donut-face absolute left-1/2 top-1/2 h-[44px] w-[44px] -translate-x-1/2 -translate-y-1/2 object-contain ${
          status === 'loading' ? 'animate-pulse opacity-60' : ''
        }`}
        draggable={false}
      />
    </div>
  );

  const hasData = status === 'done' && shown.length > 0;

  return (
    <div className="emotion-donut-container">
      <div className={`emotion-donut-card flex flex-col gap-3 rounded-[20px] border border-line bg-card px-4 py-4 ${className}`}>
        {/* 위: 가장 많이 느낀 감정 + 총 일수 (한 줄, 길면 말줄임). 기록이 있을 때만 */}
        {hasData && (
          <p className="emotion-donut-summary min-w-0 truncate text-center text-[13px] leading-5 text-ink-soft">
            {monthNumber}월 가장 많이 느낀 감정 · <strong className="font-semibold text-ink">{shown[0].label}</strong> · 총 {total}일
          </p>
        )}

        {hasData ? (
          // 가운데 도넛 + 양옆 범례 (좁으면 index.css에서 도넛 위·범례 아래로 바뀜)
          <div className="emotion-donut-body grid min-w-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-x-3">
            <div className="emotion-donut-side-left flex min-w-0 justify-end">{legendList(leftItems, 'left')}</div>
            <div className="emotion-donut-center flex justify-center">{donut}</div>
            <div className="emotion-donut-side-right flex min-w-0 justify-start">{legendList(rightItems, 'right')}</div>
          </div>
        ) : (
          // 불러오는 중·실패·기록 없음: 도넛 + 안내 문구를 상자 세로 가운데에
          // (py-4 = 요약 줄 20px + 간격 12px를 위아래로 나눈 값 → 상자 높이는 기록이 있을 때와 같다)
          <div className="flex min-w-0 items-center gap-4 py-4">
            {donut}
            <div className="min-w-0 flex-1">
              {status === 'loading' && (
                <div className="space-y-3" aria-hidden="true">
                  <span className="block h-4 w-full max-w-32 animate-pulse rounded-full bg-slide" />
                  <span className="block h-4 w-full max-w-24 animate-pulse rounded-full bg-slide" />
                  <span className="block h-4 w-full max-w-28 animate-pulse rounded-full bg-slide" />
                </div>
              )}
              {status === 'error' && (
                <div role="alert" className="flex flex-col items-start gap-2">
                  <p className="text-[14px] break-keep text-ink-soft">감정 통계를 불러오지 못했어요.</p>
                  <button
                    type="button"
                    onClick={() => setReloadCount((count) => count + 1)}
                    className="rounded-full border border-line px-4 py-1.5 text-[14px] text-ink hover:bg-slide"
                  >
                    다시 시도
                  </button>
                </div>
              )}
              {status === 'done' && shown.length === 0 && (
                <p className="text-[14px] leading-snug break-keep text-ink-soft">
                  {monthNumber}월에는 아직 감정 기록이 없어요. 일기를 쓰면 드로리가 감정을 모아 둘게요.
                </p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
