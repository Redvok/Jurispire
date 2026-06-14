"""
Миграция существующей SQLite-базы Jurispire до актуальной схемы.
"""
from __future__ import annotations

import asyncio
import os
import sys
import aiosqlite

DEFAULT_DB_PATH = os.getenv("DATABASE_PATH", "jurispire.db")


async def column_exists(conn: aiosqlite.Connection, table: str, column: str) -> bool:
    async with conn.execute(f"PRAGMA table_info({table})") as cursor:
        rows = await cursor.fetchall()
    return any(row[1] == column for row in rows)


async def migrate_database(db_path: str = DEFAULT_DB_PATH) -> None:
    if not os.path.exists(db_path):
        print(f"База данных не найдена: {db_path}")
        return

    async with aiosqlite.connect(db_path) as conn:
        migrations = [
            ("templates", "is_default", "ALTER TABLE templates ADD COLUMN is_default INTEGER DEFAULT 0"),
            ("lawyers", "is_verified", "ALTER TABLE lawyers ADD COLUMN is_verified INTEGER DEFAULT 0"),
            ("lawyers", "is_active", "ALTER TABLE lawyers ADD COLUMN is_active INTEGER DEFAULT 1"),
            ("lawyers", "review_count", "ALTER TABLE lawyers ADD COLUMN review_count INTEGER DEFAULT 0"),
            ("lawyers", "telegram_id", "ALTER TABLE lawyers ADD COLUMN telegram_id INTEGER"),
            ("consultations", "payment_status", "ALTER TABLE consultations ADD COLUMN payment_status TEXT DEFAULT 'unpaid'"),
        ]

        for table, column, query in migrations:
            if not await column_exists(conn, table, column):
                print(f"Добавляю колонку {table}.{column}")
                await conn.execute(query)

        await conn.execute(
            "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
            (0, "system", "Системные шаблоны"),
        )
        await conn.commit()

    print("Миграция завершена успешно")


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB_PATH
    asyncio.run(migrate_database(path))
