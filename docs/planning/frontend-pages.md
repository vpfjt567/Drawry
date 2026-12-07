# Drewary 프런트엔드 페이지 정리

프런트엔드(React) 화면 구성과 구현 내용을 한 곳에 정리하는 문서입니다. 페이지가 추가될 때마다 섹션을 추가합니다.

- 최종 수정: 2026-12-07
- 기술 스택: React 19, Vite 8, Tailwind CSS v4, Redux Toolkit, React Router 7, supabase-js 2

---

## 1. 공통

### 1-1. 실행 방법

```powershell
cd frontend
npm install
npm run dev
```

- 기본 주소: `http://localhost:5173`
- 백엔드(FastAPI)는 `http://localhost:8000`에서 따로 실행합니다. (백엔드 README 참고)

### 1-2. 환경변수 (`frontend/.env.local`)

`frontend/.env.example`을 복사해 `frontend/.env.local`을 만들고 값을 채웁니다. `.env.local`은 커밋되지 않습니다.

| 변수 | 설명 |
|---|---|
| `VITE_SUPABASE_URL` | Supabase 프로젝트 URL (`https://<project-ref>.supabase.co`) |
| `VITE_SUPABASE_ANON_KEY` | Supabase **공개용 키** (`sb_publishable_...` 또는 `anon`) |
| `VITE_API_BASE_URL` | FastAPI 주소. 비우면 `http://localhost:8000` |

> `VITE_`로 시작하는 값은 브라우저 JS에 그대로 포함됩니다.
> **시크릿 키(secret / service_role)와 DB 비밀번호는 절대 넣지 않습니다.** 이 값들은 백엔드 전용입니다.

값을 바꾼 뒤에는 `npm run dev`를 다시 실행해야 반영됩니다. 값이 비어 있으면 화면은 정상으로 보이지만, 로그인 버튼을 누르면 "로그인 설정이 아직 되지 않았어요" 안내가 나옵니다.

### 1-3. 폴더 구조

```text
frontend/
├── .env.example               # 환경변수 예시
├── index.html                 # 제목(Drewary), 웹폰트
├── public/img/
│   ├── logo-main.png          # 메인 로고 (투명 배경)
│   └── hanji-texture.png      # 한지 배경 텍스처 (1024px 타일)
└── src/
    ├── main.jsx               # Redux Provider + BrowserRouter
    ├── App.jsx                # 라우트 정의
    ├── index.css              # 디자인 토큰(색·폰트), 한지 배경 클래스
    ├── api/
    │   ├── supabaseClient.js  # Supabase 클라이언트, 소셜 로그인/로그아웃
    │   └── userApi.js         # FastAPI 호출 (/api/v1/users/me)
    ├── store/
    │   ├── index.js           # Redux store
    │   └── authSlice.js       # 로그인 상태, 내 프로필
    ├── components/
    │   ├── AuthListener.jsx   # Supabase 로그인 상태 → Redux 반영
    │   ├── ProtectedRoute.jsx # 로그인 필요한 페이지 보호
    │   ├── LoadingScreen.jsx  # 로딩 화면
    │   ├── SocialLoginButton.jsx # 카카오·네이버·구글 버튼
    │   └── Footer.jsx         # 하단 푸터
    └── pages/
        ├── LoginPage.jsx      # /login
        └── HomePage.jsx       # / (로그인 후 임시 화면)
```

### 1-4. 라우트

| 경로 | 페이지 | 로그인 필요 | 비고 |
|---|---|---|---|
| `/login` | LoginPage | X | 이미 로그인했으면 `/`로 이동 |
| `/` | HomePage | O | 임시 화면. 메인(캘린더/일기) 화면으로 교체 예정 |
| 그 외 | - | - | `/`로 이동 |

### 1-5. 디자인 토큰 (`src/index.css`)

Tailwind v4 `@theme`으로 정의해 `text-ink`, `bg-card`, `font-serif`처럼 클래스로 사용합니다.

| 토큰 | 값 | 용도 |
|---|---|---|
| `ink` | `#3B2A20` | 제목·본문 |
| `ink-soft` | `#6B584B` | 보조 문구 |
| `paper` | `#F4EEE4` | 한지 배경 기본색 |
| `paper-strong` | `#FAF8F4` | 푸터 등 밝은 면 |
| `card` | `#FFFDF9` | 카드 배경 |
| `line` | `#EBE3D6` | 테두리 |
| `accent` | `#B4553A` | 안내·오류 문구 |

