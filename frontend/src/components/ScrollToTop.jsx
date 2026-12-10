import { useEffect } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';

/**
 * 다른 화면으로 이동하면 맨 위에서 보이게 한다. (예: 계정 설정 저장 → 마이페이지)
 * - 주소의 경로(pathname)가 바뀔 때만. 마이페이지 탭(?tab=)처럼 같은 화면 안의 변경은 그대로 둔다
 * - 브라우저 뒤로/앞으로 가기(POP)는 브라우저가 기억한 위치를 그대로 둔다
 */
export default function ScrollToTop() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();

  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0);
  }, [pathname, navigationType]);

  return null;
}
