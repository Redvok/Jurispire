"""
Обработчики для работы с клиентами.
"""
from __future__ import annotations

import html

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.db import db
from bot.utils.keyboards import get_clients_menu, get_cancel_keyboard, get_main_menu
from bot.utils.helpers import truncate_text

router = Router()


class ClientForm(StatesGroup):
    """Состояния формы добавления клиента."""
    name = State()
    phone = State()
    email = State()
    address = State()
    notes = State()


class ClientSearchForm(StatesGroup):
    """Состояние поиска клиента."""
    query = State()


@router.message(F.text == "👥 Клиенты")
async def clients_menu(message: Message):
    """Меню управления клиентами."""
    await message.answer("👥 Управление клиентами\n\nВыберите действие:", reply_markup=get_clients_menu())


@router.callback_query(F.data == "client_add")
async def client_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления клиента."""
    await callback.message.edit_text("➕ Добавление нового клиента\n\nВведите ФИО клиента:")
    await state.set_state(ClientForm.name)
    await callback.answer()


@router.message(ClientForm.name)
async def client_add_name(message: Message, state: FSMContext):
    """Обработка имени клиента."""
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("ФИО должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(name=name)
    await message.answer("Введите телефон клиента или отправьте '-' для пропуска:", reply_markup=get_cancel_keyboard())
    await state.set_state(ClientForm.phone)


@router.message(ClientForm.phone)
async def client_add_phone(message: Message, state: FSMContext):
    """Обработка телефона клиента."""
    phone = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(phone=phone)
    await message.answer("Введите email клиента или отправьте '-' для пропуска:")
    await state.set_state(ClientForm.email)


@router.message(ClientForm.email)
async def client_add_email(message: Message, state: FSMContext):
    """Обработка email клиента."""
    email = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(email=email)
    await message.answer("Введите адрес клиента или отправьте '-' для пропуска:")
    await state.set_state(ClientForm.address)


@router.message(ClientForm.address)
async def client_add_address(message: Message, state: FSMContext):
    """Обработка адреса клиента."""
    address = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(address=address)
    await message.answer("Введите примечания или отправьте '-' для пропуска:")
    await state.set_state(ClientForm.notes)


@router.message(ClientForm.notes)
async def client_add_notes(message: Message, state: FSMContext):
    """Завершение добавления клиента."""
    notes = message.text.strip() if message.text.strip() != "-" else None
    data = await state.get_data()

    await db.execute(
        """
        INSERT INTO clients (user_id, name, phone, email, address, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (message.from_user.id, data["name"], data.get("phone"), data.get("email"), data.get("address"), notes),
    )

    await message.answer(f"✅ Клиент '{html.escape(data['name'])}' успешно добавлен!", reply_markup=get_main_menu())
    await state.clear()


@router.callback_query(F.data == "client_list")
async def client_list(callback: CallbackQuery):
    """Список клиентов."""
    clients = await db.fetch_all(
        "SELECT * FROM clients WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (callback.from_user.id,),
    )

    if not clients:
        await callback.message.edit_text(
            "📋 Список клиентов пуст.\n\nИспользуйте кнопку '➕ Добавить клиента' для добавления.",
            reply_markup=get_clients_menu(),
        )
        await callback.answer()
        return

    text = "📋 Ваши клиенты:\n\n"
    builder = InlineKeyboardBuilder()
    for index, client in enumerate(clients, 1):
        text += f"{index}. {html.escape(client['name'])}\n"
        if client["phone"]:
            text += f"   📞 {html.escape(client['phone'])}\n"
        if client["email"]:
            text += f"   📧 {html.escape(client['email'])}\n"
        text += "\n"
        builder.row(InlineKeyboardButton(text=f"👤 {truncate_text(client['name'], 25)}", callback_data=f"client_view_{client['id']}"))

    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    await callback.message.edit_text(text, reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("client_view_"))
async def client_view(callback: CallbackQuery):
    """Карточка клиента."""
    try:
        client_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID клиента")
        return

    client = await db.fetch_one("SELECT * FROM clients WHERE id = ? AND user_id = ?", (client_id, callback.from_user.id))
    if not client:
        await callback.answer("Клиент не найден")
        return

    text = f"👤 <b>{html.escape(client['name'])}</b>\n\n"
    if client["phone"]:
        text += f"📞 Телефон: {html.escape(client['phone'])}\n"
    if client["email"]:
        text += f"📧 Email: {html.escape(client['email'])}\n"
    if client["address"]:
        text += f"📍 Адрес: {html.escape(client['address'])}\n"
    if client["notes"]:
        text += f"📝 Примечания: {html.escape(client['notes'])}\n"

    cases = await db.fetch_all("SELECT id, title, status FROM cases WHERE client_id = ? AND user_id = ?", (client_id, callback.from_user.id))
    if cases:
        text += "\n📁 Дела клиента:\n"
        for case in cases[:10]:
            text += f"• {html.escape(case['title'])} ({html.escape(case['status'])})\n"

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="◀️ К списку клиентов", callback_data="client_list"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "client_search")
async def client_search_start(callback: CallbackQuery, state: FSMContext):
    """Начало поиска клиента."""
    await callback.message.edit_text("🔍 Поиск клиента\n\nВведите имя, телефон, email или заметку для поиска:")
    await state.set_state(ClientSearchForm.query)
    await callback.answer()


@router.message(ClientSearchForm.query)
async def client_search_process(message: Message, state: FSMContext):
    """Обработка поиска клиента."""
    query = message.text.strip()
    if len(query) < 2:
        await message.answer("Введите минимум 2 символа для поиска:")
        return

    clients = await db.search_clients(message.from_user.id, query)
    if not clients:
        await message.answer("🔍 Клиенты не найдены.", reply_markup=get_clients_menu())
        await state.clear()
        return

    text = f"🔍 Результаты поиска по запросу '{html.escape(query)}':\n\n"
    builder = InlineKeyboardBuilder()
    for index, client in enumerate(clients, 1):
        text += f"{index}. {html.escape(client['name'])}\n"
        if client["phone"]:
            text += f"   📞 {html.escape(client['phone'])}\n"
        if client["email"]:
            text += f"   📧 {html.escape(client['email'])}\n"
        text += "\n"
        builder.row(InlineKeyboardButton(text=f"👤 {truncate_text(client['name'], 25)}", callback_data=f"client_view_{client['id']}"))

    builder.row(InlineKeyboardButton(text="🔍 Новый поиск", callback_data="client_search"))
    builder.row(InlineKeyboardButton(text="◀️ К клиентам", callback_data="main_menu"))
    await message.answer(text, reply_markup=builder.as_markup())
    await state.clear()
