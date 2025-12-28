# 이미지 생성 개선 가이드

## 개요

OpenAI DALL-E 3와 Google Gemini 2.0 Flash의 베스트 프랙티스를 적용하여 이미지 생성 품질을 대폭 개선했습니다.

---

## 주요 개선 사항

### 1. 프롬프트 스타일 변경 ✨

**이전 (명령형, 제약 중심):**
```
STRICT REQUIREMENT: Create a...
DO NOT add accessories
DO NOT substitute items
CRITICAL INSTRUCTIONS - FOLLOW EXACTLY
```

**개선 후 (서술형, 자연스러운 설명):**
```
A professional Korean fashion e-commerce lookbook photograph featuring...
The model is wearing [자연스러운 설명]...
The styling is minimal and clean with no accessories...
```

#### 왜 변경했나?
- **DALL-E 3는 자연어를 매우 잘 이해**합니다
- 명령형보다 서술형이 더 정확한 결과를 생성합니다
- 과도한 제약은 오히려 모델을 혼란스럽게 할 수 있습니다

---

### 2. 구체적인 시각적 디테일 추가 🎨

**추가된 요소:**
```python
- "three-quarter pose" (3/4 각도 포즈)
- "seamless studio background" (이음새 없는 배경)
- "soft, even professional lighting" (부드럽고 균일한 조명)
- "sharp detail and accurate colors" (선명한 디테일과 정확한 색상)
- "subtle depth of field" (은은한 피사계 심도)
```

이러한 구체적인 사진 촬영 용어는 더 전문적인 룩북 이미지를 생성합니다.

---

### 3. 브랜드 레퍼런스 추가 🏷️

```python
"similar to brands like Musinsa, 29CM, or W Concept"
```

유명 한국 패션 브랜드를 언급하여 원하는 스타일을 명확히 전달합니다.

---

### 4. API 최적화 ⚡

**개선된 DALL-E 3 호출:**
```python
res = openai_client.images.generate(
    model="dall-e-3",
    prompt=dalle_prompt,
    size="1024x1024",
    quality="hd",        # HD 품질 (더 정교한 디테일)
    style="natural",     # natural: 사실적, vivid: 초현실적
    response_format="url",
    n=1,
)

# DALL-E 3의 revised_prompt 로깅 (디버깅용)
if hasattr(res.data[0], 'revised_prompt'):
    print(f"DALL-E 3 revised prompt: {res.data[0].revised_prompt[:150]}...")
```

#### 추가된 기능:
- **프롬프트 길이 로깅**: 최적 길이 유지 확인
- **revised_prompt 출력**: DALL-E 3가 프롬프트를 어떻게 해석했는지 확인 가능
- **quality="hd"**: 표준 품질보다 더 정교한 디테일

---

## 프롬프트 구조 비교

### DALL-E 3 프롬프트

**이전 (380자):**
```
STRICT REQUIREMENT: Create a professional Korean fashion lookbook photograph...
- Single Korean male model, in their 20s-30s
- Exactly ONE person
- Full body shot
- Standing naturally
...
REMEMBER: Show ONLY the 3 items listed above.
```

**개선 후 (420자 - 더 서술적):**
```
A professional Korean fashion e-commerce lookbook photograph featuring a single Korean male model in their 20s-30s. The model is standing naturally in a three-quarter pose against a pure white seamless studio background with soft, even professional lighting that creates a clean, editorial look.

The model is wearing [색상] [브랜드] [상품명] as [카테고리], [상품2], [상품3]. The photograph captures the full body from head to toe, clearly showing all clothing items with sharp detail and accurate colors.

The styling is minimal and clean with no accessories such as bags, hats, jewelry, watches, or belts. No visible brand logos or text appear in the image. The composition focuses entirely on showcasing the outfit clearly, with professional studio lighting that highlights the texture, cut, and details of each garment.

Photography style: High-end Korean fashion editorial similar to brands like Musinsa, 29CM, or W Concept. The overall mood is [vibe]. Shot with professional camera equipment producing sharp focus, natural accurate colors, and editorial quality with subtle depth of field.
```

---

### Gemini 2.0 Flash 프롬프트

**개선 후 (멀티모달 이미지 참조 활용):**
```
Generate a professional Korean fashion e-commerce lookbook photograph. You have 3 reference product images that show the exact clothing items to be worn by the model.

TASK: Create a full-body photograph of a Korean male fashion model in their 20s-30s wearing the exact clothing items shown in the reference images. Study each reference image carefully to match the style, cut, design, and colors precisely.

OUTFIT DETAILS:
- 상의: [브랜드] [상품명] ([색상] color)
- 하의: [브랜드] [상품명]
- 신발: [브랜드] [상품명]

COMPOSITION:
The model stands naturally in a three-quarter pose against a pure white seamless studio background. Professional soft lighting creates an even, clean look typical of high-end Korean fashion brands like Musinsa or 29CM. The photograph shows the full body from head to toe with all clothing items clearly visible in sharp detail.

STYLING:
Keep it minimal and clean - no accessories like bags, hats, jewelry, or watches. No brand logos or text should be visible. The focus is entirely on showcasing the outfit with professional editorial quality.

MOOD & AESTHETIC:
[vibe]. The image should have a natural, editorial quality with accurate colors and professional Korean fashion photography style.
```

---

## 기대 효과

### 1. 더 정확한 상품 재현 ✅
- 자연스러운 서술형 프롬프트로 모델의 이해도 향상
- 상품 설명을 "wearing [색상] [브랜드] [상품명] as [카테고리]" 형식으로 통합

