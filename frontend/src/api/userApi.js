// FastAPI 호출. 로그인이 필요한 API는 Supabase access token을 Bearer로 보낸다.
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

/** 백엔드 공통 에러 형식 {"error": {"code", "message"}} 을 Error로 바꾼다. */
async function toApiError(response) {
  let code = 'HTTP_ERROR';
  let message = '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.';
  try {
    const body = await response.json();
    if (body?.error) {
      code = body.error.code ?? code;
      message = body.error.message ?? message;
    }
  } catch {
    // 본문이 JSON이 아니면 기본 메시지 사용
  }
  const error = new Error(message);
  error.code = code;
  error.status = response.status;
  return error;
}

async function request(path, { accessToken, ...options } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    const error = new Error('서버에 연결할 수 없어요. 백엔드 서버가 켜져 있는지 확인해 주세요.');
    error.code = 'NETWORK_ERROR';
    throw error;
  }
  if (!response.ok) throw await toApiError(response);
  return response.json();
}

/** 내 프로필. 첫 로그인이면 백엔드가 users 행을 만들고 is_new_user: true로 응답한다. */
export function getMe(accessToken) {
  return request('/api/v1/users/me', { accessToken });
}

/** 닉네임 수정 (1~30자). */
export function updateMe(accessToken, { nickname }) {
  return request('/api/v1/users/me', {
    accessToken,
    method: 'PATCH',
    body: JSON.stringify({ nickname }),
  });
}
