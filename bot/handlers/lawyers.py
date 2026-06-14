"""
Пользовательские обработчики каталога юристов, консультаций и отзывов.
Админские функции вынесены в bot.handlers.admin.
"""
from __future__ import annotations

import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from bot.database.db import db
from bot.utils.keyboards import (
    get_main_menu,
    get_lawyers_menu,
    get_lawyer_detail_keyboard,
    get_lawyers_list_keyboard,
    get_cities_keyboard,
    get_specializations_keyboard,
    get_rating_keyboard,
    get_cancel_keyboard,
)
from bot.utils.helpers import (
    format_date,
    parse_db_date,
    format_price,
    format_experience,
    format_rating,
    format_contacts,
    parse_contacts,
    split_into_chunks,
    translate_status,
)
from config import ADMIN_IDS, LAWYERS_PER_PAGE, MAX_CONSULTATION_QUESTION_LENGTH, NOTIFY_LAWYER_DIRECTLY

router = Router()
logger = logging.getLogger(__name__)


class ConsultationForm(StatesGroup):
    """Состояния формы заказа консультации."""
    question = State()
    contact_info = State()


class ReviewForm(StatesGroup):
    """Состояния формы отзыва."""
    rating = State()
    comment = State()


class SearchForm(StatesGroup):
    """Состояние поиска юристов."""
    query = State()