| 폰트 토큰 | 폰트 | 용도 |
|---|---|---|
| `font-sans` | Pretendard (가변 폰트) | **기본 폰트**. 본문·안내 문구·버튼 등 (body 기본값이라 클래스를 안 붙여도 적용) |
| `font-serif` | Gowun Batang (400, 700) | 로그인 메인 제목·"시작하기" 제목(Bold), 푸터 워드마크 |

폰트는 `index.html`에서 불러옵니다. Pretendard는 jsDelivr CDN(`pretendard@v1.3.9`, 화면에 쓰인 글자만 내려받는 dynamic subset), 고운바탕은 Google Fonts를 사용합니다. 한지 배경은 `.hanji-bg` 클래스를 붙이면 됩니다.

### 1-6. 인증 흐름

프런트는 Supabase를 **로그인에만** 사용하고, 데이터는 FastAPI를 통해 주고받습니다.

```text
1. [로그인 버튼] supabase.auth.signInWithOAuth({ provider: 'kakao' | 'google' | 'custom:naver' })
       → 카카오/네이버/구글 로그인 화면으로 이동
2. 로그인 후 http://localhost:5173/login 으로 돌아옴
       → 성공: ?code=... 를 supabase-js가 세션으로 교환 (PKCE 방식, 토큰이 URL에 남지 않음)
               → LoginPage가 로그인 상태를 보고 / 로 이동
       → 실패: ?error=...&error_description=... → LoginPage가 안내 문구 표시
3. AuthListener가 로그인 상태 변화를 감지
       → Redux: sessionStatus = 'signedIn'
       → FastAPI GET /api/v1/users/me  (Authorization: Bearer <access_token>)
4. 백엔드가 토큰을 검증하고 내 프로필을 응답
       → 첫 로그인이면 users 행을 만들고 is_new_user: true
       → Redux: profile, isNewUser 저장
5. 로그아웃: supabase.auth.signOut() → sessionStatus = 'signedOut' → /login 으로 이동
```

- 화면에서 쓰는 이름과 Supabase 제공자 이름의 대응은 `src/api/supabaseClient.js`의 `SUPABASE_PROVIDERS`에 있습니다. (`kakao` → `kakao`, `google` → `google`, `naver` → `custom:naver`)
- 네이버는 Supabase 기본 제공자가 아니라 **커스텀 OAuth 제공자**(`custom:naver`)로 등록되어 있습니다. 네이버 사용자 정보는 Supabase 서버가 백엔드 `GET /api/v1/auth/naver/userinfo`를 호출해 받아 가므로, **프런트는 이 API를 직접 부르지 않습니다.** 개발 중에는 백엔드가 터널(공개 주소)로 열려 있어야 네이버 로그인이 동작합니다.
- 세션(토큰)은 supabase-js가 localStorage에 저장하고 자동 갱신합니다. **Redux에는 토큰을 저장하지 않습니다.**
- 토큰 갱신 시에는 프로필을 다시 부르지 않고, 로그인한 사용자가 바뀔 때만 `/users/me`를 호출합니다.

#### Redux `auth` 상태

| 필드 | 값 | 설명 |
|---|---|---|
| `sessionStatus` | `loading` / `signedIn` / `signedOut` | Supabase 로그인 여부 |
| `profile` | `{ id, nickname, email, profile_image_url }` | `/users/me` 응답 |
| `isNewUser` | `true` / `false` | 첫 로그인 여부 |
| `profileStatus` | `idle` / `loading` / `succeeded` / `failed` | 프로필 요청 상태 |
| `profileError` | `{ code, status, message }` | 프로필 요청 실패 정보 |

#### 사용하는 백엔드 API

| API | 설명 |
|---|---|
| `GET /api/v1/users/me` | 내 프로필 조회 (첫 로그인 시 자동 생성) |
| `PATCH /api/v1/users/me` | 닉네임 수정 `{ "nickname": "..." }` (1~30자). 함수만 준비, 화면은 미구현 |

백엔드 에러 형식 `{"error": {"code", "message"}}`의 `message`를 화면에 그대로 보여 줍니다. 서버에 연결할 수 없으면 "서버에 연결할 수 없어요" 안내를 보여 줍니다.

---

## 2. 로그인 페이지 (`/login`)

파일: `src/pages/LoginPage.jsx`, `src/components/SocialLoginButton.jsx`, `src/components/Footer.jsx`

### 2-1. 화면 구성 (시안 기준)

