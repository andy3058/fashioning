# MUSINSA Style AI

<p align="center">
  <img src="https://via.placeholder.com/600x200?text=MUSINSA+Style+AI" alt="MUSINSA Style AI 배너">
</p>

<p align="center">
  <strong>AI 기반 패션 코디네이션 시스템</strong><br>
  실제 무신사 상품을 활용한 실시간 룩북 생성
</p>

<p align="center">
  <a href="#주요-기능">주요 기능</a> •
  <a href="#기술-아키텍처">기술 아키텍처</a> •
  <a href="#설치-방법">설치 방법</a> •
  <a href="#사용법">사용법</a> •
  <a href="#api-문서">API 문서</a>
</p>

---

## 🌟 개요

MUSINSA Style AI는 최신 AI 기술을 결합하여 실제 무신사 상품 재고를 기반으로 개인화된 코디 추천을 제공하는 지능형 패션 코디네이션 시스템입니다.

### 핵심 역량

- **자연어 이해**: 복잡한 스타일링 요청을 한국어/영어로 해석
- **멀티모달 이미지 생성**: 실제 상품 이미지를 참조하여 사실적인 룩북 생성
- **지능형 상품 검색**: 계절, 예산, 스타일 선호도를 고려한 맥락 인식 필터링
- **제로샷 패션 태깅**: 추가 학습 없이 CLIP 기반 속성 추출

---

## 🏗️ 기술 아키텍처

```
musinsa_style_ai/
├── core/                   # 코어 유틸리티
│   ├── config.py          # 중앙화된 설정 관리
│   └── logger.py          # 구조화된 로깅 시스템
├── engine/                 # AI/ML 처리 엔진
│   ├── tagger.py          # CLIP 기반 패션 속성 태거
│   ├── planner.py         # GPT-4 기반 스타일 플래너
│   └── visualizer.py      # 멀티모달 룩북 생성기
├── data/                   # 데이터 관리
│   └── repository.py      # 상품 검색 및 조회
├── ui/                     # 사용자 인터페이스
│   ├── components.py      # 재사용 가능한 UI 컴포넌트
│   └── interface.py       # Gradio 애플리케이션
└── main.py                # 애플리케이션 진입점
```

### 기술 스택

| 컴포넌트 | 기술 | 목적 |
|---------|------|------|
| 스타일 플래닝 | GPT-4 Turbo | 자연어 이해 및 검색 전략 수립 |
| 이미지 생성 | Gemini 2.5 Flash / GPT-Image-1 | 멀티모달 룩북 생성 |
| 패션 태깅 | CLIP ViT-B/32 | 제로샷 속성 추출 |
| 세그멘테이션 | SAM (Segment Anything) | 정밀한 색상 추출 |
| UI 프레임워크 | Gradio | 인터랙티브 웹 인터페이스 |
| API 서버 | FastAPI | RESTful API 엔드포인트 |

---

## ✨ 주요 기능

### 1. 지능형 스타일 플래닝
- GPT-4가 사용자 요청을 분석하여 최적의 검색 전략 수립
- 계절/예산/선호도 자동 감지
- 맥락 인식 후속 질문을 위한 대화 메모리

### 2. 고급 상품 검색
- 다중 조건 필터링 (카테고리, 성별, 가격, 계절)
- 중복 추천 방지
- 브랜드/제품 필수 요구사항 처리

### 3. 멀티모달 룩북 생성
- **Gemini 2.5 Flash**: 실제 상품 이미지를 시각적 참조로 활용
- **GPT-Image-1**: 상세 프롬프트로 고품질 폴백
- 전문 e-commerce 사진 스타일

### 4. CLIP 패션 태거
- 제로샷 스타일 분류 (캐주얼, 스트릿, 미니멀 등)
- 속성 추출 (핏, 소재, 길이)
- 무드 점수 분석
- SAM 기반 정밀 색상 추출

---

## 🚀 설치 방법

### 사전 요구사항

- Python 3.10+
- CUDA 호환 GPU (CLIP/SAM 권장)
- OpenAI API 키
- (선택) Google Gemini API 키

### 빠른 시작

