# musinsa_style_ai/engine/tagger.py
"""
Fashion Tagger Engine
CLIP 기반 제로샷 패션 속성 추출 엔진
"""

import os
import math
import time
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
from PIL import Image
import requests
from tqdm import tqdm

# ML imports
import torch
from transformers import CLIPProcessor, CLIPModel
from sklearn.cluster import KMeans

# Local imports
from ..core.logger import get_logger, PerformanceLogger
from ..core.config import settings

logger = get_logger(__name__)


@dataclass
class TaggingResult:
    """태깅 결과 데이터 클래스"""
    style_tags: List[str] = field(default_factory=list)
    attribute_tags: List[str] = field(default_factory=list)
    mood_scores: Dict[str, float] = field(default_factory=dict)
    color_tag: Optional[str] = None
    dominant_rgb: Optional[Tuple[int, int, int]] = None

    # 메타데이터
    processing_time: float = 0.0
    model_used: str = ""
    confidence_scores: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "style_tags": self.style_tags,
            "attribute_tags": self.attribute_tags,
            "mood_scores": self.mood_scores,
            "color": self.color_tag,
            "dominant_rgb": self.dominant_rgb,
            "processing_time": self.processing_time,
        }

    def merge_tags(self, existing_tags: List[str] = None) -> List[str]:
        """기존 태그와 병합 (중복 제거)"""
        merged = list(existing_tags) if existing_tags else []
        seen = set(merged)

        for tag in self.style_tags + self.attribute_tags:
            if tag not in seen:
                seen.add(tag)
                merged.append(tag)

        return merged


# ==============================================================================
# 색상 팔레트 정의
# ==============================================================================
NAMED_COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "gray": (128, 128, 128),
    "lightgray": (180, 180, 180),
    "charcoal": (55, 55, 55),
    "beige": (225, 210, 185),
    "cream": (255, 253, 208),
    "camel": (200, 150, 100),
    "brown": (120, 70, 40),
    "navy": (10, 30, 70),
    "blue": (30, 80, 160),
    "skyblue": (120, 180, 230),
    "green": (20, 120, 60),
    "olive": (110, 120, 70),
    "khaki": (130, 125, 90),
    "red": (180, 30, 30),
    "burgundy": (130, 20, 40),
    "wine": (114, 47, 55),
    "pink": (240, 140, 160),
    "purple": (120, 50, 140),
    "lavender": (230, 230, 250),
    "orange": (230, 120, 20),
    "yellow": (220, 180, 30),
    "mint": (150, 210, 180),
    "indigo": (25, 25, 112),
}


# ==============================================================================
# 카테고리별 스타일 정의
# ==============================================================================
CATEGORY_STYLES = {
    "top": {
        "#casual": ["casual", "daily look", "comfortable", "basic style"],
        "#minimal": ["minimal", "clean aesthetic", "simple", "neat"],
        "#modern": ["modern", "contemporary", "sleek", "urban basic"],
        "#street": ["streetwear", "hypebeast", "graffiti style", "hiphop"],
        "#grunge": ["grunge", "distressed", "rock chic", "punk"],
        "#gorpcore": ["gorpcore", "outdoor fashion", "camping style"],
        "#techwear": ["techwear", "technical", "futuristic", "utility"],
        "#classic": ["classic", "traditional", "timeless"],
        "#sporty": ["sporty", "athleisure", "gym wear"],
        "#vintage": ["vintage", "retro", "faded", "nostalgic"],
    },
    "pants": {
        "#casual": ["casual", "daily look", "comfortable"],
        "#minimal": ["minimal", "clean aesthetic", "simple"],
        "#street": ["streetwear", "urban", "hiphop"],
        "#workwear": ["workwear", "rugged", "industrial"],
        "#classic": ["classic", "traditional", "formal"],
        "#sporty": ["sporty", "athleisure", "performance"],
        "#vintage": ["vintage", "retro", "nostalgic"],
    },
    "shoes": {
        "#casual": ["casual", "daily", "basic", "simple"],
        "#street": ["street", "skate", "urban"],
        "#minimal": ["minimal", "clean", "neat"],
        "#sporty": ["sporty", "athletic", "training"],
        "#classic": ["classic", "formal"],
        "#vintage": ["vintage", "retro"],
        "#outdoor": ["outdoor", "hiking", "trail"],
        "#luxury": ["luxury", "premium"],
    },
    "outer": {
        "#minimal": ["minimal style", "clean outfit", "simple look"],
        "#street": ["streetwear", "urban street style", "hip hop fashion"],
        "#classic": ["classic style", "smart casual", "formal outfit"],
        "#workwear": ["workwear", "utility outfit", "military inspired"],
        "#sporty": ["sporty", "athleisure", "activewear style"],
        "#gorpcore": ["gorpcore", "outdoor technical", "hiking style"],
        "#cozy": ["cozy", "loungewear", "comfortable casual"],
    },
}

