# musinsa_style_ai/data/repository.py
"""
Product Repository
상품 데이터 관리 및 검색 엔진
"""

import os
import json
import re
import glob
from pathlib import Path
from typing import Optional, List, Dict, Any, Set, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

import pandas as pd
import numpy as np

from ..core.logger import get_logger, PerformanceLogger
from ..core.config import settings

logger = get_logger(__name__)


@dataclass
class Product:
    """상품 데이터 클래스"""
    id: str = ""
    name: str = ""
    brand: str = ""
    url: str = ""
    image_url: str = ""

    # 가격
    price: Optional[int] = None
    price_original: Optional[int] = None

    # 분류
    category1: str = ""
    category2: str = ""
    category3: str = ""
    gender: str = ""

    # 태그
    tags: List[str] = field(default_factory=list)
    color: Optional[str] = None
    mood_scores: Dict[str, float] = field(default_factory=dict)

    # 원본 데이터
    raw_data: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Product":
        """딕셔너리에서 Product 객체 생성"""
        # 가격 파싱
        price = cls._parse_price(data.get("price"))
        price_original = cls._parse_price(data.get("price_original"))

        return cls(
            id=data.get("id", data.get("url", "")),
            name=data.get("name", ""),
            brand=data.get("brand", ""),
            url=data.get("url", ""),
            image_url=data.get("image_url", ""),
            price=price,
            price_original=price_original or price,
            category1=data.get("category1", ""),
            category2=data.get("category2", ""),
            category3=data.get("category3", ""),
            gender=data.get("gender", ""),
            tags=data.get("tags", []) if isinstance(data.get("tags"), list) else [],
            color=data.get("color"),
            mood_scores=data.get("mood_scores", {}),
            raw_data=data,
        )

    @staticmethod
    def _parse_price(value) -> Optional[int]:
        """가격 문자열을 정수로 변환"""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str):
            digits = "".join(ch for ch in value if ch.isdigit())
            return int(digits) if digits else None
        return None

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            "name": self.name,
            "brand": self.brand,
            "url": self.url,
            "image_url": self.image_url,
            "price": self.price,
            "price_original": self.price_original,
            "category1": self.category1,
            "category2": self.category2,
            "category3": self.category3,
            "gender": self.gender,
            "tags": self.tags,
            "color": self.color,
            "mood_scores": self.mood_scores,
        }

    def format_price(self) -> str:
        """가격을 포맷팅된 문자열로 반환"""
        price = self.price_original or self.price
        if price:
            return f"₩{price:,}"
        return ""


@dataclass
class SearchResult:
    """검색 결과 클래스"""
    products: List[Product] = field(default_factory=list)
    total_count: int = 0
    filtered_count: int = 0
    query_info: Dict[str, Any] = field(default_factory=dict)


class BaseRepository(ABC):
    """Repository 추상 기본 클래스 (확장성을 위한 인터페이스)"""

    @abstractmethod
    def search(
        self,
        category: str,
        keywords: List[str] = None,
        gender: str = None,
        max_price: int = None,
        exclude_urls: Set[str] = None,
        limit: int = 10,
    ) -> SearchResult:
        """상품 검색"""
        pass

    @abstractmethod
    def get_by_id(self, product_id: str) -> Optional[Product]:
        """ID로 상품 조회"""
        pass

    @abstractmethod
    def get_categories(self) -> Dict[str, List[str]]:
        """카테고리 목록 조회"""
        pass


