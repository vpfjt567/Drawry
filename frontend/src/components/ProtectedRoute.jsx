import { useSelector } from 'react-redux';
import { Navigate, Outlet } from 'react-router-dom';
import LoadingScreen from './LoadingScreen.jsx';

/** 로그인한 사용자만 들어갈 수 있는 페이지를 감싼다. 로그인 안 했으면 /login 으로 보낸다. */
export default function ProtectedRoute() {
  const sessionStatus = useSelector((state) => state.auth.sessionStatus);

  if (sessionStatus === 'loading') return <LoadingScreen />;
  if (sessionStatus === 'signedOut') return <Navigate to="/login" replace />;
  return <Outlet />;
}
