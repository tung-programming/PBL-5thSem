# Software Dependency Archaeology
## AI-Powered Software Supply-Chain Intelligence & Dependency Risk Analysis

> **Project Type:** Integrated DBMS + AIML Project  
> **Academic Level:** 5th Semester  
> **Primary Goal:** Build a project-centric software supply-chain intelligence platform that tracks dependencies, continuously detects vulnerability impact, assesses dependency risk, and generates evidence-backed remediation recommendations.

---

# 1. Project Overview

## 1.1 Problem

Modern software applications depend heavily on third-party packages and libraries.

A typical project may look like:

```text
Project A
│
├── Library X
│     │
│     └── Library Y
│             │
│             └── Package Z
│
└── Library W
```

A vulnerability in `Package Z` can therefore affect `Project A` even though the developer may never have explicitly installed `Z`.

The core problem is not simply:

> "Does a vulnerability exist?"

It is:

> **"Does this vulnerability affect my project, how does it reach my project, how risky is it, and what should I do about it?"**

---

# 2. Project Vision

Build a platform where a developer can:

1. Create an account.
2. Register one or more software projects.
3. Import a repository through GitHub, similar to the project-import experience of platforms such as Vercel.
4. Alternatively describe a project using natural language.
5. Automatically extract and build its dependency graph.
6. Continuously receive vulnerability intelligence.
7. Automatically receive alerts when a newly discovered vulnerability affects one of their projects.
8. View the exact dependency path responsible for the exposure.
9. Receive an ML-based risk assessment.
10. Receive evidence-backed remediation recommendations.
11. Report an actual security incident/problem they are experiencing.
12. Track the incident until resolution.

Administrators have platform-wide visibility and can manage vulnerability/package data, synchronization, recommendations, incidents and audit information.

---

# 3. Core Design Principle

The project deliberately separates:

```text
VULNERABILITY
      ↓
SECURITY ALERT
      ↓
OPTIONAL USER-REPORTED INCIDENT
```

### Vulnerability

A known security weakness affecting a package/version range.

### Security Alert

An automatically generated finding that a registered project uses an affected package/version.

### Incident

An actual problem or suspected exploitation reported by a user.

A newly discovered vulnerability should **automatically generate alerts**, not automatically claim that an incident occurred.

---

# 4. Main Functional Requirements

## 4.1 User

Users can:

- Register/login.
- Create projects.
- Import GitHub repositories.
- Select repositories and branches.
- Describe projects using natural language.
- Confirm NLP-detected packages.
- View direct dependencies.
- View transitive dependencies.
- View dependency graphs.
- View vulnerability alerts.
- View risk scores.
- View recommendations.
- View scan history.
- Report incidents.
- Link incidents to existing alerts/vulnerabilities.
- Track incident status.
- Mark recommendations as resolved/ignored.

## 4.2 Admin

Admins can:

- View all users.
- View all projects.
- View all packages and versions.
- View/manage vulnerability mappings.
- Monitor vulnerability synchronization.
- Trigger synchronization manually.
- Review ingestion failures.
- View platform-wide alerts.
- View platform-wide recommendations.
- View all reported incidents.
- Review data-quality issues.
- View audit logs.
- View platform analytics.

Admin should not manually enter every vulnerability. External vulnerability intelligence should populate the system automatically.

---

# 5. User Project Registration

The user gets two options.

```text
                 ADD PROJECT
                     │
             ┌───────┴────────┐
             │                │
       GitHub Import      Manual Description
```

---

# 6. Option A — GitHub Repository Import

## 6.1 User Flow

```text
Login
  ↓
Add Project
  ↓
Connect GitHub
  ↓
Select Repository
  ↓
Select Branch
  ↓
Start Scan
```

## 6.2 System Flow

```text
GitHub API
    ↓
Repository Metadata
    ↓
Manifest / Lock File Detection
    ↓
Dependency Parsing
    ↓
Version Resolution
    ↓
Raw Snapshot → MongoDB
    ↓
Normalization
    ↓
PostgreSQL
    ↓
Dependency Graph
    ↓
Vulnerability Matching
    ↓
Risk Analysis
    ↓
Recommendations
```

## 6.3 Initial Ecosystems

Start with:

- Python / PyPI
- JavaScript / npm

Potential future extensions:

- Java / Maven
- Go
- Rust
- PHP / Composer

Do not attempt every ecosystem in the first implementation.

---

# 7. Supported Manifest / Lock Files

Initial targets:

### Python

```text
requirements.txt
pyproject.toml
Pipfile
poetry.lock
```

### JavaScript / Node.js

```text
package.json
package-lock.json
npm-shrinkwrap.json
```

Lock files should be preferred when exact resolved versions are available.

---

# 8. Option B — Natural Language Project Description

A user can enter:

> "I built a FastAPI backend using FastAPI 0.115, Pydantic 2.9, PyMongo 4.8 and requests 2.32."

The system performs:

```text
Natural Language
      ↓
Text Preprocessing
      ↓
Package Name Extraction
      ↓
Version Extraction
      ↓
Package Normalization
      ↓
User Confirmation
      ↓
Project Dependencies
```

## Important Rule

The NLP system should **suggest** extracted dependencies.

It should not silently insert uncertain predictions into the database.

The UI should display:

```text
Detected Dependencies

✓ FastAPI       0.115
✓ Pydantic      2.9
✓ PyMongo       4.8
✓ requests      2.32

[Confirm]
```

---

# 9. Overall Architecture

```text
                         ┌──────────────────────┐
                         │ Next.js / React UI   │
                         └──────────┬───────────┘
                                    │
                         ┌──────────▼───────────┐
                         │       FastAPI         │
                         │       Backend         │
                         └──────────┬───────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
              ▼                     ▼                     ▼
       ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
       │ PostgreSQL   │      │   MongoDB    │      │  AIML Engine │
       │ Structured   │      │ Raw / Semi-  │      │ NLP + ML     │
       │ Core Data    │      │ Structured   │      │              │
       └──────┬───────┘      └──────┬───────┘      └──────┬───────┘
              │                     │                     │
              └─────────────────────┼─────────────────────┘
                                    │
                           Data Ingestion Layer
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
                 GitHub           OSV       GitHub Advisories
```

---

# 10. Technology Stack

## Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- React Flow
- Recharts

## Backend

- Python
- FastAPI
- SQLAlchemy
- PyMongo
- Pydantic
- JWT / secure session authentication

## Databases

