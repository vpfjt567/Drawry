import { Navigate, Route, Routes } from 'react-router-dom';
import AuthListener from './components/AuthListener.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import HomePage from './pages/HomePage.jsx';
import LoginPage from './pages/LoginPage.jsx';

export default function App() {
  return (
    <>
      <AuthListener />
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        {/* 로그인한 사용자만 */}
        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<HomePage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
