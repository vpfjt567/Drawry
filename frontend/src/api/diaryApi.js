// 나의 일기 API (FastAPI /api/v1/diaries). 모두 로그인 필요, 본인 일기만. 토큰은 client가 자동으로 붙인다.
import client from './client.js';
import { toDateKey } from '../utils/date.js';

const PAGE_SIZE = 100; // 백엔드 최대값

/** 드로리 표정 분류 (백엔드 emotion_category와 같음). 이미지: public/img/drori/{분류}.svg */
export const EMOTION_CATEGORIES = ['joy', 'sadness', 'anger', 'fear', 'disgust', 'anxiety', 'tired', 'calm'];

/**
 * 백엔드 응답 → 화면에서 쓰는 모양
 * { id, diary_date, title, content, visibility, img_url, created_at, updated_at }
 *   → { id, date, title, content, visibility, imageUrl, createdAt, comment }
 * - createdAt: 작성 시각을 브라우저 현지 날짜('YYYY-MM-DD')로 (하루 3개 제한 계산용)
 * - comment: 분석 결과의 ai_review
 * - emotion: AI가 쓴 감정 원문, emotionCategory: 드로리 표정 분류 (백엔드 emotion_category, 없거나 모르는 값이면 calm)
 */
export function fromApiDiary(raw) {
  return {
    id: raw.id,
    date: raw.diary_date,
    title: raw.title ?? '',
    content: raw.content,
    visibility: raw.visibility,
    status: raw.status ?? 'completed',
    fontId: raw.font_id ?? null,
    fontFamily: raw.font_family ?? null,
    imageUrl: raw.image_url ?? null,
    // 그림 일기인지 (저장 경로 img_url로 판단. 주소 image_url은 저장소 오류로 비어 올 수 있어서 따로 본다)
    hasImage: Boolean(raw.img_url || raw.image_url),
    createdAt: toDateKey(new Date(raw.created_at)),
    comment: raw.ai_review ?? null,
    emotion: raw.emotion ?? null,
    emotionCategory: EMOTION_CATEGORIES.includes(raw.emotion_category) ? raw.emotion_category : 'calm',
  };
}

/**
 * 내 일기 전체 목록. 백엔드는 한 번에 최대 100개라서 끝까지 이어서 받는다.
 * (일기가 아주 많아지면 달별로 나눠 받는 방식으로 바꾼다)
 */
export async function listMyDiaries() {
  const items = [];
  for (let page = 1; ; page += 1) {
    const { data } = await client.get('/diaries', { params: { page, size: PAGE_SIZE } });
    items.push(...data.items);
    if (items.length >= data.total || data.items.length === 0) break;
  }
  return items.map(fromApiDiary);
}

/** 달력에 표시할 기간의 최소 정보만 조회한다. */
export async function listDiaryCalendar(dateFrom, dateTo) {
  const { data } = await client.get('/diaries/calendar', {
    params: { from: dateFrom, to: dateTo },
  });
  return data.items.map((item) => ({
    id: item.id,
    date: item.diary_date,
    title: item.title ?? '',
    status: item.status ?? 'completed',
    imageUrl: item.image_url ?? null,
  }));
}

/** 일기 한 개 */
/** 이달의 감정 (GET /diaries/emotion-stats). month: 'YYYY-MM' */
export async function getEmotionStats(month) {
  const { data } = await client.get('/diaries/emotion-stats', { params: { month } });
  return {
    month: data.month,
    total: data.total,
    topCategory: data.top_category ?? null,
    items: data.items, // [{ category, label, count }] 7가지, 고정 순서
  };
}

export async function getDiary(id) {
  const { data } = await client.get(`/diaries/${id}`);
  return fromApiDiary(data);
}

/** 새 일기 저장. 같은 날짜에 이미 일기가 있으면 409 (code: DIARY_ALREADY_EXISTS) */
export async function createDiary({ date, title, content, visibility, imagePreviewId, fontId }) {
  const { data } = await client.post('/diaries', {
    diary_date: date,
    title,
    content,
    visibility, // true: 친구 공개, false: 비공개
    image_preview_id: imagePreviewId,
    font_id: fontId,
  });
  return fromApiDiary(data);
}

/** 작성 중인 일기를 임시 저장한다. */
export async function saveDiaryDraft({ date, title, content, visibility, fontId }) {
  const { data } = await client.put('/diaries/draft', {
    diary_date: date,
    title: title.trim() || null,
    content,
    visibility,
    font_id: fontId,
  });
  return fromApiDiary(data);
}

/** 저장 전 임시 그림 생성. 원고와 이미지는 저장하지 않고 생성 횟수만 반영한다. */
export async function createDiaryImagePreview(content, themeId) {
  const { data } = await client.post('/diaries/image-preview', { content, theme_id: themeId });
  return data;
}

export async function listDiaryThemes() {
  const { data } = await client.get('/themes');
  return data;
}

export async function deleteDiaryImagePreview(previewId) {
  await client.delete(`/diaries/image-preview/${previewId}`);
}

export async function getDiaryImageUsage() {
  const { data } = await client.get('/diaries/image-usage');
  return data;
}

/** 일기 수정 (제목·내용·공개 범위). 날짜는 바꿀 수 없다 */
export async function updateDiary(id, { title, content, visibility, fontId, imagePreviewId, removeImage }) {
  const { data } = await client.patch(`/diaries/${id}`, {
    title,
    content,
    visibility,
    font_id: fontId,
    image_preview_id: imagePreviewId,
    // 그림을 지우고 텍스트 일기로 바꿀 때만 보낸다
    ...(removeImage && { remove_image: true }),
  });
  return fromApiDiary(data);
}

/** 일기 삭제 (되돌릴 수 없음) */
export async function deleteDiary(id) {
  await client.delete(`/diaries/${id}`);
}
