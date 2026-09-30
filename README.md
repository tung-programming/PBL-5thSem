# Software Dependency Archaeology

An academic project for tracking project dependencies and analyzing software supply-chain risk. The implementation includes a PostgreSQL/MongoDB foundation, a modular FastAPI backend, and a Next.js dashboard for importing projects, viewing dependency graphs, and reviewing findings.

## Architecture

```text
Next.js dashboard (frontend)
      ↓
FastAPI API (backend/app)
      ↓
Services and data access
      ↓
PostgreSQL (relational records) + MongoDB (raw documents)
```

PostgreSQL schema and MongoDB collection setup are described in [docs/database/README.md](docs/database/README.md). Backend routes and current capabilities are described below and in the API documentation.

## Frontend Setup

The dashboard uses Next.js, React, TypeScript, and React Flow. Start the databases and backend first, then from the repository root:

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

The dashboard runs at [http://localhost:3000](http://localhost:3000). `NEXT_PUBLIC_API_BASE_URL` defaults to `http://localhost:8000/api/v1`; set it in `frontend/.env.local` if the API uses another address. The backend CORS configuration must allow the dashboard origin. Never commit `.env.local` or paste private GitHub tokens into shared logs.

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
Get-Content database/migrations/002_notifications.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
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

An opt-in live integration smoke test exercises PostgreSQL and MongoDB together without retaining test records:

```powershell
$env:APP_ENV = "test"
$env:DEBUG = "false"
$env:RUN_LIVE_DB_TESTS = "1"
python -m pytest backend/tests/integration/test_live_postgres_mongodb.py -q
```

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
| Phase 3 | Manifest Parsing & Repository Ingestion | PARTIAL |
| Phase 4 | Manual NLP Dependency Extraction | PARTIAL |
| Phase 5 | Vulnerability Intelligence & OSV Sync | PARTIAL |
| Phase 6 | Dependency Graph & Impact Analysis | PARTIAL |
| Phase 7 | Security Alerts Generator | PARTIAL |
| Phase 8 | Recommendation Engine | PARTIAL |
| Phase 9 | Supervised Risk ML Engine | PARTIAL |
| Phase 10 | Vulnerability NLP Text Classification | PARTIAL |
| Phase 11 | Incident System & Evidence Metadata | PARTIAL |
| Phase 12 | User Dashboard UI | PARTIAL |
| Phase 13 | Admin Dashboard & Platform Analytics API | PARTIAL |
| Phase 14 | Optional RAG Extension | NOT STARTED |
| Phase 15 | Testing & Security Verification | PARTIAL |
| Phase 16 | Performance Evaluation Benchmarks | PARTIAL |
| Phase 17 | Final Web Integration | PARTIAL |

Overall project progress is approximately **50%**. This estimate weights completed phases as 1 and partial phases as 0.5: `(3 completed + 12 × 0.5 partial) / 18 phases = 50%`.

The backend has feature implementations for manifest and lockfile ingestion, NLP extraction, OSV queries, vulnerability matching, alerts, recommendations, ML inference, classifier inference, incident APIs, and admin analytics. These features remain partial: lockfile resolution and dependency classification need broader validation; external API and database integration tests are mocked or isolated; the model training data is synthetic and small; and the automated suite is not a complete security verification.

## Current Implementation Status

### Completed

- PostgreSQL schema, versioned SQL migration, seed data, views, and MongoDB collection/index bootstrap.
- FastAPI modular monolith with SQLAlchemy models matching the Phase 1 schema.
- Argon2 password hashing, JWT bearer authentication, registration/login, and `/auth/me`.
- USER/ADMIN checks and backend project ownership enforcement.
- Project CRUD; repository metadata creation/read APIs; paginated package and version reads.
- Manifest and lockfile parsers for `requirements.txt`, `package.json`, `package-lock.json`, `pyproject.toml`, and `poetry.lock`; exact installed versions require a lockfile.
- NLP dependency extraction endpoints using regex matching and a limited package-name vocabulary.
- OSV query path sends recorded package versions and stores returned advisory records; live OSV behavior still needs an external integration check.
- Vulnerability analysis and alert generation use the latest completed project scan and resolve alerts for dependencies removed from that scan.
- Actionable remediation recommendation engine generating `UPGRADE` (direct) and `UPGRADE_PARENT` (transitive) guidance.
- Risk model and vulnerability text classifier APIs; both currently use small synthetic training datasets.
- Incident/evidence metadata APIs, admin sync, and platform analytics API.
- Next.js dashboard workflows for authentication, projects, GitHub/manifest ingestion, dependency graph, vulnerabilities, alerts, recommendations, incidents/evidence, scan history, notifications, and admin views.
- Dependency graph investigation UI uses API-provided package/version/depth/relationship data, ELK.js layered layout by default, bounded force-directed and radial layouts, draggable nodes, focus highlighting, search, direct/vulnerability/high-risk filters, depth filtering, collapsible descendants, package details, fit/focus/reset controls, and a status-aware minimap. Vulnerability status is sourced from loaded project alerts; unavailable latest-version and per-package risk data are not inferred.
- Run focused graph algorithm checks with `cd frontend; npm run test:graph`; this exercises all three layouts with 500 synthetic algorithm-only nodes, directed path traversal, and shared-dependency collapse safety. It does not supply mock data to the running application.
- GitHub import reads a limited set of root-level manifests and lockfiles; nested monorepo discovery and broader repository formats remain open.
- Automated tests include SQLite/mocked-service coverage and an opt-in live PostgreSQL/MongoDB integration smoke test. They are not a complete security verification.
- DBMS benchmark harness and local results are documented in [reports/DBMS_BENCHMARKS.md](reports/DBMS_BENCHMARKS.md).

### Remaining

- Broader manifest and GitHub integration coverage, production OSV service validation, production-labeled AIML evaluation, and security review.
- Repeat DBMS benchmarks on representative larger datasets and tune based on those measurements.
- Optional RAG assistant extension.

The frontend, backend, AIML, and database now run through integrated project ingestion and analysis workflows. Further work is needed for production-grade validation and the optional RAG phase.


