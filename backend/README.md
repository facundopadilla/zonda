# Zonda backend

FastAPI + SQLAlchemy + SQLite backend for the Zonda citizen emergency-reporting app.

## Setup

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp env.example.txt .env   # then edit values (rename target is ".env"; some tooling
                           # blocks creating dotfiles directly, hence the .txt source)
```

## Run (dev)

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health check: `curl http://127.0.0.1:8000/api/health`

## Run (prod, single VPS)

Use gunicorn-less uvicorn directly under systemd (see `deploy/`):

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2
```

## Generate VAPID keys (web push)

```bash
python scripts/gen_vapid.py
```

Copy the printed `ZONDA_VAPID_PUBLIC_KEY` / `ZONDA_VAPID_PRIVATE_KEY` lines into `.env`.
If left unset, push notifications are silently disabled.

## Tests

```bash
pytest
```

Tests use isolated tmp-path SQLite databases and upload dirs (see `tests/conftest.py`)
and generous rate limits by default so functional tests aren't flaky; specific tests
override rate-limit settings to exercise 429 behavior.
