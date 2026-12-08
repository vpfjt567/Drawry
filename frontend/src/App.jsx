
import './App.css';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AlertProvider } from './components/AlertDialog.jsx';
import AuthListener from './components/AuthListener.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import DiaryWritePage from './pages/DiaryWritePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import MainPage from './pages/MainPage.jsx';

export default function App() {
  return (
    <AlertProvider>
      <AuthListener />
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        {/* 로그인한 사용자만 */}
        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<MainPage />} />
          <Route path="/diary/new" element={<DiaryWritePage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AlertProvider>
  );
}
