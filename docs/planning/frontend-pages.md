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
│   ├── hanji-texture.png      # 한지 배경 텍스처 (1024px 타일)
│   └── samples/
│       ├── diary-sample.svg   # 나의 일기 예시 그림 (mock 데이터용)
│       └── comic-sample.svg   # 한주 만화 예시 4컷 (mock 데이터용)
└── src/
    ├── main.jsx               # Redux Provider + BrowserRouter
    ├── App.jsx                # 라우트 정의, 알림창 Provider
    ├── index.css              # 디자인 토큰(색·폰트), 한지 배경·스크롤바 클래스
    ├── api/
    │   ├── supabaseClient.js  # Supabase 클라이언트, 소셜 로그인/로그아웃
    │   └── userApi.js         # FastAPI 호출 (/api/v1/users/me)
    ├── mocks/
    │   └── mainMock.js        # 메인 화면 예시 데이터 (일기·만화·친구 일기)
    ├── utils/
    │   └── date.js            # 날짜 계산·표시 ('YYYY-MM-DD' 문자열 기준)
    ├── store/
    │   ├── index.js           # Redux store
    │   ├── authSlice.js       # 로그인 상태, 내 프로필
    │   └── diarySlice.js      # 일기 목록, 선택한 날짜/일기 (달력 ↔ 슬라이드 연동)
    ├── components/
    │   ├── AuthListener.jsx   # Supabase 로그인 상태 → Redux 반영
    │   ├── ProtectedRoute.jsx # 로그인 필요한 페이지 보호
    │   ├── LoadingScreen.jsx  # 로딩 화면
    │   ├── AlertDialog.jsx    # 알림창 (AlertProvider, useAlert)
    │   ├── icons.jsx          # 선 아이콘 모음
    │   ├── SocialLoginButton.jsx # 카카오·네이버·구글 버튼
    │   ├── Footer.jsx         # 하단 푸터
    │   ├── layout/
    │   │   ├── MainLayout.jsx # 로고 + 본문 + 오른쪽 메뉴 + 푸터
    │   │   └── SideMenu.jsx   # 친구 찾기 / 마이페이지 / 로그아웃
    │   └── main/
    │       ├── Slider.jsx         # 공통 슬라이드 (좌우 버튼 + 점)
    │       ├── DiarySlider.jsx    # 나의 일기 (달력과 연동)
    │       ├── ComicSlider.jsx    # 한주 만화
    │       ├── DiaryCalendar.jsx  # 달력
    │       ├── TodayComment.jsx   # 오늘의 코멘트
    │       ├── FriendDiaryList.jsx # 친구의 일기
    │       └── ChatbotButton.jsx  # 챗봇 버튼
    └── pages/
        ├── LoginPage.jsx      # /login
        ├── MainPage.jsx       # / (메인)
        └── DiaryWritePage.jsx # /diary/new (일기 쓰기, 현재 자리만)
```

### 1-4. 라우트

| 경로 | 페이지 | 로그인 필요 | 비고 |
|---|---|---|---|
| `/login` | LoginPage | X | 이미 로그인했으면 `/`로 이동 |
| `/` | MainPage | O | 메인 (나의 일기·달력·코멘트·한주 만화·친구의 일기) |
| `/diary/new?date=YYYY-MM-DD` | DiaryWritePage | O | 일기 쓰기. **현재는 자리만** (작성 화면 시안 나오면 구현) |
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
| `brown` / `brown-hover` | `#5B3E2E` / `#4A3225` | 주요 버튼(일기 쓰기·챗봇·알림창 확인), 오늘 날짜 동그라미 |
| `slide` | `#EFE5DA` | 슬라이드·달력 썸네일 배경 |
| `dash` | `#E3D6C4` | 달력 빈 칸 점선 |
| `side` | `#FDFBF7` | 오른쪽 메뉴 영역 배경 |

공통 클래스: `.hanji-bg`(한지 배경), `.thin-scrollbar`(얇은 스크롤바)

