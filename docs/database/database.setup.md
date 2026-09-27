# Database Setup & Initialization

This document explains how to initialize the project's local database environment using **Docker Compose**.

The project uses two databases:

- **PostgreSQL** — structured, relational application data
- **MongoDB** — raw and variable-shape documents

You do **not** need to install PostgreSQL or MongoDB directly on your machine. Docker runs both databases locally.

---

## 1. Architecture

```text
                    Application / Backend
                           |
                 +---------+---------+
                 |                   |
                 v                   v
            PostgreSQL            MongoDB
            Port 5432             Port 27017
                 |                   |
                 v                   v
        Structured data       Raw / flexible data
        + relationships       + source documents
```

### PostgreSQL

PostgreSQL stores normalized application data such as:

- Users
- Roles
- Projects
- Repositories
- Packages
- Package versions
- Dependencies
- Dependency scans
- Vulnerabilities
- Security alerts
- Recommendations
- Incidents
- Audit logs
- Synchronization jobs

### MongoDB

MongoDB stores raw or variable-shape data such as:

- Security advisories
- Repository snapshots
- Package manifests
- NLP documents
- Scan events
- ML predictions

The two databases are **not replicas of each other**.

---

# 2. Prerequisites

Before starting, install:

### Docker Desktop

Install Docker Desktop for Windows:

https://www.docker.com/products/docker-desktop/

After installation, start Docker Desktop.

Verify that Docker is available:

```powershell
docker --version
```

Then:

```powershell
docker compose version
```

Both commands should return version information.

Example:

```text
Docker version 28.x.x
Docker Compose version v2.x.x
```

---

# 3. Clone the Repository

Clone the repository:

```powershell
git clone <REPOSITORY_URL>
```

Move into the project:

```powershell
cd <PROJECT_FOLDER>
```

For example:

```powershell
cd "D:\Projects\archaeology"
```

Make sure you are in the repository root.

You should see files/folders similar to:

```text
docker-compose.yml
.env.example
database/
├── migrations/
│   └── 001_initial_schema.sql
└── seed/
    └── 001_development_seed.sql
```

---

# 4. Create the Environment File

The repository contains an `.env.example` file.

Create your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Open it:

```powershell
notepad .env
```

---

# 5. Configure `.env`

Set your local PostgreSQL and MongoDB passwords.

Example:

```env
# PostgreSQL
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=archaeology
POSTGRES_USER=archaeology
POSTGRES_PASSWORD=your-postgres-password

# MongoDB
MONGODB_HOST=localhost
MONGODB_PORT=27017
MONGODB_DATABASE=archaeology_raw
MONGODB_USERNAME=archaeology
MONGODB_PASSWORD=your-mongodb-password

# PostgreSQL connection string
DATABASE_URL=postgresql+psycopg://archaeology:your-postgres-password@localhost:5432/archaeology

# MongoDB connection string
MONGODB_URI=mongodb://archaeology:your-mongodb-password@localhost:27017/archaeology_raw?authSource=admin
```

## Important

The passwords must be consistent.

For example, if:

```env
POSTGRES_PASSWORD=abc123
```

then:

```env
DATABASE_URL=postgresql+psycopg://archaeology:abc123@localhost:5432/archaeology
```

must use the same password.

Likewise, if:

```env
MONGODB_PASSWORD=xyz789
```

then:

```env
MONGODB_URI=mongodb://archaeology:xyz789@localhost:27017/archaeology_raw?authSource=admin
```

must use the same password.

---

# 6. Start the Databases

From the repository root, run:

```powershell
docker compose up -d
```

The first time you run this, Docker may need to download the PostgreSQL and MongoDB images.

Check the containers:

```powershell
docker compose ps
```

You should see the PostgreSQL and MongoDB services running.

Example:

```text
NAME                    STATUS
project-postgres        Up
project-mongodb         Up
```

The actual container names depend on the project's `docker-compose.yml`.

---

# 7. Check Database Logs

Check PostgreSQL:

```powershell
docker compose logs postgres
```

Check MongoDB:

```powershell
docker compose logs mongodb
```

Or check both:

```powershell
docker compose logs
```

For continuous logs:

```powershell
docker compose logs -f postgres
```

Press:

```text
Ctrl + C
```

to stop following the logs.

---

# 8. PostgreSQL Initialization

On the **first initialization of an empty PostgreSQL volume**, Docker runs:

```text
database/migrations/001_initial_schema.sql
```

and:

```text
database/seed/001_development_seed.sql
```

The migration creates the database schema.

