from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import re

from app.database import get_pool
from app.services.db_service import UserService, NutritionService
from app.services.nutrition_ai import analyze_food_photo, analyze_food_by_name
from app.utils.texts import PHOTO_ANALYZING, NUTRITION_RESULT, ASK_FOOD_NAME, ASK_FOOD_WEIGHT, GOAL_REACHED, MAIN_MENU
from app.keyboards.main_kb import add_food_kb, confirm_food_kb, back_to_menu_kb, main_menu_kb, food_amount_kb

router = Router()
DEFAULT_PIECE_GRAMS = 35.0
DEFAULT_PORTION_GRAMS = 250.0


class FoodState(StatesGroup):
    waiting_food_name = State()
    waiting_food_weight = State()
    waiting_confirm = State()
    # Store temp data
    temp_photo_id = State()
    temp_food_data = State()


def _is_cancel(text: str | None) -> bool:
    return (text or "").strip().lower() in {
        "скасувати",
        "/cancel",
        "cancel",
        "головне меню",
        "🏠 головне меню",
    }


async def _cancel_to_menu(message: Message, state: FSMContext):
    await state.clear()
    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)
    streak = (user["streak_days"] if user else 0) or 0
    name = (user["name"] if user else message.from_user.first_name) or message.from_user.first_name
    await message.answer(
        MAIN_MENU(name, streak),
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )
    await message.answer("❌ Дію скасовано.", reply_markup=ReplyKeyboardRemove())


def _parse_consumed_grams(text: str, serving_grams: float | None) -> tuple[float | None, str | None]:
    raw = (text or "").strip().lower().replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)", raw)
    if not m:
        return None, None

    amount = float(m.group(1))
    if amount <= 0:
        return None, None

    if "кг" in raw:
        return amount * 1000.0, "kg"
    if any(u in raw for u in ("г", "гр", "gram", "g")):
        return amount, "g"
    if "мл" in raw or "ml" in raw:
        return amount, "ml"
    if any(u in raw for u in ("шт", "штук", "piece", "pcs")):
        piece = serving_grams or DEFAULT_PIECE_GRAMS
        return amount * piece, "piece"
    if any(u in raw for u in ("порц", "portion", "serving")):
        portion = serving_grams or DEFAULT_PORTION_GRAMS
        return amount * portion, "portion"
    return amount, "g"


def _has_nonzero_macros(data: dict | None) -> bool:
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


def _calc_from_100g(grams: float, cals_100: float, p_100: float, f_100: float, c_100: float) -> dict:
    ratio = grams / 100.0
    calories = round((cals_100 or 0.0) * ratio, 1)
    protein = round((p_100 or 0.0) * ratio, 1)
    fat = round((f_100 or 0.0) * ratio, 1)
    carbs = round((c_100 or 0.0) * ratio, 1)
    # Guard for source rows where kcal may be missing but macros exist.
    if calories <= 0 and (protein > 0 or fat > 0 or carbs > 0):
        calories = round(protein * 4 + fat * 9 + carbs * 4, 1)
    return {"calories": calories, "protein": protein, "fat": fat, "carbs": carbs}


async def _render_calculation_result(message: Message, state: FSMContext, grams: float, unit: str | None = None):
    data = await state.get_data()
    food_name = data["food_name"]
    cals_100 = float(data.get("calories_100") or 0)
    p_100 = float(data.get("protein_100") or 0)
    f_100 = float(data.get("fat_100") or 0)
    c_100 = float(data.get("carbs_100") or 0)

    if cals_100 > 0 or p_100 > 0 or f_100 > 0 or c_100 > 0:
        result = _calc_from_100g(grams, cals_100, p_100, f_100, c_100)
    else:
        calc_msg = await message.answer("🧮 <b>Розраховую...</b>", parse_mode="HTML")
        result = await analyze_food_by_name(food_name, grams)
        await calc_msg.delete()
        if not _has_nonzero_macros(result):
            await message.answer(
                "❌ Не вдалося порахувати КБЖВ по цій назві. Спробуй уточнити продукт або бренд.",
                parse_mode="HTML",
                reply_markup=back_to_menu_kb(),
            )
            await state.set_state(FoodState.waiting_food_name)
            return

    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)
    totals = await NutritionService(pool).get_today_totals(message.from_user.id)
    current_total = totals["calories"]

    await state.update_data(
        grams=grams,
        calories=result["calories"], protein=result["protein"],
        fat=result["fat"], carbs=result["carbs"]
    )

    text = NUTRITION_RESULT(
        food_name, grams, result["calories"], result["protein"],
        result["fat"], result["carbs"], current_total, user["daily_calories"]
    )
    await message.answer(text, parse_mode="HTML", reply_markup=confirm_food_kb(food_name))
    await message.answer("ℹ️ До статистики додасться після натискання <b>Зберегти</b>.", parse_mode="HTML")
    if unit == "portion" and not data.get("serving_grams"):
        await message.answer(
            f"ℹ️ Для перерахунку порції використав оцінку: {int(DEFAULT_PORTION_GRAMS)}г.",
            parse_mode="HTML",
        )
    await state.set_state(FoodState.waiting_confirm)


