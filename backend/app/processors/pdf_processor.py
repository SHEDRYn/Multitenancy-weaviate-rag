import fitz  # PyMuPDF

from app.processors.base import BaseDocumentProcessor, ParsedChunk


class PDFProcessor(BaseDocumentProcessor):
    """
    Обрабатывает PDF через PyMuPDF (fitz).
    Преимущества перед PyPDF2: поддержка таблиц, колонок, 5x быстрее,
    сохраняет структуру документа, встроенный OCR через Tesseract.
    """

    @property
    def supported_mime_types(self) -> list[str]:
        return ["application/pdf"]

    def parse(self, file_path: str, filename: str) -> list[ParsedChunk]:
        chunks = []
        doc = fitz.open(file_path)
        try:
            for page_num, page in enumerate(doc, start=1):
                text = page.get_text("text").strip()
                if text:
                    chunks.append(ParsedChunk(
                        text=text,
                        page=page_num,
                        source=filename,
                    ))
        finally:
            doc.close()
        return chunks
