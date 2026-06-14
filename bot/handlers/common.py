"""
Общие обработчики бота.
"""
from __future__ import annotations

import json
import logging

from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from bot.database.db import db
from bot.utils.keyboards import get_main_menu

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(F.data == "main_menu")
async def back_to_main(callback: CallbackQuery):
    """Возврат в главное меню."""
    await callback.message.edit_text("🏠 Главное меню\n\nВыберите раздел:", reply_markup=None)
    await callback.message.answer("Выберите действие:", reply_markup=get_main_menu())
    await callback.answer()


@router.callback_query(F.data == "no_action")
async def no_action(callback: CallbackQuery):
    """Пустой callback для информационных кнопок."""
    await callback.answer()


@router.message(F.text == "❌ Отмена", StateFilter("*"))
async def cancel_action(message: Message, state: FSMContext):
    """Отмена текущего FSM-действия."""
    current_state = await state.get_state()
    if current_state is not None:
        await state.clear()
    await message.answer("❌ Действие отменено", reply_markup=get_main_menu())


@router.message(Command("id"))
async def cmd_id(message: Message):
    """Показать Telegram ID и сохранить его для профиля юриста при совпадении username."""
    user_id = message.from_user.id
    username = message.from_user.username

    if username:
        lawyers = await db.fetch_all("SELECT id, contacts FROM lawyers WHERE is_active = 1")
        for lawyer in lawyers:
            try:
                contacts = json.loads(lawyer["contacts"] or "{}")
                lawyer_username = str(contacts.get("telegram", "")).lstrip("@")
                if lawyer_username and lawyer_username.lower() == username.lower():
                    await db.execute("UPDATE lawyers SET telegram_id = ? WHERE id = ?", (user_id, lawyer["id"]))
                    await message.answer(
                        "✅ Ваш Telegram ID сохранён для профиля юриста.\n"
                        "Теперь уведомления о новых консультациях будут приходить автоматически.",
                        parse_mode="Markdown",
                    )
                    return
            except Exception as exc:
                logger.debug("Ошибка разбора контактов юриста %s: %s", lawyer["id"], exc)

    await message.answer(
        f"🆔 Ваш числовой ID: `{user_id}`\n"
        f"📝 Ваш username: @{username if username else 'не указан'}\n\n"
        "Если вы юрист, убедитесь, что в вашем профиле указан правильный Telegram username.",
        parse_mode="Markdown",
    )
