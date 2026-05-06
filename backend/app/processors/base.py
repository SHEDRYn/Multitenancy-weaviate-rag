from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ParsedChunk:
    text: str
    page: int
    source: str


class BaseDocumentProcessor(ABC):
    """Абстрактный процессор документа → список текстовых чанков с метаданными."""

    @abstractmethod
    def parse(self, file_path: str, filename: str) -> list[ParsedChunk]:
        """Возвращает список чанков с указанием страниц."""
        ...

    @property
    @abstractmethod
    def supported_mime_types(self) -> list[str]:
        ...
