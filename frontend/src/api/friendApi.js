import client from './client.js';
import { fromApiDiary } from './diaryApi.js';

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
 * 닉네임 일부로 사용자 찾기 (2자 이상).
 * 결과: 사용자 및 friendshipStatus 목록. 일치하는 사용자가 없으면 빈 배열.
 */
export async function searchUserBySiteName(siteName) {
  const { data } = await client.get('/users/search', { params: { site_name: siteName.trim() } });
  return data.map((user) => ({ ...fromApiUser(user), friendshipStatus: user.friendship_status }));
}

/** 읽지 않은 친구 소식 알림 목록 */
export async function listFriendNews() {
  const { data } = await client.get('/notifications/friend-news');
  return data.map((item) => ({
    notificationId: item.notification_id,
    id: item.id,
    type: item.type,
    authorId: item.author_id,
    name: item.name,
    title: item.title,
    createdAt: item.created_at,
    diaryDate: item.diary_date ?? null,
    weekStartDate: item.week_start_date ?? null,
  }));
}

/** 친구 소식을 열었을 때 읽음으로 처리한다. */
export async function markFriendNewsRead(notificationId) {
  await client.patch(`/notifications/${notificationId}/read`);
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

/** 수락된 친구들의 공개 일기 최신 피드 */
export async function listFriendDiaryFeed(size = 20) {
  const { data } = await client.get('/friends/diaries', { params: { size } });
  return data.map((item) => ({
    id: item.id,
    authorId: item.author.id,
    name: item.author.site_name || '친구',
    profileImageUrl: item.author.profile_image_url ?? null,
    title: item.title || '제목 없는 일기',
    diaryDate: item.diary_date, // 'YYYY-MM-DD' (일기 날짜, 목록 왼쪽 날짜 표시용)
    createdAt: item.created_at,
  }));
}

/** 친구의 공개 일기 상세 조회 */
export async function getFriendDiary(friendId, diaryId) {
  const { data } = await client.get(`/friends/${friendId}/diaries/${diaryId}`);
  return fromApiDiary(data);
}

/** 친구 끊기 (204). 친구가 아니면 404 FRIEND_NOT_FOUND */
export async function removeFriend(userId) {
  await client.delete(`/friends/${userId}`);
}

/**
 * 친구의 공개 일기 목록 (from~to 날짜, 'YYYY-MM-DD'). 한 번에 최대 100개라 끝까지 이어서 받는다.
 * 친구가 아니면 404 FRIEND_NOT_FOUND
 */
export async function listFriendDiaries(friendId, dateFrom, dateTo) {
  const items = [];
  for (let page = 1; ; page += 1) {
    const { data } = await client.get(`/friends/${friendId}/diaries`, {
      params: { from: dateFrom, to: dateTo, page, size: 100 },
    });
    items.push(...data.items);
    if (items.length >= data.total || data.items.length === 0) break;
  }
  return items.map(fromApiDiary);
}