- PostgreSQL
- MongoDB

## AIML

- Python
- pandas
- scikit-learn
- spaCy
- Hugging Face Transformers — optional extension
- sentence-transformers — optional RAG extension

## External Sources

- GitHub REST API
- OSV
- GitHub Advisory Database
- Package ecosystem metadata/registries

## Infrastructure

- Docker
- Docker Compose
- Git
- GitHub
- pytest
- Playwright
- Postman

---

# 11. Why PostgreSQL + MongoDB?

This is a major DBMS design decision.

## PostgreSQL

Use PostgreSQL for:

- Users
- Roles
- Projects
- Repositories
- Packages
- Package versions
- Dependency relationships
- Vulnerabilities
- Security alerts
- Recommendations
- Incidents
- Scans
- Synchronization jobs
- Audit logs

Why?

- Strong relationships
- Foreign keys
- Constraints
- Transactions
- Indexing
- Recursive SQL
- Query optimization

## MongoDB

Use MongoDB for:

- Raw security advisories
- Repository snapshots
- Raw manifests
- Semi-structured metadata
- NLP documents
- Scan events
- ML prediction artifacts

Why?

Security advisories and repository manifests may contain heterogeneous JSON structures that are inconvenient to force into a rigid relational schema.

---

# 12. PostgreSQL Database Design

Recommended entities:

```text
Users
Roles
Projects
Repositories
ProjectDependencies

Packages
PackageVersions
Dependencies

Vulnerabilities
VulnerabilityAffectedRanges
VulnerabilityReferences

SecurityAlerts
Recommendations

Incidents
IncidentEvidence

DependencyScans
SyncJobs
AuditLogs
```

---

# 13. Core Tables

## 13.1 Users

```text
user_id PK
name
email
password_hash
role_id FK
created_at
```

## 13.2 Roles

```text
role_id PK
name
```

Values:

```text
USER
ADMIN
```

---

## 13.3 Projects

```text
project_id PK
owner_user_id FK
name
description
source_type
created_at
updated_at
```

`source_type`:

```text
GITHUB
MANUAL
```

---

## 13.4 Repositories

```text
repository_id PK
project_id FK
provider
repository_url
branch
commit_hash
created_at
```

---

## 13.5 Packages

```text
package_id PK
name
ecosystem
canonical_identifier
```

Example:

```text
requests / PyPI
react / npm
```

---

## 13.6 PackageVersions

```text
package_version_id PK
package_id FK
version
release_date
deprecated
```

Example:

```text
requests
 ├── 2.30.0
 ├── 2.31.0
 ├── 2.32.0
 └── 2.33.0
```

---

# 14. Dependency Model

## Dependencies

Represents:

```text
PackageVersion → Package
```

Example:

```text
FastAPI 0.115
        ↓
Pydantic >=2.0
```

Fields:

```text
dependency_id
source_package_version_id
target_package_id
version_constraint
dependency_type
```

---

## ProjectDependencies

Represents packages actually used by a project.

```text
project_dependency_id
project_id
package_version_id
dependency_type
source
scan_id
```

`dependency_type`:

```text
DIRECT
TRANSITIVE
```

---

# 15. Vulnerability Model

## Vulnerability

```text
vulnerability_id
source
source_identifier
cve_id
title
description
severity
published_at
updated_at
```

## VulnerabilityAffectedRange

```text
affected_range_id
vulnerability_id
package_id
affected_from
affected_until
fixed_version
```

This is important because vulnerabilities usually affect **version ranges**, not one exact version.

Example:

```text
Package X

Affected:
>= 2.0.0
< 2.5.0

Fixed:
2.5.0
```

---

# 16. Version Matching

Suppose:

```text
Project A
uses Package X 2.4.0
```

Vulnerability:

```text
Affected:
>=2.0.0
<2.5.0

Fixed:
2.5.0
```

The system determines:

```text
2.4.0 ∈ affected range
```

Therefore:

```text
Project A = AFFECTED
```

This is deterministic database/security logic.

---

# 17. Security Alerts

A `SecurityAlert` is generated when a vulnerability matches a project's dependency.

Suggested fields:

```text
alert_id
project_id
vulnerability_id
package_version_id
severity
status
first_seen
last_seen
created_at
resolved_at
```

Possible status:

```text
OPEN
ACKNOWLEDGED
RESOLVED
IGNORED
```

---

# 18. Automatic Vulnerability Synchronization

The system should continuously update itself.

Recommended flow:

```text
                 Scheduler
                    ↓
             Vulnerability Sync
                    ↓
          ┌─────────┴─────────┐
          ▼                   ▼
         OSV          GitHub Advisory DB
          │                   │
          └─────────┬─────────┘
                    ▼
               Deduplication
                    ↓
                Validation
                    ↓
             MongoDB Raw Data
                    ↓
              PostgreSQL
                    ↓
          Version-Range Matching
                    ↓
          Affected Project Search
                    ↓
            Security Alerts
                    ↓
            Risk Assessment
                    ↓
            Recommendations
                    ↓
              Notifications
```

---

# 19. Synchronization Strategy

Implement a background synchronization service.

Possible schedule:

```text
Daily
```

or, if resources permit:

```text
Every 6 hours
```

Also provide:

```text
Admin → Sync Now
```

Every synchronization run should create a `SyncJob`.

Example:

```text
SyncJob
-------
source: OSV
started_at
completed_at
status
records_processed
records_added
records_updated
records_failed
error_summary
```

---

# 20. What Happens When a New Vulnerability Appears?

Example:

Yesterday:

```text
Project A
 └── requests 2.31.0
```

Today:

```text
New Advisory

requests >=2.0.0 AND <2.32.0
Fixed = 2.32.0
Severity = HIGH
```

The system:

```text
New advisory
    ↓
Store raw advisory
    ↓
Create/update vulnerability
    ↓
Resolve affected version range
    ↓
Search project dependencies
    ↓
Project A matched
    ↓
Create SecurityAlert
    ↓
Calculate risk
    ↓
Generate recommendation
    ↓
Notify user
```

The user does **not** need to manually rescan every project.

---

# 21. User Notification

Example:

> **New High-Severity Vulnerability Detected**
>
> Your project `CampusPool` uses `requests 2.31.0`.
>
> This version falls within the affected range of `GHSA-XXXX`.
>
> **Fixed version:** 2.32.0
>
> **Recommended action:** Upgrade to 2.32.0 or later.
>
> **Dependency path:**  
> CampusPool → requests 2.31.0
>
> [View Vulnerability] [View Recommendation]

