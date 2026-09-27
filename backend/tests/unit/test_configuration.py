from app.config import Settings
from sqlalchemy.engine import make_url


def test_cors_origins_accept_csv():
    config = Settings(cors_origins="http://localhost:3000, https://example.test", app_env="test", database_url="sqlite://", mongodb_uri="mongodb://localhost")
    assert config.cors_origins == ["http://localhost:3000", "https://example.test"]


def test_production_rejects_development_jwt_secret():
    try:
        Settings(app_env="production", jwt_secret_key="unsafe-development-secret-change-me", database_url="sqlite://", mongodb_uri="mongodb://localhost")
    except ValueError:
        pass
    else:
        raise AssertionError("production must reject the development JWT secret")


def test_component_credentials_are_escaped_when_connection_uris_are_built():
    config = Settings(
        app_env="test",
        postgres_host="localhost", postgres_port=5432, postgres_db="archaeology",
        postgres_user="local-user", postgres_password="p@ss:word",
        mongodb_host="localhost", mongodb_port=27017, mongodb_database="raw data",
        mongodb_username="mongo-user", mongodb_password="p@ss:word",
    )
    parsed = make_url(config.database_url)
    assert parsed.password == "p@ss:word"
    assert parsed.host == "localhost"
    assert "p%40ss%3Aword" in config.mongodb_uri
    assert "/raw%20data?" in config.mongodb_uri
