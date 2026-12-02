from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None, **kw):
    url = url or os.environ.get("RAIL_DATABASE_URL")
    if not url:
        raise RuntimeError("RAIL_DATABASE_URL is not set (e.g. postgresql+psycopg://user:pass@localhost/railway)")
    return create_engine(url, pool_pre_ping=True, **kw)


_SessionLocal: sessionmaker | None = None


def init_session_factory(engine) -> sessionmaker:
    global _SessionLocal
    _SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    return _SessionLocal


def get_db() -> Iterator[Session]:
    if _SessionLocal is None:
        raise RuntimeError("Session factory not initialised")
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