The seed creates development/test data.

You should **not manually create the PostgreSQL tables**.

---

# 9. Verify PostgreSQL

Open a PostgreSQL shell inside the container:

```powershell
docker compose exec postgres psql -U archaeology -d archaeology
```

You should get:

```text
psql (xx.x)
Type "help" for help.

archaeology=#
```

---

## 9.1 List Tables

Run:

```sql
\dt
```

You should see tables including:

```text
roles
users
projects
repositories
packages
package_versions
dependencies
project_dependencies
dependency_scans
vulnerabilities
vulnerability_affected_ranges
vulnerability_references
security_alerts
recommendations
incidents
incident_evidence
sync_jobs
audit_logs
```

---

## 9.2 Check Migration Version

Run:

```sql
SELECT * FROM schema_migrations;
```

The migration should be recorded there.

---

## 9.3 Check Seed Data

Run:

```sql
SELECT * FROM projects;
```

You should see the development projects created by the seed.

You can also check users:

```sql
SELECT * FROM users;
```

---

## 9.4 Exit PostgreSQL

Run:

```sql
\q
```

---

# 10. MongoDB Initialization

MongoDB is initialized automatically when its data volume is empty.

The initialization creates the documented collections and their indexes.

The expected collections are:

```text
security_advisories
repository_snapshots
package_manifests
nlp_documents
scan_events
ml_predictions
```

---

# 11. Verify MongoDB

Open MongoDB:

```powershell
docker compose exec mongodb mongosh
```

If authentication is required, use:

```powershell
docker compose exec mongodb mongosh -u archaeology -p --authenticationDatabase admin
```

Enter the MongoDB password configured in `.env`.

---

## 11.1 Select the Database

Inside `mongosh`:

```javascript
use archaeology_raw
```

---

## 11.2 List Collections

Run:

```javascript
show collections
```

Expected:

```text
security_advisories
repository_snapshots
package_manifests
nlp_documents
scan_events
ml_predictions
```

---

## 11.3 Test MongoDB

Run:

```javascript
db.runCommand({ ping: 1 });
```

Expected:

```text
{ ok: 1 }
```

---

## 11.4 Check Indexes

For example:

```javascript
db.security_advisories.getIndexes();
```

You can also check:

```javascript
db.repository_snapshots.getIndexes();
```

---

## 11.5 Exit MongoDB

Run:

```javascript
exit;
```

---

# 12. Quick Verification

After setup, these commands are enough to check whether everything is running:

```powershell
docker compose ps
```

Then:

```powershell
docker compose exec postgres psql -U archaeology -d archaeology -c "\dt"
```

And:

```powershell
docker compose exec postgres psql -U archaeology -d archaeology -c "SELECT * FROM schema_migrations;"
```

Finally:

```powershell
docker compose exec mongodb mongosh --eval "db.adminCommand({ ping: 1 })"
```

If PostgreSQL lists the tables and MongoDB returns:

```text
{ ok: 1 }
```

the database infrastructure is running correctly.

---

# 13. Starting the Project Again

After the initial setup, you don't need to recreate the databases every time.

Start them with:

```powershell
docker compose up -d
```

Check:

```powershell
docker compose ps
```

Then start the backend/application according to the project's backend instructions.

---

# 14. Stopping the Databases

To stop the containers:

```powershell
docker compose down
```

This stops the containers but normally preserves the database volumes.

When you run:

```powershell
docker compose up -d
```

again, your existing database data will still be available.

---

# 15. Restarting the Databases

If the containers are running but you want to restart them:

```powershell
docker compose restart
```

Then:

```powershell
docker compose ps
```

---

# 16. Important: Initialization Scripts Run Only on Empty Volumes

This is one of the most important things to understand.

The PostgreSQL and MongoDB initialization scripts run automatically when the database volume is **empty**.

For example:

```text
First setup
    ↓
docker compose up -d
    ↓
Empty database volume
    ↓
Initialization scripts run
    ↓
Tables / collections created
    ↓
Seed data inserted
```

If the database already contains data:

```text
docker compose up -d
    ↓
Existing database volume
    ↓
Initialization scripts are NOT automatically rerun
```

Therefore, simply restarting Docker does not recreate the database.

---

# 17. Applying the PostgreSQL Migration Manually

If PostgreSQL already exists and you need to apply the tracked migration manually:

```powershell
Get-Content database/migrations/001_initial_schema.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

The migration uses safe/repeatable constructs such as:

```sql
CREATE TABLE IF NOT EXISTS
```

and records applied versions in:

```text
schema_migrations
```

---

# 18. Applying the Development Seed Manually

If you want to apply the development seed:

```powershell
Get-Content database/seed/001_development_seed.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

