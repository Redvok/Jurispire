"""
Главный файл запуска Telegram-бота Jurispire.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import suppress

from aiohttp import BasicAuth
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import (
    BOT_TOKEN,
    LOG_FILE,
    LOG_FORMAT,
    LOG_LEVEL,
    PROXY_PASS,
    PROXY_URL,
    PROXY_USER,
    ADMIN_IDS,
)
from bot.database.db import db
from bot.utils.notifications import start_deadline_notification_worker
from bot.handlers import (
    start,
    clients,
    cases,
    documents,
    templates,
    deadlines,
    notifications,
    ai_features,
    admin,
    lawyers,
    common,
)

logging.basicConfig(
    level=LOG_LEVEL,
    format=LOG_FORMAT,
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


def create_bot_session() -> AiohttpSession | None:
    """Создать HTTP-сессию с прокси, если PROXY_URL указан в .env."""
    proxy_url = (PROXY_URL or "").strip()
    proxy_user = (PROXY_USER or "").strip()
    proxy_pass = (PROXY_PASS or "").strip()

    if not proxy_url:
        return None

    if proxy_user and proxy_pass:
        return AiohttpSession(
            proxy=proxy_url,
            proxy_auth=BasicAuth(login=proxy_user, password=proxy_pass),
        )

    return AiohttpSession(proxy=proxy_url)


def create_bot() -> Bot:
    """Создать объект Telegram-бота."""
    session = create_bot_session()
    default_properties = DefaultBotProperties(parse_mode=ParseMode.MARKDOWN)

    if session:
        logger.info("Используется прокси: %s", PROXY_URL)
        return Bot(token=BOT_TOKEN, session=session, default=default_properties)

    logger.info("Прокси не используется, прямое подключение")
    return Bot(token=BOT_TOKEN, default=default_properties)


def register_routers(dp: Dispatcher) -> None:
    """Подключить все роутеры проекта к диспетчеру."""
    routers = [
        start.router,
        clients.router,
        cases.router,
        documents.router,
        templates.router,
        deadlines.router,
        notifications.router,
        ai_features.router,
        admin.router,
        lawyers.router,
        common.router,
    ]

    for router in routers:
        dp.include_router(router)


async def run_notification_worker(bot: Bot) -> None:
    """
    Безопасный запуск фоновой проверки дедлайнов.

    Если внутри worker уведомлений появится ошибка, бот не должен полностью падать.
    Ошибка будет записана в лог, а polling продолжит работу.
    """
    try:
        logger.info("Фоновая проверка дедлайнов запущена")
        await start_deadline_notification_worker(bot)
    except asyncio.CancelledError:
        logger.info("Фоновая проверка дедлайнов остановлена")
        raise
    except Exception:
        logger.exception("Фоновая проверка дедлайнов завершилась с ошибкой")


async def stop_background_task(task: asyncio.Task | None) -> None:
    """Корректно остановить фоновую задачу."""
    if not task:
        return

    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


async def main() -> None:
    """Основная функция запуска бота."""
    bot = create_bot()
    dp = Dispatcher(storage=MemoryStorage())
    notification_task: asyncio.Task | None = None

    try:
        await db.connect()
        logger.info("База данных успешно подключена")

        register_routers(dp)
        dp["admin_ids"] = ADMIN_IDS

        logger.info("Бот Jurispire запускается")
        logger.info("Режим логирования: %s", LOG_LEVEL)
        logger.info("Администраторов: %s", len(ADMIN_IDS))

        notification_task = asyncio.create_task(run_notification_worker(bot))

        await dp.start_polling(bot, skip_updates=True)
    except Exception:
        logger.exception("Критическая ошибка при запуске бота")
    finally:
        logger.info("Бот завершает работу")
        await stop_background_task(notification_task)
        await db.close()
        await bot.session.close()
        logger.info("Бот успешно остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
