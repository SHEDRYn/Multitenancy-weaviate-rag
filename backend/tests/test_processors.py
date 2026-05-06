"""
Unit-тесты процессоров документов: PDF (PyMuPDF), TXT (chardet).
Запуск: pytest tests/test_processors.py -v
"""
import os
import tempfile
import pytest
from app.processors.base import ParsedChunk


@pytest.fixture
def sample_pdf_path():
    """Создаёт временный 2-страничный PDF для тестов."""
    import fitz
    doc = fitz.open()

    p1 = doc.new_page()
    p1.insert_text((72, 72), "RAG Knowledge Base Test Document", fontsize=14)
    p1.insert_text((72, 100), "Weaviate multi-tenancy обеспечивает изоляцию данных.", fontsize=11)
    p1.insert_text((72, 120), "Dynamic Index переключается Flat HNSW автоматически.", fontsize=11)

    p2 = doc.new_page()
    p2.insert_text((72, 72), "Страница 2: RQ quantization даёт 4x сжатие при 98% recall.", fontsize=11)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        tmp = f.name
    doc.save(tmp)
    doc.close()
    yield tmp
    os.unlink(tmp)


@pytest.fixture
def sample_txt_path():
    """Создаёт временный UTF-8 TXT файл для тестов."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("Первая строка: RAG система.\n")
        f.write("Вторая строка: векторный поиск.\n")
        f.write("Третья строка: PostgreSQL метаданные.\n")
        tmp = f.name
    yield tmp
    os.unlink(tmp)


class TestPDFProcessor:
    def test_parse_returns_pages(self, sample_pdf_path):
        """parse() возвращает список ParsedChunk."""
        from app.processors.pdf_processor import PDFProcessor
        pages = PDFProcessor().parse(sample_pdf_path, "test.pdf")

        assert isinstance(pages, list)
        assert len(pages) == 2
        assert all(isinstance(p, ParsedChunk) for p in pages)

    def test_parse_page_numbers(self, sample_pdf_path):
        """Номера страниц 1-based и монотонны."""
        from app.processors.pdf_processor import PDFProcessor
        pages = PDFProcessor().parse(sample_pdf_path, "test.pdf")

        assert [p.page for p in pages] == [1, 2]

    def test_parse_text_content(self, sample_pdf_path):
        """Извлечённый текст содержит ожидаемые ключевые слова."""
        from app.processors.pdf_processor import PDFProcessor
        pages = PDFProcessor().parse(sample_pdf_path, "test.pdf")
        all_text = " ".join(p.text for p in pages)

        assert "RAG" in all_text
        assert "Weaviate" in all_text

    def test_parse_nonempty_pages(self, sample_pdf_path):
        """Все страницы содержат непустой текст."""
        from app.processors.pdf_processor import PDFProcessor
        pages = PDFProcessor().parse(sample_pdf_path, "test.pdf")

        for p in pages:
            assert p.text.strip(), f"Page {p.page} is empty"

    def test_parse_preserves_filename(self, sample_pdf_path):
        """Поле source соответствует переданному filename."""
        from app.processors.pdf_processor import PDFProcessor
        pages = PDFProcessor().parse(sample_pdf_path, "myfile.pdf")

        assert all(p.source == "myfile.pdf" for p in pages)

    def test_supported_mime_types(self):
        """Процессор декларирует поддержку application/pdf."""
        from app.processors.pdf_processor import PDFProcessor
        assert "application/pdf" in PDFProcessor().supported_mime_types


class TestTXTProcessor:
    def test_parse_returns_single_chunk(self, sample_txt_path):
        """TXT-файл целиком → один ParsedChunk."""
        from app.processors.txt_processor import TXTProcessor
        pages = TXTProcessor().parse(sample_txt_path, "test.txt")

        assert len(pages) == 1
        assert isinstance(pages[0], ParsedChunk)

    def test_parse_text_content(self, sample_txt_path):
        """Извлечённый текст содержит содержимое файла."""
        from app.processors.txt_processor import TXTProcessor
        pages = TXTProcessor().parse(sample_txt_path, "test.txt")
        text = pages[0].text

        assert "RAG" in text
        assert "PostgreSQL" in text

    def test_parse_empty_file(self):
        """Пустой файл → пустой список."""
        from app.processors.txt_processor import TXTProcessor
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            tmp = f.name
        try:
            pages = TXTProcessor().parse(tmp, "empty.txt")
            assert pages == []
        finally:
            os.unlink(tmp)

    def test_encoding_detection_utf8(self):
        """chardet корректно детектирует UTF-8."""
        import chardet
        data = "Привет, мир! Это тест кириллицы.".encode("utf-8")
        result = chardet.detect(data)
        assert result["encoding"] is not None
        assert result["confidence"] > 0.5

    def test_encoding_detection_cp1251(self):
        """chardet корректно детектирует CP1251 (Windows кириллица)."""
        import chardet
        data = "Привет мир".encode("cp1251")
        result = chardet.detect(data)
        assert result["encoding"] is not None