---

# 22. Vulnerability vs Security Alert vs Incident

This distinction must remain throughout implementation.

```text
Vulnerability
     ↓
Package/version is affected
     ↓
Security Alert
     ↓
Project owner is notified
     ↓
User investigates
     ↓
(Optional)
Incident Report
```

A vulnerability does not automatically mean that an actual incident occurred.

---

# 23. User-Reported Incident System

Users can report something they are actually experiencing.

Example:

> "After deployment, our application started crashing after requests began returning malformed responses."

The user selects:

```text
Report Incident
```

and enters:

```text
Title
Description
Project
Package
Related Vulnerability (optional)
Observed Time
Severity
Evidence
```

---

# 24. Incident Lifecycle

```text
REPORTED
    ↓
UNDER_INVESTIGATION
    ↓
CONFIRMED
    ↓
MITIGATED
    ↓
RESOLVED
```

Alternative:

```text
REPORTED
    ↓
DISMISSED
```

---

# 25. Incident Table

```text
incident_id
project_id
reported_by
vulnerability_id nullable
package_version_id nullable
title
description
severity
status
reported_at
resolved_at
```

Incident evidence:

```text
IncidentEvidence
----------------
evidence_id
incident_id
evidence_type
metadata/location
created_at
```

---

# 26. Dependency Graph

The dependency structure should be treated as a graph.

Example:

```text
Project A
│
├── Library X
│      │
│      └── Library Y
│             │
│             └── Package Z ← Vulnerable
│
└── Library W
```

The system should answer:

- Which projects depend on Z?
- Is Z direct or transitive?
- Which package introduces Z?
- What is the dependency path?
- What is the dependency depth?
- What is the blast radius?
- Which projects are affected?

---

# 27. Recursive SQL

PostgreSQL recursive CTEs should be used to traverse dependency chains.

Conceptually:

```sql
WITH RECURSIVE dependency_tree AS (
    ...
)
SELECT ...
```

Use cases:

- Find all transitive dependencies.
- Find all projects affected by a package.
- Calculate dependency depth.
- Find paths to vulnerable packages.
- Analyse dependency blast radius.

This is one of the strongest DBMS-specific features of the project.

---

# 28. Recommendation Engine

The recommendation system should not simply generate generic text.

Architecture:

```text
Vulnerability
      ↓
Version Matching
      ↓
Affected Project
      ↓
Dependency Graph Analysis
      ↓
Risk Assessment
      ↓
Recommendation Rules
      ↓
Actionable Recommendation
```

---

# 29. Deterministic Recommendation Logic

Security facts should come from verified data.

Example:

```text
Current version:
requests 2.31.0

Affected:
>=2.0.0 <2.32.0

Fixed:
2.32.0
```

Recommendation:

```text
UPGRADE

requests:
2.31.0 → 2.32.0+
```

Reason:

> Current version falls within the affected range and a known fixed version is available.

ML should not invent the fixed version.

---

# 30. Recommendation Types

Initial implementation:

### `UPGRADE`

Upgrade the vulnerable package.

### `UPGRADE_PARENT`

Upgrade a parent package to resolve a transitive vulnerable dependency.

### `REMOVE`

Remove an unnecessary vulnerable dependency where feasible.

### `PIN_VERSION`

Pin to a known safe version where appropriate.

### `CONFIGURATION_MITIGATION`

Apply a documented mitigation/workaround when provided by the advisory.

---

# 31. Direct Dependency Recommendation

Example:

```text
Project
  ↓
requests 2.31.0 ← vulnerable
```

Recommendation:

> Upgrade requests from 2.31.0 to 2.32.0 or later.

---

# 32. Transitive Dependency Recommendation

Example:

```text
Project
   ↓
Library A 4.0
   ↓
Library B 2.1 ← vulnerable
```

If B is introduced by A:

> Upgrade Library A to a compatible version that resolves Library B to a fixed version.

The recommendation engine should therefore understand the dependency graph.

---

# 33. Dependency Conflict Detection

Example:

```text
Library A requires:

B < 2.32

But vulnerability is fixed only in:

B >= 2.32
```

The system should **not blindly recommend upgrading B**.

Instead:

```text
Dependency Conflict
       ↓
Identify constraining dependency
       ↓
Recommend upgrading/replacing A
       ↓
Re-resolve dependency graph
```

This makes recommendations dependency-aware.

---

# 34. Recommendation Database Table

```text
Recommendation
--------------
recommendation_id
project_id
package_id
vulnerability_id
current_version
target_version
recommendation_type
reason
priority
risk_score
status
created_at
```

For transitive recommendations:

```text
parent_package_id
```

can also be stored.

---

# 35. AIML Architecture

The project has two core AIML components.

```text
                    AIML
                     │
          ┌──────────┴──────────┐
          │                     │
         NLP                  ML
          │                     │
          ▼                     ▼
Dependency Extraction     Risk Classification
Vulnerability             Low / Medium / High
Classification
```

---

# 36. AIML Component 1 — NLP Dependency Extraction

Input:

> "I built a FastAPI backend using requests 2.31, Pydantic 2.9 and PyMongo 4.8."

Output:

```text
FastAPI
requests 2.31
Pydantic 2.9
PyMongo 4.8
```

Recommended implementation:

### Baseline

- Text preprocessing
- Tokenization
- Regex/version pattern detection
- Package-name normalization

### ML/NLP extension

- spaCy NER/custom entity recognition
- Transformer-based model if sufficient data is available

The user confirms extracted dependencies before storage.

---

# 37. AIML Component 2 — Vulnerability Classification

Input:

```text
Security advisory description
```

Example:

> "A remote attacker can execute arbitrary code through malformed input."

Output:

```text
Category:
Remote Code Execution
```

Potential classes:

```text
RCE
Injection
Authentication
Authorization
Data Exposure
Denial of Service
Memory Safety
Other
```

---

# 38. Vulnerability Classification Technique

Recommended progression:

### Baseline

```text
TF-IDF
  +
Logistic Regression
```

### Comparison

```text
Linear SVM
```

### Optional

```text
Transformer embeddings/classifier
```

Evaluation:

- Accuracy
- Precision
- Recall
- F1-score
- Confusion matrix

Do not claim performance values until experiments are completed.

---

# 39. AIML Component 3 — Dependency Risk Prediction

This is the main supervised ML component.

## Task

Predict:

