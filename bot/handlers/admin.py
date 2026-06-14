"""
Админские функции бота Jurispire.
"""
from __future__ import annotations

import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.database.db import db
from bot.utils.keyboards import get_admin_lawyers_menu, get_main_menu, get_consultation_status_keyboard, get_cancel_keyboard
from bot.utils.helpers import format_price, format_rating, format_date, parse_db_date, validate_lawyer_data, split_into_chunks, translate_status
from config import ADMIN_IDS

router = Router()
logger = logging.getLogger(__name__)


class AdminLawyerForm(StatesGroup):
    """Состояния формы добавления юриста."""
    full_name = State()
    specialization = State()
    city = State()
    experience_years = State()
    price_consultation = State()
    price_document = State()
    contacts_phone = State()
    contacts_telegram = State()
    contacts_email = State()
    description = State()


class AdminEditLawyer(StatesGroup):
    """Состояния редактирования юриста."""
    lawyer_id = State()
    field = State()
    new_value = State()


class AdminVerifyLawyer(StatesGroup):
    """Состояние верификации юриста."""
    lawyer_id = State()


class AdminDeactivateLawyer(StatesGroup):
    """Состояние деактивации юриста."""
    lawyer_id = State()


def _is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def _deny(callback_or_message):
    if isinstance(callback_or_message, CallbackQuery):
        await callback_or_message.answer("У вас нет прав")
    else:
        await callback_or_message.answer("У вас нет прав для этой команды.")


@router.message(Command("admin"))
async def admin_menu(message: Message):
    """Админское меню."""
    if not _is_admin(message.from_user.id):
        await _deny(message)
        return

    await message.answer(
        "🔧 **Админ-панель Jurispire**\n\nВыберите раздел для управления:",
        reply_markup=get_admin_lawyers_menu(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "admin_back")
async def admin_back_handler(callback: CallbackQuery):
    """Возврат в админ-панель."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return
    await callback.message.edit_text(
        "🔧 **Админ-панель Jurispire**\n\nВыберите раздел для управления:",
        reply_markup=get_admin_lawyers_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "admin_lawyer_list")
async def admin_lawyer_list_handler(callback: CallbackQuery):
    """Список всех юристов."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return

    lawyers = await db.fetch_all("SELECT * FROM lawyers ORDER BY created_at DESC LIMIT 30")
    if not lawyers:
        await callback.message.edit_text("📋 **Список юристов пуст.**", parse_mode="Markdown", reply_markup=get_admin_lawyers_menu())
        await callback.answer()
        return

    text = "📋 **Все юристы:**\n\n"
    for index, lawyer in enumerate(lawyers, 1):
        status = "✅ Активен" if lawyer["is_active"] else "❌ Неактивен"
        verified = "✅ Верифицирован" if lawyer["is_verified"] else "❌ Не верифицирован"
        text += f"{index}. **{lawyer['full_name']}** (ID: {lawyer['id']})\n"
        text += f"   📍 {lawyer['city']} | {lawyer['specialization'][:40]}{'...' if len(lawyer['specialization']) > 40 else ''}\n"
        text += f"   💰 {format_price(lawyer['price_consultation'])} | ⭐ {format_rating(lawyer['rating'])}\n"
        text += f"   📊 {status} | {verified}\n\n"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад в админ-панель", callback_data="admin_back")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="main_menu")],
    ])
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data == "admin_lawyer_add")
async def admin_add_lawyer_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления юриста."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return

    await callback.message.edit_text("➕ **Добавление нового юриста**\n\nВведите ФИО юриста:", parse_mode="Markdown")
    await state.set_state(AdminLawyerForm.full_name)
    await callback.answer()