async def _show_lawyers_page(callback: CallbackQuery, page: int = 0):
    """Показать страницу каталога юристов."""
    all_lawyers = await db.fetch_all(
        "SELECT * FROM lawyers WHERE is_active = 1 ORDER BY rating DESC, review_count DESC, full_name"
    )

    if not all_lawyers:
        await callback.message.edit_text("😔 В каталоге пока нет юристов.", reply_markup=get_lawyers_menu())
        await callback.answer()
        return

    total_lawyers = len(all_lawyers)
    total_pages = max(1, (total_lawyers + LAWYERS_PER_PAGE - 1) // LAWYERS_PER_PAGE)
    page = max(0, min(page, total_pages - 1))

    start_index = page * LAWYERS_PER_PAGE
    lawyers = all_lawyers[start_index:start_index + LAWYERS_PER_PAGE]

    text = f"📋 **Юристы Крыма** (страница {page + 1}/{total_pages})\n\n"
    for number, lawyer in enumerate(lawyers, start_index + 1):
        verified = "✅ " if lawyer["is_verified"] else ""
        text += f"{number}. {verified}**{lawyer['full_name']}** — {lawyer['city']}\n"
        text += f"   ⚖️ {lawyer['specialization'][:60]}{'...' if len(lawyer['specialization']) > 60 else ''}\n"
        text += f"   💰 {format_price(lawyer['price_consultation'])}\n"
        text += f"   ⭐ {format_rating(lawyer['rating'])}\n\n"

    await callback.message.edit_text(
        text,
        reply_markup=get_lawyers_list_keyboard(lawyers, page, total_pages),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(F.text == "👨‍⚖️ Юристы")
async def lawyers_menu_handler(message: Message):
    """Меню каталога юристов."""
    await message.answer(
        "👨‍⚖️ **Каталог юристов Крыма**\n\n"
        "Здесь можно найти юриста по специализации, городу, цене и рейтингу.",
        reply_markup=get_lawyers_menu(),
        parse_mode="Markdown",
    )


@router.message(F.text == "📋 Мои консультации")
async def my_consultations_handler(message: Message):
    """Показать консультации пользователя."""
    consultations = await db.get_user_consultations(message.from_user.id)

    if not consultations:
        await message.answer(
            "📋 У вас ещё нет консультаций.\n\nЗакажите консультацию в разделе 👨‍⚖️ Юристы.",
            reply_markup=get_main_menu(),
        )
        return

    text = "📋 **Ваши консультации:**\n\n"
    for consultation in consultations:
        status_emoji = {
            "pending": "⏳",
            "accepted": "✅",
            "in_progress": "🔄",
            "completed": "🏁",
            "cancelled": "❌",
        }.get(consultation["status"], "❓")
        text += f"{status_emoji} **#{consultation['id']}** — {consultation['lawyer_name']}\n"
        text += f"   📌 Статус: {translate_status(consultation['status'])}\n"
        text += f"   💰 Цена: {format_price(consultation['price'])}\n"
        text += f"   📅 Создана: {format_date(parse_db_date(consultation['created_at']))}\n\n"

    await message.answer(text, parse_mode="Markdown", reply_markup=get_main_menu())


@router.callback_query(F.data == "lawyers_all")
async def show_all_lawyers(callback: CallbackQuery):
    """Показать всех юристов."""
    await _show_lawyers_page(callback, page=0)


@router.callback_query(F.data.startswith("lawyers_page_"))
async def show_lawyers_page_handler(callback: CallbackQuery):
    """Показать страницу юристов."""
    try:
        page = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный номер страницы")
        return
    await _show_lawyers_page(callback, page)


@router.callback_query(F.data.startswith("lawyer_"))
async def show_lawyer_detail(callback: CallbackQuery):
    """Показать карточку юриста."""
    try:
        lawyer_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID юриста")
        return

    lawyer = await db.get_lawyer(lawyer_id)
    if not lawyer:
        await callback.answer("Юрист не найден или деактивирован")
        return

    text = f"👨‍⚖️ **{lawyer['full_name']}**\n\n"
    text += f"📍 **Город:** {lawyer['city']}\n"
    text += f"⚖️ **Специализация:** {lawyer['specialization']}\n"
    text += f"📅 **Опыт работы:** {format_experience(lawyer['experience_years'])}\n\n"
    text += "💰 **Цены:**\n"
    text += f"• Консультация: {format_price(lawyer['price_consultation'])}\n"
    if lawyer["price_document"]:
        text += f"• Составление документа: {format_price(lawyer['price_document'])}\n"
    text += f"\n⭐ **Рейтинг:** {format_rating(lawyer['rating'])}\n"
    text += f"📊 **Отзывов:** {lawyer['review_count']}\n\n"

    if lawyer["description"]:
        text += f"📝 **О себе:**\n{lawyer['description'][:500]}"
        if len(lawyer["description"]) > 500:
            text += "..."
        text += "\n\n"

    text += "📞 **Контакты доступны по кнопке ниже**"

    await callback.message.edit_text(
        text,
        reply_markup=get_lawyer_detail_keyboard(lawyer_id),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("contacts_"))
async def show_lawyer_contacts(callback: CallbackQuery):
    """Показать контакты юриста."""
    try:
        lawyer_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID юриста")
        return

    lawyer = await db.get_lawyer(lawyer_id)
    if not lawyer:
        await callback.answer("Юрист не найден")
        return

    contacts = parse_contacts(lawyer["contacts"])
    text = f"📞 **Контакты юриста {lawyer['full_name']}:**\n\n{format_contacts(contacts)}"
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer("Контакты отправлены в чат")


@router.callback_query(F.data.startswith("consult_"))
async def start_consultation(callback: CallbackQuery, state: FSMContext):
    """Начать заказ консультации."""
    try:
        lawyer_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID юриста")
        return

    lawyer = await db.get_lawyer(lawyer_id)
    if not lawyer:
        await callback.answer("Юрист не найден")
        return

    await state.update_data(lawyer_id=lawyer["id"], lawyer_name=lawyer["full_name"], price=lawyer["price_consultation"])
    await callback.message.answer(
        f"📝 **Заказ консультации у {lawyer['full_name']}**\n\n"
        f"💰 **Цена:** {format_price(lawyer['price_consultation'])}\n\n"
        "**Опишите ваш вопрос или ситуацию:**\n"
        f"Максимум {MAX_CONSULTATION_QUESTION_LENGTH} символов.",
        parse_mode="Markdown",
        reply_markup=get_cancel_keyboard(),
    )
    await state.set_state(ConsultationForm.question)
    await callback.answer()


@router.message(ConsultationForm.question)
async def process_consultation_question(message: Message, state: FSMContext):
    """Обработка вопроса консультации."""
    question = message.text.strip()
    if len(question) < 10:
        await message.answer("Пожалуйста, опишите вопрос подробнее: минимум 10 символов.")
        return
    if len(question) > MAX_CONSULTATION_QUESTION_LENGTH:
        await message.answer(f"Слишком длинный вопрос. Максимум {MAX_CONSULTATION_QUESTION_LENGTH} символов.")
        return

    await state.update_data(question=question)
    await message.answer(
        "**Как с вами связаться?**\n\n"
        "Укажите телефон, Telegram username, email или напишите 'по профилю'.",
        parse_mode="Markdown",
        reply_markup=get_cancel_keyboard(),
    )
    await state.set_state(ConsultationForm.contact_info)


@router.message(ConsultationForm.contact_info)
async def process_consultation_contact(message: Message, state: FSMContext):
    """Сохранение заявки на консультацию."""
    data = await state.get_data()
    contact_info = message.text.strip()

    cursor = await db.create_consultation(
        user_id=message.from_user.id,
        lawyer_id=data["lawyer_id"],
        question=data["question"],
        contact_info=contact_info,
        price=data["price"],
    )
    consultation_id = cursor.lastrowid
    lawyer = await db.get_lawyer(data["lawyer_id"])

    if not lawyer:
        await message.answer("❌ Ошибка: юрист не найден.", reply_markup=get_main_menu())
        await state.clear()
        return

    await _notify_admins_about_consultation(message, consultation_id, lawyer, data["question"], contact_info)
    if NOTIFY_LAWYER_DIRECTLY:
        await _notify_lawyer_about_consultation(message, lawyer, data["question"], contact_info, data["price"])

    await message.answer(
        f"✅ **Ваша заявка на консультацию отправлена!**\n\n"
        f"**Номер заявки:** #{consultation_id}\n"
        f"**Юрист:** {data['lawyer_name']}\n"
        f"**Стоимость:** {format_price(data['price'])}\n\n"
        "Вы можете отслеживать статус в разделе «📋 Мои консультации».",
        parse_mode="Markdown",
        reply_markup=get_main_menu(),
    )
    await state.clear()


async def _notify_admins_about_consultation(message: Message, consultation_id: int, lawyer, question: str, contact_info: str) -> None:
    """Уведомить администраторов о новой заявке."""
    if not ADMIN_IDS:
        return

    admin_text = (
        f"📥 **Новая заявка на консультацию #{consultation_id}**\n\n"
        f"👨‍⚖️ **Юрист:** {lawyer['full_name']}\n"
        f"👤 **Клиент:** {message.from_user.full_name}\n"
        f"📞 **Контакты:** {contact_info}\n\n"
        f"❓ **Вопрос:**\n{question[:700]}{'...' if len(question) > 700 else ''}"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Подробнее", callback_data=f"admin_consult_{consultation_id}")]
    ])

    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(admin_id, admin_text, parse_mode="Markdown", reply_markup=keyboard)
        except Exception as exc:
            logger.error("Не удалось отправить уведомление админу %s: %s", admin_id, exc)


async def _notify_lawyer_about_consultation(message: Message, lawyer, question: str, contact_info: str, price: int) -> None:
    """Уведомить юриста напрямую, если есть telegram_id."""
    if not lawyer["telegram_id"]:
        return

    try:
        await message.bot.send_message(
            chat_id=lawyer["telegram_id"],
            text=(
                "📩 **Новая заявка на консультацию!**\n\n"
                f"**Клиент:** {message.from_user.full_name}\n"
                f"**Контакты:** {contact_info}\n"
                f"**Вопрос:** {question[:500]}{'...' if len(question) > 500 else ''}\n"
                f"**Цена:** {format_price(price)}\n\n"
                "Свяжитесь с клиентом в ближайшее время."
            ),
            parse_mode="Markdown",
        )
    except Exception as exc:
        logger.error("Не удалось отправить уведомление юристу %s: %s", lawyer["id"], exc)


@router.callback_query(F.data == "lawyers_back")
async def back_to_lawyers_menu(callback: CallbackQuery):
    """Вернуться в меню юристов."""
    await callback.message.edit_text(
        "👨‍⚖️ **Каталог юристов Крыма**\n\nВыберите вариант поиска:",
        reply_markup=get_lawyers_menu(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "lawyers_cities")
async def show_cities_menu(callback: CallbackQuery):
    """Показать города."""
    cities = await db.get_cities()
    if not cities:
        await callback.message.edit_text("😔 Нет доступных городов.", reply_markup=get_lawyers_menu())
        await callback.answer()
        return
    await callback.message.edit_text("📍 **Выберите город:**", reply_markup=get_cities_keyboard(cities), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data.startswith("city_index_"))
async def show_lawyers_by_city(callback: CallbackQuery):
    """Показать юристов по городу."""
    try:
        index = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный город")
        return

    cities = await db.get_cities()
    if index < 0 or index >= len(cities):
        await callback.answer("Город не найден")
        return

    city = cities[index]
    lawyers = await db.get_lawyers(city=city, limit=20)
    await _send_lawyers_subset(callback, lawyers, title=f"📍 **Юристы в городе {city}:**", back_callback="lawyers_cities")


@router.callback_query(F.data == "lawyers_specializations")
async def show_specializations_menu(callback: CallbackQuery):
    """Показать специализации."""
    specializations = await db.get_specializations()
    if not specializations:
        await callback.message.edit_text("😔 Нет доступных специализаций.", reply_markup=get_lawyers_menu())
        await callback.answer()
        return
    await callback.message.edit_text(
        "⚖️ **Выберите специализацию:**",
        reply_markup=get_specializations_keyboard(specializations),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("spec_index_"))
async def show_lawyers_by_specialization(callback: CallbackQuery):
    """Показать юристов по специализации."""
    try:
        index = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверная специализация")
        return

    specializations = await db.get_specializations()
    if index < 0 or index >= len(specializations):
        await callback.answer("Специализация не найдена")
        return

    specialization = specializations[index]
    lawyers = await db.get_lawyers(specialization=specialization, limit=20)
    await _send_lawyers_subset(callback, lawyers, title=f"⚖️ **Юристы по специализации '{specialization}':**", back_callback="lawyers_specializations")


@router.callback_query(F.data == "lawyers_cheap")
async def show_cheap_lawyers(callback: CallbackQuery):
    """Показать юристов до 2000 рублей."""
    lawyers = await db.get_lawyers(max_price=2000, limit=15)
    await _send_lawyers_subset(callback, lawyers, title="💰 **Юристы до 2000 руб.:**", back_callback="lawyers_back")


@router.callback_query(F.data == "lawyers_top")
async def show_top_lawyers(callback: CallbackQuery):
    """Показать лучших юристов."""
    lawyers = await db.get_lawyers(min_rating=4.0, limit=15)
    await _send_lawyers_subset(callback, lawyers, title="⭐ **Юристы с лучшим рейтингом:**", back_callback="lawyers_back")


async def _send_lawyers_subset(callback: CallbackQuery, lawyers, title: str, back_callback: str) -> None:
    """Отправить список юристов по фильтру."""
    if not lawyers:
        await callback.message.edit_text("😔 По выбранному фильтру юристов не найдено.", reply_markup=get_lawyers_menu())
        await callback.answer()
        return

    text = title + "\n\n"
    buttons: list[list[InlineKeyboardButton]] = []
    for index, lawyer in enumerate(lawyers, 1):
        verified = "✅ " if lawyer["is_verified"] else ""
        text += f"{index}. {verified}**{lawyer['full_name']}** — {lawyer['city']}\n"
        text += f"   ⚖️ {lawyer['specialization'][:60]}{'...' if len(lawyer['specialization']) > 60 else ''}\n"
        text += f"   💰 {format_price(lawyer['price_consultation'])}\n"
        text += f"   ⭐ {format_rating(lawyer['rating'])}\n\n"
        buttons.append([InlineKeyboardButton(text=f"👨‍⚖️ {lawyer['full_name'][:30]}", callback_data=f"lawyer_{lawyer['id']}")])

    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data=back_callback)])
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data == "lawyers_search")
async def start_search_lawyers(callback: CallbackQuery, state: FSMContext):
    """Начать поиск юристов."""
    await callback.message.edit_text(
        "🔍 **Поиск юристов**\n\nВведите ФИО, специализацию, город или ключевое слово:",
        parse_mode="Markdown",
    )
    await state.set_state(SearchForm.query)
    await callback.answer()


