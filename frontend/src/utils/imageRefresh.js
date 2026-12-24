/**
 * 그림 주소 자동 갱신.
 * 일기·한주 만화 그림의 주소(image_url)는 백엔드가 주는 임시 주소라 최대 1시간 뒤 만료된다.
 * 화면을 오래 켜 두면 그 뒤에 불러오는 그림이 깨지므로, 그림을 불러오지 못하면 목록을 조용히 다시 받아 주소만 바꾼다.
 *
 * 그림 실패(FadeImage onError) → requestImageRefresh() → useImageRefresh()로 등록한 화면들이 새 주소를 받음
 */
import { useEffect, useRef } from 'react';

const EVENT_NAME = 'drewary:image-expired';
// 그림이 정말 없는 경우(삭제 등)에도 계속 다시 부르지 않도록 30초에 한 번만
const MIN_INTERVAL_MS = 30_000;
let lastRequestedAt = -Infinity;

/** 그림을 불러오지 못했을 때 부른다. 여러 장이 한꺼번에 실패해도 한 번만 알린다 */
export function requestImageRefresh() {
  const now = Date.now();
  if (now - lastRequestedAt < MIN_INTERVAL_MS) return;
  lastRequestedAt = now;
  window.dispatchEvent(new Event(EVENT_NAME));
}

/** 그림 주소가 만료되면 reload를 부른다. reload는 로딩 표시 없이 주소만 바꿔야 한다. 실패하면 지금 화면을 그대로 둔다 */
export function useImageRefresh(reload) {
  const reloadRef = useRef(reload);
  useEffect(() => {
    reloadRef.current = reload;
  });
  useEffect(() => {
    async function handleExpired() {
      try {
        await reloadRef.current();
      } catch (error) {
        console.error('[Drewary] 그림 주소 갱신 실패', error);
      }
    }
    window.addEventListener(EVENT_NAME, handleExpired);
    return () => window.removeEventListener(EVENT_NAME, handleExpired);
  }, []);
}

/** items의 내용·순서는 그대로 두고 imageUrl만 freshItems(같은 id)의 새 주소로 바꾼다 */
export function mergeImageUrls(items, freshItems) {
  const urls = new Map(freshItems.map((item) => [item.id, item.imageUrl]));
  return items.map((item) => {
    const imageUrl = urls.get(item.id);
    return imageUrl && imageUrl !== item.imageUrl ? { ...item, imageUrl } : item;
  });
}
