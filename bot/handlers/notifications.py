"""
Обработчики для работы с уведомлениями.
"""
from __future__ import annotations

import html

from aiogram import Router, F
from aiogram.enums import ParseMode
from aiogram.types import Message

from bot.database.db import db
from bot.utils.keyboards import get_main_menu
from bot.utils.helpers import format_date, parse_db_date

router = Router()


@router.message(F.text == "🔔 Уведомления")
async def notifications_menu(message: Message):
    """Показать уведомления пользователя."""
    unread_notifications = await db.fetch_all(
        """
        SELECT * FROM notifications
        WHERE user_id = ? AND is_read = 0
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (message.from_user.id,),
    )

    if unread_notifications:
        await _show_unread_notifications(message, unread_notifications)
        return

    recent_notifications = await db.fetch_all(
        """
        SELECT * FROM notifications
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (message.from_user.id,),
    )

    if not recent_notifications:
        await message.answer(
            "🔔 Уведомлений пока нет.\n\n"
            "Когда по дедлайнам появятся напоминания, они будут отображаться здесь.",
            reply_markup=get_main_menu(),
        )
        return

    text = _format_notifications("🔔 Последние уведомления", recent_notifications, show_read_status=True)
    await message.answer(text, parse_mode=ParseMode.HTML, reply_markup=get_main_menu())


async def _show_unread_notifications(message: Message, notifications) -> None:
    """Показать и отметить непрочитанные уведомления как прочитанные."""
    text = _format_notifications("🔔 Новые уведомления", notifications, show_read_status=False)
    notification_ids = tuple(notification["id"] for notification in notifications)

    placeholders = ",".join("?" for _ in notification_ids)
    await db.execute(
        f"UPDATE notifications SET is_read = 1 WHERE id IN ({placeholders}) AND user_id = ?",
        (*notification_ids, message.from_user.id),
    )

    await message.answer(text, parse_mode=ParseMode.HTML, reply_markup=get_main_menu())


def _format_notifications(title: str, notifications, show_read_status: bool) -> str:
    """Сформировать HTML-текст списка уведомлений."""
    text = f"{html.escape(title)}:\n\n"

    for index, notification in enumerate(notifications, 1):
        created_at = parse_db_date(notification["created_at"])
        status = "✅ Прочитано\n" if show_read_status and notification["is_read"] else ""
        notification_type = _translate_notification_type(notification["notification_type"])

        text += f"{index}. <b>{notification_type}</b>\n"
        text += f"{html.escape(notification['message'])}\n"
        text += f"📅 {format_date(created_at)}\n"
        text += status
        text += "\n"

    if not show_read_status:
        text += "Все показанные уведомления отмечены как прочитанные."

    return text


def _translate_notification_type(notification_type: str | None) -> str:
    """Перевести технический тип уведомления в понятный текст."""
    types = {
        "deadline": "Дедлайн",
        "consultation": "Консультация",
        "system": "Система",
    }
    return types.get(notification_type or "system", "Система")
