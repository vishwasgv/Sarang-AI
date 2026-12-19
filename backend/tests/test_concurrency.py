"""Real threads with independent DB sessions against Postgres."""
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.seed import seed
from app.models.tables import Document
from app.services.ingestion.service import DuplicateDocument, register_upload
from app.services.tools import business as t


def test_simultaneous_identical_uploads_create_one_document(pg_engine, pg):
    data = b"# Same file\nuploaded by many users at once"

    def upload(_):
        with Session(pg_engine) as s:
            try:
                return "created", register_upload(s, "same.md", data).id
            except DuplicateDocument:
                return "duplicate", None

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(upload, range(8)))
    assert [r[0] for r in results].count("created") == 1
    assert pg.scalar(select(func.count()).select_from(Document)) == 1


def test_parallel_tool_reads_are_consistent(pg_engine, pg):
    seed(pg)

    def read(_):
        with Session(pg_engine) as s:
            return t.identify_inventory_discrepancy(s, t.SkuArgs(sku="PAD-400"))["quantity_discrepancy"]

    with ThreadPoolExecutor(16) as pool:
        assert set(pool.map(read, range(64))) == {-30}
