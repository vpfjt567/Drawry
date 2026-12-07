import { configureStore } from '@reduxjs/toolkit';
import authReducer from './authSlice.js';
import diaryReducer from './diarySlice.js';

export const store = configureStore({
  reducer: {
    auth: authReducer,
    diary: diaryReducer,
  },
});