CATEGORY_ATTRIBUTES = {
    "top": {
        "fit": ["slim fit", "regular fit", "oversized", "boxy fit", "cropped"],
        "neckline": ["crew neck", "v-neck", "turtle neck", "mock neck", "hoodie"],
        "sleeve": ["short sleeve", "long sleeve", "sleeveless", "raglan"],
        "material": ["cotton", "knit", "fleece", "denim", "linen", "synthetic"],
    },
    "pants": {
        "fit": ["skinny fit", "slim fit", "straight fit", "wide fit", "tapered fit"],
        "length": ["shorts", "ankle length", "cropped", "full length"],
        "texture": ["denim texture", "smooth cotton", "shiny nylon", "corduroy"],
    },
    "shoes": {
        "material": ["leather", "suede", "canvas", "mesh", "knit", "synthetic"],
        "shape": ["low top", "high top", "slip on", "boots", "sandal"],
        "detail": ["logo", "plain", "pattern", "strap"],
    },
    "outer": {
        "fit": ["slim fit", "regular", "oversized"],
        "length": ["short", "regular", "long"],
        "texture": ["smooth cotton", "fuzzy fleece", "leather", "nylon", "wool"],
        "detail": ["hooded", "zip-up", "buttons", "pockets", "quilted"],
    },
}

MOOD_DIMENSIONS = [
    "clean", "comfortable", "rugged", "soft", "minimal", "vintage", "modern",
    "formal", "casual", "street", "athletic", "outdoor", "relaxed", "urban",
    "classic", "edgy", "sophisticated", "structured", "warm", "cool"
]


