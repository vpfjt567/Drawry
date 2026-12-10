import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getDiaryImageUsage } from '../api/diaryApi.js';
import { useAlert } from '../components/AlertDialog.jsx';
import { DIARIES_PER_DATE, IMAGE_QUOTA_ALERT } from '../store/diarySlice.js';
import { formatMonthDayWeekday, isFuture } from '../utils/date.js';
import { useCurrentPath } from './useReturnTo.js';

/**
 * 일기 쓰기 화면으로 이동 (메인·마이페이지 공용). 다음 경우는 알림창으로 막는다.
 * - 미래 날짜
 * - 그 날짜에 이미 일기가 있음 (날짜당 1개)
 * - Backend 기준 그림 생성 토큰이 남아 있지 않음
 * @returns {{ write: (dateKey: string) => Promise<void>, checking: boolean }}
 */
export default function useWriteDiary(diaries) {
  const navigate = useNavigate();
  const currentPath = useCurrentPath(); // 쓰기 화면에서 취소·저장하면 이 화면으로 돌아옴
  const showAlert = useAlert();
  const [checking, setChecking] = useState(false);

  async function write(dateKey) {
    if (checking) return;
    if (isFuture(dateKey)) {
      showAlert({ title: '아직 일기를 쓸 수 없어요', message: '오늘이나 지난 날짜를 선택해 주세요.' });
      return;
    }
    const countOnDate = diaries.filter((diary) => diary.date === dateKey).length;
    if (countOnDate >= DIARIES_PER_DATE) {
      showAlert({
        title: '이미 일기를 썼어요',
        message: `${formatMonthDayWeekday(dateKey)}에는 이미 일기를 썼어요. 한 날짜에는 일기를 ${DIARIES_PER_DATE}개만 쓸 수 있어요.`,
      });
      return;
    }
    setChecking(true);
    try {
      const usage = await getDiaryImageUsage();
      if (usage.remaining <= 0) {
        showAlert(IMAGE_QUOTA_ALERT);
        return;
      }
      navigate(`/diary/new?date=${dateKey}`, { state: { from: currentPath } });
    } catch (quotaError) {
      showAlert({
        title: '그림 생성 횟수를 확인할 수 없어요',
        message: quotaError?.message || '잠시 후 다시 시도해 주세요.',
      });
    } finally {
      setChecking(false);
    }
  }

  return { write, checking };
}
