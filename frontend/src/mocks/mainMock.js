// 메인 화면 예시(mock) 데이터.
// 백엔드에 일기·만화·친구 API가 생기면 이 파일 대신 API 응답을 사용한다.
// 날짜는 "오늘" 기준으로 만들어서 언제 실행해도 달력에 예시 일기가 보이게 한다.
import { addDays, todayKey } from '../utils/date.js';

const DIARY_IMAGE = '/img/samples/diary-sample.svg';
const COMIC_IMAGE = '/img/samples/comic-sample.svg';

export function createMockDiaries(today = todayKey()) {
  return [
    {
      id: 'd1',
      date: addDays(today, -6),
      createdAt: addDays(today, -6), // 작성한 날짜 (하루 3개 제한 계산용)
      title: '노을 지는 언덕길 산책',
      imageUrl: DIARY_IMAGE,
      comment: '천천히 걷는 시간이 하루를 부드럽게 마무리해 줬네요. 오늘의 여유를 기억해 두세요.',
    },
    {
      id: 'd2',
      date: addDays(today, -5),
      createdAt: addDays(today, -5), // 작성한 날짜 (하루 3개 제한 계산용)
      title: '비 오는 날 창가에서',
      imageUrl: DIARY_IMAGE,
      comment: '빗소리를 들으며 쉬어 가는 것도 좋은 하루예요.',
    },
    {
      // 코멘트가 2줄을 넘는 예시 (오늘의 코멘트 스크롤 확인용)
      id: 'd3',
      date: addDays(today, -3),
      createdAt: addDays(today, -3), // 작성한 날짜 (하루 3개 제한 계산용)
      title: '친구와 늦은 저녁',
      imageUrl: DIARY_IMAGE,
      comment:
        '오랜만에 친구와 나눈 이야기가 큰 힘이 되었나 봐요. 바쁜 하루 끝에 마음을 털어놓을 사람이 있다는 건 정말 소중한 일이에요. 오늘 느낀 고마운 마음을 친구에게도 한 번 전해 보면 어떨까요? 작은 말 한마디가 서로에게 오래 남는 선물이 될 거예요.',
    },
    {
      id: 'd4',
      date: addDays(today, -1),
      createdAt: addDays(today, -1), // 작성한 날짜 (하루 3개 제한 계산용)
      title: '퇴근길에 만난 작은 행복',
      imageUrl: DIARY_IMAGE,
      comment: '지친 퇴근길에도 웃을 일을 찾아낸 당신이 멋져요. 오늘은 푹 쉬어요.',
    },
  ];
}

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
