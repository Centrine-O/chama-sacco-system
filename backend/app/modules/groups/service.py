"""Group rules: creating groups and adding people to them.

Functions here never commit. The API route commits once everything succeeds.
They raise ValueError with a clear reason when something is not allowed.
"""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User, utc_now
from app.modules.auth.service import create_user, issue_setup_code, normalize_phone
from app.modules.contributions.dues import record_member_dues
from app.modules.contributions.schedule import kenyan_date
from app.modules.groups.models import Group, Membership, Role


class NotAllowedError(Exception):
    """The person's role does not let them do this. The message says why."""


@dataclass(frozen=True)
class AddedMember:
    user: User
    membership: Membership
    # Only for people who are new to the system. Shown once, never stored.
    setup_code: str | None


def create_group(
    db: Session, name: str, admin_name: str, admin_phone: str
) -> tuple[Group, AddedMember]:
    """Create a group and appoint its first admin."""
    name = " ".join(name.split())
    if not 1 <= len(name) <= 120:
        raise ValueError("Enter a group name of up to 120 characters")
    if db.scalar(select(Group.id).where(func.lower(Group.name) == name.lower())):
        raise ValueError("A group with that name already exists")

    group = Group(name=name)
    db.add(group)
    db.flush()
    return group, add_member(db, group.id, admin_name, admin_phone, Role.ADMIN)


def add_member(
    db: Session, group_id: int, full_name: str, phone: str, role: Role
) -> AddedMember:
    """Add someone to a group, creating their account if they have none.

    A person who already has an account keeps it, and no setup code is given.
    Otherwise an officer of one group could take over an account that another
    group created but its owner has not set up yet.
    """
    user = db.scalar(select(User).where(User.phone == normalize_phone(phone)))
    setup_code = None
    if user is None:
        user = create_user(db, full_name, phone, None)
        setup_code = issue_setup_code(db, user)
    elif not user.is_active:
        raise ValueError("That person's account has been deactivated")

    membership = db.scalar(
        select(Membership).where(
            Membership.group_id == group_id, Membership.user_id == user.id
        )
    )
    if membership is None:
        membership = Membership(group_id=group_id, user_id=user.id, role=role)
        db.add(membership)
    elif membership.is_active:
        raise ValueError("That person is already in this group")
    else:
        # Someone who left is coming back, so their history stays connected.
        membership.is_active = True
        membership.role = role
        membership.rejoined_at = utc_now()

    db.flush()
    return AddedMember(user=user, membership=membership, setup_code=setup_code)


def replace_setup_code(
    db: Session, officer: Membership, membership_id: int
) -> AddedMember:
    """Give a new setup code to a member of the officer's group who lost theirs.

    Whoever holds a code can take over an account that is not set up yet, so:
    - a secretary can only do this for ordinary members, not for officers
    - it is refused if the person is also in another group, because the code
      would open that group's records too.
    """
    membership, user = find_member(db, officer.group_id, membership_id)
    if officer.role != Role.ADMIN and membership.role != Role.MEMBER:
        raise NotAllowedError("Only the group admin can do this for an officer")

    group_count = db.scalar(
        select(func.count())
        .select_from(Membership)
        .where(Membership.user_id == user.id)
    )
    if group_count > 1:
        raise ValueError(
            "This person is also in another group. Ask the system admin for help"
        )

    setup_code = issue_setup_code(db, user)
    return AddedMember(user=user, membership=membership, setup_code=setup_code)


def change_role(
    db: Session, group_id: int, membership_id: int, role: Role
) -> tuple[Membership, User]:
    """Give a member a different role in the group."""
    membership, user = find_member(db, group_id, membership_id)
    if role != Role.ADMIN:
        _keep_one_admin(db, membership)
    membership.role = role
    db.flush()
    return membership, user


def remove_member(db: Session, group_id: int, membership_id: int) -> None:
    """End someone's membership. Their history, and what they owe, is kept."""
    membership, _ = find_member(db, group_id, membership_id)
    _keep_one_admin(db, membership)
    record_member_dues(db, membership, kenyan_date(utc_now()))
    membership.is_active = False
    db.flush()


def find_member(
    db: Session, group_id: int, membership_id: int
) -> tuple[Membership, User]:
    """Find someone who is currently in this group."""
    row = db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.id == membership_id,
            Membership.group_id == group_id,
            Membership.is_active,
        )
    ).one_or_none()
    if row is None:
        raise ValueError("That person is not in this group")
    return row[0], row[1]


def _keep_one_admin(db: Session, leaving: Membership) -> None:
    """Refuse a change that would leave the group with no admin able to log in."""
    if leaving.role != Role.ADMIN:
        return
    another_admin = db.scalar(
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.group_id == leaving.group_id,
            Membership.id != leaving.id,
            Membership.role == Role.ADMIN,
            Membership.is_active,
            User.is_active,
            User.password_hash.is_not(None),
        )
        .limit(1)
    )
    if another_admin is None:
        raise ValueError(
            "The group needs another admin who has chosen a password first"
        )
