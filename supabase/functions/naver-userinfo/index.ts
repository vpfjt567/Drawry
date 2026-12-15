// Supabase Edge Function: naver-userinfo
// 네이버 로그인 보조 함수 (backend/app/api/auth_naver.py 와 같은 동작).
//
// 네이버 사용자 정보 응답은 {"resultcode": "00", "response": {...}} 처럼 한 겹 감싸져 있어서
// Supabase 커스텀 OAuth 제공자(custom:naver)가 email·id를 찾지 못한다.
// 그래서 Supabase의 Userinfo URL을 이 함수로 지정하고, 여기서 네이버 응답을 펼쳐서 돌려준다.
//
// 호출 흐름: Supabase Auth 서버 → (Bearer 네이버 access token) → 이 함수 → 네이버 /v1/nid/me
// - Supabase 로그인 토큰이 아니라 네이버 토큰으로 호출되므로 Verify JWT는 꺼야 한다.
// - 토큰과 사용자 정보(이메일 등)는 로그에 남기지 않는다.
// - 비밀값(키)은 필요 없다. 네이버 토큰만 그대로 전달한다.

const NAVER_USERINFO_URL = "https://openapi.naver.com/v1/nid/me";
const TIMEOUT_MS = 5000;

function errorResponse(status: number, code: string, message: string): Response {
  return Response.json({ error: { code, message } }, { status });
}

Deno.serve(async (req: Request) => {
  if (req.method !== "GET" && req.method !== "POST") {
    return errorResponse(405, "METHOD_NOT_ALLOWED", "GET 요청만 지원합니다.");
  }

  const authorization = req.headers.get("Authorization") ?? "";
  if (!authorization.toLowerCase().startsWith("bearer ")) {
    return errorResponse(401, "UNAUTHORIZED", "Authorization 헤더가 필요합니다.");
  }

  let data: { resultcode?: string; response?: Record<string, string | null> };
  try {
    const naverRes = await fetch(NAVER_USERINFO_URL, {
      headers: { Authorization: authorization },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!naverRes.ok) {
      console.log(`네이버 사용자 정보 조회 실패: HTTP ${naverRes.status}`);
      return errorResponse(401, "NAVER_TOKEN_INVALID", "네이버 토큰이 유효하지 않습니다.");
    }
    data = await naverRes.json();
  } catch (_error) {
    console.log("네이버 사용자 정보 서버 연결 실패");
    return errorResponse(502, "NAVER_UNAVAILABLE", "네이버 서버에 연결할 수 없습니다.");
  }

  const profile = data?.response;
  if (data?.resultcode !== "00" || !profile || typeof profile !== "object") {
    return errorResponse(401, "NAVER_TOKEN_INVALID", "네이버 사용자 정보를 가져오지 못했습니다.");
  }

  const naverId = profile.id;
  if (!naverId) {
    return errorResponse(502, "NAVER_PROFILE_INVALID", "네이버 사용자 ID가 없습니다.");
  }

  const nickname = profile.nickname || profile.name || null;
  const picture = profile.profile_image || null;

  // Supabase가 어떤 필드 이름을 읽는지 문서에 없어서, 흔히 쓰는 이름을 모두 담아 보낸다 (백엔드 버전과 동일)
  return Response.json({
    sub: naverId,
    id: naverId,
    email: profile.email ?? null,
    // 네이버 '연락처 이메일'은 소유 확인 여부를 알 수 없으므로, 다른 계정과 자동 연결되지 않게 false로 둔다
    email_verified: false,
    name: nickname,
    nickname: nickname,
    preferred_username: nickname,
    picture: picture,
    avatar_url: picture,
  });
});
