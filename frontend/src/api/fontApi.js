// 글씨체 API (/api/v1/fonts, 로그인 필요 없음). 선택한 글씨체 저장은 PATCH /users/me 의 font_id.
import client from './client.js';

// 백엔드 font_family 이름과 실제로 불러오는 웹 글꼴 이름이 다를 때 함께 지정 (Pretendard는 가변 글꼴로 불러온다)
const FAMILY_ALIASES = {
  Pretendard: '"Pretendard Variable"',
};
// 글자가 작게 보이는 글씨체는 버튼에서 조금 크게
const LARGE_FAMILIES = new Set(['Nanum Pen Script']);

/** CSS font-family 값 (불러오지 못하면 기본 글씨체로) */
export function toCssFontFamily(family) {
  return [`"${family}"`, FAMILY_ALIASES[family], 'sans-serif'].filter(Boolean).join(', ');
}

export function isLargeFont(family) {
  return LARGE_FAMILIES.has(family);
}

/** 글씨체 목록: [{ id, name, family }] (id 순서 = 화면 순서) */
export async function listFonts() {
  const { data } = await client.get('/fonts');
  return data.map((raw) => ({ id: raw.id, name: raw.font_name, family: raw.font_family }));
}
