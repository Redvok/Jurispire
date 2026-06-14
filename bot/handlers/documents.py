"""
Обработчики для работы с документами.
"""
from __future__ import annotations

import html
import logging
from pathlib import Path

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, FSInputFile

from bot.database.db import db
from bot.utils.keyboards import (
    get_documents_menu,
    get_cancel_keyboard,
    get_main_menu,
    get_documents_list_keyboard,
    get_document_detail_keyboard,
    get_document_delete_confirm_keyboard,
)
from bot.utils.helpers import format_date, parse_db_date, truncate_text
from bot.utils.docx_generator import resolve_stored_file_path, save_document_docx, to_storage_path

router = Router()
logger = logging.getLogger(__name__)


class DocumentForm(StatesGroup):
    """Состояния формы создания документа."""
    title = State()
    document_type = State()
    case_id = State()


class TemplateSelectForm(StatesGroup):
    """Состояние выбора шаблона для документа."""
    template_number = State()


async def _get_user_document(document_id: int, user_id: int):
    """Получить документ пользователя с названием дела."""
    return await db.fetch_one(
        """
        SELECT d.*, c.title AS case_title
        FROM documents d
        LEFT JOIN cases c ON d.case_id = c.id
        WHERE d.id = ? AND d.user_id = ?
        """,
        (document_id, user_id),
    )


def _extract_id(callback_data: str, prefix: str) -> int | None:
    """Безопасно извлечь ID из callback_data."""
    raw_id = callback_data.removeprefix(prefix)
    if not raw_id.isdigit():
        return None
    return int(raw_id)


@router.message(F.text == "📄 Документы")
async def documents_menu(message: Message):
    """Меню управления документами."""
    await message.answer(
        "📄 <b>Управление документами</b>\n\n"
        "Здесь можно создавать записи документов, формировать DOCX из шаблонов, "
        "генерировать документы с помощью ИИ и скачивать уже созданные файлы.",
        parse_mode="HTML",
        reply_markup=get_documents_menu(),
    )


@router.callback_query(F.data == "doc_add")
async def doc_add_start(callback: CallbackQuery, state: FSMContext):
    """Начало создания записи документа."""
    await callback.message.edit_text("➕ Создание нового документа\n\nВведите название документа:")
    await state.set_state(DocumentForm.title)
    await callback.answer()


@router.message(DocumentForm.title)
async def doc_add_title(message: Message, state: FSMContext):
    """Обработка названия документа."""
    title = message.text.strip()
    if len(title) < 2:
        await message.answer("Название должно содержать минимум 2 символа. Введите ещё раз:")
        return
    await state.update_data(title=title)
    await message.answer(
        "Введите тип документа, например: 'Исковое заявление', 'Договор', 'Жалоба':",
        reply_markup=get_cancel_keyboard(),
    )
    await state.set_state(DocumentForm.document_type)


@router.message(DocumentForm.document_type)
async def doc_add_type(message: Message, state: FSMContext):
    """Предложить привязать документ к делу."""
    document_type = message.text.strip()
    await state.update_data(document_type=document_type)

    cases = await db.fetch_all(
        "SELECT id, title FROM cases WHERE user_id = ? ORDER BY updated_at DESC LIMIT 20",
        (message.from_user.id,),
    )

    if not cases:
        await _save_document_record(message, state, case_id=None)
        return

    text = "Выберите дело для привязки документа или отправьте '-' для пропуска:\n\n"
    for index, case in enumerate(cases, 1):
        text += f"{index}. {html.escape(case['title'])}\n"
    await state.update_data(case_options={str(index): case["id"] for index, case in enumerate(cases, 1)})
    await message.answer(text, parse_mode="HTML", reply_markup=get_cancel_keyboard())
    await state.set_state(DocumentForm.case_id)


@router.message(DocumentForm.case_id)
async def doc_add_case(message: Message, state: FSMContext):
    """Обработка выбора дела для документа."""
    value = message.text.strip()
    case_id = None
    if value != "-":
        data = await state.get_data()
        options = data.get("case_options", {})
        if value not in options:
            await message.answer("Введите номер дела из списка или '-' для пропуска:")
            return
        case_id = int(options[value])
    await _save_document_record(message, state, case_id=case_id)


