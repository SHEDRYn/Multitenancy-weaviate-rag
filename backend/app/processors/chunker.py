import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.processors.base import ParsedChunk

_tokenizer = tiktoken.get_encoding("cl100k_base")


def _token_length(text: str) -> int:
    return len(_tokenizer.encode(text))


def _build_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        length_function=_token_length,
        # Порядок разделителей: абзац → строка → предложение → пробел
        # Сохраняем семантические границы текста
        separators=["\n\n", "\n", ".", "!", "?", " ", ""],
    )


def chunk_parsed_pages(pages: list[ParsedChunk]) -> list[dict]:
    """
    Разбивает страницы документа на чанки фиксированного размера.
    Возвращает список dict с полями: text, page, source, chunk_index.
    """
    splitter = _build_splitter()
    result = []
    global_idx = 0

    for page in pages:
        sub_chunks = splitter.split_text(page.text)
        for sub in sub_chunks:
            if sub.strip():
                result.append({
                    "text": sub.strip(),
                    "page": page.page,
                    "source": page.source,
                    "chunk_index": global_idx,
                })
                global_idx += 1

    return result
