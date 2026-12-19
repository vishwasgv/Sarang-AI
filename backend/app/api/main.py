import logging
import time
import uuid

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.tables import Chunk, Document, RequestEvent
from app.services.agents.agent import run_agent
from app.services.ingestion.parsers import IngestionError
from app.services.ingestion.service import DuplicateDocument, delete_document, ingest_bytes, reindex_document
from app.services.llm.adapter import get_llm

log = logging.getLogger("sarang_ai")
settings = get_settings()
app = FastAPI(title="Sarang AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_methods=["*"], allow_headers=["*"]
)


def require_key(x_api_key: str = Header(default="")):
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid or missing API key")


class Turn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=6)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok"}


def _doc_out(db: Session, d: Document) -> dict:
    count = db.scalar(select(func.count()).select_from(Chunk).where(Chunk.document_id == d.id))
    return {"id": d.id, "name": d.name, "status": d.status, "error": d.error, "chunks": count,
            "created_at": d.created_at.isoformat()}


@app.get("/documents", dependencies=[Depends(require_key)])
def list_documents(db: Session = Depends(get_db)):
    return [_doc_out(db, d) for d in db.scalars(select(Document).order_by(Document.id.desc()))]


@app.post("/documents", dependencies=[Depends(require_key)], status_code=201)
async def upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    data = await file.read(settings.max_upload_bytes + 1)
    try:
        return _doc_out(db, ingest_bytes(db, file.filename or "upload", data))
    except DuplicateDocument as dup:
        raise HTTPException(409, f"Already uploaded as document {dup.document.id}")
    except IngestionError as exc:
        raise HTTPException(422, str(exc))


@app.post("/documents/{doc_id}/reindex", dependencies=[Depends(require_key)])
def reindex(doc_id: int, db: Session = Depends(get_db)):
    doc = reindex_document(db, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    return _doc_out(db, doc)


@app.delete("/documents/{doc_id}", dependencies=[Depends(require_key)])
def remove(doc_id: int, db: Session = Depends(get_db)):
    if not delete_document(db, doc_id):
        raise HTTPException(404, "Document not found")
    return {"deleted": doc_id}


@app.post("/ask", dependencies=[Depends(require_key)])
def ask(body: AskBody, db: Session = Depends(get_db), llm=Depends(get_llm)):
    request_id, start = str(uuid.uuid4()), time.perf_counter()
    result = run_agent(db, llm, body.question, [(t.question, t.answer) for t in body.history])
    total = (time.perf_counter() - start) * 1000
    tool_ms = sum(t.duration_ms for t in result.tool_runs)
    db.add(RequestEvent(
        request_id=request_id, route=result.route, retrieved_chunks=len(result.retrieved),
        tools=",".join(t.name for t in result.tool_runs), tool_ms=tool_ms, llm_ms=max(total - tool_ms, 0),
        total_ms=total, success=result.error is None, error=result.error,
    ))
    db.commit()
    log.info("request_id=%s route=%s tools=%s total_ms=%.0f ok=%s", request_id, result.route,
             [t.name for t in result.tool_runs], total, result.error is None)
    if result.error:
        raise HTTPException(502, {"request_id": request_id, "error": result.error})
    return {
        "request_id": request_id, "route": result.route, "answer": result.answer,
        "citations": [c.__dict__ for c in result.citations], "invalid_citation_labels": result.invalid_labels,
        "retrieved_sources": [{"chunk_id": c.chunk_id, "document_name": c.document_name, "page": c.page, "excerpt": c.text, "similarity": c.similarity} for c in result.retrieved],
        "tool_runs": [t.__dict__ for t in result.tool_runs], "total_ms": round(total),
    }


@app.get("/observability/events", dependencies=[Depends(require_key)])
def events(limit: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(RequestEvent).order_by(RequestEvent.id.desc()).limit(min(limit, 200))).all()
    return [{"request_id": r.request_id, "created_at": r.created_at.isoformat(), "route": r.route,
             "retrieved_chunks": r.retrieved_chunks, "tools": r.tools, "tool_ms": float(r.tool_ms),
             "llm_ms": float(r.llm_ms), "total_ms": float(r.total_ms), "success": r.success, "error": r.error}
            for r in rows]


@app.get("/evaluation/latest", dependencies=[Depends(require_key)])
def latest_evaluation():
    import json
    from pathlib import Path

    reports = sorted((Path(__file__).resolve().parents[3] / "evaluation" / "reports").glob("report_*.json"))
    if not reports:
        raise HTTPException(404, "No evaluation report yet. Run: python -m app.services.evaluation.runner")
    merged: dict = {}
    for kind in ("retrieval", "agent"):  # newest report that contains each section
        for path in reversed(reports):
            data = json.loads(path.read_text(encoding="utf-8"))
            if kind in data:
                merged[kind] = data[kind]
                merged.setdefault("generated_at", {})[kind] = data["generated_at"]
                if "llm" in data and kind == "agent":
                    merged["llm"] = data["llm"]
                break
    return merged