@router.message(SearchForm.query)
async def process_search_lawyers(message: Message, state: FSMContext):
    """Обработка поиска юристов."""
    search_query = message.text.strip()
    if len(search_query) < 2:
        await message.answer("Введите минимум 2 символа для поиска:")
        return

    lawyers = await db.search_lawyers(search_query)
    if not lawyers:
        await message.answer(f"😔 По запросу '{search_query}' ничего не найдено.", reply_markup=get_lawyers_menu())
        await state.clear()
        return

    text = f"🔍 **Результаты поиска по запросу '{search_query}':**\n\n"
    buttons: list[list[InlineKeyboardButton]] = []
    for index, lawyer in enumerate(lawyers[:10], 1):
        text += f"{index}. **{lawyer['full_name']}** — {lawyer['city']}\n"
        text += f"   ⚖️ {lawyer['specialization'][:60]}{'...' if len(lawyer['specialization']) > 60 else ''}\n"
        text += f"   💰 {format_price(lawyer['price_consultation'])}\n"
        text += f"   ⭐ {format_rating(lawyer['rating'])}\n\n"
        buttons.append([InlineKeyboardButton(text=f"👨‍⚖️ {lawyer['full_name'][:30]}", callback_data=f"lawyer_{lawyer['id']}")])

    buttons.append([
        InlineKeyboardButton(text="🔍 Новый поиск", callback_data="lawyers_search"),
        InlineKeyboardButton(text="◀️ Назад", callback_data="lawyers_back"),
    ])
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="Markdown")
    await state.clear()


