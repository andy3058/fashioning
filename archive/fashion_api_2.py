import os
import json
import glob
import re
import base64
from typing import Optional, List, Dict

import pandas as pd
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor
import requests
from io import BytesIO
from PIL import Image

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn

# =========================
# 설정
# =========================
# API 키는 환경변수 또는 .env 파일에서 로드
# OPENAI_API_KEY 환경변수가 설정되어 있어야 합니다
OPENAI_IMAGE_MODEL = "gpt-image-1"  # ✅ DALL·E 3 대신 GPT Image 1 :contentReference[oaicite:1]{index=1}

# 데이터 경로 설정 (환경변수 또는 기본값 사용)
DATA_PATH = os.environ.get("DATA_PATH", os.path.join(os.path.dirname(__file__), "source"))

openai_client = OpenAI()

# Gemini 클라이언트 초기화 (있으면 1순위로 사용)
try:
    from google import genai
    HAS_GEMINI_LIB = True
except Exception:
    genai = None
    HAS_GEMINI_LIB = False

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
if GEMINI_API_KEY and HAS_GEMINI_LIB:
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini_client = None

NANO_IMAGE_MODEL = "gemini-2.0-flash-exp"

# =========================
# 유틸
# =========================
def download_image_pil(url: str, timeout=10, max_side=512) -> Optional[Image.Image]:
    try:
        resp = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
        if not resp.ok:
            return None
        img = Image.open(BytesIO(resp.content)).convert("RGB")
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None

def pil_to_data_url(pil_img: Image.Image, fmt="PNG") -> str:
    buf = BytesIO()
    pil_img.save(buf, format=fmt)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    mime = "image/png" if fmt.upper() == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{b64}"

def bytes_to_data_url(img_bytes: bytes, mime="image/png") -> str:
    b64 = base64.b64encode(img_bytes).decode("utf-8")
    return f"data:{mime};base64,{b64}"

def b64_to_data_url(b64_string: str, mime="image/png") -> str:
    return f"data:{mime};base64,{b64_string}"

