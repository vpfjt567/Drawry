// 사용자 API (FastAPI /api/v1/users). 토큰은 client가 자동으로 붙인다.
import client from './client.js';

/** 내 프로필. 첫 로그인이면 백엔드가 users 행을 만들고 is_new_user: true로 응답한다. */
export async function getMe() {
  const { data } = await client.get('/users/me');
  return data;
}

/**
 * 내 정보 수정. 보낸 필드만 바뀐다.
 * fields: { site_name, birth_year, gender('female'|'male'), onboarding_completed, theme_id, font_id, nickname }
 * 닉네임 중복이면 409 SITE_NAME_TAKEN, 가입 설정 필수값이 없으면 400 ONBOARDING_INCOMPLETE
 */
export async function updateMe(fields) {
  const { data } = await client.patch('/users/me', fields);
  return data;
}

/**
 * 드루어리 닉네임 형식·중복 확인. 항상 200.
 * 결과: { site_name, available, reason: 'INVALID_FORMAT' | 'TAKEN' | null, message }
 */
export async function checkSiteName(name) {
  const { data } = await client.get('/users/site-name/check', { params: { name } });
  return data;
}

/** 사용자별 Cloudflare 키 상태만 조회한다. 토큰 값은 서버가 반환하지 않는다. */
export async function getCloudflareCredentials() {
  const { data } = await client.get('/users/me/cloudflare-credentials');
  return data;
}

/** 내 Cloudflare Account ID와 API Token을 사용자별로 저장한다. */
export async function saveCloudflareCredentials({ accountId, apiToken }) {
  const { data } = await client.put('/users/me/cloudflare-credentials', {
    account_id: accountId,
    api_token: apiToken,
  });
  return data;
}

/** 저장된 내 Cloudflare 키를 연결 해제한다. */
export async function removeCloudflareCredentials() {
  await client.delete('/users/me/cloudflare-credentials');
}

/** 탈퇴 중간 단계: 로그인 수단 하나의 연결만 해제 (204). 계정은 그대로 */
export async function unlinkProvider({ provider, providerAccessToken }) {
  await client.post('/users/me/unlink', { provider, provider_access_token: providerAccessToken });
}

/**
 * 회원 탈퇴 (204). provider의 연결을 해제하고, 성공해야만 계정·프로필·일기를 모두 영구 삭제한다 (되돌릴 수 없음)
 * 소셜 수단이 연결된 계정은 provider와 토큰이 꼭 필요하다
 */
export async function deleteMe({ provider = null, providerAccessToken = null } = {}) {
  await client.delete('/users/me', {
    data: { provider, provider_access_token: providerAccessToken },
  });
}
