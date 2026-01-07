# musinsa_crawler_local.py
# -*- coding: utf-8 -*-
"""
무신사 크롤러 - 로컬 환경 버전
- Google Colab 의존성 제거
- 로컬 파일 시스템 사용

사용법:
  python musinsa_crawler_local.py --mode all
  python musinsa_crawler_local.py --mode shoes
  python musinsa_crawler_local.py --mode tops
  python musinsa_crawler_local.py --mode pants
  python musinsa_crawler_local.py --mode outer

  # 저장 경로 지정
  python musinsa_crawler_local.py --mode all --output-dir ./data

  # 카테고리당 아이템 수 지정
  python musinsa_crawler_local.py --mode shoes --items-per-category 200
"""

import re
import json
import time
import unicodedata
import argparse
import os
from pathlib import Path
from urllib.parse import urljoin
from tqdm import tqdm

# Selenium imports
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Optional chromedriver helper
try:
    import chromedriver_autoinstaller
    CHROMEDRIVER_AUTO = True
except ImportError:
    CHROMEDRIVER_AUTO = False
    print("[INFO] chromedriver-autoinstaller not found. Using system chromedriver.")


# ==============================================================================
# 설정
# ==============================================================================
class Config:
    # 기본 출력 디렉토리
    OUTPUT_DIR = Path("./data")

    # 카테고리당 최대 아이템 수
    TARGET_PER_CATEGORY = 100

    # 크롤링 설정
    SCROLL_PAUSE = 0.8
    WAIT_TIMEOUT = 20
    STABLE_LIMIT = 5
    WINDOW_SIZE = "1280,2200"

    # 헤드리스 모드
    HEADLESS = True


# ==============================================================================
# 카테고리 정의
# ==============================================================================

# 신발 카테고리
SHOES_CATEGORIES = {
    "sneakers": "https://www.musinsa.com/category/103004?gf=A",
    "boots_worker": "https://www.musinsa.com/category/103002?gf=A",
    "dress_shoes": "https://www.musinsa.com/category/103001?gf=A",
    "sports": "https://www.musinsa.com/category/103005?gf=A",
    "padding_fur": "https://www.musinsa.com/category/103007?gf=A",
    "sandal_slipper": "https://www.musinsa.com/category/103003?gf=A"
}

# 상의 카테고리
TOPS_CATEGORIES = {
    "knit_sweater": ("니트/스웨터", "https://www.musinsa.com/category/001006?gf=A"),
    "sweatshirt": ("맨투맨/스웨트", "https://www.musinsa.com/category/001005?gf=A"),
    "long_sleeve_tee": ("긴소매 티셔츠", "https://www.musinsa.com/category/001010?gf=A"),
    "hoodie": ("후드 티셔츠", "https://www.musinsa.com/category/001004?gf=A"),
    "shirts_blouse": ("셔츠/블라우스", "https://www.musinsa.com/category/001002?gf=A"),
    "short_sleeve_tee": ("반소매 티셔츠", "https://www.musinsa.com/category/001001?gf=A"),
    "pique_collar_tee": ("피케/카라 티셔츠", "https://www.musinsa.com/category/001003?gf=A"),
    "other_tops": ("기타 상의", "https://www.musinsa.com/category/001008?gf=A"),
    "sleeveless_tee": ("민소매 티셔츠", "https://www.musinsa.com/category/001011?gf=A"),
}

# 하의 카테고리
PANTS_CATEGORIES = {
    "training_jogger": ("트레이닝/조거팬츠", "https://www.musinsa.com/category/003004?gf=A"),
    "cotton_pants": ("코튼팬츠", "https://www.musinsa.com/category/003007?gf=A"),
    "denim_pants": ("데님팬츠", "https://www.musinsa.com/category/003002?gf=A"),
    "slacks": ("슬랙스", "https://www.musinsa.com/category/003008?gf=A"),
    "others": ("기타", "https://www.musinsa.com/category/003006?gf=A"),
    "shorts": ("숏팬츠", "https://www.musinsa.com/category/003009?gf=A"),
    "jumpsuit_overall": ("점프슈트/오버롤", "https://www.musinsa.com/category/003010?gf=A"),
    "leggings": ("레깅스", "https://www.musinsa.com/category/003005?gf=A"),
}

