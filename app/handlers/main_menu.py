import json
import re
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from app.database import get_pool
from app.services.db_service import UserService, WorkoutService, MealService, NutritionService
from app.services.meal_plan_ai import generate_personalized_meals
from app.utils.calculations import calculate_bmi, get_goal_from_bmi, calculate_daily_macros
from app.utils.texts import (
    MAIN_MENU, WORKOUT_DETAIL, STATS_TEXT
)
from app.keyboards.main_kb import main_menu_kb, back_to_menu_kb, workout_done_kb, cancel_reply_kb

router = Router()


class MeasureState(StatesGroup):
    waiting_height = State()
    waiting_weight = State()


def _to_list_json(value):
    if value is None:
        return []
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return []
    return value


def _scale_text_number(raw: str, multiplier: float) -> str:
    m = re.search(r"\d+(\.\d+)?", raw)
    if not m:
        return raw
    old_val = float(m.group(0))
    new_val = max(1, int(round(old_val * multiplier)))
    return raw.replace(m.group(0), str(new_val), 1)


def _goal_label(goal: str) -> str:
    return {
        "lose_weight": "схуднення",
        "maintain": "підтримка",
        "gain_weight": "набір маси",
    }.get(goal, "баланс")


def _personalize_exercises(exercises: list, user) -> list:
    age = int(user.get("age") or 25)
    lifestyle = user.get("lifestyle") or "moderate"
    goal = user.get("goal") or "maintain"

    sets_mul = {"sedentary": 0.85, "moderate": 1.0, "active": 1.1}.get(lifestyle, 1.0)
    reps_mul = {"sedentary": 0.9, "moderate": 1.0, "active": 1.1}.get(lifestyle, 1.0)
    rest_mul = {"sedentary": 1.2, "moderate": 1.0, "active": 0.9}.get(lifestyle, 1.0)

    if goal == "lose_weight":
        reps_mul *= 1.1
        rest_mul *= 0.9
    elif goal == "gain_weight":
        sets_mul *= 1.1
        rest_mul *= 1.1

    if age >= 45:
        sets_mul *= 0.9
        rest_mul *= 1.1
    if age >= 60:
        reps_mul *= 0.85
        rest_mul *= 1.2

    result = []
    for e in exercises:
        item = dict(e)
        try:
            item["sets"] = max(1, int(round(float(item.get("sets", 1)) * sets_mul)))
        except (TypeError, ValueError):
            item["sets"] = item.get("sets", 1)

        reps_raw = str(item.get("reps", "10"))
        item["reps"] = _scale_text_number(reps_raw, reps_mul)

        if item.get("rest_sec") is not None:
            try:
                item["rest_sec"] = max(10, int(round(float(item["rest_sec"]) * rest_mul)))
            except (TypeError, ValueError):
                pass

        result.append(item)
    return result


def _personalize_meals(meals: list, user) -> list:
    if not meals:
        return []

    daily_target = int(user.get("daily_calories") or 2000)
    base_total = sum(float(m.get("calories") or 0) for m in meals) or 1
    ratio = max(0.8, min(1.3, daily_target / base_total))

    result = []
    for meal in meals:
        m = dict(meal)
        for key in ("calories", "protein_g", "fat_g", "carbs_g"):
            val = float(m.get(key) or 0)
            m[key] = int(round(val * ratio))

        products = _to_list_json(m.get("products"))
        updated_products = []
        for p in products:
            item = dict(p)
            amount = item.get("amount_g")
            if amount is not None:
                try:
                    item["amount_g"] = int(round(float(amount) * ratio))
                except (TypeError, ValueError):
                    pass
            updated_products.append(item)
        m["products"] = updated_products
        result.append(m)
    return result


def _render_workout_lines(exercises: list, limit: int | None = None) -> str:
    rows = exercises[:limit] if limit else exercises
    return "\n".join(
        f"  • <b>{e['name']}</b> — {e['reps']} × {e['sets']}"
        + (f" (відпочинок {e['rest_sec']}с)" if e.get("rest_sec") else "")
        for e in rows
    )


def _meal_type_label(meal_type: str) -> str:
    return {
        "breakfast": "Сніданок",
        "lunch": "Обід",
        "dinner": "Вечеря",
        "pre_workout": "Перед тренуванням",
    }.get(meal_type, "Прийом їжі")


