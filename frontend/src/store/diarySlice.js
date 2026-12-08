import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { createDiary, listMyDiaries, updateDiary } from '../api/diaryApi.js';
import { createMockComics, MOCK_FRIEND_DIARIES } from '../mocks/mainMock.js';
import { todayKey } from '../utils/date.js';
import { signedOut } from './authSlice.js';

// 일기는 날짜 → 작성 순으로 정렬해 둔다. (슬라이드 순서 = 이 순서)
function sortDiaries(diaries) {
  return [...diaries].sort((a, b) => (a.date === b.date ? a.id.localeCompare(b.id) : a.date.localeCompare(b.date)));
}

/** 실패한 API 오류를 store에 넣을 수 있는 모양으로 */
function toErrorPayload(error) {
  return { code: error.code, status: error.status, message: error.message };
}

/** 내 일기 목록 불러오기 (GET /api/v1/diaries). 이미 불러오는 중이면 건너뜀 */
export const fetchDiaries = createAsyncThunk(
  'diary/fetchDiaries',
  async (_, { rejectWithValue }) => {
    try {
      return await listMyDiaries();
    } catch (error) {
      return rejectWithValue(toErrorPayload(error));
    }
  },
  { condition: (_, { getState }) => getState().diary.status !== 'loading' },
);

/**
 * 일기 저장. id가 있으면 수정(PATCH), 없으면 새로 저장(POST).
 * payload: { id?, date, title, content, imagePreviewId? }
 * 새 일기는 저장 전에 생성한 그림 미리보기 ID를 함께 보낸다.
 */
export const saveDiary = createAsyncThunk(
  'diary/saveDiary',
  async ({ id, date, title, content, imagePreviewId }, { rejectWithValue }) => {
  try {
    return id
      ? await updateDiary(id, { title, content })
      : await createDiary({ date, title, content, imagePreviewId });
  } catch (error) {
    return rejectWithValue(toErrorPayload(error));
  }
  },
);

function createInitialState() {
  return {
    diaries: [], // 나의 일기 (GET /api/v1/diaries)
    status: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
    error: null,
    comics: createMockComics(), // 한주 만화 (아직 API 없음 → mock)
    friendDiaries: MOCK_FRIEND_DIARIES, // 친구의 일기 (아직 API 없음 → mock)
    // 달력과 슬라이드가 함께 보는 "선택된 일기/날짜". 목록을 처음 받으면 가장 최근 일기를 보여 준다.
    selectedDate: todayKey(),
    selectedDiaryId: null,
  };
}

const diarySlice = createSlice({
  name: 'diary',
  initialState: createInitialState,
  reducers: {
    /** 날짜 선택 → 그 날짜의 첫 번째 일기로 슬라이드 이동 (없으면 빈 상태) */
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
  extraReducers: (builder) => {
    builder
      .addCase(fetchDiaries.pending, (state) => {
        state.status = 'loading';
        state.error = null;
      })
      .addCase(fetchDiaries.fulfilled, (state, action) => {
        state.diaries = sortDiaries(action.payload);
        state.status = 'succeeded';
        // 선택했던 일기가 목록에 없으면 가장 최근 일기로
        if (!state.diaries.some((diary) => diary.id === state.selectedDiaryId)) {
          const latest = state.diaries.at(-1);
          state.selectedDiaryId = latest?.id ?? null;
          state.selectedDate = latest?.date ?? todayKey();
        }
      })
      .addCase(fetchDiaries.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload ?? { message: action.error.message };
      })
      .addCase(saveDiary.fulfilled, (state, action) => {
        const diary = action.payload;
        const index = state.diaries.findIndex((item) => item.id === diary.id);
        if (index >= 0) state.diaries[index] = diary;
        else state.diaries = sortDiaries([...state.diaries, diary]);
        state.selectedDate = diary.date;
        state.selectedDiaryId = diary.id;
      })
      // 로그아웃하면 이전 사용자의 일기를 지운다
      .addCase(signedOut, () => createInitialState());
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

/** 오늘 새 일기를 더 쓸 수 없는지 (하루 3개 제한) */
export function reachedDailyLimit(diaries) {
  return countWrittenOn(diaries, todayKey()) >= DAILY_WRITE_LIMIT;
}

/** 하루 제한에 걸렸을 때 보여 줄 알림창 내용 */
export const DAILY_LIMIT_ALERT = {
  title: '오늘은 더 쓸 수 없어요',
  message: `일기는 하루에 ${DAILY_WRITE_LIMIT}개까지 쓸 수 있어요. 내일 다시 써 주세요.`,
};

/** 날짜별 일기 묶음 { 'YYYY-MM-DD': [diary, ...] } */
export function groupDiariesByDate(diaries) {
  return diaries.reduce((acc, diary) => {
    (acc[diary.date] ??= []).push(diary);
    return acc;
  }, {});
}
