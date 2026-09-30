import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi.testclient import TestClient
import pytest

from app.services.ingestion import (
    extract_dependencies_from_nlp, ingest_parsed_dependencies, parse_package_json,
    parse_package_lock_json, parse_poetry_lock, parse_pyproject_toml, parse_requirements_txt
)
from app.services.nlp_classifier import vulnerability_nlp_classifier
from app.services.vulnerability_sync import fetch_osv_advisories_for_package, is_version_in_range

REQUESTS_ADVISORY = {
    "source_identifier": "GHSA-j8r2-6x86-q33q",
    "title": "Unintended leak of Proxy-Authorization header in requests",
    "description": "Requests may leak Proxy-Authorization headers on HTTPS redirects.",
    "severity": "MEDIUM",
    "package_name": "requests",
    "ecosystem": "PyPI",
    "affected_from": "2.3.0",
    "affected_until": "2.31.0",
    "fixed_version": "2.31.0",
    "raw_range": {"type": "ECOSYSTEM", "events": [{"introduced": "2.3.0"}, {"fixed": "2.31.0"}]},
    "cve_id": "CVE-2023-32681",
    "source": "OSV",
}


def test_parsers_and_lockfiles_unit():
    # Test requirements.txt parser
    req_content = "fastapi==0.115\nrequests>=2.30.0\npydantic\n# comment line"
    parsed_req = parse_requirements_txt(req_content)
    assert len(parsed_req) == 3
    assert parsed_req[0]["name"] == "fastapi"
    assert parsed_req[0]["version"] == "0.115"

    # Test package.json parser
    pkg_json = {
        "dependencies": {"express": "^4.18.2"},
        "devDependencies": {"jest": "^29.0.0"}
    }
    parsed_json = parse_package_json(pkg_json)
    assert len(parsed_json) == 2
    assert any(p["name"] == "express" for p in parsed_json)

    # Test package-lock.json parser (resolved exact versions)
    lock_json = {
        "name": "my-app",
        "packages": {
            "": {"devDependencies": {"jest": "^29.0.0"}},
            "node_modules/express": {"version": "4.19.2", "dev": False},
            "node_modules/jest": {"version": "29.7.0", "dev": True}
        }
    }
    parsed_lock = parse_package_lock_json(lock_json)
    assert len(parsed_lock) == 2
    express_dep = next(p for p in parsed_lock if p["name"] == "express")
    assert express_dep["version"] == "4.19.2"
    jest_dep = next(p for p in parsed_lock if p["name"] == "jest")
    assert jest_dep["dependency_type"] == "DIRECT"

    # Test poetry.lock parser
    poetry_content = "[[package]]\nname = \"fastapi\"\nversion = \"0.115.0\"\n\n[[package]]\nname = \"requests\"\nversion = \"2.30.0\"\n"
    parsed_poetry = parse_poetry_lock(poetry_content)
    assert len(parsed_poetry) == 2
    assert parsed_poetry[0]["version"] == "0.115.0"

    # Test refined NLP dependency extractor (should NOT match random words)
    nlp_text = "I built a FastAPI backend using FastAPI 0.115, Pydantic 2.9 and requests 2.30. Random words like hello world should not be extracted."
    extracted = extract_dependencies_from_nlp(nlp_text)
    extracted_names = [e["normalized_name"] for e in extracted]
    assert "fastapi" in extracted_names
    assert "pydantic" in extracted_names
    assert "hello" not in extracted_names
    assert "world" not in extracted_names


def test_version_range_matching():
    assert is_version_in_range("2.30.0", "2.3.0", "2.31.0") is True
    assert is_version_in_range("2.31.0", "2.3.0", "2.31.0") is False
    assert is_version_in_range("1.0.0", "2.3.0", "2.31.0") is False
    assert is_version_in_range("2.2.0", "2.3.0", "2.31.0", REQUESTS_ADVISORY["raw_range"]) is False
    assert is_version_in_range("2.30.0", "2.3.0", "2.31.0", REQUESTS_ADVISORY["raw_range"]) is True


