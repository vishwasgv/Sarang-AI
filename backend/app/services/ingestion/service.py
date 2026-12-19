from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.tables import Chunk, Document
from app.services.embeddings.service import EmbeddingError, embed_texts
from app.services.ingestion.chunking import chunk_pages
from app.services.ingestion.parsers import IngestionError, content_hash, extract_pages, file_type_of


class DuplicateDocument(Exception):
    def __init__(self, document: Document):
        super().__init__(f"Document already ingested as id {document.id}")
        self.document = document


def register_upload(db: Session, filename: str, data: bytes, access_tag: str = "general") -> Document:
    """Validate, dedupe and create the document row (status 'processing'). Indexing happens separately."""
    settings = get_settings()
    if len(data) > settings.max_upload_bytes:
        raise IngestionError(f"File exceeds {settings.max_upload_bytes} bytes")
    ftype = file_type_of(filename)
    digest = content_hash(data)
    existing = db.scalar(select(Document).where(Document.content_hash == digest))
    if existing:
        raise DuplicateDocument(existing)
    doc = Document(name=filename, content_hash=digest, file_type=ftype, status="processing", access_tag=access_tag, raw=data)
    db.add(doc)
    try:
        db.commit()
    except IntegrityError:  # another request inserted the same hash between our check and commit
        db.rollback()
        raise DuplicateDocument(db.scalar(select(Document).where(Document.content_hash == digest)))
    return doc


def ingest_bytes(db: Session, filename: str, data: bytes, access_tag: str = "general") -> Document:
    doc = register_upload(db, filename, data, access_tag)
    _index(db, doc, data)
    return doc


def run_indexing(session_factory, document_id: int) -> None:
    """Background job: index a registered document using its own session."""
    with session_factory() as db:
        doc = db.get(Document, document_id)
        if doc is not None and doc.raw is not None:
            _index(db, doc, bytes(doc.raw))


def _index(db: Session, doc: Document, data: bytes) -> None:
    settings = get_settings()
    try:
        pages = extract_pages(data, doc.file_type)
        drafts = chunk_pages(pages, settings.chunk_max_tokens, settings.chunk_overlap_tokens)
        vectors = embed_texts([d.text for d in drafts])
        db.query(Chunk).where(Chunk.document_id == doc.id).delete()
        db.add_all(
            Chunk(document_id=doc.id, position=d.position, page=d.page, content=d.text, embedding=v)
            for d, v in zip(drafts, vectors)
        )
        doc.status, doc.error = "indexed", None
    except (IngestionError, EmbeddingError) as exc:
        db.rollback()
        doc = db.get(Document, doc.id)
        doc.status, doc.error = "failed", str(exc)
    db.commit()


def delete_document(db: Session, document_id: int) -> bool:
    doc = db.get(Document, document_id)
    if doc is None:
        return False
    db.delete(doc)
    db.commit()
    return True


def reindex_document(db: Session, document_id: int) -> Document | None:
    doc = db.get(Document, document_id)
    if doc is None:
        return None
    if doc.raw is None:
        doc.status, doc.error = "failed", "Original file not stored; delete and re-upload"
        db.commit()
        return doc
    doc.status = "processing"
    db.commit()
    _index(db, doc, bytes(doc.raw))
    return db.get(Document, document_id)
