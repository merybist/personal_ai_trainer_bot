from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from app.database import get_pool
from app.services.db_service import UserService
from app.utils.texts import (
    ASK_NAME, ASK_HEIGHT, ASK_WEIGHT, ASK_LIFESTYLE, MAIN_MENU,
    ASK_TRAINING_LOCATION, BMI_RESULT, BMI_STATUS
)
from app.keyboards.main_kb import (
    lifestyle_kb, training_location_kb, gender_kb, main_menu_kb, cancel_reply_kb, start_kb
)
from app.utils.calculations import calculate_bmi, get_bmi_category, get_goal_from_bmi, calculate_daily_macros

router = Router()


class RegState(StatesGroup):
    waiting_name = State()
    waiting_gender = State()
    waiting_age = State()
    waiting_height = State()
    waiting_weight = State()
    waiting_lifestyle = State()
    waiting_location = State()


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

    if user and user.get("is_registered"):
        streak = user["streak_days"] or 0
        name = user["name"] or message.from_user.first_name
        await message.answer(
            MAIN_MENU(name, streak),
            parse_mode="HTML",
            reply_markup=main_menu_kb(),
        )
    else:
        await message.answer(
            "Ок, скасував. Можеш почати реєстрацію знову.",
            reply_markup=start_kb(),
        )


@router.callback_query(F.data == "register")
async def start_registration(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.message.edit_text(ASK_NAME, parse_mode="HTML")
    await cb.message.answer(
        "Можеш будь-коли натиснути <b>Скасувати</b>.",
        parse_mode="HTML",
        reply_markup=cancel_reply_kb(),
    )
    await state.set_state(RegState.waiting_name)
    await cb.answer()


@router.message(RegState.waiting_name)
async def get_name(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    name = message.text.strip()
    if len(name) < 2 or len(name) > 32:
        await message.answer("⚠️ Введи нормальне ім'я (2–32 символи)")
        return
    await state.update_data(name=name)
    await message.answer(f"👋 Привіт, <b>{name}</b>! Вкажи свою стать:", parse_mode="HTML",
                         reply_markup=gender_kb())
    await state.set_state(RegState.waiting_gender)


@router.callback_query(RegState.waiting_gender, F.data.startswith("gender:"))
async def get_gender(cb: CallbackQuery, state: FSMContext):
    gender = cb.data.split(":")[1]
    await state.update_data(gender=gender)
    await cb.message.edit_text("🎂 <b>Скільки тобі років?</b>\n<i>Наприклад: 25</i>", parse_mode="HTML")
    await state.set_state(RegState.waiting_age)
    await cb.answer()


@router.message(RegState.waiting_age)
async def get_age(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    try:
        age = int(message.text.strip())
        if not (10 <= age <= 100):
            raise ValueError
    except ValueError:
        await message.answer("⚠️ Введи вік числом (10–100)")
        return
    data = await state.get_data()
    await state.update_data(age=age)
    await message.answer(ASK_HEIGHT(data["name"]), parse_mode="HTML", reply_markup=cancel_reply_kb())
    await state.set_state(RegState.waiting_height)


@router.message(RegState.waiting_height)
async def get_height(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    try:
        height = float(message.text.strip().replace(",", "."))
        if not (100 <= height <= 250):
            raise ValueError
    except ValueError:
        await message.answer("⚠️ Введи зріст числом в см (100–250)", reply_markup=cancel_reply_kb())
        return
    await state.update_data(height=height)
    await message.answer(ASK_WEIGHT, parse_mode="HTML", reply_markup=cancel_reply_kb())
    await state.set_state(RegState.waiting_weight)


@router.message(RegState.waiting_weight)
async def get_weight(message: Message, state: FSMContext):
    if _is_cancel(message.text):
        await _cancel_to_menu(message, state)
        return

    try:
        weight = float(message.text.strip().replace(",", "."))
        if not (30 <= weight <= 300):
            raise ValueError
    except ValueError:
        await message.answer("⚠️ Введи вагу числом в кг (30–300)", reply_markup=cancel_reply_kb())
        return
    await state.update_data(weight=weight)
    await message.answer(ASK_LIFESTYLE, parse_mode="HTML", reply_markup=lifestyle_kb())
    await state.set_state(RegState.waiting_lifestyle)


@router.callback_query(RegState.waiting_lifestyle, F.data.startswith("lifestyle:"))
async def get_lifestyle(cb: CallbackQuery, state: FSMContext):
    lifestyle = cb.data.split(":")[1]
    await state.update_data(lifestyle=lifestyle)
    await cb.message.edit_text(ASK_TRAINING_LOCATION, parse_mode="HTML",
                                reply_markup=training_location_kb())
    await state.set_state(RegState.waiting_location)
    await cb.answer()


@router.callback_query(RegState.waiting_location, F.data.startswith("location:"))
async def get_location(cb: CallbackQuery, state: FSMContext):
    location = cb.data.split(":")[1]
    data = await state.get_data()
    await state.clear()

    name = data["name"]
    height = data["height"]
    weight = data["weight"]
    lifestyle = data["lifestyle"]
    gender = data.get("gender", "male")
    age = data.get("age", 25)

    bmi = calculate_bmi(weight, height)
    category = get_bmi_category(bmi)
    goal = get_goal_from_bmi(bmi)
    macros = calculate_daily_macros(weight, height, age, gender, lifestyle, goal)

    pool = await get_pool()
    svc = UserService(pool)
    await svc.create_or_update_user(
        cb.from_user.id,
        username=cb.from_user.username,
        full_name=cb.from_user.full_name,
        name=name,
        height_cm=height,
        weight_kg=weight,
        lifestyle=lifestyle,
        training_location=location,
        goal=goal,
        gender=gender,
        age=age,
        bmi=bmi,
        daily_calories=macros["calories"],
        daily_protein_g=macros["protein"],
        daily_fat_g=macros["fat"],
        daily_carbs_g=macros["carbs"],
        is_registered=True,
    )

    goal_text = BMI_STATUS.get(category, "")
    text = BMI_RESULT(name, bmi, goal_text,
                      macros["calories"], macros["protein"], macros["fat"], macros["carbs"])

    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=main_menu_kb())
    await cb.message.answer("✅ Реєстрацію завершено.", reply_markup=ReplyKeyboardRemove())
    await cb.answer("🎉 Реєстрація завершена!")