@router.callback_query(F.data.startswith("review_"))
async def start_review(callback: CallbackQuery, state: FSMContext):
    """Начать отзыв о юристе."""
    try:
        lawyer_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID юриста")
        return

    consultations = await db.fetch_all(
        """
        SELECT id FROM consultations
        WHERE user_id = ? AND lawyer_id = ? AND status = 'completed'
        LIMIT 1
        """,
        (callback.from_user.id, lawyer_id),
    )
    if not consultations and callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Оставить отзыв можно только после завершённой консультации")
        return

    lawyer = await db.get_lawyer(lawyer_id)
    if not lawyer:
        await callback.answer("Юрист не найден")
        return

    await state.update_data(lawyer_id=lawyer_id)
    await callback.message.edit_text(
        f"⭐ **Оценка юриста {lawyer['full_name']}**\n\nВыберите оценку от 1 до 5:",
        reply_markup=get_rating_keyboard(lawyer_id),
        parse_mode="Markdown",
    )
    await state.set_state(ReviewForm.rating)
    await callback.answer()


@router.callback_query(F.data.startswith("rate_"))
async def process_review_rating(callback: CallbackQuery, state: FSMContext):
    """Обработка оценки отзыва."""
    try:
        _, lawyer_id_raw, rating_raw = callback.data.split("_")
        lawyer_id = int(lawyer_id_raw)
        rating = int(rating_raw)
    except (ValueError, IndexError):
        await callback.answer("Ошибка обработки оценки")
        return

    if not 1 <= rating <= 5:
        await callback.answer("Оценка должна быть от 1 до 5")
        return

    await state.update_data(rating=rating, lawyer_id=lawyer_id)
    await callback.message.edit_text(
        f"📝 **Отзыв о юристе**\n\nВы поставили оценку: {'⭐' * rating}\n\n"
        "Напишите комментарий или отправьте '-' чтобы пропустить:",
        parse_mode="Markdown",
    )
    await state.set_state(ReviewForm.comment)
    await callback.answer()