# 아우터 카테고리
OUTER_CATEGORIES = {
    "short_padding_heavy_outer": ("숏패딩/헤비 아우터", "https://www.musinsa.com/category/002012?gf=A"),
    "mustang_fur": ("무스탕/퍼", "https://www.musinsa.com/category/002025?gf=A"),
    "winter_single_coat": ("겨울 싱글 코트", "https://www.musinsa.com/category/002007?gf=A"),
    "light_padding": ("경량 패딩", "https://www.musinsa.com/category/002027?gf=A"),
    "hunting_jacket": ("헌팅 재킷", "https://www.musinsa.com/category/002014?gf=A"),
    "long_padding": ("롱패딩", "https://www.musinsa.com/category/002013?gf=A"),
    "winter_double_coat": ("겨울 더블 코트", "https://www.musinsa.com/category/002024?gf=A"),
    "blouson": ("블루종", "https://www.musinsa.com/category/002001?gf=A"),
    "fleece": ("플리스", "https://www.musinsa.com/category/002023?gf=A"),
    "leather_jacket": ("레더 재킷", "https://www.musinsa.com/category/002002?gf=A"),
    "suit_blazer": ("슈트 블레이져 재킷", "https://www.musinsa.com/category/002003?gf=A"),
    "anorak": ("아노락 재킷", "https://www.musinsa.com/category/002019?gf=A"),
    "hood_zipup": ("후드집업", "https://www.musinsa.com/category/002022?gf=A"),
    "nylon_jacket": ("나일론 재킷", "https://www.musinsa.com/category/002004?gf=A"),
    "vest": ("베스트", "https://www.musinsa.com/category/002021?gf=A"),
    "cardigan": ("가디건", "https://www.musinsa.com/category/002020?gf=A"),
}

# CSS 셀렉터 정의
DETAIL_PRICE_SELECTOR = (
    ".Price__PriceTotalWrap-sc-1hw5bl8-0 .Price__PriceWrap-sc-1hw5bl8-1 "
    ".Price__PriceTitle-sc-1hw5bl8-2 .Price__DiscountWrap-sc-1hw5bl8-3 "
    ".text-body_13px_reg.line-through.text-gray-500.font-pretendard"
)
DETAIL_GENDER_SELECTOR = (
    "[data-index='0'] .ContentsLayout__Wrap-sc-1bn3xag-0 "
    ".ContentsLayout__Inner-sc-1bn3xag-1 .ContentsLayout__InnerBox-sc-1bn3xag-2 "
    ".Layout__Wrap-sc-2ll6b5-0 .Layout__Box-sc-2ll6b5-1.iPbPVQ"
)
DETAIL_CATEGORY_SELECTOR = (
    ".FixedArea__Container-sc-1puoja0-0 .FixedArea__Inner-sc-1puoja0-1 "
    ".Category__Wrap-sc-1prswe3-1.gKHTNb .Category__CategoryList-sc-1prswe3-2.jckqWX"
)
DETAIL_TAG_SELECTOR = (
    "ul.ProductTags__List-sc-1eb70kd-1.fQBZny li.ProductTags__Tag-sc-1eb70kd-2.kAiWVy"
)

PRICE_SELECTORS = [
    DETAIL_PRICE_SELECTOR,
    ".Price__PriceTotalWrap-sc-1hw5bl8-0 .Price__PriceWrap-sc-1hw5bl8-1 .text-body_13px_reg",
    "div.price, span.price, .product_price, .ProductPrice, .price_original"
]

CATEGORY_SELECTORS = [
    DETAIL_CATEGORY_SELECTOR,
    "ul.breadcrumb, nav.breadcrumb, .breadcrumb, .category-path"
]


# ==============================================================================
# 유틸리티 함수
# ==============================================================================

def slugify(text: str, allow_unicode=False):
    text = str(text)
    if allow_unicode:
        text = unicodedata.normalize('NFKC', text)
    else:
        text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    text = re.sub(r'[\W_]', '', text.lower()).strip()
    text = re.sub(r'[-\s]+', '-', text)
    return text or "item"


def find_first(driver_or_el, by, value):
    try:
        return driver_or_el.find_element(by, value)
    except Exception:
        return None


def find_all(driver_or_el, by, value):
    try:
        return driver_or_el.find_elements(by, value)
    except Exception:
        return []


