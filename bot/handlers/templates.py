"""
Обработчики для работы с шаблонами документов.
"""
from __future__ import annotations

import html
import os

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.db import db
from bot.utils.keyboards import get_templates_menu, get_cancel_keyboard, get_main_menu, get_template_detail_keyboard
from bot.utils.helpers import format_date, parse_db_date, truncate_text
from bot.utils.docx_generator import create_template_docx, create_docx_from_text

router = Router()


class TemplateForm(StatesGroup):
    """Состояния формы создания шаблона."""
    name = State()
    template_type = State()
    content = State()


class SearchTemplateForm(StatesGroup):
    """Состояние поиска шаблонов."""
    query = State()


@router.message(F.text == "📋 Шаблоны")
async def templates_menu(message: Message):
    """Меню управления шаблонами."""
    await message.answer(
        "📋 <b>Управление шаблонами документов</b>\n\n"
        "Здесь можно найти стандартные шаблоны или создать собственные.",
        reply_markup=get_templates_menu(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "template_list")
async def template_list(callback: CallbackQuery):
    """Список доступных шаблонов."""
    default_templates = await db.get_default_templates()
    user_templates = await db.get_user_templates(callback.from_user.id)

    if not default_templates and not user_templates:
        await callback.message.edit_text(
            "📋 <b>Список шаблонов пуст.</b>\n\n"
            "Создайте шаблон вручную или сгенерируйте его с помощью ИИ.",
            parse_mode="HTML",
            reply_markup=get_templates_menu(),
        )
        await callback.answer()
        return

    text = "📋 <b>Доступные шаблоны документов:</b>\n\n"

    if default_templates:
        text += "📚 <b>Стандартные шаблоны:</b>\n\n"
        for index, template in enumerate(default_templates[:7], 1):
            text += f"{index}. 📄 <b>{html.escape(template['name'])}</b>\n"
            if template["template_type"]:
                text += f"   📌 Тип: {html.escape(template['template_type'])}\n"
            text += f"   📥 /template_{template['id']}\n\n"

    if user_templates:
        text += "👤 <b>Ваши шаблоны:</b>\n\n"
        for index, template in enumerate(user_templates[:7], 1):
            text += f"{index}. 📄 <b>{html.escape(template['name'])}</b>\n"
            if template["template_type"]:
                text += f"   📌 Тип: {html.escape(template['template_type'])}\n"
            text += f"   📅 {format_date(parse_db_date(template['created_at']))}\n"
            text += f"   📥 /template_{template['id']}\n\n"

    builder = InlineKeyboardBuilder()
    for template in list(default_templates[:3]) + list(user_templates[:3]):
        icon = "📚" if template["is_default"] else "👤"
        builder.row(InlineKeyboardButton(
            text=f"{icon} {truncate_text(template['name'], 25)}",
            callback_data=f"view_template_{template['id']}",
        ))

    builder.row(
        InlineKeyboardButton(text="🔍 Поиск шаблонов", callback_data="search_templates"),
        InlineKeyboardButton(text="📁 По типам", callback_data="template_types"),
    )
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))

    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "template_types")
