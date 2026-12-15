import { useState } from 'react';
import { useDispatch } from 'react-redux';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import DiaryDetailContent, { detailPillClass } from '../components/diary/DiaryDetailContent.jsx';
import DiaryLoadState from '../components/diary/DiaryLoadState.jsx';
import { PencilIcon, TrashIcon } from '../components/icons.jsx';
import MainLayout from '../components/layout/MainLayout.jsx';
import ChatbotButton from '../components/chat/ChatbotButton.jsx';
import useMyDiaries from '../hooks/useMyDiaries.js';
import useReturnTo from '../hooks/useReturnTo.js';
import { removeDiary } from '../store/diarySlice.js';

/** 나의 일기 상세 (/diary/:diaryId). */
export default function DiaryDetailPage() {
  const { diaryId } = useParams();
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const back = useReturnTo();
  const showAlert = useAlert();
  const confirm = useConfirm();
  const { diaries, status, error, loaded, retry } = useMyDiaries();
  const diary = diaries.find((item) => item.id === diaryId);
  const [deleting, setDeleting] = useState(false);

  if (!loaded) {
    return (
      <MainLayout>
        <DiaryLoadState status={status} error={error} onRetry={retry} />
      </MainLayout>
    );
  }
  if (!diary) return deleting ? null : <Navigate to={back.returnTo} replace />;

  async function handleDelete() {
    if (deleting) return;
    const ok = await confirm({
      title: '일기를 삭제할까요?',
      message: '삭제한 일기와 그림은 되돌릴 수 없어요.',
      confirmLabel: '삭제하기',
      danger: true,
    });
    if (!ok) return;
    setDeleting(true);
    try {
      await dispatch(removeDiary(diary.id)).unwrap();
      navigate(back.returnTo, { replace: true });
    } catch (deleteError) {
      console.error('[Drewary] 일기 삭제 실패', deleteError);
      showAlert({ title: '삭제하지 못했어요', message: deleteError?.message || '잠시 후 다시 시도해 주세요.' });
      setDeleting(false);
    }
  }

  const headerActions = (
    <>
      <Link to={`/diary/new?date=${diary.date}`} state={back.state} className={`${detailPillClass} text-ink hover:border-ink-soft`}>
        <PencilIcon className="h-[18px] w-[18px]" />
        수정하기
      </Link>
      <button
        type="button"
        onClick={handleDelete}
        disabled={deleting}
        className={`${detailPillClass} text-accent hover:border-accent/50 disabled:cursor-wait disabled:opacity-60`}
      >
        <TrashIcon className="h-[18px] w-[18px]" />
        {deleting ? '삭제 중…' : '삭제하기'}
      </button>
    </>
  );

  return (
    <MainLayout>
      <DiaryDetailContent
        diary={diary}
        backTo={back.returnTo}
        backLabel={back.label}
        headerActions={headerActions}
      />
      <ChatbotButton />
    </MainLayout>
  );
}
