import { createSlice } from '@reduxjs/toolkit';
import { createMockComics, createMockDiaries, MOCK_FRIEND_DIARIES } from '../mocks/mainMock.js';
import { todayKey } from '../utils/date.js';

// 일기는 날짜 → 작성 순으로 정렬해 둔다. (슬라이드 순서 = 이 순서)
function sortDiaries(diaries) {
  return [...diaries].sort((a, b) => (a.date === b.date ? a.id.localeCompare(b.id) : a.date.localeCompare(b.date)));
}

function createInitialState() {
  const diaries = sortDiaries(createMockDiaries());
  const latest = diaries.at(-1) ?? null;
  return {
    diaries, // 나의 일기 (현재는 mock)
    comics: createMockComics(), // 한주 만화 (현재는 mock)
    friendDiaries: MOCK_FRIEND_DIARIES, // 친구의 일기 (현재는 mock)
    // 달력과 슬라이드가 함께 보는 "선택된 일기/날짜". 처음에는 가장 최근 일기를 보여 준다.
    selectedDate: latest?.date ?? todayKey(),
    selectedDiaryId: latest?.id ?? null,
  };
}

const diarySlice = createSlice({
  name: 'diary',
  initialState: createInitialState,
  reducers: {
    /** 달력에서 날짜 선택 → 그 날짜의 첫 번째 일기로 슬라이드 이동 (없으면 빈 상태) */
    selectDate(state, action) {
      const date = action.payload;
      state.selectedDate = date;
      state.selectedDiaryId = state.diaries.find((diary) => diary.date === date)?.id ?? null;
    },
    /** 슬라이드에서 일기 선택 → 달력의 선택 날짜도 함께 이동 */
    selectDiary(state, action) {
      const diary = state.diaries.find((item) => item.id === action.payload);
      if (!diary) return;
      state.selectedDiaryId = diary.id;
      state.selectedDate = diary.date;
    },
  },
});

export const { selectDate, selectDiary } = diarySlice.actions;
export default diarySlice.reducer;

/** 한 날짜에 쓸 수 있는 일기 수 (날짜당 1개) */
export const DIARIES_PER_DATE = 1;

/** 하루(실제 오늘)에 새로 쓸 수 있는 일기 수. 지난 날짜 일기를 몰아 써도 하루 3개까지 */
export const DAILY_WRITE_LIMIT = 3;

/** 오늘 새로 쓴 일기 수 (createdAt = 작성한 날짜 'YYYY-MM-DD') */
export function countWrittenOn(diaries, dateKey) {
  return diaries.filter((diary) => diary.createdAt === dateKey).length;
}

/** 날짜별 일기 묶음 { 'YYYY-MM-DD': [diary, ...] } */
export function groupDiariesByDate(diaries) {
  return diaries.reduce((acc, diary) => {
    (acc[diary.date] ??= []).push(diary);
    return acc;
  }, {});
}