async def template_types_menu(callback: CallbackQuery):
    """Показать типы шаблонов."""
    template_types = await db.get_template_types()
    if not template_types:
        await callback.answer("Нет доступных типов шаблонов")
        return

    builder = InlineKeyboardBuilder()
    for index, template_type in enumerate(template_types):
        builder.row(InlineKeyboardButton(text=template_type, callback_data=f"template_type_index_{index}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="template_list"))

    await callback.message.edit_text("📁 <b>Выберите тип шаблона:</b>", reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("template_type_index_"))
async def show_templates_by_type(callback: CallbackQuery):
    """Показать шаблоны выбранного типа."""
    try:
        index = int(callback.data.split("_")[3])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный тип")
        return

    template_types = await db.get_template_types()
    if index < 0 or index >= len(template_types):
        await callback.answer("Тип шаблона не найден")
        return

    template_type = template_types[index]
    templates = await db.fetch_all(
        """
        SELECT * FROM templates
        WHERE template_type = ? AND (is_default = 1 OR user_id = ?)
        ORDER BY is_default DESC, created_at DESC
        """,
        (template_type, callback.from_user.id),
    )

    if not templates:
        await callback.message.edit_text(
            f"📋 <b>Нет шаблонов типа '{html.escape(template_type)}'.</b>",
            parse_mode="HTML",
            reply_markup=get_templates_menu(),
        )
        await callback.answer()
        return

    text = f"📁 <b>Шаблоны типа '{html.escape(template_type)}':</b>\n\n"
    builder = InlineKeyboardBuilder()
    for index, template in enumerate(templates, 1):
        source = "📚" if template["is_default"] else "👤"
        text += f"{index}. {source} <b>{html.escape(template['name'])}</b>\n   📥 /template_{template['id']}\n\n"
        builder.row(InlineKeyboardButton(
            text=f"{source} {truncate_text(template['name'], 25)}",
            callback_data=f"view_template_{template['id']}",
        ))

    builder.row(InlineKeyboardButton(text="◀️ Назад к типам", callback_data="template_types"))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("view_template_"))
async def view_template_detail(callback: CallbackQuery):
    """Просмотр шаблона."""
    try:
        template_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID шаблона")
        return

    template = await db.get_template(template_id)
    if not template:
        await callback.answer("Шаблон не найден")
        return

    is_default = bool(template["is_default"])
    is_owner = template["user_id"] == callback.from_user.id
    if not is_default and not is_owner:
        await callback.answer("У вас нет доступа к этому шаблону")
        return

    text = f"📄 <b>{html.escape(template['name'])}</b>\n\n"
    if template["template_type"]:
        text += f"📌 <b>Тип:</b> {html.escape(template['template_type'])}\n"
    text += f"📊 <b>Источник:</b> {'📚 Стандартный' if is_default else '👤 Ваш шаблон'}\n"
    text += f"📅 <b>Создан:</b> {format_date(parse_db_date(template['created_at']))}\n\n"
    text += "<b>Содержимое:</b>\n"
    text += html.escape(truncate_text(template["content"], 800))

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_template_detail_keyboard(template_id, is_default, is_owner),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("download_template_"))
async def download_template(callback: CallbackQuery):
    """Скачать шаблон DOCX."""
    try:
        template_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID шаблона")
        return

    template = await db.get_template(template_id)
    if not template or (not template["is_default"] and template["user_id"] != callback.from_user.id):
        await callback.answer("Шаблон не найден или недоступен")
        return

    file_path = create_template_docx({"name": template["name"], "content": template["content"], "template_type": template["template_type"]})
    try:
        await callback.message.answer_document(
            document=FSInputFile(file_path),
            caption=f"📄 <b>{html.escape(template['name'])}</b>",
            parse_mode="HTML",
        )
        await callback.answer("✅ Шаблон отправлен")
    finally:
        try:
            os.remove(file_path)
        except OSError:
            pass


@router.callback_query(F.data == "search_templates")
async def search_templates_start(callback: CallbackQuery, state: FSMContext):
    """Начало поиска шаблонов."""
    await callback.message.edit_text(
        "🔍 <b>Поиск шаблонов</b>\n\nВведите название, тип документа или ключевое слово:",
        parse_mode="HTML",
    )
    await state.set_state(SearchTemplateForm.query)
    await callback.answer()


@router.message(SearchTemplateForm.query)
async def process_template_search(message: Message, state: FSMContext):
    """Обработка поиска шаблонов."""
    search_query = message.text.strip()
    if len(search_query) < 2:
        await message.answer("Введите минимум 2 символа для поиска:")
        return

    templates = await db.search_templates(message.from_user.id, search_query)
    if not templates:
        await message.answer(
            f"🔍 <b>По запросу '{html.escape(search_query)}' шаблонов не найдено.</b>",
            parse_mode="HTML",
            reply_markup=get_templates_menu(),
        )
        await state.clear()
        return

    text = f"🔍 <b>Результаты поиска по запросу '{html.escape(search_query)}':</b>\n\n"
    builder = InlineKeyboardBuilder()
    for index, template in enumerate(templates[:10], 1):
        source = "📚" if template["is_default"] else "👤"
        text += f"{index}. {source} <b>{html.escape(template['name'])}</b>\n"
        if template["template_type"]:
            text += f"   📌 {html.escape(template['template_type'])}\n"
        text += f"   📥 /template_{template['id']}\n\n"
        builder.row(InlineKeyboardButton(
            text=f"{source} {truncate_text(template['name'], 25)}",
            callback_data=f"view_template_{template['id']}",
        ))

    builder.row(InlineKeyboardButton(text="🔍 Новый поиск", callback_data="search_templates"))
    builder.row(InlineKeyboardButton(text="◀️ Назад к шаблонам", callback_data="template_list"))
    await message.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())
    await state.clear()


