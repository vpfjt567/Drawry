// FastAPI 호출용 axios 인스턴스. 도메인별 API 파일(userApi, diaryApi …)은 모두 이 client를 쓴다.
// - 요청 인터셉터: 로그인 상태면 Supabase access token을 Authorization: Bearer 로 자동으로 붙인다
// - 응답 인터셉터: 실패 응답을 { code, status, message }를 가진 Error 하나로 맞춘다
// 토큰 갱신은 Supabase가 만료 전에 자동으로 하므로 여기서 따로 처리하지 않는다.
import axios from 'axios';
import { supabase } from './supabaseClient.js';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

const client = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
  timeout: 60_000, // 그림 생성처럼 오래 걸리는 요청도 있어 넉넉하게
});

client.interceptors.request.use(async (config) => {
  const { data } = (await supabase?.auth.getSession()) ?? { data: {} };
  const token = data?.session?.access_token;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(toApiError(error)),
);

/**
 * axios 오류 → 화면에서 쓰기 쉬운 Error
 * 백엔드 공통 오류 형식: {"error": {"code", "message"}}
 */
function toApiError(error) {
  // 서버에 닿지 못함 (서버 꺼짐, 네트워크 끊김, 시간 초과)
  if (!error.response) {
    const apiError = new Error(
      error.code === 'ECONNABORTED'
        ? '서버 응답이 너무 늦어요. 잠시 후 다시 시도해 주세요.'
        : '서버에 연결할 수 없어요. 백엔드 서버가 켜져 있는지 확인해 주세요.',
    );
    apiError.code = 'NETWORK_ERROR';
    return apiError;
  }

  const { status, data } = error.response;
  const apiError = new Error(data?.error?.message ?? '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.');
  apiError.code = data?.error?.code ?? (status === 401 ? 'UNAUTHORIZED' : 'HTTP_ERROR');
  apiError.status = status;
  return apiError;
}

export default client;
