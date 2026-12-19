import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from app.api.main import app, settings
from app.core.config import get_settings
from app.database.seed import seed
from app.database.session import get_db
from app.services.ingestion.service import ingest_bytes
from app.services.tools import business as t
from contextlib import contextmanager


@pytest.fixture()
def client(pg, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "k")
    app.dependency_overrides[get_db] = lambda: pg

    @contextmanager
    def same():
        yield pg

    app.state.session_factory = same
    yield TestClient(app, headers={"x-api-key": "k"})
    app.dependency_overrides.clear()


@pytest.mark.parametrize("sku", ["' OR '1'='1", "WID-100'; DROP TABLE products;--", "WID-100\x00", "%", "A" * 30, "WID-100 OR 1=1", "../etc"])
def test_sql_injection_strings_are_inert(pg, sku):
    seed(pg)
    with pytest.raises((t.ToolError, ValidationError)):
        t.get_product_inventory(pg, t.SkuArgs(sku=sku))
    assert t.get_product_inventory(pg, t.SkuArgs(sku="WID-100"))["current_quantity"] == 30  # tables intact


def test_sku_too_long_rejected():
    with pytest.raises(Exception):
        t.SkuArgs(sku="A" * 31)


def test_oversized_upload_rejected(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 100)
    r = client.post("/documents", files={"file": ("big.md", b"x" * 500)})
    assert r.status_code == 422


def test_empty_and_binary_text_files(client, pg):
    assert client.post("/documents", files={"file": ("empty.md", b"")}).status_code == 202
    assert client.post("/documents", files={"file": ("bin.txt", b"\xff\xfe\x00bad")}).status_code == 202
    statuses = {d["name"]: d for d in client.get("/documents").json()}
    assert statuses["empty.md"]["status"] == "failed" and statuses["empty.md"]["error"]
    assert statuses["bin.txt"]["status"] == "failed" and "UTF-8" in statuses["bin.txt"]["error"]


def test_hostile_filename_is_stored_as_plain_text(client):
    name = "<script>alert(1)</script>.md"
    r = client.post("/documents", files={"file": (name, b"# hello world content here")})
    assert r.status_code == 202 and r.json()["name"] == name  # returned as JSON data; React escapes it on render


def test_question_and_history_limits(client):
    assert client.post("/ask", json={"question": "x" * 2001}).status_code == 422
    turn = {"question": "q", "answer": "a"}
    assert client.post("/ask", json={"question": "hello there", "history": [turn] * 7}).status_code == 422


def test_unknown_document_ids(client):
    assert client.delete("/documents/999999").status_code == 404
    assert client.post("/documents/999999/reindex").status_code == 404


def test_unicode_document_roundtrip(client, pg):
    ingest_bytes(pg, "unicode.md", "# नीति\nन्यूनतम स्टॉक 40 इकाइयाँ हैं। 🙂 ünïcödé".encode("utf-8"))
    from app.services.retrieval.service import retrieve

    assert retrieve(pg, "न्यूनतम स्टॉक", top_k=1)


def test_invalid_date_range_returns_empty_not_crash(pg):
    from datetime import date

    seed(pg)
    r = t.get_sales_history(pg, t.RangeArgs(sku="WID-100", start=date(2030, 1, 1), end=date(2020, 1, 1)))
    assert r["total_quantity"] == 0 and r["records"] == []