@router.message(AdminLawyerForm.full_name)
async def process_lawyer_full_name(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id):
        await _deny(message)
        await state.clear()
        return
    full_name = message.text.strip()
    if len(full_name) < 2:
        await message.answer("ФИО должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(full_name=full_name)
    await message.answer("Введите специализацию через запятую, например: 'Недвижимость, Семейное право':")
    await state.set_state(AdminLawyerForm.specialization)


@router.message(AdminLawyerForm.specialization)
async def process_lawyer_specialization(message: Message, state: FSMContext):
    specialization = message.text.strip()
    if len(specialization) < 2:
        await message.answer("Специализация должна содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(specialization=specialization)
    await message.answer("Введите город:")
    await state.set_state(AdminLawyerForm.city)


@router.message(AdminLawyerForm.city)
async def process_lawyer_city(message: Message, state: FSMContext):
    city = message.text.strip()
    if len(city) < 2:
        await message.answer("Город должен содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(city=city)
    await message.answer("Введите опыт работы в годах, числом. Если менее года — 0:")
    await state.set_state(AdminLawyerForm.experience_years)


@router.message(AdminLawyerForm.experience_years)
async def process_lawyer_experience(message: Message, state: FSMContext):
    try:
        experience = int(message.text.strip())
        if experience < 0:
            raise ValueError
    except ValueError:
        await message.answer("Введите неотрицательное число, например: 5")
        return
    await state.update_data(experience_years=experience)
    await message.answer("Введите цену консультации в рублях, числом:")
    await state.set_state(AdminLawyerForm.price_consultation)


@router.message(AdminLawyerForm.price_consultation)
async def process_lawyer_price_consultation(message: Message, state: FSMContext):
    try:
        price = int(message.text.strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Введите положительное число, например: 2000")
        return
    await state.update_data(price_consultation=price)
    await message.answer("Введите цену за документ в рублях или '-' если услуга не указана:")
    await state.set_state(AdminLawyerForm.price_document)


@router.message(AdminLawyerForm.price_document)
async def process_lawyer_price_document(message: Message, state: FSMContext):
    value = message.text.strip()
    if value == "-":
        price_document = None
    else:
        try:
            price_document = int(value)
            if price_document <= 0:
                raise ValueError
        except ValueError:
            await message.answer("Введите положительное число или '-':")
            return
    await state.update_data(price_document=price_document)
    await message.answer("Введите телефон юриста или '-' если телефона нет:", reply_markup=get_cancel_keyboard())
    await state.set_state(AdminLawyerForm.contacts_phone)


@router.message(AdminLawyerForm.contacts_phone)
async def process_lawyer_contacts_phone(message: Message, state: FSMContext):
    value = message.text.strip()
    phone = None if value == "-" else value
    await state.update_data(contacts_phone=phone)
    await message.answer("Введите Telegram username юриста без @ или '-' если нет:", parse_mode=None)
    await state.set_state(AdminLawyerForm.contacts_telegram)


@router.message(AdminLawyerForm.contacts_telegram)
async def process_lawyer_contacts_telegram(message: Message, state: FSMContext):
    value = message.text.strip()
    telegram_username = None if value == "-" else value.lstrip("@")
    await state.update_data(contacts_telegram=telegram_username)
    await message.answer("Введите email юриста или '-' если нет:", parse_mode=None)
    await state.set_state(AdminLawyerForm.contacts_email)


@router.message(AdminLawyerForm.contacts_email)
async def process_lawyer_contacts_email(message: Message, state: FSMContext):
    value = message.text.strip()
    email = None if value == "-" else value
    await state.update_data(contacts_email=email)
    await message.answer("Введите описание юриста или '-' для пропуска:")
    await state.set_state(AdminLawyerForm.description)


@router.message(AdminLawyerForm.description)
async def process_lawyer_description(message: Message, state: FSMContext):
    description = message.text.strip() if message.text.strip() != "-" else None
    data = await state.get_data()

    contacts = {
        "phone": data.get("contacts_phone"),
        "telegram": data.get("contacts_telegram"),
        "email": data.get("contacts_email"),
    }
    contacts = {key: value for key, value in contacts.items() if value}

    lawyer_data = {
        "full_name": data["full_name"],
        "specialization": data["specialization"],
        "city": data["city"],
        "experience_years": data.get("experience_years", 0),
        "price_consultation": data["price_consultation"],
        "price_document": data.get("price_document"),
        "contacts": contacts,
        "description": description,
        "is_verified": True,
        "is_active": True,
    }

    errors = validate_lawyer_data(lawyer_data)
    if errors:
        await message.answer("❌ **Ошибки в данных:**\n\n" + "\n".join(f"• {error}" for error in errors), parse_mode="Markdown")
        return

    try:
        cursor = await db.add_lawyer(lawyer_data)
        lawyer_id = cursor.lastrowid
        await message.answer(
            f"✅ **Юрист {data['full_name']} успешно добавлен!**\n\n"
            f"**ID:** {lawyer_id}\n"
            f"**Специализация:** {data['specialization']}\n"
            f"**Город:** {data['city']}\n"
            f"**Цена консультации:** {format_price(data['price_consultation'])}",
            parse_mode="Markdown",
            reply_markup=get_admin_lawyers_menu(),
        )
    except Exception as exc:
        logger.exception("Ошибка при добавлении юриста")
        await message.answer(f"❌ Ошибка при добавлении юриста: {exc}", reply_markup=get_admin_lawyers_menu())

    await state.clear()


@router.callback_query(F.data == "admin_lawyer_edit")
async def admin_lawyer_edit_start(callback: CallbackQuery, state: FSMContext):
    """Начало редактирования юриста."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return
    await callback.message.edit_text("✏️ **Редактирование юриста**\n\nВведите ID юриста:", parse_mode="Markdown")
    await state.set_state(AdminEditLawyer.lawyer_id)
    await callback.answer()


@router.message(AdminEditLawyer.lawyer_id)
async def admin_lawyer_edit_id(message: Message, state: FSMContext):
    try:
        lawyer_id = int(message.text.strip())
    except ValueError:
        await message.answer("Введите корректный ID числом:")
        return

    lawyer = await db.get_lawyer_admin(lawyer_id)
    if not lawyer:
        await message.answer("Юрист с таким ID не найден. Попробуйте ещё раз:")
        return

    await state.update_data(lawyer_id=lawyer_id)
    await message.answer(
        f"✏️ **Редактирование юриста:** {lawyer['full_name']}\n\n"
        "Что изменить?\n"
        "1. ФИО\n"
        "2. Специализацию\n"
        "3. Город\n"
        "4. Цену консультации\n"
        "5. Цену документа\n"
        "6. Описание\n"
        "7. Статус активности\n"
        "8. Верификацию\n\n"
        "Введите номер пункта:",
        parse_mode="Markdown",
    )
    await state.set_state(AdminEditLawyer.field)


@router.message(AdminEditLawyer.field)
async def admin_lawyer_edit_field(message: Message, state: FSMContext):
    field_choice = message.text.strip()
    field_map = {
        "1": "full_name",
        "2": "specialization",
        "3": "city",
        "4": "price_consultation",
        "5": "price_document",
        "6": "description",
        "7": "is_active",
        "8": "is_verified",
    }
    if field_choice not in field_map:
        await message.answer("Введите число от 1 до 8:")
        return

    field_name = field_map[field_choice]
    await state.update_data(field=field_name)

    if field_name in {"is_active", "is_verified"}:
        await message.answer("Введите значение:\n1. Да\n2. Нет")
    else:
        await message.answer(f"Введите новое значение для поля {field_name}:")
    await state.set_state(AdminEditLawyer.new_value)


@router.message(AdminEditLawyer.new_value)
async def admin_lawyer_edit_value(message: Message, state: FSMContext):
    data = await state.get_data()
    lawyer_id = data["lawyer_id"]
    field_name = data["field"]
    new_value: object = message.text.strip()

    try:
        if field_name in {"price_consultation", "price_document"}:
            new_value = int(str(new_value))
            if new_value <= 0:
                raise ValueError
        elif field_name in {"is_active", "is_verified"}:
            if new_value not in {"1", "2"}:
                raise ValueError
            new_value = 1 if new_value == "1" else 0

        await db.execute(f"UPDATE lawyers SET {field_name} = ? WHERE id = ?", (new_value, lawyer_id))
        lawyer = await db.get_lawyer_admin(lawyer_id)
        await message.answer(
            f"✅ **Изменения сохранены!**\n\nЮрист: {lawyer['full_name']}\nПоле `{field_name}` обновлено.",
            parse_mode="Markdown",
            reply_markup=get_admin_lawyers_menu(),
        )
        await state.clear()
    except ValueError:
        await message.answer("Неверное значение. Попробуйте ещё раз:")
    except Exception as exc:
        await message.answer(f"Ошибка при сохранении: {exc}", reply_markup=get_admin_lawyers_menu())
        await state.clear()


@router.callback_query(F.data == "admin_lawyer_verify")
async def admin_lawyer_verify_start(callback: CallbackQuery, state: FSMContext):
    """Начало верификации юриста."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return
    await callback.message.edit_text("✅ **Верификация юриста**\n\nВведите ID юриста:", parse_mode="Markdown")
    await state.set_state(AdminVerifyLawyer.lawyer_id)
    await callback.answer()


@router.message(AdminVerifyLawyer.lawyer_id)
async def admin_lawyer_verify_id(message: Message, state: FSMContext):
    try:
        lawyer_id = int(message.text.strip())
    except ValueError:
        await message.answer("Введите корректный ID числом:")
        return

    lawyer = await db.get_lawyer_admin(lawyer_id)
    if not lawyer:
        await message.answer("Юрист с таким ID не найден.", reply_markup=get_admin_lawyers_menu())
        await state.clear()
        return

    await db.execute("UPDATE lawyers SET is_verified = 1 WHERE id = ?", (lawyer_id,))
    await message.answer(f"✅ **Юрист {lawyer['full_name']} верифицирован!**", parse_mode="Markdown", reply_markup=get_admin_lawyers_menu())
    await state.clear()


@router.callback_query(F.data == "admin_lawyer_deactivate")
async def admin_lawyer_deactivate_start(callback: CallbackQuery, state: FSMContext):
    """Начало деактивации юриста."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return
    await callback.message.edit_text("❌ **Деактивация юриста**\n\nВведите ID юриста:", parse_mode="Markdown")
    await state.set_state(AdminDeactivateLawyer.lawyer_id)
    await callback.answer()


@router.message(AdminDeactivateLawyer.lawyer_id)
async def admin_lawyer_deactivate_id(message: Message, state: FSMContext):
    try:
        lawyer_id = int(message.text.strip())
    except ValueError:
        await message.answer("Введите корректный ID числом:")
        return

    lawyer = await db.get_lawyer_admin(lawyer_id)
    if not lawyer:
        await message.answer("Юрист с таким ID не найден.", reply_markup=get_admin_lawyers_menu())
        await state.clear()
        return

    new_status = 0 if lawyer["is_active"] else 1
    await db.execute("UPDATE lawyers SET is_active = ? WHERE id = ?", (new_status, lawyer_id))
    status_text = "деактивирован" if new_status == 0 else "активирован"
    await message.answer(f"✅ **Юрист {lawyer['full_name']} {status_text}!**", parse_mode="Markdown", reply_markup=get_admin_lawyers_menu())
    await state.clear()


@router.callback_query(F.data == "admin_consultations")
async def admin_consultations_list(callback: CallbackQuery):
    """Список консультаций для администратора."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return

    consultations = await db.fetch_all(
        """
        SELECT c.*, l.full_name AS lawyer_name, u.full_name AS client_name
        FROM consultations c
        LEFT JOIN lawyers l ON c.lawyer_id = l.id
        LEFT JOIN users u ON c.user_id = u.user_id
        ORDER BY c.created_at DESC
        LIMIT 20
        """
    )
    if not consultations:
        await callback.message.edit_text("📋 **Заявок на консультации нет.**", parse_mode="Markdown", reply_markup=get_admin_lawyers_menu())
        await callback.answer()
        return

    text = "📋 **Заявки на консультации:**\n\n"
    buttons: list[list[InlineKeyboardButton]] = []
    for consultation in consultations:
        text += f"📥 **#{consultation['id']}** — {translate_status(consultation['status'])}\n"
        text += f"👨‍⚖️ Юрист: {consultation['lawyer_name']}\n"
        text += f"👤 Клиент: {consultation['client_name']}\n"
        text += f"💰 Цена: {format_price(consultation['price'])}\n"
        text += f"📅 Дата: {format_date(parse_db_date(consultation['created_at']))}\n\n"
        buttons.append([InlineKeyboardButton(text=f"📋 Заявка #{consultation['id']}", callback_data=f"admin_consult_{consultation['id']}")])

    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin_back")])
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data.startswith("admin_consult_"))
async def admin_consultation_detail(callback: CallbackQuery):
    """Детальная информация по заявке."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return

    try:
        consultation_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID консультации")
        return

    await _render_consultation_detail(callback, consultation_id)


async def _render_consultation_detail(callback: CallbackQuery, consultation_id: int) -> None:
    """Отрисовать детальную карточку консультации."""
    consultation = await db.get_consultation(consultation_id)
    if not consultation:
        await callback.answer("Консультация не найдена")
        return

    text = f"📋 **Заявка на консультацию #{consultation['id']}**\n\n"
    text += f"👨‍⚖️ **Юрист:** {consultation['lawyer_name']}\n"
    text += f"👤 **Клиент:** {consultation['client_name']}\n"
    text += f"💰 **Цена:** {format_price(consultation['price'])}\n"
    text += f"📞 **Контакты:** {consultation['contact_info']}\n"
    text += f"📅 **Создана:** {format_date(parse_db_date(consultation['created_at']))}\n"
    text += f"🔄 **Обновлена:** {format_date(parse_db_date(consultation['updated_at']))}\n"
    text += f"📌 **Статус:** {translate_status(consultation['status'])}\n"
    text += f"💳 **Оплата:** {translate_status(consultation['payment_status'])}\n\n"
    text += f"❓ **Вопрос:**\n{consultation['question']}"

    chunks = split_into_chunks(text)
    for index, chunk in enumerate(chunks):
        if index == 0:
            await callback.message.edit_text(chunk, parse_mode="Markdown", reply_markup=get_consultation_status_keyboard(consultation_id))
        else:
            await callback.message.answer(chunk, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data.startswith("consult_status_"))
async def admin_update_consultation_status(callback: CallbackQuery):
    """Изменить статус консультации."""
    if not _is_admin(callback.from_user.id):
        await _deny(callback)
        return

    parts = callback.data.split("_")
    if len(parts) < 4:
        await callback.answer("Ошибка: неверные данные")
        return

    try:
        consultation_id = int(parts[2])
    except ValueError:
        await callback.answer("Ошибка: неверный ID консультации")
        return

    new_status = "_".join(parts[3:])
    allowed = {"accepted", "in_progress", "completed", "cancelled"}
    if new_status not in allowed:
        await callback.answer("Ошибка: неизвестный статус")
        return

    consultation = await db.get_consultation(consultation_id)
    if not consultation:
        await callback.answer("Консультация не найдена")
        return

    await db.update_consultation_status(consultation_id, new_status)
    await callback.answer("✅ Статус обновлён")

    try:
        await callback.bot.send_message(
            consultation["user_id"],
            f"🔔 Статус вашей консультации #{consultation_id} изменён: {translate_status(new_status)}",
        )
    except Exception as exc:
        logger.error("Не удалось уведомить пользователя о статусе консультации %s: %s", consultation_id, exc)

    await _render_consultation_detail(callback, consultation_id)
