import chardet

from app.processors.base import BaseDocumentProcessor, ParsedChunk


class TXTProcessor(BaseDocumentProcessor):
    """
    Обрабатывает TXT с автоопределением кодировки через chardet.
    Критично для русских файлов в CP1251 (Windows кодировка).
    """

    @property
    def supported_mime_types(self) -> list[str]:
        return ["text/plain"]

    def parse(self, file_path: str, filename: str) -> list[ParsedChunk]:
        # Определяем кодировку перед чтением
        with open(file_path, "rb") as f:
            raw = f.read()

        detected = chardet.detect(raw)
        encoding = detected.get("encoding") or "utf-8"

        text = raw.decode(encoding, errors="replace").strip()
        if not text:
            return []

        return [ParsedChunk(text=text, page=1, source=filename)]