@router.callback_query(F.data == "template_add")
async def template_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания шаблона."""
    await callback.message.edit_text("➕ <b>Создание нового шаблона</b>\n\nВведите название шаблона:", parse_mode="HTML")
    await state.set_state(TemplateForm.name)
    await callback.answer()


@router.message(TemplateForm.name)
async def template_add_name(message: Message, state: FSMContext):
    """Обработка названия шаблона."""
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Название должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(name=name)
    await message.answer(
        "Введите тип шаблона, например: 'Договор', 'Исковое заявление', 'Жалоба', или '-' для пропуска:",
        reply_markup=get_cancel_keyboard(),
    )
    await state.set_state(TemplateForm.template_type)


@router.message(TemplateForm.template_type)
async def template_add_type(message: Message, state: FSMContext):
    """Обработка типа шаблона."""
    template_type = message.text.strip() if message.text.strip() != "-" else None
    await state.update_data(template_type=template_type)
    await message.answer(
        "Введите содержимое шаблона. Можно использовать плейсхолдеры, например:\n"
        "{client_name} — имя клиента\n{date} — текущая дата\n{user_name} — ваше имя",
        reply_markup=get_cancel_keyboard(),
    )
    await state.set_state(TemplateForm.content)


@router.message(TemplateForm.content)
async def template_add_content(message: Message, state: FSMContext):
    """Завершение создания шаблона."""
    content = message.text.strip()
    if len(content) < 10:
        await message.answer("Содержимое шаблона слишком короткое. Введите более подробный текст:")
        return

    data = await state.get_data()
    await db.add_template(
        user_id=message.from_user.id,
        name=data["name"],
        content=content,
        template_type=data.get("template_type"),
    )
    await message.answer(
        f"✅ <b>Шаблон '{html.escape(data['name'])}' успешно создан!</b>",
        parse_mode="HTML",
        reply_markup=get_main_menu(),
    )
    await state.clear()


@router.callback_query(F.data.startswith("use_template_"))
async def use_template_for_document(callback: CallbackQuery):
    """Создать документ из шаблона и отправить DOCX."""
    try:
        template_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID шаблона")
        return

    template = await db.get_template(template_id)
    if not template or (not template["is_default"] and template["user_id"] != callback.from_user.id):
        await callback.answer("Шаблон не найден или недоступен")
        return

    file_path = create_docx_from_text(title=template["name"], body=template["content"])
    try:
        await callback.message.answer_document(
            document=FSInputFile(file_path),
            caption=(
                f"📄 <b>Документ создан из шаблона:</b> {html.escape(template['name'])}\n\n"
                "Заполните поля в фигурных скобках перед использованием."
            ),
            parse_mode="HTML",
        )
        await callback.answer("✅ Документ создан и отправлен")
    finally:
        try:
            os.remove(file_path)
        except OSError:
            pass


@router.callback_query(F.data.startswith("delete_template_"))
async def delete_template(callback: CallbackQuery):
    """Запрос подтверждения удаления шаблона."""
    try:
        template_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID шаблона")
        return

    template = await db.get_template(template_id)
    if not template:
        await callback.answer("Шаблон не найден")
        return
    if template["is_default"] or template["user_id"] != callback.from_user.id:
        await callback.answer("Вы не можете удалить этот шаблон")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_delete_{template_id}"),
        InlineKeyboardButton(text="❌ Нет, отмена", callback_data=f"view_template_{template_id}"),
    ]])
    await callback.message.edit_text(
        f"🗑️ <b>Удаление шаблона</b>\n\nУдалить шаблон <b>{html.escape(template['name'])}</b>?",
        parse_mode="HTML",
        reply_markup=keyboard,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm_delete_"))
async def confirm_delete_template(callback: CallbackQuery):
    """Удаление пользовательского шаблона."""
    try:
        template_id = int(callback.data.split("_")[2])
    except (IndexError, ValueError):
        await callback.answer("Ошибка: неверный ID шаблона")
        return

    await db.execute(
        "DELETE FROM templates WHERE id = ? AND user_id = ? AND is_default = 0",
        (template_id, callback.from_user.id),
    )
    await callback.message.edit_text("✅ <b>Шаблон успешно удалён.</b>", parse_mode="HTML", reply_markup=get_templates_menu())
    await callback.answer()


@router.message(lambda message: message.text and message.text.startswith("/template_"))
async def template_by_id_command(message: Message):
    """Просмотр шаблона по команде /template_<ID>."""
    try:
        template_id = int(message.text.replace("/template_", ""))
    except ValueError:
        await message.answer("Некорректный ID. Используйте формат: /template_123")
        return

    template = await db.get_template(template_id)
    if not template or (not template["is_default"] and template["user_id"] != message.from_user.id):
        await message.answer("Шаблон не найден или недоступен.")
        return

    text = f"📄 <b>{html.escape(template['name'])}</b>\n\n"
    if template["template_type"]:
        text += f"📌 <b>Тип:</b> {html.escape(template['template_type'])}\n"
    text += f"📊 <b>Источник:</b> {'📚 Стандартный' if template['is_default'] else '👤 Ваш шаблон'}\n\n"
    text += "<b>Содержимое:</b>\n"
    text += html.escape(truncate_text(template["content"], 1000))

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=get_template_detail_keyboard(
            template_id,
            bool(template["is_default"]),
            template["user_id"] == message.from_user.id,
        ),
    )
