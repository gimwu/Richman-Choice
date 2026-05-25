# Backend Skeleton

FastAPI backend scaffold for `Richman's Choice`.

## Quick Start

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

## Structure

- `app/main.py`: FastAPI app entry
- `app/api`: routers (`health`, `assets`, `groups`, `compare`)
- `app/core`: settings and core helpers
- `app/db`: SQLAlchemy engine/session setup
- `app/models`: SQLAlchemy models
- `app/schemas`: Pydantic request/response models
- `app/services`: business logic layer
- `app/tasks`: scheduler bootstrap placeholder
