import { Navigate, useParams, useSearchParams } from 'react-router-dom';
import DiaryEditor from '../components/diary/DiaryEditor.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { addDays, isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/**
 * 일기 쓰기 (/diary/new?date=YYYY-MM-DD)
 * - 날짜가 없거나 잘못됐거나 미래면 → 오늘로
 * - 그 날짜에 이미 일기가 있으면 → 그 일기 수정 화면으로 (날짜당 1개)
 */
export default function DiaryWritePage() {
  const [searchParams] = useSearchParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const requested = searchParams.get('date');

  if (!isValidDateKey(requested) || isFuture(requested)) {
    return <Navigate to={`/diary/new?date=${todayKey()}`} replace />;
  }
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
      <DiaryEditor key="new" date={requested} />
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