The development seed uses deterministic identifiers and conflict handling.

---

# 19. Reset Everything

If something went wrong during initial setup and you want to start completely from scratch:

> **WARNING:** This deletes the local Docker database volumes and therefore deletes local database data.

Run:

```powershell
docker compose down -v
```

Then:

```powershell
docker compose up -d
```

Check:

```powershell
docker compose ps
```

The databases now start with empty volumes, so the initialization scripts can run again.

### Do NOT run this if you have important local database data.

---

# 20. Development Seed Data

The development seed contains synthetic data for testing.

It includes:

- USER and ADMIN roles
- Two sample users
- Sample projects
- PyPI/npm package data
- Package versions
- Dependency relationships
- A dependency scan
- A synthetic security advisory
- A vulnerability affected range
- A synthetic security alert
- A recommendation
- A user-reported incident

Example development users:

```text
demo@example.test
admin@example.test
```

The password values in the seed are intentionally unusable sentinel values.

They are **not real login credentials**.

Do not use the development seed as production data.

The vulnerability/advisory information in the seed is also synthetic and must not be treated as real security intelligence.

---

# 21. Database Ports

The local services use:

| Service    | Host      |  Port |
| ---------- | --------- | ----: |
| PostgreSQL | localhost |  5432 |
| MongoDB    | localhost | 27017 |

Your backend connects to:

```text
PostgreSQL
localhost:5432
```

and:

```text
MongoDB
localhost:27017
```

---

# 22. Common Problems

## Problem 1 — Docker is not running

You may see errors such as:

```text
Cannot connect to the Docker daemon
```

### Fix

Start Docker Desktop and run:

```powershell
docker compose up -d
```

---

## Problem 2 — Port 5432 is already in use

Check which process is using port 5432:

```powershell
netstat -ano | findstr :5432
```

This usually means another PostgreSQL installation/container is already running.

Stop the conflicting service or change the Docker port mapping in `docker-compose.yml`.

---

## Problem 3 — Port 27017 is already in use

Check:

```powershell
netstat -ano | findstr :27017
```

This usually means another MongoDB instance is running.

Stop the conflicting MongoDB service or change the Docker port mapping.

---

## Problem 4 — PostgreSQL authentication failed

Check `.env`.

Make sure these values agree:

```env
POSTGRES_USER=archaeology
POSTGRES_PASSWORD=your-password
POSTGRES_DB=archaeology
```

Also make sure `DATABASE_URL` uses the same password:

```env
DATABASE_URL=postgresql+psycopg://archaeology:your-password@localhost:5432/archaeology
```

If the database was already initialized with a different password, changing `.env` alone may not change the existing database credentials.

For a disposable development database, reset it:

```powershell
docker compose down -v
docker compose up -d
```

---

## Problem 5 — Tables are missing

First check:

```powershell
docker compose ps
```

Then inspect PostgreSQL logs:

```powershell
docker compose logs postgres
```

If the database was initialized previously, the initialization scripts may not run again.

You can manually apply:

```powershell
Get-Content database/migrations/001_initial_schema.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

---

## Problem 6 — Seed data is missing

Apply the seed manually:

```powershell
Get-Content database/seed/001_development_seed.sql | docker compose exec -T postgres psql -U archaeology -d archaeology -v ON_ERROR_STOP=1
```

Then verify:

```powershell
docker compose exec postgres psql -U archaeology -d archaeology -c "SELECT * FROM projects;"
```

---

# 23. Useful Docker Commands

### Start

```powershell
docker compose up -d
```

### Stop

```powershell
docker compose down
```

### Restart

```powershell
docker compose restart
```

### Check status

```powershell
docker compose ps
```

### View all logs

```powershell
docker compose logs
```

### PostgreSQL logs

```powershell
docker compose logs postgres
```

### MongoDB logs

```powershell
docker compose logs mongodb
```

### Follow PostgreSQL logs

```powershell
docker compose logs -f postgres
```

### Follow MongoDB logs

```powershell
docker compose logs -f mongodb
```

### Completely reset databases

```powershell
docker compose down -v
```

Then:

```powershell
docker compose up -d
```

---

# 24. Database Development Rules

### Do not use `create_all()`

The project uses versioned SQL migrations.

Do not introduce:

```python
Base.metadata.create_all()
```

for normal database initialization.

---

### Do not manually modify the database schema

If a schema change is required, create a new numbered migration.

For example:

```text
database/
└── migrations/
    ├── 001_initial_schema.sql
    ├── 002_add_scan_metadata.sql
    └── 003_add_recommendation_status.sql