def _dedupe_meals(meals: list) -> list:
    seen = set()
    result = []
    for meal in meals:
        key = (
            str(meal.get("meal_type", "")).strip().lower(),
            str(meal.get("name", "")).strip().lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(meal)
    return result


def _format_products_multiline(products: list) -> str:
    parsed = _to_list_json(products)
    if not parsed:
        return "    • без деталей"
    lines = []
    for p in parsed:
        name = p.get("name", "Продукт")
        grams = p.get("amount_g")
        if grams:
            lines.append(f"    • {name} — {grams} г")
        else:
            lines.append(f"    • {name}")
    return "\n".join(lines)


def _is_cancel(text: str | None) -> bool:
    return (text or "").strip().lower() in {
        "скасувати",
        "/cancel",
        "cancel",
        "головне меню",
        "🏠 головне меню",
    }


async def _send_main_menu_message(message: Message):
    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)
    if not user or not user.get("is_registered"):
        from app.utils.texts import WELCOME
        from app.keyboards.main_kb import start_kb
        await message.answer(WELCOME, parse_mode="HTML", reply_markup=start_kb())
        return

    streak = user["streak_days"] or 0
    name = user["name"] or message.from_user.first_name
    await message.answer(MAIN_MENU(name, streak), parse_mode="HTML", reply_markup=main_menu_kb())


