from collections.abc import Callable

import pytest
from conftest import PASSWORD, PHONE
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.service import complete_setup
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
        "needs_setup": True,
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


def test_ordinary_members_do_not_see_private_details(log_in_as, group: Group) -> None:
    members = log_in_as(Role.MEMBER).get(f"/api/groups/{group.id}/members").json()

    assert [member["full_name"] for member in members] == ["Group Admin", "Test Member"]
    assert all(member["phone"] is None for member in members)
    assert all(member["needs_setup"] is None for member in members)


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


def new_code_url(group: Group, membership_id: int) -> str:
    return f"/api/groups/{group.id}/members/{membership_id}/setup-code"


def test_group_admin_can_replace_a_lost_code(
    log_in_as, db: Session, group: Group
) -> None:
    client = log_in_as(Role.ADMIN)
    added = add_member(db, group.id, "New Member", "0700000006", Role.TREASURER)
    db.commit()

    response = client.post(new_code_url(group, added.membership.id))

    assert response.status_code == 200
    new_code = response.json()["setup_code"]
    assert complete_setup(db, "0700000006", added.setup_code, PASSWORD) is None
    assert complete_setup(db, "0700000006", new_code, PASSWORD) is added.user


@pytest.mark.parametrize(
    ("officer_role", "member_role", "expected"),
    [
        (Role.SECRETARY, Role.MEMBER, 200),
        (Role.SECRETARY, Role.TREASURER, 403),
        (Role.TREASURER, Role.MEMBER, 403),
    ],
)
def test_who_can_replace_a_code(
    log_in_as,
    db: Session,
    group: Group,
    officer_role: Role,
    member_role: Role,
    expected: int,
) -> None:
    client = log_in_as(officer_role)
    added = add_member(db, group.id, "New Member", "0700000006", member_role)
    db.commit()

    response = client.post(new_code_url(group, added.membership.id))

    assert response.status_code == expected


def test_no_new_code_for_someone_in_two_groups(
    log_in_as, db: Session, group: Group
) -> None:
    client = log_in_as(Role.ADMIN)
    added = add_member(db, group.id, "New Member", "0700000006", Role.MEMBER)
    create_group(db, "Test SACCO", "New Member", "0700000006")
    db.commit()

    response = client.post(new_code_url(group, added.membership.id))

    assert response.status_code == 400
    assert "another group" in response.json()["detail"]


def test_no_new_code_for_someone_who_has_a_password(log_in_as, group: Group) -> None:
    client = log_in_as(Role.ADMIN)
    members = client.get(f"/api/groups/{group.id}/members").json()
    own_id = next(m["id"] for m in members if m["full_name"] == "Test Member")

    response = client.post(new_code_url(group, own_id))

    assert response.status_code == 400
    assert "already chosen a password" in response.json()["detail"]


def test_no_new_code_for_a_member_of_another_group(
    log_in_as, db: Session, group: Group
) -> None:
    client = log_in_as(Role.ADMIN)
    _, outsider = create_group(db, "Test SACCO", "Other Admin", "0700000007")
    db.commit()

    response = client.post(new_code_url(group, outsider.membership.id))

    assert response.status_code == 400
    assert response.json()["detail"] == "That person is not in this group"
