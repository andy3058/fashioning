# musinsa_style_ai/ui/components.py
"""
UI Components
재사용 가능한 UI 컴포넌트
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from ..data.repository import Product


@dataclass
class ProductCard:
    """상품 카드 컴포넌트"""

    @staticmethod
    def render(
        product: Product,
        category_label: str,
        show_link: bool = True,
    ) -> str:
        """상품 카드 HTML 렌더링"""
        return f"""
        <a href="{product.url}" target="_blank" style="text-decoration: none; color: inherit;">
            <div style="
                background: #ffffff;
                padding: 12px;
                border-radius: 10px;
                border: 1px solid #e5e7eb;
                display: flex;
                gap: 10px;
                align-items: center;
                margin-bottom: 10px;
                transition: box-shadow 0.2s ease, transform 0.2s ease;
            " onmouseover="this.style.boxShadow='0 4px 12px rgba(0,0,0,0.1)'; this.style.transform='translateY(-2px)';"
               onmouseout="this.style.boxShadow='none'; this.style.transform='none';">
                <div style="flex-shrink: 0;">
                    <img src="{product.image_url}" style="
                        width: 60px;
                        height: 60px;
                        object-fit: cover;
                        border-radius: 8px;
                        background: #f3f4f6;
                    ">
                </div>
                <div style="flex: 1; min-width: 0;">
                    <div style="
                        font-size: 0.75rem;
                        color: #9ca3af;
                        font-weight: 600;
                        margin-bottom: 2px;
                        text-transform: uppercase;
                        letter-spacing: 0.05em;
                    ">{category_label}</div>
                    <div style="
                        font-size: 0.9rem;
                        font-weight: 700;
                        color: #111827;
                        white-space: nowrap;
                        overflow: hidden;
                        text-overflow: ellipsis;
                    ">{product.brand}</div>
                    <div style="
                        font-size: 0.85rem;
                        color: #4b5563;
                        margin-top: 2px;
                        white-space: nowrap;
                        overflow: hidden;
                        text-overflow: ellipsis;
                    ">{product.name}</div>
                    <div style="
                        font-size: 0.9rem;
                        color: #111827;
                        font-weight: 600;
                        margin-top: 4px;
                    ">{product.format_price()}</div>
                    <div style="
                        font-size: 0.78rem;
                        color: #111827;
                        font-weight: 600;
                        margin-top: 2px;
                    ">무신사에서 보기 →</div>
                </div>
            </div>
        </a>
        """


@dataclass
class LookbookDisplay:
    """룩북 디스플레이 컴포넌트"""

    @staticmethod
    def render(
        lookbook_url: str,
        description: str,
        products: Dict[str, Product],
        gender: str,
    ) -> str:
        """룩북 디스플레이 HTML 렌더링"""

        # 카테고리 매핑
        cat_map = {
            "top": "상의",
            "outer": "아우터",
            "pants": "하의",
            "shoes": "신발"
        }
        order = ["top", "outer", "pants", "shoes"]

        # 상품 카드 HTML 생성
        cards_html = ""
        for cat in order:
            product = products.get(cat)
            if product:
                cat_label = cat_map.get(cat, cat)
                cards_html += ProductCard.render(product, cat_label)

        return f"""
        <div style="
            font-family: 'Pretendard', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            padding: 24px;
            background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
            border-radius: 16px;
        ">
            <!-- 헤더 -->
            <div style="text-align: center; margin-bottom: 20px;">
                <span style="
                    background: #000000;
                    color: #ffffff;
                    padding: 6px 14px;
                    border-radius: 999px;
                    font-size: 0.85rem;
                    letter-spacing: 0.05em;
                    font-weight: 600;
                ">{gender} LOOK</span>
                <h2 style="
                    color: #111827;
                    margin-top: 12px;
                    margin-bottom: 4px;
                    font-size: 1.5rem;
                    font-weight: 700;
                ">AI 스타일 제안</h2>
                <p style="
                    color: #6b7280;
                    font-size: 0.9rem;
                    margin: 0;
                ">무신사 상품 기반 맞춤 코디 추천</p>
            </div>

            <!-- 메인 컨텐츠 -->
            <div style="
                display: flex;
                flex-wrap: nowrap;
                gap: 20px;
                background: #ffffff;
                padding: 20px;
                border-radius: 14px;
                box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
            ">
                <!-- 룩북 이미지 -->
                <div style="flex: 0 0 50%; max-width: 50%;">
                    <img src="{lookbook_url}" style="
                        width: 100%;
                        border-radius: 12px;
                        object-fit: cover;
                        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
                    ">
                </div>

                <!-- 상품 정보 -->
                <div style="
                    flex: 0 0 50%;
                    max-width: 50%;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    max-height: 520px;
                ">
                    <!-- 설명 -->
                    <p style="
                        font-size: 1.0rem;
                        line-height: 1.7;
                        color: #374151;
                        margin: 0;
                        white-space: pre-line;
                        padding: 12px;
                        background: #f9fafb;
                        border-radius: 8px;
                        border-left: 3px solid #000000;
                    ">{description}</p>

                    <!-- 상품 카드 리스트 -->
                    <div style="
                        flex: 1;
                        overflow-y: auto;
                        padding-right: 4px;
                        margin-top: 4px;
                    ">
                        {cards_html}
                    </div>
                </div>
            </div>

            <!-- 푸터 -->
            <div style="
                text-align: center;
                margin-top: 16px;
                padding-top: 12px;
                border-top: 1px solid #e5e7eb;
            ">
                <span style="
                    font-size: 0.75rem;
                    color: #9ca3af;
                ">Powered by AI Fashion Director • MUSINSA</span>
            </div>
        </div>
        """


class LoadingSpinner:
    """로딩 스피너 컴포넌트"""

    @staticmethod
    def render(message: str = "처리 중...") -> str:
        return f"""
        <div style="
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 40px;
            background: #f9fafb;
            border-radius: 12px;
        ">
            <div style="
                width: 40px;
                height: 40px;
                border: 3px solid #e5e7eb;
                border-top-color: #000000;
                border-radius: 50%;
                animation: spin 1s linear infinite;
            "></div>
            <p style="
                margin-top: 16px;
                color: #6b7280;
                font-size: 0.9rem;
            ">{message}</p>
            <style>
                @keyframes spin {{
                    to {{ transform: rotate(360deg); }}
                }}
            </style>
        </div>
        """


class ErrorDisplay:
    """에러 표시 컴포넌트"""

    @staticmethod
    def render(message: str) -> str:
        return f"""
        <div style="
            padding: 20px;
            background: #fef2f2;
            border: 1px solid #fecaca;
            border-radius: 12px;
            text-align: center;
        ">
            <div style="
                font-size: 2rem;
                margin-bottom: 8px;
            ">⚠️</div>
            <p style="
                color: #991b1b;
                font-size: 0.95rem;
                margin: 0;
            ">{message}</p>
        </div>
        """