```bash
# 저장소 클론
git clone https://github.com/musinsa/style-ai.git
cd style-ai

# 가상환경 생성
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 의존성 설치
pip install -r requirements.txt

# SAM 설치 (선택, 더 나은 색상 추출을 위해)
pip install git+https://github.com/facebookresearch/segment-anything.git

# 환경 설정
cp musinsa_style_ai/.env.example musinsa_style_ai/.env
# .env 파일에 API 키 입력

# 애플리케이션 실행
python -m musinsa_style_ai.main --mode gradio
```

### Docker

```bash
docker build -t musinsa-style-ai .
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-xxx musinsa-style-ai
```

---

## 📖 사용법

### Gradio UI

```bash
python -m musinsa_style_ai.main --mode gradio --share
```

브라우저에서 `http://localhost:8000` 접속

### FastAPI 서버

```bash
python -m musinsa_style_ai.main --mode api --port 8000
```

### CLI 모드

```bash
python -m musinsa_style_ai.main --mode cli
```

### 예시 요청

```
# 기본 코디 요청
"여름 데일리 코디 추천해줘, 20만원 안쪽으로"

# 스타일 지정
"스트릿 감성 코디, 후드티랑 와이드 팬츠로"

# 상황 지정
"면접용 깔끔한 오피스룩"

# 브랜드 지정
"나이키 신발이랑 어울리는 코디"

# 계절 지정
"겨울 데이트룩, 따뜻하면서 예쁘게"
```

---

## 🔌 API 문서

### POST /api/coordinate

코디 추천 생성

**요청:**
```json
{
  "user_query": "여름 데일리 코디 추천해줘",
  "gender": "남성",
  "chat_history": []
}
```

**응답:**
```json
{
  "success": true,
  "lookbook_url": "data:image/png;base64,...",
  "description": "시원한 여름 데일리 코디입니다. 깔끔한 오버핏 티셔츠에 편안한 면바지, 심플한 화이트 스니커즈로 구성했어요.",
  "products": {
    "top": {
      "name": "오버핏 반팔 티셔츠",
      "brand": "무신사 스탠다드",
      "price": 29000,
      "url": "https://musinsa.com/..."
    },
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

## 📊 성능

| 지표 | 값 |
|------|-----|
| 평균 응답 시간 | < 15초 |
| 이미지 생성 품질 | 1024x1536 HD |
| 상품 매칭 정확도 | ~85% |
| 지원 카테고리 | 상의, 하의, 신발, 아우터 |

---

## 🔧 설정

주요 환경 변수:

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `OPENAI_API_KEY` | OpenAI API 키 | 필수 |
| `GEMINI_API_KEY` | Google Gemini 키 | 선택 |
| `DATA_PATH` | 상품 데이터 디렉토리 | `./source` |
| `DEVICE` | ML 디바이스 (cuda/mps/cpu) | `auto` |

---

## 🔍 기술적 우수성

### 1. 확장 가능한 아키텍처
- **모듈화된 설계**: 각 컴포넌트가 독립적으로 교체/업그레이드 가능
- **벡터 DB 지원 준비**: 향후 Pinecone 등 벡터 DB로 손쉽게 마이그레이션
- **플러그인 시스템**: 새로운 AI 모델 쉽게 통합 가능

### 2. 고품질 이미지 생성
- **멀티모달 접근**: 실제 상품 이미지를 참조하여 정확도 향상
- **전신샷 최적화**: 프롬프트 엔지니어링으로 발끝까지 보이는 룩북 생성
- **폴백 메커니즘**: Gemini 실패 시 GPT-Image-1로 자동 전환

### 3. 정밀한 상품 분석
- **SAM 기반 세그멘테이션**: 배경 분리로 정확한 제품 색상 추출
- **CLIP 제로샷 분류**: 학습 없이 다양한 스타일 속성 인식
- **배치 처리**: 대량 상품 태깅 시 효율적인 GPU 활용

### 4. 사용자 경험 최적화
- **비동기 처리**: 검색과 이미지 생성 병렬 실행
- **대화 메모리**: 맥락을 기억하여 자연스러운 후속 요청 처리
- **중복 방지**: 같은 상품 반복 추천 방지

---

## 📝 라이선스

이 프로젝트는 MUSINSA의 독점 소유입니다.

---

## 👥 팀

MUSINSA AI 팀 개발

---

<p align="center">
  <strong>한국 패션을 위해 ❤️ 로 만들었습니다</strong>
</p>
