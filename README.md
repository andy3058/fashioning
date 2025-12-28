# AI Fashion Director

무신사 상품 기반 AI 코디 추천 서비스입니다. OpenAI GPT와 DALL-E를 활용하여 사용자 요청에 맞는 패션 코디를 추천하고 룩북 이미지를 생성합니다.

## 주요 기능

- 자연어로 코디 요청 (예: "여름용 시원한 코디 추천해줘")
- 성별, 예산, 스타일에 맞는 상품 추천
- AI 생성 룩북 이미지 제공
- 무신사 상품 링크 연동

## 기술 스택

- **Backend**: FastAPI, Python 3.10+
- **AI**: OpenAI GPT-4, DALL-E 3, Google Gemini (선택)
- **Frontend**: Vanilla HTML/CSS/JavaScript

## 빠른 시작

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. 환경변수 설정

```bash
cp .env.example .env
# .env 파일을 열어 API 키 입력
```

필수 환경변수:
- `OPENAI_API_KEY`: OpenAI API 키 ([발급 링크](https://platform.openai.com/api-keys))

선택 환경변수:
- `GEMINI_API_KEY`: Google Gemini API 키 ([발급 링크](https://aistudio.google.com/app/apikey))

### 3. 서버 실행

```bash
# 방법 1: 직접 실행
python fashion_api.py

# 방법 2: 스크립트 사용
./start_server.sh
```

### 4. 접속

- **웹 UI**: http://localhost:8000
- **API 문서 (Swagger)**: http://localhost:8000/docs
- **API 문서 (ReDoc)**: http://localhost:8000/redoc

## 프로젝트 구조

```
.
├── fashion_api.py          # 메인 API 서버
├── fashion_api_2.py        # API 서버 (GPT Image 1 버전)
├── index.html              # 웹 프론트엔드
├── test_api.py             # API 테스트 스크립트
├── start_server.sh         # 서버 시작 스크립트
├── stop_server.sh          # 서버 중지 스크립트
├── requirements.txt        # Python 의존성
├── .env.example            # 환경변수 템플릿
├── source/                 # 상품 데이터
│   ├── tops/               # 상의
│   ├── pants/              # 하의
│   ├── shoes/              # 신발
│   └── outers/             # 아우터
├── docs/                   # 개발 문서
│   ├── README_API.md       # API 사용 가이드
│   ├── START.md            # 빠른 시작 가이드
│   └── ...                 # 기타 개발 문서
└── fashion_director_notebook.ipynb  # 개발용 노트북
```

## API 엔드포인트

### 헬스 체크
```
GET /health
```

### 코디 추천
```
POST /coordinate
Content-Type: application/json

{
  "user_query": "여름용 시원한 코디 추천해줘",
  "gender": "남성",
  "chat_history": []
}
```

### 세션 초기화
```
POST /reset-session?gender=남성
```

자세한 API 사용법은 [docs/README_API.md](docs/README_API.md)를 참고하세요.

## 라이선스

MIT License
