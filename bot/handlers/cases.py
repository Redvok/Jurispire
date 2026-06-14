"""
Обработчики для работы с юридическими делами.
"""
from __future__ import annotations

import html

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.db import db
from bot.utils.keyboards import get_cases_menu, get_cancel_keyboard, get_main_menu, get_case_status_keyboard
from bot.utils.helpers import get_status_emoji, format_date, parse_db_date, truncate_text, translate_status

router = Router()


class CaseForm(StatesGroup):
    """Состояния формы создания дела."""
    title = State()
    description = State()
    case_type = State()
    client_id = State()


class CaseSearchForm(StatesGroup):
    """Состояние поиска дела."""
    query = State()


@router.message(F.text == "📁 Дела")
async def cases_menu(message: Message):
    """Меню управления делами."""
    await message.answer("📁 Управление делами\n\nВыберите действие:", reply_markup=get_cases_menu())


@router.callback_query(F.data == "case_add")
async def case_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания дела."""
    await callback.message.edit_text("➕ Создание нового дела\n\nВведите название дела:")
    await state.set_state(CaseForm.title)
    await callback.answer()


@router.message(CaseForm.title)
async def case_add_title(message: Message, state: FSMContext):
    """Обработка названия дела."""
    title = message.text.strip()
    if len(title) < 2:
        await message.answer("Название должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(title=title)
    await message.answer("Введите описание дела или отправьте '-' для пропуска:", reply_markup=get_cancel_keyboard())
    await state.set_state(CaseForm.description)


@router.message(CaseForm.description)
async def case_add_description(message: Message, state: FSMContext):
    """Обработка описания дела."""
    description = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(description=description)
    await message.answer("Введите тип дела, например: 'Гражданское', 'Уголовное', 'Административное':")
    await state.set_state(CaseForm.case_type)


@router.message(CaseForm.case_type)
async def case_add_type(message: Message, state: FSMContext):
    """Обработка типа дела и выбор клиента."""
    case_type = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(case_type=case_type)

    clients = await db.fetch_all(
        "SELECT id, name, phone FROM clients WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (message.from_user.id,),
    )

    if not clients:
        await _save_case(message, state, client_id=None)
        return

    text = "Выберите клиента для привязки к делу или отправьте '-' для создания без клиента:\n\n"
    for index, client in enumerate(clients, 1):
        phone = f" — {client['phone']}" if client["phone"] else ""
        text += f"{index}. {client['name']}{phone}\n"

    await state.update_data(client_options={str(index): client["id"] for index, client in enumerate(clients, 1)})
    await message.answer(text, reply_markup=get_cancel_keyboard())
    await state.set_state(CaseForm.client_id)


@router.message(CaseForm.client_id)
async def case_add_client(message: Message, state: FSMContext):
    """Обработка выбора клиента для дела."""
    value = message.text.strip()
    client_id = None
    if value != "-":
        data = await state.get_data()
        client_options = data.get("client_options", {})
        if value not in client_options:
            await message.answer("Введите номер клиента из списка или '-' для пропуска:")
            return
        client_id = int(client_options[value])

    await _save_case(message, state, client_id=client_id)


async def _save_case(message: Message, state: FSMContext, client_id: int | None) -> None:
    """Сохранить дело в БД."""
    data = await state.get_data()
    await db.execute(
        """
        INSERT INTO cases (user_id, client_id, title, description, case_type, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (message.from_user.id, client_id, data["title"], data.get("description"), data.get("case_type"), "active"),
    )
    await message.answer(f"✅ Дело '{html.escape(data['title'])}' успешно создано!", reply_markup=get_main_menu())
    await state.clear()


@router.callback_query(F.data == "case_list")
async def case_list(callback: CallbackQuery):
    """Список дел."""
    cases = await db.fetch_all(
        """
        SELECT c.*, cl.name AS client_name
        FROM cases c
        LEFT JOIN clients cl ON c.client_id = cl.id
        WHERE c.user_id = ?
        ORDER BY c.updated_at DESC
        LIMIT 20
        """,
        (callback.from_user.id,),
    )

    if not cases:
        await callback.message.edit_text(
            "📋 Список дел пуст.\n\nИспользуйте кнопку '➕ Создать дело' для добавления.",
            reply_markup=get_cases_menu(),
        )
        await callback.answer()
        return

    text = "📋 Ваши дела:\n\n"
    builder = InlineKeyboardBuilder()
    for index, case in enumerate(cases, 1):
        status_emoji = get_status_emoji(case["status"])
        text += f"{index}. {status_emoji} {html.escape(case['title'])}\n"
        if case["case_type"]:
            text += f"   📌 Тип: {html.escape(case['case_type'])}\n"
        if case["client_name"]:
            text += f"   👤 Клиент: {html.escape(case['client_name'])}\n"
        if case["description"]:
            text += f"   📝 {html.escape(truncate_text(case['description'], 60))}\n"
        updated_at = parse_db_date(case["updated_at"])
        text += f"   📅 {format_date(updated_at)}\n\n"
        builder.row(InlineKeyboardButton(text=f"📁 {truncate_text(case['title'], 25)}", callback_data=f"case_view_{case['id']}"))

    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("case_view_"))
