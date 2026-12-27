from datetime import timedelta

import pytest
from conftest import PASSWORD
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import SetupCode, User, utc_now
from app.modules.auth.service import (
    MAX_LOGIN_FAILURES,
    TooManyAttemptsError,
    authenticate,
    complete_setup,
    create_user,
    issue_setup_code,
)

NEW_PHONE = "+254700000002"


@pytest.fixture
def new_member(db: Session) -> User:
    """Someone an officer has added, who has not chosen a password yet."""
    member = create_user(db, "New Member", NEW_PHONE, None)
    db.commit()
    return member


def test_code_lets_a_member_choose_a_password(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)
    typed_loosely = code.replace("-", " ").lower()

    assert complete_setup(db, "0700000002", typed_loosely, PASSWORD) is new_member
    assert authenticate(db, NEW_PHONE, PASSWORD) is new_member


def test_code_is_not_stored(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)

    stored = db.scalars(select(SetupCode)).one().code_hash
    assert stored not in (code, code.replace("-", ""))


def test_code_works_only_once(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)
    complete_setup(db, NEW_PHONE, code, PASSWORD)

    assert complete_setup(db, NEW_PHONE, code, "another-fake-password") is None
    assert authenticate(db, NEW_PHONE, PASSWORD) is new_member


def test_new_code_replaces_the_old_one(db: Session, new_member: User) -> None:
    old_code = issue_setup_code(db, new_member)
    new_code = issue_setup_code(db, new_member)

    assert complete_setup(db, NEW_PHONE, old_code, PASSWORD) is None
    assert complete_setup(db, NEW_PHONE, new_code, PASSWORD) is new_member


def test_expired_code_is_rejected(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)
    db.scalars(select(SetupCode)).one().expires_at = utc_now() - timedelta(seconds=1)
    db.commit()

    assert complete_setup(db, NEW_PHONE, code, PASSWORD) is None


def test_deactivated_member_cannot_use_a_code(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)
    new_member.is_active = False
    db.commit()

    assert complete_setup(db, NEW_PHONE, code, PASSWORD) is None


def test_guessing_codes_is_blocked(db: Session, new_member: User) -> None:
    code = issue_setup_code(db, new_member)
    for _ in range(MAX_LOGIN_FAILURES):
        assert complete_setup(db, NEW_PHONE, "WRONG-CODES", PASSWORD) is None

    with pytest.raises(TooManyAttemptsError):
        complete_setup(db, NEW_PHONE, code, PASSWORD)


def test_short_password_does_not_use_up_the_code(
    db: Session, new_member: User
) -> None:
    code = issue_setup_code(db, new_member)

    with pytest.raises(ValueError, match="password"):
        complete_setup(db, NEW_PHONE, code, "too-short")
    assert complete_setup(db, NEW_PHONE, code, PASSWORD) is new_member


def test_no_code_for_someone_who_has_a_password(db: Session, user: User) -> None:
    with pytest.raises(ValueError, match="already chosen a password"):
        issue_setup_code(db, user)