| 폰트 토큰 | 폰트 | 용도 |
|---|---|---|
| `font-sans` | Pretendard (가변 폰트) | **기본 폰트**. 본문·안내 문구·버튼 등 (body 기본값이라 클래스를 안 붙여도 적용) |
| `font-serif` | Gowun Batang (400, 700) | 로그인 메인 제목·"시작하기" 제목(Bold), 메인 화면 섹션 제목, 푸터 워드마크 |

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
| `accountName` | 문자열 / `null` | 소셜 계정 이름 (닉네임을 못 받았을 때 대신 표시) |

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

## 3. 메인 페이지 (`/`)

파일: `src/pages/MainPage.jsx`, `src/components/layout/*`, `src/components/main/*`, `src/store/diarySlice.js`

> 백엔드에 일기·만화·친구 조회 API가 아직 없어서 **모든 데이터는 `src/mocks/mainMock.js`의 예시 데이터**입니다.
> 예시 일기 날짜는 "오늘" 기준(6일 전, 5일 전, 3일 전, 어제 각 1개)으로 만들어서 언제 실행해도 달력에 보입니다.
> 각 일기에는 일기 날짜(`date`)와 별도로 **작성한 날짜(`createdAt`)**가 있습니다. 예시는 둘 다 같은 날로 되어 있습니다.
> API가 생기면 `diarySlice`의 초기값을 API 응답으로 바꾸면 됩니다.

### 3-1. 화면 구성 (시안 기준)

```text
┌──────────────────────── 본문(한지 배경) ─────────────────────────┬─ 오른쪽 메뉴 ─┐
│                         [Drewary 로고]                          │ ○○님          │
│                                                                 │ 이메일        │
│                                                                 │ ───────────── │
│                                                                 │ 친구 찾기     │
│  나의 일기            [일기 쓰기]    2026년 12월        [<][>]  │ 마이페이지    │
│  ┌──────────────────────────┐   ┌──────── 달력 ────────┐      │ 로그아웃      │
│  │ < 나의 일기 슬라이드    > │   └──────────────────────┘      │               │
│  │                          │   오늘의 코멘트       12월 6일 토요일 │               │
│  │         • ━ • •          │   ┌─ 코멘트(2줄, 넘치면 스크롤) ─┐ │               │
│  └──────────────────────────┘   └──────────────────────────────┘ │               │
│  한주 만화                       친구의 일기             전체 보기 │               │
│  ┌──────────────────────────┐   ┌──────────────────────────────┐ │               │
│  │ < 한주 만화 슬라이드    > │   │ 친구 일기 목록 (만화와 같은 높이) │ │               │
│  └──────────────────────────┘   └──────────────────────────────┘ │               │
│                                                       (챗봇 버튼) │               │
├─────────────────────────────── 푸터 ───────────────────────────────────────────────┤
```

- 섹션 제목(나의 일기, 2026년 12월, 오늘의 코멘트, 한주 만화, 친구의 일기)은 고운바탕 **굵게(700)**, 나머지는 Pretendard
- 오른쪽 메뉴 너비 268px. 1024px 미만(모바일·태블릿)에서는 **화면 아래 고정 바**로 바뀜: 친구 찾기·마이페이지·로그아웃 3칸(아이콘 위, 글자 아래), 닉네임·이메일은 숨김. 고정 바에 가리지 않도록 화면 아래 여백(72px)을 두고, 챗봇 버튼은 바 위로 올라감
- 2열 배치는 1280px(xl) 이상. 그보다 좁으면 1열로 쌓임 (나의 일기 → 달력 → 코멘트 → 한주 만화 → 친구의 일기)
- 챗봇 버튼은 스크롤해도 본문 오른쪽 아래에 따라옴 (sticky)
  - 1808px 이상: 본문과 오른쪽 메뉴 사이 여백 한가운데에 떠서 **내용을 가리지 않음**
  - 1808px 미만: 여백이 좁아 본문 오른쪽 끝에 맞춰 **내용 위에 겹쳐** 뜸 (1024px 미만에서는 하단 메뉴 바 위)
