from uuid import UUID

from app.models import (Dependency, DependencyScan, Incident, Package, PackageVersion,
                        Project, ProjectDependency, Recommendation, SecurityAlert, User, Vulnerability)
from conftest import create_user


def test_repository_metadata_and_duplicate(client, database, auth_headers):
    project = client.post("/api/v1/projects", headers=auth_headers, json={"name": "Repo Project", "source_type": "GITHUB"}).json()
    payload = {"provider": "GitHub", "repository_url": "https://github.com/example/repo", "branch": "main", "commit_hash": "abc123"}
    created = client.post(f"/api/v1/projects/{project['project_id']}/repositories", headers=auth_headers, json=payload)
    assert created.status_code == 201
    repo_id = created.json()["repository_id"]
    assert client.get(f"/api/v1/projects/{project['project_id']}/repositories", headers=auth_headers).json()["total"] == 1
    assert client.get(f"/api/v1/repositories/{repo_id}", headers=auth_headers).status_code == 200
    other = create_user(database, "repo-other@example.com")
    login = client.post("/api/v1/auth/login", json={"email": other.email, "password": "long-test-password-123"})
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(f"/api/v1/repositories/{repo_id}", headers=other_headers).status_code == 403
    assert client.post(f"/api/v1/projects/{project['project_id']}/repositories", headers=auth_headers, json=payload).status_code == 409


def test_scans_and_dependency_endpoints(client, database, auth_headers):
    project_response = client.post("/api/v1/projects", headers=auth_headers, json={"name": "Scan Project"})
    project_id = UUID(project_response.json()["project_id"])
    created = client.post(f"/api/v1/projects/{project_id}/scans", headers=auth_headers, json={"repository_commit": "abc"})
    assert created.status_code == 201 and created.json()["status"] == "PENDING"
    scan_id = UUID(created.json()["scan_id"])
    assert client.get(f"/api/v1/projects/{project_id}/scans/{scan_id}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/v1/projects/{project_id}/scans", headers=auth_headers).json()["total"] == 1

    user = database.query(User).filter_by(email="test@example.com").one()
    package = Package(name="requests", ecosystem="PyPI", canonical_identifier="pkg:pypi/requests")
    database.add(package)
    database.flush()
    version = PackageVersion(package_id=package.package_id, version="2.31.0")
    database.add(version)
    database.flush()
    database.get(DependencyScan, scan_id).status = "COMPLETED"
    database.add(ProjectDependency(project_id=project_id, package_version_id=version.package_version_id, dependency_type="DIRECT", source="LOCKFILE", scan_id=scan_id))
    database.commit()
    package_page = client.get("/api/v1/packages", headers=auth_headers, params={"ecosystem": "PyPI", "name": "request"}).json()
    assert package_page["total"] == 1
    assert client.get(f"/api/v1/packages/{package.package_id}", headers=auth_headers).status_code == 200
    versions_page = client.get(f"/api/v1/packages/{package.package_id}/versions", headers=auth_headers).json()
    assert versions_page["items"][0]["version"] == "2.31.0"
    deps = client.get(f"/api/v1/projects/{project_id}/dependencies", headers=auth_headers).json()
    assert deps["dependencies"][0]["package"] == "requests"
    assert deps["dependencies"][0]["dependency_type"] == "DIRECT"
    assert client.get(f"/api/v1/projects/{project_id}/dependency-graph", headers=auth_headers).json()["nodes"][0]["label"] == "requests"


def test_recursive_graph_traverses_only_stored_project_dependencies(client, database, auth_headers):
    project = client.post("/api/v1/projects", headers=auth_headers, json={"name": "Graph Project"}).json()
    project_id = UUID(project["project_id"])
    a = Package(name="alpha", ecosystem="PyPI", canonical_identifier="pkg:pypi/alpha")
    b = Package(name="beta", ecosystem="PyPI", canonical_identifier="pkg:pypi/beta")
    database.add_all([a, b])
    database.flush()
    av = PackageVersion(package_id=a.package_id, version="1.0")
    bv = PackageVersion(package_id=b.package_id, version="2.0")
    database.add_all([av, bv])
    database.flush()
    scan = DependencyScan(project_id=project_id, status="COMPLETED")
    database.add(scan)
    database.flush()
    database.add_all([
        Dependency(source_package_version_id=av.package_version_id, target_package_id=b.package_id, version_constraint=">=2", dependency_type="RUNTIME"),
        ProjectDependency(project_id=project_id, package_version_id=av.package_version_id, dependency_type="DIRECT", source="SCAN", scan_id=scan.scan_id),
        ProjectDependency(project_id=project_id, package_version_id=bv.package_version_id, dependency_type="TRANSITIVE", source="SCAN", scan_id=scan.scan_id),
    ])
    database.commit()
    from app.services.graph import dependency_graph
    # Invoke the graph service directly as well as through the API for useful SQL failures.
    dependency_graph(database, project_id)
    graph = client.get(f"/api/v1/projects/{project_id}/dependency-graph", headers=auth_headers)
    assert graph.status_code == 200, graph.text
    assert {node["label"] for node in graph.json()["nodes"]} == {"alpha", "beta"}
    assert len(graph.json()["edges"]) == 1
    transitive = next(node for node in graph.json()["nodes"] if node["label"] == "beta")
    assert transitive["dependency_type"] == "TRANSITIVE"
    assert graph.json()["edges"][0]["dependency_type"] == "RUNTIME"


