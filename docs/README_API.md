# AI Fashion Director API 사용 가이드

무신사 상품 기반 AI 코디 추천 REST API입니다.

## 🚀 서버 실행

```bash
cd "/Users/bagbeomsu/Desktop/무제 폴더 2"
python fashion_api.py
```

서버가 실행되면:
- **API 서버**: http://localhost:8000
- **Swagger UI (자동 문서화)**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📡 API 엔드포인트

### 1. 헬스 체크
```http
GET /health
```

**응답 예시:**
```json
{
  "status": "healthy",
  "data_path": "/Users/bagbeomsu/Desktop/무제 폴더 2/source",
  "products": {
    "tops": 8,
    "pants": 8,
    "shoes": 6
  }
}
```

### 2. 시스템 통계
```http
GET /stats
```

**응답 예시:**
```json
{
  "total_products": 22,
  "categories": {
    "tops": 8,
    "pants": 8,
    "shoes": 6
  },
  "files_by_category": {
    "top": ["tops/musinsa_top_hoodie.json", ...],
    "pants": ["pants/musinsa_pants_denim_pants.json", ...],
    "shoes": ["shoes/musinsa_sneakers.json", ...]
  }
}
```

### 3. 코디 추천 (메인 API)
```http
POST /coordinate
Content-Type: application/json
```

**요청 Body:**
```json
{
  "user_query": "여름용 시원한 코디, 20만원 안쪽으로 추천해줘",
  "gender": "남성",
  "chat_history": []
}
```

**파라미터 설명:**
- `user_query` (string, 필수): 사용자 요청 메시지
- `gender` (string, 필수): "남성" 또는 "여성"
- `chat_history` (array, 선택): 이전 대화 기록

**응답 예시:**
```json
{
  "success": true,
  "lookbook_url": "https://oaidalleapiprodscus.blob.core.windows.net/...",
  "description": "시원한 여름날에 완벽한 캐주얼 룩입니다...",
  "products": {
    "top": {
      "brand": "브랜드명",
      "name": "상품명",
      "price": "50000",
      "url": "https://www.musinsa.com/...",
      "image_url": "https://..."
    },
    "pants": { ... },
    "shoes": { ... }
  },
  "error": null
}
```

### 4. 세션 초기화
```http
POST /reset-session?gender=남성
```

특정 성별의 추천 기록을 초기화합니다.

## 🔧 Python으로 API 호출 예시

```python
import requests

# 1. 헬스 체크
response = requests.get("http://localhost:8000/health")
print(response.json())

# 2. 코디 추천
payload = {
    "user_query": "겨울용 따뜻한 코디 추천해줘",
    "gender": "여성",
    "chat_history": []
}

response = requests.post("http://localhost:8000/coordinate", json=payload)
result = response.json()

if result["success"]:
    print(f"설명: {result['description']}")
    print(f"룩북 이미지: {result['lookbook_url']}")
    print(f"선택된 상품: {result['products']}")
else:
    print(f"오류: {result['error']}")
```

## 🌐 JavaScript (fetch)로 API 호출 예시

```javascript
// 코디 추천 요청
fetch('http://localhost:8000/coordinate', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    user_query: '봄 간절기 코디 추천해줘',
    gender: '남성',
    chat_history: []
  })
})
.then(response => response.json())
.then(data => {
  if (data.success) {
    console.log('설명:', data.description);
    console.log('룩북 이미지:', data.lookbook_url);
    console.log('상품:', data.products);
  } else {
    console.error('오류:', data.error);
  }
})
.catch(error => console.error('Error:', error));
```

## 📱 cURL로 API 호출 예시

```bash
# 헬스 체크
curl http://localhost:8000/health

# 코디 추천
curl -X POST "http://localhost:8000/coordinate" \
  -H "Content-Type: application/json" \
  -d '{
    "user_query": "여름용 시원한 코디 추천해줘",
    "gender": "남성",
    "chat_history": []
  }'
```

## 🛠️ 프론트엔드 통합 가이드

### React 예시

```jsx
import React, { useState } from 'react';

function FashionRecommender() {
  const [query, setQuery] = useState('');
  const [gender, setGender] = useState('남성');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const response = await fetch('http://localhost:8000/coordinate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_query: query,
          gender: gender,
          chat_history: []
        })
      });

      const data = await response.json();
      setResult(data);
    } catch (error) {
      console.error('Error:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <form onSubmit={handleSubmit}>
        <select value={gender} onChange={(e) => setGender(e.target.value)}>
          <option value="남성">남성</option>
          <option value="여성">여성</option>
        </select>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="예: 여름용 시원한 코디 추천해줘"
        />

        <button type="submit" disabled={loading}>
          {loading ? '생성 중...' : '코디 추천'}
        </button>
      </form>

      {result && result.success && (
        <div>
          <img src={result.lookbook_url} alt="Lookbook" />
          <p>{result.description}</p>
          {Object.entries(result.products).map(([cat, product]) => (
            <div key={cat}>
              <h3>{cat}</h3>
              <p>{product.brand} - {product.name}</p>
              <a href={product.url} target="_blank">무신사에서 보기</a>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default FashionRecommender;
```

## ⚙️ 환경 변수 설정 (선택사항)

프로덕션 환경에서는 API 키를 환경 변수로 관리하는 것을 권장합니다.

```bash
# .env 파일 생성
OPENAI_API_KEY=your_openai_key_here
GEMINI_API_KEY=your_gemini_key_here
DATA_PATH=/path/to/source/folder
```

그 다음 `fashion_api.py`에서:
```python
from dotenv import load_dotenv
load_dotenv()

os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")
```

## 🔒 보안 주의사항

1. **CORS 설정**: 프로덕션에서는 `allow_origins=["*"]`를 특정 도메인으로 제한하세요.
   ```python
   allow_origins=["https://yourdomain.com"]
   ```

2. **API 키 보호**: API 키를 코드에 하드코딩하지 말고 환경 변수를 사용하세요.

3. **Rate Limiting**: 프로덕션에서는 rate limiting을 추가하는 것을 권장합니다.

## 📊 성능 최적화

- **비동기 처리**: FastAPI는 async/await를 지원하므로 필요시 비동기로 전환 가능
- **캐싱**: 자주 사용되는 상품 데이터는 Redis 등으로 캐싱
- **세션 관리**: 현재는 메모리에 저장되지만, 프로덕션에서는 Redis나 데이터베이스 사용 권장

## 🐛 디버깅

서버 로그는 터미널에 실시간으로 출력됩니다:
```
⚙️ [시스템 초기화] 패션 디렉터 에이전트 구동
📂 발견된 JSON 파일:
  - 상의(tops): 8개
  - 하의(pants): 8개
  - 신발(shoes): 6개

💡 [1단계] 검색 전략 수립 중...
🔍 [2단계] 카테고리별 상품 검색 중...
🎨 [3단계] 룩북 이미지 생성 중...
✅ DALL-E 이미지 생성 성공!
```

## 📞 문의

문제가 발생하면 `/health` 엔드포인트로 시스템 상태를 먼저 확인하세요.
