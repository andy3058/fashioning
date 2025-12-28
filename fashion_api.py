import os
import json
import glob
import re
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
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

# =========================
# 설정
# =========================
# API 키는 환경변수 또는 .env 파일에서 로드
# OPENAI_API_KEY 환경변수가 설정되어 있어야 합니다

# 데이터 경로 설정 (환경변수 또는 기본값 사용)
DATA_PATH = os.environ.get("DATA_PATH", os.path.join(os.path.dirname(__file__), "source"))

openai_client = OpenAI()

# Gemini 클라이언트 초기화
try:
    from google import genai
    from google.genai import types
    HAS_GEMINI_LIB = True
except Exception:
    genai = None
    types = None
    HAS_GEMINI_LIB = False

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
if GEMINI_API_KEY and HAS_GEMINI_LIB:
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini_client = None

NANO_IMAGE_MODEL = "gemini-2.0-flash-exp"  # Gemini 2.0 Flash (나노바나나)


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

        self.files_by_category = {
            "top": [f for f in all_files if f.startswith("tops/")],
            "pants": [f for f in all_files if f.startswith("pants/")],
            "shoes": [f for f in all_files if f.startswith("shoes/")],
            "outer": [f for f in all_files if f.startswith("outers/")]
        }

        print(f"발견된 JSON 파일:")
        print(f"  - 상의(tops): {len(self.files_by_category['top'])}개")
        print(f"  - 하의(pants): {len(self.files_by_category['pants'])}개")
        print(f"  - 신발(shoes): {len(self.files_by_category['shoes'])}개")
        print(f"  - 아우터(outers): {len(self.files_by_category['outer'])}개")

    def extract_color_keywords(self, text: str):
        if not text:
            return []
        text_lower = text.lower()
        found = []
        for syn_group in self.COLOR_SYNONYMS.values():
            if any(s.lower() in text_lower for s in syn_group):
                found.extend(syn_group)
        seen = set()
        result = []
        for w in found:
            if w not in seen:
                seen.add(w)
                result.append(w)
        return result

    def detect_season_from_query(self, text: str) -> str:
        if not text:
            return "any"
        t = text.lower()
        if "여름" in t or "한여름" in t or "summer" in t:
            return "summer"
        if "겨울" in t or "한겨울" in t or "winter" in t:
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
            val = int(m.group(1)) * 10000
            return val
        m = re.search(r"(\d{3,})\s*원", t)
        if m:
            val = int(m.group(1))
            return val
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
            "부츠", "boots", "earflap", "털", "폴라", "터틀넥", "니트", "울"
        ]
        summer_keywords = [
            "샌들", "sandals", "슬리퍼", "슬라이드", "flipflop", "플립플랍",
            "쪼리", "조리", "반팔", "민소매", "슬리브리스", "숏팬츠", "반바지",
            "linen", "리넨", "시어서커", "쿨맥스", "coolmax"
        ]

        mask = pd.Series(True, index=df.index)

        if season in ("summer", "spring_fall"):
            bad = text_series.str.contains("|".join(map(re.escape, winter_keywords)), na=False)
            mask &= ~bad
        if season == "winter":
            bad = text_series.str.contains("|".join(map(re.escape, summer_keywords)), na=False)
            mask &= ~bad

        return df[mask]

    def plan_and_search(self, user_query, gender_input, chat_history):
        print("\n[1단계] 검색 전략 수립 중...")

        tops_files = ", ".join(self.files_by_category["top"])
        pants_files = ", ".join(self.files_by_category["pants"])
        shoes_files = ", ".join(self.files_by_category["shoes"])
        outers_files = ", ".join(self.files_by_category["outer"])

        target_gender = "남성" if gender_input == "남성" else "여성"

        context_str = ""
        if chat_history:
            recent = chat_history[-4:]  # 2개 → 4개로 확대
            lines = []
            for h in recent:
                if isinstance(h, dict) and h.get("role") and h.get("content"):
                    if h["role"] == "user":
                        lines.append(f"- 사용자: {h['content']}")
                    elif h["role"] == "assistant":
                        # AI 응답 내용도 포함 (요약)
                        content = h['content'][:200]  # 길면 200자까지만
                        lines.append(f"- AI: {content}")
            if lines:
                context_str = "이전 대화 맥락 (최근 대화를 참고해서 사용자 의도를 파악하세요):\n" + "\n".join(lines)

        system_prompt = f"""
        너는 패션 디렉터야. 사용자({target_gender})의 요청에 맞는 실제 제품을 우리 DB에서 찾아야 해.

        {context_str}

        [DB 파일 목록 - 카테고리별]
        상의(tops): {tops_files}
        하의(pants): {pants_files}
        신발(shoes): {shoes_files}
        아우터(outers): {outers_files}

        [중요 규칙]
        1. category가 "top"이면 반드시 tops/ 폴더의 파일만 사용
        2. category가 "pants"이면 반드시 pants/ 폴더의 파일만 사용
        3. category가 "shoes"이면 반드시 shoes/ 폴더의 파일만 사용
        4. category가 "outer"이면 반드시 outers/ 폴더의 파일만 사용
        5. target_file은 반드시 위 목록에서 정확히 복사해서 사용 (예: "tops/musinsa_top_hoodie.json")

        [지침]
        - **이전 대화 맥락 활용 중요**: 사용자가 "이걸 활용한 코디", "이 색으로", "비슷한 스타일" 등을 말하면 이전 대화에서 언급된 아이템, 색상, 스타일을 참고해.
        - 사용자가 색상만 언급하면 (예: "검정색 코디", "올블랙") 해당 색상을 keywords에 최우선으로 넣어.
        - 사용자가 특정 아이템을 언급하면 (예: "데님 활용해서") 해당 카테고리 keywords에 반드시 포함.
        - {target_gender}이 입는 카테고리만 사용해.
        - 사용자가 말한 계절(여름, 겨울, 봄, 가을 등)을 정확히 파악해서 season 필드에 넣어.
        - 사용자가 예산/가격을 말하면 budget.amount_krw에 숫자로 넣어 (예: "20만원 안쪽" → type: "max", amount_krw: 200000).
        - 색상/톤(예: 흰색, 올블랙, 베이지톤 등)을 search_plan의 keywords에 반드시 포함해.
        - keywords는 구체적이고 다양하게 넣어 (최소 3-5개). 예: ["반팔", "티셔츠", "화이트", "여름", "시원한"]

        [대화 맥락 활용 예시]
        - 사용자: "검정색 코디 추천해줘" → 모든 카테고리 keywords에 ["검정", "블랙", "black"] 포함
        - 사용자: "데님 팬츠 활용해서 코디해줘" → pants keywords에 ["데님", "청바지", "denim"] 우선 포함
        - 사용자: "이전 코디에서 상의만 바꿔줘" → 이전 대화에서 pants, shoes 스타일 유지, top만 변경

        [아우터 추천 중요 규칙]
        - 여름(summer)에는 아우터를 절대 추천하지 마. search_plan에 outer 카테고리를 포함하지 마.
        - 봄/가을(spring/fall/spring_fall): 가벼운 아우터만 추천 (후드집업, 나일론재킷, 트러커재킷, 블루종 등)
        - 겨울(winter): 따뜻한 아우터 추천 (패딩, 코트, 무스탕, 플리스 등)
        - 간절기나 날씨가 애매하면 아우터는 선택사항(optional)으로 처리

        - 결과는 JSON 형식으로만 줘.

        JSON 형식 예시:

        {{
            "look_description": "이 코디의 분위기를 묘사하는 한글 설명 (2-3문장, 구체적으로)",
            "dalle_vibe": "이미지 생성을 위한 전체적인 무드 묘사 영어 (예: casual autumn street style with light jacket, minimal and clean)",
            "season": "summer | winter | spring | fall | spring_fall | any",
            "budget": {{
                "type": "none | max | min | approx",
                "amount_krw": 0
            }},
            "search_plan": [
                {{ "category": "top",   "target_file": "tops/musinsa_top_hoodie.json", "keywords": ["후드", "캐주얼", "오버핏", "편안한"] }},
                {{ "category": "outer", "target_file": "outers/musinsa_outer_nylon_jacket_tagged_by_image.json", "keywords": ["나일론", "재킷", "가벼운", "봄"] }},
                {{ "category": "pants", "target_file": "pants/musinsa_pants_denim_pants.json", "keywords": ["데님", "청바지", "스트레이트", "블루"] }},
                {{ "category": "shoes", "target_file": "shoes/musinsa_sneakers.json", "keywords": ["스니커즈", "운동화", "화이트", "깔끔한"] }}
            ]
        }}

        참고: 여름엔 outer 카테고리를 search_plan에서 제외하고 top, pants, shoes만 사용

        파일 선택 상세 가이드 (사용자 요청에 따라 정확히 매칭):

        [상의 - tops/]
        - 반팔티: tops/musinsa_top_short_sleeve_tee.json
        - 긴팔티/롱슬리브: tops/musinsa_top_long_sleeve_tee.json
        - 후드티/후디: tops/musinsa_top_hoodie.json
        - 맨투맨/스웨트셔츠: tops/musinsa_top_sweatshirt.json
        - 니트/스웨터: tops/musinsa_top_knit.json
        - 셔츠: tops/musinsa_top_shirt.json
        - 재킷/아우터: tops/musinsa_top_jacket.json
        - 코트: tops/musinsa_top_coat.json

        [하의 - pants/]
        - 청바지/데님: pants/musinsa_pants_denim_pants.json
        - 슬랙스/정장바지: pants/musinsa_pants_slacks.json
        - 면바지/치노: pants/musinsa_pants_cotton_pants.json
        - 조거팬츠/트레이닝: pants/musinsa_pants_jogger.json
        - 반바지/쇼츠: pants/musinsa_pants_shorts.json
        - 와이드팬츠: pants/musinsa_pants_wide_pants.json
        - 카고팬츠: pants/musinsa_pants_cargo.json
        - 레깅스/스포츠: pants/musinsa_pants_leggings.json

        [신발 - shoes/]
        - 스니커즈/운동화: shoes/musinsa_sneakers.json
        - 로퍼: shoes/musinsa_loafers.json
        - 부츠: shoes/musinsa_boots_worker.json
        - 샌들/슬리퍼: shoes/musinsa_sandals.json
        - 구두/드레스슈즈: shoes/musinsa_dress_shoes.json
        - 슬립온: shoes/musinsa_slip_on.json

        [아우터 - outers/] ⚠️ 계절 필수 확인
        === 여름용 (여름엔 추천 금지!) ===
        - 베스트: outers/musinsa_outer_vest_tagged_by_image.json (초여름/초가을만)

        === 봄/가을용 (간절기 - 가벼운 아우터) ===
        - 후드집업: outers/musinsa_outer_hood_zipup_tagged_by_image.json
        - 나일론재킷: outers/musinsa_outer_nylon_jacket_tagged_by_image.json
        - 트러커재킷: outers/musinsa_outer_trucker_tagged_by_image.json
        - 블루종: outers/musinsa_outer_blouson_tagged_by_image.json
        - 스타디움재킷: outers/musinsa_outer_stadium_jacket_tagged_by_image.json
        - 가죽재킷: outers/musinsa_outer_leather_jacket_tagged_by_image.json
        - 아노락: outers/musinsa_outer_anorak_tagged_by_image.json
        - 헌팅재킷: outers/musinsa_outer_hunting_jacket_tagged_by_image.json

        === 가을/초겨울용 (중간 따뜻함) ===
        - 플리스: outers/musinsa_outer_fleece_tagged_by_image.json
        - 라이트패딩: outers/musinsa_outer_light_padding_tagged_by_image.json

        === 겨울용 (두꺼운 아우터 - 추울 때) ===
        - 롱패딩: outers/musinsa_outer_long_padding_tagged_by_image.json
        - 숏패딩(헤비): outers/musinsa_outer_short_padding_heavy_outer_tagged_by_image.json
        - 무스탕/퍼: outers/musinsa_outer_mustang_fur_tagged_by_image.json
        - 더블코트: outers/musinsa_outer_winter_double_coat_tagged_by_image.json
        - 싱글코트: outers/musinsa_outer_winter_single_coat_tagged_by_image.json

        === 포멀/비즈니스용 (계절 무관) ===
        - 수트/블레이저: outers/musinsa_outer_suit_blazer_tagged_by_image.json

        [파일 선택 전략]
        1. 계절별:
           - 여름: 반팔티 + 반바지 + 샌들/스니커즈 (아우터 절대 금지!)
           - 초가을/봄: 긴팔티/셔츠 + 가벼운 아우터(나일론/후드집업) + 데님 + 스니커즈
           - 가을/겨울: 니트/긴팔 + 중간 아우터(플리스/라이트패딩) + 긴바지 + 부츠/스니커즈
           - 한겨울: 니트/긴팔 + 두꺼운 아우터(패딩/코트) + 긴바지 + 부츠

        2. 스타일별 (계절 고려):
           - 캐주얼 봄/가을: 후드티 + 나일론재킷 + 데님 + 스니커즈
           - 캐주얼 겨울: 맨투맨 + 패딩 + 데님 + 부츠
           - 스트릿 봄/가을: 맨투맨 + 블루종 + 조거/와이드 + 스니커즈
           - 스트릿 겨울: 후드 + 숏패딩 + 조거 + 스니커즈
           - 미니멀 봄/가을: 긴팔티 + 트러커재킷 + 슬랙스 + 로퍼
           - 미니멀 겨울: 니트 + 싱글코트 + 슬랙스 + 로퍼
           - 정장/비즈니스: 셔츠 + 블레이저/코트 + 슬랙스 + 로퍼/구두

        3. TPO별 (계절 고려):
           - 데이트 봄/가을: 셔츠/니트 + 가죽재킷/블레이저 + 슬랙스/데님 + 로퍼
           - 데이트 겨울: 니트 + 코트 + 슬랙스 + 로퍼
           - 출근 봄/가을: 셔츠 + 블레이저 + 슬랙스 + 로퍼/구두
           - 출근 겨울: 셔츠 + 코트 + 슬랙스 + 구두
           - 운동/액티브 봄/가을: 긴팔티 + 후드집업 + 조거 + 스니커즈
           - 운동/액티브 겨울: 긴팔티 + 플리스 + 조거 + 스니커즈
           - 일상 봄/가을: 후드/맨투맨 + 나일론재킷 + 데님 + 스니커즈
           - 일상 겨울: 맨투맨 + 패딩 + 데님 + 스니커즈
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

    def calculate_relevance_score(self, row, keywords, user_query):
        """상품의 관련성 점수 계산 (0-100)"""
        score = 0

        # 1. 키워드 매칭 점수 (최대 40점)
        if keywords:
            search_cols = ["name", "color", "tags", "category1", "category2", "category3"]
            text = " ".join([str(row.get(col, "")) for col in search_cols if col in row.index]).lower()

            matched_keywords = sum(1 for k in keywords if k.lower() in text)
            score += min(40, matched_keywords * 15)

        # 2. 브랜드 인지도 점수 (최대 20점)
        popular_brands = ["무신사 스탠다드", "커버낫", "디스이즈네버댓", "마르디 메크르디",
                         "애드호크", "아디다스", "나이키", "뉴발란스", "꼼데가르송"]
        brand = str(row.get("brand", "")).lower()
        if any(pb.lower() in brand for pb in popular_brands):
            score += 20

        # 3. 가격 합리성 점수 (최대 20점)
        price = row.get("price_num") or row.get("price_original") or row.get("price")
        if price:
            try:
                price_val = self.parse_price_value(price)
                if price_val:
                    # 적정 가격대: 3만원~15만원
                    if 30000 <= price_val <= 150000:
                        score += 20
                    elif price_val < 30000:
                        score += 10  # 너무 저렴
                    elif price_val <= 200000:
                        score += 15  # 약간 비쌈
            except:
                pass

        # 4. 상품명 길이 점수 (최대 10점) - 상세한 설명이 있는 상품
        name = str(row.get("name", ""))
        if 20 <= len(name) <= 80:
            score += 10
        elif len(name) > 10:
            score += 5

        # 5. 이미지 존재 점수 (최대 10점)
        if row.get("image_url"):
            score += 10

        return score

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

            keywords = plan_item.get("keywords") or []
            keywords = [k for k in keywords if k]

            # 키워드 매칭 (필수는 아님, 점수에 반영)
            if keywords:
                safe_keywords = [re.escape(k) for k in keywords]
                pattern = "|".join(safe_keywords)
                search_cols = [c for c in ["name", "color", "tags", "category1", "category2", "category3"] if c in df.columns]
                if not search_cols:
                    search_cols = df.columns

                mask = pd.Series(False, index=df.index)
                for col in search_cols:
                    mask |= df[col].astype(str).str.contains(pattern, case=False, na=False)
                filtered = df[mask]

                # 키워드 매칭된 상품이 있으면 우선, 없으면 전체에서 선택
                if not filtered.empty:
                    candidates = filtered
                else:
                    print(f"  > 키워드 매칭 없음, 전체 상품에서 선택")

            # 계절 필터링
            candidates = self.filter_by_season(candidates, season)

            # 이미 사용된 상품 제외
            if used_urls_for_cat:
                if "url" in candidates.columns:
                    not_used = ~candidates["url"].isin(used_urls_for_cat)
                    if not_used.any():
                        candidates = candidates[not_used]

            # 예산 필터링 (여유 20% → 30%로 증가)
            if per_cat_budget is not None:
                price_col_candidates = []
                for col in ["price_original", "price", "price_num"]:
                    if col in candidates.columns:
                        price_col_candidates.append(col)

                if price_col_candidates:
                    price_series = None
                    for col in price_col_candidates:
                        series = candidates[col].apply(self.parse_price_value)
                        if price_series is None:
                            price_series = series
                        else:
                            price_series = price_series.fillna(series)

                    if price_series is not None:
                        budget_cap = int(per_cat_budget * 1.3)  # 30% 여유
                        budget_mask = price_series.notna() & (price_series <= budget_cap)
                        if budget_mask.any():
                            candidates = candidates[budget_mask]
                        else:
                            print(f"  > 예산 내 상품 없음, 전체에서 선택")

            # 이미지 필수
            if "image_url" in candidates.columns:
                valid = candidates[candidates["image_url"].notna() & (candidates["image_url"] != "")]
            else:
                valid = candidates

            if valid.empty:
                return None

            # ===== 개선: 관련성 점수 기반 선택 =====
            # 각 상품의 관련성 점수 계산
            valid['relevance_score'] = valid.apply(
                lambda row: self.calculate_relevance_score(row, keywords, user_query),
                axis=1
            )

            # 상위 30% 중에서 랜덤 선택 (다양성 + 품질)
            top_percent = max(1, int(len(valid) * 0.3))
            top_candidates = valid.nlargest(top_percent, 'relevance_score')

            chosen = top_candidates.sample(n=1).iloc[0].to_dict()

            # 점수 제거 (응답에 포함 안되도록)
            if 'relevance_score' in chosen:
                del chosen['relevance_score']

            print(f"  > 선택된 상품: {chosen.get('brand', '')} {chosen.get('name', '')[:30]}... (후보 {len(valid)}개 중)")

            return chosen
        except Exception as e:
            print(f"Search Error: {e}")
            return None

    def generate_lookbook(self, selected_products, vibe_text, gender_input):
        print(f"[3단계] 룩북 이미지 생성 중... (제품 {len(selected_products)}개)")

        product_descs = []
        image_inputs = []
        product_details = []

        for cat, item in selected_products.items():
            if item and item.get("image_url"):
                url = item["image_url"]
                name = item.get('name', '')
                brand = item.get('brand', '')
                color = item.get('color', '')

                cat_kr = {"top": "상의", "outer": "아우터", "pants": "하의", "shoes": "신발"}.get(cat, cat)
                product_descs.append(f"{cat_kr}: {brand} {name}")
                product_details.append({
                    "category": cat_kr,
                    "brand": brand,
                    "name": name,
                    "color": color
                })

                try:
                    resp = requests.get(url, timeout=10)
                    if resp.ok:
                        img = Image.open(BytesIO(resp.content)).convert("RGB")
                        img.thumbnail((512, 512), Image.Resampling.LANCZOS)
                        image_inputs.append(img)
                        print(f"  > {cat_kr} 이미지 다운로드 완료: {name[:30]}...")
                except Exception as e:
                    print(f"  > 이미지 다운로드 실패 ({url}): {e}")

        model_gender = "Korean male" if gender_input == "남성" else "Korean female"

        # 🔥 핵심 개선: GPT-4o Vision으로 상품 이미지 분석
        product_analyses = []
        if len(image_inputs) > 0:
            try:
                print("  > GPT-4o Vision으로 상품 이미지 분석 중...")
                import base64

                # 각 상품 이미지를 GPT-4o Vision으로 상세 분석
                for i, (img, detail) in enumerate(zip(image_inputs, product_details)):
                    buffered = BytesIO()
                    img.save(buffered, format="PNG")
                    img_b64 = base64.b64encode(buffered.getvalue()).decode('utf-8')

                    # GPT-4o Vision으로 이미지 분석
                    vision_response = openai_client.chat.completions.create(
                        model="gpt-4o",
                        messages=[
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": f"""Analyze this {detail['category']} clothing item in extreme detail for fashion photography recreation. Describe:

