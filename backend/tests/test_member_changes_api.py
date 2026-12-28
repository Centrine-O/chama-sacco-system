import pytest
from conftest import PASSWORD
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.service import complete_setup
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group


def member_url(group: Group, membership_id: int) -> str:
    return f"/api/groups/{group.id}/members/{membership_id}"


def own_membership_id(db: Session, user: User) -> int:
    return db.scalars(
        select(Membership.id).where(Membership.user_id == user.id)
    ).one()


@pytest.fixture
def member(db: Session, group: Group) -> Membership:
    added = add_member(db, group.id, "New Member", "0700000006", Role.MEMBER)
    db.commit()
    return added.membership


def test_group_admin_can_change_a_role(
    log_in_as, group: Group, member: Membership
) -> None:
    client = log_in_as(Role.ADMIN)

    response = client.patch(member_url(group, member.id), json={"role": "secretary"})

    assert response.status_code == 200
    members = client.get(f"/api/groups/{group.id}/members").json()
    assert {m["full_name"]: m["role"] for m in members}["New Member"] == "secretary"


def test_removed_member_is_unlisted_but_kept_in_history(
    log_in_as, db: Session, group: Group, member: Membership
) -> None:
    client = log_in_as(Role.ADMIN)

    assert client.delete(member_url(group, member.id)).status_code == 204

    members = client.get(f"/api/groups/{group.id}/members").json()
    assert "New Member" not in [m["full_name"] for m in members]
    db.refresh(member)
    assert member.is_active is False


@pytest.mark.parametrize("role", [Role.TREASURER, Role.SECRETARY, Role.MEMBER])
def test_only_the_group_admin_can_change_or_remove(
    log_in_as, group: Group, member: Membership, role: Role
) -> None:
    client = log_in_as(role)
    url = member_url(group, member.id)

    assert client.patch(url, json={"role": "admin"}).status_code == 403
    assert client.delete(url).status_code == 403


# In the next two tests the group has a second admin, but one who has not chosen
# a password yet, so they could not run the group.


def test_last_working_admin_cannot_step_down(
    log_in_as, db: Session, group: Group, user: User
) -> None:
    client = log_in_as(Role.ADMIN)

    response = client.patch(
        member_url(group, own_membership_id(db, user)), json={"role": "member"}
    )

    assert response.status_code == 400
    assert "needs another admin" in response.json()["detail"]


def test_last_working_admin_cannot_leave(
    log_in_as, db: Session, group: Group, user: User
) -> None:
    client = log_in_as(Role.ADMIN)

    response = client.delete(member_url(group, own_membership_id(db, user)))

    assert response.status_code == 400


def test_admin_can_step_down_when_another_admin_is_ready(
    log_in_as, db: Session, group: Group, user: User
) -> None:
    client = log_in_as(Role.ADMIN)
    second = add_member(db, group.id, "Second Admin", "0700000008", Role.ADMIN)
    complete_setup(db, "0700000008", second.setup_code, PASSWORD)
    db.commit()

    response = client.patch(
        member_url(group, own_membership_id(db, user)), json={"role": "member"}
    )

    assert response.status_code == 200


def test_members_of_another_group_cannot_be_changed(
    log_in_as, db: Session, group: Group
) -> None:
    client = log_in_as(Role.ADMIN)
    _, outsider = create_group(db, "Test SACCO", "Other Admin", "0700000007")
    db.commit()
    url = member_url(group, outsider.membership.id)

    assert client.patch(url, json={"role": "member"}).status_code == 400
    assert client.delete(url).status_code == 400
