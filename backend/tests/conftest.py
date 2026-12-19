import os
import pathlib

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

TEST_URL = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://sarang:sarang@localhost:5433/sarang_ai_test")
SAMPLES = pathlib.Path(__file__).resolve().parents[2] / "documents" / "sample"


@pytest.fixture(scope="session")
def pg_engine():
    from app.models.tables import Base

    engine = create_engine(TEST_URL)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    except Exception as exc:
        pytest.skip(f"Postgres with pgvector unavailable: {exc}")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture()
def pg(pg_engine):
    with Session(pg_engine) as session:
        yield session
        session.rollback()
        for table in ("request_events", "chunks", "documents", "sales", "purchases", "inventory", "products", "customers", "suppliers"):
            session.execute(text(f"DELETE FROM {table}"))
        session.commit()
