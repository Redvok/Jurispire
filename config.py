"""
Конфигурация Telegram-бота Jurispire.

Все секретные данные хранятся в локальном файле .env.
Файл .env не должен попадать в финальный архив проекта или систему контроля версий.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


def _get_str(name: str, default: str = "") -> str:
    """Получить строковый параметр окружения без лишних пробелов."""
    return os.getenv(name, default).strip()


def _get_int(name: str, default: int) -> int:
    """Получить целочисленный параметр окружения с безопасным значением по умолчанию."""
    raw_value = _get_str(name, str(default))
    try:
        return int(raw_value)
    except ValueError:
        return default


def _get_bool(name: str, default: bool = False) -> bool:
    """Получить булев параметр окружения."""
    raw_value = _get_str(name, str(default)).lower()
    return raw_value in {"1", "true", "yes", "y", "да"}


def _parse_admin_ids(raw_value: str) -> list[int]:
    """Преобразовать строку ADMIN_IDS в список Telegram ID администраторов."""
    admin_ids: list[int] = []
    for raw_id in raw_value.split(","):
        raw_id = raw_id.strip()
        if raw_id.isdigit():
            admin_ids.append(int(raw_id))
    return admin_ids


# ---------- Обязательные параметры ----------
BOT_TOKEN = _get_str("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не установлен. Укажите BOT_TOKEN в файле .env")

ADMIN_IDS = _parse_admin_ids(_get_str("ADMIN_IDS"))
if not ADMIN_IDS:
    raise ValueError("ADMIN_IDS не заданы. Укажите хотя бы один Telegram ID администратора в .env")

# ---------- Подключение ----------
PROXY_URL = _get_str("PROXY_URL")
PROXY_USER = _get_str("PROXY_USER")
PROXY_PASS = _get_str("PROXY_PASS")

DATABASE_PATH = _get_str("DATABASE_PATH", str(BASE_DIR / "smart_lawyer.db"))

# ---------- Директории ----------
TEMPLATES_DIR = BASE_DIR / "templates"
DOCUMENTS_DIR = BASE_DIR / "documents"
TEMP_DIR = BASE_DIR / "temp"

for directory in (TEMPLATES_DIR, DOCUMENTS_DIR, TEMP_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# ---------- AI ----------
AI_API_KEY = _get_str("OPENAI_API_KEY") or _get_str("AI_API_KEY")
AI_MODEL = _get_str("OPENAI_MODEL") or _get_str("AI_MODEL", "openai/gpt-4o-mini")
AI_PROVIDER = _get_str("AI_PROVIDER", "openrouter").lower()
AI_BASE_URL = _get_str("OPENAI_BASE_URL") or _get_str("AI_BASE_URL")

# ---------- Каталог юристов ----------
LAWYERS_PER_PAGE = _get_int("LAWYERS_PER_PAGE", 10)
MAX_CONSULTATION_QUESTION_LENGTH = _get_int("MAX_CONSULTATION_QUESTION_LENGTH", 2000)
NOTIFY_LAWYER_DIRECTLY = _get_bool("NOTIFY_LAWYER_DIRECTLY", True)

# ---------- Логирование ----------
LOG_LEVEL = _get_str("LOG_LEVEL", "INFO").upper()
LOG_FILE = _get_str("LOG_FILE", str(BASE_DIR / "jurispire.log"))
LOG_FORMAT = _get_str("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# ---------- Планировщик / обслуживание ----------
NOTIFICATION_CHECK_INTERVAL = _get_int("NOTIFICATION_CHECK_INTERVAL", 300)
TEMP_FILE_MAX_AGE_HOURS = _get_int("TEMP_FILE_MAX_AGE_HOURS", 24)

# ---------- Справочные списки ----------
CRIMEAN_CITIES = [
    "Симферополь", "Севастополь", "Ялта", "Алушта", "Евпатория",
    "Керчь", "Феодосия", "Судак", "Бахчисарай", "Джанкой",
    "Саки", "Армянск", "Красноперекопск", "Щёлкино", "Старый Крым",
    "Инкерман", "Белогорск", "Алупка", "Гурзуф", "Коктебель",
]

LAWYER_SPECIALIZATIONS = [
    "Гражданское право", "Семейное право", "Недвижимость", "Наследственное право",
    "Трудовое право", "Уголовное право", "Административное право", "Банковское право",
    "Налоговое право", "Таможенное право", "Авторское право", "Корпоративное право",
    "Арбитраж", "Защита прав потребителей", "Земельное право", "Экологическое право",
]


def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь администратором."""
    return user_id in ADMIN_IDS


def get_ai_client_config() -> dict[str, str]:
    """Вернуть настройки AI-клиента."""
    return {
        "api_key": AI_API_KEY,
        "model": AI_MODEL,
        "provider": AI_PROVIDER,
        "base_url": AI_BASE_URL,
    }
