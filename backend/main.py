from __future__ import annotations

from fastapi import FastAPI

from backend.api.routes import router
from backend.database.models import Base  # noqa: F401  (registers tables)
from backend.database.session import init_session_factory, make_engine


def create_app(engine=None) -> FastAPI:
    engine = engine or make_engine()
    init_session_factory(engine)
    app = FastAPI(title="Railway Inspection API", version="0.1.0")
    app.include_router(router, prefix="/api/v1")
    return app