@router.callback_query(F.data == "add_food")
async def prompt_food_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(
        "🧮 <b>Калькулятор калорій</b>\n\n"
        "Обери спосіб додати їжу:",
        parse_mode="HTML",
        reply_markup=add_food_kb()
    )
    await cb.answer()


@router.callback_query(F.data == "add_food_photo")
async def prompt_food_photo(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(
        "📸 <b>Надішли фото їжі</b>\n\n"
        "Сфотографуй страву або продукт, і я розрахую калорії та КБЖВ.",
        parse_mode="HTML",
        reply_markup=add_food_kb(),
    )
    await cb.answer()


@router.callback_query(F.data == "add_food_text")
async def prompt_food_text(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(
        "✍️ <b>Введи назву продукту або страви</b>\n\n"
        "Наприклад: <b>Вірмішель ролтон</b>",
        parse_mode="HTML",
        reply_markup=back_to_menu_kb(),
    )
    await state.set_state(FoodState.waiting_food_name)
    await cb.answer()


@router.message(F.photo)
async def handle_food_photo(message: Message, state: FSMContext, bot: Bot):
    pool = await get_pool()
    user = await UserService(pool).get_user(message.from_user.id)
    if not user or not user["is_registered"]:
        await message.answer("❌ Спочатку зареєструйся! /start")
        return

    analyzing_msg = await message.answer(PHOTO_ANALYZING, parse_mode="HTML")

    photo = message.photo[-1]
    file_info = await bot.get_file(photo.file_id)
    file_bytes = await bot.download_file(file_info.file_path)
    image_bytes = file_bytes.read()

    result = await analyze_food_photo(image_bytes)

    await analyzing_msg.delete()

    if result and result.get("recognized"):
        food_name = result["food_name"]
        grams = result.get("grams", 100)
        calories = result.get("calories", 0)
        protein = result.get("protein", 0)
        fat = result.get("fat", 0)
        carbs = result.get("carbs", 0)

        await state.update_data(
            food_name=food_name, grams=grams,
            calories=calories, protein=protein, fat=fat, carbs=carbs,
            calories_100=(calories / grams * 100 if grams else 0),
            protein_100=(protein / grams * 100 if grams else 0),
            fat_100=(fat / grams * 100 if grams else 0),
            carbs_100=(carbs / grams * 100 if grams else 0),
            photo_file_id=photo.file_id
        )

        totals = await NutritionService(pool).get_today_totals(message.from_user.id)
        current_total = totals["calories"]

        text = NUTRITION_RESULT(
            food_name, grams, calories, protein, fat, carbs,
            current_total, user["daily_calories"]
        )
        await message.answer(text, parse_mode="HTML", reply_markup=confirm_food_kb(food_name))
        await message.answer("ℹ️ До статистики додасться після натискання <b>Зберегти</b>.", parse_mode="HTML")
        await state.set_state(FoodState.waiting_confirm)
    else:
        await state.update_data(photo_file_id=photo.file_id)
        await message.answer(ASK_FOOD_NAME, parse_mode="HTML", reply_markup=add_food_kb())
        await state.set_state(FoodState.waiting_food_name)


@router.callback_query(F.data == "enter_food_name")
async def ask_food_name(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(ASK_FOOD_NAME, parse_mode="HTML", reply_markup=back_to_menu_kb())
    await state.set_state(FoodState.waiting_food_name)
    await cb.answer()


@router.message(FoodState.waiting_food_name)
async def get_food_name(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    food_name = message.text.strip()
    await state.update_data(food_name=food_name)
    calc_msg = await message.answer("🔎 Шукаю КБЖВ по назві в інтернеті...", parse_mode="HTML")
    preview = await analyze_food_by_name(food_name, 100)
    await calc_msg.delete()
    if not _has_nonzero_macros(preview):
        await message.answer(
            "❌ Не знайшов надійні КБЖВ по цій назві.\n"
            "Спробуй точніше: бренд + продукт, або коротше (наприклад: <b>рис варений</b>).",
            parse_mode="HTML",
            reply_markup=back_to_menu_kb(),
        )
        await state.set_state(FoodState.waiting_food_name)
        return

    await state.update_data(
        serving_grams=preview.get("serving_grams"),
        calories_100=preview.get("calories", 0),
        protein_100=preview.get("protein", 0),
        fat_100=preview.get("fat", 0),
        carbs_100=preview.get("carbs", 0),
    )
    await message.answer(
        "✅ Знайшов по назві:\n"
        f"🔥 {preview.get('calories', 0)} ккал | "
        f"🥩 {preview.get('protein', 0)}г | "
        f"🧈 {preview.get('fat', 0)}г | "
        f"🍞 {preview.get('carbs', 0)}г\n"
        "<i>(значення на 100г)</i>",
        parse_mode="HTML",
    )
    await message.answer(ASK_FOOD_WEIGHT(food_name), parse_mode="HTML", reply_markup=food_amount_kb())
    await state.set_state(FoodState.waiting_food_weight)


@router.message(FoodState.waiting_food_weight)
async def get_food_weight(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    data = await state.get_data()
    food_name = data["food_name"]
    grams, unit = _parse_consumed_grams(message.text or "", data.get("serving_grams"))
    if not grams:
        await message.answer(
            "⚠️ Введи кількість вжитого, наприклад: <b>150г</b>, <b>2 шт</b> або <b>1 порція</b>",
            parse_mode="HTML",
            reply_markup=food_amount_kb(),
        )
        return

    await _render_calculation_result(message, state, grams, unit)


@router.callback_query(FoodState.waiting_food_weight, F.data.startswith("food_qty:"))
async def choose_food_weight(cb: CallbackQuery, state: FSMContext):
    parts = (cb.data or "").split(":")
    if len(parts) < 2:
        await cb.answer()
        return

    mode = parts[1]
    if mode == "manual":
        await cb.answer("Введи кількість вручну: 150г / 2 шт / 1 порція")
        return

    data = await state.get_data()
    serving_grams = data.get("serving_grams")
    grams = None
    unit = None
    if mode == "g" and len(parts) >= 3:
        try:
            grams = float(parts[2])
            unit = "g"
        except ValueError:
            grams = None
    elif mode == "p" and len(parts) >= 3:
        try:
            portions = float(parts[2])
            grams = portions * (serving_grams or DEFAULT_PORTION_GRAMS)
            unit = "portion"
        except ValueError:
            grams = None

    if not grams:
        await cb.answer("Не вдалося розпізнати кількість.", show_alert=True)
        return

    await cb.answer()
    await _render_calculation_result(cb.message, state, grams, unit)


@router.callback_query(FoodState.waiting_confirm, F.data.startswith("save_food:"))
async def save_food_log(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    pool = await get_pool()
    user = await UserService(pool).get_user(cb.from_user.id)
    nutrition_svc = NutritionService(pool)

    await nutrition_svc.add_log(
        cb.from_user.id,
        food_name=data["food_name"],
        grams=data.get("grams", 100),
        calories=data.get("calories", 0),
        protein=data.get("protein", 0),
        fat=data.get("fat", 0),
        carbs=data.get("carbs", 0),
        photo_file_id=data.get("photo_file_id"),
    )

    # Learn from data
    if data.get("grams") and data.get("grams") > 0:
        cals_100 = (data.get("calories", 0) / data["grams"]) * 100
        p_100 = (data.get("protein", 0) / data["grams"]) * 100
        f_100 = (data.get("fat", 0) / data["grams"]) * 100
        c_100 = (data.get("carbs", 0) / data["grams"]) * 100
        await nutrition_svc.learn_food(data["food_name"], cals_100, p_100, f_100, c_100)

    # Check streak
    goal_reached = await nutrition_svc.check_and_update_streak(
        cb.from_user.id, user["daily_calories"]
    )

    if goal_reached:
        await cb.message.edit_text(GOAL_REACHED, parse_mode="HTML", reply_markup=main_menu_kb())
        await cb.message.answer("✅ Збережено.", reply_markup=ReplyKeyboardRemove())
        await cb.answer("🎉 Ціль досягнута!")
    else:
        await cb.answer("✅ Збережено!")
        from app.handlers.main_menu import show_stats
        await cb.message.answer("✅ Збережено.", reply_markup=ReplyKeyboardRemove())
        await show_stats(cb)


@router.message(FoodState.waiting_confirm, F.text)
async def cancel_on_confirm(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