class ProductRepository(BaseRepository):
    """JSON 파일 기반 상품 저장소"""

    # 카테고리 매핑
    CATEGORY_MAPPING = {
        "top": ["tops"],
        "pants": ["pants"],
        "shoes": ["shoes", "data_shoes"],
        "outer": ["outer", "outers"],
    }

    # 계절별 키워드
    WINTER_KEYWORDS = [
        "퍼", "양털", "fleece", "플리스", "보아", "기모", "패딩", "다운", "코트",
        "부츠", "boots", "털", "폴라", "터틀넥", "니트", "울"
    ]
    SUMMER_KEYWORDS = [
        "샌들", "sandals", "슬리퍼", "슬라이드", "반팔", "민소매", "슬리브리스",
        "숏팬츠", "반바지", "linen", "리넨", "시어서커"
    ]

    def __init__(self, data_folder: str = None):
        self.data_folder = Path(data_folder or settings.data.base_dir)
        self._file_cache: Dict[str, pd.DataFrame] = {}
        self._category_files: Dict[str, List[str]] = {}

        logger.info(f"Initializing ProductRepository from {self.data_folder}")
        self._scan_files()

    def _scan_files(self):
        """데이터 파일 스캔"""
        perf = PerformanceLogger("file_scan")
        perf.start("scanning")

        json_files = glob.glob(f"{self.data_folder}/**/*.json", recursive=True)
        all_files = [os.path.relpath(f, self.data_folder) for f in json_files]

        # 카테고리별 파일 분류
        for category, prefixes in self.CATEGORY_MAPPING.items():
            files = []
            for prefix in prefixes:
                files.extend([f for f in all_files if f.startswith(f"{prefix}/")])
            self._category_files[category] = files
            logger.info(f"Category '{category}': {len(files)} files found")

        perf.end("scanning")

    def _load_file(self, relative_path: str) -> pd.DataFrame:
        """JSON 파일을 DataFrame으로 로드 (캐싱)"""
        if relative_path in self._file_cache:
            return self._file_cache[relative_path]

        full_path = self.data_folder / relative_path
        if not full_path.exists():
            logger.warning(f"File not found: {full_path}")
            return pd.DataFrame()

        try:
            df = pd.read_json(full_path)
            self._file_cache[relative_path] = df
            return df
        except Exception as e:
            logger.error(f"Failed to load {relative_path}: {e}")
            return pd.DataFrame()

    def get_files_for_category(self, category: str) -> List[str]:
        """카테고리에 해당하는 파일 목록 반환"""
        return self._category_files.get(category, [])

    def get_categories(self) -> Dict[str, List[str]]:
        """카테고리별 파일 목록 반환"""
        return self._category_files.copy()

    def search(
        self,
        category: str,
        target_file: str = None,
        keywords: List[str] = None,
        gender: str = None,
        max_price: int = None,
        season: str = None,
        exclude_urls: Set[str] = None,
        required_brand: str = None,
        required_product: str = None,
        limit: int = 10,
    ) -> SearchResult:
        """
        상품 검색

        Args:
            category: 카테고리 (top, pants, shoes, outer)
            target_file: 특정 JSON 파일 (선택)
            keywords: 검색 키워드 리스트
            gender: 성별 필터 (남, 여)
            max_price: 최대 가격
            season: 계절 필터 (summer, winter, spring, fall, any)
            exclude_urls: 제외할 상품 URL 집합
            required_brand: 필수 브랜드 (없으면 결과 없음)
            required_product: 필수 제품명 (없으면 결과 없음)
            limit: 반환할 최대 상품 수

        Returns:
            SearchResult: 검색 결과
        """
        result = SearchResult()
        result.query_info = {
            "category": category,
            "keywords": keywords,
            "gender": gender,
            "max_price": max_price,
            "season": season,
        }

        # 대상 파일 결정
        if target_file:
            files_to_search = [target_file]
        else:
            files_to_search = self._category_files.get(category, [])

        if not files_to_search:
            logger.warning(f"No files found for category: {category}")
            return result

        # 모든 파일에서 데이터 수집
        all_dfs = []
        for f in files_to_search:
            df = self._load_file(f)
            if not df.empty:
                df["_source_file"] = f
                all_dfs.append(df)

        if not all_dfs:
            return result

        df = pd.concat(all_dfs, ignore_index=True)
        result.total_count = len(df)

        # 필터링
        candidates = df.copy()

        # 성별 필터
        if gender and "gender" in candidates.columns:
            target_g = "남" if gender == "남성" else "여"
            gender_mask = candidates["gender"].astype(str).str.contains(target_g, na=False)
            candidates = candidates[gender_mask]

        # 필수 브랜드 필터
        if required_brand and "brand" in candidates.columns:
            brand_mask = candidates["brand"].astype(str).str.contains(
                required_brand, case=False, na=False
            )
            if not brand_mask.any():
                logger.info(f"Required brand '{required_brand}' not found")
                return result
            candidates = candidates[brand_mask]

        # 필수 제품 필터
        if required_product:
            search_cols = [c for c in ["name", "color", "tags"] if c in candidates.columns]
            if search_cols:
                product_mask = pd.Series(False, index=candidates.index)
                for col in search_cols:
                    product_mask |= candidates[col].astype(str).str.contains(
                        required_product, case=False, na=False
                    )
                if not product_mask.any():
                    logger.info(f"Required product '{required_product}' not found")
                    return result
                candidates = candidates[product_mask]

        # 키워드 필터
        if keywords:
            keywords = [k for k in keywords if k]
            if keywords:
                pattern = "|".join([re.escape(k) for k in keywords])
                search_cols = [
                    c for c in ["name", "color", "tags", "category1", "category2", "category3"]
                    if c in candidates.columns
                ]
                if search_cols:
                    mask = pd.Series(False, index=candidates.index)
                    for col in search_cols:
                        mask |= candidates[col].astype(str).str.contains(
                            pattern, case=False, na=False
                        )
                    filtered = candidates[mask]
                    if not filtered.empty:
                        candidates = filtered

        # 계절 필터
        candidates = self._filter_by_season(candidates, season)

        # 이미 추천된 상품 제외
        if exclude_urls and "url" in candidates.columns:
            not_used = ~candidates["url"].isin(exclude_urls)
            if not_used.any():
                candidates = candidates[not_used]

        # 가격 필터
        if max_price is not None:
            candidates = self._filter_by_price(candidates, max_price)

        # 이미지가 있는 상품만
        if "image_url" in candidates.columns:
            candidates = candidates[
                candidates["image_url"].notna() & (candidates["image_url"] != "")
            ]

        result.filtered_count = len(candidates)

        if candidates.empty:
            return result

        # 결과 샘플링 (다양성을 위해 랜덤)
        sampled = candidates.sample(n=min(limit, len(candidates)))

        # Product 객체로 변환
        for _, row in sampled.iterrows():
            product = Product.from_dict(row.to_dict())
            result.products.append(product)

        return result

    def _filter_by_season(self, df: pd.DataFrame, season: str) -> pd.DataFrame:
        """계절별 필터링"""
        if season in ("any", None, ""):
            return df

        cols = [c for c in ["name", "tags", "category1", "category2", "category3"] if c in df.columns]
        if not cols:
            return df

        text_series = df[cols].astype(str).agg(" ".join, axis=1).str.lower()
        mask = pd.Series(True, index=df.index)

        if season in ("summer", "spring_fall"):
            # 여름/간절기 → 겨울 아이템 제외
            bad = text_series.str.contains(
                "|".join(map(re.escape, self.WINTER_KEYWORDS)), na=False
            )
            mask &= ~bad

        if season == "winter":
            # 겨울 → 여름 아이템 제외
            bad = text_series.str.contains(
                "|".join(map(re.escape, self.SUMMER_KEYWORDS)), na=False
            )
            mask &= ~bad

        return df[mask]

    def _filter_by_price(self, df: pd.DataFrame, max_price: int) -> pd.DataFrame:
        """가격 필터링"""
        price_cols = [c for c in ["price_original", "price", "price_num"] if c in df.columns]
        if not price_cols:
            return df

        # 가격 파싱
        def parse_price(val):
            if val is None:
                return None
            if isinstance(val, (int, float)):
                return int(val)
            if isinstance(val, str):
                digits = "".join(ch for ch in val if ch.isdigit())
                return int(digits) if digits else None
            return None

        price_series = None
        for col in price_cols:
            series = df[col].apply(parse_price)
            if price_series is None:
                price_series = series
            else:
                price_series = price_series.fillna(series)

        if price_series is None:
            return df

        cap = int(max_price * settings.search.budget_margin)
        mask = price_series.notna() & (price_series <= cap)

        if mask.any():
            return df[mask]
        return df

    def get_by_id(self, product_id: str) -> Optional[Product]:
        """ID(URL)로 상품 조회"""
        for files in self._category_files.values():
            for f in files:
                df = self._load_file(f)
                if "url" in df.columns:
                    match = df[df["url"] == product_id]
                    if not match.empty:
                        return Product.from_dict(match.iloc[0].to_dict())
        return None

    def get_random_product(
        self,
        category: str,
        gender: str = None,
    ) -> Optional[Product]:
        """랜덤 상품 조회"""
        result = self.search(category=category, gender=gender, limit=1)
        if result.products:
            return result.products[0]
        return None

    def clear_cache(self):
        """캐시 초기화"""
        self._file_cache.clear()
        logger.info("Repository cache cleared")


class UsageTracker:
    """중복 추천 방지를 위한 사용 기록 추적"""

    def __init__(self, max_per_category: int = None):
        self.max_per_category = max_per_category or settings.search.max_history_per_category
        self._used: Dict[str, List[str]] = {}

    def mark_used(self, category: str, url: str):
        """사용 기록 추가"""
        if category not in self._used:
            self._used[category] = []

        if url not in self._used[category]:
            self._used[category].append(url)

        # 최대 개수 초과 시 오래된 것 제거
        if len(self._used[category]) > self.max_per_category:
            self._used[category] = self._used[category][-self.max_per_category:]

    def get_used(self, category: str) -> Set[str]:
        """사용된 URL 집합 반환"""
        return set(self._used.get(category, []))

    def reset(self, category: str = None):
        """기록 초기화"""
        if category:
            self._used[category] = []
        else:
            self._used.clear()

    def to_dict(self) -> Dict[str, List[str]]:
        """딕셔너리로 변환"""
        return self._used.copy()

    @classmethod
    def from_dict(cls, data: Dict[str, List[str]]) -> "UsageTracker":
        """딕셔너리에서 복원"""
        tracker = cls()
        tracker._used = data.copy()
        return tracker