1. EXACT COLOR: Precise color name and tone (not just '{detail.get('color', 'unknown')}', but specific shade)
2. MATERIAL & TEXTURE: Fabric type, weave, finish (matte/glossy/textured)
3. FIT & SILHOUETTE: Exact cut, fit style (slim/regular/oversized), length
4. KEY DESIGN DETAILS: Collar type, pocket style, seams, stitching, unique features
5. VISUAL CHARACTERISTICS: How light reflects, drape, structure

Be extremely specific and descriptive as if instructing a photographer to recreate this exact item."""
                                    },
                                    {
                                        "type": "image_url",
                                        "image_url": {
                                            "url": f"data:image/png;base64,{img_b64}",
                                            "detail": "high"
                                        }
                                    }
                                ]
                            }
                        ],
                        max_tokens=300
                    )

                    analysis = vision_response.choices[0].message.content
                    product_analyses.append({
                        "category": detail['category'],
                        "brand": detail['brand'],
                        "name": detail['name'],
                        "analysis": analysis
                    })
                    print(f"    ✓ {detail['category']} 분석 완료: {analysis[:60]}...")

            except Exception as e:
                print(f"  ⚠ Vision 분석 실패: {e}, 기본 설명 사용")
                product_analyses = []

        # 상품 정보를 더 상세하게 포맷팅
        outfit_details = []
        for d in product_details:
            detail_parts = [d['category'], d['brand'], d['name']]
            if d.get('color'):
                detail_parts.append(f"in {d['color']} color")
            outfit_details.append(": ".join([detail_parts[0], " ".join(detail_parts[1:])]))

        # DALL-E 3 최적화 프롬프트 (OpenAI 공식 문서 베스트 프랙티스)
        # 🔥 GPT-4o Vision 분석 결과를 활용한 초정밀 프롬프트

        if product_analyses:
            # Vision 분석이 있으면 상세한 설명 사용
            # DALL-E 3 제한: 4000자 이내로 프롬프트 유지

            # 기본 프롬프트 템플릿 (Vision 분석 제외)
            base_template = f"""A professional Korean fashion e-commerce lookbook photograph. The image shows a single {model_gender} model in their 20s-30s, photographed in a modern studio with seamless pure white background and soft professional lighting.

