import { useEffect, useState } from 'react';
import { Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { getDiaryImageUsage } from '../api/diaryApi.js';
import { useAlert } from '../components/AlertDialog.jsx';
import DiaryEditor from '../components/diary/DiaryEditor.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { IMAGE_QUOTA_ALERT } from '../store/diarySlice.js';
import { addDays, isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/**
 * 일기 쓰기 (/diary/new?date=YYYY-MM-DD)
 * - 날짜가 없거나 잘못됐거나 미래면 → 오늘로
 * - 그 날짜에 이미 일기가 있으면 → 그 일기 수정 화면으로 (날짜당 1개)
 */
export default function DiaryWritePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const showAlert = useAlert();
  const [searchParams] = useSearchParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const requested = searchParams.get('date');
  const [quotaStatus, setQuotaStatus] = useState('loading');
  const [quotaError, setQuotaError] = useState(null);
  const [remainingTokens, setRemainingTokens] = useState(null);

  async function loadImageQuota() {
    setQuotaStatus('loading');
    setQuotaError(null);
    try {
      const usage = await getDiaryImageUsage();
      setRemainingTokens(usage.remaining);
      setQuotaStatus('succeeded');
    } catch (loadError) {
      setQuotaError(loadError);
      setQuotaStatus('failed');
    }
  }

  useEffect(() => {
    loadImageQuota();
  }, []);

  useEffect(() => {
    if (quotaStatus === 'succeeded' && remainingTokens <= 0) {
      showAlert(IMAGE_QUOTA_ALERT);
      navigate('/', { replace: true });
    }
  }, [quotaStatus, remainingTokens, showAlert, navigate]);

  if (!isValidDateKey(requested) || isFuture(requested)) {
    return <Navigate to={`/diary/new?date=${todayKey()}`} replace />;
  }
  if (quotaStatus === 'loading') {
    return (
      <MainLayout>
        <div role="status" className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center text-[16px] text-ink-soft">
          그림 생성 가능 횟수를 확인하고 있어요…
        </div>
      </MainLayout>
    );
  }
  if (quotaStatus === 'failed') {
    return (
      <MainLayout>
        <div role="alert" className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center">
          <p className="text-[16px] leading-[1.7] text-ink-soft">
            {quotaError?.message || '그림 생성 가능 횟수를 확인하지 못했어요.'}
          </p>
          <button
            type="button"
            onClick={loadImageQuota}
            className="mt-6 h-10 rounded-full bg-brown px-5 text-[15px] font-medium text-white transition hover:bg-brown-hover"
          >
            다시 시도
          </button>
        </div>
      </MainLayout>
    );
  }
  if (remainingTokens <= 0) return null;
  // 목록을 받아야 그 날짜에 일기가 있는지 알 수 있다
  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }
  // 요청 날짜에 이미 일기가 있으면 가장 가까운 작성 가능한 과거 날짜를 선택한다.
  const occupiedDates = new Set(diaries.map((diary) => diary.date));
  let availableDate = requested;
  for (let attempt = 0; occupiedDates.has(availableDate) && attempt <= diaries.length; attempt += 1) {
    availableDate = addDays(availableDate, -1);
  }
  if (availableDate !== requested) return <Navigate to={`/diary/new?date=${availableDate}`} replace />;

  return (
    <MainLayout>
      {/* key 고정: 쓰기 중 날짜만 바꾸면 입력한 내용이 유지된다 */}
      <DiaryEditor key="new" date={requested} initialContent={location.state?.draftContent ?? ''} />
    </MainLayout>
  );
}

/**
 * 일기 수정 (/diary/:diaryId/edit)
 * 그림이 생성된 뒤의 쓰기 화면과 같은 상태로 시작한다. 없는 일기면 메인으로.
 */
export function DiaryEditPage() {
  const { diaryId } = useParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const diary = diaries.find((item) => item.id === diaryId);

  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }
  if (!diary) return <Navigate to="/" replace />;

  return (
    <MainLayout>
      {/* key = 일기 id: 다른 일기로 옮기면 입력 칸을 그 일기 내용으로 새로 채운다 */}
      <DiaryEditor key={diary.id} date={diary.date} diary={diary} />
    </MainLayout>
  );
}
