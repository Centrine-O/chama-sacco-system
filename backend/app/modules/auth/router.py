"""API routes for logging in, logging out and choosing a first password."""

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.orm import Session

from app.modules.auth.dependencies import (
    SESSION_COOKIE,
    CurrentUser,
    DbSession,
    SessionToken,
)
from app.modules.auth.models import User
from app.modules.auth.service import (
    MAX_PASSWORD_LENGTH,
    SESSION_LIFETIME,
    TooManyAttemptsError,
    authenticate,
    complete_setup,
    end_session,
    start_session,
)

router = APIRouter(prefix="/api/auth", tags=["login"])


class LoginRequest(BaseModel):
    phone: str = Field(max_length=30)
    password: SecretStr = Field(max_length=MAX_PASSWORD_LENGTH)


class SetupRequest(BaseModel):
    phone: str = Field(max_length=30)
    code: str = Field(max_length=30)
    new_password: SecretStr = Field(max_length=MAX_PASSWORD_LENGTH)


class UserResponse(BaseModel):
    """What the browser may know about a user. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    is_system_admin: bool


@router.post("/login", response_model=UserResponse)
def login(details: LoginRequest, response: Response, db: DbSession) -> User:
    try:
        user = authenticate(db, details.phone, details.password.get_secret_value())
    except TooManyAttemptsError:
        raise _too_many_attempts() from None
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if user is None:
        db.commit()  # Keep the record of this wrong attempt.
        # The same message every time, so it never reveals who has an account.
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Wrong phone number or password"
        )

    _log_in(db, user, response)
    return user


@router.post("/setup", response_model=UserResponse)
def setup(details: SetupRequest, response: Response, db: DbSession) -> User:
    """Choose a first password with a one-time setup code, then log in."""
    try:
        user = complete_setup(
            db, details.phone, details.code, details.new_password.get_secret_value()
        )
    except TooManyAttemptsError:
        raise _too_many_attempts() from None
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if user is None:
        db.commit()  # Keep the record of this wrong attempt.
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Wrong phone number or setup code, or the code has expired",
        )

    _log_in(db, user, response)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, token: SessionToken = None) -> None:
    if token:
        end_session(db, token)
        db.commit()
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=True, samesite="strict"
    )


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> User:
    return user


def _log_in(db: Session, user: User, response: Response) -> None:
    """Save everything done so far, and give the browser its login cookie."""
    token = start_session(db, user)
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,  # Page scripts cannot read it.
        secure=True,  # Sent over HTTPS only. Browsers also allow localhost.
        samesite="strict",  # Not sent with requests from other websites.
    )


def _too_many_attempts() -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Too many wrong attempts. Please wait 15 minutes and try again.",
    )