EXACT OUTFIT DETAILS (recreate these items precisely):

{{outfit_details}}

COMPOSITION AND POSE:
The model stands in a natural three-quarter pose, body angled slightly to show the outfit's fit and drape. Full-body shot from head to toe with all garments clearly visible and in sharp focus. The pose should naturally showcase how each garment fits and falls on the body.

STYLING AND PRESENTATION:
Clean and minimal styling - no accessories, bags, hats, jewelry, watches, or belts. No brand logos or text visible on any clothing. Professional studio lighting creates soft shadows that highlight fabric texture, garment construction details, and the natural drape of each piece.

PHOTOGRAPHY STYLE:
High-end Korean fashion editorial in the style of Musinsa, 29CM, or W Concept campaigns. The mood is {vibe_text}. Professional catalog photography with accurate color reproduction, sharp focus on all garment details, and subtle depth of field for editorial quality."""

            # 기본 템플릿의 고정 부분 길이 계산 (outfit_details 제외)
            fixed_length = len(base_template) - len("{outfit_details}")

            # Vision 분석에 사용 가능한 최대 문자 수 (4000 - 고정부분 - 안전여유 200자)
            max_analysis_length = 4000 - fixed_length - 200

            # 각 상품당 할당 가능한 문자 수
            chars_per_product = max_analysis_length // len(product_analyses) if product_analyses else 0

            print(f"  • Vision 분석 truncation: 상품당 최대 {chars_per_product}자")

            # Vision 분석 결과를 truncate하여 조합
            detailed_outfit = []
            for analysis_data in product_analyses:
                analysis_text = analysis_data['analysis']

                # 각 상품 분석을 할당된 길이로 truncate
                if len(analysis_text) > chars_per_product:
                    # 문장 단위로 자르기 위해 마지막 마침표 찾기
                    truncated = analysis_text[:chars_per_product]
                    last_period = truncated.rfind('.')
                    if last_period > chars_per_product // 2:  # 절반 이상이면 마침표에서 자름
                        truncated = truncated[:last_period + 1]
                    else:
                        truncated = truncated + "..."
                    analysis_text = truncated

                detailed_outfit.append(
                    f"{analysis_data['category']}: {analysis_text}"
                )

            detailed_outfit_desc = "\n\n".join(detailed_outfit)

            # 최종 프롬프트 생성
            dalle_prompt = base_template.replace("{outfit_details}", detailed_outfit_desc)

        else:
            # Vision 분석 실패 시 기본 프롬프트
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

            outfit_list = ", ".join(outfit_descriptions)

            dalle_prompt = f"""A professional Korean fashion e-commerce lookbook photograph. The image shows a single {model_gender} model in their 20s-30s, photographed in a modern studio with seamless pure white background and soft professional lighting.

