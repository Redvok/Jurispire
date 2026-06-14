"""
Клиент для работы с ИИ-сервисом OpenAI/OpenRouter.

Модуль отказоустойчивый: если API-ключ не задан или сервис недоступен,
бот возвращает понятное сообщение и продолжает работать.
"""
from __future__ import annotations

from typing import Optional

from openai import AsyncOpenAI

try:
    from config import AI_API_KEY, AI_BASE_URL, AI_MODEL, AI_PROVIDER
except ImportError:
    from config import AI_API_KEY, AI_MODEL, AI_PROVIDER
    AI_BASE_URL = ""


DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def _normalize_model_name(provider: str, model: str) -> str:
    """Подготовить имя модели под выбранного провайдера."""
    if provider == "openai" and model.startswith("openai/"):
        return model.split("/", 1)[1]
    return model


def _get_base_url() -> str | None:
    """Определить base_url для выбранного ИИ-провайдера."""
    if AI_BASE_URL:
        return AI_BASE_URL
    if AI_PROVIDER == "openrouter" or AI_API_KEY.startswith("sk-or-v1"):
        return DEFAULT_OPENROUTER_BASE_URL
    return None


def _get_client() -> Optional[AsyncOpenAI]:
    """Вернуть клиента OpenAI/OpenRouter или None, если ключ не задан."""
    if not AI_API_KEY:
        return None

    base_url = _get_base_url()
    if base_url:
        return AsyncOpenAI(
            api_key=AI_API_KEY,
            base_url=base_url,
            default_headers={
                "HTTP-Referer": "https://jurispire.local",
                "X-Title": "Jurispire",
            },
        )

    return AsyncOpenAI(api_key=AI_API_KEY)


async def generate_legal_document_text(prompt: str) -> str:
    """
    Сгенерировать текст юридического документа по описанию пользователя.
    """
    client = _get_client()
    if client is None:
        return (
            "⚠️ ИИ-генерация документов не настроена: не указан OPENAI_API_KEY или AI_API_KEY.\n\n"
            "Ниже приведён базовый шаблон для ручной доработки:\n\n"
            f"Документ по описанию: {prompt}\n\n"
            "1. Шапка документа: орган, стороны, реквизиты.\n"
            "2. Описательная часть: фактические обстоятельства.\n"
            "3. Правовое обоснование: нормы права.\n"
            "4. Просительная или заключительная часть.\n"
            "5. Перечень приложений."
        )

    try:
        completion = await client.chat.completions.create(
            model=_normalize_model_name(AI_PROVIDER, AI_MODEL),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты юридический ассистент по российскому праву. "
                        "Генерируй аккуратные юридические документы на русском языке. "
                        "Пиши чистый текст документа без пояснений от себя, без Markdown-таблиц и без лишних комментариев. "
                        "Структурируй документ по разделам и абзацам."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Сгенерируй текст юридического документа по описанию:\n{prompt}",
                },
            ],
            temperature=0.3,
            max_tokens=1600,
        )
        return completion.choices[0].message.content or ""
    except Exception as exc:
        return f"⚠️ Ошибка при генерации документа: {exc}"


async def explain_law_article(query: str) -> str:
    """
    Объяснить статью, норму или федеральный закон по запросу пользователя.
    """
    client = _get_client()
    if client is None:
        return (
            "⚠️ ИИ-объяснение правовых норм не настроено: не указан OPENAI_API_KEY или AI_API_KEY.\n\n"
            f"Ваш запрос зафиксирован: «{query}». "
            "После настройки API-ключа бот сможет подробно пояснять статьи, федеральные законы и другие правовые нормы."
        )

    try:
        completion = await client.chat.completions.create(
            model=_normalize_model_name(AI_PROVIDER, AI_MODEL),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты юридический ассистент по российскому праву. Пользователь может прислать запрос "
                        "в свободной форме: статью кодекса, номер федерального закона, дату принятия закона, "
                        "формат вроде 'статья от 27.07.2006 98 ФЗ', '98-ФЗ', 'ст. 159 УК РФ'. "
                        "Если запрос неоднозначный, сначала аккуратно укажи, какую норму или закон ты распознал, "
                        "и предупреди, что для точного ответа нужны полное название закона или номер статьи. "
                        "Далее: 1) назови норму или закон, если он известен; "
                        "2) кратко объясни содержание; "
                        "3) укажи практический смысл; "
                        "4) не представляй ответ как индивидуальную юридическую консультацию."
                    ),
                },
                {"role": "user", "content": f"Объясни правовую норму или федеральный закон по запросу: {query}"},
            ],
            temperature=0.2,
            max_tokens=800,
        )
        return completion.choices[0].message.content or ""
    except Exception as exc:
        return f"⚠️ Ошибка при объяснении статьи: {exc}"