def safe_text(el):
    try:
        return el.text.strip() if el is not None else ""
    except Exception:
        return ""


def get_attr(el, name):
    try:
        return el.get_attribute(name) or ""
    except Exception:
        return ""


def pick_image_src(img_el):
    if img_el is None:
        return ""
    candidates = [
        get_attr(img_el, "src"),
        get_attr(img_el, "data-src"),
        get_attr(img_el, "data-original"),
    ]
    srcset = get_attr(img_el, "srcset")
    if srcset:
        parts = [p.strip() for p in srcset.split(",") if p.strip()]
        if parts:
            url_part = parts[-1].split(" ")[0].strip()
            candidates.insert(0, url_part)
    for c in candidates:
        if c and c.startswith("http"):
            return c
    for c in candidates:
        if c:
            return urljoin("https://www.musinsa.com", c)
    return ""


def save_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def open_new_tab(driver):
    try:
        driver.switch_to.new_window('tab')
    except Exception:
        try:
            driver.execute_script("window.open('about:blank','_blank');")
            driver.switch_to.window(driver.window_handles[-1])
        except Exception:
            handles = driver.window_handles
            if handles:
                driver.switch_to.window(handles[0])


# ==============================================================================
# 가격/성별 추출 헬퍼
# ==============================================================================

def _normalize_price_str(s: str):
    if not s:
        return ""
    s = str(s)
    m = re.search(r"[\d,]+(?:\.\d+)?", s.replace('\xa0', ' '))
    if m:
        num = m.group(0).replace(",", "")
        if "." in num:
            return f"{num} KRW"
        return f"{num}원"
    return s.strip()


def _try_meta_price(driver):
    meta_selectors = [
        'meta[property="product:price:amount"]',
        'meta[property="og:price:amount"]',
        'meta[name="price"]',
        'meta[name="twitter:data1"]',
    ]
    for sel in meta_selectors:
        try:
            el = find_first(driver, By.CSS_SELECTOR, sel)
            if el:
                content = el.get_attribute("content") or el.get_attribute("value") or ""
                if content:
                    return _normalize_price_str(content)
        except Exception:
            continue
    return ""


def _try_json_ld_price(page_source):
    try:
        regex_pattern = r"<script[^>]*type=[\"']application/ld\+json[\"'][\s\S]*?>(.*?)</script>"
        json_lds = re.findall(regex_pattern, page_source, flags=re.S | re.I)
        for blob in json_lds:
            try:
                obj = json.loads(blob.strip())
            except Exception:
                continue
            arr = obj if isinstance(obj, list) else [obj]
            for o in arr:
                if not isinstance(o, dict):
                    continue
                offers = o.get("offers")
                if offers:
                    if isinstance(offers, list):
                        for off in offers:
                            p = off.get("price") or (off.get("priceSpecification") or {}).get("price")
                            if p:
                                return _normalize_price_str(p)
                    elif isinstance(offers, dict):
                        p = offers.get("price") or (offers.get("priceSpecification") or {}).get("price")
                        if p:
                            return _normalize_price_str(p)
                p = o.get("price") or o.get("priceRange") or (o.get("priceSpecification") or {}).get("price")
                if p:
                    return _normalize_price_str(p)
    except Exception:
        pass
    return ""


def _try_script_price(page_source):
    patterns = [
        r'"price"\s*:\s*"?(?P<p>[\d,]+(?:\.\d+)?)"?',
        r'"price"\s*:\s*(?P<p>\d+)',
        r'"priceSale"\s*:\s*"?(?P<p>[\d,]+(?:\.\d+)?)"?',
        r'"price_base"\s*:\s*"?(?P<p>[\d,]+(?:\.\d+)?)"?',
        r'price[^\w]{0,3}[:=]\s*"?(?P<p>[\d,]+(?:\.\d+)?)"?'
    ]
    for pat in patterns:
        m = re.search(pat, page_source)
        if m:
            return _normalize_price_str(m.group('p'))
    return ""


def _try_price_by_selectors(driver, selectors):
    for sel in selectors:
        try:
            els = find_all(driver, By.CSS_SELECTOR, sel)
        except Exception:
            els = []
        for el in els:
            txt = safe_text(el)
            if txt:
                pr = _normalize_price_str(txt)
                if pr:
                    return pr
    return ""