# =========================
# Agent
# =========================
class FashionDirectorAgent:
    COLOR_SYNONYMS = {
        "white": ["흰", "흰색", "하얀", "하양", "화이트", "white", "아이보리", "ivory"],
        "black": ["검", "검정", "까만", "블랙", "black"],
        "gray": ["그레이", "회색", "gray", "grey"],
        "blue": ["파랑", "파란", "블루", "네이비", "청색", "blue", "navy"],
        "red": ["빨강", "빨간", "레드", "red"],
        "green": ["초록", "그린", "green"],
        "beige": ["베이지", "beige"],
        "brown": ["브라운", "갈색", "brown"],
        "yellow": ["노랑", "노란", "옐로우", "yellow", "머스타드", "mustard"],
        "pink": ["핑크", "분홍", "pink"],
        "purple": ["보라", "퍼플", "purple"],
        "orange": ["오렌지", "주황", "orange"],
    }

    def __init__(self, data_folder: str):
        print("[시스템 초기화] 패션 디렉터 에이전트 구동")
        self.data_folder = data_folder
        json_files = glob.glob(f"{data_folder}/**/*.json", recursive=True)
        all_files = [os.path.relpath(f, data_folder) for f in json_files]

        # ✅ outer / outers 둘 다 지원
        self.files_by_category = {
            "top": [f for f in all_files if f.startswith("tops/")],
            "pants": [f for f in all_files if f.startswith("pants/")],
            "shoes": [f for f in all_files if f.startswith("shoes/")],
            "outer": [f for f in all_files if f.startswith("outer/") or f.startswith("outers/")],
        }

        print("발견된 JSON 파일:")
        print(f"  - 상의(tops): {len(self.files_by_category['top'])}개")
        print(f"  - 하의(pants): {len(self.files_by_category['pants'])}개")
        print(f"  - 신발(shoes): {len(self.files_by_category['shoes'])}개")
        print(f"  - 아우터(outer/outers): {len(self.files_by_category['outer'])}개")

    def detect_season_from_query(self, text: str) -> str:
        if not text:
            return "any"
        t = text.lower()
        if "여름" in t or "summer" in t:
            return "summer"
        if "겨울" in t or "winter" in t:
            return "winter"
        if "봄" in t or "spring" in t:
            return "spring"
        if "가을" in t or "fall" in t or "autumn" in t:
            return "fall"
        if "간절기" in t:
            return "spring_fall"
        return "any"

    def extract_budget_from_text(self, text: str):
        if not text:
            return None
        t = text.replace(",", "")
        m = re.search(r"(\d+)\s*만원", t)
        if m:
            return int(m.group(1)) * 10000
        m = re.search(r"(\d{3,})\s*원", t)
        if m:
            return int(m.group(1))
        return None

    def parse_price_value(self, value):
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str):
            digits = "".join(ch for ch in value if ch.isdigit())
            if digits:
                return int(digits)
        return None

    def filter_by_season(self, df: pd.DataFrame, season: str) -> pd.DataFrame:
        if season in ("any", None, ""):
            return df

        cols = [c for c in ["name", "tags", "category1", "category2", "category3"] if c in df.columns]
        if not cols:
            return df

        text_series = df[cols].astype(str).agg(" ".join, axis=1).str.lower()

        winter_keywords = [
            "퍼", "양털", "fleece", "플리스", "보아", "기모", "패딩", "다운", "코트",
            "부츠", "boots", "털", "폴라", "터틀넥", "니트", "울"
        ]
        summer_keywords = [
            "샌들", "sandals", "슬리퍼", "슬라이드",
            "반팔", "민소매", "슬리브리스", "숏팬츠", "반바지",
            "linen", "리넨", "시어서커"
        ]

        mask = pd.Series(True, index=df.index)

        if season in ("summer", "spring_fall"):
            bad = text_series.str.contains("|".join(map(re.escape, winter_keywords)), na=False)
            mask &= ~bad
        if season == "winter":
            bad = text_series.str.contains("|".join(map(re.escape, summer_keywords)), na=False)
            mask &= ~bad

        return df[mask]

    # 1) 계획 (너 기존 그대로 유지: system_prompt가 길어서 여기선 생략하지 않고 "짧게" 유지)
    def plan_and_search(self, user_query, gender_input, chat_history):
        print("\n[1단계] 검색 전략 수립 중...")

        tops_files = ", ".join(self.files_by_category["top"])
        pants_files = ", ".join(self.files_by_category["pants"])
        shoes_files = ", ".join(self.files_by_category["shoes"])
        outers_files = ", ".join(self.files_by_category["outer"])

        target_gender = "남성" if gender_input == "남성" else "여성"

        context_str = ""
        if chat_history:
            recent = chat_history[-4:]
            lines = []
            for h in recent:
                if isinstance(h, dict) and h.get("role") and h.get("content"):
                    if h["role"] == "user":
                        lines.append(f"- 사용자: {h['content']}")
                    elif h["role"] == "assistant":
                        lines.append(f"- AI: {h['content'][:200]}")
            if lines:
                context_str = "이전 대화 맥락:\n" + "\n".join(lines)

        system_prompt = f"""
너는 패션 디렉터야. 사용자({target_gender})의 요청에 맞는 실제 제품을 DB에서 찾아야 해.

{context_str}

[DB 파일 목록 - 카테고리별]
상의(tops): {tops_files}
하의(pants): {pants_files}
신발(shoes): {shoes_files}
아우터(outer/outers): {outers_files}

[중요 규칙]
- category=top → tops/ 파일
- category=pants → pants/ 파일
- category=shoes → shoes/ 파일
- category=outer → outer/ 또는 outers/ 파일
- 여름(summer)에는 outer를 추천하지 마.

[특정 제품/브랜드 요청 처리]
- 사용자가 특정 브랜드나 제품을 지정한 경우, 해당 카테고리의 "required_brand" 또는 "required_product" 필드에 명시해야 함
- 예: "나이키 신발로 코디해줘" → shoes 항목에 "required_brand": "나이키" 추가
- 예: "검은색 청바지로 코디해줘" → pants 항목에 "required_product": "검은색 청바지" 추가
- 필수 제품/브랜드를 찾지 못하면 해당 카테고리는 아예 추천하지 않음

JSON만 출력:
{{
 "look_description":"...",
 "dalle_vibe":"...(영어)",
 "season":"summer|winter|spring|fall|spring_fall|any",
 "budget":{{"type":"none|max|min|approx","amount_krw":0}},
 "search_plan":[
   {{"category":"top","target_file":"tops/xxx.json","keywords":["..."],"required_brand":"브랜드명(선택)","required_product":"제품명(선택)"}},
   {{"category":"pants","target_file":"pants/xxx.json","keywords":["..."],"required_brand":"브랜드명(선택)","required_product":"제품명(선택)"}},
   {{"category":"shoes","target_file":"shoes/xxx.json","keywords":["..."],"required_brand":"브랜드명(선택)","required_product":"제품명(선택)"}}
 ]
}}
"""
        try:
            resp = openai_client.chat.completions.create(
                model="gpt-4-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_query},
                ],
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:
            print(f"Planning Error: {e}")
            return None

    # 2) 검색
    def search_product(self, plan_item, gender_input, user_query, season, per_cat_budget, used_urls_for_cat):
        if not plan_item.get("target_file"):
            return None
        path = os.path.join(self.data_folder, plan_item["target_file"])
        if not os.path.exists(path):
            return None

        try:
            df = pd.read_json(path)
            target_g = "남" if gender_input == "남성" else "여"
            if "gender" in df.columns:
                df = df[df["gender"] == target_g]

            if df.empty:
                return None

            candidates = df.copy()

            # 🔥 필수 브랜드 체크
            required_brand = plan_item.get("required_brand")
            if required_brand and "brand" in df.columns:
                brand_mask = df["brand"].astype(str).str.contains(required_brand, case=False, na=False)
                if not brand_mask.any():
                    print(f"⚠️ 필수 브랜드 '{required_brand}'를 찾을 수 없어 {plan_item.get('category')} 카테고리 제외")
                    return None
                candidates = df[brand_mask]

            # 🔥 필수 제품 체크
            required_product = plan_item.get("required_product")
            if required_product:
                search_cols = [c for c in ["name", "color", "tags", "category1", "category2", "category3"] if c in candidates.columns]
                if search_cols:
                    product_mask = pd.Series(False, index=candidates.index)
                    for col in search_cols:
                        product_mask |= candidates[col].astype(str).str.contains(required_product, case=False, na=False)

                    if not product_mask.any():
                        print(f"⚠️ 필수 제품 '{required_product}'를 찾을 수 없어 {plan_item.get('category')} 카테고리 제외")
                        return None
                    candidates = candidates[product_mask]

            # 일반 키워드 검색
            keywords = plan_item.get("keywords") or []
            keywords = [k for k in keywords if k]

            if keywords:
                pattern = "|".join([re.escape(k) for k in keywords])
                search_cols = [c for c in ["name", "color", "tags", "category1", "category2", "category3"] if c in candidates.columns]
                if not search_cols:
                    search_cols = candidates.columns

                mask = pd.Series(False, index=candidates.index)
                for col in search_cols:
                    mask |= candidates[col].astype(str).str.contains(pattern, case=False, na=False)
                filtered = candidates[mask]
                if not filtered.empty:
                    candidates = filtered

            candidates = self.filter_by_season(candidates, season)

            if used_urls_for_cat and "url" in candidates.columns:
                not_used = ~candidates["url"].isin(used_urls_for_cat)
                if not_used.any():
                    candidates = candidates[not_used]

            if per_cat_budget is not None:
                price_cols = [c for c in ["price_original", "price", "price_num"] if c in candidates.columns]
                if price_cols:
                    price_series = None
                    for col in price_cols:
                        s = candidates[col].apply(self.parse_price_value)
                        price_series = s if price_series is None else price_series.fillna(s)
                    if price_series is not None:
                        cap = int(per_cat_budget * 1.3)
                        mask_budget = price_series.notna() & (price_series <= cap)
                        if mask_budget.any():
                            candidates = candidates[mask_budget]

            if "image_url" in candidates.columns:
                candidates = candidates[candidates["image_url"].notna() & (candidates["image_url"] != "")]
            if candidates.empty:
                return None

            result = candidates.sample(n=1).iloc[0].to_dict()

            # 🔥 필수 항목 찾았다는 로그 추가
            if required_brand or required_product:
                found_name = result.get("name", "")
                found_brand = result.get("brand", "")
                print(f"✅ 필수 항목 발견: {found_brand} {found_name}")

            return result
        except Exception as e:
            print(f"Search Error: {e}")
            return None

    # ✅ 3) 룩북 이미지 생성 (여기서 “gpt-image-1”로 변경)
    def generate_lookbook(self, selected_products, vibe_text, gender_input):
        print(f"[3단계] 룩북 이미지 생성 중... (제품 {len(selected_products)}개)")

        product_details = []
        image_inputs = []

        for cat, item in selected_products.items():
            if item and item.get("image_url"):
                url = item["image_url"]
                name = item.get("name", "")
                brand = item.get("brand", "")
                color = item.get("color", "")

                cat_kr = {"top": "상의", "outer": "아우터", "pants": "하의", "shoes": "신발"}.get(cat, cat)
                product_details.append({"category": cat_kr, "brand": brand, "name": name, "color": color, "image_url": url})

                pil = download_image_pil(url, timeout=10, max_side=512)
                if pil is not None:
                    image_inputs.append(pil)

        model_gender = "Korean male" if gender_input == "남성" else "Korean female"

        outfit_lines = []
        for i, d in enumerate(product_details, 1):
            line = f"{i}. {d['category']}: {d['brand']} {d['name']}"
            if d.get("color"):
                line += f" (color: {d['color']})"
            outfit_lines.append(line)

        # 프롬프트를 "전신 촬영"에 최적화
        prompt = f"""A professional full-body Korean fashion e-commerce lookbook photograph.

CRITICAL FRAMING REQUIREMENT:
- FULL BODY SHOT showing the ENTIRE person from HEAD to FEET
- The model's SHOES MUST BE VISIBLE and IN FOCUS
- Frame the shot wide enough to capture the complete outfit including footwear
- Leave space at the bottom of the frame to show the full shoes clearly
- The photograph MUST show: head, torso, arms, legs, and complete shoes

MODEL & POSE:
- Single {model_gender} fashion model in their 20s-30s
- Standing naturally in a relaxed three-quarter pose
- Full body visible from head to toe
- Against a seamless pure white studio background
- Soft professional lighting, editorial quality

EXACT OUTFIT TO RECREATE:
{chr(10).join(outfit_lines)}

STYLING REQUIREMENTS:
- Minimal and clean - NO accessories (no bags, hats, jewelry, watches, belts)
- NO additional clothing items beyond the list above
- NO visible brand logos or text on clothing
- Focus entirely on showcasing the complete outfit clearly

PHOTOGRAPHY STYLE:
{vibe_text}
Professional Korean fashion catalog style similar to Musinsa or 29CM campaigns.
High-quality editorial photography with sharp focus on all garments AND shoes.
Natural accurate colors, proper exposure, professional composition.

REMEMBER: This is a FULL-BODY photograph - the shoes at the bottom must be completely visible and in sharp focus.
"""

        # 1) Gemini 멀티모달(가능하면)
        if gemini_client is not None and len(image_inputs) > 0:
            try:
                print(f"Gemini 생성 시도... (ref images={len(image_inputs)})")
                contents = [prompt, "\nREFERENCE PRODUCT IMAGES:"]
                for i, img in enumerate(image_inputs):
                    contents.append(img)
                    if i < len(product_details):
                        contents.append(f"Reference {i+1}: {product_details[i]['category']} - {product_details[i]['name']}")
                resp = gemini_client.models.generate_content(model=NANO_IMAGE_MODEL, contents=contents)

                for cand in getattr(resp, "candidates", []) or []:
                    content = getattr(cand, "content", None)
                    if not content:
                        continue
                    for part in getattr(content, "parts", []):
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            return b64_to_data_url(base64.b64encode(inline.data).decode("utf-8"))
                print("Gemini 응답에 이미지가 없어 OpenAI로 폴백")
            except Exception as e:
                print(f"Gemini error: {e} → OpenAI로 폴백")

        # 2) OpenAI gpt-image-1 (Images API)
        # - gpt-image-1은 “지시 준수 + 맥락”이 DALL·E보다 나은 편 :contentReference[oaicite:2]{index=2}
        try:
            print("OpenAI gpt-image-1 생성 시작...")
            # quality: low/medium/high (비용 차이 큼)
            # size: 1024x1536 (세로로 긴 포트레이트) - 전신샷에 최적
            img = openai_client.images.generate(
                model=OPENAI_IMAGE_MODEL,
                prompt=prompt,
                size="1024x1536",  # 세로 긴 비율로 변경 (전신샷용, 지원되는 사이즈)
                quality="high",
                n=1,
            )

            # gpt-image-1은 보통 base64로 옴
            # SDK 응답에 b64_json이 들어오는 케이스가 많음 :contentReference[oaicite:4]{index=4}
            data0 = img.data[0]
            b64 = getattr(data0, "b64_json", None)
            if b64:
                return b64_to_data_url(b64, mime="image/png")

            # 혹시 url로 오는 경우도 대비
            url = getattr(data0, "url", None)
            if url:
                return url

            raise RuntimeError("No image payload returned from OpenAI images.generate")
        except Exception as e:
            print(f"OpenAI image generation error: {e}")
            return "https://via.placeholder.com/1024x1024?text=Image+Generation+Failed"

    def process(self, user_query, gender_input, history, used_dict, progress=None):
        plan_data = self.plan_and_search(user_query, gender_input, history)
        if not plan_data:
            return None, "요청을 이해하지 못했어요. 조금만 다르게 다시 말해줄래요?", {}, used_dict

        season = plan_data.get("season") or "any"
        if season in (None, "", "any"):
            season = self.detect_season_from_query(user_query)

        budget_info = plan_data.get("budget") or {}
        budget_max = None
        if isinstance(budget_info, dict) and budget_info.get("type") in ("max", "approx"):
            amt = budget_info.get("amount_krw")
            if isinstance(amt, (int, float)):
                budget_max = int(amt)
        if budget_max is None:
            budget_max = self.extract_budget_from_text(user_query)

        search_plan = plan_data.get("search_plan") or []
        per_cat_budget = None
        if budget_max and len(search_plan) > 0:
            per_cat_budget = budget_max / len(search_plan)

        print("[2단계] 카테고리별 상품 검색 중...")

        selected_items = {}
        with ThreadPoolExecutor() as executor:
            futures = {}
            for item in search_plan:
                cat = item.get("category", "")
                used_urls = used_dict.get(cat, [])
                futures[executor.submit(
                    self.search_product,
                    item,
                    gender_input,
                    user_query,
                    season,
                    per_cat_budget,
                    used_urls,
                )] = cat

            for fut, cat in futures.items():
                result = fut.result()
                selected_items[cat] = result
                if result and result.get("url"):
                    used_dict.setdefault(cat, []).append(result["url"])

        look_url = self.generate_lookbook(
            selected_items,
            plan_data.get("dalle_vibe", "clean fashion look"),
            gender_input,
        )

        desc = plan_data.get("look_description", "코디 설명을 불러오지 못했어요.")
        return look_url, desc, selected_items, used_dict


