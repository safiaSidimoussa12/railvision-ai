from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import inspect, text
from sqlalchemy.orm import sessionmaker

from backend.database.session import init_session_factory, make_engine

log = logging.getLogger(__name__)


@dataclass
class DatabaseHandle:
    session_factory: sessionmaker | None = None
    error: str | None = None


def connect_database(url: str) -> DatabaseHandle:
    """Never raises: the app must still start (inspection works) when the database is down."""
    if not url:
        return DatabaseHandle(error="RAIL_DATABASE_URL is not set.")
    try:
        engine = make_engine(url)
        with engine.connect() as c:
            c.execute(text("select 1"))
        if not inspect(engine).has_table("inspections"):
            return DatabaseHandle(error="Database tables are missing. Run: alembic upgrade head")
        return DatabaseHandle(init_session_factory(engine))
    except Exception as exc:
        log.warning("Database unavailable: %s", exc)
        return DatabaseHandle(error=f"Cannot connect to the database: {exc.__class__.__name__}")
