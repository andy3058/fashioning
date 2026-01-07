# fashion_tagger_local.py
# -*- coding: utf-8 -*-
"""
로컬 환경에서 실행 가능한 패션 아이템 태깅 스크립트
- SAM (Segment Anything Model) 기반 의류 세그멘테이션
- CLIP 기반 스타일/무드 분류
- 지원 카테고리: shoes, tops, pants, outer

사용법:
  python fashion_tagger_local.py --mode all
  python fashion_tagger_local.py --mode shoes
  python fashion_tagger_local.py --mode tops
  python fashion_tagger_local.py --mode pants
  python fashion_tagger_local.py --mode outer

  # 데이터 경로 지정
  python fashion_tagger_local.py --mode all --data-dir ./data
"""

import os
import sys
import json
import math
import time
import hashlib
import argparse
import re
from pathlib import Path
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import numpy as np
from PIL import Image
from tqdm import tqdm
from sklearn.cluster import KMeans

import torch
from transformers import CLIPProcessor, CLIPModel

# SAM은 선택적으로 로드
SAM_AVAILABLE = False
try:
    from segment_anything import sam_model_registry, SamAutomaticMaskGenerator
    SAM_AVAILABLE = True
except ImportError:
    print("[WARN] segment-anything not installed. SAM will be disabled.")
    print("  Install with: pip install git+https://github.com/facebookresearch/segment-anything.git")


# ==============================================================================
# 설정
# ==============================================================================
class Config:
    # 디바이스 설정
    DEVICE = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")

    # 배치 사이즈 (GPU에 따라 조정)
    BATCH_SIZE = 16 if DEVICE == "cuda" else (8 if DEVICE == "mps" else 1)

    # SAM 설정
    USE_SAM = SAM_AVAILABLE and DEVICE in ["cuda", "mps"]
    USE_SAM_WHEN_BG_COMPLEX = True
    BG_SIMPLE_THR = 240
    SAM_MAX_SIDE = 448
    SAM_MAX_SECONDS = 20
    KMEANS_K = 3

    # 다운로드 설정
    DOWNLOAD_WORKERS = 8
    DOWNLOAD_TIMEOUT = 25

    # 태깅 설정
    TAG_THRESHOLD = 0.26
    TOP_STYLE = 6
    TOP_ATTR_EACH_GROUP = 2
    TOP_MOOD = 6

    # 기타
    SKIP_EXISTING = True
    PRINT_PROGRESS_EVERY = 10


# ==============================================================================
# 색상 팔레트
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
# 카테고리별 스타일/태그 정의
# ==============================================================================

# ----- SHOES -----
SHOES_STYLE_ALIASES = {
    "#casual": ["casual", "daily", "basic", "simple"],
    "#street": ["street", "skate", "urban"],
    "#minimal": ["minimal", "clean", "neat"],
    "#sporty": ["sporty", "athletic", "training"],
    "#classic": ["classic", "formal"],
    "#vintage": ["vintage", "retro"],
    "#outdoor": ["outdoor", "hiking", "trail"],
    "#trendy": ["trendy", "fashionable"],
    "#luxury": ["luxury", "premium"],
    "#technical": ["techwear", "technical", "utility"],
    "#chunky": ["chunky", "thick sole"],
    "#sleek": ["sleek", "slim", "low profile"],
    "#monochrome": ["monochrome", "all black", "all white"],
    "#colorblock": ["color block", "multi color"],
    "#earthtone": ["earth tone", "khaki", "beige", "olive"],
    "#bold": ["bold", "striking"],
    "#laceless": ["laceless", "slip-on"],
    "#platform": ["platform"],
    "#hightop": ["high top"],
    "#lowtop": ["low top"],
    "#mesh": ["mesh", "breathable"],
    "#leather": ["leather"],
    "#suede": ["suede"],
    "#canvas": ["canvas"],
    "#knit": ["knit"],
    "#waterproof": ["waterproof", "gore-tex"],
    "#winter": ["winter", "insulated"],
    "#summer": ["summer", "sandal"],
    "#point": ["unique", "highlight"],
    "#modern": ["modern"]
}