```text
LOW
MEDIUM
HIGH
```

for a package/project dependency.

---

# 40. Supervised ML Technique

Recommended primary model:

## Random Forest Classifier

Baseline:

## Logistic Regression

Optional comparison:

## Gradient Boosting / XGBoost

The final selected model should be determined by experimental results rather than assumed in advance.

---

# 41. Risk Model Features

Possible features:

```text
historical_vulnerability_count
maximum_vulnerability_severity
average_vulnerability_severity
dependency_depth
number_of_dependents
number_of_dependencies
package_age
days_since_last_release
release_frequency
maintainer_count
direct_or_transitive
exploitability_indicators
```

---

# 42. ML Pipeline

```text
PostgreSQL
    ↓
Package + Dependency + Vulnerability Data
    ↓
Feature Engineering
    ↓
Training Dataset
    ↓
Train/Test Split
    ↓
Baseline Model
    ↓
Random Forest
    ↓
Model Comparison
    ↓
Evaluation
    ↓
Selected Model
    ↓
FastAPI Inference
    ↓
Risk Prediction
```

---

# 43. ML Evaluation

For classification:

- Precision
- Recall
- F1-score
- Confusion Matrix
- ROC-AUC where appropriate
- Calibration if probabilities are exposed

Example reporting format:

```text
Model              F1
----------------------
Logistic Regression X.XX
Random Forest       X.XX
Gradient Boosting  X.XX
```

The values must come from actual experiments.

---

# 44. Critical AIML Design Principle

The ML model should **not** determine whether a vulnerability exists.

### Deterministic layer

Determines:

- Vulnerability identifier
- Affected package
- Affected version range
- Fixed version
- Whether project is affected

### ML layer

Determines:

- Risk classification
- Risk prioritization
- Vulnerability text classification

### Recommendation layer

Converts verified security facts + risk assessment into an action.

```text
Verified Security Facts
          +
Dependency Graph
          +
ML Risk
          ↓
Recommendation Engine
```

---

# 45. Is RAG Required?

## No — RAG is optional.

The core AIML project can be completed using:

- NLP
- Supervised classification
- Feature engineering
- Random Forest
- Model evaluation

RAG should not be added simply to say that the project uses generative AI.

---

# 46. Optional RAG Extension

If time permits, add an AI security assistant.

User asks:

> "Why is Package X risky in my project?"

RAG pipeline:

```text
User Question
      ↓
Embedding
      ↓
Retrieve Relevant Records
      ↓
Advisory
Dependency Path
Fixed Version
Project Information
      ↓
LLM
      ↓
Grounded Explanation
```

The LLM should only explain retrieved evidence.

It should not invent:

- CVEs
- affected versions
- fixed versions
- vulnerabilities
- remediation steps

---

# 47. Optional RAG Stack

Possible:

```text
sentence-transformers
        +
MongoDB Atlas Vector Search
        +
LLM
```

or a local vector index.

RAG remains a **stretch goal**.

The core graded AIML contribution should remain supervised ML + NLP.

---

# 48. User Dashboard

Suggested screens:

```text
Login
Register
Dashboard
Add Project
GitHub Import
Manual Project Description
Project Details
Dependency Graph
Vulnerabilities
Security Alerts
Recommendations
Incident Reports
Scan History
Profile
```

---

# 49. User Dashboard Example

```text
My Projects
------------------------------------------------

CampusPool
Dependencies: 47
Vulnerabilities: 3
High Risk: 2

Risk: HIGH

[View Project]
```

Project page:

```text
CampusPool
--------------------------------
Dependencies       47
Vulnerabilities     3
Open Alerts         2
Risk                HIGH

[Dependency Graph]
[Alerts]
[Recommendations]
[Incidents]
[Scan History]
```

---

# 50. Admin Dashboard

```text
Platform Overview

Users                  XXX
Projects               XXX
Packages               XXX
Dependencies           XXX
Vulnerabilities        XXX
Open Security Alerts   XXX
Open Incidents         XXX
```

Additional sections:

- Vulnerability management
- Package/version mappings
- Sync jobs
- Ingestion failures
- Platform-wide recommendations
- Incident management
- Audit logs
- Analytics

---

# 51. Audit Logging

Important administrative/data-changing actions should be logged.

```text
AuditLog
--------
audit_id
actor_id
action
entity_type
entity_id
timestamp
metadata
```

Examples:

```text
ADMIN_UPDATED_VULNERABILITY
ADMIN_TRIGGERED_SYNC
USER_CREATED_PROJECT
USER_REPORTED_INCIDENT
USER_RESOLVED_ALERT
```

---

# 52. Dependency Scan History

Every scan should be recorded.

```text
DependencyScan
--------------
scan_id
project_id
repository_commit
timestamp
status
dependency_count
vulnerability_count
```

Example:

```text
Scan 1
47 dependencies
3 vulnerabilities

Scan 2
49 dependencies
2 vulnerabilities

Scan 3
52 dependencies
5 vulnerabilities
```

This enables historical analysis.

---

# 53. Complete End-to-End Example

Suppose a user registers:

```text
Project:
CampusPool
```

GitHub repository contains:

```text
requirements.txt

fastapi==0.115
pydantic==2.9
requests==2.31
```

---

## Step 1 — GitHub Scan

Parser extracts:

```text
FastAPI 0.115
Pydantic 2.9
requests 2.31
```

Raw manifest → MongoDB.

Structured dependencies → PostgreSQL.

---

## Step 2 — Dependency Resolution

The graph becomes:

```text
CampusPool
├── FastAPI 0.115
├── Pydantic 2.9
└── requests 2.31
```

---

## Step 3 — Vulnerability Synchronization

New advisory:

```text
requests

Affected:
>=2.0.0 <2.32.0

Fixed:
2.32.0

Severity:
HIGH
```

---

## Step 4 — Matching

Database checks:

```text
requests 2.31
```

against:

```text
>=2.0 AND <2.32
```

Result:

```text
AFFECTED
```

---

## Step 5 — Security Alert

System creates:

```text
ALERT-1024

Project:
CampusPool

Package:
requests 2.31

Severity:
HIGH
```

User is notified.

---

## Step 6 — Risk Model

Features:

```text
severity = HIGH
historical_vulnerabilities = ...
dependency_depth = ...
dependents = ...
release_age = ...
```

Random Forest predicts:

```text
Risk = HIGH
```

---

## Step 7 — Recommendation

Recommendation engine sees:

