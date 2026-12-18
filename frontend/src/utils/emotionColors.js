/**
 * 감정 분류별 색 (도넛 차트·범례 등에서 같은 색을 쓰도록 한 곳에서 관리)
 * - 키는 백엔드 emotion_category 값과 같다: joy / sadness / anger / fear / disgust / anxiety / tired / calm
 * - 다른 화면에서 감정 색이 필요하면 여기서 가져다 쓴다
 */
export const EMOTION_COLORS = {
  joy: '#F6C344', // 기쁨: 노랑
  sadness: '#6FA8DC', // 슬픔: 파랑
  anger: '#E8604C', // 분노: 빨강
  fear: '#5F6F8C', // 두려움: 짙은 남회색
  disgust: '#7FB069', // 혐오: 초록
  anxiety: '#A98BD8', // 불안: 연보라
  tired: '#B8A48C', // 피로함: 베이지 회색
  calm: '#9FCFB8', // 평온: 민트
};

export const emotionColor = (category) => EMOTION_COLORS[category] ?? EMOTION_COLORS.calm;