@router.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)

    if user and user["is_registered"]:
        streak = user["streak_days"] or 0
        await message.answer(
            MAIN_MENU(user["name"], streak),
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
    else:
        from app.utils.texts import WELCOME
        from app.keyboards.main_kb import start_kb
        await message.answer(WELCOME, parse_mode="HTML", reply_markup=start_kb())


@router.callback_query(F.data == "main_menu")
async def show_main_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user or not user.get("is_registered"):
        from app.utils.texts import WELCOME
        from app.keyboards.main_kb import start_kb
        await cb.message.edit_text(WELCOME, parse_mode="HTML", reply_markup=start_kb())
        await cb.answer()
        return

    streak = user["streak_days"] if user else 0
    name = user["name"] if user else cb.from_user.first_name
    await cb.message.edit_text(
        MAIN_MENU(name, streak), parse_mode="HTML", reply_markup=main_menu_kb()
    )
    await cb.answer()


@router.callback_query(F.data == "update_measurements")
async def start_measurements_update(cb: CallbackQuery, state: FSMContext):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user or not user.get("is_registered"):
        await cb.answer("❌ Спочатку зареєструйся!", show_alert=True)
        return

    await cb.message.edit_text(
        "📏 <b>Оновлення замірів</b>\n\n"
        f"Поточний зріст: <b>{user['height_cm']} см</b>\n"
        "Введи новий зріст (або той самий).",
        parse_mode="HTML",
        reply_markup=back_to_menu_kb(),
    )
    await cb.message.answer("Для виходу натисни <b>Скасувати</b>.", parse_mode="HTML", reply_markup=cancel_reply_kb())
    await state.set_state(MeasureState.waiting_height)
    await cb.answer()


@router.message(MeasureState.waiting_height)
async def receive_measure_height(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await state.clear()
        await _send_main_menu_message(message)
        await message.answer("❌ Дію скасовано.", reply_markup=ReplyKeyboardRemove())
        return

    try:
        height = float((message.text or "").strip().replace(",", "."))
        if not (100 <= height <= 250):
            raise ValueError
    except ValueError:
        await message.answer(
            "⚠️ Введи зріст числом у см (100-250), наприклад <b>175</b>.",
            parse_mode="HTML",
            reply_markup=cancel_reply_kb(),
        )
        return

    await state.update_data(height=height)
    await message.answer(
        "⚖️ Тепер введи поточну вагу у кг, наприклад <b>72.5</b>.",
        parse_mode="HTML",
        reply_markup=cancel_reply_kb(),
    )
    await state.set_state(MeasureState.waiting_weight)


@router.message(MeasureState.waiting_weight)
async def receive_measure_weight(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await state.clear()
        await _send_main_menu_message(message)
        await message.answer("❌ Дію скасовано.", reply_markup=ReplyKeyboardRemove())
        return

    try:
        weight = float((message.text or "").strip().replace(",", "."))
        if not (30 <= weight <= 300):
            raise ValueError
    except ValueError:
        await message.answer(
            "⚠️ Введи вагу числом у кг (30-300), наприклад <b>72.5</b>.",
            parse_mode="HTML",
            reply_markup=cancel_reply_kb(),
        )
        return

    data = await state.get_data()
    height = float(data["height"])
    await state.clear()

    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Користувача не знайдено. Натисни /start.")
        return

    bmi = calculate_bmi(weight, height)
    goal = get_goal_from_bmi(bmi)
    macros = calculate_daily_macros(
        weight,
        height,
        int(user.get("age") or 25),
        user.get("gender") or "male",
        user.get("lifestyle") or "moderate",
        goal,
    )

    await UserService(pool).update_user(
        message.from_user.id,
        height_cm=height,
        weight_kg=weight,
        bmi=bmi,
        goal=goal,
        daily_calories=macros["calories"],
        daily_protein_g=macros["protein"],
        daily_fat_g=macros["fat"],
        daily_carbs_g=macros["carbs"],
    )

    goal_ua = {
        "lose_weight": "схуднення",
        "maintain": "підтримка",
        "gain_weight": "набір маси",
    }.get(goal, "баланс")
    await message.answer(
        "✅ <b>Заміри оновлено</b>\n\n"
        f"📏 Зріст: <b>{height:.1f} см</b>\n"
        f"⚖️ Вага: <b>{weight:.1f} кг</b>\n"
        f"🔢 ІМТ: <b>{bmi:.1f}</b>\n"
        f"🎯 Мета: <b>{goal_ua}</b>\n"
        f"🔥 Новий ліміт: <b>{macros['calories']} ккал</b>",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )
    await message.answer("Готово.", reply_markup=ReplyKeyboardRemove())


@router.callback_query(F.data == "today_plan")
async def show_today_plan(cb: CallbackQuery):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user or not user.get("is_registered"):
        await cb.answer("❌ Спочатку пройди реєстрацію.", show_alert=True)
        return

    workout_svc = WorkoutService(pool)
    meal_svc = MealService(pool)
    nutrition_svc = NutritionService(pool)

    workout = await workout_svc.get_or_assign_today_workout(
        cb.from_user.id, user["goal"], user["training_location"]
    )
    meals = await meal_svc.get_today_meals(user["goal"], user["training_location"] == "gym")
    ai_meals = await generate_personalized_meals(user, user["training_location"] == "gym")
    totals = await nutrition_svc.get_today_totals(cb.from_user.id)

    if not workout and not meals and not ai_meals:
        await cb.message.edit_text("😔 План на сьогодні ще не готовий.", reply_markup=back_to_menu_kb())
        await cb.answer()
        return

    workout_block = "Відпочинок/розтяжка 20-30 хв"
    if workout:
        exercises = _personalize_exercises(_to_list_json(workout.get("exercises")), user)
        workout_block = (
            f"<b>{workout['name']}</b> ({workout['duration_min']} хв)\n"
            f"{_render_workout_lines(exercises, limit=3)}"
        )

    meals_block = "Меню поки недоступне"
    plan_meals = ai_meals if ai_meals else _dedupe_meals(_personalize_meals(meals, user))
    if plan_meals:
        meal_icons = {"breakfast": "🌅", "lunch": "☀️", "dinner": "🌙", "pre_workout": "⚡"}
        meal_lines = []
        for m in plan_meals:
            icon = meal_icons.get(m.get("meal_type"), "🍽")
            meal_lines.append(
                f"{icon} <b>{_meal_type_label(m.get('meal_type'))}</b>\n"
                f"  <b>{m.get('name', 'Страва')}</b>\n"
                f"  🔥 {int(m.get('calories', 0))} ккал | "
                f"🥩 {int(m.get('protein_g', 0))}г | "
                f"🧈 {int(m.get('fat_g', 0))}г | "
                f"🍞 {int(m.get('carbs_g', 0))}г\n"
                f"{_format_products_multiline(m.get('products'))}"
            )
        meals_block = "\n\n".join(meal_lines)

    eaten = int(round(float(totals.get("calories", 0))))
    daily_goal = int(user.get("daily_calories") or 0)
    left = max(0, daily_goal - eaten)

    text = (
        "📅 <b>План на сьогодні</b>\n\n"
        f"👤 Профіль: {_goal_label(user['goal'])}, "
        f"{'зал' if user['training_location'] == 'gym' else 'вдома'}, "
        f"{user.get('age') or '—'} років\n\n"
        "💪 <b>Тренування</b>\n"
        f"{workout_block}\n\n"
        "🥗 <b>Харчування</b>\n"
        f"{meals_block}\n\n"
        "🎯 <b>Калорії</b>\n"
        f"З’їдено: <b>{eaten}</b> / {daily_goal} ккал\n"
        f"Залишилось: <b>{left}</b> ккал"
    )
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_menu_kb())
    await cb.answer()


@router.callback_query(F.data == "show_workout")
async def show_workout(cb: CallbackQuery):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user:
        await cb.answer("❌ Спочатку зареєструйся!", show_alert=True)
        return

    svc = WorkoutService(pool)
    workout = await svc.get_or_assign_today_workout(
        cb.from_user.id, user["goal"], user["training_location"]
    )

    if not workout:
        await cb.message.edit_text("😔 Тренування не знайдено. Спробуй пізніше.",
                                   reply_markup=back_to_menu_kb())
        return

    exercises = _personalize_exercises(_to_list_json(workout["exercises"]), user)
    ex_text = _render_workout_lines(exercises)

    workout_dict = {
        "name": workout["name"],
        "duration_min": workout["duration_min"],
        "description": workout["description"],
        "exercises_text": ex_text,
    }

    text = WORKOUT_DETAIL(workout_dict) + (
        f"\n🧠 Підібрано під тебе: {_goal_label(user['goal'])}, "
        f"{'зал' if user['training_location'] == 'gym' else 'дім'}, "
        f"{user.get('age') or '—'} років"
    )
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=workout_done_kb())
    await cb.answer()


@router.callback_query(F.data == "workout_done")
async def workout_done(cb: CallbackQuery, state: FSMContext):
    pool = await get_pool()
    await WorkoutService(pool).complete_workout(cb.from_user.id)
    await cb.answer("💪 Відмінно! Тренування зараховано!", show_alert=True)
    await show_main_menu(cb, state)


@router.callback_query(F.data == "show_meals")
async def show_meals(cb: CallbackQuery):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user:
        await cb.answer("❌ Спочатку зареєструйся!", show_alert=True)
        return

    svc = MealService(pool)
    meals = await svc.get_today_meals(user["goal"], user["training_location"] == "gym")
    ai_meals = await generate_personalized_meals(user, user["training_location"] == "gym")

    if not meals and not ai_meals:
        await cb.message.edit_text("😔 Меню не знайдено.", reply_markup=back_to_menu_kb())
        return

    source_label = "🤖 Згенеровано AI під твій профіль"
    if ai_meals:
        meals = ai_meals
    else:
        meals = _dedupe_meals(_personalize_meals(meals, user))
        source_label = "📚 Базовий план (fallback)"

    text = (
        "🥗 <b>Харчування на сьогодні</b>\n"
        f"{source_label}\n"
        f"🎯 Ціль: {user['daily_calories']} ккал | "
        f"🥩 {user['daily_protein_g']}г | 🧈 {user['daily_fat_g']}г | 🍞 {user['daily_carbs_g']}г\n\n"
    )
    meal_icons = {"breakfast": "🌅", "lunch": "☀️", "dinner": "🌙", "pre_workout": "⚡"}

    for meal in meals:
        icon = meal_icons.get(meal["meal_type"], "🍽")
        products = meal.get("products")
        text += (
            f"{icon} <b>{_meal_type_label(meal['meal_type'])}</b>\n"
            f"  <b>{meal['name']}</b>\n"
            f"  🔥 {meal['calories']} ккал | 🥩 {meal['protein_g']}г | "
            f"🧈 {meal['fat_g']}г | 🍞 {meal['carbs_g']}г\n"
            f"{_format_products_multiline(products)}\n\n"
        )

    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_menu_kb())
    await cb.answer()


