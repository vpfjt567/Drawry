import { useEffect, useState } from 'react';
import { getEmotionStats } from '../../api/diaryApi.js';
import { emotionColor } from '../../utils/emotionColors.js';

const RADIUS = 80;
const STROKE = 28;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
// 범례는 두 칸으로 나눠 왼쪽→오른쪽, 위→아래 순서로 많은 감정부터 채운다.
// 감정은 최대 8가지라 4줄이면 모두 들어가고, 4줄 높이가 도넛 높이(140px)보다 낮아서 박스 높이는 늘 같다.

/**
 * 메인 화면 '이달의 감정' (GET /diaries/emotion-stats)
 * - 도넛 차트로 감정 비율을 보여 주고, 가운데에는 가장 많이 느낀 감정의 드로리 표정
 * - 범례는 두 칸에 나온 감정을 모두 이름·일수·비율로 보여 줌 (감정이 늘어도 박스 높이는 그대로)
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

  return (
    <div className="emotion-donut-container">
      <div className={`emotion-donut-card flex flex-col items-center gap-2 rounded-[20px] border border-line bg-card px-4 py-4 ${className}`}>
      {/* 도넛 + 가운데 드로리 */}
      <div className="emotion-donut-visual flex shrink-0 flex-col items-center gap-1">
      <p className="h-4 text-[12px] font-medium leading-4 text-ink-soft">
        {status === 'done' ? `총 ${total}일` : '\u00a0'}
      </p>
      <div className="emotion-donut-chart relative h-[108px] w-[108px]">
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
          className={`emotion-donut-face absolute left-1/2 top-1/2 h-[50px] w-[50px] -translate-x-1/2 -translate-y-1/2 object-contain ${
            status === 'loading' ? 'animate-pulse opacity-60' : ''
          }`}
          draggable={false}
        />
      </div>
      </div>

      {/* 범례·안내 (모바일: 상자 너비 전체) */}
      <div className="emotion-donut-legend w-full min-w-0">
        {status === 'loading' && (
          <div className="space-y-2" aria-hidden="true">
            <span className="block h-3 w-32 animate-pulse rounded-full bg-slide" />
            <span className="block h-3 w-24 animate-pulse rounded-full bg-slide" />
          </div>
        )}

        {status === 'error' && (
          <div role="alert" className="flex h-full flex-col items-center justify-center gap-1">
            <p className="text-center text-[12px] leading-tight text-ink-soft">불러오지 못했어요.</p>
            <button
              type="button"
              onClick={() => setReloadCount((count) => count + 1)}
              className="rounded-full border border-line px-3 py-0.5 text-[12px] text-ink hover:bg-slide"
            >
              다시 시도
            </button>
          </div>
        )}

        {status === 'done' && shown.length === 0 && (
          <p className="emotion-donut-summary text-center text-[14px] leading-snug text-ink-soft">
            {monthNumber}월에는 아직 감정 기록이 없어요.
            <br />
            일기를 쓰면 드로리가 감정을 모아 둘게요.
          </p>
        )}

        {status === 'done' && shown.length > 0 && (
          <>
            <p className="mb-1 shrink-0 text-center text-[12px] leading-4 text-ink-soft">
              가장 많이 느낀 감정: <strong className="font-semibold text-ink">{shown[0].label}</strong>
            </p>
            <div className="emotion-donut-list-scroll">
              <ul className="emotion-donut-list grid grid-cols-2 gap-x-3 gap-y-1" aria-label={`${monthNumber}월 감정 순위`}>
                {shown.map((item) => (
                  <li key={item.category} className="flex h-5 min-w-0 items-center gap-1.5 text-[12px] text-dark">
                    <span
                      aria-hidden="true"
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: emotionColor(item.category) }}
                    />
                    <span className="min-w-0 truncate">{item.label}</span>
                    <span className="ml-auto shrink-0 whitespace-nowrap tabular-nums text-ink-soft">
                      {percent(item.count)}%
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </div>
      </div>
    </div>
  );
}
