
import './App.css';
import { useDispatch } from 'react-redux';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AlertProvider } from './components/AlertDialog.jsx';
import AuthListener from './components/auth/AuthListener.jsx';
import ProtectedRoute from './components/auth/ProtectedRoute.jsx';
import ScrollToTop from './components/ScrollToTop.jsx';
import DiaryDetailPage from './pages/DiaryDetailPage.jsx';
import FriendDiaryDetailPage from './pages/FriendDiaryDetailPage.jsx';
import DiaryWritePage from './pages/DiaryWritePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import AccountSettingsPage from './pages/AccountSettingsPage.jsx';
import FriendListPage from './pages/FriendListPage.jsx';
import FriendProfilePage from './pages/FriendProfilePage.jsx';
import MainPage from './pages/MainPage.jsx';
import MyPage from './pages/MyPage.jsx';
import OnboardingPage from './pages/OnboardingPage.jsx';
import { refreshDiaryImages } from './store/diarySlice.js';
import { useImageRefresh } from './utils/imageRefresh.js';

export default function App() {
  const dispatch = useDispatch();
  useImageRefresh(() => dispatch(refreshDiaryImages())); // 나의 일기 그림 주소가 만료되면 새로 받기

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
          <Route path="/diary/new" element={<DiaryWritePage key="new" />} />
          <Route path="/friends/:friendId" element={<FriendProfilePage />} />
          <Route path="/friends/:friendId/diaries/:diaryId" element={<FriendDiaryDetailPage />} />
          <Route path="/diary/:diaryId" element={<DiaryDetailPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AlertProvider>
  );
}