### 2. 더 전문적인 룩북 이미지 📸
- 3/4 포즈, 부드러운 조명 등 구체적인 사진 용어 사용
- 한국 패션 브랜드 스타일 레퍼런스 추가

### 3. 일관성 있는 품질 🎯
- HD 품질 사용
- natural 스타일로 과도하게 화려하지 않은 사실적인 이미지

### 4. 디버깅 용이성 🔍
- revised_prompt 로깅으로 DALL-E 3의 해석 확인 가능
- 프롬프트 길이 로깅으로 최적화 상태 확인

---

## 사용 예시

### 입력
```json
{
  "user_query": "가을 캐주얼 코디 추천해줘",
  "gender": "남성"
}
```

### 생성되는 프롬프트 예시
```
A professional Korean fashion e-commerce lookbook photograph featuring a single Korean male model in their 20s-30s. The model is standing naturally in a three-quarter pose against a pure white seamless studio background with soft, even professional lighting that creates a clean, editorial look.

The model is wearing beige 무신사 스탠다드 오버핏 후드 집업 as 아우터, wearing navy 커버낫 베이직 로고 반팔티 as 상의, wearing blue 디스이즈네버댓 스트레이트 데님 팬츠 as 하의, wearing white 나이키 에어포스 1 로우 as 신발. The photograph captures the full body from head to toe, clearly showing all clothing items with sharp detail and accurate colors.

The styling is minimal and clean with no accessories such as bags, hats, jewelry, watches, or belts. No visible brand logos or text appear in the image. The composition focuses entirely on showcasing the outfit clearly, with professional studio lighting that highlights the texture, cut, and details of each garment.

Photography style: High-end Korean fashion editorial similar to brands like Musinsa, 29CM, or W Concept. The overall mood is casual autumn street style with light jacket, minimal and clean. Shot with professional camera equipment producing sharp focus, natural accurate colors, and editorial quality with subtle depth of field.
```

---

## 추가 팁

### DALL-E 3 파라미터 선택 가이드

**quality:**
- `standard`: 빠르고 저렴하지만 디테일 부족
- `hd`: ✅ **권장** - 더 정교한 디테일, 약간 느리고 비쌈

**style:**
- `vivid`: 초현실적이고 화려한 색상 (패션에는 부적합)
- `natural`: ✅ **권장** - 사실적이고 자연스러운 스타일

**size:**
- `1024x1024`: ✅ **현재 사용** - 정사각형, 전신샷에 적합
- `1024x1792`: 세로로 긴 포트레이트 (얼굴 클로즈업에 적합)
- `1792x1024`: 가로로 긴 풍경 (단체샷에 적합)

---

## 문제 해결

### Q: 이미지에 악세서리가 자꾸 나와요
**A:** 프롬프트에서 "The styling is minimal and clean with **no accessories such as bags, hats, jewelry, watches, or belts**" 부분이 명시되어 있습니다. 더 강조하려면 이 문장을 앞쪽으로 이동하거나 반복할 수 있습니다.

### Q: 상품이 정확하지 않아요
**A:**
1. Gemini 2.0 Flash를 우선 사용하도록 설정되어 있습니다 (실제 상품 이미지 참조)
2. DALL-E 3의 revised_prompt를 확인하여 모델이 프롬프트를 어떻게 해석했는지 확인하세요
3. 상품 이름과 색상이 정확히 데이터에 있는지 확인하세요

### Q: 모델이 2명 이상 나와요
**A:** 프롬프트에 "a **single** Korean male model"로 명시되어 있습니다. DALL-E 3가 여전히 여러 모델을 생성한다면 OpenAI에 버그 리포트를 제출하세요.

### Q: 배경이 흰색이 아니에요
**A:** "against a **pure white seamless studio background**"로 명시되어 있습니다. 추가로 "with absolutely no background elements or patterns"를 추가할 수 있습니다.

---

## 성능 및 비용

### 이미지 생성 시간
- **Gemini 2.0 Flash**: 약 10-20초 (멀티모달)
- **DALL-E 3 HD**: 약 20-40초

### 비용 (OpenAI 기준)
- **DALL-E 3 standard (1024x1024)**: $0.040/이미지
- **DALL-E 3 HD (1024x1024)**: $0.080/이미지 ✅ 현재 사용

### 권장 사항
1. Gemini 2.0 Flash를 1순위로 사용 (무료 tier 내에서 빠르고 정확)
2. Gemini 실패 시 DALL-E 3 HD로 폴백
3. 예산이 부족하면 `quality="standard"` 사용 고려

---

## 버전 히스토리

### v2.0 (현재) - 2024
- ✅ DALL-E 3 프롬프트를 서술형으로 전면 개편
- ✅ Gemini 2.0 Flash 프롬프트 개선
- ✅ revised_prompt 로깅 추가
- ✅ 구체적인 시각적 디테일 추가
- ✅ 한국 패션 브랜드 레퍼런스 추가

### v1.0 - 이전
- 명령형 프롬프트 사용
- 기본 DALL-E 3 호출

---

## 참고 자료

- [OpenAI DALL-E 3 공식 문서](https://platform.openai.com/docs/guides/images)
- [OpenAI Prompt Engineering Guide](https://platform.openai.com/docs/guides/prompt-engineering)
- [Google Gemini 2.0 Flash 문서](https://ai.google.dev/gemini-api/docs)

---

## 요약

✅ **자연스러운 서술형 프롬프트 사용**
✅ **구체적인 사진 촬영 용어 추가**
✅ **한국 패션 브랜드 레퍼런스 포함**
✅ **HD 품질 + natural 스타일**
✅ **revised_prompt 디버깅 기능**

이제 더욱 정확하고 전문적인 룩북 이미지가 생성됩니다! 🎉
