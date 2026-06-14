"""
Фоновая проверка дедлайнов и создание уведомлений.

Модуль отвечает за автоматические напоминания пользователям:
- за 3 дня до дедлайна;
- за 24 часа до дедлайна;
- после наступления просрочки.

Уведомления сохраняются в таблицу notifications и дополнительно отправляются
пользователю личным сообщением в Telegram.
"""
from __future__ import annotations

import asyncio
import html
import logging
from datetime import datetime
from typing import Optional

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError

from config import NOTIFICATION_CHECK_INTERVAL
from bot.database.db import db
from bot.utils.helpers import format_date, parse_db_date, truncate_text

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = max(60, int(NOTIFICATION_CHECK_INTERVAL or 300))
SECONDS_IN_DAY = 24 * 60 * 60


async def start_deadline_notification_worker(bot: Bot) -> None:
    """Запустить бесконечную фоновую проверку дедлайнов."""
    logger.info("Фоновая проверка дедлайнов запущена")

    try:
        while True:
            await check_deadline_notifications(bot)
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)
    except asyncio.CancelledError:
        logger.info("Фоновая проверка дедлайнов остановлена")
        raise
    except Exception:
        logger.exception("Фоновая проверка дедлайнов завершилась с ошибкой")


async def check_deadline_notifications(bot: Bot) -> None:
    """Проверить активные дедлайны и создать недостающие уведомления."""
    now = datetime.now()
    deadlines = await db.fetch_all(
        """
        SELECT d.*, c.title AS case_title
        FROM deadlines d
        LEFT JOIN cases c ON d.case_id = c.id
        WHERE d.is_completed = 0
        ORDER BY d.deadline_date ASC
        """
    )

    for deadline in deadlines:
        deadline_date = parse_db_date(deadline["deadline_date"])
        if not deadline_date:
            continue

        reminder_key = _get_reminder_key(deadline_date, now)
        if not reminder_key:
            continue

        notification_text = _build_deadline_message(deadline, deadline_date, reminder_key)
        was_created = await _create_notification_once(
            user_id=int(deadline["user_id"]),
            message=notification_text,
            notification_type="deadline",
            related_table="deadlines",
            related_id=int(deadline["id"]),
            remind_key=reminder_key,
        )

        if was_created:
            await _send_notification(bot, int(deadline["user_id"]), notification_text)


def _get_reminder_key(deadline_date: datetime, now: datetime) -> Optional[str]:
    """Определить тип напоминания для дедлайна."""
    seconds_left = (deadline_date - now).total_seconds()

    if seconds_left < 0:
        return "overdue"
    if seconds_left <= SECONDS_IN_DAY:
        return "24h"
    if seconds_left <= 3 * SECONDS_IN_DAY:
        return "3d"

    return None


def _build_deadline_message(deadline, deadline_date: datetime, reminder_key: str) -> str:
    """Сформировать текст уведомления о дедлайне."""
    title = str(deadline["title"])
    case_title = deadline["case_title"]
    description = deadline["description"]

    if reminder_key == "overdue":
        header = "🔴 Дедлайн просрочен"
        hint = "Срок уже наступил. Проверьте задачу и отметьте её выполненной, если она закрыта."
    elif reminder_key == "24h":
        header = "🟡 До дедлайна меньше 24 часов"
        hint = "Рекомендуется завершить задачу или подготовить необходимые документы."
    else:
        header = "🔵 Дедлайн через 3 дня"
        hint = "Проверьте готовность материалов и запланируйте выполнение задачи."

    lines = [
        f"{header}",
        f"Задача: {title}",
        f"Дата: {format_date(deadline_date)}",
    ]

    if case_title:
        lines.append(f"Дело: {case_title}")
    if description:
        lines.append(f"Описание: {truncate_text(str(description), 120)}")

    lines.append(hint)
    return "\n".join(lines)


async def _create_notification_once(
    user_id: int,
    message: str,
    notification_type: str,
    related_table: str,
    related_id: int,
    remind_key: str,
) -> bool:
    """Создать уведомление один раз для конкретного дедлайна и периода."""
    cursor = await db.execute(
        """
        INSERT OR IGNORE INTO notifications (
            user_id, message, notification_type, is_read,
            related_table, related_id, remind_key
        )
        VALUES (?, ?, ?, 0, ?, ?, ?)
        """,
        (user_id, message, notification_type, related_table, related_id, remind_key),
    )
    return cursor.rowcount > 0


async def _send_notification(bot: Bot, user_id: int, message: str) -> None:
    """Отправить уведомление пользователю в Telegram."""
    safe_message = html.escape(message)
    text = f"🔔 <b>Уведомление</b>\n\n{safe_message}"

    try:
        await bot.send_message(user_id, text, parse_mode=ParseMode.HTML)
    except TelegramAPIError as exc:
        logger.warning("Не удалось отправить уведомление пользователю %s: %s", user_id, exc)
