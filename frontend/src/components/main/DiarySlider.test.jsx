// 나의 일기 슬라이드 테스트 (2026-12-22 회의 수정사항)
// 1. 달력에서 그림 일기를 고르면 글 패널 없이 그림만 보이고, 그림을 누르면 상세 페이지로 간다
// 2. 텍스트 일기는 글 패널이 뜨고, 일기에 고른 글씨체로 보인다
import { configureStore } from '@reduxjs/toolkit';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Provider } from 'react-redux';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import diaryReducer from '../../store/diarySlice.js';
import DiarySlider from './DiarySlider.jsx';

const imageDiary = {
  id: 'img-1',
  date: '2026-12-21',
  title: '눈 오는 퇴근길',
  content: '버스 정류장에서 첫눈을 봤다.',
  status: 'completed',
  fontFamily: 'Gowun Batang',
  imageUrl: 'https://example.com/diary.png',
};

const textDiary = {
  id: 'text-1',
  date: '2026-12-22',
  title: '조용한 하루',
  content: '오늘은 그림 없이 글로만 남긴다.',
  status: 'completed',
  fontFamily: 'Nanum Pen Script',
  imageUrl: null,
};

function DetailPage() {
  const { id } = useParams();
  return <p>상세 페이지 {id}</p>;
}

function renderSlider({ selected, textOpen = false, onTextClose = vi.fn() }) {
  const store = configureStore({
    reducer: { diary: diaryReducer },
    preloadedState: {
      diary: {
        diaries: [imageDiary, textDiary],
        status: 'succeeded',
        error: null,
        comics: [],
        selectedDate: selected.date,
        selectedDiaryId: selected.id,
      },
    },
  });
  render(
    <Provider store={store}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route
            path="/"
            element={<DiarySlider onWrite={vi.fn()} textOpen={textOpen} onTextClose={onTextClose} />}
          />
          <Route path="/diary/:id" element={<DetailPage />} />
        </Routes>
      </MemoryRouter>
    </Provider>,
  );
  return { store, onTextClose };
}

describe('DiarySlider', () => {
  it('그림 일기는 달력에서 열어도 글 패널 없이 그림만 보인다', () => {
    renderSlider({ selected: imageDiary, textOpen: true });

    expect(screen.getByRole('img', { name: /눈 오는 퇴근길/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '일기 글 닫기', hidden: true })).not.toBeInTheDocument();
    expect(screen.queryByText('버스 정류장에서 첫눈을 봤다.')).not.toBeInTheDocument();
  });

  it('그림 일기의 그림을 누르면 일기 상세 페이지로 이동한다', async () => {
    renderSlider({ selected: imageDiary, textOpen: true });

    await userEvent.click(screen.getByRole('img', { name: /눈 오는 퇴근길/ }));

    expect(screen.getByText('상세 페이지 img-1')).toBeInTheDocument();
  });

  it('텍스트 일기는 달력에서 열면 글 패널이 보인다', () => {
    renderSlider({ selected: textDiary, textOpen: true });

    const closeButton = screen.getByRole('button', { name: '일기 글 닫기' });
    expect(closeButton).toBeVisible();
    expect(screen.getByRole('button', { name: '자세히 보기' })).toBeInTheDocument();
  });

  it('텍스트 일기의 표지와 글 패널은 일기에 고른 글씨체로 보인다', () => {
    renderSlider({ selected: textDiary, textOpen: true });

    const titles = screen.getAllByText('조용한 하루', { ignore: false });
    expect(titles.length).toBeGreaterThanOrEqual(2); // 슬라이드 표지 + 글 패널
    for (const title of titles) {
      expect(title.style.fontFamily).toContain('Nanum Pen Script');
    }
    for (const content of screen.getAllByText('오늘은 그림 없이 글로만 남긴다.')) {
      expect(content.style.fontFamily).toContain('Nanum Pen Script');
    }
  });

  it('글씨체 정보가 없는 텍스트 일기는 기본 글씨체(인라인 글꼴 없음)로 보인다', () => {
    const plain = { ...textDiary, id: 'text-2', fontFamily: null };
    const store = configureStore({
      reducer: { diary: diaryReducer },
      preloadedState: {
        diary: { diaries: [plain], status: 'succeeded', error: null, comics: [], selectedDate: plain.date, selectedDiaryId: plain.id },
      },
    });
    render(
      <Provider store={store}>
        <MemoryRouter>
          <DiarySlider onWrite={vi.fn()} />
        </MemoryRouter>
      </Provider>,
    );
    for (const title of screen.getAllByText('조용한 하루')) {
      expect(title.style.fontFamily).toBe('');
    }
  });

  it('좌우로 넘기면 열려 있던 글 패널을 닫는다', async () => {
    const { store, onTextClose } = renderSlider({ selected: textDiary, textOpen: true });

    await userEvent.click(screen.getByRole('button', { name: '이전' }));

    expect(onTextClose).toHaveBeenCalled();
    expect(store.getState().diary.selectedDiaryId).toBe('img-1');
  });
});
