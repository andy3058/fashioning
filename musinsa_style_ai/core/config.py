# musinsa_style_ai/core/config.py
"""
Configuration Management System
환경변수 및 설정 파일을 통한 중앙화된 설정 관리
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from functools import lru_cache

# .env 파일 로드 (선택적)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class APIConfig:
    """API 키 및 엔드포인트 설정"""
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))

    # 모델 설정
    openai_chat_model: str = "gpt-4-turbo"
    openai_image_model: str = "gpt-image-1"
    gemini_image_model: str = "gemini-2.0-flash-exp"
    clip_model: str = "openai/clip-vit-base-patch32"

    # API 제한
    openai_max_retries: int = 3
    openai_timeout: int = 60

    def validate(self) -> bool:
        """API 키 유효성 검증"""
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required")
        return True


@dataclass
class DataConfig:
    """데이터 경로 및 저장소 설정"""
    base_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_PATH", "./source")))
    cache_dir: Path = field(default_factory=lambda: Path("./cache"))
    output_dir: Path = field(default_factory=lambda: Path("./output"))

    # 카테고리별 서브디렉토리
    tops_subdir: str = "tops"
    pants_subdir: str = "pants"
    shoes_subdir: str = "data_shoes"
    outer_subdir: str = "outer"

    # 파일 패턴
    json_pattern: str = "*.json"
    tagged_suffix: str = "_tagged_by_image"

    def __post_init__(self):
        """디렉토리 초기화"""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @property
    def tops_dir(self) -> Path:
        return self.base_dir / self.tops_subdir

    @property
    def pants_dir(self) -> Path:
        return self.base_dir / self.pants_subdir

    @property
    def shoes_dir(self) -> Path:
        return self.base_dir / self.shoes_subdir

    @property
    def outer_dir(self) -> Path:
        return self.base_dir / self.outer_subdir


@dataclass
class TaggerConfig:
    """CLIP 태거 설정"""
    device: str = field(default_factory=lambda: os.getenv("DEVICE", "auto"))
    batch_size: int = 16

    # SAM 설정
    use_sam: bool = True
    sam_checkpoint: str = "sam_vit_b_01ec64.pth"
    sam_max_side: int = 448
    sam_timeout: int = 20

    # 태깅 임계값
    tag_threshold: float = 0.26
    top_style_tags: int = 6
    top_attr_tags: int = 2
    top_mood_tags: int = 6

    # 색상 추출
    kmeans_clusters: int = 3
    background_threshold: int = 240

    def get_device(self) -> str:
        """실제 디바이스 결정"""
        if self.device != "auto":
            return self.device

        import torch
        if torch.cuda.is_available():
            return "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"


@dataclass
class SearchConfig:
    """검색 및 추천 설정"""
    # 계절 키워드
    winter_keywords: List[str] = field(default_factory=lambda: [
        "퍼", "양털", "fleece", "플리스", "보아", "기모", "패딩", "다운", "코트",
        "부츠", "boots", "털", "폴라", "터틀넥", "니트", "울"
    ])
    summer_keywords: List[str] = field(default_factory=lambda: [
        "샌들", "sandals", "슬리퍼", "슬라이드", "반팔", "민소매", "슬리브리스",
        "숏팬츠", "반바지", "linen", "리넨", "시어서커"
    ])

    # 가격 필터
    budget_margin: float = 1.3  # 예산 상한 여유 비율

    # 중복 방지
    track_used_products: bool = True
    max_history_per_category: int = 50


@dataclass
class UIConfig:
    """UI/UX 설정"""
    theme: str = "musinsa"  # musinsa, light, dark
    max_width: str = "1200px"

    # 브랜드 컬러 (무신사)
    primary_color: str = "#000000"
    secondary_color: str = "#FFFFFF"
    accent_color: str = "#FF0000"

    # 레이아웃
    image_size: tuple = (512, 512)
    lookbook_size: str = "1024x1536"  # 세로형 룩북

    # 서버 설정
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    enable_share: bool = False


@dataclass
class Config:
    """통합 설정 클래스"""
    api: APIConfig = field(default_factory=APIConfig)
    data: DataConfig = field(default_factory=DataConfig)
    tagger: TaggerConfig = field(default_factory=TaggerConfig)
    search: SearchConfig = field(default_factory=SearchConfig)
    ui: UIConfig = field(default_factory=UIConfig)

    # 로깅
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    log_file: Optional[str] = field(default_factory=lambda: os.getenv("LOG_FILE", None))

    # 디버그
    debug: bool = field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")

    def to_dict(self) -> Dict[str, Any]:
        """설정을 딕셔너리로 변환"""
        return {
            "api": {
                "openai_chat_model": self.api.openai_chat_model,
                "openai_image_model": self.api.openai_image_model,
                "gemini_image_model": self.api.gemini_image_model,
                "clip_model": self.api.clip_model,
            },
            "data": {
                "base_dir": str(self.data.base_dir),
                "cache_dir": str(self.data.cache_dir),
            },
            "tagger": {
                "device": self.tagger.get_device(),
                "batch_size": self.tagger.batch_size,
                "use_sam": self.tagger.use_sam,
            },
            "ui": {
                "theme": self.ui.theme,
                "server_port": self.ui.server_port,
            },
            "debug": self.debug,
        }

    @classmethod
    def from_env(cls) -> "Config":
        """환경변수로부터 설정 로드"""
        return cls()

    @classmethod
    def from_file(cls, path: str) -> "Config":
        """YAML/JSON 파일로부터 설정 로드"""
        import json
        config = cls()

        file_path = Path(path)
        if file_path.exists():
            if file_path.suffix == ".json":
                with open(file_path) as f:
                    data = json.load(f)
                    # 설정 적용 로직
            elif file_path.suffix in (".yaml", ".yml"):
                try:
                    import yaml
                    with open(file_path) as f:
                        data = yaml.safe_load(f)
                        # 설정 적용 로직
                except ImportError:
                    pass

        return config


@lru_cache()
def get_settings() -> Config:
    """싱글톤 설정 인스턴스 반환"""
    return Config.from_env()


# 전역 설정 인스턴스
settings = get_settings()
