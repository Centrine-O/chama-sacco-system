"""Account rules: creating accounts, setup codes, passwords and login sessions.

Functions here never commit. The API route commits once everything succeeds.
"""

import hashlib
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import (
    LoginFailure,
    LoginSession,
    SetupCode,
    User,
    utc_now,
)
from app.modules.auth.passwords import hash_password, verify_password

SESSION_LIFETIME = timedelta(hours=12)
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
MAX_LOGIN_FAILURES = 5
LOGIN_FAILURE_WINDOW = timedelta(minutes=15)
SETUP_CODE_LIFETIME = timedelta(days=7)

# Leaves out characters that are easy to confuse: 0 and O, 1, I and L.
_CODE_CHARACTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_CODE_LENGTH = 10

# Kenyan mobile numbers: 07..., 01..., 254... or +254...
_KENYAN_MOBILE = re.compile(r"(?:\+?254|0)([17][0-9]{8})")

# Checked when there is no account or no password yet, so that login takes the
# same time and does not reveal which numbers have accounts.
_NO_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))


class TooManyAttemptsError(Exception):
    """A phone number is blocked after repeated wrong passwords or codes."""


def normalize_phone(text: str) -> str:
    """Convert any usual way of typing a number to the form +254700000001."""
    match = _KENYAN_MOBILE.fullmatch(re.sub(r"[\s-]", "", text))
    if match is None:
        raise ValueError("Enter a Kenyan mobile number, e.g. 0700 000 001")
    return f"+254{match.group(1)}"


def create_user(
    db: Session,
    full_name: str,
    phone: str,
    password: str | None,
    *,
    is_system_admin: bool = False,
) -> User:
    """Create an account. Raises ValueError with a clear reason if it cannot.

    Without a password, the person needs a setup code before they can log in.
    """
    full_name = full_name.strip()
    if not 1 <= len(full_name) <= 120:
        raise ValueError("Enter a full name of up to 120 characters")
    if password is not None:
        _check_password_length(password)
    phone = normalize_phone(phone)
    if db.scalar(select(User.id).where(User.phone == phone)) is not None:
        raise ValueError("That phone number already has an account")

    user = User(
        full_name=full_name,
        phone=phone,
        password_hash=None if password is None else hash_password(password),
        is_system_admin=is_system_admin,
    )
    db.add(user)
    db.flush()
    return user


def authenticate(db: Session, phone: str, password: str) -> User | None:
    """Return the user if the login details are right and the account is active.

    Wrong attempts are recorded, so the caller must commit even when this
    returns None. Raises TooManyAttemptsError while the number is blocked.
    """
    try:
        normalized = normalize_phone(phone)
    except ValueError:
        return None

    _refuse_if_blocked(db, normalized)
    user = db.scalar(select(User).where(User.phone == normalized))
    password_hash = user.password_hash if user else None
    password_is_correct = verify_password(password, password_hash or _NO_PASSWORD_HASH)

    if user is None or not password_is_correct or not user.is_active:
        _record_failure(db, normalized)
        return None

    _clear_failures(db, normalized)
    return user


def issue_setup_code(db: Session, user: User) -> str:
    """Return a new one-time code for this person. Any earlier code stops working.

    Refused once they have a password, so that an officer can never use a code
    to take over a member's account.
    """
    if user.password_hash is not None:
        raise ValueError("This person has already chosen a password")

    code = "".join(secrets.choice(_CODE_CHARACTERS) for _ in range(_CODE_LENGTH))
    db.execute(delete(SetupCode).where(SetupCode.user_id == user.id))
    db.add(
        SetupCode(
            user_id=user.id,
            code_hash=_hash_secret(code),
            expires_at=utc_now() + SETUP_CODE_LIFETIME,
        )
    )
    db.flush()
    return f"{code[:5]}-{code[5:]}"


def complete_setup(
    db: Session, phone: str, code: str, new_password: str
) -> User | None:
    """Set a person's first password if their setup code is right.

    Returns None for wrong details. Like authenticate, this records wrong
    attempts, so the caller must commit even then. Raises ValueError if the new
    password is unsuitable, and TooManyAttemptsError while the number is blocked.
    """
    _check_password_length(new_password)
    try:
        normalized = normalize_phone(phone)
    except ValueError:
        return None

    _refuse_if_blocked(db, normalized)
    typed_code = re.sub(r"[\s-]", "", code).upper()
    user = db.scalar(
        select(User)
        .join(SetupCode, SetupCode.user_id == User.id)
        .where(
            User.phone == normalized,
            User.is_active,
            User.password_hash.is_(None),
            SetupCode.code_hash == _hash_secret(typed_code),
            SetupCode.expires_at > utc_now(),
        )
    )
    if user is None:
        _record_failure(db, normalized)
        return None

    user.password_hash = hash_password(new_password)
    db.execute(delete(SetupCode).where(SetupCode.user_id == user.id))
    _clear_failures(db, normalized)
    db.flush()
    return user


def start_session(db: Session, user: User) -> str:
    """Log a user in and return the secret code for the browser's cookie."""
    now = utc_now()
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))

    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            user_id=user.id,
            token_hash=_hash_secret(token),
            expires_at=now + SESSION_LIFETIME,
        )
    )
    db.flush()
    return token


def find_session_user(db: Session, token: str) -> User | None:
    """Return the active user behind a cookie's code, if it is still valid."""
    return db.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_hash == _hash_secret(token),
            LoginSession.expires_at > utc_now(),
            User.is_active,
        )
    )


def end_session(db: Session, token: str) -> None:
    """Log out the browser holding this code."""
    db.execute(delete(LoginSession).where(LoginSession.token_hash == _hash_secret(token)))


def _check_password_length(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Use a password of {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters"
        )


def _refuse_if_blocked(db: Session, phone: str) -> None:
    recent_failures = db.scalar(
        select(func.count())
        .select_from(LoginFailure)
        .where(
            LoginFailure.phone == phone,
            LoginFailure.failed_at > utc_now() - LOGIN_FAILURE_WINDOW,
        )
    )
    if recent_failures >= MAX_LOGIN_FAILURES:
        raise TooManyAttemptsError


def _record_failure(db: Session, phone: str) -> None:
    window_start = utc_now() - LOGIN_FAILURE_WINDOW
    db.execute(delete(LoginFailure).where(LoginFailure.failed_at <= window_start))
    db.add(LoginFailure(phone=phone))
    db.flush()


def _clear_failures(db: Session, phone: str) -> None:
    db.execute(delete(LoginFailure).where(LoginFailure.phone == phone))


def _hash_secret(secret: str) -> str:
    """Hash a long random code. Passwords use the slower Argon2 instead."""
    return hashlib.sha256(secret.encode()).hexdigest()
