"""Opt-in smoke test for the configured PostgreSQL + MongoDB services.

Run with RUN_LIVE_DB_TESTS=1 after starting both local database services.
PostgreSQL writes are enclosed by an outer transaction and rolled back; the
MongoDB manifest snapshot is explicitly removed after the assertions.
"""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.db.mongo import create_mongo_client
from app.db.postgres import engine
from app.main import app


pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_DB_TESTS") != "1", reason="set RUN_LIVE_DB_TESTS=1 to use local PostgreSQL and MongoDB")


def test_live_dual_database_project_ingestion_roundtrip():
    connection = engine.connect()
    outer_transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
    snapshots: list[tuple[str, str]] = []

    def override_db():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            health = client.get("/health/db")
            assert health.status_code == 200, health.text
            assert health.json() == {"status": "ok", "postgres": "ok", "mongodb": "ok"}

            suffix = uuid4().hex
            email = f"live-{suffix}@example.com"
            register = client.post("/api/v1/auth/register", json={"name": "Live Integration", "email": email, "password": "live-integration-password-123"})
            assert register.status_code == 201, register.text
            login = client.post("/api/v1/auth/login", json={"email": email, "password": "live-integration-password-123"})
            assert login.status_code == 200, login.text
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            project = client.post("/api/v1/projects", headers=headers, json={"name": f"live-{suffix}", "description": "transactional integration smoke test", "source_type": "MANUAL"})
            assert project.status_code == 201, project.text
            project_id = project.json()["project_id"]
            scan = client.post(f"/api/v1/projects/{project_id}/ingest-manifest", headers=headers, json={"manifest_type": "requirements.txt", "manifest_content": "requests==2.31.0\n"})
            assert scan.status_code == 201, scan.text
            scan_id = scan.json()["scan_id"]
            snapshots.append((project_id, scan_id))
            assert scan.json()["status"] == "COMPLETED"

            dependencies = client.get(f"/api/v1/projects/{project_id}/dependencies", headers=headers)
            assert dependencies.status_code == 200, dependencies.text
            assert any(item["package"] == "requests" and item["version"] == "2.31.0" for item in dependencies.json()["dependencies"])
            graph = client.get(f"/api/v1/projects/{project_id}/dependency-graph", headers=headers)
            assert graph.status_code == 200, graph.text
            assert any(node["label"] == "requests" for node in graph.json()["nodes"])

            stored = app.state.mongo_client.archaeology_raw.package_manifests.find_one({"project_id": project_id, "scan_id": scan_id})
            assert stored is not None
            assert stored["raw_content"] == "requests==2.31.0\n"
    finally:
        try:
            mongo = create_mongo_client()
            try:
                for project_id, scan_id in snapshots:
                    mongo.archaeology_raw.package_manifests.delete_one({"project_id": project_id, "scan_id": scan_id})
            finally:
                mongo.close()
        finally:
            app.dependency_overrides.clear()
            session.close()
            if outer_transaction.is_active:
                outer_transaction.rollback()
            connection.close()
