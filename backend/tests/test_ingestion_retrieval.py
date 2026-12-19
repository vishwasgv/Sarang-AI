import pytest
from sqlalchemy import func, select

from app.models.tables import Chunk, Document
from app.services.ingestion.parsers import IngestionError
from app.services.ingestion.service import DuplicateDocument, delete_document, ingest_bytes
from app.services.retrieval.service import retrieve
from tests.conftest import SAMPLES


def _load(pg, name):
    return ingest_bytes(pg, name, (SAMPLES / name).read_bytes())


def test_ingest_stores_384_dim_vectors(pg):
    doc = _load(pg, "inventory_policy.md")
    assert doc.status == "indexed"
    chunk = pg.scalars(select(Chunk).where(Chunk.document_id == doc.id)).first()
    assert len(chunk.embedding) == 384


def test_duplicate_upload_rejected(pg):
    _load(pg, "inventory_policy.md")
    with pytest.raises(DuplicateDocument):
        _load(pg, "inventory_policy.md")


def test_known_query_retrieves_expected_chunk(pg):
    policy = _load(pg, "inventory_policy.md")
    _load(pg, "supplier_terms.md")
    hits = retrieve(pg, "What is the minimum stock level?", top_k=3)
    assert hits[0].document_id == policy.id
    assert "40 units" in hits[0].text
    assert 0 < hits[0].similarity <= 1
    assert hits[0].page is None


def test_document_filter(pg):
    _load(pg, "inventory_policy.md")
    terms = _load(pg, "supplier_terms.md")
    hits = retrieve(pg, "minimum stock", top_k=5, document_ids=[terms.id])
    assert {h.document_id for h in hits} == {terms.id}


def test_delete_removes_chunks(pg):
    doc = _load(pg, "supplier_terms.md")
    assert delete_document(pg, doc.id)
    assert pg.scalar(select(func.count()).select_from(Chunk)) == 0


def test_bad_extension_rejected(pg):
    with pytest.raises(IngestionError):
        ingest_bytes(pg, "x.exe", b"abc")


def test_empty_pdf_marks_failed(pg):
    doc = ingest_bytes(pg, "broken.pdf", b"not a pdf")
    assert doc.status == "failed" and doc.error
    assert pg.get(Document, doc.id).status == "failed"
