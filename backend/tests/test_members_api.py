from collections.abc import Callable

import pytest
from conftest import PASSWORD, PHONE
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.groups.models import Group, Role
from app.modules.groups.service import add_member, create_group

NEW_PERSON = {"full_name": "New Member", "phone": "0700000006"}


@pytest.fixture
def group(db: Session) -> Group:
    group, _ = create_group(db, "Test Chama", "Group Admin", "0700000005")
    db.commit()
    return group


@pytest.fixture
def log_in_as(
    client: TestClient, db: Session, group: Group, user: User
) -> Callable[[Role], TestClient]:
    """Give the test user a role in the group, and log them in."""

    def log_in(role: Role) -> TestClient:
        add_member(db, group.id, user.full_name, PHONE, role)
        db.commit()
        client.post("/api/auth/login", json={"phone": PHONE, "password": PASSWORD})
        return client

    return log_in


def test_group_admin_can_appoint_a_treasurer(log_in_as, group: Group) -> None:
    client = log_in_as(Role.ADMIN)

    response = client.post(
        f"/api/groups/{group.id}/members", json={**NEW_PERSON, "role": "treasurer"}
    )

    assert response.status_code == 201
    added = response.json()
    assert added["role"] == "treasurer"
    assert added["setup_code"]
    members = client.get(f"/api/groups/{group.id}/members").json()
    assert {
        "id": added["id"],
        "full_name": "New Member",
        "role": "treasurer",
        "phone": "+254700000006",
    } in members


def test_secretary_can_add_an_ordinary_member(log_in_as, group: Group) -> None:
    response = log_in_as(Role.SECRETARY).post(
        f"/api/groups/{group.id}/members", json=NEW_PERSON
    )

    assert response.status_code == 201
    assert response.json()["role"] == "member"


@pytest.mark.parametrize("role", ["admin", "treasurer", "secretary"])
def test_secretary_cannot_appoint_officers(log_in_as, group: Group, role: str) -> None:
    response = log_in_as(Role.SECRETARY).post(
        f"/api/groups/{group.id}/members", json={**NEW_PERSON, "role": role}
    )

    assert response.status_code == 403


@pytest.mark.parametrize("role", [Role.TREASURER, Role.MEMBER])
def test_other_roles_cannot_add_members(log_in_as, group: Group, role: Role) -> None:
    response = log_in_as(role).post(f"/api/groups/{group.id}/members", json=NEW_PERSON)

    assert response.status_code == 403


def test_adding_someone_twice_is_explained(log_in_as, group: Group) -> None:
    client = log_in_as(Role.ADMIN)
    client.post(f"/api/groups/{group.id}/members", json=NEW_PERSON)

    response = client.post(f"/api/groups/{group.id}/members", json=NEW_PERSON)

    assert response.status_code == 400
    assert response.json()["detail"] == "That person is already in this group"


def test_ordinary_members_do_not_see_phone_numbers(log_in_as, group: Group) -> None:
    members = log_in_as(Role.MEMBER).get(f"/api/groups/{group.id}/members").json()

    assert [member["full_name"] for member in members] == ["Group Admin", "Test Member"]
    assert all(member["phone"] is None for member in members)


def test_officers_see_phone_numbers(log_in_as, group: Group) -> None:
    members = log_in_as(Role.TREASURER).get(f"/api/groups/{group.id}/members").json()

    assert [member["phone"] for member in members] == ["+254700000005", PHONE]


def test_people_who_left_are_not_listed(log_in_as, db: Session, group: Group) -> None:
    client = log_in_as(Role.ADMIN)
    left = add_member(db, group.id, "Former Member", "0700000006", Role.MEMBER)
    left.membership.is_active = False
    db.commit()

    members = client.get(f"/api/groups/{group.id}/members").json()

    assert "Former Member" not in [member["full_name"] for member in members]


def test_outsiders_cannot_see_members(
    client: TestClient, group: Group, user: User
) -> None:
    client.post("/api/auth/login", json={"phone": PHONE, "password": PASSWORD})

    assert client.get(f"/api/groups/{group.id}/members").status_code == 403
