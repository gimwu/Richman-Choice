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

## Docker

```bash
cd backend
docker build -t richman-choice-backend .
docker run -d --name richman-choice-api -p 8000:8000 --env-file .env richman-choice-backend
```

Then open:

- `http://localhost:8000/api/v1/health`
- `http://localhost:8000/api/v1/docs`

## Test GCP PostgreSQL Connection

```bash
cd backend
cp .env.gcp-db.example .env.gcp-db
# Fill .env.gcp-db with your real instance values

python scripts/test_postgres_connection.py --env-file .env.gcp-db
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
