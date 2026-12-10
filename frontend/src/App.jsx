
import './App.css';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AlertProvider } from './components/AlertDialog.jsx';
import AuthListener from './components/AuthListener.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import ScrollToTop from './components/ScrollToTop.jsx';
import DiaryDetailPage from './pages/DiaryDetailPage.jsx';
import FriendDiaryDetailPage from './pages/FriendDiaryDetailPage.jsx';
import DiaryWritePage, { DiaryEditPage } from './pages/DiaryWritePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import AccountSettingsPage from './pages/AccountSettingsPage.jsx';
import FriendListPage from './pages/FriendListPage.jsx';
import FriendProfilePage from './pages/FriendProfilePage.jsx';
import MainPage from './pages/MainPage.jsx';
import MyPage from './pages/MyPage.jsx';
import OnboardingPage from './pages/OnboardingPage.jsx';

export default function App() {
  return (
    <AlertProvider>
      <AuthListener />
      <ScrollToTop />
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        {/* 로그인한 사용자만 */}
        <Route element={<ProtectedRoute />}>
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/" element={<MainPage />} />
          <Route path="/mypage" element={<MyPage />} />
          <Route path="/mypage/settings" element={<AccountSettingsPage />} />
          <Route path="/mypage/friends" element={<FriendListPage />} />
          <Route path="/diary/new" element={<DiaryWritePage />} />
          <Route path="/friends/:friendId" element={<FriendProfilePage />} />
          <Route path="/friends/:friendId/diaries/:diaryId" element={<FriendDiaryDetailPage />} />
          <Route path="/diary/:diaryId" element={<DiaryDetailPage />} />
          <Route path="/diary/:diaryId/edit" element={<DiaryEditPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AlertProvider>
  );
}
