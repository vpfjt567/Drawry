
import './App.css';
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

        {/* 로그인한 사용자만 접근 가능 */}
        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<HomePage />} />
        </Route>

        {/* 잘못된 경로는 메인으로 이동 */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
