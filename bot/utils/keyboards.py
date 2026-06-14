"""
Клавиатуры для Telegram-бота Jurispire.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder


def _short(text: str, limit: int = 28) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _value(row: Mapping[str, Any], key: str, default: Any = None) -> Any:
    """Получить значение из dict или sqlite Row."""
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def get_main_menu() -> ReplyKeyboardMarkup:
    """Главное меню бота."""
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="👥 Клиенты"))
    builder.row(KeyboardButton(text="📁 Дела"))
    builder.row(KeyboardButton(text="📄 Документы"))
    builder.row(KeyboardButton(text="📋 Шаблоны"))
    builder.row(KeyboardButton(text="⏰ Дедлайны"))
    builder.row(KeyboardButton(text="🔔 Уведомления"))
    builder.row(KeyboardButton(text="👨‍⚖️ Юристы"))
    builder.row(KeyboardButton(text="📋 Мои консультации"))
    builder.row(KeyboardButton(text="ℹ️ Помощь"))
    return builder.as_markup(resize_keyboard=True)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура отмены текущего FSM-действия."""
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True)


def get_back_keyboard() -> InlineKeyboardMarkup:
    """Inline-клавиатура возврата в главное меню."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_clients_menu() -> InlineKeyboardMarkup:
    """Меню управления клиентами."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Добавить клиента", callback_data="client_add"))
    builder.row(InlineKeyboardButton(text="📋 Список клиентов", callback_data="client_list"))
    builder.row(InlineKeyboardButton(text="🔍 Найти клиента", callback_data="client_search"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_cases_menu() -> InlineKeyboardMarkup:
    """Меню управления делами."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Создать дело", callback_data="case_add"))
    builder.row(InlineKeyboardButton(text="📋 Список дел", callback_data="case_list"))
    builder.row(InlineKeyboardButton(text="🔍 Найти дело", callback_data="case_search"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_documents_menu() -> InlineKeyboardMarkup:
    """Меню управления документами."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Создать документ", callback_data="doc_add"))
    builder.row(InlineKeyboardButton(text="📋 Список документов", callback_data="doc_list"))
    builder.row(InlineKeyboardButton(text="📝 Из шаблона", callback_data="doc_from_template"))
    builder.row(InlineKeyboardButton(text="🤖 Документ от ИИ", callback_data="doc_ai_generate"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_documents_list_keyboard(documents: Sequence[Mapping[str, Any]]) -> InlineKeyboardMarkup:
    """Клавиатура списка документов с переходом в карточку."""
    builder = InlineKeyboardBuilder()

    for document in documents:
        file_icon = "💾" if _value(document, "file_path") else "📝"
        title = _short(_value(document, "title", "Документ"), 34)
        document_id = _value(document, "id")
        builder.row(InlineKeyboardButton(
            text=f"{file_icon} {title}",
            callback_data=f"doc_view_{document_id}",
        ))

    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_document_detail_keyboard(document_id: int, has_file: bool) -> InlineKeyboardMarkup:
    """Клавиатура карточки документа."""
    builder = InlineKeyboardBuilder()

    if has_file:
        builder.row(InlineKeyboardButton(text="📥 Скачать DOCX", callback_data=f"doc_download_{document_id}"))

    builder.row(InlineKeyboardButton(text="🗑️ Удалить запись", callback_data=f"doc_ask_delete_{document_id}"))
    builder.row(InlineKeyboardButton(text="◀️ К списку", callback_data="doc_list"))
    return builder.as_markup()


def get_document_delete_confirm_keyboard(document_id: int) -> InlineKeyboardMarkup:
    """Клавиатура подтверждения удаления документа."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"doc_delete_confirm_{document_id}"),
        InlineKeyboardButton(text="Отмена", callback_data=f"doc_view_{document_id}"),
    )
    return builder.as_markup()


def get_templates_menu() -> InlineKeyboardMarkup:
    """Меню управления шаблонами."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Все шаблоны", callback_data="template_list"))
    builder.row(InlineKeyboardButton(text="🔍 Поиск шаблонов", callback_data="search_templates"))
    builder.row(InlineKeyboardButton(text="📁 По типам", callback_data="template_types"))
    builder.row(InlineKeyboardButton(text="➕ Создать шаблон", callback_data="template_add"))
    builder.row(InlineKeyboardButton(text="🤖 ИИ-шаблон DOCX", callback_data="template_ai"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_template_detail_keyboard(template_id: int, is_default: bool, is_owner: bool) -> InlineKeyboardMarkup:
    """Клавиатура детальной карточки шаблона."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📥 Скачать DOCX", callback_data=f"download_template_{template_id}"),
        InlineKeyboardButton(text="✏️ Использовать", callback_data=f"use_template_{template_id}"),
    )
    if not is_default and is_owner:
        builder.row(InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"delete_template_{template_id}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад к списку", callback_data="template_list"))
    return builder.as_markup()


def get_deadlines_menu() -> InlineKeyboardMarkup:
    """Меню управления дедлайнами."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Добавить дедлайн", callback_data="deadline_add"))
    builder.row(InlineKeyboardButton(text="📋 Активные дедлайны", callback_data="deadline_list"))
    builder.row(InlineKeyboardButton(text="✅ Выполненные", callback_data="deadline_completed"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_lawyers_menu() -> InlineKeyboardMarkup:
    """Меню каталога юристов."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔍 Все юристы", callback_data="lawyers_all"))
    builder.row(InlineKeyboardButton(text="📍 По городам", callback_data="lawyers_cities"))
    builder.row(InlineKeyboardButton(text="⚖️ По специализациям", callback_data="lawyers_specializations"))
    builder.row(InlineKeyboardButton(text="💰 До 2000 руб.", callback_data="lawyers_cheap"))
    builder.row(InlineKeyboardButton(text="⭐ Лучшие по рейтингу", callback_data="lawyers_top"))
    builder.row(InlineKeyboardButton(text="🔍 Поиск юриста", callback_data="lawyers_search"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"))
    return builder.as_markup()


def get_lawyer_detail_keyboard(lawyer_id: int) -> InlineKeyboardMarkup:
    """Клавиатура карточки юриста."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Заказать консультацию", callback_data=f"consult_{lawyer_id}"))
    builder.row(InlineKeyboardButton(text="📞 Показать контакты", callback_data=f"contacts_{lawyer_id}"))
    builder.row(InlineKeyboardButton(text="⭐ Оставить отзыв", callback_data=f"review_{lawyer_id}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад к списку", callback_data="lawyers_all"))
    return builder.as_markup()


