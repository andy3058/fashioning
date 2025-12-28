# DALL-E 3 최적화 가이드 (OpenAI 공식 문서 기반)

## 📚 참고 문서
[OpenAI Images and Vision Guide](https://platform.openai.com/docs/guides/images-vision)

---

## ✅ 적용된 OpenAI 공식 베스트 프랙티스

### 1. **자연스럽고 서술적인 프롬프트 작성**

OpenAI 문서에 따르면, DALL-E 3는 명령형보다 **자연스러운 서술형 프롬프트**를 훨씬 잘 이해합니다.

**나쁜 예 (명령형):**
```
DO NOT add accessories
MUST create exactly
CRITICAL: Follow these rules
```

**좋은 예 (서술형):**
```
A professional Korean fashion e-commerce lookbook photograph. The image shows...
The model wears: [상품 리스트]...
The styling is clean and minimal - no accessories...
```

### 2. **구체적인 시각적 디테일 포함**

문서 권장: 원하는 결과를 명확하게 설명하는 구체적인 시각적 용어를 사용하세요.

**적용된 디테일:**
- "three-quarter pose, body angled slightly" (구체적인 포즈)
- "seamless pure white background" (배경 설명)
- "soft professional lighting that creates soft shadows" (조명 설명)
- "sharp focus on garments" (초점 설명)
- "subtle depth of field" (피사계 심도)

### 3. **DALL-E 3의 자동 프롬프트 개선 활용**

문서: DALL-E 3는 입력된 프롬프트를 자동으로 개선(revise)합니다.

**코드에서의 활용:**
```python
if hasattr(res.data[0], 'revised_prompt') and res.data[0].revised_prompt:
    revised = res.data[0].revised_prompt
    print(f"✅ DALL-E 3 revised prompt ({len(revised)}자):")
    print(f"   {revised[:200]}...")
```

이를 통해 DALL-E 3가 프롬프트를 어떻게 해석했는지 확인하고, 향후 프롬프트 개선에 활용할 수 있습니다.

---

## 🎨 프롬프트 구조 개선

### 개선 전
```python
dalle_prompt = f"""STRICT REQUIREMENT: Create a professional Korean fashion lookbook photograph showing EXACTLY the clothing items listed below. DO NOT substitute or change any items.

MODEL & COMPOSITION:
- Single {model_gender} fashion model, {model_age}
- Exactly ONE person (no duplicates, reflections, or other people)
...
REMEMBER: Show ONLY the {len(product_details)} items listed above."""
```

**문제점:**
- 명령형 언어 과다 사용
- 제약사항에 너무 집중
- 부정적 지시어 많음 (DO NOT, NO, etc.)

### 개선 후
```python
dalle_prompt = f"""A professional Korean fashion e-commerce lookbook photograph. The image shows a single {model_gender} model in their 20s-30s, photographed in a modern studio with seamless pure white background and soft professional lighting.

The model wears: {outfit_list}. The model stands in a natural three-quarter pose, body angled slightly to show the outfit's fit and drape. The photograph is a full-body shot from head to toe with all garments clearly visible and in sharp focus.

The styling is clean and minimal - no accessories, bags, hats, jewelry, watches, or belts. No brand logos or text are visible on any clothing. The composition emphasizes the outfit with professional studio lighting that creates soft shadows and highlights fabric texture and garment details.

Visual style: High-end Korean fashion editorial photography in the style of Musinsa, 29CM, or W Concept campaigns. The mood is {vibe_text}. Professional catalog photography with natural accurate colors, sharp focus on garments, and subtle depth of field to create an editorial quality image."""
```

**개선점:**
- ✅ 자연스러운 서술형 문장
- ✅ 구체적인 시각적 디테일
- ✅ 긍정적 표현 중심
- ✅ 브랜드 스타일 레퍼런스 포함

---

## 🔧 API 파라미터 최적화

### Size (크기)

OpenAI 문서에서 지원하는 크기:

```python
size="1024x1024"  # ✅ 현재 사용 - 정사각형, 전신샷에 최적
size="1024x1792"  # 세로로 긴 포트레이트
size="1792x1024"  # 가로로 긴 풍경
```

**선택 이유:** 전신 룩북 사진은 정사각형 비율이 가장 적합

### Quality (품질)

```python
quality="hd"       # ✅ 현재 사용 - 더 정교한 디테일
quality="standard" # 빠르고 저렴하지만 디테일 부족
```

**문서 설명:**
- `hd`: 더 정교한 디테일, 텍스처, 조명 표현
- `standard`: 기본 품질, 비용 절약 가능

**선택 이유:** 패션 이커머스에서는 디테일이 중요하므로 HD 사용

### Style (스타일)

```python
style="natural"  # ✅ 현재 사용 - 사실적
style="vivid"    # 초현실적, 화려한 색상
```

**문서 설명:**
- `natural`: 사실적이고 자연스러운 스타일
- `vivid`: 과장되고 화려한 색상, 초현실적

**선택 이유:** 패션 제품은 정확한 색상 재현이 중요하므로 natural 사용

### Response Format (응답 형식)

```python
response_format="url"       # ✅ 현재 사용 - 빠름
response_format="b64_json"  # Base64 인코딩
```

**문서 설명:**
- `url`: OpenAI 서버에 이미지 저장, URL 반환 (빠름)
- `b64_json`: Base64로 인코딩된 이미지 데이터 반환

**선택 이유:** URL이 더 빠르고 간편

---

## 📊 상품 설명 포맷팅

### 개선된 상품 설명 생성

```python
# 색상 + 브랜드 + 상품명을 자연스럽게 결합
outfit_descriptions = []
for d in product_details:
    item_parts = []
    if d.get('color'):
        item_parts.append(d['color'])
    if d.get('brand'):
        item_parts.append(d['brand'])
    if d.get('name'):
        item_parts.append(d['name'])

    item_desc = " ".join(item_parts)
    outfit_descriptions.append(f"{item_desc} ({d['category']})")

# 쉼표로 구분된 자연스러운 리스트
outfit_list = ", ".join(outfit_descriptions)
```

**결과 예시:**
```
navy 무신사 스탠다드 오버핏 후드티 (상의), black 커버낫 와이드 데님 팬츠 (하의), white 나이키 에어포스 1 (신발)
```

**장점:**
- 자연스러운 문장 구조
- 색상 → 브랜드 → 상품명 순서 (사람이 말하는 방식)
- 카테고리 명시로 모델이 정확히 이해

---

## 🐛 디버깅 기능 강화

### 1. 프롬프트 길이 로깅
```python
print(f"프롬프트: {len(dalle_prompt)}자")
```

**이유:** OpenAI는 최적 프롬프트 길이를 권장하지 않지만, 일반적으로 300-600자가 효과적

### 2. Revised Prompt 로깅
```python
if hasattr(res.data[0], 'revised_prompt') and res.data[0].revised_prompt:
    revised = res.data[0].revised_prompt
    print(f"✅ DALL-E 3 revised prompt ({len(revised)}자):")
    print(f"   {revised[:200]}...")
```

**이유:** DALL-E 3가 프롬프트를 어떻게 해석/개선했는지 확인하여 향후 프롬프트 최적화에 활용

### 3. 에러 상세 정보
```python
except Exception as e:
    print(f"❌ DALL-E 에러: {e}")
    import traceback
    traceback.print_exc()
```

**이유:** API 에러 시 상세한 스택 트레이스로 문제 진단

---

## 💡 OpenAI 문서에서 발견한 추가 정보

### GPT Image 1 모델

문서에 따르면 새로운 `gpt-image-1` 모델이 있습니다:
- **특징**: 네이티브 멀티모달 LLM (이미지 이해 + 생성)
- **장점**: 세계 지식을 활용한 더 정확한 이미지 생성
- **사용법**: Responses API 통해 사용

```python
# GPT Image 1 사용 예시 (Responses API)
response = client.responses.create(
    model="gpt-4.1-mini",
    input="Generate an image of...",
    tools=[{"type": "image_generation"}],
)
```

**현재 적용 여부:** ❌ 보류
**이유:**
- Responses API는 다른 구조 필요
- 현재 DALL-E 3가 충분히 좋은 품질
- 향후 버전에서 고려 가능

### 이미지를 입력으로 사용

문서에 따르면 GPT-4o 등의 비전 모델로 이미지를 분석한 후 이미지 생성에 활용 가능:

```python
# Vision + Image Generation 조합
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Analyze this product"},
                {"type": "image_url", "image_url": "..."}
            ]
        }
    ]
)
```

**현재 적용 여부:** ✅ 부분적 (Gemini 2.0 Flash로 구현)
**이유:** Gemini가 이미 멀티모달 이미지 참조 기능 제공

---

## 📈 기대 효과

### 1. 더 정확한 룩북 이미지 ✅
- 자연스러운 프롬프트로 모델 이해도 향상
- 구체적인 시각적 디테일로 의도한 결과에 근접

### 2. 디버깅 용이성 🔍
- Revised prompt로 DALL-E 3의 해석 확인
- 상세한 로깅으로 문제 진단 빠름

### 3. 일관된 품질 🎯
- HD quality + natural style로 전문적인 이미지
- 브랜드 레퍼런스로 한국 패션 스타일 일관성

---

## 🧪 테스트 결과 예상

서버를 실행하면 다음과 같은 로그를 확인할 수 있습니다:

```
[3단계] 룩북 이미지 생성 중... (제품 3개)
Gemini 2.0 Flash 이미지 생성 시도... (상품 이미지 3개 참조)
Gemini 응답에 이미지 없음, DALL-E로 폴백...

OpenAI DALL-E 3 HD 이미지 생성 시작...
프롬프트: 485자
상품 수: 3개

✅ DALL-E 3 revised prompt (612자):
   A professional photograph of a Korean male model in his twenties standing in a modern photography studio. The background is seamless and pure white with soft, professional lighting...

✅ DALL-E 3 이미지 생성 성공
   URL: https://oaidalleapiprodscus.blob.core.windows.net/private/org-...
```

---

## 💰 비용 고려사항

### DALL-E 3 가격 (OpenAI 공식)
- **Standard 1024x1024**: $0.040/이미지
- **HD 1024x1024**: $0.080/이미지 ✅ 현재 사용

### 최적화 방안
1. **Gemini 우선 사용**: 무료 tier에서 빠르고 정확
2. **필요시에만 HD**: 중요한 이미지만 HD 사용
3. **캐싱 고려**: 동일 상품 조합은 캐싱 (향후 개선)

---

## 📝 체크리스트

### ✅ 적용 완료
- [x] 자연스러운 서술형 프롬프트
- [x] 구체적인 시각적 디테일
- [x] HD quality + natural style
- [x] Revised prompt 로깅
- [x] 상세한 에러 처리
- [x] 상품 설명 자연스럽게 포맷팅
- [x] 브랜드 레퍼런스 포함

### ⏭️ 향후 고려사항
- [ ] GPT Image 1 모델 테스트
- [ ] 이미지 캐싱 시스템
- [ ] A/B 테스트 (standard vs HD)
- [ ] 사용자 피드백 수집

---

## 🔗 참고 링크

- [OpenAI Images and Vision Guide](https://platform.openai.com/docs/guides/images-vision)
- [OpenAI API Pricing](https://openai.com/api/pricing/)
- [DALL-E 3 Research Paper](https://openai.com/dall-e-3-research)

---

## 요약

✅ **OpenAI 공식 문서 기반으로 완전히 재작성**
✅ **자연스러운 서술형 프롬프트 (명령형 제거)**
✅ **구체적인 시각적 디테일 추가**
✅ **Revised prompt 디버깅 기능**
✅ **HD quality + natural style 최적화**

이제 DALL-E 3의 강점을 최대한 활용하여 **더 정확하고 전문적인 룩북 이미지**를 생성합니다! 🎉
