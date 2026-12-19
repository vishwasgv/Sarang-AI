import logging
import secrets
import time
import uuid

from contextlib import contextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import SessionLocal, get_db
from app.models.tables import Chunk, Document, RequestEvent
from app.services.agents.agent import run_agent
from app.services.agents.multi import run_multi_agent
from app.services.agents.langchain_agent import run_langchain_agent
from app.services.ingestion.parsers import IngestionError
from app.services.ingestion.service import DuplicateDocument, delete_document, register_upload, run_indexing
from app.services.llm.adapter import get_llm

logging.basicConfig(level=logging.INFO, format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("sarang_ai")
settings = get_settings()
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(_: FastAPI):
    import asyncio
    from app.services.embeddings.service import embed_texts

    asyncio.get_running_loop().run_in_executor(None, embed_texts, ["warm-up"])  # load the model before the first user request
    yield


app = FastAPI(title="Sarang AI", version="0.1.0", lifespan=lifespan)
app.state.session_factory = SessionLocal
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_methods=["*"], allow_headers=["*"]
)


def require_key(x_api_key: str = Header(default="")):
    if not settings.api_key:  # fail closed: never run unauthenticated because of a missing setting
        raise HTTPException(503, "Server misconfigured: API_KEY is not set")
    if not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "Invalid or missing API key")


class Turn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=6)
    mode: str = Field(default="single", pattern="^(single|multi|langchain)$")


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
    counts = dict(db.execute(select(Chunk.document_id, func.count()).group_by(Chunk.document_id)).all())  # one query, not N+1
    return [
        {"id": d.id, "name": d.name, "status": d.status, "error": d.error, "chunks": counts.get(d.id, 0),
         "created_at": d.created_at.isoformat()}
        for d in db.scalars(select(Document).order_by(Document.id.desc()))
    ]


@app.exception_handler(OperationalError)
async def db_down(_: Request, exc: OperationalError):
    log.error("database unavailable: %s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.post("/documents", dependencies=[Depends(require_key)], status_code=202)
async def upload(request: Request, tasks: BackgroundTasks, file: UploadFile = File(...), db: Session = Depends(get_db)):
    data = await file.read(settings.max_upload_bytes + 1)
    try:
        doc = register_upload(db, file.filename or "upload", data)
        tasks.add_task(run_indexing, request.app.state.session_factory, doc.id)
        return _doc_out(db, doc)
    except DuplicateDocument as dup:
        raise HTTPException(409, f"Already uploaded as document {dup.document.id}")
    except IngestionError as exc:
        raise HTTPException(422, str(exc))


@app.post("/documents/{doc_id}/reindex", dependencies=[Depends(require_key)])
def reindex(doc_id: int, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    if doc.raw is None:
        raise HTTPException(409, "Original file not stored; delete and re-upload")
    doc.status, doc.error = "processing", None
    db.commit()
    tasks.add_task(run_indexing, request.app.state.session_factory, doc.id)
    return _doc_out(db, doc)


@app.delete("/documents/{doc_id}", dependencies=[Depends(require_key)])
def remove(doc_id: int, db: Session = Depends(get_db)):
    if not delete_document(db, doc_id):
        raise HTTPException(404, "Document not found")
    return {"deleted": doc_id}


@app.post("/ask", dependencies=[Depends(require_key)])
def ask(body: AskBody, db: Session = Depends(get_db), llm=Depends(get_llm)):
    request_id, start = str(uuid.uuid4()), time.perf_counter()
    runner = {"multi": run_multi_agent, "langchain": run_langchain_agent}.get(body.mode, run_agent)
    result = runner(db, llm, body.question, [(t.question, t.answer) for t in body.history])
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
        "plan": result.plan, "agents": result.agents, "mode": body.mode, "verification": result.verification,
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
    for kind in ("retrieval", "agent", "agent_multi", "agent_langchain"):  # newest report that contains each section
        for path in reversed(reports):
            data = json.loads(path.read_text(encoding="utf-8"))
            if kind in data:
                merged[kind] = data[kind]
                merged.setdefault("generated_at", {})[kind] = data["generated_at"]
                if "llm" in data and kind in ("agent", "agent_multi", "agent_langchain"):
                    merged["llm"] = data["llm"]
                break
    return merged
