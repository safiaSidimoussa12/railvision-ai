# RailVision AI: Desktop Inspection App

Status: **Phase 2a**. AI layer, backend API, UI shell + New Inspection + Results pages (session-only, not persisted yet).

## Layout
- `app/ai/`: framework-independent AI layer (interfaces, mock, YOLO, pipeline, factory). No Qt imports.
- `backend/`: FastAPI + SQLAlchemy (PostgreSQL in prod, SQLite in tests), JWT auth, RBAC.
- `config/settings.py`: all config from environment variables (see `.env.example`).

## Key design decisions
- Mock services never produce masks or detections; results carry `model_available=False`.
- `RAIL_DETECTION_INPUT=original|masked`. `masked` zeroes pixels outside rails but keeps image size,
  so bbox coordinates always refer to the original image. If a mask is missing, the fallback is reported, not silent.
- YOLO services verify `model.task` (`segment` / `detect`) at load time; missing or wrong models raise
  `ModelUnavailableError`, and the factory falls back to the mock per stage and records a warning.
- `severity` is nullable and comes only from a configured class->severity map. Confidence is never used as severity.
- Detections (`defects`) and human work (`maintenance_records`) are separate tables.

## Database (PostgreSQL)
    psql -U postgres
    CREATE USER railvision WITH PASSWORD 'your-password';
    CREATE DATABASE railvision OWNER railvision;
Copy `.env.example` to `.env`, set `RAIL_DATABASE_URL` and `RAIL_JWT_SECRET`, then run `alembic upgrade head`.
The desktop app starts without a database (inspection works, nothing is saved).

## Run
    pip install -r requirements.txt
    pytest
    uvicorn --factory backend.main:create_app   # needs RAIL_DATABASE_URL, RAIL_JWT_SECRET

## Not done yet (old list, see chat)
Alembic migrations, first-admin bootstrap script, PySide6 UI (6 pages), QThread workers, history/report services,
maintenance and statistics endpoints, PDF/CSV export, Windows startup test.

