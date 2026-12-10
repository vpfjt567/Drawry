import { useLocation } from 'react-router-dom';

/**
 * 일기 상세·쓰기·수정 화면에서 "뒤로"·취소·저장·삭제 후 돌아갈 곳.
 * 화면을 열 때 navigate(..., { state: { from } })로 넘긴 주소 (예: 마이페이지 달력에서 열면 '/mypage').
 * 없으면 메인('/').
 * @returns {{ returnTo: string, label: string, state: { from: string } }}
 *  - state: 상세 → 수정처럼 다음 화면으로 넘어갈 때 그대로 넘겨 주면 돌아갈 곳이 유지된다
 */
export default function useReturnTo() {
  const from = useLocation().state?.from;
  const returnTo = typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') ? from : '/';
  let label = '메인으로 돌아가기';
  if (returnTo.startsWith('/mypage')) label = '마이페이지로 돌아가기';
  else if (returnTo.startsWith('/friends/')) label = '친구 마이페이지로 돌아가기';
  return { returnTo, label, state: { from: returnTo } };
}

/** 지금 화면 주소 (일기 화면을 열 때 state.from으로 넘김) */
export function useCurrentPath() {
  const location = useLocation();
  return location.pathname + location.search;
}
