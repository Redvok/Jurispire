"""
Генерация DOCX-документов на основе текста и шаблонов.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Any, Optional
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from config import BASE_DIR, DOCUMENTS_DIR, TEMP_DIR


_TRANSLIT_MAP = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "",
    "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _transliterate(value: str) -> str:
    """Транслитерировать кириллицу для безопасных имён файлов."""
    result: list[str] = []
    for char in value:
        lower = char.lower()
        replacement = _TRANSLIT_MAP.get(lower)
        if replacement is None:
            result.append(char)
        elif char.isupper():
            result.append(replacement.capitalize())
        else:
            result.append(replacement)
    return "".join(result)


def _safe_file_stem(value: str, fallback: str = "document") -> str:
    """Сформировать короткое переносимое имя файла без расширения."""
    value = _transliterate(value)
    safe = "".join(ch if ch.isalnum() else "_" for ch in value)
    safe = re.sub(r"_+", "_", safe).strip("_").lower()
    return safe[:55] or fallback


def _make_unique_path(file_path: Path) -> Path:
    """Вернуть свободный путь, если файл с таким именем уже существует."""
    if not file_path.exists():
        return file_path

    stem = file_path.stem
    suffix = file_path.suffix
    parent = file_path.parent
    counter = 2
    while True:
        candidate = parent / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def _add_text_to_doc(doc: Document, body: str) -> None:
    """Добавить основной текст в DOCX с базовой структурой."""
    for paragraph_text in body.split("\n"):
        stripped = paragraph_text.strip()
        if not stripped:
            doc.add_paragraph()
            continue

        is_heading = bool(re.match(r"^\d+(\.\d+)*\.\s+", stripped)) or stripped.endswith(":") or stripped.isupper()
        if is_heading and len(stripped) <= 120:
            paragraph = doc.add_paragraph()
            paragraph.style = "Heading 3"
            run = paragraph.add_run(stripped)
            run.bold = True
        else:
            paragraph = doc.add_paragraph()
            run = paragraph.add_run(paragraph_text)
            run.font.size = Pt(12)


def create_docx_from_text(
    title: str,
    body: str,
    file_name: Optional[str] = None,
    output_dir: Optional[Path] = None,
) -> Path:
    """
    Создать DOCX-файл из текста и вернуть путь к нему.
    """
    target_dir = output_dir or TEMP_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    if file_name is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"{_safe_file_stem(title)}_{timestamp}.docx"

    if not file_name.lower().endswith(".docx"):
        file_name += ".docx"

    file_path = _make_unique_path(target_dir / file_name)

    doc = Document()
    section = doc.sections[0]
    section.left_margin = Inches(1.25)
    section.right_margin = Inches(1.25)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)

    if title:
        heading = doc.add_heading(title, level=1)
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    date_paragraph = doc.add_paragraph()
    date_paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    date_run = date_paragraph.add_run(f"Создано: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    date_run.italic = True
    date_run.font.size = Pt(10)

    doc.add_paragraph()
    _add_text_to_doc(doc, body)
    doc.save(file_path)
    return file_path


def to_storage_path(file_path: str | Path) -> str:
    """
    Подготовить путь к файлу для хранения в БД.

    В БД сохраняется относительный путь от папки проекта, а не абсолютный
    Windows-путь. Так проект легче переносить на другой компьютер.
    """
    path = Path(file_path)
    try:
        return path.resolve().relative_to(BASE_DIR.resolve()).as_posix()
    except ValueError:
        return path.name


def resolve_stored_file_path(stored_path: str | Path | None) -> Optional[Path]:
    """
    Найти физический файл по пути из БД.

    Поддерживает новые относительные пути и старые абсолютные Windows-пути,
    которые могли остаться в базе после ранних версий проекта.
    """
    if not stored_path:
        return None

    raw = str(stored_path).strip()
    if not raw:
        return None

    direct_path = Path(raw)
    if direct_path.is_file():
        return direct_path

    normalized = raw.replace("\\", "/")
    relative_candidate = BASE_DIR / normalized
    if relative_candidate.is_file():
        return relative_candidate

    if normalized.startswith("bot/"):
        without_project_folder = BASE_DIR / normalized.removeprefix("bot/")
        if without_project_folder.is_file():
            return without_project_folder

    filename = Path(normalized).name or PureWindowsPath(raw).name
    if not filename:
        return None

    for base_dir in (DOCUMENTS_DIR, TEMP_DIR, BASE_DIR):
        candidate = base_dir / filename
        if candidate.is_file():
            return candidate

    return None


def create_standard_legal_template(template_code: str) -> tuple[str, str]:
    """
    Вернуть заготовленный текст типового юридического документа.
    """
    from bot.utils.templates_data import DEFAULT_TEMPLATES

    mapping = {
        "claim": "Исковое заявление",
        "contract": "Договор",
        "complaint": "Жалоба",
    }
    expected_type = mapping.get(template_code)
    if expected_type:
        for template in DEFAULT_TEMPLATES:
            if template.get("template_type") == expected_type:
                return template["name"], template["content"]

    return "Юридический документ", "Текст документа."


def create_template_docx(template_data: dict[str, Any], output_dir: Optional[Path] = None) -> Path:
    """
    Создать DOCX-файл из шаблона документа.
    """
    title = template_data.get("name") or "Шаблон документа"
    content = template_data.get("content") or ""
    template_type = template_data.get("template_type")

    info = ""
    if template_type:
        info += f"Тип документа: {template_type}\n"
    info += "\n"
    info += content

    file_path = create_docx_from_text(title=title, body=info, output_dir=output_dir)

    placeholders = sorted(set(re.findall(r"\{([^}]+)\}", content)))
    if not placeholders:
        return file_path

    # Перезаписываем файл с добавленной инструкцией по плейсхолдерам.
    doc = Document(file_path)
    doc.add_paragraph()
    doc.add_paragraph("=" * 60)
    heading = doc.add_heading("Инструкция по заполнению", level=2)
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph(
        "В документе используются поля в фигурных скобках. "
        "Замените их на соответствующие данные перед использованием документа."
    )
    for placeholder in placeholders:
        doc.add_paragraph(f"{{{placeholder}}} — _______________________________", style="List Bullet")
    doc.save(file_path)
    return file_path


def create_document_from_template(template_content: str, variables: Optional[dict[str, str]] = None) -> str:
    """Заменить плейсхолдеры в шаблоне на значения."""
    if not variables:
        return template_content

    result = template_content
    for key, value in variables.items():
        result = result.replace(f"{{{key}}}", value)
    return result


def create_preview_docx(title: str, content: str) -> Path:
    """Создать DOCX-файл предпросмотра."""
    return create_docx_from_text(
        title=f"ПРЕДПРОСМОТР: {title}",
        body="Это предварительный просмотр документа.\n\n" + content,
        output_dir=TEMP_DIR,
    )


def save_document_docx(title: str, body: str) -> Path:
    """Создать постоянный DOCX-файл в директории документов."""
    return create_docx_from_text(title=title, body=body, output_dir=DOCUMENTS_DIR)
