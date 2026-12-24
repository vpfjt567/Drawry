import { useCallback, useEffect, useState } from 'react';
import { listFriendWeeklyComics } from '../../api/weeklyComicApi.js';
import { mergeImageUrls, useImageRefresh } from '../../utils/imageRefresh.js';
import ComicGrid from './ComicGrid.jsx';

/**
 * 친구 마이페이지의 "한주 만화" 탭 (보기 전용)
 * - GET /friends/{id}/weekly-comics: 친구가 공개한 만화만
 * - 누르면 한주 만화 팝업. 공개 설정·삭제 버튼은 없음
 */
export default function FriendComicTab({ friendId }) {
  const [state, setState] = useState({ status: 'loading', comics: [] }); // loading | done | error

  const load = useCallback(() => {
    let active = true;
    setState({ status: 'loading', comics: [] });
    listFriendWeeklyComics(friendId)
      .then((comics) => active && setState({ status: 'done', comics }))
      .catch((error) => {
        console.error('[Drewary] 친구 한주 만화 실패', error);
        if (active) setState({ status: 'error', comics: [] });
      });
    return () => {
      active = false;
    };
  }, [friendId]);
  useEffect(load, [load]);

  // 그림 주소가 만료되면 주소만 새로 받는다
  useImageRefresh(async () => {
    const fresh = await listFriendWeeklyComics(friendId);
    setState((current) => ({ ...current, comics: mergeImageUrls(current.comics, fresh) }));
  });

  if (state.status === 'loading') {
    return (
      <p role="status" className="flex min-h-[240px] items-center justify-center rounded-[20px] border border-line bg-card text-[15px] text-ink-soft">
        한주 만화를 불러오는 중…
      </p>
    );
  }
  if (state.status === 'error') {
    return (
      <div role="alert" className="flex min-h-[240px] flex-col items-center justify-center gap-4 rounded-[20px] border border-line bg-card">
        <p className="text-[15px] text-accent">한주 만화를 불러오지 못했어요.</p>
        <button
          type="button"
          onClick={load}
          className="h-10 rounded-full border border-line bg-white px-4 text-[15px] text-ink hover:border-ink-soft"
        >
          다시 시도
        </button>
      </div>
    );
  }
  return <ComicGrid comics={state.comics} emptyMessage="아직 공개한 한주 만화가 없어요." />;
}
