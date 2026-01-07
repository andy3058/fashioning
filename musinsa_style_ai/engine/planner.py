# musinsa_style_ai/engine/planner.py
"""
Style Planner Engine
GPT-4 기반 지능형 스타일 기획 및 검색 전략 수립
"""

import re
import json
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

from ..core.logger import get_logger, PerformanceLogger
from ..core.config import settings
from ..data.repository import ProductRepository, Product, SearchResult, UsageTracker

logger = get_logger(__name__)


class Season(Enum):
    """계절 열거형"""
    SUMMER = "summer"
    WINTER = "winter"
    SPRING = "spring"
    FALL = "fall"
    SPRING_FALL = "spring_fall"  # 간절기
    ANY = "any"


class BudgetType(Enum):
    """예산 유형"""
    NONE = "none"
    MAX = "max"
    MIN = "min"
    APPROX = "approx"


@dataclass
class SearchPlanItem:
    """검색 계획 항목"""
    category: str
    target_file: Optional[str] = None
    keywords: List[str] = field(default_factory=list)
    required_brand: Optional[str] = None
    required_product: Optional[str] = None


@dataclass
class PlanResult:
    """기획 결과 데이터 클래스"""
    # 스타일 설명
    look_description: str = ""
    dalle_vibe: str = ""

    # 필터링 조건
    season: Season = Season.ANY
    budget_type: BudgetType = BudgetType.NONE
    budget_amount: int = 0

    # 검색 계획
    search_plan: List[SearchPlanItem] = field(default_factory=list)

    # 원본 데이터
    raw_response: Dict[str, Any] = field(default_factory=dict)

    # 메타데이터
    model_used: str = ""
    processing_time: float = 0.0

    def get_per_category_budget(self) -> Optional[int]:
        """카테고리당 예산 계산"""
        if self.budget_type in (BudgetType.MAX, BudgetType.APPROX) and self.budget_amount > 0:
            num_cats = len(self.search_plan)
            if num_cats > 0:
                return self.budget_amount // num_cats
        return None


@dataclass
class CoordinationResult:
    """코디네이션 결과"""
    lookbook_url: str = ""
    description: str = ""
    products: Dict[str, Product] = field(default_factory=dict)
    plan: Optional[PlanResult] = None

    # 에러 정보
    success: bool = True
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lookbook_url": self.lookbook_url,
            "description": self.description,
            "products": {k: v.to_dict() for k, v in self.products.items()},
            "success": self.success,
            "error_message": self.error_message,
        }


