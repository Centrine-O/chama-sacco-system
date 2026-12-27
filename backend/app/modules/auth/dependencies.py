"""Shared pieces that let any API route require a logged-in user."""

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.auth.service import find_session_user

SESSION_COOKIE = "sacco_session"

DbSession = Annotated[Session, Depends(get_db)]
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_current_user(db: DbSession, token: SessionToken = None) -> User:
    """Return the logged-in user, or refuse the request."""
    user = find_session_user(db, token) if token else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_system_admin(user: CurrentUser) -> User:
    """Return the logged-in user if they run the whole system."""
    if not user.is_system_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a system admin can do this")
    return user


SystemAdmin = Annotated[User, Depends(get_system_admin)]
