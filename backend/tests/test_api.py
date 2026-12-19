from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.api.main import app, settings
from app.database.seed import seed
from app.database.session import get_db
from app.services.llm.adapter import LLMReply, ToolCall, get_llm
from tests.conftest import SAMPLES
from tests.fakes import ScriptedLLM


@pytest.fixture()
def client(pg, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "k")
    app.dependency_overrides[get_db] = lambda: pg

    @contextmanager
    def same_session():
        yield pg

    app.state.session_factory = same_session
    yield TestClient(app, headers={"x-api-key": "k"})
    app.dependency_overrides.clear()


def _upload(client, name="inventory_policy.md"):
    return client.post("/documents", files={"file": (name, (SAMPLES / name).read_bytes())})


def test_auth_required(client):
    assert TestClient(app).get("/documents").status_code == 401


def test_upload_list_reindex_delete(client):
    r = _upload(client)
    assert r.status_code == 202 and r.json()["status"] == "processing"
    doc_id = r.json()["id"]
    listed = client.get("/documents").json()[0]
    assert listed["id"] == doc_id and listed["status"] == "indexed" and listed["chunks"] >= 1
    assert _upload(client).status_code == 409
    assert client.post(f"/documents/{doc_id}/reindex").json()["status"] == "processing"
    assert client.get("/documents").json()[0]["status"] == "indexed"
    assert client.delete(f"/documents/{doc_id}").status_code == 200
    assert client.get("/documents").json() == []


def test_bad_upload_rejected(client):
    assert client.post("/documents", files={"file": ("a.exe", b"x")}).status_code == 422


def test_ask_validation(client):
    assert client.post("/ask", json={"question": "x"}).status_code == 422


def test_ask_returns_evidence_and_logs_event(client, pg):
    seed(pg)
    llm = ScriptedLLM(LLMReply("", [ToolCall("1", "get_product_inventory", {"sku": "WID-100"})]), LLMReply("30 units in stock."))
    app.dependency_overrides[get_llm] = lambda: llm
    r = client.post("/ask", json={"question": "How many units of WID-100 are in stock?"})
    assert r.status_code == 200
    body = r.json()
    assert body["route"] == "data" and body["tool_runs"][0]["result"]["current_quantity"] == 30
    ev = client.get("/observability/events").json()[0]
    assert ev["request_id"] == body["request_id"] and ev["tools"] == "get_product_inventory" and ev["success"]


def test_llm_outage_is_reported_honestly(client, pg):
    from app.services.llm.adapter import LLMUnavailable

    class Down:
        def chat(self, *a, **k):
            raise LLMUnavailable("connection refused")

    app.dependency_overrides[get_llm] = lambda: Down()
    r = client.post("/ask", json={"question": "stock of WID-100?"})
    assert r.status_code == 502
    assert client.get("/observability/events").json()[0]["success"] is False


def test_latest_evaluation_reads_report(client):
    r = client.get("/evaluation/latest")
    assert r.status_code in (200, 404)
    if r.status_code == 200:
        assert "retrieval" in r.json() or "agent" in r.json()


def test_database_outage_returns_503(client):
    from sqlalchemy.exc import OperationalError

    def broken():
        raise OperationalError("select 1", {}, Exception("down"))

    app.dependency_overrides[get_db] = broken
    assert client.get("/documents").status_code == 503


def test_auth_fails_closed_when_key_not_configured(pg, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "")
    app.dependency_overrides[get_db] = lambda: pg
    try:
        r = TestClient(app).get("/documents")
        assert r.status_code == 503 and "API_KEY" in r.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_wrong_and_missing_keys_rejected(client):
    assert TestClient(app).get("/documents", headers={"x-api-key": "wrong"}).status_code == 401
    assert TestClient(app).get("/documents").status_code == 401