The model wears: {outfit_list}. The model stands in a natural three-quarter pose, body angled slightly to show the outfit's fit and drape. The photograph is a full-body shot from head to toe with all garments clearly visible and in sharp focus.

The styling is clean and minimal - no accessories, bags, hats, jewelry, watches, or belts. No brand logos or text are visible on any clothing. The composition emphasizes the outfit with professional studio lighting that creates soft shadows and highlights fabric texture and garment details.

Visual style: High-end Korean fashion editorial photography in the style of Musinsa, 29CM, or W Concept campaigns. The mood is {vibe_text}. Professional catalog photography with natural accurate colors, sharp focus on garments, and subtle depth of field to create an editorial quality image."""

        # Gemini 우선 시도 (나노바나나 - 멀티모달)
        if gemini_client is not None:
            try:
                print(f"Gemini 2.0 Flash 이미지 생성 시도... (상품 이미지 {len(image_inputs)}개 참조)")

                # Gemini 2.0용 자연스러운 프롬프트 (멀티모달 이미지 참조)
                gemini_prompt = f"""Generate a professional Korean fashion e-commerce lookbook photograph. You have {len(image_inputs)} reference product images that show the exact clothing items to be worn by the model.

TASK: Create a full-body photograph of a {model_gender} fashion model in their 20s-30s wearing the exact clothing items shown in the reference images. Study each reference image carefully to match the style, cut, design, and colors precisely.