# =========================
# FastAPI 모델 정의
# =========================
class CoordinationRequest(BaseModel):
    user_query: str
    gender: str  # "남성" 또는 "여성"
    chat_history: Optional[List[Dict]] = []

class CoordinationResponse(BaseModel):
    success: bool
    lookbook_url: str
    description: str
    products: Dict
    error: Optional[str] = None

# =========================
# FastAPI 앱 초기화
# =========================
app = FastAPI(
    title="AI Fashion Director API",
    description="무신사 상품 기반 AI 코디 추천 시스템",
    version="4.1"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 프로덕션에서는 특정 도메인만 허용
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

used_products_db = {}

print(f"📍 DATA_PATH: {DATA_PATH}")
director = FashionDirectorAgent(DATA_PATH)

@app.get("/")
async def serve_frontend():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return {
        "message": "AI Fashion Director API",
        "version": "4.1",
        "endpoints": {
            "POST /api/coordinate": "코디 추천 요청",
            "GET /api/health": "헬스 체크",
            "GET /api/stats": "시스템 통계"
        }
    }

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "data_path": DATA_PATH,
        "products": {
            "tops": len(director.files_by_category.get("top", [])),
            "outers": len(director.files_by_category.get("outer", [])),
            "pants": len(director.files_by_category.get("pants", [])),
            "shoes": len(director.files_by_category.get("shoes", []))
        }
    }