@router.callback_query(F.data == "show_stats")
async def show_stats(cb: CallbackQuery):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user:
        await cb.answer("❌ Спочатку зареєструйся!", show_alert=True)
        return

    totals = await NutritionService(pool).get_today_totals(cb.from_user.id)
    goal = {
        "calories": user["daily_calories"],
        "protein": user["daily_protein_g"],
        "fat": user["daily_fat_g"],
        "carbs": user["daily_carbs_g"],
    }
    summary = {"streak": user["streak_days"] or 0}

    await cb.message.edit_text(
        STATS_TEXT(totals, summary, goal), parse_mode="HTML", reply_markup=back_to_menu_kb()
    )
    await cb.answer()


@router.callback_query(F.data == "show_profile")
async def show_profile(cb: CallbackQuery):
    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    if not user:
        await cb.answer("❌ Спочатку зареєструйся!", show_alert=True)
        return

    goal_labels = {
        "lose_weight": "🏃 Схуднути",
        "maintain": "🌟 Підтримати форму",
        "gain_weight": "💪 Набрати масу",
    }
    lifestyle_labels = {
        "sedentary": "🛋 Малорухливий",
        "moderate": "🚶 Помірно активний",
        "active": "🏋️ Активний",
    }

    text = f"""
👤 <b>Мій профіль</b>

━━━━━━━━━━━━━━━━━━━━━
📛 Ім'я: <b>{user['name']}</b>
📏 Зріст: <b>{user['height_cm']} см</b>
⚖️ Вага: <b>{user['weight_kg']} кг</b>
🔢 ІМТ: <b>{user['bmi']:.1f}</b>
━━━━━━━━━━━━━━━━━━━━━
🎯 Мета: <b>{goal_labels.get(user['goal'], '—')}</b>
🏃 Активність: <b>{lifestyle_labels.get(user['lifestyle'], '—')}</b>
🏟 Тренування: <b>{'Зал 🏋️' if user['training_location'] == 'gym' else 'Вдома 🏠'}</b>
━━━━━━━━━━━━━━━━━━━━━
🔥 Стрік: <b>{user['streak_days'] or 0} днів</b>
"""
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_menu_kb())
    await cb.answer()
