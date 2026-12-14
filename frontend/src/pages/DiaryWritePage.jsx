import { useEffect, useRef, useState } from 'react';
import { useDispatch } from 'react-redux';
import { Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import DiaryEditor from '../components/diary/DiaryEditor.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { fetchDiaries, removeDiary } from '../store/diarySlice.js';
import { addDays, isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/**
 * 일기 쓰기 (/diary/new?date=YYYY-MM-DD)
 * - 날짜가 없거나 잘못됐거나 미래면 → 오늘로
 * - 그 날짜에 이미 일기가 있으면 → 그 일기 수정 화면으로 (날짜당 1개)
 */
export default function DiaryWritePage() {
  const dispatch = useDispatch();
  const location = useLocation();
  const navigate = useNavigate();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const [searchParams] = useSearchParams();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const requested = searchParams.get('date');
  const requestedDraft = diaries.find((diary) => diary.date === requested && diary.status === 'draft');
  const [acceptedDraftId, setAcceptedDraftId] = useState(location.state?.resumedDraftId ?? null);
  const [discardedDraftId, setDiscardedDraftId] = useState(location.state?.discardedDraftId ?? null);
  const [draftPromptLoading, setDraftPromptLoading] = useState(false);
  const promptingDraftId = useRef(null);
  const canResumeRequestedDraft = Boolean(
    requestedDraft &&
      (acceptedDraftId === requestedDraft.id || location.state?.resumedDraftId === requestedDraft.id),
  );

  // Refresh on entry so drafts saved earlier in this SPA session are available to resume.
  useEffect(() => {
    if (isValidDateKey(requested) && !isFuture(requested)) dispatch(fetchDiaries());
  }, [dispatch, requested]);

  useEffect(() => {
    if (!loaded || !requestedDraft || acceptedDraftId === requestedDraft.id || discardedDraftId === requestedDraft.id) return;
    if (location.state?.resumedDraftId === requestedDraft.id) {
      setAcceptedDraftId(requestedDraft.id);
      return;
    }
    if (promptingDraftId.current === requestedDraft.id) return;
    promptingDraftId.current = requestedDraft.id;
    setDraftPromptLoading(true);
    (async () => {
      try {
        const resume = await confirm({
          title: '이전에 작성하던 일기가 있습니다.',
          message: '이어서 작성할까요?',
          confirmLabel: '이어쓰기',
          cancelLabel: '새로 작성',
        });
        if (resume) {
          setAcceptedDraftId(requestedDraft.id);
        } else {
          await dispatch(removeDiary(requestedDraft.id)).unwrap();
          setDiscardedDraftId(requestedDraft.id);
        }
      } catch (error) {
        promptingDraftId.current = null;
        showAlert({ title: '초안을 처리하지 못했어요', message: error?.message || '잠시 후 다시 시도해 주세요.' });
        navigate('/', { replace: true });
      } finally {
        setDraftPromptLoading(false);
      }
    })();
  }, [loaded, requestedDraft, acceptedDraftId, discardedDraftId, location.state?.resumedDraftId, confirm, dispatch, showAlert, navigate]);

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
  if (draftPromptLoading || (requestedDraft && acceptedDraftId !== requestedDraft.id && discardedDraftId !== requestedDraft.id)) {
    return (
      <MainLayout>
        <div role="status" className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center text-[16px] text-ink-soft">
          작성 중인 일기를 확인하고 있어요…
        </div>
      </MainLayout>
    );
  }
  // completed 일기가 있는 날짜에는 새 원고를 만들 수 없지만, draft는 이어서 작성할 수 있다.
  const occupiedDates = new Set(diaries.filter((diary) => diary.status !== 'draft').map((diary) => diary.date));
  let availableDate = requested;
  for (let attempt = 0; occupiedDates.has(availableDate) && attempt <= diaries.length; attempt += 1) {
    availableDate = addDays(availableDate, -1);
  }
  if (availableDate !== requested) return <Navigate to={`/diary/new?date=${availableDate}`} replace />;

  return (
    <MainLayout>
      {/* 날짜별 key: 기존 draft를 불러오고 날짜를 바꾸면 해당 날짜 원고로 전환한다 */}
      <DiaryEditor
        key={requestedDraft?.id ?? requested}
        date={requested}
        initialTitle={canResumeRequestedDraft ? requestedDraft.title : ''}
        initialContent={canResumeRequestedDraft ? requestedDraft.content : location.state?.draftContent ?? ''}
        initialVisibility={canResumeRequestedDraft ? requestedDraft.visibility : undefined}
      />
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