def get_lawyers_list_keyboard(lawyers: Sequence[dict], page: int = 0, total_pages: int = 1) -> InlineKeyboardMarkup:
    """Клавиатура списка юристов с пагинацией."""
    builder = InlineKeyboardBuilder()

    for lawyer in lawyers:
        builder.row(InlineKeyboardButton(
            text=f"👨‍⚖️ {_short(lawyer['full_name'], 24)}",
            callback_data=f"lawyer_{lawyer['id']}",
        ))

    pagination_buttons: list[InlineKeyboardButton] = []
    if page > 0:
        pagination_buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"lawyers_page_{page - 1}"))
    pagination_buttons.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="no_action"))
    if page < total_pages - 1:
        pagination_buttons.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"lawyers_page_{page + 1}"))

    if pagination_buttons:
        builder.row(*pagination_buttons)

    builder.row(InlineKeyboardButton(text="◀️ В меню юристов", callback_data="lawyers_back"))
    return builder.as_markup()


def get_cities_keyboard(cities: Sequence[str]) -> InlineKeyboardMarkup:
    """Клавиатура городов. В callback используется индекс, чтобы не превышать лимит Telegram."""
    builder = InlineKeyboardBuilder()
    for index in range(0, len(cities), 2):
        buttons = [
            InlineKeyboardButton(text=city, callback_data=f"city_index_{index + offset}")
            for offset, city in enumerate(cities[index:index + 2])
        ]
        builder.row(*buttons)
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="lawyers_back"))
    return builder.as_markup()


