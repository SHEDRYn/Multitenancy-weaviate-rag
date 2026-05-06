from app.processors.pdf_processor import PDFProcessor
from app.processors.docx_processor import DOCXProcessor
from app.processors.txt_processor import TXTProcessor

PROCESSORS = {
    mime: processor
    for processor in [PDFProcessor(), DOCXProcessor(), TXTProcessor()]
    for mime in processor.supported_mime_types
}


def get_processor(mime_type: str):
    """Возвращает подходящий процессор для MIME-типа файла."""
    return PROCESSORS.get(mime_type)
