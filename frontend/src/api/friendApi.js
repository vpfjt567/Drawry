import client from './client.js';

// 친구 API (/api/v1/friends, /api/v1/users/search). 모두 로그인 필요 — 토큰은 client 인터셉터가 붙인다.
// 친구 찾기·요청은 드루어리 닉네임(site_name, 한글 2~10자, 중복 불가)으로 한다. (2026-12-09 회의)
// 사용자 객체: { id, siteName, profileImageUrl }

/** 드루어리 닉네임 형식 (백엔드 SITE_NAME_PATTERN과 같게) */
export const SITE_NAME_PATTERN = /^[가-힣]{2,10}$/;
export const SITE_NAME_MAX_LENGTH = 10;

export function isValidSiteName(value) {
  return SITE_NAME_PATTERN.test(value.trim());
}

function fromApiUser(raw) {
  return {
    id: raw.id,
    siteName: raw.site_name ?? null, // 닉네임을 아직 정하지 않은 사용자는 null
    profileImageUrl: raw.profile_image_url ?? null,
  };
}

function fromApiRequest(raw) {
  return {
    friendshipId: raw.friendship_id,
    status: raw.status, // 'pending' | 'accepted'
    user: fromApiUser(raw.user), // 받은 요청이면 보낸 사람, 보낸 요청이면 받는 사람
    createdAt: raw.created_at,
  };
}

/**
 * 닉네임으로 사용자 찾기 (정확히 일치).
 * 결과: { ...사용자, friendshipStatus: 'none' | 'pending_sent' | 'pending_received' | 'friends' | 'self' }
 * 없으면 null (백엔드 404 USER_NOT_FOUND)
 */
export async function searchUserBySiteName(siteName) {
  try {
    const { data } = await client.get('/users/search', { params: { site_name: siteName.trim() } });
    return { ...fromApiUser(data), friendshipStatus: data.friendship_status };
  } catch (error) {
    if (error.status === 404) return null;
    throw error;
  }
}

/** 친구 요청 보내기 (상대 닉네임으로). 내 닉네임이 없으면 400 SITE_NAME_REQUIRED */
export async function sendFriendRequest(siteName) {
  const { data } = await client.post('/friends/requests', { site_name: siteName });
  return fromApiRequest(data);
}

/** 친구 요청 목록. type: 'received'(받은 요청) | 'sent'(보낸 요청) */
export async function listFriendRequests(type) {
  const { data } = await client.get('/friends/requests', { params: { type } });
  return data.map(fromApiRequest);
}

/** 받은 요청 수락 */
export async function acceptFriendRequest(friendshipId) {
  const { data } = await client.post(`/friends/requests/${friendshipId}/accept`);
  return fromApiRequest(data);
}

/** 받은 요청이면 거절, 보낸 요청이면 취소 */
export async function deleteFriendRequest(friendshipId) {
  await client.delete(`/friends/requests/${friendshipId}`);
}

/** 내 친구 목록 → [{ user, since }] (since: 친구가 된 시각) */
export async function listFriends() {
  const { data } = await client.get('/friends');
  return data.map((raw) => ({ user: fromApiUser(raw.user), since: raw.since ?? null }));
}