SHOES_TAG_CANDIDATES = {
    "material": ["leather", "suede", "canvas", "mesh", "knit", "synthetic"],
    "shape": ["low top", "high top", "slip on", "boots", "sandal"],
    "detail": ["logo", "plain", "pattern", "strap"]
}

SHOES_MOOD_LIST = [
    "clean", "sleek", "sporty", "rugged", "bold", "soft", "minimal", "vintage", "modern", "futuristic",
    "luxury", "casual", "street", "athletic", "outdoor", "lightweight", "chunky", "technical", "airy",
    "sturdy", "aggressive", "neutral", "playful", "refined", "urban", "classic", "edgy", "subtle", "relaxed"
]

# ----- TOPS -----
TOPS_STYLE_ALIASES = {
    "#casual": ["casual", "daily look", "comfortable", "basic style"],
    "#minimal": ["minimal", "clean aesthetic", "simple", "neat"],
    "#modern": ["modern", "contemporary", "sleek", "urban basic"],
    "#street": ["streetwear", "hypebeast", "graffiti style", "hiphop"],
    "#grunge": ["grunge", "distressed", "rock chic", "punk", "dark wear"],
    "#y2k": ["y2k fashion", "2000s style", "retro futuristic", "cyber"],
    "#gorpcore": ["gorpcore", "outdoor fashion", "camping style", "functional wear"],
    "#techwear": ["techwear", "technical", "futuristic", "utility"],
    "#cityboy": ["city boy", "japanese casual", "oversized clean", "amekaji"],
    "#workwear": ["workwear", "rugged", "carpenter style", "industrial"],
    "#classic": ["classic", "traditional", "timeless"],
    "#business_casual": ["business casual", "smart casual", "office wear", "sophisticated"],
    "#preppy": ["preppy", "ivy league", "academy look", "traditional"],
    "#old_money": ["old money aesthetic", "luxury quiet", "refined", "elegant"],
    "#sporty": ["sporty", "athleisure", "gym wear", "performance"],
    "#cozy": ["cozy", "loungewear", "pajama style", "relaxed home"],
    "#vintage": ["vintage", "retro", "faded", "nostalgic"],
    "#boho": ["bohemian", "ethnic pattern", "hippie", "natural dye"],
    "#resort": ["resort wear", "vacation", "summer vibe", "tropical"],
    "#bold": ["bold pattern", "vivid color", "striking", "eye catching"],
    "#avant_garde": ["avant-garde", "unique silhouette", "artistic", "deconstructive"]
}

TOPS_TAG_CANDIDATES = {
    "fit": ["slim fit", "regular fit", "oversized", "boxy fit", "cropped"],
    "neckline": ["crew neck", "v-neck", "turtle neck", "mock neck", "hoodie"],
    "sleeve": ["short sleeve", "long sleeve", "sleeveless", "raglan"],
    "material": ["cotton", "knit", "fleece", "denim", "linen", "synthetic"],
    "detail": ["logo", "graphic print", "stripe", "plain", "pocket"]
}

TOPS_MOOD_LIST = [
    "clean", "comfortable", "rugged", "soft", "minimal", "vintage", "modern",
    "formal", "casual", "street", "athletic", "outdoor", "relaxed", "urban",
    "classic", "edgy", "sophisticated", "loose", "structured", "warm", "cool",
    "romantic", "luxurious", "active"
]

