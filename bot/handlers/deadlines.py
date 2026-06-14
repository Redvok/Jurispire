"""
Обработчики для работы с дедлайнами и задачами.
"""
from __future__ import annotations

import html
from datetime import datetime

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.db import db
from bot.utils.keyboards import get_deadlines_menu, get_cancel_keyboard, get_main_menu
from bot.utils.helpers import format_date, parse_db_date, truncate_text

router = Router()


class DeadlineForm(StatesGroup):
    """Состояния формы добавления дедлайна."""
    title = State()
    description = State()
    deadline_date = State()
    case_id = State()


@router.message(F.text == "⏰ Дедлайны")
async def deadlines_menu(message: Message):
    """Меню управления дедлайнами."""
    await message.answer("⏰ Управление дедлайнами и задачами\n\nВыберите действие:", reply_markup=get_deadlines_menu())


@router.callback_query(F.data == "deadline_add")
async def deadline_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления дедлайна."""
    await callback.message.edit_text("➕ Добавление нового дедлайна\n\nВведите название задачи/дедлайна:")
    await state.set_state(DeadlineForm.title)
    await callback.answer()


@router.message(DeadlineForm.title)
async def deadline_add_title(message: Message, state: FSMContext):
    """Обработка названия дедлайна."""
    title = message.text.strip()
    if len(title) < 2:
        await message.answer("Название должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(title=title)
    await message.answer("Введите описание или отправьте '-' для пропуска:", reply_markup=get_cancel_keyboard())
    await state.set_state(DeadlineForm.description)


@router.message(DeadlineForm.description)
async def deadline_add_description(message: Message, state: FSMContext):
    """Обработка описания дедлайна."""
    description = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(description=description)
    await message.answer(
        "Введите дату и время дедлайна в формате ДД.ММ.ГГГГ ЧЧ:ММ\n"
        "Например: 25.12.2026 14:30\n"
        "Или только дату: 25.12.2026"
    )
    await state.set_state(DeadlineForm.deadline_date)


@router.message(DeadlineForm.deadline_date)
async def deadline_add_date(message: Message, state: FSMContext):
    """Обработка даты дедлайна."""
    try:
        date_str = message.text.strip()
        if len(date_str) == 10:
            deadline_date = datetime.strptime(date_str, "%d.%m.%Y")
        else:
            deadline_date = datetime.strptime(date_str, "%d.%m.%Y %H:%M")
    except ValueError:
        await message.answer("❌ Неверный формат даты. Используйте ДД.ММ.ГГГГ ЧЧ:ММ или ДД.ММ.ГГГГ")
        return

    await state.update_data(deadline_date=deadline_date.isoformat())

    cases = await db.fetch_all(
        "SELECT id, title FROM cases WHERE user_id = ? ORDER BY updated_at DESC LIMIT 20",
        (message.from_user.id,),
    )
    if not cases:
        await _save_deadline(message, state, case_id=None)
        return

    text = "Выберите дело для привязки дедлайна или отправьте '-' для пропуска:\n\n"
    for index, case in enumerate(cases, 1):
        text += f"{index}. {case['title']}\n"
    await state.update_data(case_options={str(index): case["id"] for index, case in enumerate(cases, 1)})
    await message.answer(text, reply_markup=get_cancel_keyboard())
    await state.set_state(DeadlineForm.case_id)


@router.message(DeadlineForm.case_id)
async def deadline_add_case(message: Message, state: FSMContext):
    """Обработка выбора дела для дедлайна."""
    value = message.text.strip()
    case_id = None
    if value != "-":
        data = await state.get_data()
        options = data.get("case_options", {})
        if value not in options:
            await message.answer("Введите номер дела из списка или '-' для пропуска:")
            return
        case_id = int(options[value])
    await _save_deadline(message, state, case_id=case_id)


async def _save_deadline(message: Message, state: FSMContext, case_id: int | None) -> None:
    """Сохранить дедлайн."""
    data = await state.get_data()
    await db.execute(
        """
        INSERT INTO deadlines (user_id, case_id, title, description, deadline_date, is_completed)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (message.from_user.id, case_id, data["title"], data.get("description"), data["deadline_date"], 0),
    )
    await message.answer(
        f"✅ Дедлайн '{html.escape(data['title'])}' успешно добавлен!\n"
        f"📅 Дата: {format_date(parse_db_date(data['deadline_date']))}",
        reply_markup=get_main_menu(),
    )
    await state.clear()


