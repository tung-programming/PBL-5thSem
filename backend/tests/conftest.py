import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password
from app.db.dependencies import get_db
from app.main import app
from app.models import Base, Role, User


@pytest.fixture
def anyio_backend():
    """Run AnyIO-marked API tests on the async backend used by the app."""
    return "asyncio"


@pytest.fixture
def database():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add_all([Role(name="USER"), Role(name="ADMIN")])
        session.commit()
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(database):
    def override_db():
        try:
            yield database
            database.commit()
        except Exception:
            database.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_user(database: Session, email: str, role_name: str = "USER") -> User:
    role = next(role for role in database.query(Role).all() if role.name == role_name)
    user = User(name=email.split("@")[0], email=email, password_hash=hash_password("long-test-password-123"), role=role)
    database.add(user)
    database.commit()
    return user


@pytest.fixture
def user_token(client):
    response = client.post("/api/v1/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "long-test-password-123"})
    assert response.status_code == 201, response.text
    login = client.post("/api/v1/auth/login", json={"email": "TEST@example.com", "password": "long-test-password-123"})
    assert login.status_code == 200
    return login.json()["access_token"]


@pytest.fixture
def auth_headers(user_token):
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture
def admin_auth_headers(client, database):
    admin_user = create_user(database, "admin@example.com", role_name="ADMIN")
    login = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "long-test-password-123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
