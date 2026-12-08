import { useRef } from 'react';
import { Navigate, useParams, useSearchParams } from 'react-router-dom';
import DiaryEditor from '../components/diary/DiaryEditor.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/**
 * 일기 쓰기 (/diary/new?date=YYYY-MM-DD)
 * - 날짜가 없거나 잘못됐거나 미래면 → 오늘로
 * - 그 날짜에 이미 일기가 있으면 → 그 일기 수정 화면으로 (날짜당 1개)
 */
export default function DiaryWritePage() {
  const [searchParams] = useSearchParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const requested = searchParams.get('date');
  const existingRef = useRef({ date: null, diary: null });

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
  // "이미 일기가 있는 날짜인지"는 주소의 날짜가 바뀔 때만 확인한다.
  // 저장하기를 누르면 새 일기가 store에 먼저 들어가고 메인 이동은 조금 뒤에 반영되는데,
  // 그 사이 다시 확인하면 방금 저장한 일기의 수정 화면으로 잘못 이동하기 때문이다.
  if (existingRef.current.date !== requested) {
    existingRef.current = { date: requested, diary: diaries.find((diary) => diary.date === requested) };
  }
  const existing = existingRef.current.diary;
  if (existing) return <Navigate to={`/diary/${existing.id}/edit`} replace />;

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
