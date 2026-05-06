from docx import Document

from app.processors.base import BaseDocumentProcessor, ParsedChunk


class DOCXProcessor(BaseDocumentProcessor):
    """
    Обрабатывает DOCX через python-docx.
    Поддерживает таблицы, стили, вложенные структуры.
    DOCX не имеет физических страниц — нумеруем параграфы логически.
    """

    @property
    def supported_mime_types(self) -> list[str]:
        return [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ]

    def parse(self, file_path: str, filename: str) -> list[ParsedChunk]:
        doc = Document(file_path)
        chunks = []
        texts: list[str] = []

        # Параграфы
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                texts.append(text)

        # Таблицы
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    texts.append(row_text)

        # DOCX не имеет страниц → весь документ как страница 1
        full_text = "\n\n".join(texts)
        if full_text:
            chunks.append(ParsedChunk(text=full_text, page=1, source=filename))

        return chunks