OUTFIT DETAILS:
{chr(10).join([f"- {d['category']}: {d['brand']} {d['name']}" + (f" ({d['color']} color)" if d['color'] else "") for d in product_details])}

COMPOSITION:
The model stands naturally in a three-quarter pose against a pure white seamless studio background. Professional soft lighting creates an even, clean look typical of high-end Korean fashion brands like Musinsa or 29CM. The photograph shows the full body from head to toe with all clothing items clearly visible in sharp detail.

STYLING:
Keep it minimal and clean - no accessories like bags, hats, jewelry, or watches. No brand logos or text should be visible. The focus is entirely on showcasing the outfit with professional editorial quality.

MOOD & AESTHETIC:
{vibe_text}. The image should have a natural, editorial quality with accurate colors and professional Korean fashion photography style."""

                # 이미지와 함께 전송
                contents = []

                # 프롬프트 먼저
                contents.append(gemini_prompt)

                # 참고 이미지 추가
                if len(image_inputs) > 0:
                    contents.append("\n\nREFERENCE IMAGES:")
                    for i, img in enumerate(image_inputs):
                        contents.append(img)
                        if i < len(product_details):
                            contents.append(f"Image {i+1}: {product_details[i]['name']}")

                response = gemini_client.models.generate_content(
                    model=NANO_IMAGE_MODEL,
                    contents=contents,
                )

                import base64

                # 응답에서 이미지 추출
                for cand in getattr(response, "candidates", []) or []:
                    content = getattr(cand, "content", None)
                    if not content:
                        continue
                    for part in getattr(content, "parts", []):
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            img_bytes = inline.data
                            b64 = base64.b64encode(img_bytes).decode("utf-8")
                            print("Gemini 2.0 Flash 이미지 생성 성공")
                            return f"data:image/png;base64,{b64}"

                print("Gemini 응답에 이미지 없음, DALL-E로 폴백...")
            except Exception as e:
                print(f"Gemini 에러 ({e}), DALL-E로 폴백...")

        # DALL-E 3 (최고 품질) - OpenAI 공식 문서 베스트 프랙티스 적용
        try:
            print("\n🎨 OpenAI DALL-E 3 HD 이미지 생성 시작...")
            print(f"  • 프롬프트: {len(dalle_prompt)}자")

            # 프롬프트 길이 최종 검증
            if len(dalle_prompt) > 4000:
                print(f"  ⚠️  경고: 프롬프트가 {len(dalle_prompt)}자로 4000자 초과! 추가 truncate 수행...")
                # 강제로 4000자로 자름 (마지막 완전한 문장까지)
                dalle_prompt_truncated = dalle_prompt[:3950]
                last_period = dalle_prompt_truncated.rfind('.')
                if last_period > 3500:
                    dalle_prompt = dalle_prompt_truncated[:last_period + 1]
                else:
                    dalle_prompt = dalle_prompt_truncated + "..."
                print(f"  ✓ Truncate 완료: {len(dalle_prompt)}자")

            print(f"  • 상품 수: {len(product_details)}개")
            if product_analyses:
                print(f"  • GPT-4o Vision 분석 결과 활용 ✅")
            else:
                print(f"  • 기본 프롬프트 사용")

            res = openai_client.images.generate(
                model="dall-e-3",
                prompt=dalle_prompt,
                size="1024x1024",  # 1024x1024: 정사각형, 1024x1792: 세로, 1792x1024: 가로
                quality="hd",       # hd: 더 정교한 디테일 (권장), standard: 빠르고 저렴
                style="natural",    # natural: 사실적 (권장), vivid: 초현실적/화려
                response_format="url",  # url: 빠름, b64_json: base64 인코딩
                n=1,
            )

            # DALL-E 3가 프롬프트를 어떻게 개선했는지 확인 (디버깅용)
            # 문서: DALL-E 3는 자동으로 프롬프트를 개선(revise)함
            if hasattr(res.data[0], 'revised_prompt') and res.data[0].revised_prompt:
                revised = res.data[0].revised_prompt
                print(f"✅ DALL-E 3 revised prompt ({len(revised)}자):")
                print(f"   {revised[:200]}...")

            image_url = res.data[0].url
            print(f"✅ DALL-E 3 이미지 생성 성공")
            print(f"   URL: {image_url[:80]}...")

            return image_url

        except Exception as e:
            print(f"❌ DALL-E 에러: {e}")
            # 에러 상세 정보 출력
            import traceback
            traceback.print_exc()
            return "https://via.placeholder.com/1024x1024?text=Image+Generation+Failed"

    def check_color_harmony(self, selected_items):
        """선택된 아이템들의 색상 조화도 확인"""
        # 색상 조화 규칙
        NEUTRAL_COLORS = ["black", "white", "gray", "beige", "navy", "brown",
                         "검정", "흰색", "회색", "베이지", "네이비", "브라운"]

        colors = []
        for cat, item in selected_items.items():
            if item and item.get("color"):
                color = str(item.get("color", "")).lower()
                colors.append(color)

        # 중성색이 2개 이상이면 조화로움
        neutral_count = sum(1 for c in colors if any(nc in c for nc in NEUTRAL_COLORS))

        if neutral_count >= 2:
            return True, "neutral_base"

        # 같은 색상 계열이면 OK
        if len(set(colors)) == 1:
            return True, "monochrome"

        # 그 외는 일단 허용 (나중에 더 정교하게 개선 가능)
        return True, "mixed"

    def process(self, user_query, gender_input, history, used_dict, progress=None):
        plan_data = self.plan_and_search(user_query, gender_input, history)
        if not plan_data:
            return None, "요청을 이해하지 못했어요. 조금만 다르게 다시 말해줄래요?", {}, used_dict

        season = plan_data.get("season") or "any"
        if season in (None, "", "any"):
            season = self.detect_season_from_query(user_query)

        budget_info = plan_data.get("budget") or {}
        budget_max = None
        if isinstance(budget_info, dict):
            if budget_info.get("type") in ("max", "approx"):
                amt = budget_info.get("amount_krw")
                if isinstance(amt, (int, float)):
                    budget_max = int(amt)

        if budget_max is None:
            budget_max = self.extract_budget_from_text(user_query)

        search_plan = plan_data.get("search_plan") or []
        num_cats = len(search_plan) if search_plan else 0
        per_cat_budget = None
        if budget_max and num_cats > 0:
            per_cat_budget = budget_max / num_cats

        print("[2단계] 카테고리별 상품 검색 중...")

        # 최대 3번 시도 (색상 조화 체크)
        max_attempts = 3
        for attempt in range(max_attempts):
            selected_items = {}
            with ThreadPoolExecutor() as executor:
                futures = {}
                for item in search_plan:
                    cat = item.get("category", "")
                    used_urls = used_dict.get(cat, [])
                    futures[
                        executor.submit(
                            self.search_product,
                            item,
                            gender_input,
                            user_query,
                            season,
                            per_cat_budget,
                            used_urls,
                        )
                    ] = cat

                for f, cat in futures.items():
                    result = f.result()
                    selected_items[cat] = result
                    if result and result.get("url"):
                        used_list = used_dict.get(cat, [])
                        used_list.append(result["url"])
                        used_dict[cat] = used_list

            # 색상 조화 체크
            harmony, harmony_type = self.check_color_harmony(selected_items)
            if harmony or attempt == max_attempts - 1:
                if harmony:
                    print(f"  > 색상 조화 확인: {harmony_type}")
                break
            else:
                print(f"  > 색상 조화 재시도 {attempt + 1}/{max_attempts}")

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
    version="4.0"
)

# CORS 설정 (프론트엔드에서 접근 가능하도록)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 프로덕션에서는 특정 도메인만 허용하도록 수정
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 전역 상태 관리 (세션별로 관리하려면 Redis 등 사용 권장)
used_products_db = {}

# Director 인스턴스 생성
print(f"📍 DATA_PATH: {DATA_PATH}")
director = FashionDirectorAgent(DATA_PATH)

@app.get("/")
async def serve_frontend():
    """프론트엔드 HTML 파일 서빙"""
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    else:
        return {
            "message": "AI Fashion Director API",
            "version": "4.0",
            "note": "index.html 파일을 같은 디렉토리에 두면 프론트엔드가 자동으로 서빙됩니다.",
            "endpoints": {
                "POST /api/coordinate": "코디 추천 요청",
                "GET /api/health": "헬스 체크",
                "GET /api/stats": "시스템 통계"
            }
        }

@app.get("/api")
async def api_root():
    return {
        "message": "AI Fashion Director API",
        "version": "4.0",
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
        "total_products": sum([
            len(director.files_by_category.get("top", [])),
            len(director.files_by_category.get("outer", [])),
            len(director.files_by_category.get("pants", [])),
            len(director.files_by_category.get("shoes", []))
        ]),
        "categories": {
            "tops": len(director.files_by_category.get("top", [])),
            "outers": len(director.files_by_category.get("outer", [])),
            "pants": len(director.files_by_category.get("pants", [])),
            "shoes": len(director.files_by_category.get("shoes", []))
        },
        "files_by_category": director.files_by_category
    }

@app.post("/api/coordinate", response_model=CoordinationResponse)
async def create_coordination(request: CoordinationRequest):
    """
    코디 추천 API

    Parameters:
    - user_query: 사용자 요청 (예: "겨울용 따뜻한 코디, 30만원 안쪽으로")
    - gender: "남성" 또는 "여성"
    - chat_history: 이전 대화 기록 (선택사항)

    Returns:
    - lookbook_url: 생성된 룩북 이미지 URL
    - description: 코디 설명
    - products: 선택된 상품 정보 (top, outer (계절별 선택), pants, shoes)
    """

    # 성별 검증
    if request.gender not in ["남성", "여성"]:
        raise HTTPException(status_code=400, detail="gender는 '남성' 또는 '여성'이어야 합니다.")

    # 세션 ID 생성 (간단하게 gender 기준, 실제로는 UUID 등 사용)
    session_id = request.gender

    # 사용된 상품 관리
    if session_id not in used_products_db:
        used_products_db[session_id] = {"top": [], "outer": [], "pants": [], "shoes": []}

    try:
        # 코디 생성
        look_url, desc, items, used_dict = director.process(
            user_query=request.user_query,
            gender_input=request.gender,
            history=request.chat_history,
            used_dict=used_products_db[session_id],
            progress=None
        )

        # 사용된 상품 업데이트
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
    """세션 초기화 (이미 추천된 상품 기록 삭제)"""
    session_id = gender
    if session_id in used_products_db:
        used_products_db[session_id] = {"top": [], "outer": [], "pants": [], "shoes": []}
    return {"message": f"{gender} 세션이 초기화되었습니다."}

# 서버 실행 코드
if __name__ == "__main__":
    print("="*60)
    print("AI Fashion Director API Server Starting...")
    print("="*60)
    print(f"상품 데이터:")
    print(f"   - 상의: {len(director.files_by_category.get('top', []))}개")
    print(f"   - 아우터: {len(director.files_by_category.get('outer', []))}개")
    print(f"   - 하의: {len(director.files_by_category.get('pants', []))}개")
    print(f"   - 신발: {len(director.files_by_category.get('shoes', []))}개")
    print("="*60)
    print("Server URL: http://localhost:8000")
    print("API Docs: http://localhost:8000/docs")
    print("ReDoc: http://localhost:8000/redoc")
    print("="*60)

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
