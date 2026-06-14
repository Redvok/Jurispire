"""
Вспомогательные функции для Telegram-бота Jurispire.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
import json
import re


def format_date(date: Optional[datetime]) -> str:
    """Форматировать дату для отображения пользователю."""
    if date is None:
        return "Не указано"
    return date.strftime("%d.%m.%Y %H:%M")


def format_date_short(date: Optional[datetime]) -> str:
    """Короткое форматирование даты."""
    if date is None:
        return "Не указано"
    return date.strftime("%d.%m.%Y")


def get_status_emoji(status: str | None) -> str:
    """Получить эмодзи для статуса."""
    if not status:
        return "⚪"
    status_emojis = {
        "active": "🟢",
        "completed": "✅",
        "pending": "⏳",
        "cancelled": "❌",
        "archived": "📦",
        "in_progress": "🔄",
        "accepted": "✅",
        "unpaid": "💳",
        "paid": "✅",
    }
    return status_emojis.get(status.lower(), "⚪")


def translate_status(status: str | None) -> str:
    """Перевести технический статус в понятный текст."""
    if not status:
        return "Не указан"
    statuses = {
        "active": "активно",
        "completed": "завершено",
        "pending": "ожидает обработки",
        "cancelled": "отменено",
        "archived": "в архиве",
        "in_progress": "в процессе",
        "accepted": "принято",
        "unpaid": "не оплачено",
        "paid": "оплачено",
    }
    return statuses.get(status, status)


def truncate_text(text: str | None, max_length: int = 50) -> str:
    """Обрезать текст до указанной длины."""
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def validate_email(email: str | None) -> bool:
    """Простая проверка email."""
    if not email:
        return False
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return re.match(pattern, email) is not None


def validate_phone(phone: str | None) -> bool:
    """Простая проверка телефона."""
    if not phone:
        return False
    digits = "".join(filter(str.isdigit, phone))
    return 10 <= len(digits) <= 15


def parse_db_date(date_value: Any) -> Optional[datetime]:
    """Преобразовать дату из SQLite в datetime."""
    if date_value is None:
        return None

    if isinstance(date_value, datetime):
        return date_value

    date_str = str(date_value)
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except (ValueError, TypeError):
            continue

    try:
        return datetime.fromisoformat(date_str)
    except (ValueError, TypeError):
        return None


def format_price(price: Optional[int | float]) -> str:
    """Форматировать цену."""
    if price is None:
        return "Не указана"
    try:
        return f"{int(price):,} руб.".replace(",", " ")
    except (TypeError, ValueError):
        return "Не указана"


def format_experience(years: int | None) -> str:
    """Форматировать опыт работы."""
    years = int(years or 0)
    if years == 0:
        return "Менее года"
    if years == 1:
        return "1 год"
    if 2 <= years <= 4:
        return f"{years} года"
    return f"{years} лет"


def format_rating(rating: float | None) -> str:
    """Форматировать рейтинг юриста."""
    rating = float(rating or 0)
    if rating <= 0:
        return "Нет оценок"
    rounded = max(0, min(5, int(round(rating))))
    stars = "⭐" * rounded + "☆" * (5 - rounded)
    return f"{stars} ({rating:.1f}/5)"


def parse_contacts(contacts_json: str | dict | None) -> dict[str, str]:
    """Преобразовать JSON-строку контактов в словарь."""
    if not contacts_json:
        return {}
    if isinstance(contacts_json, dict):
        return contacts_json
    try:
        data = json.loads(contacts_json)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def format_contacts(contacts: dict[str, str]) -> str:
    """Форматировать контакты для Telegram-сообщения."""
    if not contacts:
        return "Контакты не указаны"

    parts: list[str] = []
    if contacts.get("phone"):
        parts.append(f"📱 Телефон: {contacts['phone']}")
    if contacts.get("telegram"):
        username = str(contacts["telegram"]).lstrip("@")
        parts.append(f"📲 Telegram: @{username}")
    if contacts.get("email"):
        parts.append(f"📧 Email: {contacts['email']}")
    if contacts.get("website"):
        parts.append(f"🌐 Сайт: {contacts['website']}")

    return "\n".join(parts) if parts else "Контакты не указаны"


def split_into_chunks(text: str, max_length: int = 4096) -> list[str]:
    """Разделить длинный текст на части для Telegram."""
    if len(text) <= max_length:
        return [text]

    chunks: list[str] = []
    current = text
    while current:
        if len(current) <= max_length:
            chunks.append(current)
            break

        split_pos = current.rfind("\n", 0, max_length)
        if split_pos == -1:
            split_pos = current.rfind(" ", 0, max_length)
        if split_pos == -1:
            split_pos = max_length

        chunks.append(current[:split_pos])
        current = current[split_pos:].lstrip()

    return chunks


def validate_lawyer_data(data: dict[str, Any]) -> list[str]:
    """Проверить данные юриста перед сохранением."""
    errors: list[str] = []

    if not data.get("full_name") or len(str(data["full_name"]).strip()) < 2:
        errors.append("ФИО должно содержать минимум 2 символа")
    if not data.get("specialization") or len(str(data["specialization"]).strip()) < 2:
        errors.append("Укажите специализацию")
    if not data.get("city") or len(str(data["city"]).strip()) < 2:
        errors.append("Укажите город")
    if not data.get("price_consultation") or int(data["price_consultation"]) <= 0:
        errors.append("Укажите корректную цену консультации")
    if int(data.get("experience_years", 0) or 0) < 0:
        errors.append("Опыт работы не может быть отрицательным")

    contacts = data.get("contacts") or {}
    if contacts.get("email") and not validate_email(contacts["email"]):
        errors.append("Укажите корректный email юриста")
    if contacts.get("phone") and not validate_phone(contacts["phone"]):
        errors.append("Укажите корректный телефон юриста")

    return errors
