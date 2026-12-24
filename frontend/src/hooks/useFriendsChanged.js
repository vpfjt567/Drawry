import { useEffect, useRef } from 'react';

const FRIENDS_CHANGED_EVENT = 'drewary:friends-changed';

/** 친구가 늘거나 줄었음을 알린다 (친구 삭제, 요청 수락). 팝업 뒤에 보이는 화면의 친구 수·목록을 맞추는 데 쓴다 */
export function notifyFriendsChanged() {
  window.dispatchEvent(new Event(FRIENDS_CHANGED_EVENT));
}

/** 친구가 바뀌면 callback을 부른다 */
export default function useFriendsChanged(callback) {
  const callbackRef = useRef(callback);
  useEffect(() => {
    callbackRef.current = callback;
  });
  useEffect(() => {
    const handle = () => callbackRef.current();
    window.addEventListener(FRIENDS_CHANGED_EVENT, handle);
    return () => window.removeEventListener(FRIENDS_CHANGED_EVENT, handle);
  }, []);
}
