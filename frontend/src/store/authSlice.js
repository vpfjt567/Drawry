import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { getMe } from '../api/userApi.js';

// 토큰 자체는 Redux에 저장하지 않는다. (Supabase가 보관·갱신하고, 필요할 때 세션에서 꺼내 쓴다)
const initialState = {
  sessionStatus: 'loading', // 'loading' | 'signedIn' | 'signedOut'
  profile: null, // GET /api/v1/users/me 응답
  isNewUser: false, // 첫 로그인 여부 (닉네임 설정 화면으로 보낼 때 사용 예정)
  profileStatus: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
  profileError: null,
};

export const fetchMe = createAsyncThunk('auth/fetchMe', async (accessToken, { rejectWithValue }) => {
  try {
    return await getMe(accessToken);
  } catch (error) {
    return rejectWithValue({ code: error.code, status: error.status, message: error.message });
  }
});

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    signedIn(state) {
      state.sessionStatus = 'signedIn';
    },
    signedOut() {
      return { ...initialState, sessionStatus: 'signedOut' };
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchMe.pending, (state) => {
        state.profileStatus = 'loading';
        state.profileError = null;
      })
      .addCase(fetchMe.fulfilled, (state, action) => {
        const { is_new_user: isNewUser, ...profile } = action.payload;
        state.profile = profile;
        // 같은 세션에서 다시 불러와도 "첫 로그인" 표시는 유지
        state.isNewUser = state.isNewUser || Boolean(isNewUser);
        state.profileStatus = 'succeeded';
      })
      .addCase(fetchMe.rejected, (state, action) => {
        state.profileStatus = 'failed';
        state.profileError = action.payload ?? { message: action.error.message };
      });
  },
});

export const { signedIn, signedOut } = authSlice.actions;
export default authSlice.reducer;