def test_vulnerabilities_alerts_recommendations_incidents_and_evidence(client, database, auth_headers):
    project_data = client.post("/api/v1/projects", headers=auth_headers, json={"name": "Security Project"}).json()
    user = database.query(User).filter_by(email="test@example.com").one()
    package = Package(name="urllib3", ecosystem="PyPI", canonical_identifier="pkg:pypi/urllib3")
    database.add(package)
    database.flush()
    version = PackageVersion(package_id=package.package_id, version="2.0")
    database.add(version)
    vuln = Vulnerability(source="OSV", source_identifier="TEST-001", title="Test advisory", severity="HIGH")
    database.add(vuln)
    database.flush()
    project_id = UUID(project_data["project_id"])
    database.add(SecurityAlert(project_id=project_id, vulnerability_id=vuln.vulnerability_id, package_version_id=version.package_version_id, severity="HIGH", status="OPEN"))
    database.add(Recommendation(project_id=project_id, package_id=package.package_id, vulnerability_id=vuln.vulnerability_id, current_version="2.0", target_version="2.1", recommendation_type="UPGRADE", reason="test data", priority="HIGH", status="OPEN"))
    database.commit()
    assert client.get("/api/v1/vulnerabilities", headers=auth_headers, params={"severity": "high"}).json()["total"] == 1
    assert client.get(f"/api/v1/vulnerabilities/{vuln.vulnerability_id}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/v1/projects/{project_data['project_id']}/vulnerabilities", headers=auth_headers).json()["total"] == 1

    alerts = client.get(f"/api/v1/projects/{project_data['project_id']}/alerts", headers=auth_headers, params={"status": "OPEN"}).json()
    alert_id = alerts["items"][0]["alert_id"]
    assert client.get(f"/api/v1/alerts/{alert_id}", headers=auth_headers).status_code == 200
    resolved = client.patch(f"/api/v1/alerts/{alert_id}", headers=auth_headers, json={"status": "RESOLVED"})
    assert resolved.status_code == 200 and resolved.json()["resolved_at"] is not None
    assert client.patch(f"/api/v1/alerts/{alert_id}", headers=auth_headers, json={"status": "OPEN"}).json()["resolved_at"] is None

    recommendations = client.get(f"/api/v1/projects/{project_data['project_id']}/recommendations", headers=auth_headers).json()
    rec_id = recommendations["items"][0]["recommendation_id"]
    assert client.get(f"/api/v1/recommendations/{rec_id}", headers=auth_headers).status_code == 200
    assert client.patch(f"/api/v1/recommendations/{rec_id}", headers=auth_headers, json={"status": "ACCEPTED"}).json()["status"] == "ACCEPTED"

    incident = client.post(f"/api/v1/projects/{project_id}/incidents", headers=auth_headers, json={"title": "Observed issue", "description": "Reported by test", "severity": "MEDIUM", "vulnerability_id": str(vuln.vulnerability_id), "package_version_id": str(version.package_version_id)})
    assert incident.status_code == 201 and incident.json()["status"] == "REPORTED"
    incident_id = incident.json()["incident_id"]
    assert client.get(f"/api/v1/incidents/{incident_id}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/v1/projects/{project_id}/incidents", headers=auth_headers).json()["total"] == 1
    denied = client.patch(f"/api/v1/incidents/{incident_id}", headers=auth_headers, json={"status": "CONFIRMED"})
    assert denied.status_code == 403
    evidence = client.post(f"/api/v1/incidents/{incident_id}/evidence", headers=auth_headers, json={"evidence_type": "URL", "metadata": {"url": "https://example.test/log"}})
    assert evidence.status_code == 201 and evidence.json()["metadata"]["url"].startswith("https://")
    assert client.get(f"/api/v1/incidents/{incident_id}/evidence", headers=auth_headers).json()["total"] == 1
    assert client.patch(f"/api/v1/incidents/{incident_id}", headers=auth_headers, json={"status": "RESOLVED"}).json()["resolved_at"] is not None


def test_health_and_swagger_and_database_health(client, monkeypatch):
    from sqlalchemy import create_engine
    import app.main as main

    class FakeAdmin:
        def command(self, _name):
            return {"ok": 1}

    class FakeMongo:
        admin = FakeAdmin()

        def close(self):
            pass

    monkeypatch.setattr(main, "engine", create_engine("sqlite://"))
    client.app.state.mongo_client = FakeMongo()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/db").json() == {"status": "ok", "postgres": "ok", "mongodb": "ok"}
    assert client.get("/openapi.json").status_code == 200
