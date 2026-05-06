import pytest
from unittest.mock import patch

from app.processors.base import ParsedChunk


def test_chunk_parsed_pages_basic():
    """Chunker разбивает длинный текст на несколько чанков."""
    long_text = "Это тестовый абзац. " * 100
    pages = [ParsedChunk(text=long_text, page=1, source="test.txt")]

    with patch("app.core.config.settings") as mock_settings:
        mock_settings.CHUNK_SIZE = 100
        mock_settings.CHUNK_OVERLAP = 10
        from app.processors.chunker import chunk_parsed_pages
        chunks = chunk_parsed_pages(pages)

    assert len(chunks) > 1
    for i, chunk in enumerate(chunks):
        assert chunk["chunk_index"] == i
        assert chunk["page"] == 1
        assert chunk["source"] == "test.txt"
        assert len(chunk["text"]) > 0


def test_chunk_preserves_page_number():
    """Chunker сохраняет номер страницы из исходного ParsedChunk."""
    pages = [
        ParsedChunk(text="Первая страница текст.", page=1, source="doc.pdf"),
        ParsedChunk(text="Вторая страница текст.", page=2, source="doc.pdf"),
    ]
    from app.processors.chunker import chunk_parsed_pages
    chunks = chunk_parsed_pages(pages)

    page_numbers = {c["page"] for c in chunks}
    assert 1 in page_numbers
    assert 2 in page_numbers


def test_empty_pages_returns_empty():
    """Chunker возвращает пустой список для пустого ввода."""
    from app.processors.chunker import chunk_parsed_pages
    result = chunk_parsed_pages([])
    assert result == []
