# Database foundation

This phase provides PostgreSQL for normalized, relational application facts and MongoDB for raw or variable-shape source documents. The two databases are intentionally not treated as replicas: relational records use UUID identifiers, foreign keys, checks, and transactions; raw advisory and repository payloads stay in MongoDB.

## Start locally

1. Copy `.env.example` to `.env` and replace both development passwords.
2. Run `docker compose up -d` from the repository root.
3. Check readiness with `docker compose ps`.

The PostgreSQL image applies `database/migrations/001_initial_schema.sql`, the development seed, and then `database/migrations/002_notifications.sql` on first initialization of an empty volume. MongoDB creates the six documented collections and their indexes on first initialization. The official image's init hooks run only when the data volume is empty.

To apply the tracked SQL migration to an existing local database, run:

```powershell
Get-Content database/migrations/001_initial_schema.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

Then apply the seed if desired using the same command with `database/seed/001_development_seed.sql`. When connection values differ from defaults, use your configured user/database. `CREATE TABLE/INDEX IF NOT EXISTS` and replaceable views make the schema migration safe to reapply; seed rows use deterministic identifiers and conflict handling.

The DDL is directly compatible with SQLAlchemy's PostgreSQL types and foreign-key model. Applied migration versions are recorded in `schema_migrations`; `create_all()` is not used. This foundation uses versioned SQL migrations rather than introducing Alembic before a backend exists. Future schema changes should add a new numbered migration, record its version in the same transaction, and apply it in order.

For an existing database, apply additive migrations in order. For example, from the repository root:

```powershell
Get-Content database/migrations/002_notifications.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

Migration 002 adds persistent in-app notifications generated when an alert first affects a project or becomes active again.

## Data model

`roles` → `users` → `projects` form ownership. Projects have repositories, scans, and per-scan dependencies. Global packages own versions; a version points to package-level dependency edges. Vulnerabilities own ecosystem-specific affected-range records and references. Alerts connect a project, vulnerability, and package version. Incidents are separate user-reported events. Recommendations, evidence, synchronization jobs, and audit records have their own lifecycle data.

Package constraints/ranges are stored as text plus `raw_range` JSONB; PostgreSQL does not compare ecosystem version semantics. That deterministic matching belongs to a future backend component.

## ER diagram

```mermaid
erDiagram
  ROLES ||--o{ USERS : assigns
  USERS ||--o{ PROJECTS : owns
  PROJECTS ||--o{ REPOSITORIES : tracks
  PROJECTS ||--o{ DEPENDENCY_SCANS : scans
  DEPENDENCY_SCANS ||--o{ PROJECT_DEPENDENCIES : records
  PROJECTS ||--o{ PROJECT_DEPENDENCIES : uses
  PACKAGES ||--o{ PACKAGE_VERSIONS : releases
  PACKAGE_VERSIONS ||--o{ DEPENDENCIES : requires
  PACKAGES ||--o{ DEPENDENCIES : target
  VULNERABILITIES ||--o{ VULNERABILITY_AFFECTED_RANGES : affects
  PACKAGES ||--o{ VULNERABILITY_AFFECTED_RANGES : package
  VULNERABILITIES ||--o{ VULNERABILITY_REFERENCES : cites
  PROJECTS ||--o{ SECURITY_ALERTS : receives
  VULNERABILITIES ||--o{ SECURITY_ALERTS : triggers
  PACKAGE_VERSIONS ||--o{ SECURITY_ALERTS : concerns
  PROJECTS ||--o{ RECOMMENDATIONS : has
  PROJECTS ||--o{ INCIDENTS : reports
  USERS ||--o{ INCIDENTS : submits
  INCIDENTS ||--o{ INCIDENT_EVIDENCE : includes
  USERS ||--o{ AUDIT_LOGS : performs
```

## PostgreSQL tables

| Area                   | Tables                                                                                            | Purpose                                                                           |
| ---------------------- | ------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Identity and ownership | `roles`, `users`, `projects`, `repositories`                                                      | Role assignment, user-owned projects, source repository metadata                  |
| Package graph          | `packages`, `package_versions`, `dependencies`, `project_dependencies`, `dependency_scans`        | Version-aware package catalog, package edges, and project scan snapshots          |
| Security               | `vulnerabilities`, `vulnerability_affected_ranges`, `vulnerability_references`, `security_alerts` | Advisory facts, raw/normalized range representation, references, project findings |
| Follow-up              | `recommendations`, `incidents`, `incident_evidence`                                               | Remediation tracking and explicitly reported events/evidence                      |
| Operations             | `sync_jobs`, `audit_logs`                                                                         | Future ingestion job history and audit trail                                      |

Foreign keys use `RESTRICT` for shared catalog entities and ownership references, `CASCADE` for rows that have no meaning after their project/scan/incident parent is deleted, and `SET NULL` where optional historical association can be retained. Database checks constrain status/severity/source labels. A partial unique index prevents duplicate active alerts while allowing resolved history.

## MongoDB collections

| Collection             | Suggested document contents                                                     |
| ---------------------- | ------------------------------------------------------------------------------- |
| `security_advisories`  | `source`, `source_identifier`, `fetched_at`, raw advisory document              |
| `repository_snapshots` | `project_id`, repository URL, branch, commit, fetched time, files, metadata     |
| `package_manifests`    | `project_id`, filename, ecosystem, parsed time, raw content, parsed data        |
| `nlp_documents`        | `project_id`, input text, extracted packages, extraction metadata, created time |
| `scan_events`          | `scan_id`, event type, timestamp, payload                                       |
| `ml_predictions`       | `project_id`, model/version, prediction, probability, features, created time    |

The Mongo initialization script indexes advisory identity, project/commit snapshots, manifests, NLP documents, scan events, and predictions. MongoDB root credentials are for local development; a deployed environment should use managed secrets and least-privilege application credentials.

## Index strategy

Indexes cover lookup and join keys, package identity/version uniqueness, scan history by project and time, advisory identifiers/CVE/severity, affected ranges by package and vulnerability, alert filtering by project/status/severity, and operational history. Uniqueness constraints double as indexes where appropriate; indexes are kept focused on expected lookups.

## Seed data and credentials

The transactional development seed creates USER/ADMIN roles, two sample users and projects, a small PyPI/npm catalog, package dependency edges, one scan, a synthetic requests advisory/range/alert, a recommendation, and a user-reported incident. Demo user addresses are `demo@example.test` and `admin@example.test`. Their password values are unusable sentinel strings, not real password hashes or credentials; no login is possible with these rows. Replace them with proper hashes when authentication is implemented. Seed advisory identifiers are synthetic and must not be presented as real vulnerability intelligence.

All seed inserts run within one transaction. Avoid using this synthetic fixture as production data.

## Example queries

Project dependency inventory:

```sql
SELECT project_name, package_name, ecosystem, version, dependency_type
FROM project_dependency_summary
WHERE project_name = 'CampusPool'
ORDER BY dependency_type, package_name;
```

Current project findings:

```sql
SELECT project_name, package_name, source_identifier, severity, status
FROM project_alert_summary
WHERE project_id = '20000000-0000-4000-8000-000000000001';
```

Stored advisory ranges (interpret the ecosystem-specific range in application code):

```sql
SELECT source_identifier, package_name, affected_from, affected_until, fixed_version, raw_range
FROM vulnerability_package_summary;
```

Package graph traversal and version comparison are intentionally deferred to a later implementation phase.

The FastAPI layer and its current setup, API list, and tests are documented in the repository's root [README](../../README.md) and `backend/README.md`.
