from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base, DATABASE_URL, engine, get_db
from app.main import app, attempts


@pytest.fixture(scope="session")
def test_sessions():
    schema = f"audit_test_{uuid4().hex}"
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    test_engine = create_engine(
        DATABASE_URL, connect_args={"options": f"-csearch_path={schema}"}
    )
    Base.metadata.create_all(test_engine)
    sessions = sessionmaker(bind=test_engine, expire_on_commit=False)
    yield sessions
    test_engine.dispose()
    with engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))


@pytest.fixture
def client(test_sessions, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("AI_MODEL", raising=False)
    attempts.clear()

    def override():
        with test_sessions() as db:
            try:
                yield db
            except Exception:
                db.rollback()
                raise

    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def owner_client(client):
    response = client.post(
        "/api/auth/setup",
        json={
            "company": "Test Company",
            "name": "Test Owner",
            "email": f"{uuid4().hex}@example.test",
            "password": "TestPassword123!",
            "demo": False,
        },
    )
    assert response.status_code == 200, response.text
    return client
