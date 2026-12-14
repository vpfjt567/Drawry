import { useNavigate } from 'react-router-dom';
import { useAlert } from '../components/AlertDialog.jsx';
import useOpenDiaryDraft from './useOpenDiaryDraft.js';
import { isFuture } from '../utils/date.js';
import { useCurrentPath } from './useReturnTo.js';

/**
 * 일기 쓰기 화면으로 이동 (메인·마이페이지 공용). 다음 경우는 알림창으로 막는다.
 * - 미래 날짜
 * - draft가 있으면 먼저 이어쓰기 여부를 확인한다
 * @returns {{ write: (dateKey: string) => Promise<void>, checking: boolean }}
 */
export default function useWriteDiary(diaries) {
  const navigate = useNavigate();
  const currentPath = useCurrentPath(); // 쓰기 화면에서 취소·저장하면 이 화면으로 돌아옴
  const showAlert = useAlert();
  const openDiaryDraft = useOpenDiaryDraft();
  async function write(dateKey) {
    if (isFuture(dateKey)) {
      showAlert({ title: '아직 일기를 쓸 수 없어요', message: '오늘이나 지난 날짜를 선택해 주세요.' });
      return;
    }
    const existingDiary = diaries.find((diary) => diary.date === dateKey);
    if (existingDiary?.status === 'draft') {
      await openDiaryDraft(existingDiary, currentPath);
      return;
    }
    navigate(`/diary/new?date=${dateKey}`, { state: { from: currentPath } });
  }

  return { write, checking: false };
}