# ----- PANTS -----
PANTS_STYLE_ALIASES = {
    "#casual": ["casual", "daily look", "comfortable", "basic style"],
    "#minimal": ["minimal", "clean aesthetic", "simple", "neat"],
    "#modern": ["modern", "contemporary", "sleek", "urban basic"],
    "#street": ["streetwear", "hypebeast", "graffiti style", "hiphop"],
    "#grunge": ["grunge", "distressed", "rock chic", "punk", "dark wear"],
    "#y2k": ["y2k fashion", "2000s style", "retro futuristic", "cyber"],
    "#gorpcore": ["gorpcore", "outdoor fashion", "camping style", "functional wear"],
    "#techwear": ["techwear", "technical", "futuristic", "utility"],
    "#cityboy": ["city boy", "japanese casual", "oversized clean", "amekaji"],
    "#workwear": ["workwear", "rugged", "carpenter style", "industrial"],
    "#classic": ["classic", "traditional", "timeless"],
    "#business_casual": ["business casual", "smart casual", "office wear", "sophisticated"],
    "#preppy": ["preppy", "ivy league", "academy look", "traditional"],
    "#old_money": ["old money aesthetic", "luxury quiet", "refined", "elegant"],
    "#sporty": ["sporty", "athleisure", "gym wear", "performance"],
    "#cozy": ["cozy", "loungewear", "pajama style", "relaxed home"],
    "#vintage": ["vintage", "retro", "faded", "nostalgic"],
    "#boho": ["bohemian", "ethnic pattern", "hippie", "natural dye"],
    "#resort": ["resort wear", "vacation", "summer vibe", "tropical"],
    "#chunky": ["heavy weight", "bulky", "sturdy fabric"],
    "#airy": ["airy", "lightweight", "flowy", "breezy"],
    "#bold": ["bold pattern", "vivid color", "striking", "eye catching"],
    "#avant_garde": ["avant-garde", "unique silhouette", "artistic", "deconstructive"]
}

PANTS_TAG_CANDIDATES = {
    "fit": ["skinny fit", "slim fit", "straight fit", "wide fit", "tapered fit", "loose fit", "bootcut", "oversized", "balloon fit"],
    "length": ["shorts", "knee length", "ankle length", "cropped", "full length", "floor length"],
    "texture": ["denim texture", "smooth cotton", "shiny nylon", "soft knit", "rough canvas", "fuzzy fleece", "corduroy rib"],
    "detail": ["distressed", "pleated", "cargo pockets", "drawstring", "belted", "pin tuck", "side stripe", "raw hem"]
}

PANTS_MOOD_LIST = [
    "clean", "comfortable", "rugged", "soft", "minimal", "vintage", "modern",
    "formal", "casual", "street", "athletic", "outdoor", "relaxed", "urban",
    "classic", "edgy", "sophisticated", "loose", "structured", "warm", "cool",
    "romantic", "luxurious", "active"
]

# ----- OUTER -----
OUTER_STYLE_TAGS = {
    "#minimal": ["minimal style", "clean outfit", "simple look"],
    "#street": ["streetwear", "urban street style", "hip hop fashion"],
    "#classic": ["classic style", "smart casual", "formal outfit"],
    "#workwear": ["workwear", "utility outfit", "military inspired"],
    "#sporty": ["sporty", "athleisure", "activewear style"],
    "#gorpcore": ["gorpcore", "outdoor technical", "hiking style"],
    "#cozy": ["cozy", "loungewear", "comfortable casual"],
}

OUTER_ATTR_TAGS = {
    "fit": {
        "slim fit": ["slim fit", "tight fit", "fitted silhouette"],
        "regular": ["regular fit", "standard fit"],
        "oversized": ["oversized fit", "boxy fit", "relaxed oversized"],
    },
    "length": {
        "short": ["short length jacket", "cropped jacket"],
        "regular": ["regular length jacket"],
        "long": ["long coat", "long padding", "long length outerwear"],
    },
    "texture": {
        "smooth cotton": ["smooth cotton", "cotton twill"],
        "fuzzy fleece": ["fuzzy fleece", "boa fleece", "teddy fleece"],
        "leather": ["leather texture", "genuine leather", "fake leather"],
        "nylon": ["nylon shell", "technical nylon", "windbreaker nylon"],
        "wool": ["wool coat", "wool texture", "felt wool"],
    },
    "detail": {
        "hooded": ["hooded jacket", "with hood"],
        "zip-up": ["zip up jacket", "full zip"],
        "buttons": ["button closure", "buttons front"],
        "pockets": ["cargo pockets", "utility pockets", "multiple pockets"],
        "quilted": ["quilted", "puffer baffle", "down quilting"],
        "collar": ["high collar", "stand collar"],
    }
}

