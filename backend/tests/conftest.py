"""Shared pytest fixtures using an isolated temporary SQLite database."""

from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.routes import health as health_route
from app.database.connection import Base, get_db
from app.main import app


@pytest.fixture()
def test_engine(tmp_path: Path):
    """Create a fresh SQLite database engine per test."""
    db_file = tmp_path / "test_research.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    """Provide a database session bound to the isolated test engine."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(test_engine, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test database."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_check_db_connection() -> bool:
        with test_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(health_route, "check_db_connection", override_check_db_connection)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