def _element_inner_text(driver, el):
    try:
        text = driver.execute_script("return arguments[0].innerText || arguments[0].textContent || '';", el)
        if text is None:
            return ""
        return str(text).strip()
    except Exception:
        try:
            return (el.text or "").strip()
        except Exception:
            return ""


def _is_visible(driver, el):
    try:
        return bool(driver.execute_script(
            "const e=arguments[0];"
            "if(!e) return false;"
            "const style = window.getComputedStyle(e);"
            "if(style && (style.display === 'none' || style.visibility==='hidden' || style.opacity==='0')) return false;"
            "const rect = e.getBoundingClientRect();"
            "return !!(rect.width || rect.height);", el))
    except Exception:
        try:
            return el.is_displayed()
        except Exception:
            return False


def _looks_like_js_noise(s: str):
    if not s:
        return True
    s = s.strip()
    if s.startswith("(function") or "function(" in s or s.startswith("function ") or s.startswith("/*") or s.startswith("//"):
        return True
    if len(s) < 1:
        return True
    return False


def _try_gender_by_label_scan_safe(driver):
    gender_candidates = []
    xpath = (
        "//*[not(self::script) and not(self::style) "
        "and (contains(normalize-space(string(.)), '성별') or contains(normalize-space(string(.)), 'Gender'))]"
    )
    try:
        nodes = driver.find_elements(By.XPATH, xpath)
    except Exception:
        nodes = []

    for n in nodes:
        try:
            if not _is_visible(driver, n):
                continue
            txt = _element_inner_text(driver, n)
            if not txt:
                continue
            m = re.search(r'성별\s*[:：]?\s*([^\n,;|/]{1,40})', txt)
            if not m:
                m = re.search(r'Gender\s*[:：]?\s*([^\n,;|/]{1,40})', txt, flags=re.I)
            if m:
                value = m.group(1).strip()
                if value and not _looks_like_js_noise(value):
                    gender_candidates.append(value)
                    continue
            try:
                siblings = driver.execute_script(
                    "let el=arguments[0]; let arr=[]; let s=el.nextElementSibling; while(s && arr.length<6){ if(s.nodeType===1) arr.push(s); s=s.nextElementSibling;} return arr;",
                    n
                )
                for sib in siblings:
                    try:
                        if not _is_visible(driver, sib):
                            continue
                        sib_txt = _element_inner_text(driver, sib)
                        if not sib_txt:
                            continue
                        candidate = re.split(r'[\n,;|/]', sib_txt.strip())[0].strip()
                        if candidate and not _looks_like_js_noise(candidate):
                            gender_candidates.append(candidate)
                            break
                    except Exception:
                        continue
            except Exception:
                pass
            try:
                parent = n.find_element(By.XPATH, "./..")
                if parent is not None and _is_visible(driver, parent):
                    ptxt = _element_inner_text(driver, parent).replace("성별", "").replace("Gender", "").strip()
                    if ptxt:
                        candidate = re.split(r'[\n,;|/]', ptxt.strip())[0].strip()
                        if candidate and not _looks_like_js_noise(candidate):
                            gender_candidates.append(candidate)
            except Exception:
                pass
        except Exception:
            continue

    for cand in gender_candidates:
        if cand and not _looks_like_js_noise(cand):
            cand = cand.split("\n")[0].strip()
            if 0 < len(cand) <= 30:
                return cand
    return ""


def _try_gender_by_page_text(page_source):
    m = re.search(r'성별\s*[:：]?\s*([^<\n\r,]{1,30})', page_source)
    if m:
        return m.group(1).strip()
    m2 = re.search(r'Gender\s*[:：]?\s*([^<\n\r,]{1,30})', page_source, flags=re.I)
    if m2:
        return m2.group(1).strip()
    return ""


# ==============================================================================
# 상세 페이지 스크래핑
# ==============================================================================

