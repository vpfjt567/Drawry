import { createClient } from '@supabase/supabase-js';

// 프런트는 Supabase를 "로그인"에만 사용한다. 데이터는 FastAPI를 통해 주고받는다.
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

export const isSupabaseConfigured = Boolean(supabaseUrl && supabaseAnonKey);

if (!isSupabaseConfigured) {
  console.warn(
    '[Drewary] VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY가 비어 있습니다. frontend/.env.local을 확인하세요.',
  );
}

export const supabase = isSupabaseConfigured
  ? createClient(supabaseUrl, supabaseAnonKey, {
      auth: {
        flowType: 'pkce', // 로그인 후 돌아온 주소의 ?code= 를 세션으로 교환 (토큰이 URL에 노출되지 않음)
        persistSession: true, // 새로고침해도 로그인 유지 (localStorage)
        autoRefreshToken: true, // access token 만료 전에 자동 갱신
        detectSessionInUrl: true,
      },
    })
  : null;

// 화면에서 쓰는 이름 → Supabase 제공자 이름
// 네이버는 Supabase 기본 제공자가 아니라 "커스텀 OAuth 제공자"로 등록되어 있다 (사용자 정보 변환: Supabase Edge Function naver-userinfo, supabase/functions/naver-userinfo)
const SUPABASE_PROVIDERS = {
  kakao: 'kakao',
  google: 'google',
  naver: 'custom:naver',
};

/**
 * 소셜 로그인 시작. 성공하면 카카오/네이버/구글 로그인 화면으로 이동한다.
 * 로그인이 끝나면 /login 으로 돌아온다.
 *  - 성공: supabase-js가 주소의 ?code= 를 세션으로 바꾸고, LoginPage가 / 로 보낸다
 *  - 실패: 주소에 ?error=...&error_description=... 이 붙어 오고, LoginPage가 안내 문구를 보여 준다
 */
export async function signInWithProvider(provider) {
  if (!supabase) {
    throw new Error('로그인 설정이 아직 되지 않았어요. 관리자에게 문의해 주세요.');
  }
  const { error } = await supabase.auth.signInWithOAuth({
    provider: SUPABASE_PROVIDERS[provider],
    options: { redirectTo: `${window.location.origin}/login` },
  });
  if (error) throw error;
}

/** 로그아웃. scope 'local': 이 브라우저의 세션만 지운다 (회원 탈퇴 직후처럼 서버에 계정이 없을 때) */
export async function signOut({ scope = 'global' } = {}) {
  if (!supabase) return;
  const { error } = await supabase.auth.signOut({ scope });
  if (error) throw error;
}

/** 현재 로그인 세션 (탈퇴 재로그인 확인용: 같은 사용자인지, 방금 로그인했는지) */
export async function getCurrentSession() {
  if (!supabase) return null;
  const { data, error } = await supabase.auth.getSession();
  if (error) throw error;
  return data.session;
}

/** 현재 Supabase 세션의 소셜 제공자 토큰. 제공자 연결 해제에만 사용한다. */
export async function getProviderAccessToken() {
  if (!supabase) return null;
  const { data, error } = await supabase.auth.getSession();
  if (error) throw error;
  return data.session?.provider_token ?? null;
}
