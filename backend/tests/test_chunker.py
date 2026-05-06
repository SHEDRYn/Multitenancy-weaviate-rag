"""
Unit-тесты чанкера документов (RecursiveCharacterTextSplitter, 512 токенов, overlap 50).
Запуск: pytest tests/test_chunker.py -v
"""
from app.processors.base import ParsedChunk
from app.processors.chunker import chunk_parsed_pages


def _make_pages(texts: list[str]) -> list[ParsedChunk]:
    return [ParsedChunk(text=t, page=i + 1, source="test.pdf") for i, t in enumerate(texts)]


def test_chunker_splits_long_text():
    """Длинный текст (>512 токенов) разбивается на несколько чанков."""
    long_text = "Retrieval-Augmented Generation (RAG) — это техника улучшения языковых моделей. " * 40
    pages = _make_pages([long_text])
    chunks = chunk_parsed_pages(pages)

    assert len(chunks) >= 2, f"Expected ≥2 chunks for long text, got {len(chunks)}"
    for c in chunks:
        assert len(c["text"]) > 0


def test_chunker_short_text_single_chunk():
    """Короткий текст (<512 токенов) остаётся одним чанком."""
    short_text = "Weaviate — векторная база данных с поддержкой multi-tenancy."
    pages = _make_pages([short_text])
    chunks = chunk_parsed_pages(pages)

    assert len(chunks) == 1
    assert short_text.strip() in chunks[0]["text"]


def test_chunker_preserves_content():
    """Ключевые слова исходного текста присутствуют в чанках."""
    text = "Dynamic Index автоматически переключается с Flat на HNSW при 10 000 объектов."
    chunks = chunk_parsed_pages(_make_pages([text]))
    combined = " ".join(c["text"] for c in chunks)

    for word in ["Dynamic", "Index", "Flat", "HNSW"]:
        assert word in combined, f"'{word}' not in chunks"


def test_chunker_empty_page():
    """Страница с пустым текстом не даёт чанков."""
    chunks = chunk_parsed_pages(_make_pages(["  "]))
    assert chunks == []


def test_chunker_multipage_chunk_index():
    """chunk_index монотонно возрастает по всем страницам."""
    texts = [
        "Страница 1 о Weaviate и RAG системах. " * 5,
        "Страница 2 о PostgreSQL и метаданных. " * 5,
    ]
    chunks = chunk_parsed_pages(_make_pages(texts))
    indices = [c["chunk_index"] for c in chunks]

    assert indices == list(range(len(chunks))), f"Non-monotonic chunk indices: {indices}"


def test_chunker_page_number_preserved():
    """Номер страницы из ParsedChunk сохраняется в чанке."""
    pages = [
        ParsedChunk(text="Текст первой страницы.", page=1, source="doc.pdf"),
        ParsedChunk(text="Текст второй страницы.", page=2, source="doc.pdf"),
    ]
    chunks = chunk_parsed_pages(pages)
    page_nums = {c["page"] for c in chunks}

    assert 1 in page_nums
    assert 2 in page_nums


def test_chunker_overlap():
    """Соседние чанки длинного текста имеют перекрытие."""
    sentences = [f"Предложение {i} о векторных базах данных и RAG." for i in range(80)]
    text = " ".join(sentences)
    chunks = chunk_parsed_pages(_make_pages([text]))

    if len(chunks) >= 2:
        end_words = set(chunks[0]["text"].split()[-10:])
        start_words = set(chunks[1]["text"].split()[:30])
        assert end_words & start_words, "No overlap between adjacent chunks"
