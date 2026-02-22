# ============================================
# 🏋️ Personal AI Trainer — Message Texts
# ============================================

WELCOME = """
🏋️‍♂️ <b>Вітаю у Personal AI Trainer!</b>

Я твій особистий ШІ-тренер, який допоможе:
• 🎯 Досягти ідеальної форми
• 🥗 Скласти правильне харчування
• 💪 Підібрати тренування
• 📊 Вести облік калорій за фото

Натисни кнопку нижче, щоб розпочати свій шлях! 👇
"""

ASK_NAME = """
👋 <b>Як тебе звати?</b>

Напиши своє ім'я — так мені буде зручніше до тебе звертатись 😊
"""

ASK_HEIGHT = lambda name: f"""
<b>Чудово, {name}! 💪</b>

📏 <b>Введи свій зріст у сантиметрах</b>
<i>Наприклад: 175</i>
"""

ASK_WEIGHT = """
⚖️ <b>Тепер введи свою поточну вагу в кілограмах</b>
<i>Наприклад: 72.5</i>
"""

ASK_LIFESTYLE = """
🚶 <b>Який у тебе спосіб життя?</b>

Обери варіант, що найкраще описує твою активність:
"""

ASK_TRAINING_LOCATION = """
🏟️ <b>Де будеш тренуватись?</b>
"""

BMI_RESULT = lambda name, bmi, goal_text, calories, protein, fat, carbs: f"""
📊 <b>Результати аналізу, {name}!</b>

━━━━━━━━━━━━━━━━━━━━━
🔢 <b>Твій ІМТ:</b> {bmi:.1f}
{goal_text}
━━━━━━━━━━━━━━━━━━━━━

🎯 <b>Твоя денна ціль:</b>
🔥 Калорії: <b>{calories} ккал</b>
🥩 Білок: <b>{protein} г</b>
🧈 Жири: <b>{fat} г</b>
🍞 Вуглеводи: <b>{carbs} г</b>

Готовий починати? 💪
"""

BMI_STATUS = {
    "underweight": "⬇️ <b>Категорія:</b> Недостатня вага\n🎯 <b>Мета:</b> Набрати вагу та м'язову масу",
    "normal":      "✅ <b>Категорія:</b> Нормальна вага\n🎯 <b>Мета:</b> Підтримати форму та здоров'я",
    "overweight":  "⬆️ <b>Категорія:</b> Надмірна вага\n🎯 <b>Мета:</b> Схуднути та покращити форму",
    "obese":       "⚠️ <b>Категорія:</b> Ожиріння\n🎯 <b>Мета:</b> Активно знижувати вагу",
}

MAIN_MENU = lambda name, streak: f"""
🏠 <b>Головне меню</b>

Привіт, {name}! 👋
🔥 Стрік: <b>{streak} {'день' if streak == 1 else 'днів' if 2 <= streak <= 4 else 'днів'}</b>

Що робимо сьогодні?
"""

TODAY_PLAN = lambda workout, meals, calories_left: f"""
📅 <b>Твій план на сьогодні</b>

━━━━━━━━━━━━━━━━━━━━━
💪 <b>Тренування:</b>
{workout}

🥗 <b>Харчування:</b>
{meals}

━━━━━━━━━━━━━━━━━━━━━
🎯 Залишилось з'їсти: <b>{calories_left} ккал</b>
"""

WORKOUT_DETAIL = lambda workout: f"""
💪 <b>{workout['name']}</b>

⏱ Тривалість: <b>{workout['duration_min']} хвилин</b>
📝 {workout['description']}

━━━━━━━━━━━━━━━━━━━━━
<b>Вправи:</b>

{workout['exercises_text']}
━━━━━━━━━━━━━━━━━━━━━
"""

