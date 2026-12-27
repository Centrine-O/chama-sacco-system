"""Tables for user accounts and login."""

from datetime import UTC, datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utc_now() -> datetime:
    """Current UTC time without a timezone, because SQLite cannot store one."""
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    """One login account per person.

    There is no treasurer or secretary role here: roles belong to each group,
    so they are stored with the person's membership of that group.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    # International format, e.g. +254700000001. Used to log in.
    phone: Mapped[str] = mapped_column(String(16), unique=True)
    # Empty until the person chooses a password with their setup code.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    # Runs the whole system, e.g. creates groups. Not a role inside a group.
    is_system_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class SetupCode(Base):
    """A one-time code that lets a new person choose their own password.

    Each person has at most one. It is deleted once used.
    """

    __tablename__ = "setup_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    # SHA-256 of the code. The code itself is shown once and not stored.
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    expires_at: Mapped[datetime]


class LoginSession(Base):
    """One logged-in browser. Deleting the row logs that browser out."""

    __tablename__ = "login_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # SHA-256 of the code in the browser's cookie. The code itself is not stored.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    expires_at: Mapped[datetime]


class LoginFailure(Base):
    """One wrong login attempt, kept briefly to slow down password guessing.

    Numbers without an account are counted too. Otherwise being blocked would
    reveal which numbers have accounts.
    """

    __tablename__ = "login_failures"

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(16), index=True)
    failed_at: Mapped[datetime] = mapped_column(default=utc_now)
