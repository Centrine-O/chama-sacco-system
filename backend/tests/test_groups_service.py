import pytest
from conftest import PASSWORD, PHONE
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.auth.service import complete_setup
from app.modules.groups.models import Group, Role
from app.modules.groups.service import add_member, create_group

ADMIN_PHONE = "+254700000005"
MEMBER_PHONE = "+254700000006"


@pytest.fixture
def group(db: Session) -> Group:
    group, _ = create_group(db, "Test Chama", "Group Admin", ADMIN_PHONE)
    db.commit()
    return group


def test_new_group_gets_an_admin_who_can_set_up_their_account(db: Session) -> None:
    group, admin = create_group(db, "  Test   Chama ", "Group Admin", "0700000005")

    assert group.name == "Test Chama"
    assert admin.membership.group_id == group.id
    assert admin.membership.role == Role.ADMIN
    assert admin.setup_code is not None
    assert complete_setup(db, ADMIN_PHONE, admin.setup_code, PASSWORD) is admin.user


@pytest.mark.parametrize(
    ("name", "reason"), [("  ", "group name"), ("test  CHAMA", "already exists")]
)
def test_group_name_must_be_filled_in_and_unique(
    db: Session, group: Group, name: str, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        create_group(db, name, "Someone Else", MEMBER_PHONE)


def test_existing_person_keeps_their_account(
    db: Session, group: Group, user: User
) -> None:
    added = add_member(db, group.id, "Another Name", PHONE, Role.MEMBER)

    assert added.user is user
    assert added.user.full_name == "Test Member"
    assert added.setup_code is None


def test_second_group_gets_no_code_for_an_unfinished_account(
    db: Session, group: Group
) -> None:
    add_member(db, group.id, "New Member", MEMBER_PHONE, Role.MEMBER)

    _, added = create_group(db, "Test SACCO", "New Member", MEMBER_PHONE)

    assert added.setup_code is None


def test_person_cannot_be_added_twice(db: Session, group: Group) -> None:
    add_member(db, group.id, "New Member", MEMBER_PHONE, Role.MEMBER)

    with pytest.raises(ValueError, match="already in this group"):
        add_member(db, group.id, "New Member", MEMBER_PHONE, Role.TREASURER)


def test_person_who_left_can_come_back(db: Session, group: Group) -> None:
    first = add_member(db, group.id, "New Member", MEMBER_PHONE, Role.TREASURER)
    first.membership.is_active = False
    db.commit()

    again = add_member(db, group.id, "New Member", MEMBER_PHONE, Role.MEMBER)

    assert again.membership is first.membership
    assert again.membership.is_active is True
    assert again.membership.role == Role.MEMBER


def test_deactivated_account_cannot_be_added(
    db: Session, group: Group, user: User
) -> None:
    user.is_active = False
    db.commit()

    with pytest.raises(ValueError, match="deactivated"):
        add_member(db, group.id, "Test Member", PHONE, Role.MEMBER)