MEAL_DETAIL = lambda meal: f"""
🍽 <b>{meal['name']}</b>
📝 {meal['description']}

━━━━━━━━━━━━━━━━━━━━━
🔥 Калорії: <b>{meal['calories']} ккал</b>
🥩 Білок: <b>{meal['protein_g']} г</b>
🧈 Жири: <b>{meal['fat_g']} г</b>
🍞 Вуглеводи: <b>{meal['carbs_g']} г</b>
━━━━━━━━━━━━━━━━━━━━━

<b>Продукти:</b>
{meal['products_text']}
"""

PHOTO_ANALYZING = """
🔍 <b>Аналізую фото...</b>

⏳ Зачекай секунду, ШІ визначає поживну цінність їжі
"""

NUTRITION_RESULT = lambda food, grams, cals, protein, fat, carbs, total_cals, goal_cals: f"""
✅ <b>Розпізнано:</b> {food} ({grams}г)

━━━━━━━━━━━━━━━━━━━━━
🔥 Калорії: <b>{cals} ккал</b>
🥩 Білок: <b>{protein} г</b>
🧈 Жири: <b>{fat} г</b>
🍞 Вуглеводи: <b>{carbs} г</b>
━━━━━━━━━━━━━━━━━━━━━

📊 <b>За сьогодні:</b> {total_cals} / {goal_cals} ккал
{'✅ Ціль досягнута! 🎉' if total_cals >= goal_cals else f'Залишилось: {goal_cals - total_cals:.0f} ккал'}
"""

ASK_FOOD_NAME = """
🤔 <b>Не вдалось точно розпізнати їжу</b>

Напиши назву страви або продукту:
"""

ASK_FOOD_WEIGHT = lambda food: f"""
⚖️ <b>{food}</b>

Вкажи кількість вжитого кнопкою нижче або введи вручну:
• <b>150г</b>
• <b>2 шт</b>
• <b>1 порція</b>
"""

STATS_TEXT = lambda today, summary, goal: f"""
📊 <b>Статистика за сьогодні</b>

━━━━━━━━━━━━━━━━━━━━━
🔥 Калорії: <b>{today['calories']:.0f}</b> / {goal['calories']} ккал {_progress_bar(today['calories'], goal['calories'])}
🥩 Білок:   <b>{today['protein']:.0f}</b> / {goal['protein']} г {_progress_bar(today['protein'], goal['protein'])}
🧈 Жири:    <b>{today['fat']:.0f}</b> / {goal['fat']} г {_progress_bar(today['fat'], goal['fat'])}
🍞 Вуглев.: <b>{today['carbs']:.0f}</b> / {goal['carbs']} г {_progress_bar(today['carbs'], goal['carbs'])}
━━━━━━━━━━━━━━━━━━━━━
🔥 Стрік: <b>{summary['streak']} днів</b>
"""

GOAL_REACHED = """
🎉 <b>Ціль на сьогодні досягнута!</b>

Ти молодець! 💪 Стрік продовжується!
"""

MORNING_NOTIFICATION = lambda name, workout_name, calories, protein, fat, carbs: f"""
☀️ <b>Доброго ранку, {name}!</b>

Новий день — новий крок до мети! 💪

━━━━━━━━━━━━━━━━━━━━━
🏋️ <b>Тренування сьогодні:</b>
{workout_name}

🎯 <b>Денна ціль:</b>
🔥 {calories} ккал  🥩 {protein}г білку
🧈 {fat}г жирів  🍞 {carbs}г вуглев.
━━━━━━━━━━━━━━━━━━━━━

Відкрий меню та починай! 👇
"""

MEASUREMENTS_REMINDER = """
📏 <b>Час оновити заміри</b>

Двічі на тиждень важливо оновлювати прогрес:
• зріст (якщо змінився)
• поточна вага

Натисни кнопку нижче і внеси дані за 20 секунд.
"""

def _progress_bar(current, goal, length=8):
    if goal == 0:
        return "░" * length
    filled = min(int((current / goal) * length), length)
    return "▓" * filled + "░" * (length - filled)