```text
Current = 2.31
Fixed = 2.32
```

Generates:

> Upgrade `requests` from `2.31` to `2.32` or later.

---

## Step 8 — User Incident

If the user is actually experiencing a problem:

```text
Report Incident
```

They enter:

> "Application began failing after deployment."

The incident is linked to:

```text
CampusPool
requests 2.31
ALERT-1024
```

---

# 54. New Vulnerability Across Multiple Users

This is one of the most important demonstrations.

Suppose:

```text
User A
Project A
 └── Package X 2.1

User B
Project B
 └── Package X 2.1

User C
Project C
 └── Package X 2.5
```

New vulnerability:

```text
Package X <2.3 affected
```

System automatically finds:

```text
Project A → affected
Project B → affected
Project C → safe
```

Therefore:

```text
User A → Alert
User B → Alert
User C → No alert
```

The alert is **project-specific**, even though the vulnerability is global.

---

# 55. Recommendation Priority

The system can prioritize recommendations using:

```text
Vulnerability Severity
        +
Exploitability
        +
Project Exposure
        +
Dependency Depth
        +
Historical Risk
        +
ML Risk Score
```

The final priority can be:

```text
CRITICAL
HIGH
MEDIUM
LOW
```

The exact scoring policy should be documented and tested.

---

# 56. DBMS-Specific Features to Demonstrate

To make the project strong for DBMS, implement:

## ER Modelling

At least 5–6 meaningful entities; target roughly 12–16 core entities.

## Normalization

Normalize the relational schema to appropriate normal forms, generally 3NF where applicable.

## Constraints

- Primary keys
- Foreign keys
- Unique constraints
- Check constraints
- NOT NULL

## Transactions

Dependency scan/update operations should be atomic.

## Indexing

Important indexes:

```text
Packages(name, ecosystem)
PackageVersions(package_id, version)
Dependencies(source_package_version_id)
Dependencies(target_package_id)
Vulnerabilities(source, source_identifier)
SecurityAlerts(project_id, status)
```

## Recursive SQL

Dependency traversal.

## Views

Examples:

```text
project_vulnerability_summary
package_risk_summary
open_security_alerts
```

## Triggers

Potential examples:

- Update project alert counters.
- Record audit information.
- Maintain timestamps.

Use triggers only where they make architectural sense.

---

# 57. DBMS Performance Evaluation

Benchmark actual performance.

Experiments:

### 1. Index vs No Index

Measure:

```text
Package lookup
Vulnerability lookup
Alert lookup
```

### 2. Recursive Dependency Traversal

Measure:

```text
Depth 2
Depth 5
Depth 10
```

### 3. Vulnerability Impact Analysis

Measure as project/dependency count grows.

### 4. Query Optimization

Use:

```sql
EXPLAIN ANALYZE
```

### 5. Alert Generation

Measure:

```text
Number of affected projects
Processing time
```

Do not invent improvement percentages. Report actual benchmark results.

---

# 58. AIML Evaluation

## NLP

Measure:

- Package extraction precision
- Package extraction recall
- Version extraction accuracy
- Vulnerability classification F1

## Risk Model

Measure:

- Precision
- Recall
- F1
- Confusion matrix
- ROC-AUC where appropriate
- Calibration

Compare:

```text
Logistic Regression
Random Forest
Gradient Boosting
```

---

# 59. Testing Strategy

## Backend

- Unit tests
- API tests
- Database integration tests
- Vulnerability matching tests
- Recommendation tests

## AIML

- Dataset validation
- Train/test separation
- Model evaluation
- Edge-case testing

## Frontend

Use Playwright for:

- Registration
- Login
- GitHub import flow
- Manual project creation
- Dependency visualization
- Alert display
- Recommendation display
- Incident reporting
- Admin workflows

---

# 60. Security Requirements

Implement:

- Password hashing
- Authentication
- Role-based authorization
- Project ownership checks
- Admin-only APIs
- Input validation
- Secure GitHub OAuth handling
- No secrets in logs
- Audit logging
- Secure database credentials
- Environment variables for secrets

---

# 61. Suggested API Structure

## Authentication

```text
POST /auth/register
POST /auth/login
GET  /auth/me
```

## Projects

```text
POST /projects
GET  /projects
GET  /projects/{id}
DELETE /projects/{id}
```

## GitHub

```text
GET /github/repositories
POST /github/projects/import
POST /projects/{id}/scan
```

## Dependencies

```text
GET /projects/{id}/dependencies
GET /projects/{id}/dependency-graph
GET /projects/{id}/scan-history
```

## Vulnerabilities

```text
GET /vulnerabilities
GET /projects/{id}/vulnerabilities
GET /packages/{id}/vulnerabilities
```

## Alerts

```text
GET /projects/{id}/alerts
PATCH /alerts/{id}
```

## Recommendations

```text
GET /projects/{id}/recommendations
PATCH /recommendations/{id}
```

## Incidents

```text
POST /projects/{id}/incidents
GET /projects/{id}/incidents
GET /incidents/{id}
PATCH /incidents/{id}
```

## Admin

```text
GET /admin/users
GET /admin/projects
GET /admin/vulnerabilities
GET /admin/sync-jobs
POST /admin/sync
GET /admin/incidents
GET /admin/analytics
```

---

# 62. Repository Structure

Recommended:

```text
software-dependency-archaeology/
│
├── frontend/
│   ├── src/
│   ├── components/
│   ├── pages/
│   └── tests/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── ingestion/
│   │   ├── vulnerability/
│   │   ├── recommendation/
│   │   ├── graph/
│   │   ├── aiml/
│   │   ├── db/
│   │   └── utils/
│   │
│   └── tests/
│
├── ml/
│   ├── datasets/
│   ├── notebooks/
│   ├── preprocessing/
│   ├── training/
│   ├── evaluation/
│   └── models/
│
├── ingestion/
│   ├── github/
│   ├── osv/
│   └── advisories/
│
├── database/
│   ├── migrations/
│   ├── seed/
│   ├── schema/
│   └── queries/
│
├── docs/
│   ├── architecture/
│   ├── er-diagram/
│   ├── api/
│   └── experiments/
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

# 63. Development Phases

The project should be developed in clearly defined phases.

---

# PHASE 0 — Requirements & Architecture

## Goal

Freeze the project requirements before coding.

## Tasks

- Finalize user/admin roles.
- Finalize GitHub/manual project input.
- Define vulnerability/alert/incident distinction.
- Define supported ecosystems.
- Design overall architecture.
- Define PostgreSQL/MongoDB boundary.
- Design ER diagram.
- Define API conventions.
- Define AIML objectives.
- Define evaluation metrics.

## Deliverables

```text
Requirements Document
ER Diagram
System Architecture
API Contract
Database Design
AIML Plan
```

## Definition of Done

The team can explain:

```text
What data exists?
Where is it stored?
How does it enter the system?
How does a vulnerability become an alert?
How does an alert become an incident?
Where does AIML operate?
```

---

# PHASE 1 — Database Foundation

## Goal

Implement the core DBMS architecture.

## PostgreSQL

Create:

```text
Users
Roles
Projects
Repositories
Packages
PackageVersions
Dependencies
ProjectDependencies
Vulnerabilities
VulnerabilityAffectedRanges
SecurityAlerts
Recommendations
Incidents
IncidentEvidence
DependencyScans
SyncJobs
AuditLogs
```

## MongoDB

Create:

```text
security_advisories
repository_snapshots
package_manifests
nlp_documents
scan_events
ml_predictions
```

## Implement

- Foreign keys
- Unique constraints
- Check constraints
- Indexes
- Transactions
- Initial views
- Seed data

## Deliverables

- Running PostgreSQL
- Running MongoDB
- Migrations
- Seed scripts
- ER diagram
- Database documentation

## Definition of Done

A clean deployment can initialize both databases from scratch.

---

# PHASE 2 — Authentication & User/Admin RBAC

## Goal

Build secure account management and role separation.

## Implement

- Registration
- Login
- Password hashing
- JWT/session authentication
- User role
- Admin role
- Authorization middleware
- Project ownership checks

## Test

User:

```text
Can access own project
Cannot access another user's project
Cannot access admin endpoints
```

Admin:

```text
Can access platform-wide data
```

## Definition of Done

Role-based access works across backend APIs and frontend routes.

---

# PHASE 3 — Project Registration & GitHub Integration

## Goal

Allow users to register projects through GitHub.

## Tasks

- GitHub authentication/integration.
- Repository listing.
- Repository selection.
- Branch selection.
- Manifest detection.
- File retrieval.
- Dependency parsing.
- Version extraction.
- Lock-file handling.
- Raw snapshot storage.

## Initial support

Python:

```text
requirements.txt
pyproject.toml
Pipfile
poetry.lock
```

JavaScript:

```text
package.json
package-lock.json
```

## Deliverable

A user selects a repository and receives:

```text
Project
Dependencies
Versions
Dependency relationships
Scan record
```

---

# PHASE 4 — Manual Project Description + NLP

## Goal

Allow projects to be created using natural language.

## Example

Input:

> "My application uses FastAPI 0.115, requests 2.31 and Pydantic 2.9."

Output:

```text
FastAPI 0.115
requests 2.31
Pydantic 2.9
```

## Tasks

- Text preprocessing.
- Package recognition.
- Version extraction.
- Package normalization.
- Confidence/uncertainty handling.
- User confirmation UI.
- Persistence.

## AIML Deliverable

A measurable package/version extraction pipeline.

---

# PHASE 5 — Vulnerability Intelligence & Synchronization

## Goal

Build the continuously updating vulnerability system.

## Tasks

- Integrate OSV.
- Integrate GitHub Advisory data where appropriate.
- Fetch advisories.
- Store raw JSON in MongoDB.
- Normalize vulnerabilities.
- Deduplicate source identifiers.
- Store affected ranges.
- Store fixed versions.
- Match package/version data.
- Create/update vulnerability records.

## Background Job

Implement:

```text
Scheduled Sync
```

and:

```text
Admin → Sync Now
```

## Deliverable

A newly ingested vulnerability can automatically update the internal database.

---

# PHASE 6 — Dependency Graph & Impact Analysis

## Goal

Determine exactly which projects are affected.

## Tasks

- Build dependency relationships.
- Direct/transitive classification.
- Recursive SQL queries.
- Dependency depth.
- Dependency path.
- Blast-radius calculation.
- Vulnerability matching.
- Affected project discovery.

## Example

```text
Project A
 ↓
X
 ↓
Y
 ↓
Z ← vulnerable
```

System returns:

```text
Affected Project:
A

Dependency Path:
A → X → Y → Z

Depth:
3

Dependency Type:
Transitive
```

## Definition of Done

A newly added vulnerability can automatically identify every registered affected project.

---

# PHASE 7 — Security Alerts & Notifications

## Goal

Turn vulnerability matches into user-specific alerts.

## Tasks

- Create SecurityAlert.
- Deduplicate repeated alerts.
- Track status.
- Track first/last seen.
- Notify affected users.
- Add alert dashboard.
- Add alert resolution/ignore flow.

## Example

```text
New vulnerability
       ↓
Project A affected
       ↓
ALERT-1024
       ↓
User A notified
```

---

# PHASE 8 — Recommendation Engine

## Goal

Generate actionable remediation recommendations.

## Tasks

### Deterministic rules

- Compare current version to affected range.
- Identify fixed version.
- Determine direct/transitive status.
- Find parent dependency.
- Check dependency constraints.
- Identify upgrade path.

### Recommendation types

```text
UPGRADE
UPGRADE_PARENT
REMOVE
PIN_VERSION
CONFIGURATION_MITIGATION
```

### Conflict detection

Example:

```text
A requires B <2.32
B fixed in >=2.32
```

Generate:

```text
Upgrade/replace A
```

rather than incorrectly telling the user to upgrade B.

## Definition of Done

Every generated recommendation contains evidence:

```text
Current version
Affected range
Fixed version
Vulnerability ID
Dependency path
Reason
Priority
```

---

# PHASE 9 — Supervised ML Risk Model

## Goal

Predict/prioritize dependency risk.

## Model

Primary:

```text
Random Forest Classifier
```

Baseline:

```text
Logistic Regression
```

Optional:

```text
Gradient Boosting / XGBoost
```

## Features

```text
vulnerability_count
severity_statistics
dependency_depth
dependent_count
dependency_count
package_age
release_recency
release_frequency
maintainer_count
direct_or_transitive
exploitability_features
```

## Output

```text
LOW
MEDIUM
HIGH
```

or:

```text
Risk probability + category
```

## Evaluation

- Precision
- Recall
- F1
- Confusion matrix
- ROC-AUC where appropriate
- Calibration

## Definition of Done

The model can be trained, evaluated and called from the backend.

---

# PHASE 10 — Vulnerability NLP Classification

## Goal

Classify advisory descriptions.

## Baseline

```text
TF-IDF
+
Logistic Regression
```

## Comparison

```text
Linear SVM
```

## Optional

```text
Transformer
```

## Classes

```text
RCE
Injection
Authentication
Authorization
Data Exposure
DoS
Memory Safety
Other
```

## Definition of Done

Model evaluation report exists with actual measured metrics.

---

# PHASE 11 — Incident Reporting & Tracking

## Goal

Allow users to report actual problems.

## Tasks

- Report incident.
- Link to project.
- Link to package.
- Link to vulnerability/alert.
- Add description.
- Add evidence.
- Track status.
- Allow admin review.

## Workflow

```text
Security Alert
      ↓