OUTER_MOOD_DIMENSIONS = {
    "structured": ["structured", "tailored", "sharp silhouette"],
    "comfortable": ["comfortable", "easy to wear", "relaxed comfort"],
    "minimal": ["minimal", "clean", "simple"],
    "athletic": ["athletic", "sporty", "active"],
    "modern": ["modern", "trendy", "contemporary"],
    "warm": ["warm", "winter warm", "cozy warm"],
    "outdoor": ["outdoor", "technical", "gorpcore"],
    "luxury": ["luxury", "premium", "high-end"],
}


# ==============================================================================
# 유틸리티 함수
# ==============================================================================

def _dist(a, b):
    return (a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2


def rgb_to_color_tag(rgb):
    """RGB 튜플을 가장 가까운 색상 이름 태그로 변환"""
    if rgb is None:
        return None
    best_name, best_d = None, 1e18
    for name, ref in NAMED_COLORS.items():
        d = _dist(rgb, ref)
        if d < best_d:
            best_d = d
            best_name = name
    return f"#{best_name}"


def find_image_url(item: dict):
    """아이템에서 이미지 URL 찾기"""
    for k in ["image_url", "image", "img_url", "img", "thumbnail_url", "thumbnail"]:
        v = item.get(k)
        if isinstance(v, str) and v.startswith("http"):
            return v
    for k in ["images", "image_list", "imgs", "thumbnails"]:
        v = item.get(k)
        if isinstance(v, list) and len(v) > 0:
            first = v[0]
            if isinstance(first, str) and first.startswith("http"):
                return first
            if isinstance(first, dict):
                for kk in ["url", "src", "image", "image_url"]:
                    vv = first.get(kk)
                    if isinstance(vv, str) and vv.startswith("http"):
                        return vv
    return None


def url_to_cache_path(url: str, cache_dir: Path) -> Path:
    """URL을 캐시 파일 경로로 변환"""
    h = hashlib.md5(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{h}.jpg"


def download_image_cached(url: str, cache_dir: Path, timeout=25):
    """이미지 다운로드 (캐시 사용)"""
    p = url_to_cache_path(url, cache_dir)
    if p.exists() and p.stat().st_size > 1000:
        return p
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        img = Image.open(BytesIO(r.content)).convert("RGB")
        img.save(p, format="JPEG", quality=90)
        return p
    except Exception:
        return None


def load_pil(path: Path):
    """PIL 이미지 로드"""
    try:
        return Image.open(path).convert("RGB")
    except Exception:
        return None


def dominant_color_fallback(pil_img: Image.Image, k=3):
    """KMeans를 사용한 주요 색상 추출 (fallback)"""
    arr = np.array(pil_img.convert("RGB"))
    sample = arr.reshape(-1, 3)
    if sample.shape[0] > 20000:
        idx = np.random.choice(sample.shape[0], 20000, replace=False)
        sample = sample[idx]
    km = KMeans(n_clusters=k, n_init=5, random_state=42)
    km.fit(sample)
    centers = km.cluster_centers_
    labels = km.labels_
    counts = np.bincount(labels)
    dom = centers[np.argmax(counts)]
    return tuple(int(x) for x in dom)


def background_is_simple(pil_img: Image.Image, thr=240) -> bool:
    """배경이 단순(흰색)한지 확인"""
    arr = np.array(pil_img.convert("RGB"))
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    return float(border.mean()) > thr


def resize_for_sam(pil_img: Image.Image, max_side=448) -> Image.Image:
    """SAM용 이미지 리사이즈"""
    w, h = pil_img.size
    scale = max_side / max(w, h)
    if scale >= 1.0:
        return pil_img
    return pil_img.resize((int(w * scale), int(h * scale)), Image.BILINEAR)


# ==============================================================================
# SAM 기반 색상 추출
# ==============================================================================
class SAMColorExtractor:
    def __init__(self, device, sam_checkpoint=None):
        self.device = device
        self.sam = None
        self.mask_generator = None

        if SAM_AVAILABLE and device in ["cuda", "mps"]:
            if sam_checkpoint is None:
                sam_checkpoint = Path("sam_vit_b_01ec64.pth")

            if not sam_checkpoint.exists():
                print(f"[INFO] Downloading SAM checkpoint to {sam_checkpoint}...")
                import urllib.request
                url = "https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth"
                urllib.request.urlretrieve(url, sam_checkpoint)

            self.sam = sam_model_registry["vit_b"](checkpoint=str(sam_checkpoint))
            self.sam.to(device)

            self.mask_generator = SamAutomaticMaskGenerator(
                self.sam,
                points_per_side=8,
                pred_iou_thresh=0.86,
                stability_score_thresh=0.90,
                crop_n_layers=0,
                min_mask_region_area=2000
            )
            print(f"[INFO] SAM loaded on {device}")

    def _pick_best_mask(self, masks, H, W):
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

    def _dominant_color_from_mask(self, rgb_img: np.ndarray, mask: np.ndarray, k=3):
        ys, xs = np.where(mask > 0)
        if len(xs) < 600:
            return None
        pixels = rgb_img[ys, xs]
        if pixels.shape[0] > 25000:
            idx = np.random.choice(pixels.shape[0], 25000, replace=False)
            pixels = pixels[idx]
        km = KMeans(n_clusters=k, n_init=5, random_state=42)
        km.fit(pixels)
        centers = km.cluster_centers_
        labels = km.labels_
        counts = np.bincount(labels)
        dom = centers[np.argmax(counts)]
        return tuple(int(x) for x in dom)

    def extract_color(self, pil_img: Image.Image, k=3):
        """SAM을 사용하여 주요 색상 추출"""
        if self.mask_generator is None:
            return dominant_color_fallback(pil_img, k)

        try:
            # 배경이 단순하면 SAM 스킵
            if Config.USE_SAM_WHEN_BG_COMPLEX and background_is_simple(pil_img, Config.BG_SIMPLE_THR):
                return dominant_color_fallback(pil_img, k)

            t0 = time.time()
            pil_sam = resize_for_sam(pil_img, Config.SAM_MAX_SIDE)
            rgb = np.array(pil_sam.convert("RGB"))
            H, W = rgb.shape[:2]

            masks = self.mask_generator.generate(rgb)
            best_mask = self._pick_best_mask(masks, H, W)

            dt = time.time() - t0
            if best_mask is None or dt > Config.SAM_MAX_SECONDS:
                return dominant_color_fallback(pil_img, k)

            dom = self._dominant_color_from_mask(rgb, best_mask, k)
            if dom is None:
                return dominant_color_fallback(pil_img, k)

            return dom

        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                if self.device == "cuda":
                    torch.cuda.empty_cache()
            return dominant_color_fallback(pil_img, k)
        except Exception:
            return dominant_color_fallback(pil_img, k)


# ==============================================================================
# CLIP 기반 태거
# ==============================================================================
class FashionTagger:
    def __init__(self, device):
        self.device = device
        print(f"[INFO] Loading CLIP model on {device}...")
        self.model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(device)
        self.processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        print("[INFO] CLIP model loaded")

        self.text_features = {}
        self.category_configs = {}

    def setup_category(self, category: str, style_aliases: dict, tag_candidates: dict, mood_list: list):
        """카테고리별 설정 초기화"""
        # 모든 프롬프트 수집
        all_prompts = []
        prompt_meta = []  # (type, group, key)

        # 스타일 태그
        for tag, aliases in style_aliases.items():
            for alias in aliases:
                all_prompts.append(alias)
                prompt_meta.append(("style", "style", tag))

        # 속성 태그
        for group, candidates in tag_candidates.items():
            for candidate in candidates:
                all_prompts.append(candidate)
                prompt_meta.append(("attr", group, candidate))

        # 무드
        for mood in mood_list:
            all_prompts.append(mood)
            prompt_meta.append(("mood", "mood", mood))

        # 텍스트 임베딩 계산
        with torch.no_grad():
            text_inputs = self.processor(text=all_prompts, return_tensors="pt", padding=True).to(self.device)
            text_feats = self.model.get_text_features(**text_inputs)
            text_feats = text_feats / text_feats.norm(dim=-1, keepdim=True)

        # 인덱스 맵 생성
        style_idx = {}
        attr_idx = {}
        mood_idx = {}

        for i, (ptype, group, key) in enumerate(prompt_meta):
            if ptype == "style":
                style_idx.setdefault(key, []).append(i)
            elif ptype == "attr":
                attr_idx.setdefault(group, {}).setdefault(key, []).append(i)
            elif ptype == "mood":
                mood_idx.setdefault(key, []).append(i)

        self.text_features[category] = text_feats
        self.category_configs[category] = {
            "style_idx": style_idx,
            "attr_idx": attr_idx,
            "mood_idx": mood_idx,
        }

    def setup_outer_category(self):
        """OUTER 카테고리 특별 설정 (다른 구조)"""
        all_prompts = []
        prompt_meta = []

        # 스타일 태그
        for tag, prompts in OUTER_STYLE_TAGS.items():
            for p in prompts:
                all_prompts.append(p)
                prompt_meta.append(("style", "style", tag))

        # 속성 태그
        for group, kv in OUTER_ATTR_TAGS.items():
            for key, prompts in kv.items():
                for p in prompts:
                    all_prompts.append(p)
                    prompt_meta.append(("attr", group, key))

        # 무드
        for mood, prompts in OUTER_MOOD_DIMENSIONS.items():
            for p in prompts:
                all_prompts.append(p)
                prompt_meta.append(("mood", "mood", mood))

        with torch.no_grad():
            text_inputs = self.processor(text=all_prompts, return_tensors="pt", padding=True).to(self.device)
            text_feats = self.model.get_text_features(**text_inputs)
            text_feats = text_feats / text_feats.norm(dim=-1, keepdim=True)

        style_idx = {}
        attr_idx = {}
        mood_idx = {}

        for i, (ptype, group, key) in enumerate(prompt_meta):
            if ptype == "style":
                style_idx.setdefault(key, []).append(i)
            elif ptype == "attr":
                attr_idx.setdefault(group, {}).setdefault(key, []).append(i)
            elif ptype == "mood":
                mood_idx.setdefault(key, []).append(i)

        self.text_features["outer"] = text_feats
        self.category_configs["outer"] = {
            "style_idx": style_idx,
            "attr_idx": attr_idx,
            "mood_idx": mood_idx,
            "is_outer": True,
        }

    def infer_batch(self, pil_images: list, category: str):
        """배치 추론"""
        if not pil_images or category not in self.text_features:
            return []

        text_feats = self.text_features[category]
        config = self.category_configs[category]

        img_inputs = self.processor(images=pil_images, return_tensors="pt").to(self.device)

        with torch.no_grad():
            img_feats = self.model.get_image_features(**img_inputs)
            img_feats = img_feats / img_feats.norm(dim=-1, keepdim=True)
            sims = img_feats @ text_feats.T
            sims = sims.detach().float().cpu().numpy()

        outputs = []
        for b in range(sims.shape[0]):
            s = sims[b]

            # 스타일 태그
            style_tags = []
            for tag, idxs in config["style_idx"].items():
                sc = float(np.max(s[idxs]))
                style_tags.append((tag, sc))
            style_tags.sort(key=lambda x: x[1], reverse=True)
            style_picked = [(t, sc) for t, sc in style_tags if sc >= Config.TAG_THRESHOLD][:Config.TOP_STYLE]

            # 속성 태그
            attr_tags = []
            is_outer = config.get("is_outer", False)

            for group, kv in config["attr_idx"].items():
                if isinstance(kv, dict):
                    # outer 형식
                    cand = []
                    for key, idxs in kv.items():
                        sc = float(np.max(s[idxs]))
                        cand.append((key, sc))
                    cand.sort(key=lambda x: x[1], reverse=True)
                    for key, sc in cand[:Config.TOP_ATTR_EACH_GROUP]:
                        attr_tags.append(f"{group}:{key}|{sc:.3f}")
                else:
                    # shoes/tops/pants 형식
                    for key, idxs in kv.items():
                        sc = float(np.max(s[idxs]))
                        if sc >= Config.TAG_THRESHOLD * 0.8:
                            attr_tags.append(f"{group}:{key}|{sc:.3f}")

            # 무드 점수
            mood_scores = {}
            for mood, idxs in config["mood_idx"].items():
                sc = float(np.max(s[idxs]))
                mood_scores[mood] = round(sc, 6)

            # 상위 무드만 선택
            mood_sorted = sorted(mood_scores.items(), key=lambda x: x[1], reverse=True)
            mood_scores = dict(mood_sorted[:Config.TOP_MOOD])

            outputs.append({
                "style_tags": [t for t, _ in style_picked],
                "attr_tags": attr_tags[:8],  # 최대 8개
                "mood_scores": mood_scores,
            })

        return outputs


# ==============================================================================
# 메인 프로세서
# ==============================================================================
class FashionProcessor:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.cache_dir = data_dir / "tmp_images_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        print(f"[CONFIG] Device: {Config.DEVICE}")
        print(f"[CONFIG] Batch Size: {Config.BATCH_SIZE}")
        print(f"[CONFIG] SAM Available: {SAM_AVAILABLE}")
        print(f"[CONFIG] USE_SAM: {Config.USE_SAM}")

        # SAM 색상 추출기
        self.sam_extractor = SAMColorExtractor(
            Config.DEVICE,
            sam_checkpoint=data_dir / "sam_vit_b_01ec64.pth"
        )

        # CLIP 태거
        self.tagger = FashionTagger(Config.DEVICE)

        # 카테고리 설정
        self._setup_categories()

    def _setup_categories(self):
        """모든 카테고리 설정 초기화"""
        self.tagger.setup_category("shoes", SHOES_STYLE_ALIASES, SHOES_TAG_CANDIDATES, SHOES_MOOD_LIST)
        self.tagger.setup_category("tops", TOPS_STYLE_ALIASES, TOPS_TAG_CANDIDATES, TOPS_MOOD_LIST)
        self.tagger.setup_category("pants", PANTS_STYLE_ALIASES, PANTS_TAG_CANDIDATES, PANTS_MOOD_LIST)
        self.tagger.setup_outer_category()

    def process_category(self, category: str, input_dir: Path, category2_from_filename: bool = False):
        """카테고리 처리"""
        if not input_dir.exists():
            print(f"[WARN] Directory not found: {input_dir}")
            return

        json_files = sorted(input_dir.glob("*.json"))
        # 이미 처리된 파일 제외
        json_files = [f for f in json_files if "_tagged_by_image" not in f.name]

        if not json_files:
            print(f"[WARN] No JSON files found in {input_dir}")
            return

        print(f"\n[{category.upper()}] Found {len(json_files)} files in {input_dir}")

        for jf in json_files:
            out_path = jf.with_name(jf.stem + "_tagged_by_image.json")

            if Config.SKIP_EXISTING and out_path.exists() and out_path.stat().st_size > 200:
                print(f"  [SKIP] {out_path.name} already exists")
                continue

            self._process_file(jf, out_path, category, category2_from_filename)

    def _process_file(self, input_path: Path, output_path: Path, category: str, category2_from_filename: bool):
        """단일 파일 처리"""
        print(f"\n  [FILE] {input_path.name}")

        try:
            data = json.loads(input_path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"    [ERROR] Failed to read: {e}")
            return

        if not isinstance(data, list):
            print(f"    [SKIP] Not a list")
            return

        # category2 추출
        if category2_from_filename:
            category2 = input_path.stem.replace(f"musinsa_{category}_", "").replace("musinsa_", "")
        else:
            category2 = ""

        # 이미지 URL 수집
        urls, idx_map = [], []
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            u = find_image_url(item)
            if u:
                urls.append(u)
                idx_map.append(i)

        print(f"    Images: {len(urls)}")

        # 다운로드
        path_map = [None] * len(urls)
        with ThreadPoolExecutor(max_workers=Config.DOWNLOAD_WORKERS) as ex:
            futures = {ex.submit(download_image_cached, urls[k], self.cache_dir, Config.DOWNLOAD_TIMEOUT): k for k in range(len(urls))}
            for fut in tqdm(as_completed(futures), total=len(futures), desc="    Download"):
                k = futures[fut]
                path_map[k] = fut.result()

        # 배치 처리
        result_by_index = {}
        batch_imgs = []
        batch_keys = []

        def flush_batch():
            if not batch_imgs:
                return

            clip_outs = self.tagger.infer_batch(batch_imgs, category)

            for j in range(len(batch_imgs)):
                data_idx = batch_keys[j]
                pil_img = batch_imgs[j]
                item = data[data_idx]

                # 색상 추출
                dom_rgb = self.sam_extractor.extract_color(pil_img, Config.KMEANS_K)
                color_tag = rgb_to_color_tag(dom_rgb)

                # 태그 병합
                base_tags = item.get("tags", [])
                if not isinstance(base_tags, list):
                    base_tags = []

                merged_tags = list(base_tags)
                merged_tags.extend(clip_outs[j]["style_tags"])
                merged_tags.extend(clip_outs[j]["attr_tags"])

                # 중복 제거
                seen = set()
                dedup_tags = []
                for t in merged_tags:
                    if isinstance(t, str) and t not in seen:
                        seen.add(t)
                        dedup_tags.append(t)

                out = dict(item)
                out["category1"] = out.get("category1", category)
                if category2:
                    out["category2"] = out.get("category2", category2)
                out["tags"] = dedup_tags
                out["color"] = color_tag
                out["mood_scores"] = clip_outs[j]["mood_scores"]

                result_by_index[data_idx] = out

            batch_imgs.clear()
            batch_keys.clear()

        for k in tqdm(range(len(urls)), desc="    Inference"):
            p = path_map[k]
            if p is None:
                continue

            pil = load_pil(p)
            if pil is None:
                continue

            batch_imgs.append(pil)
            batch_keys.append(idx_map[k])

            if len(batch_imgs) >= Config.BATCH_SIZE:
                flush_batch()

        flush_batch()

        # 저장
        tagged = []
        for i, item in enumerate(data):
            if i in result_by_index:
                tagged.append(result_by_index[i])
            elif isinstance(item, dict):
                out = dict(item)
                out["category1"] = out.get("category1", category)
                if category2:
                    out["category2"] = out.get("category2", category2)
                out["tags"] = out.get("tags", []) if isinstance(out.get("tags"), list) else []
                out["color"] = None
                out["mood_scores"] = {}
                tagged.append(out)

        output_path.write_text(json.dumps(tagged, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"    [SAVED] {output_path.name} ({len(tagged)} items)")


# ==============================================================================
# CLI
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="Fashion Item Tagger (Local Version)")
    parser.add_argument("--mode", choices=["shoes", "tops", "pants", "outer", "all"], default="all",
                        help="Category to process")
    parser.add_argument("--data-dir", type=str, default="./data",
                        help="Base data directory")
    parser.add_argument("--skip-existing", action="store_true", default=True,
                        help="Skip already processed files")
    parser.add_argument("--no-skip", action="store_true",
                        help="Process all files even if already tagged")
    args = parser.parse_args()

    if args.no_skip:
        Config.SKIP_EXISTING = False

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    processor = FashionProcessor(data_dir)

    categories_to_process = []
    if args.mode == "all":
        categories_to_process = ["shoes", "tops", "pants", "outer"]
    else:
        categories_to_process = [args.mode]

    for cat in categories_to_process:
        if cat == "shoes":
            processor.process_category("shoes", data_dir / "data_shoes", category2_from_filename=True)
        elif cat == "tops":
            processor.process_category("tops", data_dir / "tops", category2_from_filename=True)
        elif cat == "pants":
            processor.process_category("pants", data_dir / "pants", category2_from_filename=True)
        elif cat == "outer":
            processor.process_category("outer", data_dir / "outer", category2_from_filename=True)

    print("\n[ALL DONE]")


if __name__ == "__main__":
    main()