async def _save_document_record(message: Message, state: FSMContext, case_id: int | None) -> None:
    """Сохранить запись о документе без файла."""
    data = await state.get_data()
    await db.execute(
        """
        INSERT INTO documents (user_id, case_id, title, document_type)
        VALUES (?, ?, ?, ?)
        """,
        (message.from_user.id, case_id, data["title"], data.get("document_type")),
    )
    await message.answer(
        f"✅ Документ <b>{html.escape(data['title'])}</b> успешно создан в базе.\n\n"
        "Файл пока не прикреплён. Для создания DOCX используйте раздел «📝 Из шаблона» "
        "или «🤖 Документ от ИИ».",
        parse_mode="HTML",
        reply_markup=get_main_menu(),
    )
    await state.clear()


@router.callback_query(F.data == "doc_list")
async def doc_list(callback: CallbackQuery):
    """Список документов."""
    documents = await db.fetch_all(
        """
        SELECT d.*, c.title AS case_title
        FROM documents d
        LEFT JOIN cases c ON d.case_id = c.id
        WHERE d.user_id = ?
        ORDER BY d.created_at DESC
        LIMIT 20
        """,
        (callback.from_user.id,),
    )

    if not documents:
        await callback.message.edit_text(
            "📋 Список документов пуст.\n\nИспользуйте кнопку '➕ Создать документ' для добавления.",
            reply_markup=get_documents_menu(),
        )
        await callback.answer()
        return

    text = "📋 <b>Ваши документы</b>\n\n"
    text += "Выберите документ ниже, чтобы открыть карточку, скачать DOCX или удалить запись.\n\n"

    for index, doc in enumerate(documents, 1):
        file_status = "💾 файл есть" if doc["file_path"] else "📝 запись без файла"
        title = html.escape(truncate_text(doc["title"], 55))
        text += f"{index}. <b>{title}</b> — {file_status}\n"
        if doc["document_type"]:
            text += f"   📌 {html.escape(doc['document_type'])}\n"
        if doc["case_title"]:
            text += f"   📁 {html.escape(doc['case_title'])}\n"
        text += f"   📅 {format_date(parse_db_date(doc['created_at']))}\n\n"

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_documents_list_keyboard(documents),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("doc_view_"))
async def doc_view(callback: CallbackQuery):
    """Показать карточку документа."""
    document_id = _extract_id(callback.data, "doc_view_")
    if document_id is None:
        await callback.answer("Некорректный идентификатор документа", show_alert=True)
        return

    doc = await _get_user_document(document_id, callback.from_user.id)
    if not doc:
        await callback.answer("Документ не найден", show_alert=True)
        return

    file_path = resolve_stored_file_path(doc["file_path"])
    has_file = bool(doc["file_path"] and file_path)
    file_status = "✅ файл найден" if has_file else "⚠️ файл не найден" if doc["file_path"] else "📝 файл не прикреплён"

    text = f"📄 <b>{html.escape(doc['title'])}</b>\n\n"
    if doc["document_type"]:
        text += f"📌 <b>Тип:</b> {html.escape(doc['document_type'])}\n"
    if doc["case_title"]:
        text += f"📁 <b>Дело:</b> {html.escape(doc['case_title'])}\n"
    text += f"💾 <b>Файл:</b> {file_status}\n"
    text += f"📅 <b>Создан:</b> {format_date(parse_db_date(doc['created_at']))}\n"

    if doc["file_path"] and not file_path:
        text += "\nФайл был сохранён в базе, но сейчас не найден на диске. Возможно, проект перенесли или файл удалили."

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=get_document_detail_keyboard(document_id, has_file=has_file),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("doc_download_"))
async def doc_download(callback: CallbackQuery):
    """Скачать DOCX-файл документа."""
    document_id = _extract_id(callback.data, "doc_download_")
    if document_id is None:
        await callback.answer("Некорректный идентификатор документа", show_alert=True)
        return

    doc = await _get_user_document(document_id, callback.from_user.id)
    if not doc:
        await callback.answer("Документ не найден", show_alert=True)
        return

    file_path = resolve_stored_file_path(doc["file_path"])
    if not file_path:
        await callback.answer("Файл документа не найден на диске", show_alert=True)
        return

    await callback.message.answer_document(
        document=FSInputFile(file_path),
        caption=f"📄 {html.escape(doc['title'])}",
        parse_mode="HTML",
    )
    await callback.answer("Документ отправлен")