- **나의 일기 슬라이드는 정사각형(1:1)**. 일기 그림(AI 생성 이미지)도 정사각형 기준이며, 비율이 다른 그림은 가운데를 기준으로 잘라서 채움(`object-cover`)
- **정사각형 그림 위·아래 끝 = 달력 상자 위 끝·오늘의 코멘트 아래 끝** (1280px 이상 2열). 달력이 남는 높이를 채우고, 주(week) 줄 간격과 날짜 칸 높이(24~64px)가 자동으로 늘고 줄어서 맞춤
  - 확인한 너비: 1600·1920px는 5주·6주 달 모두 위·아래 일치. 1440px 6주 달은 아래 끝이 조금(약 10~20px) 어긋남
  - 1280~1440px 근처는 그림이 작아서 날짜 칸을 최소(24px)로 줄여도 달력이 더 길어 **완전히 맞지 않음** (5주 달 약 69px, 6주 달 약 103px 차이)

### 3-2. 달력 ↔ 나의 일기 슬라이드 연동

Redux `diary` 상태의 `selectedDate`(선택한 날짜)와 `selectedDiaryId`(선택한 일기)를 달력과 슬라이드가 함께 봅니다.

| 동작 | 결과 |
|---|---|
| 달력에서 일기가 있는 날짜 클릭 | `selectDate` → 그 날짜의 일기로 슬라이드 이동, 코멘트도 그 일기로 바뀜 |
| 슬라이드 좌우 버튼 / 아래 점 클릭 | `selectDiary` → 달력의 선택 표시(테두리)가 그 일기 날짜로 이동. 다른 달이면 달력도 그 달로 넘어감 |
| 처음 열었을 때 | 가장 최근 일기를 선택 |

- 슬라이드 순서 = 일기 날짜 오름차순
- 일기는 날짜당 1개이므로 달력 칸 하나 = 슬라이드 한 장
- 슬라이드 왼쪽 위에 **날짜만** 표시 (`12.4`). 일기 제목은 화면에 보이지 않고 그림 대체 텍스트(alt)에만 들어감
- 점이 10개를 넘으면 `3 / 12`처럼 숫자로 표시

### 3-3. 달력 날짜 칸

| 날짜 | 모양 | 클릭하면 |
|---|---|---|
| 일기 있음 | 그림 썸네일 | 날짜 선택 → 슬라이드 연동 |
| 오늘(일기 없음) | 진한 갈색 점선 + `+`, 날짜 숫자는 갈색 동그라미 | 일기 쓰기(`/diary/new?date=오늘`) |
| 지난날(일기 없음) | 연한 점선, 마우스를 올리면 `+` | 일기 쓰기(`/diary/new?date=그날`) |
| 오늘 이후 | 연한 점선, 숫자 흐리게 | **알림창** "아직 일기를 쓸 수 없어요" |
| 다른 달 | 숫자만 흐리게 | - |

- 선택한 날짜는 칸에 갈색 테두리(ring)
- 달 이동: `<` 이전 달은 제한 없음, `>` 다음 달은 이번 달까지만
- **일기 개수 제한** (`src/store/diarySlice.js`)

  | 규칙 | 값 | 막혔을 때 |
  |---|---|---|
  | 한 날짜에 쓸 수 있는 일기 | 1개 (`DIARIES_PER_DATE`) | 이미 쓴 날은 달력에서 누르면 그 일기로 이동. 오늘 이미 썼는데 "일기 쓰기"를 누르면 "이미 일기를 썼어요" 알림창 |
  | 하루(실제 오늘)에 새로 쓸 수 있는 일기 | 3개 (`DAILY_WRITE_LIMIT`) | 지난 날짜 일기를 몰아 써도 오늘 쓴 것이 3개가 되면 "오늘은 더 쓸 수 없어요" 알림창 |

  - 예: 오늘 5일 전·4일 전·2일 전 일기를 썼으면, 오늘 날짜 일기는 오늘 더 쓸 수 없음. 내일이 되면 지난날 일기로 쓸 수 있음
  - "오늘 쓴 개수"는 일기의 `createdAt`(작성한 날짜)으로 셈