@pytest.mark.anyio
async def test_osv_query_uses_installed_package_version(monkeypatch):
    captured = {}
    response_data = {"vulns": [{
        "id": REQUESTS_ADVISORY["source_identifier"],
        "summary": REQUESTS_ADVISORY["title"],
        "details": REQUESTS_ADVISORY["description"],
        "aliases": [REQUESTS_ADVISORY["cve_id"]],
        "database_specific": {"severity": "MODERATE"},
        "affected": [{
            "package": {"name": "requests", "ecosystem": "PyPI"},
            "ranges": [REQUESTS_ADVISORY["raw_range"]]
        }]
    }]}

    class FakeAsyncClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json):
            captured.update(json)
            return httpx.Response(200, json=response_data, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.services.vulnerability_sync.httpx.AsyncClient", FakeAsyncClient)
    advisories = await fetch_osv_advisories_for_package("requests", "2.30.0", "PyPI")
    assert captured == {"package": {"name": "requests", "ecosystem": "PyPI"}, "version": "2.30.0"}
    assert advisories[0]["cve_id"] == "CVE-2023-32681"
    assert advisories[0]["severity"] == "MEDIUM"


def test_mongodb_snapshot_persistence_mock(database):
    mock_mongo = MagicMock()
    mock_coll = MagicMock()
    mock_mongo.archaeology_raw.package_manifests = mock_coll

    # Create dummy project in database
    from app.models import Project, User, Role
    from app.auth.security import hash_password

    role = database.query(Role).filter_by(name="USER").first()
    user = User(name="Mongo Test", email="mongo@test.com", password_hash=hash_password("password12345"), role=role)
    database.add(user)
    database.commit()

    proj = Project(owner_user_id=user.user_id, name="Mongo Project", source_type="MANUAL")
    database.add(proj)
    database.commit()

    deps = [{"name": "fastapi", "version": "0.115", "ecosystem": "PyPI", "dependency_type": "DIRECT"}]
    scan = ingest_parsed_dependencies(database, mock_mongo, proj.project_id, deps, source="MANIFEST", commit_hash="sha123")

    assert scan.status == "COMPLETED"
    mock_coll.update_one.assert_called_once()
    assert mock_coll.update_one.call_args.kwargs["upsert"] is True
    saved_doc = mock_coll.update_one.call_args.args[1]["$set"]
    assert saved_doc["project_id"] == str(proj.project_id)
    assert saved_doc["commit_hash"] == "sha123"


def test_ingest_manifest_api(client: TestClient, auth_headers: dict):
    # 1. Create project
    res = client.post("/api/v1/projects", json={"name": "Ingest Project", "description": "Manifest Ingest Test", "source_type": "GITHUB"}, headers=auth_headers)
    assert res.status_code == 201
    proj_id = res.json()["project_id"]

    # 2. Ingest package-lock.json
    lock_body = {
        "manifest_content": json.dumps({
            "name": "app",
            "packages": {
                "": {"dependencies": {"express": "^4.19.2"}},
                "node_modules/express": {"version": "4.19.2"},
                "node_modules/jest": {"version": "29.7.0", "dev": True}
            }
        }),
        "manifest_type": "package-lock.json",
        "commit_hash": "abc1234"
    }
    res = client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json=lock_body, headers=auth_headers)
    assert res.status_code == 201
    scan_data = res.json()
    assert scan_data["status"] == "COMPLETED"
    assert scan_data["dependency_count"] == 2


