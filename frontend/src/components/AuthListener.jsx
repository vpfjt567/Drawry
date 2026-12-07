import { useEffect } from 'react';
import { useDispatch } from 'react-redux';
import { supabase } from '../api/supabaseClient.js';
import { fetchMe, signedIn, signedOut } from '../store/authSlice.js';

/**
 * Supabase 로그인 상태를 Redux에 반영한다. 화면에는 아무것도 그리지 않는다.
 * - 첫 로드(INITIAL_SESSION), 로그인(SIGNED_IN) → 백엔드 /users/me 로 프로필 조회
 * - 로그아웃(SIGNED_OUT) → 상태 초기화
 */
export default function AuthListener() {
  const dispatch = useDispatch();

  useEffect(() => {
    if (!supabase) {
      dispatch(signedOut());
      return undefined;
    }

    let lastUserId = null;
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      if (!session) {
        lastUserId = null;
        dispatch(signedOut());
        return;
      }
      const meta = session.user.user_metadata ?? {};
      const accountName = meta.name || meta.full_name || meta.nickname || meta.preferred_username || null;
      const accountEmail = session.user.email || meta.email || null;
      dispatch(signedIn({ accountName, accountEmail }));
      // 토큰 갱신(TOKEN_REFRESHED) 때마다 프로필을 다시 부르지 않도록, 사용자가 바뀔 때만 조회
      if (session.user.id !== lastUserId) {
        lastUserId = session.user.id;
        // Supabase 권장: 콜백 안에서 바로 비동기 호출하지 않고 다음 틱으로 넘긴다
        setTimeout(() => dispatch(fetchMe(session.access_token)), 0);
      }
    });

    return () => data.subscription.unsubscribe();
  }, [dispatch]);

  return null;
}
