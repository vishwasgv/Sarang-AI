from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import Chunk, Document
from app.services.embeddings.service import embed_texts


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    document_id: int
    document_name: str
    text: str
    page: int | None
    similarity: float  # cosine similarity (1 - cosine distance). Not a probability.


def retrieve(
    db: Session,
    query: str,
    top_k: int = 5,
    document_ids: list[int] | None = None,
    access_tags: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Cosine-similarity search over indexed chunks only."""
    qvec = embed_texts([query])[0]
    distance = Chunk.embedding.cosine_distance(qvec)
    stmt = (
        select(Chunk, Document.name, (1 - distance).label("sim"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.status == "indexed")
        .order_by(distance)
        .limit(top_k)
    )
    if document_ids:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))
    if access_tags:
        stmt = stmt.where(Document.access_tag.in_(access_tags))
    return [
        RetrievedChunk(c.id, c.document_id, name, c.content, c.page, float(sim))
        for c, name, sim in db.execute(stmt).all()
    ]
