from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, create_sqlite_engine
from app.modules.auth.models import LoginSession, User, utc_now
from app.modules.auth.passwords import hash_password
from app.modules.auth.service import (
    authenticate,
    end_session,
    find_session_user,
    normalize_phone,
    start_session,
)

# Fake details used only in these tests.
PHONE = "+254700000001"
PASSWORD = "fake-password-for-tests"


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Session]:
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def user(db: Session) -> User:
    user = User(
        full_name="Test Member", phone=PHONE, password_hash=hash_password(PASSWORD)
    )
    db.add(user)
    db.commit()
    return user


@pytest.mark.parametrize(
    "text", ["0700000001", "254700000001", "+254700000001", " 0700 000-001 "]
)
def test_normalize_phone(text: str) -> None:
    assert normalize_phone(text) == PHONE


@pytest.mark.parametrize(
    "text", ["", "abc", "070000000", "07000000011", "+255700000001"]
)
def test_normalize_phone_rejects_other_numbers(text: str) -> None:
    with pytest.raises(ValueError, match="Kenyan mobile number"):
        normalize_phone(text)


def test_login_works_with_correct_details(db: Session, user: User) -> None:
    assert authenticate(db, "0700 000 001", PASSWORD) is user


def test_login_fails_with_wrong_password(db: Session, user: User) -> None:
    assert authenticate(db, PHONE, "wrong-password") is None


def test_login_fails_with_unknown_phone(db: Session, user: User) -> None:
    assert authenticate(db, "0700000002", PASSWORD) is None


def test_login_fails_for_deactivated_user(db: Session, user: User) -> None:
    user.is_active = False
    db.commit()

    assert authenticate(db, PHONE, PASSWORD) is None


def test_session_code_finds_the_user(db: Session, user: User) -> None:
    token = start_session(db, user)

    assert find_session_user(db, token) is user
    assert find_session_user(db, "made-up-code") is None


def test_session_code_is_not_stored(db: Session, user: User) -> None:
    token = start_session(db, user)

    assert db.scalars(select(LoginSession)).one().token_hash != token


def test_expired_session_is_rejected(db: Session, user: User) -> None:
    token = start_session(db, user)
    db.scalars(select(LoginSession)).one().expires_at = utc_now() - timedelta(seconds=1)
    db.commit()

    assert find_session_user(db, token) is None


def test_logout_ends_the_session(db: Session, user: User) -> None:
    token = start_session(db, user)
    end_session(db, token)

    assert find_session_user(db, token) is None


def test_deactivating_a_user_cuts_off_their_session(db: Session, user: User) -> None:
    token = start_session(db, user)
    user.is_active = False
    db.commit()

    assert find_session_user(db, token) is None
