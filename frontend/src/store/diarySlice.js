import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { createDiary, deleteDiary, listMyDiaries, updateDiary } from '../api/diaryApi.js';
import { createMockComics } from '../mocks/mainMock.js';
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

/** 만료된 그림 주소만 새로 받기. 로딩 상태를 바꾸지 않아서 보던 화면(작성 중인 글 포함)이 그대로 유지된다 */
export const refreshDiaryImages = createAsyncThunk(
  'diary/refreshDiaryImages',
  async (_, { getState }) => {
    const before = Object.fromEntries(getState().diary.diaries.map((diary) => [diary.id, diary.imageUrl]));
    return { before, items: await listMyDiaries() };
  },
  { condition: (_, { getState }) => getState().diary.status === 'succeeded' },
);

/**
 * 일기 저장. id가 있으면 수정(PATCH), 없으면 새로 저장(POST).
 * payload: { id?, date, title, content, visibility, imagePreviewId? }  (visibility: true 친구 공개 / false 비공개)
 * 새 일기는 저장 전에 생성한 그림 미리보기 ID를 함께 보낸다.
 */
export const saveDiary = createAsyncThunk(
  'diary/saveDiary',
  async ({ id, date, title, content, visibility, imagePreviewId, fontId, removeImage }, { rejectWithValue }) => {
  try {
    return id
      ? await updateDiary(id, { title, content, visibility, fontId, imagePreviewId, removeImage })
      : await createDiary({ date, title, content, visibility, imagePreviewId, fontId });
  } catch (error) {
    return rejectWithValue(toErrorPayload(error));
  }
  },
);

/** 일기 삭제 (DELETE /api/v1/diaries/{id}). payload: 일기 id */
export const removeDiary = createAsyncThunk('diary/removeDiary', async (id, { rejectWithValue }) => {
  try {
    await deleteDiary(id);
    return id;
  } catch (error) {
    return rejectWithValue(toErrorPayload(error));
  }
});

function createInitialState() {
  return {
    diaries: [], // 나의 일기 (GET /api/v1/diaries)
    status: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
    error: null,
    comics: createMockComics(), // 한주 만화 (아직 API 없음 → mock)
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
      .addCase(refreshDiaryImages.fulfilled, (state, action) => {
        const { before, items } = action.payload;
        const urls = new Map(items.map((item) => [item.id, item.imageUrl]));
        state.diaries.forEach((diary) => {
          // 받는 사이에 저장해서 그림이 바뀐 일기는 건드리지 않는다
          if (urls.get(diary.id) && diary.imageUrl === before[diary.id]) diary.imageUrl = urls.get(diary.id);
        });
      })
      .addCase(saveDiary.fulfilled, (state, action) => {
        const diary = action.payload;
        const index = state.diaries.findIndex((item) => item.id === diary.id);
        if (index >= 0) state.diaries[index] = diary;
        else state.diaries = sortDiaries([...state.diaries, diary]);
        state.selectedDate = diary.date;
        state.selectedDiaryId = diary.id;
      })
      .addCase(removeDiary.fulfilled, (state, action) => {
        state.diaries = state.diaries.filter((diary) => diary.id !== action.payload);
        // 지운 일기를 보고 있었다면 가장 최근 일기로
        if (state.selectedDiaryId === action.payload) {
          const latest = state.diaries.at(-1);
          state.selectedDiaryId = latest?.id ?? null;
          state.selectedDate = latest?.date ?? todayKey();
        }
      })
      // 로그아웃하면 이전 사용자의 일기를 지운다
      .addCase(signedOut, () => createInitialState());
  },
});

export const { selectDate, selectDiary } = diarySlice.actions;
export default diarySlice.reducer;

/** 한 날짜에 쓸 수 있는 일기 수 (날짜당 1개) */
export const DIARIES_PER_DATE = 1;


/** 날짜별 일기 묶음 { 'YYYY-MM-DD': [diary, ...] } */
export function groupDiariesByDate(diaries) {
  return diaries.reduce((acc, diary) => {
    (acc[diary.date] ??= []).push(diary);
    return acc;
  }, {});
}