@app.get("/api/stats")
async def get_stats():
    return {
        "categories": {k: len(v) for k, v in director.files_by_category.items()},
        "files_by_category": director.files_by_category
    }

@app.post("/api/coordinate", response_model=CoordinationResponse)
async def create_coordination(request: CoordinationRequest):
    if request.gender not in ["남성", "여성"]:
        raise HTTPException(status_code=400, detail="gender는 '남성' 또는 '여성'이어야 합니다.")

    session_id = request.gender
    if session_id not in used_products_db:
        used_products_db[session_id] = {"top": [], "outer": [], "pants": [], "shoes": []}

    try:
        look_url, desc, items, used_dict = director.process(
            user_query=request.user_query,
            gender_input=request.gender,
            history=request.chat_history,
            used_dict=used_products_db[session_id],
            progress=None
        )
        used_products_db[session_id] = used_dict

        if look_url is None:
            return CoordinationResponse(
                success=False,
                lookbook_url="",
                description=desc or "요청을 이해하지 못했습니다.",
                products={},
                error="코디 생성 실패"
            )

        return CoordinationResponse(
            success=True,
            lookbook_url=look_url,
            description=desc,
            products=items,
            error=None
        )
    except Exception as e:
        print(f"Error in create_coordination: {e}")
        raise HTTPException(status_code=500, detail=f"서버 오류: {str(e)}")

@app.post("/api/reset-session")
async def reset_session(gender: str):
    session_id = gender
    if session_id in used_products_db:
        used_products_db[session_id] = {"top": [], "outer": [], "pants": [], "shoes": []}
    return {"message": f"{gender} 세션이 초기화되었습니다."}

if __name__ == "__main__":
    print("=" * 60)
    print("AI Fashion Director API Server Starting...")
    print("=" * 60)
    print(f"상품 데이터:")
    print(f"   - 상의: {len(director.files_by_category.get('top', []))}개")
    print(f"   - 아우터: {len(director.files_by_category.get('outer', []))}개")
    print(f"   - 하의: {len(director.files_by_category.get('pants', []))}개")
    print(f"   - 신발: {len(director.files_by_category.get('shoes', []))}개")
    print("=" * 60)
    print("Server URL: http://localhost:8000")
    print("API Docs: http://localhost:8000/docs")
    print("=" * 60)

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
