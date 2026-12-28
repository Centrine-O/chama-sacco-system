import pytest
from conftest import PASSWORD, PHONE
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.groups.models import Role
from app.modules.groups.service import add_member, create_group

NEW_GROUP = {
    "name": "Test Chama",
    "admin_name": "Group Admin",
    "admin_phone": "0700000005",
}


@pytest.fixture
def member_client(client: TestClient, user: User) -> TestClient:
    """A browser logged in as an ordinary person."""
    client.post("/api/auth/login", json={"phone": PHONE, "password": PASSWORD})
    return client


@pytest.fixture
def admin_client(member_client: TestClient, db: Session, user: User) -> TestClient:
    """A browser logged in as a system admin."""
    user.is_system_admin = True
    db.commit()
    return member_client


def test_system_admin_creates_a_group(admin_client: TestClient) -> None:
    response = admin_client.post("/api/groups", json=NEW_GROUP)

    assert response.status_code == 201
    created = response.json()
    assert created["admin_phone"] == "+254700000005"
    assert created["setup_code"]
    assert admin_client.get("/api/groups").json() == [
        {"id": created["id"], "name": "Test Chama", "role": None, "membership_id": None}
    ]


def test_ordinary_people_cannot_create_groups(member_client: TestClient) -> None:
    assert member_client.post("/api/groups", json=NEW_GROUP).status_code == 403


def test_a_problem_is_explained_and_nothing_is_saved(admin_client: TestClient) -> None:
    bad_phone = {**NEW_GROUP, "admin_phone": "12345"}

    response = admin_client.post("/api/groups", json=bad_phone)

    assert response.status_code == 400
    assert "Kenyan mobile number" in response.json()["detail"]
    assert admin_client.get("/api/groups").json() == []


def test_people_see_only_their_own_groups(
    member_client: TestClient, db: Session, user: User
) -> None:
    own_group, _ = create_group(db, "Test Chama", "Group Admin", "0700000005")
    create_group(db, "Test SACCO", "Group Admin", "0700000005")
    added = add_member(db, own_group.id, user.full_name, PHONE, Role.TREASURER)
    db.commit()

    assert member_client.get("/api/groups").json() == [
        {
            "id": own_group.id,
            "name": "Test Chama",
            "role": "treasurer",
            "membership_id": added.membership.id,
        }
    ]


def test_logged_out_visitors_see_no_groups(client: TestClient) -> None:
    assert client.get("/api/groups").status_code == 401
