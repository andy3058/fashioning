# musinsa_style_ai/__init__.py
"""
MUSINSA Style AI
무신사 상품 기반 AI 패션 코디 추천 시스템

Features:
- CLIP 기반 제로샷 패션 속성 추출
- GPT-4 기반 지능형 스타일 기획
- Gemini/GPT 멀티모달 룩북 이미지 생성
- 실시간 상품 검색 및 추천
"""

__version__ = "1.0.0"
__author__ = "MUSINSA AI Team"

from .core.config import settings, Config
from .core.logger import get_logger, setup_logging

__all__ = [
    "settings",
    "Config",
    "get_logger",
    "setup_logging",
    "__version__",
]