async def case_view(callback: CallbackQuery):
    """Карточка дела."""
    try:
        case_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID дела")
        return

    await _render_case_detail(callback, case_id)


async def _render_case_detail(callback: CallbackQuery, case_id: int) -> None:
    """Отрисовать карточку дела по ID."""
    case = await db.fetch_one(
        """
        SELECT c.*, cl.name AS client_name
        FROM cases c
        LEFT JOIN clients cl ON c.client_id = cl.id
        WHERE c.id = ? AND c.user_id = ?
        """,
        (case_id, callback.from_user.id),
    )
    if not case:
        await callback.answer("Дело не найдено")
        return

    text = f"📁 <b>{html.escape(case['title'])}</b>\n\n"
    text += f"📌 Статус: {get_status_emoji(case['status'])} {html.escape(translate_status(case['status']))}\n"
    if case["case_type"]:
        text += f"⚖️ Тип: {html.escape(case['case_type'])}\n"
    if case["client_name"]:
        text += f"👤 Клиент: {html.escape(case['client_name'])}\n"
    if case["description"]:
        text += f"\n📝 Описание:\n{html.escape(case['description'])}\n"
    text += f"\n📅 Создано: {format_date(parse_db_date(case['created_at']))}\n"
    text += f"🔄 Обновлено: {format_date(parse_db_date(case['updated_at']))}"

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔄 Изменить статус", callback_data=f"case_status_menu_{case_id}"))
    builder.row(InlineKeyboardButton(text="◀️ К списку дел", callback_data="case_list"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("case_status_menu_"))
async def case_status_menu(callback: CallbackQuery):
    """Показать клавиатуру изменения статуса дела."""
    try:
        case_id = int(callback.data.split("_")[3])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID дела")
        return
    await callback.message.edit_text("Выберите новый статус дела:", reply_markup=get_case_status_keyboard(case_id))
    await callback.answer()


@router.callback_query(F.data.startswith("case_status_"))
async def case_change_status(callback: CallbackQuery):
    """Изменение статуса дела."""
    parts = callback.data.split("_")
    if len(parts) < 4:
        await callback.answer("Ошибка: неверные данные")
        return

    try:
        case_id = int(parts[2])
    except ValueError:
        await callback.answer("Ошибка: неверный ID дела")
        return

    new_status = parts[3]
    if new_status not in {"active", "completed", "archived"}:
        await callback.answer("Ошибка: неизвестный статус")
        return

    await db.execute(
        "UPDATE cases SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
        (new_status, case_id, callback.from_user.id),
    )
    await callback.answer("✅ Статус обновлён")
    await _render_case_detail(callback, case_id)


@router.callback_query(F.data == "case_search")
async def case_search_start(callback: CallbackQuery, state: FSMContext):
    """Начало поиска дела."""
    await callback.message.edit_text("🔍 Поиск дела\n\nВведите название, тип, описание или имя клиента:")
    await state.set_state(CaseSearchForm.query)
    await callback.answer()


@router.message(CaseSearchForm.query)
async def case_search_process(message: Message, state: FSMContext):
    """Обработка поиска дела."""
    query = message.text.strip()
    if len(query) < 2:
        await message.answer("Введите минимум 2 символа для поиска:")
        return

    cases = await db.search_cases(message.from_user.id, query)
    if not cases:
        await message.answer("🔍 Дела не найдены.", reply_markup=get_cases_menu())
        await state.clear()
        return

    text = f"🔍 Результаты поиска по запросу '{html.escape(query)}':\n\n"
    builder = InlineKeyboardBuilder()
    for index, case in enumerate(cases, 1):
        text += f"{index}. {get_status_emoji(case['status'])} {html.escape(case['title'])}\n"
        if case["client_name"]:
            text += f"   👤 {html.escape(case['client_name'])}\n"
        text += "\n"
        builder.row(InlineKeyboardButton(text=f"📁 {truncate_text(case['title'], 25)}", callback_data=f"case_view_{case['id']}"))

    builder.row(InlineKeyboardButton(text="🔍 Новый поиск", callback_data="case_search"))
    builder.row(InlineKeyboardButton(text="◀️ К делам", callback_data="main_menu"))
    await message.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await state.clear()