def scrape_product_detail(driver, url: str, max_retries: int = 3, wait_per_try: float = 2.0):
    data = {
        "price_original": "",
        "gender": "",
        "category1": "",
        "category2": "",
        "category3": "",
        "tags": []
    }
    if not url:
        return data

    original_window = None
    opened_new_tab = False
    last_exc = None

    try:
        try:
            original_window = driver.current_window_handle
        except Exception:
            original_window = None

        for attempt in range(1, max_retries + 1):
            try:
                open_new_tab(driver)
                opened_new_tab = True

                wait = WebDriverWait(driver, Config.WAIT_TIMEOUT)
                driver.get(url)
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "body")))
                time.sleep(wait_per_try)

                page_source = driver.page_source or ""

                # 가격 추출
                price = _try_meta_price(driver)
                if not price:
                    price = _try_json_ld_price(page_source)
                if not price:
                    price = _try_script_price(page_source)
                if not price:
                    price = _try_price_by_selectors(driver, PRICE_SELECTORS)
                data["price_original"] = price or ""

                # 성별 추출
                gender = _try_gender_by_label_scan_safe(driver)
                if not gender:
                    gender = _try_gender_by_page_text(page_source)
                if not gender:
                    try:
                        el = find_first(driver, By.CSS_SELECTOR, DETAIL_GENDER_SELECTOR)
                        if el and _is_visible(driver, el):
                            gender = _element_inner_text(driver, el)
                    except Exception:
                        gender = ""
                if gender:
                    gender = gender.replace("성별", "").replace("Gender", "").strip()
                data["gender"] = gender or ""

                # 카테고리 추출
                try:
                    cat_els = find_all(driver, By.CSS_SELECTOR, DETAIL_CATEGORY_SELECTOR)
                except Exception:
                    cat_els = []
                if cat_els:
                    cat_texts = [safe_text(e) for e in cat_els if safe_text(e)]
                    parts = cat_texts
                else:
                    cat_txt = _try_price_by_selectors(driver, CATEGORY_SELECTORS)
                    if cat_txt:
                        parts = [p.strip() for p in re.split(r'[/›>]', cat_txt) if p.strip()]
                    else:
                        parts = []
                while len(parts) < 3:
                    parts.append("")
                data["category1"], data["category2"], data["category3"] = parts[:3]

                # 태그 추출
                try:
                    tag_els = find_all(driver, By.CSS_SELECTOR, DETAIL_TAG_SELECTOR)
                except Exception:
                    tag_els = []
                tags = []
                for el in tag_els:
                    t = get_attr(el, "data-button-name") or safe_text(el)
                    if t:
                        tags.append(t.strip())
                data["tags"] = tags

                return data

            except Exception as exc:
                last_exc = exc
                try:
                    if opened_new_tab:
                        driver.close()
                        opened_new_tab = False
                except Exception:
                    pass
                try:
                    if original_window and original_window in driver.window_handles:
                        driver.switch_to.window(original_window)
                except Exception:
                    pass
                time.sleep(0.5 * attempt)
                continue

        print(f"[Warn] scrape_product_detail failed for {url} after {max_retries} attempts. last_exc={last_exc}")
        return data

    finally:
        try:
            if opened_new_tab:
                driver.close()
        except Exception:
            pass
        try:
            if original_window and original_window in driver.window_handles:
                driver.switch_to.window(original_window)
            else:
                handles = driver.window_handles
                if handles:
                    driver.switch_to.window(handles[0])
        except Exception:
            pass


# ==============================================================================
# 카테고리 크롤링
# ==============================================================================

