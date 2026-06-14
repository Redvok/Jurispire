"""
Инициализация и управление базой данных Jurispire.
"""
from __future__ import annotations

import json
from typing import Any, Optional

import aiosqlite

from config import DATABASE_PATH


class Database:
    """Асинхронный класс для работы с SQLite."""

    def __init__(self, db_path: str = DATABASE_PATH):
        self.db_path = db_path
        self.conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        """Подключиться к базе данных и создать таблицы."""
        self.conn = await aiosqlite.connect(self.db_path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA foreign_keys = ON")
        await self.init_tables()

    async def close(self) -> None:
        """Закрыть соединение с базой данных."""
        if self.conn:
            await self.conn.close()
            self.conn = None

    def _require_connection(self) -> aiosqlite.Connection:
        if self.conn is None:
            raise RuntimeError("База данных не подключена")
        return self.conn

    async def init_tables(self) -> None:
        """Создать таблицы и индексы, если они отсутствуют."""
        conn = self._require_connection()
        async with conn.cursor() as cursor:
            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    phone TEXT,
                    email TEXT,
                    address TEXT,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    client_id INTEGER,
                    title TEXT NOT NULL,
                    description TEXT,
                    status TEXT DEFAULT 'active',
                    case_type TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE SET NULL
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    case_id INTEGER,
                    title TEXT NOT NULL,
                    file_path TEXT,
                    document_type TEXT,
                    template_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE SET NULL,
                    FOREIGN KEY (template_id) REFERENCES templates(id) ON DELETE SET NULL
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    content TEXT NOT NULL,
                    template_type TEXT,
                    is_default INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS deadlines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    case_id INTEGER,
                    title TEXT NOT NULL,
                    description TEXT,
                    deadline_date TIMESTAMP NOT NULL,
                    is_completed INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE SET NULL
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    notification_type TEXT,
                    is_read INTEGER DEFAULT 0,
                    related_table TEXT,
                    related_id INTEGER,
                    remind_key TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS lawyers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    full_name TEXT NOT NULL,
                    specialization TEXT NOT NULL,
                    city TEXT NOT NULL,
                    experience_years INTEGER DEFAULT 0,
                    price_consultation INTEGER NOT NULL,
                    price_document INTEGER,
                    contacts TEXT NOT NULL DEFAULT '{}',
                    description TEXT,
                    rating REAL DEFAULT 0,
                    review_count INTEGER DEFAULT 0,
                    is_verified INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    telegram_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS consultations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    lawyer_id INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    contact_info TEXT,
                    status TEXT DEFAULT 'pending',
                    price INTEGER,
                    payment_status TEXT DEFAULT 'unpaid',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (lawyer_id) REFERENCES lawyers(id) ON DELETE CASCADE
                )
                """
            )

            await cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS lawyer_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lawyer_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    consultation_id INTEGER,
                    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
                    comment TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (lawyer_id) REFERENCES lawyers(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (consultation_id) REFERENCES consultations(id) ON DELETE SET NULL
                )
                """
            )

            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_clients_user ON clients(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_cases_user ON cases(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_cases_client ON cases(client_id)",
                "CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_documents_case ON documents(case_id)",
                "CREATE INDEX IF NOT EXISTS idx_lawyers_city ON lawyers(city)",
                "CREATE INDEX IF NOT EXISTS idx_lawyers_specialization ON lawyers(specialization)",
                "CREATE INDEX IF NOT EXISTS idx_lawyers_price ON lawyers(price_consultation)",
                "CREATE INDEX IF NOT EXISTS idx_lawyers_rating ON lawyers(rating)",
                "CREATE INDEX IF NOT EXISTS idx_consultations_user ON consultations(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_consultations_lawyer ON consultations(lawyer_id)",
                "CREATE INDEX IF NOT EXISTS idx_reviews_lawyer ON lawyer_reviews(lawyer_id)",
                "CREATE INDEX IF NOT EXISTS idx_templates_default ON templates(is_default)",
                "CREATE INDEX IF NOT EXISTS idx_templates_user ON templates(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_deadlines_user ON deadlines(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_deadlines_date ON deadlines(deadline_date)",
                "CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read)",
            ]
            for query in indexes:
                await cursor.execute(query)

            await conn.commit()

        await self._check_and_update_schema()
        await self.create_default_templates()

    async def _column_exists(self, table: str, column: str) -> bool:
        rows = await self.fetch_all(f"PRAGMA table_info({table})")
        return any(row["name"] == column for row in rows)

    async def _check_and_update_schema(self) -> None:
        """Добавить недостающие поля для старых баз данных."""
        migrations = [
            ("templates", "is_default", "ALTER TABLE templates ADD COLUMN is_default INTEGER DEFAULT 0"),
            ("lawyers", "is_verified", "ALTER TABLE lawyers ADD COLUMN is_verified INTEGER DEFAULT 0"),
            ("lawyers", "is_active", "ALTER TABLE lawyers ADD COLUMN is_active INTEGER DEFAULT 1"),
            ("lawyers", "review_count", "ALTER TABLE lawyers ADD COLUMN review_count INTEGER DEFAULT 0"),
            ("lawyers", "telegram_id", "ALTER TABLE lawyers ADD COLUMN telegram_id INTEGER"),
            ("consultations", "payment_status", "ALTER TABLE consultations ADD COLUMN payment_status TEXT DEFAULT 'unpaid'"),
            ("notifications", "related_table", "ALTER TABLE notifications ADD COLUMN related_table TEXT"),
            ("notifications", "related_id", "ALTER TABLE notifications ADD COLUMN related_id INTEGER"),
            ("notifications", "remind_key", "ALTER TABLE notifications ADD COLUMN remind_key TEXT"),
        ]

        for table, column, query in migrations:
            if not await self._column_exists(table, column):
                await self.execute(query)

        notification_indexes = [
            "CREATE INDEX IF NOT EXISTS idx_notifications_entity ON notifications(related_table, related_id)",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_notifications_unique_reminder
            ON notifications(user_id, notification_type, related_table, related_id, remind_key)
            """,
        ]
        for query in notification_indexes:
            await self.execute(query)

        await self.execute(
            "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
            (0, "system", "Системные шаблоны"),
        )

    async def execute(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        conn = self._require_connection()
        cursor = await conn.execute(query, params)
        await conn.commit()
        return cursor

    async def fetch_one(self, query: str, params: tuple = ()) -> Optional[aiosqlite.Row]:
        conn = self._require_connection()
        async with conn.execute(query, params) as cursor:
            return await cursor.fetchone()

    async def fetch_all(self, query: str, params: tuple = ()) -> list[aiosqlite.Row]:
        conn = self._require_connection()
        async with conn.execute(query, params) as cursor:
            return await cursor.fetchall()

    # ---------- Пользователи ----------

    async def ensure_user(self, user_id: int, username: Optional[str], full_name: Optional[str]) -> None:
        await self.execute(
            """
            INSERT INTO users (user_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (user_id, username, full_name),
        )

    # ---------- Клиенты ----------

    async def search_clients(self, user_id: int, query_text: str):
        q = f"%{query_text}%"
        return await self.fetch_all(
            """
            SELECT * FROM clients
            WHERE user_id = ? AND (name LIKE ? OR phone LIKE ? OR email LIKE ? OR notes LIKE ?)
            ORDER BY created_at DESC
            LIMIT 20
            """,
            (user_id, q, q, q, q),
        )

    # ---------- Дела ----------

    async def search_cases(self, user_id: int, query_text: str):
        q = f"%{query_text}%"
        return await self.fetch_all(
            """
            SELECT c.*, cl.name AS client_name
            FROM cases c
            LEFT JOIN clients cl ON c.client_id = cl.id
            WHERE c.user_id = ? AND (c.title LIKE ? OR c.description LIKE ? OR c.case_type LIKE ? OR cl.name LIKE ?)
            ORDER BY c.updated_at DESC
            LIMIT 20
            """,
            (user_id, q, q, q, q),
        )

    # ---------- Юристы ----------

    async def get_lawyer(self, lawyer_id: int):
        return await self.fetch_one("SELECT * FROM lawyers WHERE id = ? AND is_active = 1", (lawyer_id,))

    async def get_lawyer_admin(self, lawyer_id: int):
        return await self.fetch_one("SELECT * FROM lawyers WHERE id = ?", (lawyer_id,))

    async def get_lawyers(
        self,
        city: Optional[str] = None,
        specialization: Optional[str] = None,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        min_rating: Optional[float] = None,
        limit: int = 20,
    ):
        query = "SELECT * FROM lawyers WHERE is_active = 1"
        params: list[Any] = []
        if city:
            query += " AND city LIKE ?"
            params.append(f"%{city}%")
        if specialization:
            query += " AND specialization LIKE ?"
            params.append(f"%{specialization}%")
        if min_price is not None:
            query += " AND price_consultation >= ?"
            params.append(min_price)
        if max_price is not None:
            query += " AND price_consultation <= ?"
            params.append(max_price)
        if min_rating is not None:
            query += " AND rating >= ?"
            params.append(min_rating)
        query += " ORDER BY rating DESC, review_count DESC LIMIT ?"
        params.append(limit)
        return await self.fetch_all(query, tuple(params))

    async def get_cities(self) -> list[str]:
        rows = await self.fetch_all("SELECT DISTINCT city FROM lawyers WHERE is_active = 1 ORDER BY city")
        return [row["city"] for row in rows]

    async def get_specializations(self) -> list[str]:
        rows = await self.fetch_all("SELECT DISTINCT specialization FROM lawyers WHERE is_active = 1")
        specs: set[str] = set()
        for row in rows:
            for specialization in str(row["specialization"]).split(","):
                clean = specialization.strip()
                if clean:
                    specs.add(clean)
        return sorted(specs)

    async def add_lawyer(self, lawyer_data: dict[str, Any]):
        contacts_json = json.dumps(lawyer_data.get("contacts", {}), ensure_ascii=False)
        return await self.execute(
            """
            INSERT INTO lawyers (
                user_id, full_name, specialization, city, experience_years,
                price_consultation, price_document, contacts, description,
                is_verified, is_active, telegram_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lawyer_data.get("user_id"),
                lawyer_data["full_name"],
                lawyer_data["specialization"],
                lawyer_data["city"],
                lawyer_data.get("experience_years", 0),
                lawyer_data["price_consultation"],
                lawyer_data.get("price_document"),
                contacts_json,
                lawyer_data.get("description"),
                1 if lawyer_data.get("is_verified") else 0,
                1 if lawyer_data.get("is_active", True) else 0,
                lawyer_data.get("telegram_id"),
            ),
        )

    async def search_lawyers(self, search_query: str):
        q = f"%{search_query}%"
        return await self.fetch_all(
            """
            SELECT * FROM lawyers
            WHERE (full_name LIKE ? OR specialization LIKE ? OR city LIKE ? OR description LIKE ?)
              AND is_active = 1
            ORDER BY rating DESC, review_count DESC
            LIMIT 15
            """,
            (q, q, q, q),
        )

    # ---------- Консультации ----------

    async def create_consultation(self, user_id: int, lawyer_id: int, question: str, contact_info: str, price: int):
        return await self.execute(
            """
            INSERT INTO consultations (user_id, lawyer_id, question, contact_info, price)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, lawyer_id, question, contact_info, price),
        )

    async def get_consultation(self, consultation_id: int):
        return await self.fetch_one(
            """
            SELECT c.*, l.full_name AS lawyer_name, u.full_name AS client_name
            FROM consultations c
            LEFT JOIN lawyers l ON c.lawyer_id = l.id
            LEFT JOIN users u ON c.user_id = u.user_id
            WHERE c.id = ?
            """,
            (consultation_id,),
        )

    async def get_user_consultations(self, user_id: int):
        return await self.fetch_all(
            """
            SELECT c.*, l.full_name AS lawyer_name
            FROM consultations c
            LEFT JOIN lawyers l ON c.lawyer_id = l.id
            WHERE c.user_id = ?
            ORDER BY c.created_at DESC
            LIMIT 10
            """,
            (user_id,),
        )

    async def update_consultation_status(self, consultation_id: int, status: str):
        return await self.execute(
            "UPDATE consultations SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, consultation_id),
        )

    async def add_lawyer_review(
        self,
        lawyer_id: int,
        user_id: int,
        rating: int,
        comment: Optional[str] = None,
        consultation_id: Optional[int] = None,
    ):
        await self.execute(
            """
            INSERT INTO lawyer_reviews (lawyer_id, user_id, consultation_id, rating, comment)
            VALUES (?, ?, ?, ?, ?)
            """,
            (lawyer_id, user_id, consultation_id, rating, comment),
        )
        await self.execute(
            """
            UPDATE lawyers
            SET rating = (SELECT COALESCE(AVG(rating), 0) FROM lawyer_reviews WHERE lawyer_id = ?),
                review_count = (SELECT COUNT(*) FROM lawyer_reviews WHERE lawyer_id = ?)
            WHERE id = ?
            """,
            (lawyer_id, lawyer_id, lawyer_id),
        )

    # ---------- Шаблоны ----------

    async def get_template(self, template_id: int):
        return await self.fetch_one("SELECT * FROM templates WHERE id = ?", (template_id,))

    async def get_user_templates(self, user_id: int, limit: int = 20):
        return await self.fetch_all(
            "SELECT * FROM templates WHERE user_id = ? AND is_default = 0 ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )

    async def get_default_templates(self):
        return await self.fetch_all("SELECT * FROM templates WHERE is_default = 1 ORDER BY name")

    async def get_available_templates(self, user_id: int):
        return await self.fetch_all(
            """
            SELECT * FROM templates
            WHERE is_default = 1 OR user_id = ?
            ORDER BY is_default DESC, name
            """,
            (user_id,),
        )

    async def search_templates(self, user_id: int, search_query: str):
        q = f"%{search_query}%"
        return await self.fetch_all(
            """
            SELECT * FROM templates
            WHERE (user_id = ? OR is_default = 1)
              AND (name LIKE ? OR template_type LIKE ? OR content LIKE ?)
            ORDER BY is_default DESC, created_at DESC
            LIMIT 20
            """,
            (user_id, q, q, q),
        )

    async def get_template_types(self):
        rows = await self.fetch_all(
            "SELECT DISTINCT template_type FROM templates WHERE template_type IS NOT NULL AND template_type != '' ORDER BY template_type"
        )
        return [row["template_type"] for row in rows]

    async def add_template(
        self,
        user_id: int,
        name: str,
        content: str,
        template_type: Optional[str] = None,
        is_default: bool = False,
    ):
        if is_default:
            await self.execute(
                "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
                (0, "system", "Системные шаблоны"),
            )
            user_id = 0

        return await self.execute(
            """
            INSERT INTO templates (user_id, name, content, template_type, is_default)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, name, content, template_type, 1 if is_default else 0),
        )

    async def create_default_templates(self) -> None:
        """Создать стандартные шаблоны при первом запуске."""
        from bot.utils.templates_data import DEFAULT_TEMPLATES

        await self.execute(
            "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
            (0, "system", "Системные шаблоны"),
        )

        for template in DEFAULT_TEMPLATES:
            existing = await self.fetch_one(
                "SELECT id FROM templates WHERE is_default = 1 AND name = ? LIMIT 1",
                (template["name"],),
            )
            if existing:
                continue
            await self.add_template(
                user_id=0,
                name=template["name"],
                content=template["content"],
                template_type=template.get("template_type"),
                is_default=True,
            )


# Глобальный экземпляр базы данных.
db = Database()
