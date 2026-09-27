from uuid import uuid4
from fastapi.testclient import TestClient
import pytest

from app.services.ingestion import (
    extract_dependencies_from_nlp, parse_package_json, parse_pyproject_toml, parse_requirements_txt
)
from app.services.nlp_classifier import vulnerability_nlp_classifier
from app.services.vulnerability_sync import is_version_in_range


def test_parsers_and_nlp_unit():
    # Test requirements.txt parser
    req_content = "fastapi==0.115\nrequests>=2.31.0\npydantic\n# comment line"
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

    # Test pyproject.toml parser
    toml_content = "[tool.poetry.dependencies]\npython = \"^3.11\"\nfastapi = \"0.115.0\"\nrequests = \"2.31.0\""
    parsed_toml = parse_pyproject_toml(toml_content)
    assert len(parsed_toml) == 2

    # Test NLP dependency extractor
    nlp_text = "I built a FastAPI backend using FastAPI 0.115, Pydantic 2.9, PyMongo 4.8 and requests 2.32."
    extracted = extract_dependencies_from_nlp(nlp_text)
    assert len(extracted) >= 4
    names = [e["normalized_name"] for e in extracted]
    assert "fastapi" in names
    assert "pydantic" in names


def test_version_range_matching():
    assert is_version_in_range("2.31.0", "2.0.0", "2.32.0") is True
    assert is_version_in_range("2.32.0", "2.0.0", "2.32.0") is False
    assert is_version_in_range("1.0.0", "2.0.0", "2.32.0") is False


def test_ingest_manifest_api(client: TestClient, auth_headers: dict):
    # 1. Create project
    res = client.post("/api/v1/projects", json={"name": "Ingest Project", "description": "Manifest Ingest Test", "source_type": "GITHUB"}, headers=auth_headers)
    assert res.status_code == 201
    proj_id = res.json()["project_id"]

    # 2. Ingest manifest
    req_body = {
        "manifest_content": "requests==2.31.0\nfastapi==0.114.0",
        "manifest_type": "requirements.txt",
        "commit_hash": "abc1234"
    }
    res = client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json=req_body, headers=auth_headers)
    assert res.status_code == 201
    scan_data = res.json()
    assert scan_data["status"] == "COMPLETED"
    assert scan_data["dependency_count"] == 2

    # 3. Check dependencies
    res = client.get(f"/api/v1/projects/{proj_id}/dependencies", headers=auth_headers)
    assert res.status_code == 200
    deps = res.json()["dependencies"]
    assert len(deps) == 2


def test_nlp_extract_and_confirm(client: TestClient, auth_headers: dict):
    # 1. Extract NLP
    res = client.post("/api/v1/projects/nlp-extract", json={"description_text": "I used requests 2.31 and FastAPI 0.115"}, headers=auth_headers)
    assert res.status_code == 200
    extracted = res.json()["extracted_packages"]
    assert len(extracted) >= 2

    # 2. Create project & confirm NLP dependencies
    res = client.post("/api/v1/projects", json={"name": "NLP Project", "source_type": "MANUAL"}, headers=auth_headers)
    proj_id = res.json()["project_id"]

    res = client.post(f"/api/v1/projects/{proj_id}/nlp-confirm", json={"confirmed_packages": extracted}, headers=auth_headers)
    assert res.status_code == 201
    assert res.json()["status"] == "COMPLETED"


def test_admin_sync_risk_assessment_and_nlp_classification(client: TestClient, admin_auth_headers: dict, auth_headers: dict):
    # 1. Create project with vulnerable requests 2.31.0
    res = client.post("/api/v1/projects", json={"name": "Risk Project", "source_type": "GITHUB"}, headers=auth_headers)
    proj_id = res.json()["project_id"]

    client.post(f"/api/v1/projects/{proj_id}/ingest-manifest", json={
        "manifest_content": "requests==2.31.0",
        "manifest_type": "requirements.txt"
    }, headers=auth_headers)

    # 2. Admin triggers vulnerability sync
    res = client.post("/api/v1/admin/sync", headers=admin_auth_headers)
    assert res.status_code == 201
    sync_job = res.json()
    assert sync_job["status"] == "COMPLETED"

    # 3. Verify security alert created for project
    res = client.get(f"/api/v1/projects/{proj_id}/alerts", headers=auth_headers)
    assert res.status_code == 200
    alerts = res.json()["items"]
    assert len(alerts) >= 1
    assert alerts[0]["severity"] in ["HIGH", "CRITICAL", "MEDIUM"]

    # 4. Verify recommendation generated
    res = client.get(f"/api/v1/projects/{proj_id}/recommendations", headers=auth_headers)
    assert res.status_code == 200
    recs = res.json()["items"]
    assert len(recs) >= 1
    assert recs[0]["recommendation_type"] == "UPGRADE"
    assert recs[0]["target_version"] == "2.32.0"

    # 5. Risk Assessment ML API
    res = client.get(f"/api/v1/projects/{proj_id}/risk-assessment", headers=auth_headers)
    assert res.status_code == 200
    risk_data = res.json()
    assert risk_data["overall_risk_tier"] in ["LOW", "MEDIUM", "HIGH"]
    assert 0.0 <= risk_data["risk_score"] <= 1.0

    # 6. NLP Vulnerability Text Classification API
    adv_text = "Remote code execution flaw in serialization parser allows arbitrary execution."
    res = client.post("/api/v1/vulnerabilities/classify-text", json={"description": adv_text}, headers=auth_headers)
    assert res.status_code == 200
    nlp_res = res.json()
    assert nlp_res["predicted_category"] == "RCE"
    assert nlp_res["confidence"] > 0.0

    # 7. Admin Analytics API
    res = client.get("/api/v1/admin/analytics", headers=admin_auth_headers)
    assert res.status_code == 200
    analytics = res.json()
    assert analytics["projects_count"] >= 1
    assert analytics["vulnerabilities_count"] >= 1
