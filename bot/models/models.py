"""
Модели данных для проекта Jurispire.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional
import json


@dataclass
class User:
    """Модель пользователя Telegram-бота."""
    user_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    created_at: Optional[datetime] = None


@dataclass
class Client:
    """Модель клиента."""
    id: Optional[int] = None
    user_id: int = 0
    name: str = ""
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None


@dataclass
class Case:
    """Модель юридического дела."""
    id: Optional[int] = None
    user_id: int = 0
    client_id: Optional[int] = None
    title: str = ""
    description: Optional[str] = None
    status: str = "active"
    case_type: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class LegalDocument:
    """Модель документа."""
    id: Optional[int] = None
    user_id: int = 0
    case_id: Optional[int] = None
    title: str = ""
    file_path: Optional[str] = None
    document_type: Optional[str] = None
    template_id: Optional[int] = None
    created_at: Optional[datetime] = None


@dataclass
class Template:
    """Модель шаблона документа."""
    id: Optional[int] = None
    user_id: int = 0
    name: str = ""
    content: str = ""
    template_type: Optional[str] = None
    is_default: bool = False
    created_at: Optional[datetime] = None


@dataclass
class Deadline:
    """Модель дедлайна или задачи."""
    id: Optional[int] = None
    user_id: int = 0
    case_id: Optional[int] = None
    title: str = ""
    description: Optional[str] = None
    deadline_date: Optional[datetime] = None
    is_completed: bool = False
    created_at: Optional[datetime] = None


@dataclass
class Notification:
    """Модель уведомления."""
    id: Optional[int] = None
    user_id: int = 0
    message: str = ""
    notification_type: Optional[str] = None
    is_read: bool = False
    created_at: Optional[datetime] = None


@dataclass
class Lawyer:
    """Модель юриста."""
    id: Optional[int] = None
    user_id: Optional[int] = None
    full_name: str = ""
    specialization: str = ""
    city: str = ""
    experience_years: int = 0
    price_consultation: int = 0
    price_document: Optional[int] = None
    contacts: str = "{}"
    description: Optional[str] = None
    rating: float = 0.0
    review_count: int = 0
    is_verified: bool = False
    is_active: bool = True
    telegram_id: Optional[int] = None
    created_at: Optional[datetime] = None

    def get_contacts_dict(self) -> dict:
        """Получить контакты в виде словаря."""
        try:
            data = json.loads(self.contacts)
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, TypeError):
            return {}

    def get_formatted_contacts(self) -> str:
        """Получить контакты в форматированном виде."""
        contacts = self.get_contacts_dict()
        if not contacts:
            return "Контакты не указаны"

        result: list[str] = []
        if contacts.get("phone"):
            result.append(f"📱 Телефон: {contacts['phone']}")
        if contacts.get("telegram"):
            result.append(f"📲 Telegram: @{str(contacts['telegram']).lstrip('@')}")
        if contacts.get("email"):
            result.append(f"📧 Email: {contacts['email']}")
        if contacts.get("website"):
            result.append(f"🌐 Сайт: {contacts['website']}")

        return "\n".join(result) if result else "Контакты не указаны"


@dataclass
class Consultation:
    """Модель консультации."""
    id: Optional[int] = None
    user_id: int = 0
    lawyer_id: int = 0
    question: str = ""
    contact_info: Optional[str] = None
    status: str = "pending"
    price: Optional[int] = None
    payment_status: str = "unpaid"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def get_status_emoji(self) -> str:
        """Получить эмодзи статуса."""
        emojis = {
            "pending": "⏳",
            "accepted": "✅",
            "in_progress": "🔄",
            "completed": "🏁",
            "cancelled": "❌",
        }
        return emojis.get(self.status, "❓")


@dataclass
class LawyerReview:
    """Модель отзыва о юристе."""
    id: Optional[int] = None
    lawyer_id: int = 0
    user_id: int = 0
    consultation_id: Optional[int] = None
    rating: int = 5
    comment: Optional[str] = None
    created_at: Optional[datetime] = None

    def get_rating_stars(self) -> str:
        """Получить рейтинг в виде звёзд."""
        rating = max(1, min(5, int(self.rating)))
        return "⭐" * rating + "☆" * (5 - rating)
