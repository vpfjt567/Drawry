import { useEffect, useRef, useState } from 'react';
import { useDispatch } from 'react-redux';
import { Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import DiaryEditor from '../components/diary/DiaryEditor.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import { fetchDiaries, removeDiary } from '../store/diarySlice.js';
import { addDays, isFuture, isValidDateKey, todayKey } from '../utils/date.js';

/** 일기 작성과 수정 화면. */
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
  const requestedDiary = diaries.find((diary) => diary.date === requested && diary.status === 'completed');
  const [acceptedDraftId, setAcceptedDraftId] = useState(location.state?.resumedDraftId ?? null);
  const [discardedDraftId, setDiscardedDraftId] = useState(location.state?.discardedDraftId ?? null);
  const [draftPromptLoading, setDraftPromptLoading] = useState(false);
  const promptingDraftId = useRef(null);
  const canResumeRequestedDraft = Boolean(
    requestedDraft &&
      (acceptedDraftId === requestedDraft.id || location.state?.resumedDraftId === requestedDraft.id),
  );

  // Refresh the list on entry so an earlier draft in this SPA session is available.
  useEffect(() => {
    if (isValidDateKey(requested) && !isFuture(requested)) {
      dispatch(fetchDiaries());
    }
  }, [dispatch, requested]);

  // Direct URL entry still asks before showing an existing draft. Click entry points
  // handle this prompt before navigating and pass resumedDraftId in location state.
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
          dismissValue: null,
        });
        if (resume === null) {
          navigate('/', { replace: true });
          return;
        }
        if (resume) {
          setAcceptedDraftId(requestedDraft.id);
        } else {
          await dispatch(removeDiary(requestedDraft.id)).unwrap();
          setDiscardedDraftId(requestedDraft.id);
        }
      } catch (deleteError) {
        promptingDraftId.current = null;
        showAlert({ title: '초안을 처리하지 못했어요', message: deleteError?.message || '잠시 후 다시 시도해 주세요.' });
        navigate('/', { replace: true });
      } finally {
        setDraftPromptLoading(false);
      }
    })();
  }, [
    loaded,
    requestedDraft,
    acceptedDraftId,
    discardedDraftId,
    location.state?.resumedDraftId,
    confirm,
    dispatch,
    showAlert,
    navigate,
  ]);

  if (!isValidDateKey(requested) || isFuture(requested)) {
    return <Navigate to={`/diary/new?date=${todayKey()}`} replace />;
  }

  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }

  if (draftPromptLoading || (requestedDraft && !canResumeRequestedDraft && discardedDraftId !== requestedDraft.id)) {
    return (
      <MainLayout>
        <div role="status" className="mx-auto max-w-[560px] rounded-[24px] border border-line bg-card px-6 py-12 text-center text-[16px] text-ink-soft">
          작성 중인 일기를 확인하고 있어요…
        </div>
      </MainLayout>
    );
  }

  if (requestedDiary) {
    return (
      <MainLayout>
        <DiaryEditor key={requestedDiary.id} date={requestedDiary.date} diary={requestedDiary} restoredEditor={location.state?.restoredEditor} />
      </MainLayout>
    );
  }

  // A draft can be resumed; completed diaries still reserve their date.
  const occupiedDates = new Set(diaries.filter((diary) => diary.status !== 'draft').map((diary) => diary.date));
  let availableDate = requested;
  for (let attempt = 0; occupiedDates.has(availableDate) && attempt <= diaries.length; attempt += 1) {
    availableDate = addDays(availableDate, -1);
  }
  if (availableDate !== requested) return <Navigate to={`/diary/new?date=${availableDate}`} replace />;

  return (
    <MainLayout>
      <DiaryEditor
        key={requestedDraft?.id ?? requested}
        date={requested}
        initialTitle={canResumeRequestedDraft ? requestedDraft.title : location.state?.draftTitle ?? ''}
        initialContent={canResumeRequestedDraft ? requestedDraft.content : location.state?.draftContent ?? ''}
        initialVisibility={canResumeRequestedDraft ? requestedDraft.visibility : undefined}
        initialFontId={canResumeRequestedDraft ? requestedDraft.fontId : undefined}
        restoredEditor={location.state?.restoredEditor}
      />
    </MainLayout>
  );
}