1. 로고 (`/img/logo-main.png`)
2. 소제목 "그림으로 남기는 하루"
3. 제목 "오늘의 이야기를 / 한 장의 그림으로" (Gowun Batang Bold)
4. 설명 "일기를 쓰면 그림이 되고, 한 주가 모이면 만화가 돼요. / 친구와 함께 서로의 하루를 나눠보세요."
5. 시작하기 카드 (제목 "시작하기"는 Gowun Batang Bold)
   - 안내 "소셜 계정으로 간편하게 로그인하세요. / 처음이라면 자동으로 가입돼요."
   - 카카오 / 네이버 / Google 버튼
   - 안내·오류 문구 영역 (메시지가 있을 때만 표시)
6. 푸터 "Drewary 일기와 함께 나를 그려간다"

배경은 한지 텍스처(`/img/hanji-texture.png`)를 반복합니다. 카드는 최대 너비 420px이고, 모바일(375px)에서는 좌우 16px 여백으로 화면에 맞춰집니다.

### 2-2. 버튼 동작

| 버튼 | 동작 | 색상 |
|---|---|---|
| 카카오 | Supabase `kakao` 로그인 | 배경 `#FEE500`, 글자 검정 85% |
| 네이버 | Supabase `custom:naver` 로그인 | 배경 `#03C75A`, 글자 흰색 |
| Google | Supabase `google` 로그인 | 흰 배경, 테두리 `#DADCE0` |

- 버튼을 누르면 모든 버튼이 비활성화되고, 누른 버튼에 "이동 중…"이 표시됩니다.
- 로그인 시작에 실패하면 버튼이 다시 활성화되고 카드 아래에 오류 문구가 나옵니다.
- 이미 로그인한 상태로 `/login`에 오면 `/`로 이동합니다.
- 소셜 로그인에 실패해 `/login?error=...`로 돌아오면 안내 문구를 보여 주고, 새로고침 시 다시 뜨지 않도록 주소에서 오류 정보를 지웁니다.
  - `access_denied`(사용자가 취소): "로그인이 취소되었어요. 다시 시도해 주세요."
  - 그 외: "로그인하지 못했어요. 잠시 후 다시 시도해 주세요." (자세한 내용은 브라우저 콘솔에 출력)

### 2-3. 확인한 내용

- 데스크톱(1000px), 모바일(375px)에서 시안과 같은 배치로 표시되고, 가로 스크롤이 생기지 않음
- Supabase 값이 없을 때 로그인 버튼 → 설정 안내 문구 표시
- `/login?error=access_denied&...` 접속 → 취소 안내 문구가 나오고 주소가 `/login`으로 정리됨
- 로그인하지 않은 상태로 `/` 접속 → `/login`으로 이동
- **실제 카카오/네이버/구글 로그인은 아직 테스트하지 않음** (`.env.local` 값 필요)

---

## 3. 홈 (임시, `/`)

파일: `src/pages/HomePage.jsx`

로그인이 끝까지 되는지 확인하기 위한 임시 화면입니다.

- `/users/me` 결과의 닉네임으로 "○○님, 반가워요!" 표시
- 첫 로그인(`isNewUser`)이면 "처음 오셨네요" 안내 (닉네임 설정 화면은 준비 중)
- 프로필 요청에 실패하면 오류 문구 표시 (예: 백엔드가 꺼져 있음)
- 로그아웃 버튼

---

## 4. 남은 작업 / 요청 사항

### 프런트엔드
- [ ] `.env.local` 값을 채운 뒤 카카오·네이버·구글 실제 로그인 테스트
- [ ] 첫 로그인(`is_new_user: true`) 시 닉네임 설정 화면 (`PATCH /api/v1/users/me`)
- [ ] 홈 임시 화면을 메인(캘린더/일기) 화면으로 교체

### Supabase 설정 (대시보드 담당자)
- [ ] Authentication → Providers: Kakao, Google 활성화, 커스텀 제공자 `naver` 등록 (백엔드 담당 진행)
- [ ] Authentication → URL Configuration → Redirect URLs에 `http://localhost:5173/**` 추가
- [ ] 카카오 앱 동의 항목 확인: Supabase는 기본으로 닉네임·프로필 사진·이메일(`account_email`)을 요청합니다. 카카오 앱에서 이메일 동의 항목이 설정되어 있지 않으면 로그인 오류가 납니다.

### 백엔드 요청 사항
- [x] 네이버 로그인: Supabase 커스텀 제공자 `custom:naver` + `GET /api/v1/auth/naver/userinfo`로 연동됨 (`9e2673c`). 프런트 버튼 연결 완료
- [x] `security.py` import 누락: main(`eedff53`)에서 해결됨
- [ ] 일기 분석 API `POST /diary/analyze`가 `/api/v1` 밖에 있고 로그인 확인이 없음. 의도한 것인지 확인 필요