### 3-4. 오늘의 코멘트

- 선택한 일기의 AI 코멘트를 보여 주고, 오른쪽에 선택한 날짜(`12월 6일 토요일`) 표시
- 상자 높이는 **2줄로 고정**(줄 높이 30px × 2). 2줄을 넘으면 상자 안에 얇은 스크롤바가 생김 (예시: 3일 전 일기 "친구와 늦은 저녁")
- 선택한 날짜에 일기가 없으면 "이 날의 일기를 쓰면 AI가 따뜻한 코멘트를 남겨 줄 거예요." 안내

### 3-5. 한주 만화 / 친구의 일기

- 한주 만화: 최신 주부터 슬라이드. 왼쪽 위에 **기간만** 표시 (`12.1 ~ 12.7`). 만화 제목은 그림 대체 텍스트(alt)에만 들어감
- 친구의 일기: 이름 첫 글자 아바타, `이름 · 30분 전`, 제목
  - **목록 상자 높이 = 옆의 한주 만화 슬라이드 높이** (1280px 이상). 목록이 3개뿐이어도 상자는 같은 높이를 유지
  - **칸 높이 = 상자 높이의 1/5** (1280px 이상) → 항상 5개가 꽉 차게 보이고, 6번째부터는 상자 안에서 스크롤. 칸 높이는 화면 너비에 따라 약 66px(1280px) ~ 103px(1920px)
  - 방법: 만화 슬라이드가 비율(`aspect-[757/531]`)로 행 높이를 정하고, 친구 목록은 내용이 높이를 만들지 않도록 `absolute inset-0`으로 채움

### 3-6. 내 닉네임·이메일 (오른쪽 메뉴 맨 위)

파일: `src/components/layout/SideMenu.jsx`

| 항목 | 내용 |
|---|---|
| 위치 | 오른쪽 메뉴의 "친구 찾기" **위**. 아래에 구분선을 두고 메뉴와 나눔 |
| 문구 | 1줄 `○○님` · 2줄 가입한 이메일(작은 글씨, 연한 갈색). 인사말("안녕하세요,")은 넣지 않음. 프로필 사진은 표시하지 않음 |
| 이메일 | 백엔드 프로필(`/users/me`의 `email`) → 없으면 로그인 세션(Supabase)의 이메일. 카카오처럼 이메일을 주지 않은 계정은 **이메일 줄을 숨김**. 길면 말줄임, 마우스를 올리면 전체 표시 (`selectEmail`, `src/store/authSlice.js`) |
| 글꼴 | Pretendard. **닉네임만 굵게**, "님"은 보통 굵기·연한 갈색(`ink-soft`) |
| 긴 닉네임 | **닉네임만** 말줄임: `드루어리…님`. "님"은 항상 보임 |
| 전체 닉네임 보기 | 닉네임에 마우스를 올리면 툴팁(`title`)으로 전체 표시. CSS로만 자르므로 스크린리더는 전체 닉네임을 읽음 |
| 좁은 화면(1024px 미만) | 메뉴가 화면 아래 고정 바로 바뀌고 **닉네임·이메일은 표시하지 않음** |

- 표시 가능한 길이: 세로 메뉴 기준 닉네임 약 7~8글자 (백엔드는 닉네임을 최대 30자까지 허용)
- 닉네임 가져오는 순서: 백엔드 `/users/me`의 `nickname` → (백엔드를 못 부른 경우) 카카오/구글/네이버가 준 이름(Redux `auth.accountName`) → `드루어리 사용자`
- 선택 함수: `selectDisplayName` (`src/store/authSlice.js`)
- 참고: 나중에 닉네임 설정 화면을 만들 때 권장 길이(예: 12자)를 안내하면 말줄임이 줄어듦. 최대 길이 변경은 백엔드와 협의 필요

### 3-7. 준비 중 기능 (누르면 "준비 중이에요" 알림창)

