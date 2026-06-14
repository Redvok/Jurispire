"""
Обработчики, связанные с ИИ:
- генерация документов и шаблонов;
- пояснение статей по номеру.
"""
from __future__ import annotations

import html
import re

from aiogram import Router, F
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, FSInputFile

from bot.database.db import db
from bot.utils.ai_client import generate_legal_document_text, explain_law_article
from bot.utils.docx_generator import create_docx_from_text, create_standard_legal_template, save_document_docx, to_storage_path
from bot.utils.keyboards import get_main_menu, get_templates_menu, get_documents_menu

router = Router()


_DATE_PATTERN = r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
_LAW_NUMBER_PATTERN = (
    r"(?:№\s*)?\d+\s*(?:[-–—]\s*)?"
    r"(?:фз|федеральн(?:ый|ого|ом|ым)?\s+закон(?:а|е|ом)?)"
)

_LAW_REFERENCE_PATTERNS = (
    # ст 159 УК РФ, статья 12.8 КоАП РФ, ст. 333.19 НК РФ
    re.compile(r"(?i)\b(?:ст\.?|статья)\s*\d+(?:[.\-]\d+)*(?:\s*[А-ЯA-Z]{2,8}\s*РФ)?\b"),
    # статья от 27.07.2006 98 ФЗ, ст. от 27-07-2006 №98-ФЗ
    re.compile(rf"(?i)\b(?:ст\.?|статья)\s*(?:от\s*)?{_DATE_PATTERN}\s*(?:г\.?)?\s*{_LAW_NUMBER_PATTERN}\b"),
    # от 27.07.2006 98 ФЗ, 27.07.2006 № 98-ФЗ
    re.compile(rf"(?i)\b(?:от\s*)?{_DATE_PATTERN}\s*(?:г\.?)?\s*{_LAW_NUMBER_PATTERN}\b"),
    # 98-ФЗ от 27.07.2006, № 98 ФЗ от 27.07.2006
    re.compile(rf"(?i)\b{_LAW_NUMBER_PATTERN}\s*(?:от\s*)?{_DATE_PATTERN}\b"),
    # 98 ФЗ, 98-ФЗ, №98-ФЗ, федеральный закон 98
    re.compile(rf"(?i)\b(?:{_LAW_NUMBER_PATTERN}|(?:фз|федеральн(?:ый|ого|ом|ым)?\s+закон(?:а|е|ом)?)\s*(?:№\s*)?\d+)\b"),
)


def is_law_reference_query(text: str) -> bool:
    """Проверить, похоже ли сообщение на запрос по статье или федеральному закону."""
    normalized = " ".join((text or "").strip().split())
    if not normalized or normalized.startswith("/"):
        return False
    return any(pattern.search(normalized) for pattern in _LAW_REFERENCE_PATTERNS)


class LawReferenceFilter(BaseFilter):
    """Фильтр для гибкого распознавания ссылок на статьи и федеральные законы."""

    async def __call__(self, message: Message) -> bool:
        return is_law_reference_query(message.text or "")


class TemplateAIForm(StatesGroup):
    """Состояние генерации шаблона ИИ."""
    description = State()


class DocumentAIForm(StatesGroup):
    """Состояние генерации документа ИИ."""
    description = State()


@router.callback_query(F.data == "template_ai")
async def template_ai_start(callback: CallbackQuery, state: FSMContext):
    """Начало генерации шаблона документа ИИ."""
    await callback.message.edit_text(
        "🤖 Генерация шаблона документа с помощью ИИ.\n\n"
        "Кратко опишите, какой документ нужен.\n"
        "Например: «Исковое заявление о взыскании задолженности по договору займа»."
    )
    await state.set_state(TemplateAIForm.description)
    await callback.answer()


@router.message(TemplateAIForm.description)
async def template_ai_generate(message: Message, state: FSMContext):
    """Генерация текста шаблона, сохранение в БД и отправка DOCX."""
    description = message.text.strip()
    if len(description) < 5:
        await message.answer("Опишите документ подробнее:")
        return

    await message.answer("⌛ Генерирую шаблон документа...")

    text = await generate_legal_document_text(description)
    title = f"ИИ-шаблон: {description[:40]}".strip()

    await db.add_template(
        user_id=message.from_user.id,
        name=title,
        content=text,
        template_type="ИИ-шаблон",
    )

    file_path = create_docx_from_text(title=title, body=text)
    await message.answer_document(
        document=FSInputFile(file_path),
        caption=f"Готовый шаблон документа (DOCX)\n\nНазвание: {html.escape(title)}",
        parse_mode="HTML",
    )
    await message.answer("Шаблон сохранён в разделе «📋 Шаблоны».", reply_markup=get_templates_menu())
    await state.clear()


@router.callback_query(F.data == "doc_ai_generate")
async def doc_ai_start(callback: CallbackQuery, state: FSMContext):
    """Начало генерации готового документа DOCX с помощью ИИ."""
    await callback.message.edit_text(
        "🤖 Генерация юридического документа в формате DOCX.\n\n"
        "Опишите, какой документ нужен и для какой ситуации.\n"
        "Например: «Договор возмездного оказания юридических услуг между юристом и физическим лицом»."
    )
    await state.set_state(DocumentAIForm.description)
    await callback.answer()


@router.message(DocumentAIForm.description)
async def doc_ai_generate(message: Message, state: FSMContext):
    """Генерация текста документа, сохранение файла и записи в БД."""
    description = message.text.strip()
    if len(description) < 5:
        await message.answer("Опишите документ подробнее:")
        return

    await message.answer("⌛ Генерирую документ...")

    text = await generate_legal_document_text(description)
    title = f"Документ: {description[:40]}".strip()
    file_path = save_document_docx(title=title, body=text)

    await db.execute(
        """
        INSERT INTO documents (user_id, title, file_path, document_type)
        VALUES (?, ?, ?, ?)
        """,
        (message.from_user.id, title, to_storage_path(file_path), "ИИ-документ"),
    )

    await message.answer_document(
        document=FSInputFile(file_path),
        caption=f"Сгенерированный документ (DOCX)\n\n{html.escape(title)}",
        parse_mode="HTML",
    )
    await message.answer("Документ сохранён в разделе «📄 Документы» и доступен для повторного скачивания.", reply_markup=get_documents_menu())
    await state.clear()


@router.message(Command("article"))
async def cmd_article(message: Message):
    """Команда /article <номер> — пояснение статьи."""
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование:\n/article 159 УК РФ\n\nИли отправьте сообщение вида «ст 159 УК РФ».")
        return

    await _reply_with_article_explanation(message, parts[1].strip())


@router.message(LawReferenceFilter())
async def any_article_message(message: Message):
    """Обработка обычного текста со ссылкой на статью или федеральный закон."""
    await _reply_with_article_explanation(message, message.text.strip())


async def _reply_with_article_explanation(message: Message, query: str):
    """Ответить пояснением статьи."""
    await message.answer("⌛ Формирую пояснение к статье...")
    text = await explain_law_article(query)
    await message.answer(text, reply_markup=get_main_menu())


@router.message(Command("samples"))
async def cmd_samples(message: Message):
    """Выдать базовые типовые шаблоны DOCX."""
    for code in ("claim", "contract", "complaint"):
        title, body = create_standard_legal_template(code)
        file_path = create_docx_from_text(title=title, body=body)
        await message.answer_document(document=FSInputFile(file_path), caption=f"Типовой шаблон: {title}")

    await message.answer(
        "Это базовые типовые шаблоны. Их можно доработать вручную или использовать ИИ для генерации более точного документа.",
        reply_markup=get_main_menu(),
    )
