import hashlib
from io import BytesIO

from pypdf import PdfReader

ALLOWED_TYPES = {"pdf", "txt", "md"}


class IngestionError(Exception):
    pass


def file_type_of(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_TYPES:
        raise IngestionError(f"Unsupported file type '.{ext}'. Allowed: pdf, txt, md")
    return ext


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_pages(data: bytes, file_type: str) -> list[tuple[int | None, str]]:
    """Return (page_number, text). Page numbers exist only for PDFs."""
    if file_type == "pdf":
        try:
            reader = PdfReader(BytesIO(data))
            pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
        except Exception as exc:
            raise IngestionError(f"Could not read PDF: {exc}") from exc
    else:
        try:
            pages = [(None, data.decode("utf-8"))]
        except UnicodeDecodeError as exc:
            raise IngestionError("Text file is not valid UTF-8") from exc
    if not any(text.strip() for _, text in pages):
        raise IngestionError("No extractable text found (scanned PDFs need OCR, which is not supported)")
    return pages
