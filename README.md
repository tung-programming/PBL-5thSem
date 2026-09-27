# Software Dependency Archaeology

An academic project for tracking project dependencies and, in later phases, analyzing software supply-chain risk. The current implementation contains the PostgreSQL/MongoDB foundation and a modular FastAPI backend. It does not yet ingest GitHub repositories or external vulnerability intelligence and does not include an application frontend.

## Architecture

```text
Future frontend
      ↓
FastAPI API (backend/app)
      ↓
Services and data access
      ↓
PostgreSQL (relational records) + MongoDB (raw documents)
```

PostgreSQL schema and MongoDB collection setup are described in [docs/database/README.md](docs/database/README.md). The FastAPI backend exposes the existing records and does not generate vulnerability matches, alerts, ML predictions, or recommendations.

## Backend Setup

### Prerequisites

- Python 3.11 or newer
- Docker Desktop / Docker Engine with Compose

### Environment

Copy `.env.example` to `.env` if one does not already exist. If `.env` already contains the database setup, merge in the FastAPI variables from `.env.example` rather than replacing existing credentials. The backend constructs connection URLs from the `POSTGRES_*` and `MONGODB_*` variables and URL-escapes credentials, so punctuation in local passwords is handled correctly. Set strong local database passwords and a private JWT secret (at least 32 characters). Do not commit `.env`.

### Install and start databases

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
docker compose up -d postgres mongodb
docker compose ps
```

On first startup with empty volumes, Compose applies the versioned PostgreSQL migration and development seed, then creates the MongoDB collections and indexes. The images run their initialization scripts only for an empty data volume.

To reapply the tracked PostgreSQL migration or seed against the running default local container:

```powershell
Get-Content database/migrations/001_initial_schema.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
Get-Content database/seed/001_development_seed.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

Change the `psql` user/database arguments if your `.env` uses different values. No Alembic environment exists yet; the database foundation uses numbered SQL migrations tracked in `schema_migrations`.

### Run FastAPI

From the repository root:

```powershell
$env:APP_ENV = "development"
$env:DEBUG = "false"
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

The backend reads `.env` from the repository root. Swagger UI is at [http://localhost:8000/docs](http://localhost:8000/docs) in development. Health checks are `GET /health` and `GET /health/db`.

### Run tests

Tests use a fresh in-memory SQLite database per test and do not connect to or drop the developer PostgreSQL database. From the repository root in PowerShell:

```powershell
$env:APP_ENV = "test"
$env:DEBUG = "false"
$env:JWT_SECRET_KEY = "test-only-secret-0123456789-abcdefghijklmnopqrstuvwxyz"
$env:DATABASE_URL = "sqlite:///./unused-test-setting.db"
$env:MONGODB_URI = "mongodb://localhost:27017/archaeology_raw"
python -m pytest backend/tests -q
```

The API tests replace the database session and mock database health checks. They validate backend behavior in isolation; they do not prove connectivity to the live PostgreSQL and MongoDB Compose services.

## API overview

All application endpoints are under `/api/v1`. Protected endpoints require a bearer token; registration and login are public. `GET /health` and `GET /health/db` are public too.

| Area | Endpoints |
|---|---|
| Authentication | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Projects | `POST /projects`, `GET /projects`, `GET /projects/{project_id}`, `PATCH /projects/{project_id}`, `DELETE /projects/{project_id}` |
| Repositories | `POST /projects/{project_id}/repositories`, `GET /projects/{project_id}/repositories`, `GET /repositories/{repository_id}` |
| Packages | `GET /packages`, `GET /packages/{package_id}`, `GET /packages/{package_id}/versions` |
| Dependencies | `GET /projects/{project_id}/dependencies`, `GET /projects/{project_id}/dependency-graph` |
| Scans | `POST /projects/{project_id}/scans`, `GET /projects/{project_id}/scans`, `GET /projects/{project_id}/scans/{scan_id}` |
| Vulnerabilities | `GET /vulnerabilities`, `GET /vulnerabilities/{vulnerability_id}`, `GET /projects/{project_id}/vulnerabilities` |
| Alerts | `GET /projects/{project_id}/alerts`, `GET /alerts/{alert_id}`, `PATCH /alerts/{alert_id}` |
| Recommendations | `GET /projects/{project_id}/recommendations`, `GET /recommendations/{recommendation_id}`, `PATCH /recommendations/{recommendation_id}` |
| Incidents | `POST /projects/{project_id}/incidents`, `GET /projects/{project_id}/incidents`, `GET /incidents/{incident_id}`, `PATCH /incidents/{incident_id}`, `POST/GET /incidents/{incident_id}/evidence` |
| Admin | `GET /admin/users`, `/admin/projects`, `/admin/vulnerabilities`, `/admin/sync-jobs`, `/admin/incidents` |

List endpoints use `page` and `page_size` (maximum 100). Supported filters are explicitly documented in Swagger. Project access is owner-scoped for users and platform-wide for admins.

## Project Progress

| Phase | Component | Status |
|---|---|---|
| Phase 0 | Requirements & Architecture | COMPLETED |
| Phase 1 | Database Foundation | COMPLETED |
| Phase 2 | Backend Foundation | COMPLETED |
| Phase 3 | GitHub Integration | NOT STARTED |
| Phase 4 | Manual NLP | NOT STARTED |
| Phase 5 | Vulnerability Intelligence | NOT STARTED |
| Phase 6 | Dependency Impact Analysis | PARTIAL |
| Phase 7 | Security Alerts | PARTIAL |
| Phase 8 | Recommendation Engine | PARTIAL |
| Phase 9 | Risk ML | NOT STARTED |
| Phase 10 | Vulnerability NLP Classification | NOT STARTED |
| Phase 11 | Incident System | PARTIAL |
| Phase 12 | User Dashboard | NOT STARTED |
| Phase 13 | Admin Dashboard | PARTIAL |
| Phase 14 | Optional RAG | NOT STARTED |
| Phase 15 | Testing & Security | PARTIAL |
| Phase 16 | Performance Evaluation | NOT STARTED |
| Phase 17 | Final Integration | NOT STARTED |

Overall project progress is approximately **33%**. Progress is calculated by completed project phases / total planned phases, counting each completed phase as 1 and each partial phase as 0.5: `(3 completed + 6 × 0.5 partial) / 18 phases = 33.3%`.

Phase 2 is complete: the backend started against the configured PostgreSQL and MongoDB services, both live health checks passed, the applied migration and seed records were confirmed, the live API smoke flow passed, and the isolated suite passed. Phase 6 includes recursive traversal over the recorded dependency graph, but not vulnerability matching or blast-radius analysis. Phase 7 and 8 expose stored records and status updates but do not generate alerts or recommendations. Phase 11 includes incident/evidence APIs, not the full incident workflow. Phase 13 has admin read endpoints, not a dashboard. Phase 15 test coverage remains partial; the automated suite uses isolated SQLite, while the live database validation was a separate smoke flow.

## Current Implementation Status

### Completed

- PostgreSQL schema, versioned SQL migration, seed data, views, and MongoDB collection/index bootstrap.
- FastAPI modular monolith with SQLAlchemy models matching the Phase 1 schema.
- Argon2 password hashing, JWT bearer authentication, registration/login, and `/auth/me`.
- USER/ADMIN checks and backend project ownership enforcement.
- Project CRUD; repository metadata creation/read APIs; paginated package and version reads.
- Project dependency reads and PostgreSQL recursive dependency graph query.
- Scan record creation and history reads.
- Read-only vulnerability APIs and read/update APIs for stored alerts and recommendations.
- Incident and evidence metadata APIs plus admin read-only endpoints.
- Configurable CORS, sanitized validation/database errors, health endpoints, and development OpenAPI.
- Isolated API/unit/model tests: **16 passed**.
- Live PostgreSQL/MongoDB health check and end-to-end API smoke flow passed; temporary test accounts and project data were removed.

### Remaining

- GitHub authorization, repository listing, manifest retrieval, and dependency parsing.
- Vulnerability feed synchronization, version-range matching, and automatic alert generation.
- Recommendation generation, NLP/ML models, and notification flows.
- Frontend, user/admin dashboards, full integration tests against isolated PostgreSQL/MongoDB, and performance evaluation.

Next recommended step: implement GitHub repository selection and manifest ingestion while preserving the database and service boundaries established here.
