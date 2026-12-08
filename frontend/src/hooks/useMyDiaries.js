import { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { fetchDiaries } from '../store/diarySlice.js';

/**
 * 나의 일기 목록. 아직 안 불러왔으면 처음 쓰는 화면에서 한 번 불러온다.
 * (메인, 일기 쓰기·수정·상세 어디로 바로 들어와도 동작)
 * @returns {{ diaries, status, error, loaded, retry }}
 */
export default function useMyDiaries() {
  const dispatch = useDispatch();
  const { diaries, status, error } = useSelector((state) => state.diary);

  useEffect(() => {
    if (status === 'idle') dispatch(fetchDiaries());
  }, [status, dispatch]);

  return {
    diaries,
    status,
    error,
    loaded: status === 'succeeded',
    retry: () => dispatch(fetchDiaries()),
  };
}