def test_reingest_with_open_alerts_does_not_crash(client: TestClient, admin_auth_headers: dict, auth_headers: dict):
    """
    Verifies that when a project has open alerts, a subsequent scan/ingest correctly updates
    DependencyScan.vulnerability_count as an integer without throwing SQLAlchemy assignment errors.
    """
    # 1. Create project
    res = client.post("/api/v1/projects", json={"name": "Alert Flush Test", "source_type": "GITHUB"}, headers=auth_headers)
    proj_id = res.json()["project_id"]

    # 2. Ingest vulnerable requests version 2.30.0
    client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json={
        "manifest_content": "requests==2.30.0",
        "manifest_type": "requirements.txt"
    }, headers=auth_headers)

    # 3. Admin syncs OSV advisories
    with patch("app.services.vulnerability_sync.fetch_osv_advisories_for_package", new=AsyncMock(return_value=[REQUESTS_ADVISORY])):
        res = client.post("/api/v1/admin/sync", headers=admin_auth_headers)
    assert res.status_code == 201

    # 4. Ingest new manifest on project with existing open alert
    res = client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json={
        "manifest_content": "requests==2.30.0\nfastapi==0.115.0",
        "manifest_type": "requirements.txt"
    }, headers=auth_headers)
    assert res.status_code == 201
    scan = res.json()
    assert scan["vulnerability_count"] >= 1
    assert isinstance(scan["vulnerability_count"], int)

    # A later scan that drops the vulnerable package resolves its stale alert.
    res = client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json={
        "manifest_content": "fastapi==0.115.0",
        "manifest_type": "requirements.txt"
    }, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["vulnerability_count"] == 0
    alerts = client.get(f"/api/v1/projects/{proj_id}/alerts", headers=auth_headers).json()["items"]
    assert any(alert["status"] == "RESOLVED" for alert in alerts)


def test_admin_sync_risk_assessment_and_nlp_classification(client: TestClient, admin_auth_headers: dict, auth_headers: dict):
    res = client.post("/api/v1/projects", json={"name": "Risk Project", "source_type": "GITHUB"}, headers=auth_headers)
    proj_id = res.json()["project_id"]

    client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json={
        "manifest_content": "requests==2.30.0",
        "manifest_type": "requirements.txt"
    }, headers=auth_headers)

    with patch("app.services.vulnerability_sync.fetch_osv_advisories_for_package", new=AsyncMock(return_value=[REQUESTS_ADVISORY])):
        res = client.post("/api/v1/admin/sync", headers=admin_auth_headers)
    assert res.status_code == 201

    # Check alert
    res = client.get(f"/api/v1/projects/{proj_id}/alerts", headers=auth_headers)
    assert res.status_code == 200
    alerts = res.json()["items"]
    assert len(alerts) >= 1
    assert alerts[0]["severity"] == "MEDIUM"

    notifications = client.get("/api/v1/notifications", headers=auth_headers)
    assert notifications.status_code == 200
    notification = notifications.json()["items"][0]
    assert notification["alert_id"] == alerts[0]["alert_id"]
    read_result = client.patch(f"/api/v1/notifications/{notification['notification_id']}", json={"is_read": True}, headers=auth_headers)
    assert read_result.status_code == 200
    assert read_result.json()["read_at"] is not None

    # Check recommendation
    res = client.get(f"/api/v1/projects/{proj_id}/recommendations", headers=auth_headers)
    assert res.status_code == 200
    recs = res.json()["items"]
    assert len(recs) >= 1
    assert recs[0]["recommendation_type"] == "UPGRADE"
    assert recs[0]["target_version"] is not None

    # Risk Assessment ML API (RF + LR ensemble with train/test metrics)
    res = client.get(f"/api/v1/projects/{proj_id}/risk-assessment", headers=auth_headers)
    assert res.status_code == 200
    risk_data = res.json()
    assert risk_data["overall_risk_tier"] in ["LOW", "MEDIUM", "HIGH"]
    assert "model_comparison" in risk_data["ml_inference"]

    # NLP Vulnerability Text Classification API (with holdout metrics and Other category)
    adv_text = "Unused internal helper routine deprecated in release version."
    res = client.post("/api/v1/vulnerabilities/classify-text", json={"description": adv_text}, headers=auth_headers)
    assert res.status_code == 200
    nlp_res = res.json()
    assert nlp_res["predicted_category"] in vulnerability_nlp_classifier.CATEGORIES
    assert "test_f1_score" in nlp_res["evaluation_metrics"]