User investigates
      ↓
Actual problem?
      ↓
YES
      ↓
Incident
      ↓
Investigation
      ↓
Mitigation
      ↓
Resolution
```

---

# PHASE 12 — User Dashboard

## Goal

Build complete user-facing experience.

## Screens

```text
Login
Register
Dashboard
Add Project
GitHub Import
Manual Description
Project Details
Dependency Graph
Vulnerabilities
Security Alerts
Recommendations
Incidents
Scan History
```

## Dependency Graph

Use:

```text
React Flow
```

to visualize:

```text
Project
 ↓
A
 ↓
B
 ↓
C ← Vulnerable
```

---

# PHASE 13 — Admin Dashboard

## Goal

Provide platform-wide intelligence.

## Dashboard

```text
Users
Projects
Packages
Dependencies
Vulnerabilities
Open Alerts
Open Incidents
High-Risk Projects
```

## Admin modules

- Vulnerability management
- Package mapping
- Synchronization
- Failed ingestion
- Recommendations
- Incident management
- Audit logs
- Analytics

---

# PHASE 14 — Optional RAG Assistant

## Goal

Provide grounded natural-language explanations.

Example:

> "Why is Package X risky?"

RAG retrieves:

```text
Relevant advisory
Affected range
Fixed version
Dependency path
Risk features
Recommendation
```

Then an LLM produces an explanation.

## Important

RAG is optional.

It should not replace:

```text
Database logic
Version matching
Supervised ML
Recommendation rules
```

The RAG assistant should only explain retrieved evidence.

---

# PHASE 15 — Testing & Security

## Backend Testing

- Unit tests
- Integration tests
- API tests
- Database tests
- Vulnerability matching tests
- Recommendation tests

## Frontend

Use Playwright:

- Login
- Project creation
- GitHub import
- Alert viewing
- Recommendation viewing
- Incident creation
- Admin workflows

## Security

Test:

- Authentication
- Authorization
- Input validation
- User data isolation
- Admin endpoint protection
- Token handling
- Secret management
- Audit logs

---

# PHASE 16 — Performance & DBMS Evaluation

## Goal

Produce measurable DBMS results.

## Experiment 1

Indexed vs non-indexed queries.

## Experiment 2

Recursive dependency traversal.

## Experiment 3

Vulnerability impact analysis.

## Experiment 4

Alert generation.

## Experiment 5

Query plans.

Use:

```sql
EXPLAIN ANALYZE
```

## Dataset scaling

Test increasing data sizes.

For example:

```text
10K dependencies
50K dependencies
100K dependencies
500K dependencies
```

The exact sizes can be decided based on hardware.

## Report

Measure:

```text
Query latency
Insert throughput
Dependency traversal time
Vulnerability matching time
Alert generation time
```

Never invent performance improvements.

---

# PHASE 17 — Final Integration

## Complete Flow

```text
USER
  ↓
Register
  ↓
Add Project
  ↓
GitHub / Manual Description
  ↓
Dependency Extraction
  ↓
PostgreSQL + MongoDB
  ↓
Dependency Graph
  ↓
Vulnerability Synchronization
  ↓
Version Matching
  ↓
Affected Project
  ↓
Security Alert
  ↓
ML Risk Assessment
  ↓
Recommendation Engine
  ↓
User Notification
  ↓
(Optional)
Incident Report
  ↓
Admin Review
```

---

# 18. Final Demonstration Scenario

This should be the main project demo.

## Step 1

User imports:

```text
CampusPool
```

## Step 2

System finds:

```text
requests 2.31
FastAPI 0.115
Pydantic 2.9
```

## Step 3

A new vulnerability is synchronized:

```text
requests <2.32
Fixed: 2.32
```

## Step 4

System automatically identifies:

```text
CampusPool → requests 2.31
```

## Step 5

Security alert:

```text
HIGH
```

## Step 6

ML:

```text
Risk = HIGH
```

## Step 7

Recommendation:

```text
Upgrade requests:
2.31 → 2.32+
```

## Step 8

User clicks:

```text
Report Incident
```

if they are actually experiencing a related issue.

## Step 9

Admin sees:

```text
Package:
requests

Affected Projects:
Project A
Project B
Project D

Open Alerts:
3

Open Incidents:
1
```

---

# 19. Project Success Criteria

The project is complete when:

### Database

- [ ] PostgreSQL schema implemented.
- [ ] MongoDB collections implemented.
- [ ] Normalization documented.
- [ ] 5–6+ meaningful entities exist.
- [ ] Constraints implemented.
- [ ] Indexing implemented.
- [ ] Recursive SQL implemented.
- [ ] Query optimization measured.

### User System

- [ ] Registration works.
- [ ] Login works.
- [ ] User/Admin roles work.
- [ ] Project ownership is enforced.

### GitHub

- [ ] Repository selection works.
- [ ] Manifest detection works.
- [ ] Dependency extraction works.
- [ ] Version extraction works.
- [ ] Dependency graph is generated.

### Manual NLP

- [ ] Project description accepted.
- [ ] Package extraction works.
- [ ] Version extraction works.
- [ ] User confirmation works.

### Vulnerability Intelligence

- [ ] External synchronization works.
- [ ] Vulnerability data stored.
- [ ] Version ranges stored.
- [ ] Fixed versions stored.
- [ ] Duplicate advisories handled.
- [ ] Affected projects detected automatically.

### Alerts

- [ ] Security alerts created automatically.
- [ ] User notifications work.
- [ ] Alert lifecycle implemented.

### Recommendations

- [ ] Direct upgrade recommendation.
- [ ] Transitive dependency recommendation.
- [ ] Dependency conflict detection.
- [ ] Recommendation evidence stored.
- [ ] Recommendation status tracked.

### AIML

- [ ] NLP component implemented.
- [ ] Vulnerability classifier evaluated.
- [ ] Random Forest risk model implemented.
- [ ] Baseline comparison performed.
- [ ] Metrics reported.

### Incidents

- [ ] User can report incident.
- [ ] Incident can link to alert/vulnerability.
- [ ] Incident lifecycle works.
- [ ] Admin can review incidents.

### Final

- [ ] User dashboard.
- [ ] Admin dashboard.
- [ ] Dependency graph.
- [ ] Tests.
- [ ] Performance benchmarks.
- [ ] Documentation.
- [ ] Final demo.

---

# 20. Recommended Development Order

Do **not** start with ML or frontend.

Recommended order:

```text
1. Requirements
      ↓