class StylePlanner:
    """GPT-4 기반 스타일 기획 엔진"""

    # 색상 동의어 매핑
    COLOR_SYNONYMS = {
        "white": ["흰", "흰색", "하얀", "하양", "화이트", "아이보리", "ivory"],
        "black": ["검", "검정", "까만", "블랙"],
        "gray": ["그레이", "회색", "grey"],
        "blue": ["파랑", "파란", "블루", "네이비", "청색", "navy"],
        "red": ["빨강", "빨간", "레드"],
        "green": ["초록", "그린"],
        "beige": ["베이지"],
        "brown": ["브라운", "갈색"],
        "yellow": ["노랑", "노란", "옐로우", "머스타드"],
        "pink": ["핑크", "분홍"],
        "purple": ["보라", "퍼플"],
        "orange": ["오렌지", "주황"],
    }

    def __init__(
        self,
        repository: ProductRepository,
        openai_client: OpenAI = None,
        model: str = None,
    ):
        self.repository = repository
        self.client = openai_client or OpenAI()
        self.model = model or settings.api.openai_chat_model

        # 대화 기록
        self._conversation_memory: List[Dict[str, str]] = []
        self._max_memory = 10

        logger.info(f"StylePlanner initialized with model: {self.model}")

    def plan(
        self,
        user_query: str,
        gender: str,
        conversation_history: List[Dict] = None,
    ) -> PlanResult:
        """
        사용자 요청 분석 및 검색 전략 수립

        Args:
            user_query: 사용자 요청 텍스트
            gender: 성별 ("남성" 또는 "여성")
            conversation_history: 이전 대화 기록

        Returns:
            PlanResult: 기획 결과
        """
        perf = PerformanceLogger("planning")
        perf.start("gpt_planning")

        # 카테고리별 파일 목록
        category_files = self.repository.get_categories()

        # 시스템 프롬프트 구성
        system_prompt = self._build_system_prompt(gender, category_files, conversation_history)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_query},
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
            )

            raw_result = json.loads(response.choices[0].message.content)
            result = self._parse_plan_result(raw_result)
            result.model_used = self.model
            result.processing_time = perf.end("gpt_planning")

            # Fallback: GPT가 계절을 판단하지 못한 경우
            if result.season == Season.ANY:
                detected = self._detect_season_from_query(user_query)
                if detected != Season.ANY:
                    result.season = detected

            # Fallback: GPT가 예산을 파싱하지 못한 경우
            if result.budget_type == BudgetType.NONE or result.budget_amount == 0:
                extracted = self._extract_budget_from_text(user_query)
                if extracted:
                    result.budget_type = BudgetType.MAX
                    result.budget_amount = extracted

            logger.info(f"Plan created: {len(result.search_plan)} categories, season={result.season.value}")
            return result

        except Exception as e:
            logger.error(f"Planning failed: {e}")
            perf.end("gpt_planning")
            return PlanResult()

    def _build_system_prompt(
        self,
        gender: str,
        category_files: Dict[str, List[str]],
        history: List[Dict] = None,
    ) -> str:
        """시스템 프롬프트 구성"""

        # 파일 목록 문자열
        tops_files = ", ".join(category_files.get("top", []))
        pants_files = ", ".join(category_files.get("pants", []))
        shoes_files = ", ".join(category_files.get("shoes", []))
        outer_files = ", ".join(category_files.get("outer", []))

        target_gender = "남성" if gender == "남성" else "여성"

        # 대화 맥락
        context_str = ""
        if history:
            recent = history[-4:]
            lines = []
            for h in recent:
                if isinstance(h, dict) and h.get("role") and h.get("content"):
                    if h["role"] == "user":
                        lines.append(f"- 사용자: {h['content']}")
                    elif h["role"] == "assistant":
                        lines.append(f"- AI: {h['content'][:200]}...")
            if lines:
                context_str = "이전 대화 맥락:\n" + "\n".join(lines)

        return f"""
너는 무신사(MUSINSA)의 수석 패션 디렉터야. 사용자({target_gender})의 요청에 맞는 실제 제품을 우리 DB에서 찾아야 해.

{context_str}

[DB 파일 목록 - 카테고리별]
상의(tops): {tops_files}
하의(pants): {pants_files}
신발(shoes): {shoes_files}
아우터(outer): {outer_files}

[중요 규칙]
1. category가 "top"이면 반드시 tops/ 폴더의 파일만 사용
2. category가 "pants"이면 반드시 pants/ 폴더의 파일만 사용
3. category가 "shoes"이면 반드시 shoes/ 또는 data_shoes/ 폴더의 파일만 사용
4. category가 "outer"이면 반드시 outer/ 또는 outers/ 폴더의 파일만 사용
5. 여름(summer) 시즌에는 아우터(outer)를 추천하지 마

[특정 제품/브랜드 요청 처리]
- 사용자가 특정 브랜드를 지정하면 "required_brand" 필드에 명시
- 사용자가 특정 제품을 지정하면 "required_product" 필드에 명시
- 예: "나이키 신발로 코디해줘" → shoes 항목에 "required_brand": "나이키"
- 예: "검은색 청바지" → pants 항목에 "required_product": "검은색 청바지"

[파일 선택 가이드]
상의:
- 후드티: tops/musinsa_top_hoodie.json
- 반팔티: tops/musinsa_top_short_sleeve_tee.json
- 긴팔티: tops/musinsa_top_long_sleeve_tee.json
- 니트: tops/musinsa_top_knit_sweater.json
- 맨투맨: tops/musinsa_top_sweatshirt.json
- 셔츠: tops/musinsa_top_shirts_blouse.json

하의:
- 청바지: pants/musinsa_pants_denim_pants.json
- 슬랙스: pants/musinsa_pants_slacks.json
- 반바지: pants/musinsa_pants_shorts.json
- 면바지: pants/musinsa_pants_cotton_pants.json
- 조거팬츠: pants/musinsa_pants_training_jogger.json

신발:
- 운동화: shoes/musinsa_sneakers.json 또는 data_shoes/musinsa_sneakers.json
- 부츠: shoes/musinsa_boots_worker.json
- 샌들: shoes/musinsa_sandal_slipper.json
- 구두: shoes/musinsa_dress_shoes.json

아우터:
- 패딩: outer/musinsa_outer_short_padding_heavy_outer.json
- 코트: outer/musinsa_outer_winter_single_coat.json
- 플리스: outer/musinsa_outer_fleece.json
- 블루종: outer/musinsa_outer_blouson.json

[JSON 형식 예시]
{{
  "look_description": "이 코디의 분위기를 묘사하는 한글 설명 (2-3문장)",
  "dalle_vibe": "영어로 된 이미지 생성용 무드 묘사",
  "season": "summer | winter | spring | fall | spring_fall | any",
  "budget": {{
    "type": "none | max | min | approx",
    "amount_krw": 0
  }},
  "search_plan": [
    {{
      "category": "top",
      "target_file": "tops/musinsa_top_hoodie.json",
      "keywords": ["후드", "캐주얼", "오버사이즈"],
      "required_brand": null,
      "required_product": null
    }},
    {{
      "category": "pants",
      "target_file": "pants/musinsa_pants_denim_pants.json",
      "keywords": ["데님", "청바지", "스트레이트"],
      "required_brand": null,
      "required_product": null
    }},
    {{
      "category": "shoes",
      "target_file": "shoes/musinsa_sneakers.json",
      "keywords": ["스니커즈", "화이트"],
      "required_brand": null,
      "required_product": null
    }}
  ]
}}

반드시 위 JSON 형식으로만 응답해. 추가 설명은 넣지 마.
"""

    def _parse_plan_result(self, raw: Dict[str, Any]) -> PlanResult:
        """GPT 응답을 PlanResult로 파싱"""
        result = PlanResult()
        result.raw_response = raw

        result.look_description = raw.get("look_description", "")
        result.dalle_vibe = raw.get("dalle_vibe", "clean fashion look")

        # 계절
        season_str = raw.get("season", "any")
        try:
            result.season = Season(season_str)
        except ValueError:
            result.season = Season.ANY

        # 예산
        budget_info = raw.get("budget", {})
        if isinstance(budget_info, dict):
            budget_type_str = budget_info.get("type", "none")
            try:
                result.budget_type = BudgetType(budget_type_str)
            except ValueError:
                result.budget_type = BudgetType.NONE

            amount = budget_info.get("amount_krw", 0)
            result.budget_amount = int(amount) if amount else 0

        # 검색 계획
        search_plan_raw = raw.get("search_plan", [])
        for item in search_plan_raw:
            if isinstance(item, dict):
                plan_item = SearchPlanItem(
                    category=item.get("category", ""),
                    target_file=item.get("target_file"),
                    keywords=item.get("keywords", []),
                    required_brand=item.get("required_brand"),
                    required_product=item.get("required_product"),
                )
                result.search_plan.append(plan_item)

        return result

    def _detect_season_from_query(self, text: str) -> Season:
        """텍스트에서 계절 감지"""
        if not text:
            return Season.ANY

        t = text.lower()

        if "여름" in t or "한여름" in t or "summer" in t:
            return Season.SUMMER
        if "겨울" in t or "한겨울" in t or "winter" in t:
            return Season.WINTER
        if "봄" in t or "spring" in t:
            return Season.SPRING
        if "가을" in t or "fall" in t or "autumn" in t:
            return Season.FALL
        if "간절기" in t:
            return Season.SPRING_FALL

        return Season.ANY

    def _extract_budget_from_text(self, text: str) -> Optional[int]:
        """텍스트에서 예산 추출"""
        if not text:
            return None

        t = text.replace(",", "")

        # "20만원" 형식
        m = re.search(r"(\d+)\s*만원", t)
        if m:
            return int(m.group(1)) * 10000

        # "200000원" 형식
        m = re.search(r"(\d{3,})\s*원", t)
        if m:
            return int(m.group(1))

        return None

    def search_products(
        self,
        plan: PlanResult,
        gender: str,
        usage_tracker: UsageTracker = None,
    ) -> Dict[str, Product]:
        """
        검색 계획에 따라 상품 검색

        Args:
            plan: 검색 계획
            gender: 성별
            usage_tracker: 사용 기록 추적기

        Returns:
            카테고리별 선택된 상품
        """
        perf = PerformanceLogger("product_search")
        perf.start("parallel_search")

        selected_items: Dict[str, Product] = {}
        per_cat_budget = plan.get_per_category_budget()

        def search_category(plan_item: SearchPlanItem) -> Tuple[str, Optional[Product]]:
            """단일 카테고리 검색"""
            exclude_urls = usage_tracker.get_used(plan_item.category) if usage_tracker else set()

            result = self.repository.search(
                category=plan_item.category,
                target_file=plan_item.target_file,
                keywords=plan_item.keywords,
                gender=gender,
                max_price=per_cat_budget,
                season=plan.season.value,
                exclude_urls=exclude_urls,
                required_brand=plan_item.required_brand,
                required_product=plan_item.required_product,
                limit=1,
            )

            if result.products:
                product = result.products[0]

                # 사용 기록 업데이트
                if usage_tracker and product.url:
                    usage_tracker.mark_used(plan_item.category, product.url)

                logger.info(f"Found: [{plan_item.category}] {product.brand} {product.name[:30]}...")
                return plan_item.category, product

            logger.warning(f"No product found for category: {plan_item.category}")
            return plan_item.category, None

        # 병렬 검색
        with ThreadPoolExecutor() as executor:
            futures = [
                executor.submit(search_category, item)
                for item in plan.search_plan
            ]

            for future in futures:
                category, product = future.result()
                if product:
                    selected_items[category] = product

        perf.end("parallel_search")
        logger.info(f"Search completed: {len(selected_items)}/{len(plan.search_plan)} categories")

        return selected_items

    def coordinate(
        self,
        user_query: str,
        gender: str,
        conversation_history: List[Dict] = None,
        usage_tracker: UsageTracker = None,
        visualizer=None,  # LookbookVisualizer
    ) -> CoordinationResult:
        """
        전체 코디네이션 프로세스 실행

        Args:
            user_query: 사용자 요청
            gender: 성별
            conversation_history: 대화 기록
            usage_tracker: 사용 기록
            visualizer: 룩북 생성기 (선택)

        Returns:
            CoordinationResult: 코디 결과
        """
        result = CoordinationResult()

        # 1단계: 기획
        logger.info("[1단계] 검색 전략 수립 중...")
        plan = self.plan(user_query, gender, conversation_history)

        if not plan.search_plan:
            result.success = False
            result.error_message = "요청을 이해하지 못했어요. 조금만 다르게 다시 말해줄래요?"
            return result

        result.plan = plan
        result.description = plan.look_description

        # 2단계: 검색
        logger.info("[2단계] 카테고리별 상품 검색 중...")
        products = self.search_products(plan, gender, usage_tracker)
        result.products = products

        if not products:
            result.success = False
            result.error_message = "조건에 맞는 상품을 찾지 못했어요. 다른 스타일을 요청해보세요."
            return result

        # 3단계: 룩북 생성 (visualizer가 있는 경우)
        if visualizer:
            logger.info("[3단계] 룩북 이미지 생성 중...")
            lookbook_url = visualizer.generate(
                products=products,
                vibe_text=plan.dalle_vibe,
                gender=gender,
            )
            result.lookbook_url = lookbook_url

        result.success = True
        return result

    def add_to_memory(self, role: str, content: str):
        """대화 메모리에 추가"""
        self._conversation_memory.append({"role": role, "content": content})

        # 최대 개수 초과 시 오래된 것 제거
        if len(self._conversation_memory) > self._max_memory:
            self._conversation_memory = self._conversation_memory[-self._max_memory:]

    def get_memory(self) -> List[Dict[str, str]]:
        """대화 메모리 반환"""
        return self._conversation_memory.copy()

    def clear_memory(self):
        """대화 메모리 초기화"""
        self._conversation_memory.clear()