class FashionTagger:
    """CLIP 기반 패션 태거"""

    def __init__(
        self,
        model_name: str = None,
        device: str = None,
        use_sam: bool = None,
        cache_dir: Path = None,
    ):
        self.model_name = model_name or settings.api.clip_model
        self.device = device or settings.tagger.get_device()
        self.use_sam = use_sam if use_sam is not None else settings.tagger.use_sam
        self.cache_dir = cache_dir or settings.data.cache_dir

        self.cache_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initializing FashionTagger on {self.device}")

        # CLIP 모델 로드
        self._load_clip_model()

        # SAM 모델 (선택적)
        self.sam_extractor = None
        if self.use_sam:
            self._load_sam_model()

        # 텍스트 임베딩 캐시
        self._text_embeddings = {}

        logger.info("FashionTagger initialized successfully")

    def _load_clip_model(self):
        """CLIP 모델 로드"""
        perf = PerformanceLogger("clip_load")
        perf.start("model_loading")

        self.clip_model = CLIPModel.from_pretrained(self.model_name).to(self.device)
        self.clip_processor = CLIPProcessor.from_pretrained(self.model_name)

        perf.end("model_loading")

    def _load_sam_model(self):
        """SAM 모델 로드 (선택적)"""
        try:
            from segment_anything import sam_model_registry, SamAutomaticMaskGenerator

            checkpoint = Path(settings.tagger.sam_checkpoint)
            if not checkpoint.exists():
                logger.warning(f"SAM checkpoint not found: {checkpoint}")
                logger.info("Downloading SAM checkpoint...")
                import urllib.request
                url = "https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth"
                urllib.request.urlretrieve(url, checkpoint)

            sam = sam_model_registry["vit_b"](checkpoint=str(checkpoint))
            sam.to(self.device)

            self.sam_extractor = SamAutomaticMaskGenerator(
                sam,
                points_per_side=8,
                pred_iou_thresh=0.86,
                stability_score_thresh=0.90,
                crop_n_layers=0,
                min_mask_region_area=2000
            )
            logger.info("SAM model loaded successfully")

        except ImportError:
            logger.warning("segment-anything not installed. SAM disabled.")
            self.use_sam = False
        except Exception as e:
            logger.warning(f"Failed to load SAM: {e}")
            self.use_sam = False

    def _prepare_text_embeddings(self, category: str):
        """카테고리별 텍스트 임베딩 준비"""
        if category in self._text_embeddings:
            return self._text_embeddings[category]

        prompts = []
        meta = []  # (type, group, key)

        # 스타일 태그
        styles = CATEGORY_STYLES.get(category, {})
        for tag, aliases in styles.items():
            for alias in aliases:
                prompts.append(alias)
                meta.append(("style", "style", tag))

        # 속성 태그
        attributes = CATEGORY_ATTRIBUTES.get(category, {})
        for group, candidates in attributes.items():
            for candidate in candidates:
                prompts.append(candidate)
                meta.append(("attr", group, candidate))

        # 무드
        for mood in MOOD_DIMENSIONS:
            prompts.append(mood)
            meta.append(("mood", "mood", mood))

        # 임베딩 계산
        with torch.no_grad():
            text_inputs = self.clip_processor(
                text=prompts, return_tensors="pt", padding=True
            ).to(self.device)
            text_feats = self.clip_model.get_text_features(**text_inputs)
            text_feats = text_feats / text_feats.norm(dim=-1, keepdim=True)

        # 인덱스 맵 생성
        style_idx = {}
        attr_idx = {}
        mood_idx = {}

        for i, (ptype, group, key) in enumerate(meta):
            if ptype == "style":
                style_idx.setdefault(key, []).append(i)
            elif ptype == "attr":
                attr_idx.setdefault(group, {}).setdefault(key, []).append(i)
            elif ptype == "mood":
                mood_idx.setdefault(key, []).append(i)

        self._text_embeddings[category] = {
            "features": text_feats,
            "style_idx": style_idx,
            "attr_idx": attr_idx,
            "mood_idx": mood_idx,
        }

        return self._text_embeddings[category]

    def _extract_color(self, image: Image.Image) -> Tuple[str, Tuple[int, int, int]]:
        """이미지에서 주요 색상 추출"""
        # SAM 사용 시
        if self.use_sam and self.sam_extractor:
            try:
                rgb = self._extract_color_with_sam(image)
                if rgb:
                    return self._rgb_to_color_name(rgb), rgb
            except Exception as e:
                logger.debug(f"SAM color extraction failed: {e}")

        # Fallback: K-Means
        rgb = self._extract_color_kmeans(image)
        return self._rgb_to_color_name(rgb), rgb

    def _extract_color_kmeans(
        self, image: Image.Image, k: int = 3
    ) -> Tuple[int, int, int]:
        """K-Means 클러스터링으로 주요 색상 추출"""
        # 이미지 리사이즈
        img = image.copy()
        img.thumbnail((200, 200))
        arr = np.array(img.convert("RGB")).reshape(-1, 3).astype(float)

        # 샘플링
        if len(arr) > 20000:
            idx = np.random.choice(len(arr), 20000, replace=False)
            arr = arr[idx]

        # K-Means
        km = KMeans(n_clusters=k, n_init=5, random_state=42)
        km.fit(arr)

        # 가장 큰 클러스터의 중심
        labels = km.labels_
        counts = np.bincount(labels)
        dominant_idx = counts.argmax()
        center = km.cluster_centers_[dominant_idx]

        return tuple(int(x) for x in center)

    def _extract_color_with_sam(
        self, image: Image.Image
    ) -> Optional[Tuple[int, int, int]]:
        """SAM을 사용한 정밀 색상 추출"""
        # 배경이 단순하면 스킵
        if self._is_simple_background(image):
            return None

        # SAM 용 리사이즈
        max_side = settings.tagger.sam_max_side
        img = image.copy()
        w, h = img.size
        scale = max_side / max(w, h)
        if scale < 1.0:
            img = img.resize((int(w * scale), int(h * scale)), Image.BILINEAR)

        rgb_arr = np.array(img.convert("RGB"))
        H, W = rgb_arr.shape[:2]

        # 마스크 생성
        masks = self.sam_extractor.generate(rgb_arr)

        # 최적 마스크 선택
        best_mask = self._pick_best_mask(masks, H, W)
        if best_mask is None:
            return None

        # 마스크 영역에서 색상 추출
        ys, xs = np.where(best_mask > 0)
        if len(xs) < 600:
            return None

        pixels = rgb_arr[ys, xs]
        if len(pixels) > 25000:
            idx = np.random.choice(len(pixels), 25000, replace=False)
            pixels = pixels[idx]

        km = KMeans(n_clusters=3, n_init=5, random_state=42)
        km.fit(pixels)
        labels = km.labels_
        counts = np.bincount(labels)
        dominant = km.cluster_centers_[counts.argmax()]

        return tuple(int(x) for x in dominant)

    def _is_simple_background(
        self, image: Image.Image, threshold: int = 240
    ) -> bool:
        """배경이 단순(흰색)한지 확인"""
        arr = np.array(image.convert("RGB"))
        border = np.concatenate([
            arr[0, :, :], arr[-1, :, :],
            arr[:, 0, :], arr[:, -1, :]
        ], axis=0)
        return float(border.mean()) > threshold

    def _pick_best_mask(
        self, masks: List[Dict], H: int, W: int
    ) -> Optional[np.ndarray]:
        """최적 마스크 선택"""
        if not masks:
            return None

        img_cx, img_cy = W / 2.0, H / 2.0
        img_area = H * W
        best_mask, best_score = None, -1e9

        for m in masks:
            area = int(m["area"])
            if area < img_area * 0.05 or area > img_area * 0.80:
                continue

            x, y, w, h = m["bbox"]
            cx, cy = x + w / 2.0, y + h / 2.0

            dist = math.sqrt((cx - img_cx) ** 2 + (cy - img_cy) ** 2)
            max_dist = math.sqrt(img_cx ** 2 + img_cy ** 2)
            centrality = 1.0 - (dist / max_dist)

            area_score = math.sqrt(area / img_area)
            iou = float(m.get("predicted_iou", 0.0))
            score = 1.5 * centrality + 1.0 * area_score + 0.5 * iou

            if score > best_score:
                best_score = score
                best_mask = m["segmentation"].astype(np.uint8)

        return best_mask

    def _rgb_to_color_name(self, rgb: Tuple[int, int, int]) -> str:
        """RGB를 색상 이름으로 변환"""
        best_name, best_dist = None, float("inf")

        for name, ref in NAMED_COLORS.items():
            dist = sum((a - b) ** 2 for a, b in zip(rgb, ref))
            if dist < best_dist:
                best_dist = dist
                best_name = name

        return f"#{best_name}"

    def tag_image(
        self,
        image: Image.Image,
        category: str = "top",
    ) -> TaggingResult:
        """단일 이미지 태깅"""
        start_time = time.perf_counter()
        result = TaggingResult()

        try:
            # 텍스트 임베딩 준비
            text_data = self._prepare_text_embeddings(category)

            # 이미지 임베딩
            img_inputs = self.clip_processor(
                images=image, return_tensors="pt"
            ).to(self.device)

            with torch.no_grad():
                img_feats = self.clip_model.get_image_features(**img_inputs)
                img_feats = img_feats / img_feats.norm(dim=-1, keepdim=True)

                # 유사도 계산
                sims = (img_feats @ text_data["features"].T).squeeze().cpu().numpy()

            # 스타일 태그 추출
            threshold = settings.tagger.tag_threshold
            style_scores = []
            for tag, idxs in text_data["style_idx"].items():
                score = float(np.max(sims[idxs]))
                style_scores.append((tag, score))

            style_scores.sort(key=lambda x: x[1], reverse=True)
            result.style_tags = [
                t for t, s in style_scores
                if s >= threshold
            ][:settings.tagger.top_style_tags]

            # 속성 태그 추출
            attr_tags = []
            for group, kv in text_data["attr_idx"].items():
                for key, idxs in kv.items():
                    score = float(np.max(sims[idxs]))
                    if score >= threshold * 0.8:
                        attr_tags.append(f"{group}:{key}|{score:.3f}")

            result.attribute_tags = attr_tags[:8]

            # 무드 점수
            mood_scores = {}
            for mood, idxs in text_data["mood_idx"].items():
                score = float(np.max(sims[idxs]))
                mood_scores[mood] = round(score, 6)

            # 상위 무드만 선택
            sorted_moods = sorted(mood_scores.items(), key=lambda x: x[1], reverse=True)
            result.mood_scores = dict(sorted_moods[:settings.tagger.top_mood_tags])

            # 색상 추출
            color_name, rgb = self._extract_color(image)
            result.color_tag = color_name
            result.dominant_rgb = rgb

            result.model_used = self.model_name
            result.processing_time = time.perf_counter() - start_time

        except Exception as e:
            logger.error(f"Tagging failed: {e}")
            result.processing_time = time.perf_counter() - start_time

        return result

    def tag_batch(
        self,
        images: List[Image.Image],
        category: str = "top",
        batch_size: int = None,
    ) -> List[TaggingResult]:
        """배치 이미지 태깅"""
        batch_size = batch_size or settings.tagger.batch_size
        results = []

        for i in range(0, len(images), batch_size):
            batch = images[i:i + batch_size]
            batch_results = self._tag_batch_internal(batch, category)
            results.extend(batch_results)

        return results

    def _tag_batch_internal(
        self,
        images: List[Image.Image],
        category: str,
    ) -> List[TaggingResult]:
        """내부 배치 처리"""
        if not images:
            return []

        start_time = time.perf_counter()
        text_data = self._prepare_text_embeddings(category)

        # 배치 이미지 임베딩
        img_inputs = self.clip_processor(
            images=images, return_tensors="pt"
        ).to(self.device)

        with torch.no_grad():
            img_feats = self.clip_model.get_image_features(**img_inputs)
            img_feats = img_feats / img_feats.norm(dim=-1, keepdim=True)
            sims = (img_feats @ text_data["features"].T).cpu().numpy()

        results = []
        threshold = settings.tagger.tag_threshold

        for b in range(len(images)):
            result = TaggingResult()
            s = sims[b]

            # 스타일 태그
            style_scores = []
            for tag, idxs in text_data["style_idx"].items():
                score = float(np.max(s[idxs]))
                style_scores.append((tag, score))

            style_scores.sort(key=lambda x: x[1], reverse=True)
            result.style_tags = [
                t for t, sc in style_scores if sc >= threshold
            ][:settings.tagger.top_style_tags]

            # 속성 태그
            attr_tags = []
            for group, kv in text_data["attr_idx"].items():
                for key, idxs in kv.items():
                    score = float(np.max(s[idxs]))
                    if score >= threshold * 0.8:
                        attr_tags.append(f"{group}:{key}|{score:.3f}")
            result.attribute_tags = attr_tags[:8]

            # 무드
            mood_scores = {}
            for mood, idxs in text_data["mood_idx"].items():
                mood_scores[mood] = round(float(np.max(s[idxs])), 6)

            sorted_moods = sorted(mood_scores.items(), key=lambda x: x[1], reverse=True)
            result.mood_scores = dict(sorted_moods[:settings.tagger.top_mood_tags])

            # 색상
            color_name, rgb = self._extract_color(images[b])
            result.color_tag = color_name
            result.dominant_rgb = rgb

            result.model_used = self.model_name
            results.append(result)

        total_time = time.perf_counter() - start_time
        for r in results:
            r.processing_time = total_time / len(results)

        return results

    def download_and_tag(
        self,
        url: str,
        category: str = "top",
        timeout: int = 10,
    ) -> Optional[TaggingResult]:
        """URL에서 이미지 다운로드 후 태깅"""
        try:
            # 캐시 확인
            cache_path = self._get_cache_path(url)
            if cache_path.exists():
                image = Image.open(cache_path).convert("RGB")
            else:
                response = requests.get(
                    url, timeout=timeout,
                    headers={"User-Agent": "Mozilla/5.0"}
                )
                response.raise_for_status()
                image = Image.open(BytesIO(response.content)).convert("RGB")
                image.save(cache_path, format="JPEG", quality=90)

            return self.tag_image(image, category)

        except Exception as e:
            logger.warning(f"Failed to download/tag image: {e}")
            return None

    def _get_cache_path(self, url: str) -> Path:
        """URL에 대한 캐시 경로 생성"""
        hash_key = hashlib.md5(url.encode()).hexdigest()
        return self.cache_dir / f"{hash_key}.jpg"