def get_specializations_keyboard(specializations: Sequence[str]) -> InlineKeyboardMarkup:
    """Клавиатура специализаций. В callback используется индекс, чтобы не превышать лимит Telegram."""
    builder = InlineKeyboardBuilder()
    for index, specialization in enumerate(specializations[:20]):
        builder.row(InlineKeyboardButton(text=_short(specialization, 40), callback_data=f"spec_index_{index}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="lawyers_back"))
    return builder.as_markup()


def get_consultation_status_keyboard(consultation_id: int) -> InlineKeyboardMarkup:
    """Клавиатура изменения статуса консультации для администратора."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Принять", callback_data=f"consult_status_{consultation_id}_accepted"))
    builder.row(InlineKeyboardButton(text="🔄 В процессе", callback_data=f"consult_status_{consultation_id}_in_progress"))
    builder.row(InlineKeyboardButton(text="🏁 Завершить", callback_data=f"consult_status_{consultation_id}_completed"))
    builder.row(InlineKeyboardButton(text="❌ Отклонить", callback_data=f"consult_status_{consultation_id}_cancelled"))
    builder.row(InlineKeyboardButton(text="◀️ К заявкам", callback_data="admin_consultations"))
    return builder.as_markup()


def get_admin_lawyers_menu() -> InlineKeyboardMarkup:
    """Админское меню управления юристами и консультациями."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Добавить юриста", callback_data="admin_lawyer_add"))
    builder.row(InlineKeyboardButton(text="📋 Список всех юристов", callback_data="admin_lawyer_list"))
    builder.row(InlineKeyboardButton(text="✏️ Редактировать юриста", callback_data="admin_lawyer_edit"))
    builder.row(InlineKeyboardButton(text="✅ Верифицировать", callback_data="admin_lawyer_verify"))
    builder.row(InlineKeyboardButton(text="❌ Деактивировать", callback_data="admin_lawyer_deactivate"))
    builder.row(InlineKeyboardButton(text="📊 Консультации", callback_data="admin_consultations"))
    builder.row(InlineKeyboardButton(text="◀️ Назад в меню", callback_data="main_menu"))
    return builder.as_markup()


def get_rating_keyboard(lawyer_id: int) -> InlineKeyboardMarkup:
    """Клавиатура оценки юриста."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="1 ⭐", callback_data=f"rate_{lawyer_id}_1"),
        InlineKeyboardButton(text="2 ⭐", callback_data=f"rate_{lawyer_id}_2"),
        InlineKeyboardButton(text="3 ⭐", callback_data=f"rate_{lawyer_id}_3"),
        InlineKeyboardButton(text="4 ⭐", callback_data=f"rate_{lawyer_id}_4"),
        InlineKeyboardButton(text="5 ⭐", callback_data=f"rate_{lawyer_id}_5"),
    )
    builder.row(InlineKeyboardButton(text="◀️ Отмена", callback_data=f"lawyer_{lawyer_id}"))
    return builder.as_markup()


def get_confirmation_keyboard(action: str, item_id: int) -> InlineKeyboardMarkup:
    """Клавиатура подтверждения действия."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_{action}_{item_id}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel_{action}_{item_id}"),
    )
    return builder.as_markup()


def get_yes_no_keyboard(callback_prefix: str) -> InlineKeyboardMarkup:
    """Клавиатура Да/Нет."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Да", callback_data=f"{callback_prefix}_yes"),
        InlineKeyboardButton(text="❌ Нет", callback_data=f"{callback_prefix}_no"),
    )
    return builder.as_markup()


def get_case_status_keyboard(case_id: int) -> InlineKeyboardMarkup:
    """Клавиатура изменения статуса дела."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🟢 Активно", callback_data=f"case_status_{case_id}_active"))
    builder.row(InlineKeyboardButton(text="✅ Завершено", callback_data=f"case_status_{case_id}_completed"))
    builder.row(InlineKeyboardButton(text="📦 Архивировано", callback_data=f"case_status_{case_id}_archived"))
    builder.row(InlineKeyboardButton(text="◀️ К списку дел", callback_data="case_list"))
    return builder.as_markup()


def get_consultation_actions_keyboard(consultation_id: int) -> InlineKeyboardMarkup:
    """Клавиатура действий с консультацией."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📋 Подробнее", callback_data=f"admin_consult_{consultation_id}"))
    builder.row(InlineKeyboardButton(text="◀️ К заявкам", callback_data="admin_consultations"))
    return builder.as_markup()
