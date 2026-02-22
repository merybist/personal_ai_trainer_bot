import anthropic
import base64
import json
import logging
import re
from urllib.parse import quote_plus

import aiohttp
from app.config import settings

logger = logging.getLogger(__name__)
client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
USDA_API_KEY = "DEMO_KEY"


async def analyze_food_photo(image_bytes: bytes, hint: str = None) -> dict | None:
    """
    Send food photo to Claude Vision and get nutrition info.
    Returns dict with food_name, grams, calories, protein, fat, carbs
    or None if unrecognized.
    """
    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    hint_text = f"Користувач підказує, що це: {hint}." if hint else ""

    prompt = f"""Ти нутриціолог. Подивись на фото їжі та визнач:
1. Назву страви/продукту (українською)
2. Приблизний розмір порції в грамах
3. Калорії на цю порцію
4. Білки (г), Жири (г), Вуглеводи (г)

{hint_text}

Відповідай ТІЛЬКИ у форматі JSON, без пояснень:
{{
  "food_name": "назва",
  "grams": 150,
  "calories": 250,
  "protein": 20,
  "fat": 8,
  "carbs": 25,
  "recognized": true
}}

Якщо не можеш розпізнати їжу — поверни recognized: false.
"""

    try:
        response = await client.messages.create(
            model="claude-opus-4-5",
            max_tokens=300,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        text = response.content[0].text.strip()
        # Extract JSON
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            data = json.loads(text[start:end])
            return data
    except Exception as e:
        logger.error(f"Claude Vision error: {e}")
    return None


async def analyze_food_by_name(food_name: str, grams: float) -> dict:
    """Calculate nutrition by food name and weight."""
    web_result = await _lookup_nutrition_online(food_name, grams)
    if web_result and _is_meaningful_nutrition(web_result):
        return _normalize_nutrition_result(web_result, food_name, grams)
    usda_result = await _lookup_nutrition_usda(food_name, grams)
    if usda_result and _is_meaningful_nutrition(usda_result):
        return _normalize_nutrition_result(usda_result, food_name, grams)

    prompt = f"""Визнач поживну цінність: {grams}г продукту "{food_name}".

Дай реалістичну оцінку КБЖВ для цього продукту на {grams}г на основі типових значень з відкритих довідників харчової цінності.
Не повертай нулі, якщо продукт не є очевидно "вода", "сіль", "чай без цукру" тощо.

Відповідай ТІЛЬКИ у форматі JSON:
{{
  "food_name": "{food_name}",
  "grams": {grams},
  "calories": 0,
  "protein": 0,
  "fat": 0,
  "carbs": 0
}}"""

    try:
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1:
            ai_result = json.loads(text[start:end])
            if _is_meaningful_nutrition(ai_result):
                return _normalize_nutrition_result(ai_result, food_name, grams)
    except Exception as e:
        logger.error(f"Claude text error: {e}")

    return {"food_name": food_name, "grams": grams,
            "calories": 0, "protein": 0, "fat": 0, "carbs": 0}


def _normalize_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = text.replace("’", "'")
    text = re.sub(r"[^a-zа-яіїєґ0-9'\s]+", " ", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def _is_meaningful_nutrition(data: dict | None) -> bool:
    if not data:
        return False
    try:
        calories = float(data.get("calories", 0) or 0)
        protein = float(data.get("protein", 0) or 0)
        fat = float(data.get("fat", 0) or 0)
        carbs = float(data.get("carbs", 0) or 0)
    except (TypeError, ValueError):
        return False
    return calories > 0.5 or protein > 0.2 or fat > 0.2 or carbs > 0.2


def _normalize_nutrition_result(data: dict, food_name: str, grams: float) -> dict:
    result = dict(data)
    result["food_name"] = result.get("food_name") or food_name
    result["grams"] = float(result.get("grams") or grams)

    try:
        calories = max(0.0, float(result.get("calories", 0) or 0))
    except (TypeError, ValueError):
        calories = 0.0
    try:
        protein = max(0.0, float(result.get("protein", 0) or 0))
    except (TypeError, ValueError):
        protein = 0.0
    try:
        fat = max(0.0, float(result.get("fat", 0) or 0))
    except (TypeError, ValueError):
        fat = 0.0
    try:
        carbs = max(0.0, float(result.get("carbs", 0) or 0))
    except (TypeError, ValueError):
        carbs = 0.0

    # If kcal is missing/zero but macros exist, derive kcal from macros.
    if calories <= 0 and (protein > 0 or fat > 0 or carbs > 0):
        calories = protein * 4 + fat * 9 + carbs * 4

    result["calories"] = round(calories, 1)
    result["protein"] = round(protein, 1)
    result["fat"] = round(fat, 1)
    result["carbs"] = round(carbs, 1)
    return result


def _tokens(text: str) -> set[str]:
    return {t for t in _normalize_text(text).split(" ") if len(t) > 1}


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract_per_100g(product: dict) -> tuple[float | None, float | None, float | None, float | None]:
    nutr = product.get("nutriments") or {}

    kcal_100 = _to_float(nutr.get("energy-kcal_100g"))
    if kcal_100 is None:
        kj_100 = _to_float(nutr.get("energy-kj_100g"))
        if kj_100 is not None:
            kcal_100 = kj_100 / 4.184
    if kcal_100 is None:
        kcal_100 = _to_float(nutr.get("energy-kcal"))

    protein_100 = _to_float(nutr.get("proteins_100g"))
    fat_100 = _to_float(nutr.get("fat_100g"))
    carbs_100 = _to_float(nutr.get("carbohydrates_100g"))
    return kcal_100, protein_100, fat_100, carbs_100


def _extract_serving_grams(product: dict) -> float | None:
    serving_q = _to_float(product.get("serving_quantity"))
    if serving_q and serving_q > 0:
        return serving_q

    serving_size = str(product.get("serving_size") or "").lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*g\b", serving_size)
    if m:
        try:
            return float(m.group(1).replace(",", "."))
        except ValueError:
            return None
    return None


def _candidate_score(food_name: str, product: dict) -> float:
    target_tokens = _tokens(food_name)
    name = (
        product.get("product_name_uk")
        or product.get("product_name_ru")
        or product.get("product_name")
        or ""
    )
    candidate_tokens = _tokens(name)

    overlap = len(target_tokens & candidate_tokens)
    union = len(target_tokens | candidate_tokens) or 1
    token_score = overlap / union

    kcal_100, protein_100, fat_100, carbs_100 = _extract_per_100g(product)
    present = sum(v is not None for v in (kcal_100, protein_100, fat_100, carbs_100))
    completeness = present / 4

    # Prefer items that likely are relevant and have complete nutrition fields.
    return token_score * 2.0 + completeness


def _to_usda_query(food_name: str) -> str:
    text = _normalize_text(food_name)
    replacements = {
        "рис": "rice",
        "курка": "chicken",
        "куряч": "chicken",
        "філе": "fillet",
        "вермішель": "noodles",
        "лапша": "noodles",
        "ролтон": "instant noodles",
        "цукерки": "candies",
        "печиво": "cookies",
        "йогурт": "yogurt",
        "сир": "cheese",
        "молоко": "milk",
        "хліб": "bread",
        "каша": "porridge",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text).strip()


def _extract_usda_per_100g(food: dict) -> tuple[float, float, float, float]:
    kcal = protein = fat = carbs = 0.0
    nutrients = food.get("foodNutrients") or []
    for n in nutrients:
        name = str(n.get("nutrientName") or "").lower()
        val = _to_float(n.get("value")) or 0.0
        if "energy" in name and "kcal" in name:
            kcal = val
        elif "protein" in name:
            protein = val
        elif "total lipid" in name or name == "fat":
            fat = val
        elif "carbohydrate" in name:
            carbs = val
    return kcal, protein, fat, carbs


async def _lookup_nutrition_usda(food_name: str, grams: float) -> dict | None:
    queries = [food_name, _to_usda_query(food_name)]
    timeout = aiohttp.ClientTimeout(total=10)
    headers = {"accept": "application/json"}
    best: dict | None = None
    best_score = -1.0
    target_tokens = _tokens(food_name)

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            for q in queries:
                if not q:
                    continue
                url = (
                    "https://api.nal.usda.gov/fdc/v1/foods/search"
                    f"?query={quote_plus(q)}&api_key={USDA_API_KEY}&pageSize=10"
                )
                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            continue
                        payload = await resp.json()
                except Exception as inner_e:
                    logger.warning("USDA request failed: %s", inner_e)
                    continue

                for food in payload.get("foods") or []:
                    kcal_100, protein_100, fat_100, carbs_100 = _extract_usda_per_100g(food)
                    if kcal_100 <= 0 and protein_100 <= 0 and fat_100 <= 0 and carbs_100 <= 0:
                        continue

                    desc = str(food.get("description") or "")
                    overlap = len(_tokens(desc) & target_tokens)
                    score = overlap + (1.0 if kcal_100 > 0 else 0.0)
                    if score > best_score:
                        ratio = grams / 100.0
                        best_score = score
                        best = {
                            "food_name": desc or food_name,
                            "grams": grams,
                            "calories": round(kcal_100 * ratio, 1),
                            "protein": round(protein_100 * ratio, 1),
                            "fat": round(fat_100 * ratio, 1),
                            "carbs": round(carbs_100 * ratio, 1),
                            "source": "usda",
                        }
    except Exception as e:
        logger.warning("USDA lookup failed: %s", e)
        return None

    return best


async def _lookup_nutrition_online(food_name: str, grams: float) -> dict | None:
    urls = [
        (
            "https://world.openfoodfacts.org/cgi/search.pl"
            f"?search_terms={quote_plus(food_name)}"
            "&search_simple=1&action=process&json=1&page_size=30"
        ),
        (
            "https://ua.openfoodfacts.org/cgi/search.pl"
            f"?search_terms={quote_plus(food_name)}"
            "&search_simple=1&action=process&json=1&page_size=30"
        ),
    ]

    all_products: list[dict] = []
    timeout = aiohttp.ClientTimeout(total=10)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for url in urls:
                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            continue
                        payload = await resp.json()
                        all_products.extend(payload.get("products") or [])
                except Exception as inner_e:
                    logger.warning("OpenFoodFacts request failed: %s", inner_e)
    except Exception as e:
        logger.warning("OpenFoodFacts lookup failed: %s", e)
        return None

    if not all_products:
        return None

    best_product = None
    best_score = -1.0
    best_macros = (None, None, None, None)

    for p in all_products:
        kcal_100, protein_100, fat_100, carbs_100 = _extract_per_100g(p)
        if kcal_100 is None and protein_100 is None and fat_100 is None and carbs_100 is None:
            continue

        score = _candidate_score(food_name, p)
        if score > best_score:
            best_score = score
            best_product = p
            best_macros = (kcal_100, protein_100, fat_100, carbs_100)

    if not best_product:
        return None

    kcal_100, protein_100, fat_100, carbs_100 = best_macros
    ratio = grams / 100.0
    name = (
        best_product.get("product_name_uk")
        or best_product.get("product_name_ru")
        or best_product.get("product_name")
        or food_name
    )
    serving_grams = _extract_serving_grams(best_product)
    return {
        "food_name": name,
        "grams": grams,
        "calories": round((kcal_100 or 0) * ratio, 1),
        "protein": round((protein_100 or 0) * ratio, 1),
        "fat": round((fat_100 or 0) * ratio, 1),
        "carbs": round((carbs_100 or 0) * ratio, 1),
        "serving_grams": serving_grams,
        "calories_100": round(kcal_100 or 0, 1),
        "protein_100": round(protein_100 or 0, 1),
        "fat_100": round(fat_100 or 0, 1),
        "carbs_100": round(carbs_100 or 0, 1),
        "source": "openfoodfacts",
    }
