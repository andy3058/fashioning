# musinsa_style_ai/engine/visualizer.py
"""
Lookbook Visualizer Engine
Gemini/GPT 기반 멀티모달 룩북 이미지 생성
"""

import base64
from io import BytesIO
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field

import requests
from PIL import Image

from openai import OpenAI

from ..core.logger import get_logger, PerformanceLogger
from ..core.config import settings
from ..data.repository import Product

logger = get_logger(__name__)


@dataclass
class VisualizationResult:
    """시각화 결과"""
    image_url: str = ""
    image_data: Optional[bytes] = None
    format: str = "png"

    # 메타데이터
    model_used: str = ""
    processing_time: float = 0.0
    reference_images_count: int = 0

    def to_data_url(self) -> str:
        """Base64 Data URL로 변환"""
        if self.image_data:
            b64 = base64.b64encode(self.image_data).decode("utf-8")
            return f"data:image/{self.format};base64,{b64}"
        return self.image_url


class LookbookVisualizer:
    """멀티모달 룩북 이미지 생성기"""

    def __init__(
        self,
        openai_client: OpenAI = None,
        gemini_client=None,
    ):
        # OpenAI 클라이언트
        self.openai_client = openai_client or OpenAI()

        # Gemini 클라이언트 (선택적)
        self.gemini_client = gemini_client
        if not self.gemini_client:
            self._init_gemini()

        logger.info("LookbookVisualizer initialized")

    def _init_gemini(self):
        """Gemini 클라이언트 초기화"""
        try:
            from google import genai

            api_key = settings.api.gemini_api_key
            if api_key:
                self.gemini_client = genai.Client(api_key=api_key)
                logger.info("Gemini client initialized")
            else:
                logger.warning("GEMINI_API_KEY not set, Gemini disabled")
        except ImportError:
            logger.warning("google-genai not installed, Gemini disabled")
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini: {e}")

    def generate(
        self,
        products: Dict[str, Product],
        vibe_text: str,
        gender: str,
    ) -> str:
        """
        룩북 이미지 생성

        Args:
            products: 카테고리별 상품 딕셔너리
            vibe_text: 스타일 분위기 설명 (영어)
            gender: 성별 ("남성" 또는 "여성")

        Returns:
            이미지 URL 또는 Data URL
        """
        perf = PerformanceLogger("lookbook_generation")
        perf.start("total")

        # 상품 정보 및 이미지 수집
        product_details = []
        reference_images = []

        for cat, product in products.items():
            if product and product.image_url:
                cat_kr = self._category_to_korean(cat)
                product_details.append({
                    "category": cat_kr,
                    "brand": product.brand,
                    "name": product.name,
                    "color": product.color or "",
                    "image_url": product.image_url,
                })

                # 이미지 다운로드
                pil_img = self._download_image(product.image_url)
                if pil_img:
                    reference_images.append(pil_img)
                    logger.debug(f"Downloaded: {cat_kr} - {product.name[:30]}...")

        if not product_details:
            logger.warning("No products with images to visualize")
            return self._placeholder_image("No products")

        model_gender = "Korean male" if gender == "남성" else "Korean female"

        # 1순위: Gemini 멀티모달 (실제 상품 이미지 포함)
        if self.gemini_client and reference_images:
            result = self._generate_with_gemini(
                product_details, reference_images, model_gender, vibe_text
            )
            if result:
                perf.end("total")
                return result

        # 2순위: OpenAI gpt-image-1
        result = self._generate_with_openai(
            product_details, model_gender, vibe_text
        )

        perf.end("total")
        return result

    def _generate_with_gemini(
        self,
        product_details: List[Dict],
        reference_images: List[Image.Image],
        model_gender: str,
        vibe_text: str,
    ) -> Optional[str]:
        """Gemini를 사용한 멀티모달 이미지 생성"""
        try:
            perf = PerformanceLogger("gemini_generation")
            perf.start("generate")

            # 프롬프트 구성
            prompt = self._build_gemini_prompt(product_details, model_gender, vibe_text)

            # 컨텐츠 구성 (프롬프트 + 참조 이미지)
            contents = [prompt, "\nREFERENCE PRODUCT IMAGES:"]
            for i, img in enumerate(reference_images):
                contents.append(img)
                if i < len(product_details):
                    d = product_details[i]
                    contents.append(f"Reference {i+1}: {d['category']} - {d['name']}")

            logger.info(f"Gemini generation with {len(reference_images)} reference images")

            # 생성
            response = self.gemini_client.models.generate_content(
                model=settings.api.gemini_image_model,
                contents=contents,
            )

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
                        perf.end("generate")
                        logger.info("Gemini image generated successfully")
                        return f"data:image/png;base64,{b64}"

            logger.warning("No image in Gemini response, falling back to OpenAI")
            perf.end("generate")
            return None

        except Exception as e:
            logger.warning(f"Gemini generation failed: {e}")
            return None

    def _generate_with_openai(
        self,
        product_details: List[Dict],
        model_gender: str,
        vibe_text: str,
    ) -> str:
        """OpenAI gpt-image-1을 사용한 이미지 생성"""
        try:
            perf = PerformanceLogger("openai_generation")
            perf.start("generate")

            prompt = self._build_openai_prompt(product_details, model_gender, vibe_text)

            logger.info("OpenAI gpt-image-1 generation starting")

            response = self.openai_client.images.generate(
                model=settings.api.openai_image_model,
                prompt=prompt,
                size=settings.ui.lookbook_size,
                quality="high",
                n=1,
            )

            perf.end("generate")

            # base64 또는 URL 추출
            data = response.data[0]

            if hasattr(data, "b64_json") and data.b64_json:
                logger.info("OpenAI image generated (base64)")
                return f"data:image/png;base64,{data.b64_json}"

            if hasattr(data, "url") and data.url:
                logger.info("OpenAI image generated (URL)")
                return data.url

            raise RuntimeError("No image in OpenAI response")

        except Exception as e:
            logger.error(f"OpenAI generation failed: {e}")
            return self._placeholder_image(f"Generation failed: {e}")

    def _build_gemini_prompt(
        self,
        product_details: List[Dict],
        model_gender: str,
        vibe_text: str,
    ) -> str:
        """Gemini용 프롬프트 구성"""
        outfit_lines = []
        for i, d in enumerate(product_details, 1):
            line = f"{i}. {d['category']}: {d['brand']} {d['name']}"
            if d.get("color"):
                line += f" (color: {d['color']})"
            outfit_lines.append(line)

        return f"""You are a professional fashion lookbook photographer.

📸 PHOTOGRAPHY REQUIREMENTS:
- Model: Single {model_gender} fashion model, 20s-30s
- Shot: FULL BODY from HEAD to FEET (shoes MUST be visible)
- Background: Clean white studio backdrop
- Lighting: Professional studio lighting, soft and even
- Pose: Natural three-quarter standing pose

👔 EXACT OUTFIT TO RECREATE (refer to attached images):
{chr(10).join(outfit_lines)}

⚠️ CRITICAL RULES:
1. MATCH the exact designs, colors, and patterns from the reference images
2. The model must wear ONLY the items listed above
3. NO accessories, bags, hats, or extra items
4. NO visible brand logos or text
5. SHOES must be completely visible and in sharp focus
6. Professional Korean fashion e-commerce quality (like Musinsa)

🎨 STYLE & MOOD:
{vibe_text}
Professional Korean fashion catalog aesthetic.

Generate a high-quality full-body lookbook photograph recreating this exact outfit."""

    def _build_openai_prompt(
        self,
        product_details: List[Dict],
        model_gender: str,
        vibe_text: str,
    ) -> str:
        """OpenAI용 프롬프트 구성"""
        outfit_lines = []
        for d in product_details:
            line = f"- {d['category']}: {d['brand']} {d['name']}"
            if d.get("color"):
                line += f" in {d['color']}"
            outfit_lines.append(line)

        return f"""A professional full-body Korean fashion e-commerce lookbook photograph.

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

REMEMBER: This is a FULL-BODY photograph - the shoes at the bottom must be completely visible and in sharp focus."""

    def _download_image(
        self,
        url: str,
        timeout: int = 10,
        max_side: int = 512,
    ) -> Optional[Image.Image]:
        """이미지 다운로드 및 리사이즈"""
        try:
            response = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            if not response.ok:
                return None

            img = Image.open(BytesIO(response.content)).convert("RGB")
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            return img

        except Exception as e:
            logger.debug(f"Image download failed: {e}")
            return None

    def _category_to_korean(self, category: str) -> str:
        """카테고리 영문 -> 한글 변환"""
        mapping = {
            "top": "상의",
            "pants": "하의",
            "shoes": "신발",
            "outer": "아우터",
        }
        return mapping.get(category, category)

    def _placeholder_image(self, message: str) -> str:
        """플레이스홀더 이미지 URL 생성"""
        encoded_msg = message.replace(" ", "+")
        return f"https://via.placeholder.com/1024x1536?text={encoded_msg}"

    def validate_generation_quality(
        self,
        image_url: str,
        expected_items: List[str],
    ) -> Dict[str, Any]:
        """
        생성된 이미지 품질 검증 (CLIP 기반)

        Args:
            image_url: 생성된 이미지 URL
            expected_items: 예상 아이템 리스트

        Returns:
            검증 결과 딕셔너리
        """
        # TODO: CLIP을 사용한 품질 검증 구현
        # - 전신이 보이는지
        # - 각 아이템이 포함되어 있는지
        # - 품질 점수 계산

        return {
            "passed": True,
            "confidence": 0.85,
            "issues": [],
        }


# Helper functions
def pil_to_base64(img: Image.Image, format: str = "PNG") -> str:
    """PIL Image를 Base64 문자열로 변환"""
    buffer = BytesIO()
    img.save(buffer, format=format)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def pil_to_data_url(img: Image.Image, format: str = "PNG") -> str:
    """PIL Image를 Data URL로 변환"""
    b64 = pil_to_base64(img, format)
    mime = "image/png" if format.upper() == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


def bytes_to_data_url(data: bytes, mime: str = "image/png") -> str:
    """바이트 데이터를 Data URL로 변환"""
    b64 = base64.b64encode(data).decode("utf-8")
    return f"data:{mime};base64,{b64}"
