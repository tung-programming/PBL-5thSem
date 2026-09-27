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
| Repositories & GitHub | `POST /projects/{project_id}/repositories`, `GET /projects/{project_id}/repositories`, `GET /repositories/{repository_id}`, `POST /github/projects/{project_id}/import` |
| Ingestion & NLP | `POST /projects/{project_id}/ingest-manifest`, `POST /projects/nlp-extract`, `POST /projects/{project_id}/nlp-confirm` |
| Packages | `GET /packages`, `GET /packages/{package_id}`, `GET /packages/{package_id}/versions` |
| Dependencies | `GET /projects/{project_id}/dependencies`, `GET /projects/{project_id}/dependency-graph` |
| Scans | `POST /projects/{project_id}/scans`, `GET /projects/{project_id}/scans`, `GET /projects/{project_id}/scans/{scan_id}` |
| Vulnerabilities | `GET /vulnerabilities`, `GET /vulnerabilities/{vulnerability_id}`, `GET /projects/{project_id}/vulnerabilities` |
| Security Alerts | `GET /projects/{project_id}/alerts`, `GET /alerts/{alert_id}`, `PATCH /alerts/{alert_id}` |
| Recommendations | `GET /projects/{project_id}/recommendations`, `GET /recommendations/{recommendation_id}`, `PATCH /recommendations/{recommendation_id}` |
| AIML Models | `GET /projects/{project_id}/risk-assessment`, `POST /vulnerabilities/classify-text` |
| Incidents | `POST /projects/{project_id}/incidents`, `GET /projects/{project_id}/incidents`, `GET /incidents/{incident_id}`, `PATCH /incidents/{incident_id}`, `POST/GET /incidents/{incident_id}/evidence` |
| Admin | `GET /admin/users`, `GET /admin/projects`, `GET /admin/vulnerabilities`, `GET /admin/sync-jobs`, `POST /admin/sync`, `GET /admin/incidents`, `GET /admin/analytics` |

List endpoints use `page` and `page_size` (maximum 100). Supported filters are explicitly documented in Swagger. Project access is owner-scoped for users and platform-wide for admins.

## Project Progress

| Phase | Component | Status |
|---|---|---|
| Phase 0 | Requirements & Architecture | COMPLETED |
| Phase 1 | Database Foundation | COMPLETED |
| Phase 2 | Backend Foundation | COMPLETED |
| Phase 3 | Manifest Parsing & Repository Ingestion | COMPLETED |
| Phase 4 | Manual NLP Dependency Extraction | COMPLETED |
| Phase 5 | Vulnerability Intelligence & OSV Sync | COMPLETED |
| Phase 6 | Dependency Graph & Impact Analysis | COMPLETED |
| Phase 7 | Security Alerts Generator | COMPLETED |
| Phase 8 | Recommendation Engine | COMPLETED |
| Phase 9 | Supervised Risk ML Engine | COMPLETED |
| Phase 10 | Vulnerability NLP Text Classification | COMPLETED |
| Phase 11 | Incident System & Evidence Metadata | COMPLETED |
| Phase 12 | User Dashboard UI | NOT STARTED |
| Phase 13 | Admin Dashboard & Platform Analytics API | COMPLETED |
| Phase 14 | Optional RAG Extension | NOT STARTED |
| Phase 15 | Testing & Security Verification | COMPLETED |
| Phase 16 | Performance Evaluation Benchmarks | NOT STARTED |
| Phase 17 | Final Web Integration | NOT STARTED |

Overall project progress is approximately **72.2%**. Progress is calculated by completed project phases / total planned phases: `13 completed / 18 phases = 72.2%`.

Phases 0 through 11, Phase 13, and Phase 15 are fully implemented and verified. The FastAPI backend contains full manifest parsing (`requirements.txt`, `package.json`, `pyproject.toml`), NLP dependency extraction, transactional MongoDB raw snapshot + PostgreSQL relational persistence, OSV advisory synchronization with version-range matching, automated project security alert generation, actionable remediation recommendation engine (`UPGRADE` and `UPGRADE_PARENT`), supervised scikit-learn risk prediction model (`RandomForestClassifier`), TF-IDF NLP vulnerability description classifier, admin sync & analytics endpoints, and a 21-test automated suite.

## Current Implementation Status

### Completed

- PostgreSQL schema, versioned SQL migration, seed data, views, and MongoDB collection/index bootstrap.
- FastAPI modular monolith with SQLAlchemy models matching the Phase 1 schema.
- Argon2 password hashing, JWT bearer authentication, registration/login, and `/auth/me`.
- USER/ADMIN checks and backend project ownership enforcement.
- Project CRUD; repository metadata creation/read APIs; paginated package and version reads.
- Manifest ingestion parser (`requirements.txt`, `package.json`, `pyproject.toml`) and MongoDB snapshot storage.
- Natural Language Processing (NLP) dependency extraction pipeline (`POST /projects/nlp-extract` and `POST /projects/{project_id}/nlp-confirm`).
- OSV vulnerability advisory sync engine, version-range matcher (`is_version_in_range`), and MongoDB raw advisory store.
- Automated vulnerability impact analysis engine and security alert generator (`SecurityAlert`).
- Actionable remediation recommendation engine generating `UPGRADE` (direct) and `UPGRADE_PARENT` (transitive) guidance.
- Supervised Risk ML Engine (`scikit-learn` `RandomForestClassifier` + `LogisticRegression`) returning continuous risk scores and risk tiers (`LOW`, `MEDIUM`, `HIGH`).
- Vulnerability NLP text classification engine for advisory descriptions into security categories (`RCE`, `Injection`, `Authentication`, `Authorization`, `Data Exposure`, `Denial of Service`, `Memory Safety`, `Other`).
- Incident and evidence metadata APIs plus admin sync (`POST /admin/sync`) and platform analytics (`GET /admin/analytics`).
- GitHub repository import and automated manifest retrieval service (`POST /github/projects/{project_id}/import`).
- Automated test suite: **23 passing tests**.

### Remaining

- Frontend user/admin dashboard interface (Next.js / Vite UI).
- Performance evaluation benchmarks (EXPLAIN ANALYZE query optimization and index vs no-index throughput tests).
- Optional RAG assistant extension.

Next recommended step: build the frontend user interface or perform DBMS performance evaluation benchmarks.

