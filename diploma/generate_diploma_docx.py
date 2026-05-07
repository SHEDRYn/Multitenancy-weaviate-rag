#!/usr/bin/env python3
"""
Генерация DOCX диплома из markdown-файлов папки diploma/.

Ограничения:
- Скрипт использует python-docx (docx).
- Отсутствующие screenshot_*.png автоматически заменяются текстовыми заглушками.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


@dataclass(frozen=True)
class GostConfig:
    page_width_cm: float = 21.0
    page_height_cm: float = 29.7
    margin_left_cm: float = 3.0
    margin_right_cm: float = 1.5
    margin_top_cm: float = 2.0
    margin_bottom_cm: float = 2.0
    font_name: str = "Times New Roman"
    font_size_pt: int = 14
    table_font_size_pt: int = 12
    line_spacing: float = 1.5
    first_line_indent_cm: float = 1.25
    table_cell_margin_cm: float = 0.15
    image_max_width_cm: float = 16.0


ROOT = Path(__file__).resolve().parent
OUTPUT_PATH = ROOT / "Диплом_сборка_ГОСТ.docx"
FILES_IN_ORDER = [
    "00а_перечень_сокращений.md",
    "00_введение.md",
    "01_глава1_теоретические_основы.md",
    "02_глава2_проектирование.md",
    "03_глава3_реализация.md",
    "04_глава4_тестирование.md",
    "05_глава5_экономика.md",
    "06_глава6_безопасность.md",
    "07_заключение.md",
    "08_список_литературы.md",
    "09а_приложение_а_openapi.md",
    "09б_приложение_б_er.md",
    "09в_приложение_в_скриншоты.md",
]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}
MAJOR_SECTIONS = ("ВВЕДЕНИЕ", "ГЛАВА", "ЗАКЛЮЧЕНИЕ", "СПИСОК ЛИТЕРАТУРЫ", "ПРИЛОЖЕНИЕ")

MISSING_SCREENSHOT_GUIDE = {
    "screenshot_register.png": (
        "Откройте страницу регистрации. Заполните форму тестовыми данными "
        "(название организации, email, пароль), но не публикуйте персональные данные. "
        "Сделайте полноэкранный снимок формы."
    ),
    "screenshot_dashboard.png": (
        "Авторизуйтесь и откройте главную страницу Dashboard. "
        "Убедитесь, что видны карточки ключевых метрик организации."
    ),
    "screenshot_collections.png": (
        "Перейдите в раздел баз знаний. На снимке должны быть видны карточки "
        "с названием, описанием и счётчиками документов."
    ),
    "screenshot_upload.png": (
        "Откройте страницу загрузки документов. Покажите drag&drop-зону и список "
        "документов со статусами обработки."
    ),
    "screenshot_chat.png": (
        "Откройте чат-интерфейс RAG. На снимке должен быть вопрос, потоковый ответ "
        "и блок источников."
    ),
    "screenshot_history.png": (
        "Откройте журнал запросов. На снимке должна быть таблица истории с вопросом, "
        "моделью и временем ответа."
    ),
}


class DiplomaBuilder:
    def __init__(self, root: Path, config: GostConfig) -> None:
        self.root = root
        self.config = config
        self.document = Document()
        self.figure_counter = 0
        self.table_counter = 0
        self.current_section_title = "Раздел"
        self._configure_document()

    def _configure_document(self) -> None:
        section = self.document.sections[0]
        section.page_width = Cm(self.config.page_width_cm)
        section.page_height = Cm(self.config.page_height_cm)
        section.left_margin = Cm(self.config.margin_left_cm)
        section.right_margin = Cm(self.config.margin_right_cm)
        section.top_margin = Cm(self.config.margin_top_cm)
        section.bottom_margin = Cm(self.config.margin_bottom_cm)
        section.different_first_page_header_footer = True
        self._configure_styles()
        self._configure_hyperlink_style()
        self._add_page_numbers()

    def _configure_styles(self) -> None:
        normal = self.document.styles["Normal"]
        normal.font.name = self.config.font_name
        normal._element.rPr.rFonts.set(qn("w:eastAsia"), self.config.font_name)
        normal.font.size = Pt(self.config.font_size_pt)

        pf = normal.paragraph_format
        pf.line_spacing = self.config.line_spacing
        pf.first_line_indent = Cm(self.config.first_line_indent_cm)
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        for style_name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 14)):
            style = self.document.styles[style_name]
            style.font.name = self.config.font_name
            style._element.rPr.rFonts.set(qn("w:eastAsia"), self.config.font_name)
            style.font.size = Pt(size)
            style.font.bold = True
            style.paragraph_format.first_line_indent = Cm(0)
            style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            style.paragraph_format.space_before = Pt(12)
            style.paragraph_format.space_after = Pt(6)

    def _configure_hyperlink_style(self) -> None:
        style_names = {style.name for style in self.document.styles}
        if "Hyperlink" in style_names:
            style = self.document.styles["Hyperlink"]
        else:
            style = self.document.styles.add_style("Hyperlink", WD_STYLE_TYPE.CHARACTER)
        style.font.name = self.config.font_name
        style._element.rPr.rFonts.set(qn("w:eastAsia"), self.config.font_name)
        style.font.size = Pt(self.config.font_size_pt)
        style.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        style.font.underline = False

        for toc_style_name in ("TOC 1", "TOC 2", "TOC 3"):
            if toc_style_name in style_names:
                toc_style = self.document.styles[toc_style_name]
            else:
                toc_style = self.document.styles.add_style(toc_style_name, WD_STYLE_TYPE.PARAGRAPH)
            toc_style.font.name = self.config.font_name
            toc_style._element.rPr.rFonts.set(qn("w:eastAsia"), self.config.font_name)
            toc_style.font.size = Pt(self.config.font_size_pt)
            toc_style.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
            toc_style.paragraph_format.first_line_indent = Cm(0)

    def _add_page_numbers(self) -> None:
        footer = self.document.sections[0].footer
        paragraph = footer.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._append_field(paragraph, "PAGE")

    @staticmethod
    def _append_field(paragraph, field_code: str) -> None:
        run = paragraph.add_run()
        fld_char_begin = OxmlElement("w:fldChar")
        fld_char_begin.set(qn("w:fldCharType"), "begin")

        instr_text = OxmlElement("w:instrText")
        instr_text.set(qn("xml:space"), "preserve")
        instr_text.text = f" {field_code} "

        fld_char_separate = OxmlElement("w:fldChar")
        fld_char_separate.set(qn("w:fldCharType"), "separate")

        fld_char_end = OxmlElement("w:fldChar")
        fld_char_end.set(qn("w:fldCharType"), "end")

        run._r.append(fld_char_begin)
        run._r.append(instr_text)
        run._r.append(fld_char_separate)
        run._r.append(fld_char_end)

    def build(self, markdown_files: Iterable[Path], output_path: Path) -> None:
        self._add_title_placeholder()
        self._add_toc()
        for md_file in markdown_files:
            self._render_markdown(md_file)
        self.document.save(output_path)

    def _add_title_placeholder(self) -> None:
        p = self.document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.5
        p.add_run("ТИТУЛЬНЫЙ ЛИСТ (ЗАГЛУШКА)\n").bold = True
        p.add_run("Замените эту страницу титульным листом вашего университета.\n")
        p.add_run("Структура, шрифты и поля основной части уже подготовлены автоматически.")

        self.document.add_page_break()

    def _add_toc(self) -> None:
        h = self.document.add_heading("ОГЛАВЛЕНИЕ", level=1)
        h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p = self.document.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        self._append_field(p, r'TOC \o "1-3" \h \z \u')
        note = self.document.add_paragraph(
            "Примечание: для обновления оглавления в Word нажмите правой кнопкой на оглавление -> "
            "'Обновить поле' -> 'Обновить целиком'."
        )
        note.paragraph_format.first_line_indent = Cm(0)
        self.document.add_page_break()

    def _render_markdown(self, md_path: Path) -> None:
        lines = md_path.read_text(encoding="utf-8").splitlines()
        i = 0
        paragraph_buffer: list[str] = []

        while i < len(lines):
            line = lines[i].rstrip()

            if not line.strip():
                self._flush_paragraph(paragraph_buffer)
                i += 1
                continue

            if line.startswith("```"):
                self._flush_paragraph(paragraph_buffer)
                i = self._add_code_block(lines, i)
                continue

            if self._is_markdown_image(line):
                self._flush_paragraph(paragraph_buffer)
                self._add_image_or_placeholder(line, md_path.parent)
                i += 1
                continue

            if line.startswith("|"):
                self._flush_paragraph(paragraph_buffer)
                i = self._add_table(lines, i)
                continue

            heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading_match:
                self._flush_paragraph(paragraph_buffer)
                self._add_heading(heading_match.group(2).strip(), len(heading_match.group(1)))
                i += 1
                continue

            if re.match(r"^(-|\*)\s+.+", line):
                self._flush_paragraph(paragraph_buffer)
                self._add_list_item(line)
                i += 1
                continue

            if re.match(r"^\d+\.\s+.+", line):
                self._flush_paragraph(paragraph_buffer)
                self._add_numbered_item(line)
                i += 1
                continue

            if re.match(r"^---+$", line):
                self._flush_paragraph(paragraph_buffer)
                i += 1
                continue

            paragraph_buffer.append(line)
            i += 1

        self._flush_paragraph(paragraph_buffer)

    def _add_heading(self, text: str, level: int) -> None:
        normalized_level = min(level, 3)
        if normalized_level == 1:
            if any(text.upper().startswith(marker) for marker in MAJOR_SECTIONS):
                self.document.add_page_break()
            self.current_section_title = text
        paragraph = self.document.add_heading(text, level=normalized_level)
        if normalized_level == 1:
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def _flush_paragraph(self, paragraph_buffer: list[str]) -> None:
        if not paragraph_buffer:
            return
        text = " ".join(chunk.strip() for chunk in paragraph_buffer if chunk.strip())
        paragraph_buffer.clear()
        if not text:
            return
        paragraph = self.document.add_paragraph()
        self._append_inline_markdown(paragraph, text)

    def _append_inline_markdown(self, paragraph, text: str) -> None:
        pattern = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
        pos = 0
        for match in pattern.finditer(text):
            if match.start() > pos:
                paragraph.add_run(text[pos : match.start()])
            token = match.group(0)
            if token.startswith("**") and token.endswith("**"):
                run = paragraph.add_run(token[2:-2])
                run.bold = True
            elif token.startswith("*") and token.endswith("*"):
                run = paragraph.add_run(token[1:-1])
                run.italic = True
            elif token.startswith("`") and token.endswith("`"):
                paragraph.add_run(token[1:-1])
            pos = match.end()
        if pos < len(text):
            paragraph.add_run(text[pos:])

    def _add_list_item(self, line: str) -> None:
        text = re.sub(r"^(-|\*)\s+", "", line).strip()
        paragraph = self.document.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(0)
        paragraph.paragraph_format.first_line_indent = Cm(self.config.first_line_indent_cm)
        paragraph.add_run("• ")
        self._append_inline_markdown(paragraph, text)

    def _add_numbered_item(self, line: str) -> None:
        marker_match = re.match(r"^(\d+)\.\s+(.+)$", line)
        if marker_match:
            marker = marker_match.group(1) + ". "
            text = marker_match.group(2).strip()
        else:
            marker = ""
            text = line.strip()
        paragraph = self.document.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(0)
        paragraph.paragraph_format.first_line_indent = Cm(self.config.first_line_indent_cm)
        if marker:
            paragraph.add_run(marker)
        self._append_inline_markdown(paragraph, text)

    def _add_code_block(self, lines: list[str], start: int) -> int:
        i = start + 1
        code_lines: list[str] = []
        while i < len(lines) and not lines[i].startswith("```"):
            code_lines.append(lines[i])
            i += 1

        paragraph = self.document.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.left_indent = Cm(1.0)
        paragraph.paragraph_format.right_indent = Cm(0.5)
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.space_after = Pt(6)
        run = paragraph.add_run("\n".join(code_lines))
        run.font.name = "Courier New"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New")
        run.font.size = Pt(10)
        return i + 1

    @staticmethod
    def _is_markdown_image(line: str) -> bool:
        return bool(re.match(r"^!\[[^\]]*\]\([^)]+\)$", line.strip()))

    def _add_image_or_placeholder(self, line: str, base_dir: Path) -> None:
        match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line.strip())
        if not match:
            return
        alt_text = match.group(1).strip()
        image_rel = match.group(2).strip()
        image_path = (base_dir / image_rel).resolve()

        if image_path.suffix.lower() == ".puml":
            return

        if image_path.exists() and image_path.suffix.lower() in IMAGE_EXTENSIONS:
            p = self.document.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.add_run().add_picture(str(image_path), width=Cm(self.config.image_max_width_cm))
            caption = self._resolve_figure_caption(alt_text)
            cp = self.document.add_paragraph(caption)
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.first_line_indent = Cm(0)
            return

        filename = image_path.name
        if filename in MISSING_SCREENSHOT_GUIDE:
            title = self._resolve_figure_caption(alt_text or f"Скриншот {filename}")
            warn = self.document.add_paragraph(
                f"{title}\n[ЗАГЛУШКА: файл `{filename}` отсутствует]\n"
                f"Что нужно сделать: {MISSING_SCREENSHOT_GUIDE[filename]}\n"
                "Куда сохранить: diploma/figures/" + filename
            )
            warn.paragraph_format.first_line_indent = Cm(0)
            warn.alignment = WD_ALIGN_PARAGRAPH.LEFT
            return

        warn = self.document.add_paragraph(
            f"[ПРЕДУПРЕЖДЕНИЕ: не найден файл изображения `{image_rel}`]"
        )
        warn.paragraph_format.first_line_indent = Cm(0)

    def _resolve_figure_caption(self, alt_text: str) -> str:
        if alt_text.lower().startswith("рисунок"):
            return alt_text
        self.figure_counter += 1
        caption_tail = alt_text if alt_text else f"Иллюстрация к разделу {self.current_section_title}"
        return f"Рисунок {self.figure_counter} — {caption_tail}"

    def _add_table(self, lines: list[str], start: int) -> int:
        block: list[str] = []
        i = start
        while i < len(lines) and lines[i].startswith("|"):
            block.append(lines[i])
            i += 1
        if len(block) < 2:
            return i

        rows = [self._split_table_row(row) for row in block]
        if not rows:
            return i

        header = rows[0]
        body = [row for idx, row in enumerate(rows[1:], start=1) if not self._is_separator_row(row) or idx > 1]
        if rows[1:] and self._is_separator_row(rows[1]):
            body = [row for row in rows[2:] if row]

        self.table_counter += 1
        caption = self.document.add_paragraph(
            f"Таблица {self.table_counter} — Показатели раздела «{self.current_section_title}»"
        )
        caption.paragraph_format.first_line_indent = Cm(0)
        caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

        table = self.document.add_table(rows=1, cols=len(header))
        table.style = "Table Grid"
        for col_idx, text in enumerate(header):
            self._set_cell_text(table.cell(0, col_idx), text, make_bold=True)

        for row in body:
            if len(row) != len(header):
                continue
            cells = table.add_row().cells
            for col_idx, text in enumerate(row):
                self._set_cell_text(cells[col_idx], text, make_bold=False)
        return i

    def _set_cell_text(self, cell, text: str, make_bold: bool) -> None:
        parsed = self._parse_inline_markdown(text)
        paragraph = cell.paragraphs[0]
        paragraph.clear()
        paragraph.paragraph_format.left_indent = Cm(0)
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)

        for chunk_text, is_bold, is_italic in parsed:
            run = paragraph.add_run(chunk_text)
            run.bold = make_bold or is_bold
            run.italic = is_italic
            run.font.name = self.config.font_name
            run._element.rPr.rFonts.set(qn("w:eastAsia"), self.config.font_name)
            run.font.size = Pt(self.config.table_font_size_pt)
            run.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        self._set_table_cell_margins(cell)

    def _set_table_cell_margins(self, cell) -> None:
        tc = cell._tc
        tc_pr = tc.get_or_add_tcPr()
        tc_mar = tc_pr.find(qn("w:tcMar"))
        if tc_mar is None:
            tc_mar = OxmlElement("w:tcMar")
            tc_pr.append(tc_mar)

        margin_twips = str(int(self.config.table_cell_margin_cm * 567))
        for side in ("top", "left", "bottom", "right"):
            node = tc_mar.find(qn(f"w:{side}"))
            if node is None:
                node = OxmlElement(f"w:{side}")
                tc_mar.append(node)
            node.set(qn("w:w"), margin_twips)
            node.set(qn("w:type"), "dxa")

    @staticmethod
    def _parse_inline_markdown(text: str) -> list[tuple[str, bool, bool]]:
        pattern = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
        parts: list[tuple[str, bool, bool]] = []
        pos = 0
        for match in pattern.finditer(text):
            if match.start() > pos:
                parts.append((text[pos : match.start()], False, False))
            token = match.group(0)
            if token.startswith("**") and token.endswith("**"):
                parts.append((token[2:-2], True, False))
            elif token.startswith("*") and token.endswith("*"):
                parts.append((token[1:-1], False, True))
            elif token.startswith("`") and token.endswith("`"):
                parts.append((token[1:-1], False, False))
            pos = match.end()
        if pos < len(text):
            parts.append((text[pos:], False, False))
        return [part for part in parts if part[0]]

    @staticmethod
    def _split_table_row(row: str) -> list[str]:
        parts = [part.strip() for part in row.strip().strip("|").split("|")]
        return [part for part in parts]

    @staticmethod
    def _is_separator_row(cells: list[str]) -> bool:
        if not cells:
            return False
        return all(re.fullmatch(r":?-{2,}:?", cell or "") for cell in cells)


def main() -> None:
    config = GostConfig()
    builder = DiplomaBuilder(ROOT, config)
    markdown_files = [ROOT / name for name in FILES_IN_ORDER]
    missing = [str(path) for path in markdown_files if not path.exists()]
    if missing:
        raise FileNotFoundError("Не найдены markdown-файлы:\n" + "\n".join(missing))

    try:
        builder.build(markdown_files, OUTPUT_PATH)
        print(f"Готово: {OUTPUT_PATH}")
    except PermissionError:
        fallback_path = ROOT / "Диплом_сборка_ГОСТ_новый.docx"
        builder = DiplomaBuilder(ROOT, config)
        builder.build(markdown_files, fallback_path)
        print(
            "Основной файл занят другим приложением. "
            f"Документ сохранён в: {fallback_path}"
        )


if __name__ == "__main__":
    main()
