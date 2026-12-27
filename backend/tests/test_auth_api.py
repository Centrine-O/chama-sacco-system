from conftest import PASSWORD, PHONE
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.auth.dependencies import SESSION_COOKIE
from app.modules.auth.models import User
from app.modules.auth.service import MAX_LOGIN_FAILURES


def log_in(client: TestClient, phone: str = PHONE, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"phone": phone, "password": password})


def test_login_returns_the_user_and_a_protected_cookie(
    client: TestClient, user: User
) -> None:
    response = log_in(client)

    assert response.status_code == 200
    assert response.json() == {
        "id": user.id,
        "full_name": "Test Member",
        "phone": PHONE,
        "is_system_admin": False,
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=strict" in cookie


def test_login_is_remembered(client: TestClient, user: User) -> None:
    log_in(client)

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["phone"] == PHONE


def test_failed_login_does_not_reveal_which_detail_was_wrong(
    client: TestClient, user: User
) -> None:
    wrong_password = log_in(client, password="wrong-password")
    unknown_phone = log_in(client, phone="0700000002")

    assert wrong_password.status_code == unknown_phone.status_code == 401
    assert wrong_password.json() == unknown_phone.json()
    assert SESSION_COOKIE not in client.cookies


def test_login_explains_a_phone_number_with_a_missing_digit(
    client: TestClient, user: User
) -> None:
    response = log_in(client, phone="070000001")

    assert response.status_code == 400
    assert "Kenyan mobile number" in response.json()["detail"]


def test_repeated_wrong_passwords_are_blocked(client: TestClient, user: User) -> None:
    for _ in range(MAX_LOGIN_FAILURES):
        assert log_in(client, password="wrong-password").status_code == 401

    response = log_in(client)

    assert response.status_code == 429
    assert "wait 15 minutes" in response.json()["detail"]


def test_me_requires_login(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_logout_makes_the_old_cookie_useless(client: TestClient, user: User) -> None:
    log_in(client)
    old_code = client.cookies[SESSION_COOKIE]

    assert client.post("/api/auth/logout").status_code == 204
    assert SESSION_COOKIE not in client.cookies

    response = client.get(
        "/api/auth/me", headers={"Cookie": f"{SESSION_COOKIE}={old_code}"}
    )
    assert response.status_code == 401


def test_deactivated_user_is_cut_off_at_once(
    client: TestClient, db: Session, user: User
) -> None:
    log_in(client)
    user.is_active = False
    db.commit()

    assert client.get("/api/auth/me").status_code == 401