```

Migrations should be applied in order.

---

### PostgreSQL owns relational facts

Use PostgreSQL for:

```text
Users
Projects
Repositories
Packages
Dependencies
Vulnerabilities
Alerts
Incidents
Audit records
```

---

### MongoDB owns raw/variable-shape documents

Use MongoDB for:

```text
Raw advisories
Repository snapshots
Raw manifests
NLP documents
Scan events
ML predictions
```

Do not unnecessarily duplicate the same information in both databases.

---

# 25. Database Connection Information

For local development:

### PostgreSQL

```text
Host:     localhost
Port:     5432
Database: archaeology
Username: archaeology
Password: value from .env
```

Connection string:

```text
postgresql+psycopg://archaeology:<PASSWORD>@localhost:5432/archaeology
```

### MongoDB

```text
Host:     localhost
Port:     27017
Database: archaeology_raw
Username: archaeology
Password: value from .env
```

Connection string:

```text
mongodb://archaeology:<PASSWORD>@localhost:27017/archaeology_raw?authSource=admin
```

---

# 26. Complete First-Time Setup

For a new developer, the entire process is:

```powershell
# 1. Clone repository
git clone <REPOSITORY_URL>

# 2. Enter repository
cd <PROJECT_FOLDER>

# 3. Create environment file
Copy-Item .env.example .env

# 4. Edit environment variables
notepad .env

# 5. Start PostgreSQL + MongoDB
docker compose up -d

# 6. Check containers
docker compose ps

# 7. Check PostgreSQL
docker compose exec postgres psql -U archaeology -d archaeology -c "\dt"

# 8. Check migration
docker compose exec postgres psql -U archaeology -d archaeology -c "SELECT * FROM schema_migrations;"

# 9. Check MongoDB
docker compose exec mongodb mongosh --eval "db.adminCommand({ ping: 1 })"
```

If all of these succeed, the local database environment is ready.

---

# 27. Daily Development Workflow

After the initial setup, developers normally only need:

```powershell
docker compose up -d
```

Then verify:

```powershell
docker compose ps
```

Work on the backend/application.

When finished:

```powershell
docker compose down
```

The database data remains in the Docker volumes.

Next time:

```powershell
docker compose up -d
```

---

# 28. Important Security Notes

The credentials in `.env` are for **local development only**.

Never commit `.env` to Git.

The repository should contain:

```text
.env.example
```

but **not**:

```text
.env
```

Make sure `.gitignore` contains:

```gitignore
.env
```

Production environments should use:

- Managed secrets
- Strong generated passwords
- Least-privilege database users
- TLS where appropriate
- Managed PostgreSQL/MongoDB credentials
- Separate production databases

Never reuse local development credentials in production.

---

# 29. Expected Final State

After successful setup, the environment should look like:

```text
Project
│
├── Backend
│
├── PostgreSQL
│   ├── roles
│   ├── users
│   ├── projects
│   ├── repositories
│   ├── packages
│   ├── package_versions
│   ├── dependencies
│   ├── project_dependencies
│   ├── dependency_scans
│   ├── vulnerabilities
│   ├── vulnerability_affected_ranges
│   ├── vulnerability_references
│   ├── security_alerts
│   ├── recommendations
│   ├── incidents
│   ├── incident_evidence
│   ├── sync_jobs
│   └── audit_logs
│
└── MongoDB
    └── archaeology_raw
        ├── security_advisories
        ├── repository_snapshots
        ├── package_manifests
        ├── nlp_documents
        ├── scan_events
        └── ml_predictions
```

At this point, the database foundation is ready for backend development.

---

# 30. TL;DR

For an experienced developer, the setup is simply:

```powershell
git clone <REPOSITORY_URL>
cd <PROJECT_FOLDER>

Copy-Item .env.example .env
notepad .env

docker compose up -d
docker compose ps
```

Verify PostgreSQL:

```powershell
docker compose exec postgres psql -U archaeology -d archaeology -c "\dt"
```

Verify MongoDB:

```powershell
docker compose exec mongodb mongosh --eval "db.adminCommand({ ping: 1 })"
```

If both work, you're done.

For a **complete clean reset**:

```powershell
docker compose down -v
docker compose up -d
```

> **Warning:** `docker compose down -v` deletes the local database volumes and all data stored in them.
