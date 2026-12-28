from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import utc_now
from app.modules.contributions.dues import record_group_dues
from app.modules.contributions.models import (
    ContributionDue,
    ContributionPlan,
    Frequency,
    Purpose,
)
from app.modules.contributions.schedule import kenyan_date
from app.modules.contributions.service import create_plan
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group, remove_member

MEMBER_PHONE = "0700000006"


@pytest.fixture
def plan(db: Session, group: Group) -> ContributionPlan:
    return create_plan(
        db,
        group.id,
        name="Monthly savings",
        purpose=Purpose.SAVINGS,
        amount_cents=100_050,
        frequency=Frequency.MONTHLY,
        due_day=5,
        starts_on=date(2025, 1, 1),
    )


@pytest.fixture
def member(db: Session, group: Group) -> Membership:
    """An ordinary member who joined on 10 June 2025."""
    added = add_member(db, group.id, "New Member", MEMBER_PHONE, Role.MEMBER)
    added.membership.created_at = datetime(2025, 6, 10, 9, 0)
    db.flush()
    return added.membership


def dues(db: Session, member: Membership) -> list[tuple[date, int]]:
    return [
        (due.due_on, due.amount_cents)
        for due in db.scalars(
            select(ContributionDue)
            .where(ContributionDue.membership_id == member.id)
            .order_by(ContributionDue.due_on)
        )
    ]


def test_member_owes_the_exact_amount_on_each_due_date(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    record_group_dues(db, group.id, date(2025, 8, 5))

    assert dues(db, member) == [
        (date(2025, 7, 5), 100_050),
        (date(2025, 8, 5), 100_050),
    ]


def test_recording_again_adds_only_what_is_new(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    record_group_dues(db, group.id, date(2025, 7, 31))
    record_group_dues(db, group.id, date(2025, 7, 31))
    assert len(dues(db, member)) == 1

    record_group_dues(db, group.id, date(2025, 8, 31))
    assert len(dues(db, member)) == 2


def test_changing_the_amount_does_not_change_what_was_already_owed(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    record_group_dues(db, group.id, date(2025, 7, 31))
    plan.amount_cents = 200_000
    record_group_dues(db, group.id, date(2025, 8, 31))

    assert dues(db, member) == [
        (date(2025, 7, 5), 100_050),
        (date(2025, 8, 5), 200_000),
    ]


def test_stopped_contributions_are_no_longer_owed(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    record_group_dues(db, group.id, date(2025, 7, 31))
    plan.is_active = False
    record_group_dues(db, group.id, date(2025, 8, 31))

    assert len(dues(db, member)) == 1


def test_other_groups_are_not_affected(
    db: Session, group: Group, plan: ContributionPlan
) -> None:
    other, admin = create_group(db, "Other Chama", "Other Admin", "0700000007")
    admin.membership.created_at = datetime(2025, 6, 10, 9, 0)
    db.flush()

    record_group_dues(db, group.id, date(2025, 8, 31))
    record_group_dues(db, other.id, date(2025, 8, 31))

    assert dues(db, admin.membership) == []


def test_someone_who_leaves_still_owes_up_to_that_day(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    remove_member(db, group.id, member.id)
    owed_when_leaving = dues(db, member)

    assert owed_when_leaving[0] == (date(2025, 7, 5), 100_050)
    assert owed_when_leaving[-1][0] <= kenyan_date(utc_now())

    record_group_dues(db, group.id, kenyan_date(utc_now()) + timedelta(days=90))
    assert dues(db, member) == owed_when_leaving


def test_someone_who_comes_back_owes_nothing_for_the_time_away(
    db: Session, group: Group, plan: ContributionPlan, member: Membership
) -> None:
    # They left in July 2025, after one due date, and came back in October.
    record_group_dues(db, group.id, date(2025, 7, 31))
    member.is_active = False
    db.flush()
    add_member(db, group.id, "New Member", MEMBER_PHONE, Role.MEMBER)
    assert member.rejoined_at is not None
    member.rejoined_at = datetime(2025, 10, 20, 9, 0)
    db.flush()

    record_group_dues(db, group.id, date(2025, 11, 30))

    assert [due_on for due_on, _ in dues(db, member)] == [
        date(2025, 7, 5),
        date(2025, 11, 5),
    ]
