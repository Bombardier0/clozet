from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


def init_db() -> None:
    from . import models  # noqa: F401  (register tables)

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    _add_missing_columns(engine)


# Columns added after a table was first created: table -> {column: DDL}.
_ADDED_COLUMNS = {
    "garment": {
        "category": "VARCHAR NOT NULL DEFAULT 'top'",
        "owner_id": "VARCHAR",
        "tags": "JSON",
    },
    "outfit": {"owner_id": "VARCHAR"},
}


def _add_missing_columns(engine: Engine) -> None:
    """Tiny migration so databases from earlier versions keep working."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if not insp.has_table(table):
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
