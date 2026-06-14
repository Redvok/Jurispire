"""
Скрипт проверки готовности проекта Jurispire к запуску.

Проверяет структуру проекта, .env, обязательные настройки и установленные зависимости.
Не выводит значения токенов и API-ключей в консоль.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

from dotenv import dotenv_values

PROJECT_NAME = "Jurispire"
REQUIRED_PYTHON_MIN = (3, 10)
REQUIRED_PYTHON_MAX = (3, 12)

REQUIRED_DIRECTORIES = [
    "bot",
    "bot/handlers",
    "bot/utils",
    "bot/database",
    "bot/models",
]

REQUIRED_FILES = [
    "main.py",
    "config.py",
    "requirements.txt",
    ".env.example",
]

REQUIRED_PACKAGES = [
    "aiogram",
    "aiosqlite",
    "dotenv",
    "docx",
    "openai",
]

PLACEHOLDER_VALUES = {
    "",
    "your_bot_token_here",
    "replace_with_token",
    "replace_with_telegram_bot_token",
    "0000000000:replace_with_telegram_bot_token",
}


def print_header() -> None:
    print("=" * 60)
    print(f"Проверка готовности проекта {PROJECT_NAME}")
    print("=" * 60)


def check_python() -> None:
    version = sys.version_info
    current = (version.major, version.minor)
    if current < REQUIRED_PYTHON_MIN or current > REQUIRED_PYTHON_MAX:
        raise RuntimeError(
            f"Рекомендуется Python {REQUIRED_PYTHON_MIN[0]}.{REQUIRED_PYTHON_MIN[1]}-"
            f"{REQUIRED_PYTHON_MAX[0]}.{REQUIRED_PYTHON_MAX[1]}. "
            f"Установлена версия {version.major}.{version.minor}.{version.micro}"
        )
    print(f"[OK] Python {version.major}.{version.minor}.{version.micro}")


def _is_placeholder(value: str | None) -> bool:
    if value is None:
        return True
    return value.strip().lower() in PLACEHOLDER_VALUES


def check_env() -> dict[str, str]:
    env_path = Path(".env")
    example_path = Path(".env.example")

    if not example_path.exists():
        raise RuntimeError("Файл .env.example не найден")

    if not env_path.exists():
        raise RuntimeError("Файл .env не найден. Скопируйте .env.example в .env и заполните настройки")

    env_values = {key: str(value or "") for key, value in dotenv_values(env_path).items()}

    bot_token = env_values.get("BOT_TOKEN")
    if _is_placeholder(bot_token):
        raise RuntimeError("BOT_TOKEN в .env не заполнен")

    admin_ids = env_values.get("ADMIN_IDS", "")
    parsed_admin_ids = [item.strip() for item in admin_ids.split(",") if item.strip().isdigit()]
    if not parsed_admin_ids:
        raise RuntimeError("ADMIN_IDS в .env не заполнен или указан неверно")

    print("[OK] .env найден, обязательные параметры заполнены")
    print(f"[OK] Администраторов в .env: {len(parsed_admin_ids)}")
    return env_values


def check_paths() -> None:
    for directory in REQUIRED_DIRECTORIES:
        path = Path(directory)
        if not path.exists() or not path.is_dir():
            raise RuntimeError(f"Директория {directory} не найдена")
        print(f"[OK] Директория {directory} существует")

    for file_name in REQUIRED_FILES:
        path = Path(file_name)
        if not path.exists() or not path.is_file():
            raise RuntimeError(f"Файл {file_name} не найден")
        print(f"[OK] Файл {file_name} существует")


def check_runtime_directories() -> None:
    for directory in ("documents", "temp"):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        print(f"[OK] Рабочая директория {directory} доступна")


def check_database_path(env_values: dict[str, str]) -> None:
    database_path = Path(env_values.get("DATABASE_PATH", "smart_lawyer.db") or "smart_lawyer.db")
    if database_path.exists():
        print(f"[OK] База данных найдена: {database_path}")
    else:
        print(f"[INFO] База данных пока не найдена: {database_path}")
        print("[INFO] Она будет создана при первом запуске, если проект настроен на автоматическую инициализацию")


def check_packages() -> None:
    for package in REQUIRED_PACKAGES:
        try:
            module = importlib.import_module(package)
            version = getattr(module, "__version__", "установлен")
            print(f"[OK] {package}: {version}")
        except ImportError as exc:
            raise RuntimeError(
                f"Пакет {package} не установлен. Выполните: pip install -r requirements.txt"
            ) from exc


def main() -> None:
    print_header()
    try:
        check_python()
        env_values = check_env()
        check_paths()
        check_runtime_directories()
        check_database_path(env_values)
        check_packages()
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("[SUCCESS] Все основные проверки пройдены")
    print("Проект готов к запуску: python main.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
