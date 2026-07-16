# Task Management API

A production-ready **Task Management REST API** built with **FastAPI**, following
**Clean Architecture** with a **Repository + Service Layer** and dependency
injection throughout.

## Tech Stack

| Concern            | Technology                                   |
|---------------------|-----------------------------------------------|
| Web framework       | FastAPI (async)                               |
| ORM                 | SQLAlchemy 2 (async, `Mapped`/`mapped_column`)|
| Database            | PostgreSQL (via `asyncpg`)                    |
| Migrations          | Alembic (async)                               |
| Validation          | Pydantic v2                                   |
| Auth                | JWT (access + refresh), bcrypt via `passlib`  |
| Caching             | Redis (async client)                          |
| Background jobs     | Celery (+ Redis broker/backend, Flower UI)    |
| Containerization    | Docker / docker-compose                       |
| Testing             | Pytest, httpx AsyncClient, aiosqlite          |
| Logging             | structlog (structured, JSON in production)    |

## Architecture

```
app/
├── api/                 # HTTP layer — routers, request/response wiring, DI
│   ├── deps.py          # get_db, get_current_user, RBAC dependencies
│   └── v1/endpoints/    # auth, users, categories, tasks, comments, health
├── core/                # Cross-cutting concerns
│   ├── config.py        # pydantic-settings configuration
│   ├── security.py      # JWT + bcrypt
│   ├── logging.py        # structlog setup
│   ├── exceptions.py     # exception hierarchy + global handlers
│   └── redis.py          # Redis client + CacheService
├── db/                  # SQLAlchemy engine, session, declarative base, GUID type
├── models/              # SQLAlchemy ORM models (User, Category, Task, Comment)
├── schemas/              # Pydantic v2 request/response models
├── repositories/          # Data-access layer — one class per entity, extends BaseRepository
├── services/              # Business logic layer — orchestrates repositories, enforces RBAC
├── workers/               # Celery app + background email tasks
└── utils/                 # Pagination helper, etc.
```

**Flow of a request:** `Router → Service → Repository → Database`. Routers
never touch the ORM directly; services never build SQL directly (that's the
repository's job); this keeps business rules, data access, and HTTP concerns
independently testable and swappable.

### Entities & relationships

- **User** — `admin` / `manager` / `user` roles (RBAC). Owns categories and
  tasks; can be assigned to tasks; authors comments.
- **Category** — belongs to a user (owner); groups tasks.
- **Task** — belongs to an owner, optionally assigned to another user,
  optionally in a category. Has status (`todo` → `in_progress` → `in_review`
  → `done` / `cancelled`) and priority (`low`/`medium`/`high`/`urgent`).
  Supports a single file attachment.
- **Comment** — belongs to a task and an author.

### RBAC rules

| Role      | Tasks visibility        | Modify others' tasks | Manage users |
|-----------|--------------------------|------------------------|--------------|
| `user`    | own (owner or assignee)  | no                     | no           |
| `manager` | all                      | yes                    | no           |
| `admin`   | all                      | yes                    | yes          |

## Features

- **Auth**: register, login (JWT access + refresh pair), refresh-token
  rotation endpoint, `/auth/me`.
- **RBAC**: role-based dependencies (`require_admin`, `require_manager_or_admin`)
  plus ownership checks inside services.
- **CRUD** for Users (admin), Categories, Tasks, Comments.
- **Search / filter / sort / pagination** on `GET /tasks`: `search`,
  `status`, `priority`, `category_id`, `assignee_id`, `due_before`,
  `due_after`, `sort_by` (`created_at`/`due_date`/`priority`/`title`),
  `order` (`asc`/`desc`), `page`, `size`.
- **File upload**: `POST /tasks/{id}/attachment` with extension + size
  validation.
- **Celery background jobs**: welcome email on registration, task-assignment
  notification email — both dispatched with a resilient fire-and-forget
  wrapper so a broker outage never fails the HTTP request.
- **Redis cache**: task list results are cached per user/filter combination
  and invalidated on any task write.
- **Structured logging**: every request gets an `X-Request-ID`, method,
  path, status, and latency logged via structlog.
- **Global error handling**: consistent `{ "error": { "code", "message" } }`
  envelope for app exceptions, HTTP exceptions, validation errors, and
  unhandled exceptions.
- **Swagger / ReDoc**: available at `/docs` and `/redoc`.
- **Health check**: `GET /api/v1/health` pings both the database and Redis.

## Getting started (Docker — recommended)

```bash
cp .env.example .env
# edit .env as needed (SECRET_KEY, SMTP credentials, etc.)

cd docker
docker compose up --build
```

This starts: `db` (Postgres), `redis`, `migrate` (runs Alembic once), `api`
(FastAPI on `:8000`), `celery_worker`, `celery_beat`, and `flower` (Celery
monitoring UI on `:5555`).

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health
- Flower: http://localhost:5555

## Getting started (local, without Docker)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# point DATABASE_URL / REDIS_URL at local services, e.g.:
# DATABASE_URL=postgresql+asyncpg://taskapi:taskapi_pass@localhost:5432/taskapi_db
# REDIS_URL=redis://localhost:6379/0

alembic upgrade head
uvicorn app.main:app --reload

# in separate terminals:
celery -A app.workers.celery_app.celery_app worker --loglevel=info
celery -A app.workers.celery_app.celery_app beat --loglevel=info
```

## Running tests

Tests run against an in-memory SQLite database (via `aiosqlite`) for speed
and isolation — no Postgres/Redis required locally. The same models work
against both thanks to a portable `GUID` column type (`app/db/types.py`)
that uses PostgreSQL's native `UUID` in production and a `CHAR(36)`
fallback under SQLite.

```bash
pytest -q
pytest --cov=app --cov-report=term-missing
```

## Example usage

```bash
# Register
curl -X POST localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"jane@example.com","full_name":"Jane Doe","password":"StrongPass123"}'

# Login
curl -X POST localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"jane@example.com","password":"StrongPass123"}'

# Create a task
curl -X POST localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Write proposal","priority":"high"}'

# Search/filter/sort/paginate
curl "localhost:8000/api/v1/tasks?search=proposal&priority=high&sort_by=due_date&order=asc&page=1&size=20" \
  -H "Authorization: Bearer <access_token>"

# Upload an attachment
curl -X POST localhost:8000/api/v1/tasks/<task_id>/attachment \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@./proposal.pdf"
```

## Database migrations

```bash
# generate a new migration after changing models
alembic revision --autogenerate -m "add due_date index"

# apply
alembic upgrade head

# rollback one step
alembic downgrade -1
```

## Notes on production hardening

- Set a strong, random `SECRET_KEY` and rotate it via a secrets manager.
- Put the API behind a reverse proxy (nginx/Traefik) terminating TLS.
- Point `UPLOAD_DIR` at persistent/object storage (e.g. mount an S3-backed
  volume or swap `FileService` for an S3 implementation) rather than local
  disk in multi-instance deployments.
- Restrict `BACKEND_CORS_ORIGINS` to known frontends.
- Run `celery_worker`/`celery_beat` as separate scaled deployments from the
  API in Kubernetes/ECS.
- Consider a real Postgres instance (e.g. via `testcontainers`) for CI if
  you want migration-level test coverage in addition to the SQLite unit
  tests included here.
