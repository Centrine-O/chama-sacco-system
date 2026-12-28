import pytest
from conftest import PHONE
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group

SPOUSE = {"full_name": "Test Spouse", "relationship": "Spouse", "phone": "0700000010"}
CHILD = {"full_name": "Test Child", "relationship": "Child", "phone": None}


def kin_url(group: Group, membership_id: int) -> str:
    return f"/api/groups/{group.id}/members/{membership_id}/next-of-kin"


def own_membership_id(db: Session, user: User) -> int:
    return db.scalars(
        select(Membership.id).where(Membership.user_id == user.id)
    ).one()


@pytest.fixture
def other_member(db: Session, group: Group) -> Membership:
    added = add_member(db, group.id, "Other Member", "0700000006", Role.MEMBER)
    db.commit()
    return added.membership


def test_member_records_their_own_next_of_kin(
    log_in_as, db: Session, group: Group, user: User
) -> None:
    client = log_in_as(Role.MEMBER)
    url = kin_url(group, own_membership_id(db, user))

    assert client.put(url, json={"people": [SPOUSE, CHILD]}).status_code == 200

    saved = client.get(url).json()
    assert saved["people"] == [{**SPOUSE, "phone": "+254700000010"}, CHILD]
    assert saved["updated_by"] == "Test Member"
    assert saved["updated_at"].endswith("Z")


@pytest.mark.parametrize("role", [Role.ADMIN, Role.SECRETARY])
def test_admin_and_secretary_can_fill_it_in_for_a_member(
    log_in_as, group: Group, other_member: Membership, role: Role
) -> None:
    client = log_in_as(role)
    url = kin_url(group, other_member.id)

    assert client.put(url, json={"people": [SPOUSE]}).status_code == 200
    assert client.get(url).json()["updated_by"] == "Test Member"


@pytest.mark.parametrize("role", [Role.TREASURER, Role.MEMBER])
def test_nobody_else_can_see_or_change_it(
    log_in_as, group: Group, other_member: Membership, role: Role
) -> None:
    client = log_in_as(role)
    url = kin_url(group, other_member.id)

    assert client.get(url).status_code == 403
    assert client.put(url, json={"people": [SPOUSE]}).status_code == 403


def test_saving_replaces_the_earlier_list(
    log_in_as, group: Group, other_member: Membership
) -> None:
    client = log_in_as(Role.ADMIN)
    url = kin_url(group, other_member.id)
    client.put(url, json={"people": [SPOUSE]})

    client.put(url, json={"people": [CHILD]})

    assert client.get(url).json()["people"] == [CHILD]


@pytest.mark.parametrize(
    "people",
    [
        [],
        [CHILD] * 6,
        [{**CHILD, "full_name": "  "}],
        [{**CHILD, "relationship": ""}],
        [{**CHILD, "phone": "12345"}],
    ],
)
def test_bad_details_are_refused_and_the_old_list_is_kept(
    log_in_as, group: Group, other_member: Membership, people: list[dict]
) -> None:
    client = log_in_as(Role.ADMIN)
    url = kin_url(group, other_member.id)
    client.put(url, json={"people": [CHILD]})

    assert client.put(url, json={"people": people}).status_code == 400
    assert client.get(url).json()["people"] == [CHILD]


def test_each_group_keeps_its_own_record(
    log_in_as, db: Session, group: Group, user: User
) -> None:
    client = log_in_as(Role.MEMBER)
    first_id = own_membership_id(db, user)
    second_group, second = create_group(db, "Test SACCO", user.full_name, PHONE)
    db.commit()

    client.put(kin_url(group, first_id), json={"people": [SPOUSE]})

    assert client.get(kin_url(second_group, second.membership.id)).json() == {
        "people": [],
        "updated_by": None,
        "updated_at": None,
    }


def test_officers_cannot_reach_members_of_another_group(
    log_in_as, db: Session, group: Group
) -> None:
    client = log_in_as(Role.ADMIN)
    _, outsider = create_group(db, "Test SACCO", "Other Admin", "0700000007")
    db.commit()
    url = kin_url(group, outsider.membership.id)

    assert client.get(url).status_code == 400
    assert client.put(url, json={"people": [SPOUSE]}).status_code == 400
