from datetime import timedelta

import pytest
from conftest import PASSWORD, PHONE
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import LoginSession, User, utc_now
from app.modules.auth.service import (
    authenticate,
    create_user,
    end_session,
    find_session_user,
    normalize_phone,
    start_session,
)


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


def test_created_user_can_log_in(db: Session) -> None:
    user = create_user(db, " Test Admin ", "0700000002", PASSWORD, is_system_admin=True)

    assert user.full_name == "Test Admin"
    assert user.phone == "+254700000002"
    assert user.is_system_admin is True
    assert authenticate(db, "0700000002", PASSWORD) is user


@pytest.mark.parametrize(
    ("full_name", "phone", "password", "reason"),
    [
        ("  ", "0700000002", PASSWORD, "full name"),
        ("Test Admin", "0700000002", "too-short", "password"),
        ("Test Admin", "0700000001", PASSWORD, "already has an account"),
    ],
)
def test_create_user_rejects_bad_details(
    db: Session, user: User, full_name: str, phone: str, password: str, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        create_user(db, full_name, phone, password)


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
