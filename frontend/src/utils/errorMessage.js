// 백엔드 에러 코드({"error": {"code", "message"}}) → 알림창 제목·문구
// - 제목은 코드별로 상황에 맞게, 문구는 백엔드가 준 message를 기본으로 쓴다 (백엔드 문구가 가장 구체적이므로)
// - 코드에 따라 덧붙일 안내(hint)가 있으면 문구 뒤에 붙인다
// - 목록에 없는 코드는 화면이 준 기본 제목(fallbackTitle) + 백엔드 문구

const ERROR_TITLES = {
  // 연결·로그인
  NETWORK_ERROR: '서버에 연결할 수 없어요',
  UNAUTHORIZED: '다시 로그인해 주세요',

  // 일기 쓰기
  DIARY_CONTENT_REQUIRED: '내용을 써 주세요',
  DIARY_CONTENT_TOO_LONG: '일기가 너무 길어요',
  DIARY_ALREADY_EXISTS: '이미 일기가 있어요',
  INVALID_DIARY_DATE: '날짜를 확인해 주세요',
  DIARY_THEME_REQUIRED: '그림체를 골라 주세요',
  DIARY_THEME_INVALID: '그림체를 바꿔 주세요',
  DIARY_ANALYSIS_FAILED: '일기를 분석하지 못했어요',

  // 그림 생성·저장
  IMAGE_GENERATION_FAILED: '그림을 그리지 못했어요',
  IMAGE_QUOTA: '무료 그리기를 모두 사용했어요',
  IMAGE_NOT_CONNECTED: 'Cloudflare 계정을 연결해 주세요',
  IMAGE_CREDITS: '그림 생성 사용량을 확인해 주세요',
  IMAGE_RATE_LIMIT: '그림 요청이 몰리고 있어요',
  IMAGE_SERVICE: 'Cloudflare 연결을 확인해 주세요',
  IMAGE_SAFETY: '이 장면을 그릴 수 없었어요',
  IMAGE_REQUEST: '그림 요청을 확인해 주세요',
  IMAGE_SERVER: '그림 서비스가 잠시 쉬고 있어요',
  IMAGE_TIMEOUT: '그림 생성이 오래 걸려요',
  IMAGE_NETWORK: '그림 서비스에 연결하지 못했어요',
  IMAGE_INVALID_FILE: '그림 파일을 받지 못했어요',
  IMAGE_PROMPT_TOO_LONG: '그림을 그리지 못했어요',
  IMAGE_PREVIEW_BUSY: '잠시 후 다시 시도해 주세요',
  IMAGE_PREVIEW_EXPIRED: '그림을 다시 생성해 주세요',
  IMAGE_PREVIEW_NOT_FOUND: '그림을 다시 생성해 주세요',
  IMAGE_PREVIEW_CONTENT_CHANGED: '그림을 다시 생성해 주세요',
  IMAGE_STORAGE_FAILED: '그림을 저장하지 못했어요',
  SAFETY_FLAGGED: '그림을 그리지 않았어요',
};

const ERROR_HINTS = {
  IMAGE_PROMPT_TOO_LONG: '일기 내용을 조금 줄여서 다시 생성해 주세요.',
};

const DEFAULT_MESSAGE = '잠시 후 다시 시도해 주세요.';

/**
 * 알림창용 { title, message }
 * @param {Error & {code?: string}} error  api/client.js가 만든 에러
 * @param {string} fallbackTitle  목록에 없는 코드일 때 제목 (예: '저장하지 못했어요')
 */
export function toErrorAlert(error, fallbackTitle) {
  const code = error?.code;
  const title = ERROR_TITLES[code] ?? fallbackTitle;
  const base = error?.message || DEFAULT_MESSAGE;
  const hint = ERROR_HINTS[code];
  return { title, message: hint ? `${base} ${hint}` : base };
}