def crawl_category(driver, url: str, max_items: int, out_path: Path):
    wait = WebDriverWait(driver, Config.WAIT_TIMEOUT)
    results = []
    seen = set()
    last_count = 0
    stable_rounds = 0
    scroll_rounds = 0
    max_visible_idx = -1
    pbar = tqdm(total=max_items, desc=f"[Collect:{out_path.stem}]", unit="item")

    try:
        print(f"\n[Info] Loading {url} ...")
        driver.get(url)
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.GoodsList__List-sc-k7xv49-0")))
        except Exception:
            pass
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='virtuoso-item-list']")))
        except Exception:
            pass
        print("[OK] Page loaded (or timed out waiting).")

        while len(results) < max_items:
            item_list = find_first(driver, By.CSS_SELECTOR, "[data-testid='virtuoso-item-list']")
            if not item_list:
                index_blocks = find_all(driver, By.CSS_SELECTOR, "[data-index]")
            else:
                index_blocks = find_all(item_list, By.CSS_SELECTOR, "[data-index]")

            if not index_blocks:
                index_blocks = find_all(driver, By.CSS_SELECTOR, ".li_goods, .li_item, .product-list, .goods_item")

            visible_indices = []
            for b in index_blocks:
                idx = get_attr(b, "data-index")
                if idx and idx.isdigit():
                    visible_indices.append(int(idx))
            if visible_indices:
                curr_min_idx, curr_max_idx = min(visible_indices), max(visible_indices)
                if curr_max_idx > max_visible_idx:
                    max_visible_idx = curr_max_idx
            else:
                curr_min_idx, curr_max_idx = -1, -1

            new_items_this_round = 0

            for block in index_blocks:
                cards = find_all(block, By.CSS_SELECTOR, ".sc-hdBJTi.gAWtWT")
                if not cards:
                    cards = find_all(block, By.CSS_SELECTOR, ".li_goods a, .product-item, .goods_item")
                for card in cards:
                    href = ""
                    for a in find_all(card, By.TAG_NAME, "a"):
                        href = get_attr(a, "href")
                        if href and "/app/goods" in href:
                            break
                    if href and href.startswith("/"):
                        href = urljoin("https://www.musinsa.com", href)

                    img_wrap = find_first(card, By.CSS_SELECTOR, "img")
                    image_url = pick_image_src(img_wrap) if img_wrap else ""

                    brand_el = find_first(card, By.CSS_SELECTOR, ".brand, .text-etc_11px_semibold, .brand_name")
                    brand = safe_text(brand_el)

                    name_el = find_first(card, By.CSS_SELECTOR, ".product-title, .text-body_13px_reg, .prod_name")
                    name = safe_text(name_el)

                    key = href or f"{brand}|{name}"
                    if not key or key in seen:
                        continue

                    seen.add(key)

                    details = scrape_product_detail(driver, href)
                    results.append({
                        "brand": brand,
                        "name": name,
                        "url": href,
                        "image_url": image_url,
                        "price_original": details.get("price_original", ""),
                        "gender": details.get("gender", ""),
                        "category1": details.get("category1", ""),
                        "category2": details.get("category2", ""),
                        "category3": details.get("category3", ""),
                        "tags": details.get("tags", []),
                    })
                    new_items_this_round += 1

                    pbar.update(1)
                    pbar.set_postfix({
                        "total": len(results),
                        "vis": f"{curr_min_idx}~{curr_max_idx}",
                        "maxIdx": max_visible_idx,
                        "stable": stable_rounds,
                        "scrolls": scroll_rounds
                    })

                    if len(results) >= max_items:
                        break
                if len(results) >= max_items:
                    break

            if new_items_this_round > 0:
                print(f"[Round {scroll_rounds}] +{new_items_this_round} items (visible idx {curr_min_idx}~{curr_max_idx}, total {len(results)})")

            try:
                driver.execute_script("window.scrollBy(0, document.body.scrollHeight * 0.65);")
            except Exception:
                try:
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                except Exception:
                    pass
            time.sleep(Config.SCROLL_PAUSE)
            scroll_rounds += 1

            if len(results) == last_count:
                stable_rounds += 1
            else:
                stable_rounds = 0
                last_count = len(results)

            if stable_rounds >= Config.STABLE_LIMIT:
                print("[Info] No new items detected for several rounds. Stopping this category.")
                break

        save_json(out_path, results)
        print(f"[DONE] {out_path.name}: Collected {len(results)} items -> {out_path.resolve()}")

    finally:
        try:
            pbar.close()
        except Exception:
            pass


# ==============================================================================
# 드라이버 생성
# ==============================================================================

def make_driver(headless=True):
    if CHROMEDRIVER_AUTO:
        try:
            chromedriver_autoinstaller.install()
        except Exception:
            pass

    chrome_options = Options()

    if headless:
        chrome_options.add_argument("--headless=new")

    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument(f"--window-size={Config.WINDOW_SIZE}")
    chrome_options.add_argument("--lang=ko-KR")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    )

    # 로컬 Chrome 경로 (macOS)
    mac_chrome_paths = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    # Linux Chrome 경로
    linux_chrome_paths = [
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
    ]
    # Windows Chrome 경로
    windows_chrome_paths = [
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    ]

    all_paths = mac_chrome_paths + linux_chrome_paths + windows_chrome_paths
    for path in all_paths:
        if os.path.exists(path):
            chrome_options.binary_location = path
            break

    try:
        driver = webdriver.Chrome(options=chrome_options)
    except Exception:
        try:
            service = Service()
            driver = webdriver.Chrome(service=service, options=chrome_options)
        except Exception as exc:
            raise exc

    return driver


