"""Builds a real two-page PDF by hand so page numbers can be verified without extra dependencies."""
from sqlalchemy import select

from app.models.tables import Chunk
from app.services.ingestion.service import ingest_bytes


def make_pdf(pages: list[str]) -> bytes:
    objs, kids = [], []
    for i, text in enumerate(pages):
        content = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode()
        base = 4 + i * 2
        objs.append((base, f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {base + 1} 0 R /Resources << /Font << /F1 3 0 R >> >> >>".encode()))
        objs.append((base + 1, b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"))
        kids.append(f"{base} 0 R")
    head = [(1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode()),
            (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")]
    out, offsets = b"%PDF-1.4\n", {}
    for num, body in head + objs:
        offsets[num] = len(out)
        out += f"{num} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(offsets) + 1}\n0000000000 65535 f \n".encode()
    for n in sorted(offsets):
        out += f"{offsets[n]:010d} 00000 n \n".encode()
    return out + f"trailer\n<< /Size {len(offsets) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()


def test_pdf_page_numbers_are_real(pg):
    doc = ingest_bytes(pg, "two_pages.pdf", make_pdf(["Alpha refund rule fourteen days", "Beta supplier payment thirty days"]))
    assert doc.status == "indexed", doc.error
    chunks = pg.scalars(select(Chunk).where(Chunk.document_id == doc.id).order_by(Chunk.position)).all()
    assert [c.page for c in chunks] == [1, 2]
    assert "Alpha" in chunks[0].content and "Beta" in chunks[1].content
