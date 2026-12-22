// 테스트 공통 설정: toBeInTheDocument() 같은 화면 검사 함수를 추가하고, 테스트마다 화면을 비운다
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(() => {
  cleanup();
});
