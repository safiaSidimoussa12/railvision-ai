# RailVision AI

Desktop application for AI-assisted railway track defect detection (Master's final-year project).
PySide6 desktop UI, YOLO (Ultralytics) detection running locally, PostgreSQL storage, FastAPI backend prepared for a future web app.

## Current status

| Done | Not done yet |
|---|---|
| New Inspection page (single/batch images, background processing, cancel) | Dashboard |
| Inspection Results viewer (zoom/pan, boxes, filters, linked selection) | Defect Management (maintenance statuses) |
| Detection History (search, filters, sort, pagination, open, delete, CSV export) | Reports (PDF/CSV) |
| PostgreSQL persistence + Alembic migration | Login / roles in the desktop app |
| FastAPI backend skeleton (auth, users, inspections, RBAC) | Segmentation (code exists in `app/ai/`, disabled in the app) |

Only the **detection** model is used. Without a trained model the app runs in mock mode and produces **no predictions**.

## Requirements

- Windows 10/11, Python 3.10 to 3.12
- PostgreSQL (tested setup: local server on port 5432)
- A trained YOLO **detection** model (`best.pt`)

## First-time setup

Run all commands in PowerShell from the project root.

### 1. Virtual environment and dependencies
```powershell
python -m venv .venvrail
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.venvrail\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
The prompt must start with `(.venvrail)`. Always use `python -m pip`, not bare `pip`.

### 2. Create the database
Open psql (`psql -U postgres`, or "SQL Shell (psql)" from the Start menu) and run:
```sql
CREATE USER railvision WITH PASSWORD 'choose-a-password';
CREATE DATABASE railvision OWNER railvision;
\q
```
Run these in the psql shell, not in PowerShell.

### 3. Create the `.env` file
```powershell
Copy-Item .env.example .env
notepad .env
```
Set at least:
```
RAIL_DATABASE_URL=postgresql+psycopg://railvision:YOUR_PASSWORD@localhost:5432/railvision
RAIL_JWT_SECRET=a-long-random-string
```
- Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- Special characters in the password must be URL-encoded (`@` becomes `%40`, `/` becomes `%2F`).
- `.env` is ignored by Git. Never commit it.

### 4. Create the database tables
```powershell
alembic upgrade head
```
Expected last line: `Running upgrade  -> 0001, initial schema`.
Run it again after pulling code that adds new migrations.

### 5. Add the detection model
Place your weights at:
```
Models\rails_defect_yolov11\weights\best.pt
```
(or set `RAIL_DET_MODEL_PATH` in `.env`). Weights are ignored by Git.

## Run the application

Every time you open a new terminal:
```powershell
cd C:\Users\dev\Desktop\railway_inspection
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.venvrail\Scripts\Activate.ps1
python main.py
```

What you should see: the top bar shows `Detection model ✓`. If it shows `✗`, hover over it or read `storage\logs\app.log`.
If the database is not reachable, the app still starts, inspection works, but results are **not saved** and the History page explains why.

## Using the app

1. **New Inspection**: add one or more images (JPG, JPEG, PNG, BMP, TIFF), click **Start inspection**. Cancel takes effect between images.
2. **Inspection Results** opens automatically: zoom with the mouse wheel, pan by dragging, toggle Original/Processed and detections, filter by class and confidence. Selecting a row highlights its box and the other way round.
3. **Detection History**: find, open, delete (with confirmation) or export past inspections to CSV.

Each saved inspection stores the original image, a processed image with boxes, and its defects in PostgreSQL. Files live in `storage/` (paths are stored relative to it).

## Configuration (`.env` or environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `RAIL_DATABASE_URL` | none | PostgreSQL connection URL |
| `RAIL_JWT_SECRET` | none | Secret for the API tokens (16+ chars) |
| `RAIL_DET_MODEL_PATH` | `Models/rails_defect_yolov11/weights/best.pt` | Detection weights |
| `RAIL_CONFIDENCE` | `0.25` | Detection confidence threshold |
| `RAIL_IMAGE_SIZE` | `640` | Inference image size (use the size you trained with) |
| `RAIL_DEVICE` | `auto` | `auto`, `cpu` or `cuda:0` |
| `RAIL_STORAGE_DIR` | `storage` | Where images and logs are stored |
| `RAIL_SEVERITY_MAP` | empty | Path to a JSON file such as `{"crack": "high"}` |

Severity is stored only when a class appears in the severity map. It is never derived from model confidence.

## Tests
```powershell
python -m pytest -q
```
Expected: `25 passed`. Tests use SQLite and mock models, so they need no PostgreSQL and no weights.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No 'script_location' key found` | Run `alembic` from the project root, where `alembic.ini` is |
| `password authentication failed` | The password in `RAIL_DATABASE_URL` does not match the `railvision` user |
| `connection refused` | The PostgreSQL service is not running |
| `Database tables are missing` (banner) | Run `alembic upgrade head` |
| `Detection model ✗` | Check the weights path, that `ultralytics` is installed, and that the model task is `detect` |
| No boxes appear | Lower `RAIL_CONFIDENCE`, set `RAIL_IMAGE_SIZE` to the training size, and evaluate the model with `yolo detect val` |
| `.ps1 cannot be loaded` | Run the `Set-ExecutionPolicy` line above |

## Project structure
```
main.py                    desktop entry point
config/                    settings (.env loader), logging
app/ai/                    AI layer: interfaces, mock, YOLO, pipeline (no Qt)
app/services/              storage, inspection saving, history queries
app/ui/                    PySide6 main window, pages, theme
app/workers/               QThread worker (inference + saving)
backend/                   FastAPI app, SQLAlchemy models, security
migrations/                Alembic migrations
Models/                    model weights (not in Git)
storage/                   original/processed images, logs (not in Git)
tests/                     pytest suite
```

## Design notes
- Detection and maintenance are separate tables: a detection is an AI observation, a maintenance record is a human intervention.
- The AI pipeline is independent of Qt, and services use interfaces so models can be swapped.
- The desktop app reads and writes the database through its service layer. The FastAPI backend uses the same tables, so a future web app can reuse them.

## Git
```powershell
git add .
git status        # check: no .env, no .pt files, no storage images
git commit -m "describe the change"
git push
```

