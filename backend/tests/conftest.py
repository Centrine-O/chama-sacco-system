"""Shared test setup. Every test gets its own empty, temporary database."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.database import Base, create_sqlite_engine, get_db
from app.main import app
from app.modules.auth.models import User
from app.modules.auth.passwords import hash_password

# Fake details used only in tests.
PHONE = "+254700000001"
PASSWORD = "fake-password-for-tests"


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def user(db: Session) -> User:
    user = User(
        full_name="Test Member", phone=PHONE, password_hash=hash_password(PASSWORD)
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    """A fake browser. Each request gets its own session, as in the real app."""

    def get_test_db() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    # HTTPS, because the login cookie is only sent over secure connections.
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()
