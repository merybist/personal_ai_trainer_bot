from typing import Callable, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from app.database import get_pool
from app.services.db_service import UserService


class RegisterUserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ) -> Any:
        user = None
        if isinstance(event, (Message, CallbackQuery)):
            tg_user = event.from_user
            if tg_user and not tg_user.is_bot:
                pool = await get_pool()
                svc = UserService(pool)
                user = await svc.get_user(tg_user.id)
                if not user:
                    await svc.create_or_update_user(
                        tg_user.id,
                        username=tg_user.username,
                        full_name=tg_user.full_name,
                    )
        data["db_user"] = user
        return await handler(event, data)