@router.callback_query(F.data.startswith("doc_ask_delete_"))
async def doc_delete_confirm(callback: CallbackQuery):
    """Запросить подтверждение удаления записи документа."""
    document_id = _extract_id(callback.data, "doc_ask_delete_")
    if document_id is None:
        await callback.answer("Некорректный идентификатор документа", show_alert=True)
        return

    doc = await _get_user_document(document_id, callback.from_user.id)
    if not doc:
        await callback.answer("Документ не найден", show_alert=True)
        return

    await callback.message.edit_text(
        f"🗑️ Удалить документ <b>{html.escape(doc['title'])}</b>?\n\n"
        "Будет удалена запись из базы. Если файл найден в папке documents, он тоже будет удалён.",
        parse_mode="HTML",
        reply_markup=get_document_delete_confirm_keyboard(document_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("doc_delete_confirm_"))
async def doc_delete(callback: CallbackQuery):
    """Удалить документ после подтверждения."""
    document_id = _extract_id(callback.data, "doc_delete_confirm_")
    if document_id is None:
        await callback.answer("Некорректный идентификатор документа", show_alert=True)
        return

    doc = await _get_user_document(document_id, callback.from_user.id)
    if not doc:
        await callback.answer("Документ не найден", show_alert=True)
        return

    file_path = resolve_stored_file_path(doc["file_path"])
    await db.execute(
        "DELETE FROM documents WHERE id = ? AND user_id = ?",
        (document_id, callback.from_user.id),
    )

    if file_path and file_path.is_file():
        try:
            file_path.unlink()
        except OSError:
            logger.exception("Не удалось удалить файл документа: %s", file_path)

    await callback.message.edit_text(
        "✅ Документ удалён.",
        reply_markup=get_documents_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "doc_from_template")
async def doc_from_template_start(callback: CallbackQuery, state: FSMContext):
    """Создание документа из шаблона."""
    templates = await db.get_available_templates(callback.from_user.id)

    if not templates:
        await callback.message.edit_text(
            "📋 Нет доступных шаблонов.\n\nСоздайте шаблон в разделе '📋 Шаблоны'.",
            reply_markup=get_documents_menu(),
        )
        await callback.answer()
        return

    text = "📋 Выберите шаблон для создания DOCX:\n\n"
    for index, template in enumerate(templates, 1):
        source = "📚" if template["is_default"] else "👤"
        text += f"{index}. {source} {html.escape(template['name'])}"
        if template["template_type"]:
            text += f" — {html.escape(template['template_type'])}"
        text += "\n"

    await state.update_data(template_options={str(index): template["id"] for index, template in enumerate(templates, 1)})
    await callback.message.edit_text(text + "\nВведите номер шаблона:", parse_mode="HTML")
    await state.set_state(TemplateSelectForm.template_number)
    await callback.answer()


@router.message(TemplateSelectForm.template_number)
async def doc_from_template_process(message: Message, state: FSMContext):
    """Создать DOCX из выбранного шаблона."""
    value = message.text.strip()
    data = await state.get_data()
    options = data.get("template_options", {})

    if value not in options:
        await message.answer("Введите номер шаблона из списка:")
        return

    template_id = int(options[value])
    template = await db.get_template(template_id)
    if not template or (not template["is_default"] and template["user_id"] != message.from_user.id):
        await message.answer("Шаблон не найден или недоступен.", reply_markup=get_documents_menu())
        await state.clear()
        return

    title = f"Документ из шаблона: {template['name']}"
    file_path = save_document_docx(title=title, body=template["content"])

    await db.execute(
        """
        INSERT INTO documents (user_id, title, file_path, document_type, template_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (message.from_user.id, title, to_storage_path(file_path), template["template_type"], template_id),
    )

    await message.answer_document(
        document=FSInputFile(file_path),
        caption=(
            f"📄 Документ создан из шаблона: {html.escape(template['name'])}\n\n"
            "Проверьте и заполните поля документа перед использованием."
        ),
        parse_mode="HTML",
    )
    await message.answer("Документ сохранён в разделе «📄 Документы» и доступен для повторного скачивания.", reply_markup=get_documents_menu())
    await state.clear()
