"""Entry point: ``python -m app.main`` (long polling)."""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    MenuButtonWebApp,
    WebAppInfo,
)

from .api import BackendApi
from .config import NotConfigured, load_config
from .handlers import create_task, group, private

ALLOWED_UPDATES = ["message", "callback_query", "my_chat_member", "chat_member"]


async def setup_bot(bot: Bot, config) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Boshlash"),
            BotCommand(command="new", description="Topshiriq yaratish"),
            BotCommand(command="tasks", description="Topshiriqlarim"),
            BotCommand(command="notifications", description="Bildirishnomalar"),
            BotCommand(command="profile", description="Profil"),
            BotCommand(command="help", description="Yordam"),
        ],
        scope=BotCommandScopeAllPrivateChats(),
    )
    await bot.set_my_commands(
        [BotCommand(command="reyting", description="Mahallalar ijro reytingi")],
        scope=BotCommandScopeAllGroupChats(),
    )
    if config.webapp_enabled:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Ilova", web_app=WebAppInfo(url=config.webapp_url))
        )
    else:
        logging.warning("TELEGRAM_WEBAPP_URL https:// bilan boshlanmaydi — Mini App tugmalari o'chirilgan.")


async def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    try:
        config = load_config()
    except NotConfigured as exc:
        # Keep the container idle instead of restarting in a loop until .env is filled in.
        logging.warning("Bot ishga tushmadi: %s", exc)
        await asyncio.Event().wait()
        return
    api = BackendApi(config.backend_url, config.bot_secret)
    bot = Bot(config.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))
    dp = Dispatcher(api=api, config=config)
    dp.include_routers(private.router, create_task.router, group.router)

    me = await bot.get_me()
    logging.info("Bot ishga tushdi: @%s", me.username)
    await setup_bot(bot, config)
    try:
        await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)
    finally:
        await api.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