@router.callback_query(F.data == "deadline_list")
async def deadline_list(callback: CallbackQuery):
    """Список активных дедлайнов."""
    deadlines = await db.fetch_all(
        """
        SELECT d.*, c.title AS case_title
        FROM deadlines d
        LEFT JOIN cases c ON d.case_id = c.id
        WHERE d.user_id = ? AND d.is_completed = 0
        ORDER BY d.deadline_date ASC
        LIMIT 20
        """,
        (callback.from_user.id,),
    )

    if not deadlines:
        await callback.message.edit_text("📋 Активных дедлайнов нет.", reply_markup=get_deadlines_menu())
        await callback.answer()
        return

    text = "⏰ Активные дедлайны:\n\n"
    builder = InlineKeyboardBuilder()
    now = datetime.now()
    for index, deadline in enumerate(deadlines, 1):
        deadline_date = parse_db_date(deadline["deadline_date"]) or now
        is_overdue = deadline_date < now
        emoji = "🔴" if is_overdue else "🟡"
        text += f"{index}. {emoji} {html.escape(deadline['title'])}\n"
        if deadline["case_title"]:
            text += f"   📁 Дело: {html.escape(deadline['case_title'])}\n"
        if deadline["description"]:
            text += f"   📝 {html.escape(truncate_text(deadline['description'], 60))}\n"
        text += f"   📅 {format_date(deadline_date)}\n"
        if is_overdue:
            text += "   ⚠️ Просрочено!\n"
        text += "\n"
        builder.row(InlineKeyboardButton(text=f"✅ Выполнено: {truncate_text(deadline['title'], 20)}", callback_data=f"deadline_done_{deadline['id']}"))

    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("deadline_done_"))
async def deadline_mark_done(callback: CallbackQuery):
    """Отметить дедлайн выполненным."""
    try:
        deadline_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID дедлайна")
        return

    await db.execute(
        "UPDATE deadlines SET is_completed = 1 WHERE id = ? AND user_id = ?",
        (deadline_id, callback.from_user.id),
    )
    await callback.answer("✅ Дедлайн отмечен выполненным")
    await deadline_list(callback)


@router.callback_query(F.data == "deadline_completed")
async def deadline_completed_list(callback: CallbackQuery):
    """Список выполненных дедлайнов."""
    deadlines = await db.fetch_all(
        """
        SELECT d.*, c.title AS case_title
        FROM deadlines d
        LEFT JOIN cases c ON d.case_id = c.id
        WHERE d.user_id = ? AND d.is_completed = 1
        ORDER BY d.deadline_date DESC
        LIMIT 20
        """,
        (callback.from_user.id,),
    )

    if not deadlines:
        await callback.message.edit_text("📋 Выполненных дедлайнов нет.", reply_markup=get_deadlines_menu())
        await callback.answer()
        return

    text = "✅ Выполненные дедлайны:\n\n"
    for index, deadline in enumerate(deadlines, 1):
        deadline_date = parse_db_date(deadline["deadline_date"])
        text += f"{index}. ✅ {html.escape(deadline['title'])}\n"
        if deadline["case_title"]:
            text += f"   📁 Дело: {html.escape(deadline['case_title'])}\n"
        text += f"   📅 {format_date(deadline_date)}\n\n"

    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=get_deadlines_menu())
    await callback.answer()
