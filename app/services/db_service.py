import asyncpg
from datetime import date, timedelta
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def get_user(self, user_id: int) -> Optional[asyncpg.Record]:
        return await self.pool.fetchrow(
            "SELECT * FROM users WHERE id = $1", user_id
        )

    async def create_or_update_user(self, user_id: int, **kwargs):
        cols = ", ".join(kwargs.keys())
        vals = ", ".join(f"${i+2}" for i in range(len(kwargs)))
        updates = ", ".join(f"{k} = EXCLUDED.{k}" for k in kwargs.keys())

        await self.pool.execute(
            f"""INSERT INTO users (id, {cols}, updated_at)
                VALUES ($1, {vals}, NOW())
                ON CONFLICT (id) DO UPDATE SET {updates}, updated_at = NOW()""",
            user_id, *kwargs.values()
        )

    async def update_user(self, user_id: int, **kwargs):
        sets = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(kwargs.keys()))
        await self.pool.execute(
            f"UPDATE users SET {sets}, updated_at = NOW() WHERE id = $1",
            user_id, *kwargs.values()
        )


class WorkoutService:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def get_or_assign_today_workout(self, user_id: int, goal: str, location: str):
        today = date.today()
        existing = await self.pool.fetchrow(
            "SELECT uw.*, wp.name, wp.description, wp.duration_min, wp.exercises "
            "FROM user_workouts uw JOIN workout_plans wp ON uw.workout_plan_id = wp.id "
            "WHERE uw.user_id = $1 AND uw.assigned_date = $2",
            user_id, today
        )
        if existing:
            return existing

        # Get next workout (rotate through available)
        past_ids = await self.pool.fetch(
            "SELECT workout_plan_id FROM user_workouts WHERE user_id = $1 "
            "ORDER BY assigned_date DESC LIMIT 10",
            user_id
        )
        used_ids = [r["workout_plan_id"] for r in past_ids]

        workout = await self.pool.fetchrow(
            "SELECT * FROM workout_plans WHERE goal = $1 AND location = $2 "
            "AND id != ALL($3::int[]) LIMIT 1",
            goal, location, used_ids or []
        )
        if not workout:
            workout = await self.pool.fetchrow(
                "SELECT * FROM workout_plans WHERE goal = $1 AND location = $2 LIMIT 1",
                goal, location
            )
        if not workout:
            return None

        await self.pool.execute(
            "INSERT INTO user_workouts (user_id, workout_plan_id, assigned_date) "
            "VALUES ($1, $2, $3) ON CONFLICT (user_id, assigned_date) DO NOTHING",
            user_id, workout["id"], today
        )
        return workout

    async def complete_workout(self, user_id: int):
        await self.pool.execute(
            "UPDATE user_workouts SET completed = TRUE, completed_at = NOW() "
            "WHERE user_id = $1 AND assigned_date = CURRENT_DATE",
            user_id
        )


class MealService:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def get_today_meals(self, goal: str, is_gym: bool) -> list:
        meal_types = ["breakfast", "lunch", "dinner"]
        if is_gym:
            meal_types.append("pre_workout")
        return await self.pool.fetch(
            "SELECT * FROM meal_plans WHERE goal = $1 AND meal_type = ANY($2::text[]) "
            "ORDER BY CASE meal_type "
            "WHEN 'breakfast' THEN 1 WHEN 'pre_workout' THEN 2 "
            "WHEN 'lunch' THEN 3 WHEN 'dinner' THEN 4 END",
            goal, meal_types
        )


class NutritionService:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def add_log(self, user_id: int, food_name: str, grams: float,
                      calories: float, protein: float, fat: float, carbs: float,
                      photo_file_id: str = None, meal_type: str = "snack"):
        await self.pool.execute(
            """INSERT INTO nutrition_logs
               (user_id, log_date, meal_type, food_name, calories, protein_g, fat_g, carbs_g, photo_file_id)
               VALUES ($1, CURRENT_DATE, $2, $3, $4, $5, $6, $7, $8)""",
            user_id, meal_type, food_name, calories, protein, fat, carbs, photo_file_id
        )
        await self._update_daily_summary(user_id)

    async def _update_daily_summary(self, user_id: int):
        await self.pool.execute(
            """INSERT INTO daily_summaries (user_id, summary_date, total_calories,
               total_protein_g, total_fat_g, total_carbs_g)
               SELECT user_id, log_date,
                      SUM(calories), SUM(protein_g), SUM(fat_g), SUM(carbs_g)
               FROM nutrition_logs
               WHERE user_id = $1 AND log_date = CURRENT_DATE
               GROUP BY user_id, log_date
               ON CONFLICT (user_id, summary_date) DO UPDATE
               SET total_calories = EXCLUDED.total_calories,
                   total_protein_g = EXCLUDED.total_protein_g,
                   total_fat_g = EXCLUDED.total_fat_g,
                   total_carbs_g = EXCLUDED.total_carbs_g""",
            user_id
        )

    async def get_today_totals(self, user_id: int) -> dict:
        row = await self.pool.fetchrow(
            """SELECT COALESCE(SUM(calories), 0) as calories,
                      COALESCE(SUM(protein_g), 0) as protein,
                      COALESCE(SUM(fat_g), 0) as fat,
                      COALESCE(SUM(carbs_g), 0) as carbs
               FROM nutrition_logs WHERE user_id = $1 AND log_date = CURRENT_DATE""",
            user_id
        )
        return dict(row) if row else {"calories": 0, "protein": 0, "fat": 0, "carbs": 0}

    async def check_and_update_streak(self, user_id: int, goal_calories: int) -> bool:
        totals = await self.get_today_totals(user_id)
        goal_reached = totals["calories"] >= goal_calories * 0.85

        if goal_reached:
            user = await self.pool.fetchrow(
                "SELECT streak_days, last_streak_date FROM users WHERE id = $1", user_id
            )
            today = date.today()
            if user["last_streak_date"] == today - timedelta(days=1):
                new_streak = (user["streak_days"] or 0) + 1
            elif user["last_streak_date"] != today:
                new_streak = 1
            else:
                return False  # Already counted today

            await self.pool.execute(
                "UPDATE users SET streak_days = $2, last_streak_date = $3 WHERE id = $1",
                user_id, new_streak, today
            )
            await self.pool.execute(
                "UPDATE daily_summaries SET goal_reached = TRUE "
                "WHERE user_id = $1 AND summary_date = CURRENT_DATE",
                user_id
            )
            return True
        return False

    async def learn_food(self, food_name: str, calories_per_100g: float,
                          protein_per_100g: float, fat_per_100g: float, carbs_per_100g: float):
        await self.pool.execute(
            """INSERT INTO food_knowledge
               (food_name, calories_per_100g, protein_per_100g, fat_per_100g, carbs_per_100g)
               VALUES ($1, $2, $3, $4, $5)
               ON CONFLICT (food_name) DO UPDATE
               SET times_recognized = food_knowledge.times_recognized + 1,
                   updated_at = NOW()""",
            food_name, calories_per_100g, protein_per_100g, fat_per_100g, carbs_per_100g
        )
