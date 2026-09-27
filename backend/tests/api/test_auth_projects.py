from app.models import Project, Role, User
from conftest import create_user


def test_register_login_me_and_duplicate_email(client, auth_headers):
    me = client.get("/api/v1/auth/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "test@example.com"
    assert "password_hash" not in me.json()
    duplicate = client.post("/api/v1/auth/register", json={"name": "Dup", "email": "test@example.com", "password": "long-test-password-123"})
    assert duplicate.status_code == 409
    bad_login = client.post("/api/v1/auth/login", json={"email": "test@example.com", "password": "wrong-password"})
    assert bad_login.status_code == 401


def test_validation_does_not_echo_password(client):
    response = client.post("/api/v1/auth/register", json={"name": "Bad", "email": "bad-email", "password": "short"})
    assert response.status_code == 422
    assert '"input"' not in response.text


def test_project_crud_pagination_and_validation(client, auth_headers):
    made = client.post("/api/v1/projects", headers=auth_headers, json={"name": "CampusPool", "source_type": "MANUAL"})
    assert made.status_code == 201
    project_id = made.json()["project_id"]
    assert client.get("/api/v1/projects", headers=auth_headers, params={"page_size": 1}).json()["total"] == 1
    got = client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert got.status_code == 200
    changed = client.patch(f"/api/v1/projects/{project_id}", headers=auth_headers, json={"name": "CampusPool v2"})
    assert changed.json()["name"] == "CampusPool v2"
    deleted = client.delete(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/projects/{project_id}", headers=auth_headers).status_code == 404
    invalid = client.post("/api/v1/projects", headers=auth_headers, json={"name": "X", "source_type": "LOCAL"})
    assert invalid.status_code == 422
    assert client.get("/api/v1/projects/not-a-uuid", headers=auth_headers).status_code == 422


def test_project_isolation_and_admin_role(client, database, auth_headers):
    other = create_user(database, "other@example.com")
    foreign_project = Project(owner_user_id=other.user_id, name="Private", source_type="MANUAL")
    database.add(foreign_project)
    database.commit()
    assert client.get(f"/api/v1/projects/{foreign_project.project_id}", headers=auth_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=auth_headers).status_code == 403

    admin = create_user(database, "admin-api@example.com", "ADMIN")
    login = client.post("/api/v1/auth/login", json={"email": admin.email, "password": "long-test-password-123"})
    admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    for endpoint in ("users", "projects", "vulnerabilities", "sync-jobs", "incidents"):
        response = client.get(f"/api/v1/admin/{endpoint}", headers=admin_headers)
        assert response.status_code == 200, response.text
    assert client.get(f"/api/v1/projects/{foreign_project.project_id}", headers=admin_headers).status_code == 200


def test_unauthenticated_access_and_page_limit(client, auth_headers):
    assert client.get("/api/v1/projects").status_code == 401
    response = client.get("/api/v1/packages", headers=auth_headers, params={"page_size": 1000000})
    assert response.status_code == 422
