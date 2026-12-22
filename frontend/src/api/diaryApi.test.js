import { describe, expect, it } from 'vitest';
import { fromApiDiary } from './diaryApi.js';

const raw = {
  id: 'd-1',
  diary_date: '2026-12-22',
  title: '첫눈',
  content: '원문 그대로',
  visibility: false,
  status: 'completed',
  font_id: 3,
  font_family: 'Nanum Pen Script',
  img_url: null,
  image_url: null,
  created_at: '2026-12-22T00:00:00Z',
  ai_review: '따뜻한 하루였네요.',
  emotion: '피로함',
  emotion_category: 'tired',
};

describe('fromApiDiary', () => {
  it('백엔드 응답을 화면에서 쓰는 모양으로 바꾼다 (글씨체 포함)', () => {
    const diary = fromApiDiary(raw);
    expect(diary).toMatchObject({
      id: 'd-1',
      date: '2026-12-22',
      title: '첫눈',
      content: '원문 그대로',
      fontId: 3,
      fontFamily: 'Nanum Pen Script',
      imageUrl: null,
      hasImage: false,
      comment: '따뜻한 하루였네요.',
      emotionCategory: 'tired',
    });
  });

  it('그림 저장 경로(img_url)가 있으면 주소가 비어 와도 그림 일기로 본다', () => {
    expect(fromApiDiary({ ...raw, img_url: 'diaries/a.png', image_url: null }).hasImage).toBe(true);
  });

  it('모르는 감정 분류나 빈 값은 평온(calm)으로 보여 준다', () => {
    expect(fromApiDiary({ ...raw, emotion_category: 'unknown' }).emotionCategory).toBe('calm');
    expect(fromApiDiary({ ...raw, emotion_category: undefined }).emotionCategory).toBe('calm');
  });

  it('제목이 없으면 빈 문자열, 글씨체가 없으면 null', () => {
    const diary = fromApiDiary({ ...raw, title: null, font_id: undefined, font_family: undefined });
    expect(diary.title).toBe('');
    expect(diary.fontFamily).toBeNull();
    expect(diary.fontId).toBeNull();
  });
});
