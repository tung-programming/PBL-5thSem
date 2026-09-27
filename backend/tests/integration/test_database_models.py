from sqlalchemy import create_engine, inspect

from app.models import Base


def test_model_metadata_covers_phase_one_relational_tables():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    tables = set(inspect(engine).get_table_names())
    expected = {
        "roles", "users", "projects", "repositories", "packages", "package_versions", "dependencies",
        "project_dependencies", "vulnerabilities", "vulnerability_affected_ranges", "vulnerability_references",
        "security_alerts", "recommendations", "incidents", "incident_evidence", "dependency_scans", "sync_jobs", "audit_logs",
    }
    assert expected <= tables
    engine.dispose()