@router.message(ReviewForm.comment)
async def process_review_comment(message: Message, state: FSMContext):
    """Сохранение отзыва."""
    data = await state.get_data()
    comment = message.text.strip() if message.text.strip() != "-" else None

    try:
        await db.add_lawyer_review(
            lawyer_id=data["lawyer_id"],
            user_id=message.from_user.id,
            rating=data["rating"],
            comment=comment,
        )
        lawyer = await db.get_lawyer(data["lawyer_id"])
        lawyer_name = lawyer["full_name"] if lawyer else "юрист"
        await message.answer(
            f"✅ **Спасибо за отзыв!**\n\n"
            f"Ваша оценка: {'⭐' * data['rating']}\n"
            f"Юрист: {lawyer_name}",
            parse_mode="Markdown",
            reply_markup=get_main_menu(),
        )
    except Exception as exc:
        logger.error("Ошибка при добавлении отзыва: %s", exc)
        await message.answer("❌ Произошла ошибка при добавлении отзыва.", reply_markup=get_main_menu())

    await state.clear()


@router.message(Command("lawyer"))
async def lawyer_by_id_command(message: Message):
    """Просмотр юриста по команде /lawyer <ID>."""
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Использование: /lawyer <ID>\nПример: /lawyer 1")
        return

    try:
        lawyer_id = int(parts[1])
    except ValueError:
        await message.answer("Некорректный ID. Введите число.")
        return

    lawyer = await db.get_lawyer(lawyer_id)
    if not lawyer:
        await message.answer("Юрист не найден.")
        return

    contacts = parse_contacts(lawyer["contacts"])
    text = f"👨‍⚖️ **{lawyer['full_name']}**\n\n"
    text += f"📍 **Город:** {lawyer['city']}\n"
    text += f"⚖️ **Специализация:** {lawyer['specialization']}\n"
    text += f"📅 **Опыт:** {format_experience(lawyer['experience_years'])}\n\n"
    text += f"💰 **Консультация:** {format_price(lawyer['price_consultation'])}\n"
    if lawyer["price_document"]:
        text += f"💰 **Документ:** {format_price(lawyer['price_document'])}\n"
    text += f"\n⭐ **Рейтинг:** {format_rating(lawyer['rating'])}\n"
    text += f"📊 **Отзывов:** {lawyer['review_count']}\n\n"
    if lawyer["description"]:
        text += f"📝 **О себе:**\n{lawyer['description'][:700]}\n\n"
    text += "📞 **Контакты:**\n" + format_contacts(contacts)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Заказать консультацию", callback_data=f"consult_{lawyer_id}")],
        [InlineKeyboardButton(text="⭐ Оставить отзыв", callback_data=f"review_{lawyer_id}")],
    ])
    await message.answer(text, reply_markup=keyboard, parse_mode="Markdown")


@router.message(Command("search"))
async def search_lawyer_command(message: Message):
    """Поиск юриста командой /search."""
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /search <запрос>\nПример: /search семейное право Симферополь")
        return

    search_query = parts[1]
    lawyers = await db.search_lawyers(search_query)
    if not lawyers:
        await message.answer(f"По запросу '{search_query}' ничего не найдено.")
        return

    text = f"🔍 **Результаты поиска по запросу '{search_query}':**\n\n"
    for index, lawyer in enumerate(lawyers[:10], 1):
        text += f"{index}. **{lawyer['full_name']}** — {lawyer['city']}\n"
        text += f"   ⚖️ {lawyer['specialization'][:60]}{'...' if len(lawyer['specialization']) > 60 else ''}\n"
        text += f"   💰 {format_price(lawyer['price_consultation'])}\n"
        text += f"   Открыть: /lawyer {lawyer['id']}\n\n"

    for chunk in split_into_chunks(text):
        await message.answer(chunk, parse_mode="Markdown")
