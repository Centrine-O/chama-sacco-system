"""Login rules: checking passwords and starting, finding and ending sessions.

Functions here never commit. The API route commits once everything succeeds.
"""

import hashlib
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.auth.models import LoginSession, User, utc_now
from app.modules.auth.passwords import hash_password, verify_password

SESSION_LIFETIME = timedelta(hours=12)
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

# Kenyan mobile numbers: 07..., 01..., 254... or +254...
_KENYAN_MOBILE = re.compile(r"(?:\+?254|0)([17][0-9]{8})")

# Checked when a phone number is unknown, so that login takes the same time
# and does not reveal which numbers have accounts.
_UNKNOWN_USER_HASH = hash_password(secrets.token_urlsafe(16))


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
    password: str,
    *,
    is_system_admin: bool = False,
) -> User:
    """Create an account. Raises ValueError with a clear reason if it cannot."""
    full_name = full_name.strip()
    if not 1 <= len(full_name) <= 120:
        raise ValueError("Enter a full name of up to 120 characters")
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Use a password of {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters"
        )
    phone = normalize_phone(phone)
    if db.scalar(select(User.id).where(User.phone == phone)) is not None:
        raise ValueError("That phone number already has an account")

    user = User(
        full_name=full_name,
        phone=phone,
        password_hash=hash_password(password),
        is_system_admin=is_system_admin,
    )
    db.add(user)
    db.flush()
    return user


def authenticate(db: Session, phone: str, password: str) -> User | None:
    """Return the user if the login details are right and the account is active."""
    try:
        normalized = normalize_phone(phone)
    except ValueError:
        return None

    user = db.scalar(select(User).where(User.phone == normalized))
    password_hash = user.password_hash if user else _UNKNOWN_USER_HASH
    password_is_correct = verify_password(password, password_hash)

    if user is None or not password_is_correct or not user.is_active:
        return None
    return user


def start_session(db: Session, user: User) -> str:
    """Log a user in and return the secret code for the browser's cookie."""
    now = utc_now()
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))

    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            user_id=user.id,
            token_hash=_hash_token(token),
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
            LoginSession.token_hash == _hash_token(token),
            LoginSession.expires_at > utc_now(),
            User.is_active,
        )
    )


def end_session(db: Session, token: str) -> None:
    """Log out the browser holding this code."""
    db.execute(delete(LoginSession).where(LoginSession.token_hash == _hash_token(token)))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
