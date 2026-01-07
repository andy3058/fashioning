# MUSINSA Style AI

<p align="center">
  <strong>AI 기반 패션 코디네이션 시스템</strong><br>
  실제 무신사 상품을 활용한 실시간 룩북 생성
</p>

---

## 개요

MUSINSA Style AI는 최신 AI 기술을 결합하여 실제 무신사 상품 재고를 기반으로 개인화된 코디 추천을 제공하는 지능형 패션 코디네이션 시스템입니다.

### 핵심 기능

- **자연어 이해**: 복잡한 스타일링 요청을 한국어/영어로 해석
- **멀티모달 이미지 생성**: 실제 상품 이미지를 참조하여 사실적인 룩북 생성
- **지능형 상품 검색**: 계절, 예산, 스타일 선호도를 고려한 맥락 인식 필터링
- **제로샷 패션 태깅**: CLIP 기반 속성 추출 (추가 학습 불필요)

---

## 기술 스택

| 컴포넌트 | 기술 | 목적 |
|---------|------|------|
| 스타일 플래닝 | GPT-4 Turbo | 자연어 이해 및 검색 전략 수립 |
| 이미지 생성 | Gemini 2.5 Flash / GPT-Image-1 | 멀티모달 룩북 생성 |
| 패션 태깅 | CLIP ViT-B/32 | 제로샷 속성 추출 |
| 세그멘테이션 | SAM (Segment Anything) | 정밀한 색상 추출 |
| UI 프레임워크 | Gradio | 인터랙티브 웹 인터페이스 |
| API 서버 | FastAPI | RESTful API 엔드포인트 |

---

## 프로젝트 구조

```
.
├── musinsa_style_ai/           # 메인 패키지
│   ├── core/                   # 코어 유틸리티
│   │   ├── config.py          # 중앙화된 설정 관리
│   │   └── logger.py          # 구조화된 로깅 시스템
│   ├── engine/                 # AI/ML 처리 엔진
│   │   ├── tagger.py          # CLIP 기반 패션 속성 태거
│   │   ├── planner.py         # GPT-4 기반 스타일 플래너
│   │   └── visualizer.py      # 멀티모달 룩북 생성기
│   ├── data/                   # 데이터 관리
│   │   └── repository.py      # 상품 검색 및 조회
│   ├── ui/                     # 사용자 인터페이스
│   │   ├── components.py      # 재사용 가능한 UI 컴포넌트
│   │   └── interface.py       # Gradio 애플리케이션
│   ├── tests/                  # 유닛 테스트
│   ├── main.py                # 애플리케이션 진입점
│   ├── README.md              # 영문 문서
│   └── README_KO.md           # 한글 문서
├── scripts/                    # 유틸리티 스크립트
│   ├── fashion_tagger_local.py    # 로컬 태깅 스크립트
│   ├── musinsa_crawler_local.py   # 로컬 크롤러
│   ├── start_server.sh        # 서버 시작
│   └── stop_server.sh         # 서버 중지
├── source/                     # 상품 데이터
│   ├── tops/                  # 상의 (8개 카테고리)
│   ├── pants/                 # 하의 (8개 카테고리)
│   ├── shoes/                 # 신발 (6개 카테고리)
│   └── outers/                # 아우터 (18개 카테고리)
├── archive/                    # 이전 버전 파일
├── requirements.txt           # Python 의존성
└── .env.example               # 환경변수 템플릿
```

---

## 빠른 시작

### 사전 요구사항

- Python 3.10+
- CUDA 호환 GPU (CLIP/SAM 권장)
- OpenAI API 키

### 설치

```bash
# 저장소 클론
git clone https://github.com/musinsa/style-ai.git
cd style-ai

# 가상환경 생성
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 의존성 설치
pip install -r requirements.txt

# 환경 설정
cp musinsa_style_ai/.env.example musinsa_style_ai/.env
# .env 파일에 API 키 입력
```

### 실행

```bash
# Gradio UI 모드
python -m musinsa_style_ai.main --mode gradio

# FastAPI 서버 모드
python -m musinsa_style_ai.main --mode api --port 8000

# CLI 모드
python -m musinsa_style_ai.main --mode cli
```

브라우저에서 `http://localhost:8000` 접속

---

## 사용 예시

```
# 기본 코디 요청
"여름 데일리 코디 추천해줘, 20만원 안쪽으로"

# 스타일 지정
"스트릿 감성 코디, 후드티랑 와이드 팬츠로"

# 상황 지정
"면접용 깔끔한 오피스룩"

# 브랜드 지정
"나이키 신발이랑 어울리는 코디"
```

---

## API 엔드포인트

### POST /api/coordinate

코디 추천 생성

```json
// 요청
{
  "user_query": "여름 데일리 코디 추천해줘",
  "gender": "남성",
  "chat_history": []
}

// 응답
{
  "success": true,
  "lookbook_url": "data:image/png;base64,...",
  "description": "시원한 여름 데일리 코디입니다...",
  "products": {
    "top": { "name": "...", "brand": "...", "price": 29000, "url": "..." },
    "pants": {...},
    "shoes": {...}
  }
}
```

### GET /api/health

헬스 체크

### GET /api/stats

상품 통계 조회

---

## 환경 변수

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `OPENAI_API_KEY` | OpenAI API 키 | 필수 |
| `GEMINI_API_KEY` | Google Gemini 키 | 선택 |
| `DATA_PATH` | 상품 데이터 디렉토리 | `./source` |
| `DEVICE` | ML 디바이스 (cuda/mps/cpu) | `auto` |

---

## 성능

| 지표 | 값 |
|------|-----|
| 평균 응답 시간 | < 15초 |
| 이미지 생성 품질 | 1024x1536 HD |
| 상품 매칭 정확도 | ~85% |
| 지원 카테고리 | 상의, 하의, 신발, 아우터 |

---

## 라이선스

이 프로젝트는 MUSINSA의 독점 소유입니다.

---

<p align="center">
  <strong>MUSINSA AI Team</strong>
</p>
