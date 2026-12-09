import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { getMe } from '../api/userApi.js';

// 토큰 자체는 Redux에 저장하지 않는다. (Supabase가 보관·갱신하고, 필요할 때 세션에서 꺼내 쓴다)
const initialState = {
  sessionStatus: 'loading', // 'loading' | 'signedIn' | 'signedOut'
  accountName: null, // 카카오/구글/네이버가 준 이름 (백엔드 프로필을 못 받았을 때 닉네임 대신 표시)
  accountEmail: null, // 로그인한 계정의 이메일 (Supabase 세션). 제공자가 안 주면 null
  profile: null, // GET /api/v1/users/me 응답
  isNewUser: false, // 첫 로그인 여부 (닉네임 설정 화면으로 보낼 때 사용 예정)
  profileStatus: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
  profileError: null,
};

/** 내 프로필 불러오기. 토큰은 api/client.js가 Supabase 세션에서 꺼내 붙인다 */
export const fetchMe = createAsyncThunk('auth/fetchMe', async (_, { rejectWithValue }) => {
  try {
    return await getMe();
  } catch (error) {
    return rejectWithValue({ code: error.code, status: error.status, message: error.message });
  }
});

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    /** payload: { accountName, accountEmail } (선택) */
    signedIn(state, action) {
      state.sessionStatus = 'signedIn';
      if (action.payload?.accountName !== undefined) state.accountName = action.payload.accountName;
      if (action.payload?.accountEmail !== undefined) state.accountEmail = action.payload.accountEmail;
    },
    signedOut() {
      return { ...initialState, sessionStatus: 'signedOut' };
    },
    /** PATCH /users/me 응답으로 내 프로필을 바꾼다 (가입 설정, 마이페이지 수정 후) */
    profileUpdated(state, action) {
      const { is_new_user: _ignored, ...profile } = action.payload;
      state.profile = profile;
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

export const { signedIn, signedOut, profileUpdated } = authSlice.actions;
export default authSlice.reducer;

/**
 * 화면에 보여 줄 내 이름: 드루어리 닉네임(site_name) → (닉네임을 아직 정하기 전이면) 소셜 로그인 이름 → 기본값
 * 친구 찾기·친구 목록에서 다른 사람에게 보이는 이름도 site_name이다.
 */
export function selectDisplayName(state) {
  const { profile, accountName } = state.auth;
  return profile?.site_name || profile?.nickname || accountName || '드루어리 사용자';
}

/** 가입한 이메일: 백엔드 프로필 이메일 → 로그인 세션 이메일. 없으면 null (화면에서 줄을 숨김) */
export function selectEmail(state) {
  const { profile, accountEmail } = state.auth;
  return profile?.email || accountEmail || null;
}