- 오른쪽 메뉴의 친구 찾기, 마이페이지
- 친구의 일기 항목, 전체 보기
- 챗봇 버튼
- 로그아웃은 실제로 동작 (Supabase 로그아웃 → `/login`)

### 3-8. 알림창 (`src/components/AlertDialog.jsx`)

- 브라우저 기본 `<dialog>`로 만든 디자인 알림창. Esc, 바깥 클릭, 확인 버튼으로 닫힘
- 어디서든 `const showAlert = useAlert(); showAlert({ title, message })`로 사용

### 3-9. 확인한 내용

- 빌드 성공 (메인 화면, 닉네임 표시·말줄임 수정 포함)
- **브라우저 화면 확인은 아직 안 함**: 메인 화면은 로그인이 필요해서 사용자 로그인 후 진행 예정 (결과 갱신 예정)

---

## 4. 일기 쓰기 (`/diary/new?date=YYYY-MM-DD`)

파일: `src/pages/DiaryWritePage.jsx`

- **현재는 자리만 있는 화면**입니다. 선택한 날짜와 "일기 작성 화면은 준비 중이에요" 안내, 메인으로 돌아가기 버튼
- 주소의 날짜가 잘못되었으면 오늘 날짜로, 오늘 이후 날짜면 "아직 쓸 수 없는 날이에요" 안내
- 작성 화면 시안이 나오면 구현 예정 (그림 테마: 백엔드 기준 크레파스·수채화·웹툰·색연필)

---

## 5. 남은 작업 / 요청 사항

### 프런트엔드
- [ ] `.env.local` 값을 채운 뒤 카카오·네이버·구글 실제 로그인 테스트
- [ ] 첫 로그인(`is_new_user: true`) 시 닉네임 설정 화면 (`PATCH /api/v1/users/me`)
- [x] 홈 임시 화면을 메인(캘린더/일기) 화면으로 교체
- [ ] 일기 쓰기 화면 (시안 필요)
- [ ] 친구 찾기, 마이페이지, 친구 일기 보기, 챗봇 화면
- [ ] 백엔드 API가 나오면 mock 데이터 교체

### 백엔드와 맞출 것
- [ ] **일기 개수 제한**: 한 날짜에 1개, 하루(작성일 기준)에 3개까지. 백엔드·DB에서도 같은 규칙으로 막아야 함 (프런트 검사만으로는 우회 가능)
- [ ] 일기 목록 응답에 **작성일(`created_at`)** 포함 필요 (오늘 쓴 개수 계산용). 또는 "오늘 더 쓸 수 있는지"를 알려 주는 값

### 백엔드에 필요한 API (메인 화면 기준)
- [ ] 내 일기 목록 (월별): 날짜, 제목, 그림 URL, AI 코멘트(`ai_review`)
- [ ] 한주 만화 목록: 기간, 제목, 그림 URL
- [ ] 친구의 최근 일기 목록: 친구 이름, 제목, 작성 시각

### Supabase 설정 (대시보드 담당자)
- [ ] Authentication → Providers: Kakao, Google 활성화, 커스텀 제공자 `naver` 등록 (백엔드 담당 진행)
- [ ] Authentication → URL Configuration → Redirect URLs에 `http://localhost:5173/**` 추가
- [ ] 카카오 앱 동의 항목 확인: Supabase는 기본으로 닉네임·프로필 사진·이메일(`account_email`)을 요청합니다. 카카오 앱에서 이메일 동의 항목이 설정되어 있지 않으면 로그인 오류가 납니다.

### 백엔드 요청 사항
- [x] 네이버 로그인: Supabase 커스텀 제공자 `custom:naver` + `GET /api/v1/auth/naver/userinfo`로 연동됨 (`9e2673c`). 프런트 버튼 연결 완료
- [x] `security.py` import 누락: main(`eedff53`)에서 해결됨
- [ ] 일기 분석 API `POST /diary/analyze`가 `/api/v1` 밖에 있고 로그인 확인이 없음. 의도한 것인지 확인 필요
