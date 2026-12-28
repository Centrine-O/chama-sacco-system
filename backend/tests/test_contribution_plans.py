from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.modules.contributions.models import ContributionPlan, Frequency, Purpose
from app.modules.contributions.service import (
    create_plan,
    list_plans,
    set_share_price,
)
from app.modules.groups.models import Group
from app.modules.groups.service import create_group

MONTHLY_SAVINGS = {
    "name": "Monthly savings",
    "purpose": Purpose.SAVINGS,
    "amount_cents": 100_000,
    "frequency": Frequency.MONTHLY,
    "due_day": 5,
    "starts_on": date(2027, 1, 1),
    "fine_cents": 10_000,
    "grace_days": 5,
}


def add_plan(db: Session, group: Group, **changes) -> ContributionPlan:
    return create_plan(db, group.id, **{**MONTHLY_SAVINGS, **changes})


def test_plan_is_saved_with_exact_cents(db: Session, group: Group) -> None:
    plan = add_plan(db, group, name="  Monthly   savings ", amount_cents=100_050)
    db.commit()
    db.expire_all()

    assert list_plans(db, group.id) == [plan]
    assert plan.name == "Monthly savings"
    assert plan.amount_cents == 100_050
    assert plan.fine_cents == 10_000
    assert plan.grace_days == 5


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"name": "  "}, "contribution name"),
        ({"name": "x" * 81}, "contribution name"),
        ({"amount_cents": 0}, "amount"),
        ({"amount_cents": -100}, "amount"),
        ({"amount_cents": 1_000_000_001}, "amount"),
        ({"fine_cents": -1}, "fine"),
        ({"fine_cents": 1_000_000_001}, "fine"),
        ({"grace_days": -1}, "extra days"),
        ({"grace_days": 29}, "extra days"),
        ({"due_day": 0}, "day of the month"),
        ({"due_day": 29}, "day of the month"),
        ({"frequency": Frequency.WEEKLY, "due_day": 0}, "day of the week"),
        ({"frequency": Frequency.WEEKLY, "due_day": 8}, "day of the week"),
    ],
)
def test_wrong_details_are_refused(
    db: Session, group: Group, changes: dict, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        add_plan(db, group, **changes)

    assert list_plans(db, group.id) == []


@pytest.mark.parametrize(
    ("frequency", "due_day"),
    [
        (Frequency.WEEKLY, 1),
        (Frequency.WEEKLY, 7),
        (Frequency.MONTHLY, 1),
        (Frequency.MONTHLY, 28),
    ],
)
def test_first_and_last_due_days_are_allowed(
    db: Session, group: Group, frequency: Frequency, due_day: int
) -> None:
    assert add_plan(db, group, frequency=frequency, due_day=due_day).id


def test_fine_is_optional(db: Session, group: Group) -> None:
    assert add_plan(db, group, fine_cents=0, grace_days=0).fine_cents == 0


def test_name_is_used_once_per_group(db: Session, group: Group) -> None:
    plan = add_plan(db, group)
    plan.is_active = False
    db.flush()

    with pytest.raises(ValueError, match="already has a contribution"):
        add_plan(db, group, name="monthly SAVINGS")


def test_each_group_has_its_own_plans(db: Session, group: Group) -> None:
    other, _ = create_group(db, "Other Chama", "Other Admin", "0700000007")
    plan = add_plan(db, group)
    other_plan = add_plan(db, other)

    assert list_plans(db, group.id) == [plan]
    assert list_plans(db, other.id) == [other_plan]


def test_stopped_plans_are_not_listed(db: Session, group: Group) -> None:
    add_plan(db, group).is_active = False
    db.flush()

    assert list_plans(db, group.id) == []


def test_buying_shares_needs_a_share_price(db: Session, group: Group) -> None:
    with pytest.raises(ValueError, match="share price first"):
        add_plan(db, group, name="Share capital", purpose=Purpose.SHARES)

    set_share_price(db, group.id, 10_000)

    plan = add_plan(db, group, name="Share capital", purpose=Purpose.SHARES)
    assert plan.purpose == Purpose.SHARES
    assert group.share_price_cents == 10_000


@pytest.mark.parametrize("price_cents", [0, -100, 1_000_000_001])
def test_wrong_share_price_is_refused(
    db: Session, group: Group, price_cents: int
) -> None:
    with pytest.raises(ValueError, match="share price"):
        set_share_price(db, group.id, price_cents)

    assert group.share_price_cents is None
