import { useDispatch } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { useAlert, useConfirm } from '../components/AlertDialog.jsx';
import { removeDiary } from '../store/diarySlice.js';
import { useCurrentPath } from './useReturnTo.js';

/** Ask what to do with an existing draft before opening the writing page. */
export default function useOpenDiaryDraft() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const currentPath = useCurrentPath();
  const confirm = useConfirm();
  const showAlert = useAlert();

  return async function openDiaryDraft(diary, returnTo = currentPath) {
    const resume = await confirm({
      title: '이전에 작성하던 일기가 있습니다.',
      message: '이어서 작성할까요?',
      confirmLabel: '이어쓰기',
      cancelLabel: '새로 작성',
      dismissValue: null,
    });

    if (resume === null) return;
    if (resume) {
      navigate(`/diary/new?date=${diary.date}`, {
        state: { from: returnTo, resumedDraftId: diary.id },
      });
      return;
    }

    try {
      await dispatch(removeDiary(diary.id)).unwrap();
      navigate(`/diary/new?date=${diary.date}`, {
        state: { from: returnTo, discardedDraftId: diary.id },
      });
    } catch (error) {
      showAlert({ title: '초안을 처리하지 못했어요', message: error?.message || '잠시 후 다시 시도해 주세요.' });
    }
  };
}
