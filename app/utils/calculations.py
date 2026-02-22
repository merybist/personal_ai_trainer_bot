def calculate_bmi(weight_kg: float, height_cm: float) -> float:
    height_m = height_cm / 100
    return round(weight_kg / (height_m ** 2), 1)


def get_bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return "underweight"
    elif bmi < 25:
        return "normal"
    elif bmi < 30:
        return "overweight"
    else:
        return "obese"


def get_goal_from_bmi(bmi: float) -> str:
    cat = get_bmi_category(bmi)
    return {
        "underweight": "gain_weight",
        "normal": "maintain",
        "overweight": "lose_weight",
        "obese": "lose_weight",
    }[cat]


def calculate_daily_macros(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    lifestyle: str,
    goal: str,
) -> dict:
    """Calculate BMR (Mifflin-St Jeor) → TDEE → adjust for goal."""
    if gender == "male":
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    activity_factors = {
        "sedentary": 1.2,
        "moderate": 1.375,
        "active": 1.55,
    }
    tdee = bmr * activity_factors.get(lifestyle, 1.375)

    if goal == "lose_weight":
        calories = int(tdee * 0.8)
        protein = int(weight_kg * 2.0)
        fat = int(calories * 0.25 / 9)
    elif goal == "gain_weight":
        calories = int(tdee * 1.15)
        protein = int(weight_kg * 2.2)
        fat = int(calories * 0.28 / 9)
    else:  # maintain
        calories = int(tdee)
        protein = int(weight_kg * 1.8)
        fat = int(calories * 0.3 / 9)

    fat_cals = fat * 9
    protein_cals = protein * 4
    carbs = int((calories - fat_cals - protein_cals) / 4)
    carbs = max(carbs, 50)

    return {
        "calories": calories,
        "protein": protein,
        "fat": fat,
        "carbs": carbs,
    }
