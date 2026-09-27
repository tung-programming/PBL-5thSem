-- Software Dependency Archaeology: PostgreSQL foundation
-- Apply with psql -v ON_ERROR_STOP=1 -f database/migrations/001_initial_schema.sql
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS schema_migrations (
  version TEXT PRIMARY KEY,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS roles (
  role_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL UNIQUE CHECK (name IN ('USER','ADMIN'))
);
CREATE TABLE IF NOT EXISTS users (
  user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  role_id UUID NOT NULL REFERENCES roles(role_id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users(email);
CREATE TABLE IF NOT EXISTS projects (
  project_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
  name TEXT NOT NULL, description TEXT,
  source_type TEXT NOT NULL CHECK (source_type IN ('GITHUB','MANUAL')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_projects_owner ON projects(owner_user_id);
CREATE INDEX IF NOT EXISTS ix_projects_source_type ON projects(source_type);
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END $$;
DROP TRIGGER IF EXISTS trg_projects_updated_at ON projects;
CREATE TRIGGER trg_projects_updated_at BEFORE UPDATE ON projects FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE IF NOT EXISTS repositories (
  repository_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  provider TEXT NOT NULL, repository_url TEXT NOT NULL, branch TEXT, commit_hash TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(project_id, provider, repository_url)
);
CREATE INDEX IF NOT EXISTS ix_repositories_project ON repositories(project_id);
CREATE TABLE IF NOT EXISTS packages (
  package_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name TEXT NOT NULL,
  ecosystem TEXT NOT NULL CHECK (ecosystem IN ('PyPI','npm','Maven','Go','Rust','Composer')),
  canonical_identifier TEXT NOT NULL UNIQUE,
  UNIQUE(ecosystem, name)
);
CREATE INDEX IF NOT EXISTS ix_packages_ecosystem_name ON packages(ecosystem,name);
CREATE TABLE IF NOT EXISTS package_versions (
  package_version_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  package_id UUID NOT NULL REFERENCES packages(package_id) ON DELETE RESTRICT,
  version TEXT NOT NULL, release_date TIMESTAMPTZ, deprecated BOOLEAN NOT NULL DEFAULT FALSE,
  UNIQUE(package_id,version)
);
CREATE INDEX IF NOT EXISTS ix_package_versions_package_version ON package_versions(package_id,version);
CREATE TABLE IF NOT EXISTS dependencies (
  dependency_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_package_version_id UUID NOT NULL REFERENCES package_versions(package_version_id) ON DELETE CASCADE,
  target_package_id UUID NOT NULL REFERENCES packages(package_id) ON DELETE RESTRICT,
  version_constraint TEXT NOT NULL, dependency_type TEXT NOT NULL CHECK(dependency_type IN ('RUNTIME','DEVELOPMENT','OPTIONAL')),
  UNIQUE(source_package_version_id,target_package_id,version_constraint,dependency_type)
);
CREATE INDEX IF NOT EXISTS ix_dependencies_source ON dependencies(source_package_version_id);
CREATE INDEX IF NOT EXISTS ix_dependencies_target ON dependencies(target_package_id);

CREATE TABLE IF NOT EXISTS dependency_scans (
  scan_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  repository_commit TEXT, timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','RUNNING','COMPLETED','FAILED')),
  dependency_count INTEGER NOT NULL DEFAULT 0 CHECK(dependency_count >= 0),
  vulnerability_count INTEGER NOT NULL DEFAULT 0 CHECK(vulnerability_count >= 0)
);
CREATE INDEX IF NOT EXISTS ix_dependency_scans_project_timestamp ON dependency_scans(project_id,timestamp DESC);
CREATE TABLE IF NOT EXISTS project_dependencies (
  project_dependency_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  package_version_id UUID NOT NULL REFERENCES package_versions(package_version_id) ON DELETE RESTRICT,
  dependency_type TEXT NOT NULL CHECK(dependency_type IN ('DIRECT','TRANSITIVE')),
  source TEXT NOT NULL CHECK(source IN ('GITHUB','MANUAL','LOCKFILE','MANIFEST','SCAN')),
  scan_id UUID REFERENCES dependency_scans(scan_id) ON DELETE CASCADE,
  UNIQUE NULLS NOT DISTINCT(project_id,package_version_id,scan_id)
);
CREATE INDEX IF NOT EXISTS ix_project_dependencies_project ON project_dependencies(project_id);
CREATE INDEX IF NOT EXISTS ix_project_dependencies_version ON project_dependencies(package_version_id);

CREATE TABLE IF NOT EXISTS vulnerabilities (
  vulnerability_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), source TEXT NOT NULL,
  source_identifier TEXT NOT NULL, cve_id TEXT, title TEXT NOT NULL, description TEXT,
  severity TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK(severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')),
  published_at TIMESTAMPTZ, updated_at TIMESTAMPTZ,
  UNIQUE(source,source_identifier)
);
CREATE INDEX IF NOT EXISTS ix_vulnerabilities_identifier ON vulnerabilities(source_identifier);
CREATE INDEX IF NOT EXISTS ix_vulnerabilities_cve ON vulnerabilities(cve_id);
CREATE INDEX IF NOT EXISTS ix_vulnerabilities_severity ON vulnerabilities(severity);
CREATE INDEX IF NOT EXISTS ix_vulnerabilities_published ON vulnerabilities(published_at);
CREATE TABLE IF NOT EXISTS vulnerability_affected_ranges (
  affected_range_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(vulnerability_id) ON DELETE CASCADE,
  package_id UUID NOT NULL REFERENCES packages(package_id) ON DELETE RESTRICT,
  affected_from TEXT, affected_until TEXT, fixed_version TEXT,
  range_type TEXT, raw_range JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_affected_ranges_vulnerability ON vulnerability_affected_ranges(vulnerability_id);
CREATE INDEX IF NOT EXISTS ix_affected_ranges_package ON vulnerability_affected_ranges(package_id);
CREATE TABLE IF NOT EXISTS vulnerability_references (
  reference_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(vulnerability_id) ON DELETE CASCADE,
  reference_type TEXT NOT NULL CHECK(reference_type IN ('ADVISORY','CVE','GHSA','NVD','PATCH','SOURCE')),
  url TEXT NOT NULL, description TEXT, UNIQUE(vulnerability_id,url)
);
CREATE TABLE IF NOT EXISTS security_alerts (
  alert_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  vulnerability_id UUID NOT NULL REFERENCES vulnerabilities(vulnerability_id) ON DELETE RESTRICT,
  package_version_id UUID NOT NULL REFERENCES package_versions(package_version_id) ON DELETE RESTRICT,
  severity TEXT NOT NULL CHECK(severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')),
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','ACKNOWLEDGED','RESOLVED','IGNORED')),
  first_seen TIMESTAMPTZ NOT NULL DEFAULT now(), last_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), resolved_at TIMESTAMPTZ,
  CHECK(resolved_at IS NULL OR status='RESOLVED')
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_security_alert ON security_alerts(project_id,vulnerability_id,package_version_id) WHERE status IN ('OPEN','ACKNOWLEDGED');
CREATE INDEX IF NOT EXISTS ix_security_alerts_project ON security_alerts(project_id);
CREATE INDEX IF NOT EXISTS ix_security_alerts_vulnerability ON security_alerts(vulnerability_id);
CREATE INDEX IF NOT EXISTS ix_security_alerts_version ON security_alerts(package_version_id);
CREATE INDEX IF NOT EXISTS ix_security_alerts_status ON security_alerts(status);
CREATE INDEX IF NOT EXISTS ix_security_alerts_severity ON security_alerts(severity);

CREATE TABLE IF NOT EXISTS recommendations (
  recommendation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  package_id UUID NOT NULL REFERENCES packages(package_id) ON DELETE RESTRICT,
  vulnerability_id UUID REFERENCES vulnerabilities(vulnerability_id) ON DELETE SET NULL,
  current_version TEXT NOT NULL, target_version TEXT,
  recommendation_type TEXT NOT NULL CHECK(recommendation_type IN ('UPGRADE','UPGRADE_PARENT','REMOVE','PIN_VERSION','CONFIGURATION_MITIGATION')),
  reason TEXT NOT NULL, priority TEXT NOT NULL CHECK(priority IN ('LOW','MEDIUM','HIGH','CRITICAL')),
  risk_score NUMERIC(5,4) CHECK(risk_score IS NULL OR risk_score BETWEEN 0 AND 1),
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','ACCEPTED','DISMISSED','COMPLETED')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_recommendations_project ON recommendations(project_id);
CREATE TABLE IF NOT EXISTS incidents (
  incident_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
  reported_by UUID NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
  vulnerability_id UUID REFERENCES vulnerabilities(vulnerability_id) ON DELETE SET NULL,
  package_version_id UUID REFERENCES package_versions(package_version_id) ON DELETE SET NULL,
  title TEXT NOT NULL, description TEXT NOT NULL,
  severity TEXT NOT NULL CHECK(severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')),
  status TEXT NOT NULL DEFAULT 'REPORTED' CHECK(status IN ('REPORTED','UNDER_INVESTIGATION','CONFIRMED','MITIGATED','RESOLVED','DISMISSED')),
  reported_at TIMESTAMPTZ NOT NULL DEFAULT now(), resolved_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_incidents_project ON incidents(project_id);
CREATE INDEX IF NOT EXISTS ix_incidents_status ON incidents(status);
CREATE TABLE IF NOT EXISTS incident_evidence (
  evidence_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_id UUID NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
  evidence_type TEXT NOT NULL CHECK(evidence_type IN ('LOG','SCREENSHOT','URL','FILE','DESCRIPTION','OTHER')),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS sync_jobs (
  sync_job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), source TEXT NOT NULL CHECK(source IN ('OSV','GITHUB_ADVISORY')),
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(), completed_at TIMESTAMPTZ,
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','RUNNING','COMPLETED','FAILED','PARTIAL')),
  records_processed INTEGER NOT NULL DEFAULT 0 CHECK(records_processed>=0), records_added INTEGER NOT NULL DEFAULT 0 CHECK(records_added>=0),
  records_updated INTEGER NOT NULL DEFAULT 0 CHECK(records_updated>=0), records_failed INTEGER NOT NULL DEFAULT 0 CHECK(records_failed>=0), error_summary TEXT
);
CREATE INDEX IF NOT EXISTS ix_sync_jobs_source_started ON sync_jobs(source,started_at DESC);
CREATE INDEX IF NOT EXISTS ix_sync_jobs_status ON sync_jobs(status);
CREATE TABLE IF NOT EXISTS audit_logs (
  audit_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), actor_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
  action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT,
  timestamp TIMESTAMPTZ NOT NULL DEFAULT now(), metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_actor_timestamp ON audit_logs(actor_id,timestamp DESC);

CREATE OR REPLACE VIEW project_dependency_summary AS
SELECT p.project_id,p.name AS project_name,pa.package_id,pa.name AS package_name,pa.ecosystem,pv.version,pd.dependency_type,pd.source,pd.scan_id
FROM project_dependencies pd JOIN projects p USING(project_id) JOIN package_versions pv USING(package_version_id) JOIN packages pa USING(package_id);
CREATE OR REPLACE VIEW project_alert_summary AS
SELECT a.alert_id,p.project_id,p.name AS project_name,v.vulnerability_id,v.source_identifier,v.title,pa.name AS package_name,pv.version,a.severity,a.status,a.first_seen,a.last_seen
FROM security_alerts a JOIN projects p USING(project_id) JOIN vulnerabilities v USING(vulnerability_id) JOIN package_versions pv USING(package_version_id) JOIN packages pa USING(package_id);
CREATE OR REPLACE VIEW vulnerability_package_summary AS
SELECT v.vulnerability_id,v.source_identifier,v.title,pa.package_id,pa.name AS package_name,pa.ecosystem,r.affected_from,r.affected_until,r.fixed_version,r.range_type,r.raw_range
FROM vulnerability_affected_ranges r JOIN vulnerabilities v USING(vulnerability_id) JOIN packages pa USING(package_id);

INSERT INTO schema_migrations(version) VALUES ('001_initial_schema') ON CONFLICT(version) DO NOTHING;

COMMIT;
