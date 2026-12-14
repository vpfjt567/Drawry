import { startOfWeek, todayKey } from '../utils/date.js';
import { listFriends } from './friendApi.js';

// ⚠ 임시 데이터: 메인 "친구 소식"의 주간 만화 완성·친구 수락 알림 (2026-12-14)
// 백엔드에 "모든 친구 소식"을 한 번에 주는 API(친구들의 공개 주간 만화 최신순, 친구 요청 수락 알림)가 아직 없다.
// 화면 확인용으로, 내 실제 친구 목록(GET /friends)의 앞 두 명을 써서 만든다 → 누르면 실제 친구 마이페이지로 이동한다.
// 백엔드 API가 생기면 이 파일을 지우고 friendApi.js에 실제 조회 함수를 만든다.

function hoursAgo(hours) {
  return new Date(Date.now() - hours * 60 * 60 * 1000).toISOString();
}

/** 임시 친구 소식 (주간 만화 완성 1개 + 친구 수락 1개). 친구가 없으면 빈 목록 */
export async function listFriendNewsMock() {
  const friends = await listFriends();
  const [first, second] = friends.map((friend) => friend.user);
  const items = [];
  if (first) {
    items.push({
      id: `mock-comic-${first.id}`,
      type: 'comic',
      authorId: first.id,
      name: first.siteName || '친구',
      weekStartDate: startOfWeek(todayKey()), // 만화 주차 (왼쪽 상자에 "12월 / 3주")
      title: '한주 만화가 완성됐어요',
      createdAt: hoursAgo(1),
    });
  }
  if (second ?? first) {
    const friend = second ?? first;
    items.push({
      id: `mock-friend-${friend.id}`,
      type: 'friend',
      authorId: friend.id,
      name: friend.siteName || '친구',
      title: '친구 요청을 수락했어요', // 친구가 내 요청을 수락한 경우
      createdAt: hoursAgo(3),
    });
  }
  return items;
}
