# AI-Diary

AI 그림 일기장 프로젝트의 초기 저장소입니다. FastAPI 백엔드와 React 프론트엔드의 기본 실행 구조를 제공합니다. LLM, 이미지 생성 AI, 데이터베이스 기능은 아직 연결되어 있지 않습니다.

## 폴더 구조

```text
AI-Diary/
├── .venv/                      # 로컬 Python 가상환경 (Git 제외)
├── backend/app/                # FastAPI 애플리케이션
│   ├── api/                     # REST API 엔드포인트
│   ├── services/                # 서비스 로직
│   ├── models/                  # 데이터베이스 모델
│   ├── schemas/                 # 요청 및 응답 구조
│   ├── core/                    # 공통 설정
│   └── main.py                  # 애플리케이션 진입점
├── frontend/                    # React 애플리케이션
│   ├── public/
│   ├── src/                     # components, pages, api, store, assets
│   ├── index.html
│   └── package.json
├── static/                      # 아이콘 및 이미지 리소스
└── docs/                        # planning, api, meeting 문서
```

## 초기 실행 환경 설정

### Backend (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --reload
```

서버 기본 주소는 `http://127.0.0.1:8000`이며, FastAPI 문서는 `http://127.0.0.1:8000/docs`에서 확인할 수 있습니다.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Vite가 출력하는 로컬 주소에서 기본 화면을 확인할 수 있습니다. Tailwind CSS와 Redux Toolkit 패키지는 프론트엔드 의존성에 등록되어 있습니다. 화면 기능과 상태 로직은 아직 구현하지 않았습니다.

### 환경 변수

로컬 개발은 프로젝트 루트의 `.env`에서 환경 변수를 읽습니다. 실제 Cloudflare API Token은 사용자가 Drewary의 온보딩 또는 계정 설정에서 등록하며, 백엔드가 사용자별로 암호화해 저장합니다.

개인 토큰 암호화에 쓸 서버 비밀값을 한 번 생성해 `.env`와 배포 환경변수에 `CLOUDFLARE_CREDENTIALS_ENCRYPTION_KEY`로 설정하세요.

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

생성한 값을 백업하고 유지하세요. 이 값이 바뀌면 기존 사용자 토큰을 복호화할 수 없어 다시 등록해야 합니다. 실제 API Token이나 암호화 키를 저장소에 커밋하지 마세요.
