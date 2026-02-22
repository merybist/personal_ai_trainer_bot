import json
import logging
from typing import Any

import anthropic

from app.config import settings

logger = logging.getLogger(__name__)

client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_meal(item: dict[str, Any]) -> dict[str, Any]:
    products = item.get("products") or []
    safe_products = []
    for p in products:
        if not isinstance(p, dict):
            continue
        safe_products.append(
            {
                "name": str(p.get("name") or "Продукт"),
                "amount_g": int(round(_safe_float(p.get("amount_g"), 0))),
                "can_skip": bool(p.get("can_skip", False)),
            }
        )

    return {
        "meal_type": str(item.get("meal_type") or "snack"),
        "name": str(item.get("name") or "Страва"),
        "description": str(item.get("description") or ""),
        "calories": int(round(_safe_float(item.get("calories"), 0))),
        "protein_g": int(round(_safe_float(item.get("protein_g"), 0))),
        "fat_g": int(round(_safe_float(item.get("fat_g"), 0))),
        "carbs_g": int(round(_safe_float(item.get("carbs_g"), 0))),
        "products": safe_products,
    }


async def generate_personalized_meals(user: dict[str, Any], is_gym_day: bool) -> list[dict[str, Any]] | None:
    meal_types = ["breakfast", "lunch", "dinner"]
    if is_gym_day:
        meal_types.insert(1, "pre_workout")

    prompt = f"""Ти персональний нутриціолог.
Згенеруй ІНДИВІДУАЛЬНЕ меню на день українською мовою.

Дані користувача:
- Вік: {user.get("age")}
- Стать: {user.get("gender")}
- Зріст: {user.get("height_cm")} см
- Вага: {user.get("weight_kg")} кг
- Активність: {user.get("lifestyle")}
- Мета: {user.get("goal")}
- Формат тренування: {"gym" if is_gym_day else "home"}
- Цілі на день:
  - Калорії: {user.get("daily_calories")}
  - Білок: {user.get("daily_protein_g")} г
  - Жири: {user.get("daily_fat_g")} г
  - Вуглеводи: {user.get("daily_carbs_g")} г

Обов'язково:
1) Врахуй вік і мету.
2) Зроби РІЗНІ прийоми їжі без дублювання.
3) Для кожного прийому дай продукти з грамовками.
4) Поверни ТІЛЬКИ валідний JSON без markdown.
5) meal_type використовуй тільки з цього списку: {meal_types}.

Формат:
{{
  "meals": [
    {{
      "meal_type": "breakfast",
      "name": "Назва",
      "description": "Коротко",
      "calories": 0,
      "protein_g": 0,
      "fat_g": 0,
      "carbs_g": 0,
      "products": [
        {{"name": "Яйця", "amount_g": 150, "can_skip": false}}
      ]
    }}
  ]
}}
"""

    try:
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=900,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        start = text.find("{")
        end = text.rfind("}") + 1
        if start == -1 or end <= start:
            return None

        parsed = json.loads(text[start:end])
        raw_meals = parsed.get("meals")
        if not isinstance(raw_meals, list) or not raw_meals:
            return None

        normalized = [_normalize_meal(m) for m in raw_meals if isinstance(m, dict)]
        allowed_types = set(meal_types)
        seen = set()
        deduped = []
        for m in normalized:
            if m["meal_type"] not in allowed_types:
                continue
            key = (m["meal_type"], m["name"].strip().lower())
            if key in seen:
                continue
            seen.add(key)
            deduped.append(m)
        return deduped or None
    except Exception as e:
        logger.warning("AI meal generation failed: %s", e)
        return None