2. ER Diagram
      ↓
3. PostgreSQL + MongoDB
      ↓
4. Authentication
      ↓
5. GitHub Parser
      ↓
6. Dependency Graph
      ↓
7. Vulnerability Sync
      ↓
8. Alerts
      ↓
9. Recommendation Engine
      ↓
10. NLP
      ↓
11. Risk ML
      ↓
12. Incident System
      ↓
13. Frontend
      ↓
14. Admin Dashboard
      ↓
15. Testing
      ↓
16. Performance
      ↓
17. Optional RAG
```

---

# 21. What NOT to Add Initially

Avoid unnecessary technology sprawl.

Do not initially add:

- Neo4j
- Kafka
- Redis
- Kubernetes
- Microservices
- Multiple LLMs
- Fine-tuning large language models
- Every package ecosystem
- Real-time vulnerability streaming

The core stack is enough:

```text
Next.js
FastAPI
PostgreSQL
MongoDB
scikit-learn
spaCy
Docker
GitHub API
OSV
```

---

# 22. Resume-Worthy Final Description

After implementation, a suitable resume description would be:

> **Software Dependency Archaeology — AI-Powered Software Supply-Chain Intelligence Platform**
>
> Built a PostgreSQL–MongoDB platform for version-aware software dependency tracking and recursive vulnerability impact analysis; integrated GitHub repository parsing and continuous vulnerability synchronization, developed NLP-based dependency/advisory analysis and supervised ML-based dependency risk classification, and implemented evidence-backed remediation recommendations and incident tracking.

Once actual experiments are complete, add measured numbers:

```text
Processed X projects
Y packages
Z dependency relationships
A vulnerabilities
B alerts

Reduced query latency from X ms → Y ms
Achieved F1 = Z on vulnerability classification
```

Only use measured values.

---

# 23. Final Architecture Summary

```text
                         SOFTWARE DEPENDENCY ARCHAEOLOGY
                                      │
             ┌────────────────────────┼────────────────────────┐
             │                        │                        │
          USER INPUT              DATA SOURCES              ADMIN
             │                        │                        │
      ┌──────┴──────┐          ┌──────┴──────┐                │
      │             │          │             │                │
   GitHub       Natural       OSV       GitHub Advisory       │
   Import       Language        │             │                │
      │             │          └──────┬──────┘                │
      │             ▼                 ▼                       │
      │            NLP          Vulnerability Sync             │
      │             │                 │                       │
      └─────────────┴─────────┬───────┘                       │
                              ▼                               │
                       Dependency Engine                      │
                              │                               │
                  ┌───────────┴───────────┐                   │
                  ▼                       ▼                   │
             PostgreSQL                MongoDB                │
             Structured               Raw Data                │
                  │                       │                   │
                  └───────────┬───────────┘                   │
                              ▼                               │
                       Dependency Graph                       │
                              │                               │
                              ▼                               │
                    Vulnerability Matching                    │
                              │                               │
                              ▼                               │
                        Security Alert                        │
                              │                               │
                     ┌────────┴────────┐                      │
                     ▼                 ▼                      │
                Risk ML Model    Recommendation Engine        │
                     │                 │                      │
                     └────────┬────────┘                      │
                              ▼                               │
                       User Notification                       │
                              │                               │
                              ▼                               │
                      Optional Incident                       │
                              │                               │
                              └───────────────────────────────┘
```

---

# 24. Final Project Statement

> **Software Dependency Archaeology is an AI-powered software supply-chain intelligence platform that enables developers to register projects through GitHub or natural-language descriptions, constructs a version-aware dependency graph using SQL and NoSQL databases, continuously synchronizes vulnerability intelligence, automatically identifies affected projects, assesses dependency risk using supervised machine learning, generates evidence-backed remediation recommendations, and supports user-reported security incidents with platform-wide administrative monitoring.**

---

# 25. Final Recommended Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js + React + TypeScript |
| Styling | Tailwind CSS |
| Dependency Graph | React Flow |
| Backend | FastAPI + Python |
| Relational DB | PostgreSQL |
| NoSQL | MongoDB |
| ORM | SQLAlchemy |
| MongoDB Driver | PyMongo |
| Authentication | JWT / secure sessions |
| NLP | spaCy + scikit-learn |
| ML | Random Forest + Logistic Regression baseline |
| Optional ML | Gradient Boosting / XGBoost |
| Optional Transformer | Hugging Face |
| Optional RAG | sentence-transformers + vector search + LLM |
| Data Processing | pandas |
| External Vulnerability Data | OSV + GitHub Advisory Database |
| Repository Integration | GitHub API |
| Visualization | Recharts + React Flow |
| Testing | pytest + Playwright |
| API Testing | Postman |
| Deployment | Docker + Docker Compose |
| Version Control | Git + GitHub |

---

# 26. Final Academic Split

## DBMS Contribution

```text
Relational Modelling
+
Normalization
+
SQL
+
NoSQL
+
Transactions
+
Recursive Queries
+
Indexing
+
Query Optimization
+
Dependency Graph Storage
+
Vulnerability Impact Queries
```

## AIML Contribution

```text
NLP Dependency Extraction
+
Vulnerability Text Classification
+
Feature Engineering
+
Supervised Risk Classification
+
Random Forest
+
Model Comparison
+
Evaluation Metrics
```

## Integrated Contribution

```text
Database
      ↓
Dependency/Vulnerability Facts
      ↓
AIML Risk Assessment
      ↓
Recommendation Engine
      ↓
Security Alert / Remediation
      ↓
User Incident Reporting
```

This separation allows the same system to serve as a substantial **DBMS project and AIML project** without either subject becoming an artificial add-on.
