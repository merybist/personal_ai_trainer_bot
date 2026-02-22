from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def start_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🚀 Зареєструватись", callback_data="register")
    ]])


def lifestyle_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛋 Малорухливий (офіс/дім)", callback_data="lifestyle:sedentary")],
        [InlineKeyboardButton(text="🚶 Помірно активний (прогулянки)", callback_data="lifestyle:moderate")],
        [InlineKeyboardButton(text="🏋️ Активний (зал / спорт)", callback_data="lifestyle:active")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def training_location_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏟 Хожу в зал", callback_data="location:gym")],
        [InlineKeyboardButton(text="🏠 Тренуюсь вдома", callback_data="location:home")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def gender_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👨 Чоловік", callback_data="gender:male"),
            InlineKeyboardButton(text="👩 Жінка", callback_data="gender:female"),
        ],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def main_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 План на сьогодні", callback_data="today_plan"))
    builder.row(InlineKeyboardButton(text="💪 Тренування", callback_data="show_workout"))
    builder.row(InlineKeyboardButton(text="🧮 Калькулятор калорій", callback_data="add_food"))
    builder.row(InlineKeyboardButton(text="📊 Статистика", callback_data="show_stats"))
    builder.row(InlineKeyboardButton(text="⚙️ Профіль", callback_data="show_profile"))
    return builder.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🏠 Головне меню", callback_data="main_menu")
    ]])


def workout_done_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Тренування виконано!", callback_data="workout_done")],
        [InlineKeyboardButton(text="🏠 Головне меню", callback_data="main_menu")],
    ])


def meal_products_kb(meal_id: int, products: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i, p in enumerate(products):
        if p.get("can_skip"):
            builder.row(InlineKeyboardButton(
                text=f"➖ Прибрати: {p['name']}",
                callback_data=f"skip_product:{meal_id}:{i}"
            ))
    builder.row(InlineKeyboardButton(text="🏠 Головне меню", callback_data="main_menu"))
    return builder.as_markup()


def add_food_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📸 Фото їжі", callback_data="add_food_photo"),
            InlineKeyboardButton(text="✏️ Ввести продукт", callback_data="add_food_text"),
        ],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def confirm_food_kb(food_name: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Зберегти", callback_data=f"save_food:{food_name}"),
            InlineKeyboardButton(text="✏️ Змінити", callback_data="enter_food_name"),
        ],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def food_amount_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="100г", callback_data="food_qty:g:100"),
            InlineKeyboardButton(text="150г", callback_data="food_qty:g:150"),
            InlineKeyboardButton(text="200г", callback_data="food_qty:g:200"),
        ],
        [
            InlineKeyboardButton(text="1 порція", callback_data="food_qty:p:1"),
            InlineKeyboardButton(text="2 порції", callback_data="food_qty:p:2"),
        ],
        [InlineKeyboardButton(text="✍️ Ввести вручну", callback_data="food_qty:manual")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="main_menu")],
    ])


def cancel_reply_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Скасувати")]],
        resize_keyboard=True,
        one_time_keyboard=False,
    )


def measurement_reminder_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📏 Оновити заміри", callback_data="update_measurements")],
        [InlineKeyboardButton(text="🏠 Головне меню", callback_data="main_menu")],
    ])
