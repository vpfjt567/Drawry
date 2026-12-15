// 그림체(그리는 재료) 아이콘 — 일기 쓰기(DiaryStyleOptions)와 한주 만화 만들기(WeeklyComicCreateModal)가 함께 쓴다.
// 백엔드 테마의 img_type(이름)으로 찾는다. 새 그림체가 생기면 여기에만 추가하면 된다.
const THEME_ICONS = {
  크레파스: '🖍️',
  수채화: '🎨',
  색연필: '✏️',
  파스텔: '🟣',
  유화: '🖌️',
};

/** 그림체 이름에 맞는 아이콘 (목록에 없으면 🎨) */
export function themeIcon(imgType) {
  return THEME_ICONS[imgType] || '🎨';
}
