// 사용자 API (FastAPI /api/v1/users). 토큰은 client가 자동으로 붙인다.
import client from './client.js';

/** 내 프로필. 첫 로그인이면 백엔드가 users 행을 만들고 is_new_user: true로 응답한다. */
export async function getMe() {
  const { data } = await client.get('/users/me');
  return data;
}

/** 닉네임 수정 (1~30자). */
export async function updateMe({ nickname }) {
  const { data } = await client.patch('/users/me', { nickname });
  return data;
}
