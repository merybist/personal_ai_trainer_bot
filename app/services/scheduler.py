import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from aiogram import Bot

from app.config import settings
from app.database import get_pool
from app.services.db_service import UserService, WorkoutService
from app.utils.texts import MORNING_NOTIFICATION, MEASUREMENTS_REMINDER
from app.keyboards.main_kb import main_menu_kb, measurement_reminder_kb

logger = logging.getLogger(__name__)


async def send_morning_notifications(bot: Bot):
    pool = await get_pool()
    users = await pool.fetch(
        "SELECT * FROM users WHERE is_registered = TRUE"
    )

    for user in users:
        try:
            workout_svc = WorkoutService(pool)
            workout = await workout_svc.get_or_assign_today_workout(
                user["id"], user["goal"], user["training_location"]
            )
            workout_name = workout["name"] if workout else "Відпочинок 😴"

            text = MORNING_NOTIFICATION(
                user["name"],
                workout_name,
                user["daily_calories"],
                user["daily_protein_g"],
                user["daily_fat_g"],
                user["daily_carbs_g"],
            )
            await bot.send_message(
                user["id"], text,
                parse_mode="HTML",
                reply_markup=main_menu_kb()
            )
        except Exception as e:
            logger.warning(f"Failed to notify user {user['id']}: {e}")


async def send_measurements_reminders(bot: Bot):
    pool = await get_pool()
    users = await pool.fetch("SELECT * FROM users WHERE is_registered = TRUE")

    for user in users:
        try:
            await bot.send_message(
                user["id"],
                MEASUREMENTS_REMINDER,
                parse_mode="HTML",
                reply_markup=measurement_reminder_kb(),
            )
        except Exception as e:
            logger.warning(f"Failed to send measurements reminder to user {user['id']}: {e}")


def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=settings.TZ)

    scheduler.add_job(
        send_morning_notifications,
        CronTrigger(hour=10, minute=0),
        args=[bot],
        id="morning_notifications",
        replace_existing=True,
    )

    scheduler.add_job(
        send_measurements_reminders,
        CronTrigger(day_of_week="mon,thu", hour=19, minute=0),
        args=[bot],
        id="measurements_reminders",
        replace_existing=True,
    )

    return scheduler
