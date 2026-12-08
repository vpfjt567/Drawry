// 메인 화면 예시(mock) 데이터.
// 나의 일기는 실제 API(/api/v1/diaries)를 쓴다. 한주 만화·친구의 일기·그림 생성은 API가 생기면 이 파일 대신 API 응답을 사용한다.
// 날짜는 "오늘" 기준으로 만들어서 언제 실행해도 달력에 예시 일기가 보이게 한다.
import { addDays, todayKey } from '../utils/date.js';

const DIARY_IMAGE = '/img/samples/diary-sample.svg';
const COMIC_IMAGE = '/img/samples/comic-sample.svg';

export function createMockComics(today = todayKey()) {
  return [
    { id: 'c1', title: '이번 주의 작은 순간들', startDate: addDays(today, -6), endDate: today, imageUrl: COMIC_IMAGE },
    { id: 'c2', title: '바빴지만 따뜻했던 한 주', startDate: addDays(today, -13), endDate: addDays(today, -7), imageUrl: COMIC_IMAGE },
    { id: 'c3', title: '새로운 시작', startDate: addDays(today, -20), endDate: addDays(today, -14), imageUrl: COMIC_IMAGE },
  ];
}

// minutesAgo: 몇 분 전에 쓴 일기인지 (표시용 "30분 전" 계산에 사용)
export const MOCK_FRIEND_DIARIES = [
  { id: 'f1', name: '서연', title: '퇴근길에 만난 작은 행복', minutesAgo: 30 },
  { id: 'f2', name: '민준', title: '오랜만에 끓여 본 된장찌개', minutesAgo: 60 },
  { id: 'f3', name: '지우', title: '비 오는 날의 플레이리스트', minutesAgo: 180 },
  { id: 'f4', name: '하린', title: '첫눈 오던 아침 산책', minutesAgo: 60 * 24 },
  { id: 'f5', name: '도윤', title: '주말에 다녀온 작은 책방', minutesAgo: 60 * 24 * 2 },
];

/**
 * 그림 생성 흉내(mock). 실제로는 백엔드 그림 생성 API를 부른다.
 * 지금은 1.2초 뒤 예시 그림 주소를 돌려준다.
 */
export function mockGenerateDiaryImage() {
  return new Promise((resolve) => {
    setTimeout(() => resolve(DIARY_IMAGE), 1200);
  });
}