# ==============================================================================
# 메인 함수
# ==============================================================================

def crawl_shoes(driver, output_dir: Path):
    shoes_dir = output_dir / "data_shoes"
    shoes_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[SHOES] Crawling to {shoes_dir}")
    for key, url in SHOES_CATEGORIES.items():
        out_path = shoes_dir / f"musinsa_{key}.json"
        crawl_category(driver, url, Config.TARGET_PER_CATEGORY, out_path)
        time.sleep(2.0)
    print("[SHOES] Done")


def crawl_tops(driver, output_dir: Path):
    tops_dir = output_dir / "tops"
    tops_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[TOPS] Crawling to {tops_dir}")
    for key, (label_kr, url) in TOPS_CATEGORIES.items():
        out_path = tops_dir / f"musinsa_top_{key}.json"
        print(f"\n[TOP] {label_kr} -> {out_path.name}")
        crawl_category(driver, url, Config.TARGET_PER_CATEGORY, out_path)
        time.sleep(2.0)
    print("[TOPS] Done")


def crawl_pants(driver, output_dir: Path):
    pants_dir = output_dir / "pants"
    pants_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[PANTS] Crawling to {pants_dir}")
    for key, (label_kr, url) in PANTS_CATEGORIES.items():
        out_path = pants_dir / f"musinsa_pants_{key}.json"
        print(f"\n[PANTS] {label_kr} -> {out_path.name}")
        crawl_category(driver, url, Config.TARGET_PER_CATEGORY, out_path)
        time.sleep(2.0)
    print("[PANTS] Done")


def crawl_outer(driver, output_dir: Path):
    outer_dir = output_dir / "outer"
    outer_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[OUTER] Crawling to {outer_dir}")
    for key, (label_kr, url) in OUTER_CATEGORIES.items():
        safe_key = re.sub(r"[^a-zA-Z0-9_\-]+", "_", key).strip("_")
        out_path = outer_dir / f"musinsa_outer_{safe_key}.json"
        print(f"\n[OUTER] {label_kr} -> {out_path.name}")
        crawl_category(driver, url, Config.TARGET_PER_CATEGORY, out_path)
        time.sleep(2.0)
    print("[OUTER] Done")


def main():
    parser = argparse.ArgumentParser(description="Musinsa Crawler (Local Version)")
    parser.add_argument("--mode", choices=["shoes", "tops", "pants", "outer", "all"], default="all",
                        help="Category to crawl")
    parser.add_argument("--output-dir", type=str, default="./data",
                        help="Output directory for crawled data")
    parser.add_argument("--items-per-category", type=int, default=100,
                        help="Number of items to crawl per category")
    parser.add_argument("--no-headless", action="store_true",
                        help="Run browser in visible mode (not headless)")
    args = parser.parse_args()

    Config.OUTPUT_DIR = Path(args.output_dir)
    Config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    Config.TARGET_PER_CATEGORY = args.items_per_category
    Config.HEADLESS = not args.no_headless

    print(f"[CONFIG] Output directory: {Config.OUTPUT_DIR}")
    print(f"[CONFIG] Items per category: {Config.TARGET_PER_CATEGORY}")
    print(f"[CONFIG] Headless: {Config.HEADLESS}")

    driver = make_driver(headless=Config.HEADLESS)

    try:
        if args.mode == "shoes" or args.mode == "all":
            crawl_shoes(driver, Config.OUTPUT_DIR)
        if args.mode == "tops" or args.mode == "all":
            crawl_tops(driver, Config.OUTPUT_DIR)
        if args.mode == "pants" or args.mode == "all":
            crawl_pants(driver, Config.OUTPUT_DIR)
        if args.mode == "outer" or args.mode == "all":
            crawl_outer(driver, Config.OUTPUT_DIR)
    finally:
        try:
            driver.quit()
        except Exception:
            pass
        print("\n[ALL DONE] Crawling finished.")


if __name__ == "__main__":
    main()
