import { useSelector } from 'react-redux';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import LoadingScreen from '../LoadingScreen.jsx';

/**
 * 로그인한 사용자만 들어갈 수 있는 페이지를 감싼다.
 * - 로그인 안 했으면 /login
 * - 내 프로필을 불러오는 동안은 로딩 화면
 * - 가입 설정(닉네임·태어난 해·성별·그림체)을 아직 안 했으면 /onboarding
 *   (프로필을 못 불러왔으면 막지 않고 그대로 보여 준다)
 */
export default function ProtectedRoute() {
  const location = useLocation();
  const sessionStatus = useSelector((state) => state.auth.sessionStatus);
  const profile = useSelector((state) => state.auth.profile);
  const profileStatus = useSelector((state) => state.auth.profileStatus);

  if (sessionStatus === 'loading') return <LoadingScreen />;
  if (sessionStatus === 'signedOut') return <Navigate to="/login" replace />;
  if (!profile && (profileStatus === 'idle' || profileStatus === 'loading')) return <LoadingScreen />;
  if (profile && !profile.onboarding_completed && location.pathname !== '/onboarding') {
    return <Navigate to="/onboarding" replace />;
  }
  return <Outlet />;
}
