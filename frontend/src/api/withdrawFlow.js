// 회원 탈퇴 진행 상태 (탈퇴 직전 소셜 재로그인 사이에 이어 가기 위해 sessionStorage에 잠깐 저장)
// 저장하는 것: 사용자 id, 해제할 로그인 수단 순서, 현재 단계, 시작 시각 (토큰은 저장하지 않음)
const KEY = 'drewary:withdraw';
const EXPIRES_MS = 10 * 60 * 1000; // 10분 안에 끝내지 않으면 처음부터

export function saveWithdrawState(state) {
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // 저장소를 못 쓰면 이어 가기가 안 되므로, 호출한 쪽에서 재로그인 전에 실패를 안내한다
    throw new Error('브라우저 설정 때문에 탈퇴를 진행할 수 없어요. 다른 브라우저에서 시도해 주세요.');
  }
}

export function loadWithdrawState() {
  try {
    const state = JSON.parse(window.sessionStorage.getItem(KEY) || 'null');
    if (!state || Date.now() - state.startedAt > EXPIRES_MS) return null;
    return state;
  } catch {
    return null;
  }
}

export function clearWithdrawState() {
  try {
    window.sessionStorage.removeItem(KEY);
  } catch {
    // 무시
  }
}

/** 재로그인하고 돌아왔을 때 이어 갈 탈퇴가 있는지 (로그인 화면이 어디로 보낼지 정할 때) */
export function hasPendingWithdraw() {
  return loadWithdrawState() !== null;
}
