"""Pytest fixtures providing isolated temporary SQLite database per test."""

import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import app


@pytest.fixture(autouse=True)
def _deterministic_test_mode(monkeypatch):
    """Keep pytest deterministic unless MEMORA_LIVE_GEMINI=1 is explicitly set."""
    if os.environ.get("MEMORA_LIVE_GEMINI") != "1":
        settings = get_settings()
        monkeypatch.setattr(settings, "gemini_api_key", "")


@pytest.fixture()
def db_session():
    """Create a fresh temporary SQLite database for each test."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture()
def client(db_session, monkeypatch):
    """FastAPI TestClient wired to the isolated temporary SQLite database."""
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    # Prevent FastAPI lifespan from touching or creating a working-directory memora.db during tests
    monkeypatch.setattr("app.main.init_db", lambda: None)
    monkeypatch.setattr(
        "app.main.DemoService",
        lambda: type("NoopDemo", (), {"seed_demo": lambda *a, **kw: None})(),
    )

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()
