import { describe, expect, it } from 'vitest';
import { isLargeFont, toCssFontFamily } from './fontApi.js';

describe('fontApi', () => {
  it('글씨체 이름을 CSS font-family 값으로 바꾸고, 못 불러오면 기본 글씨체로 넘어간다', () => {
    expect(toCssFontFamily('Gowun Batang')).toBe('"Gowun Batang", sans-serif');
  });

  it('Pretendard는 가변 글꼴 이름도 함께 지정한다', () => {
    expect(toCssFontFamily('Pretendard')).toBe('"Pretendard", "Pretendard Variable", sans-serif');
  });

  it('작게 보이는 글씨체(나눔펜)만 크게 표시 대상이다', () => {
    expect(isLargeFont('Nanum Pen Script')).toBe(true);
    expect(isLargeFont('Gowun Batang')).toBe(false);
  });
});
