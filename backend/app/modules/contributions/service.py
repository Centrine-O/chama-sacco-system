"""Contribution rules: what a group collects, and its share price.

Functions here never commit. The API route commits once everything succeeds.
They raise ValueError with a clear reason when something is not allowed.
"""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.contributions.models import ContributionPlan, Frequency, Purpose
from app.modules.groups.models import Group

# KES 10,000,000. Catches typing mistakes such as extra zeros.
MAX_AMOUNT_CENTS = 1_000_000_000
MAX_GRACE_DAYS = 28


def set_share_price(db: Session, group_id: int, price_cents: int) -> Group:
    """Set what one share costs in this group."""
    group = _find_group(db, group_id)
    if not 0 < price_cents <= MAX_AMOUNT_CENTS:
        raise ValueError("Enter a share price from KES 0.01 to KES 10,000,000")
    group.share_price_cents = price_cents
    db.flush()
    return group


def create_plan(
    db: Session,
    group_id: int,
    *,
    name: str,
    purpose: Purpose,
    amount_cents: int,
    frequency: Frequency,
    due_day: int,
    starts_on: date,
    fine_cents: int = 0,
    grace_days: int = 0,
) -> ContributionPlan:
    """Set up a regular contribution that everyone in the group owes."""
    group = _find_group(db, group_id)
    name = " ".join(name.split())
    if not 1 <= len(name) <= 80:
        raise ValueError("Enter a contribution name of up to 80 characters")
    if not 0 < amount_cents <= MAX_AMOUNT_CENTS:
        raise ValueError("Enter an amount from KES 0.01 to KES 10,000,000")
    if not 0 <= fine_cents <= MAX_AMOUNT_CENTS:
        raise ValueError("Enter a fine from KES 0 to KES 10,000,000")
    if not 0 <= grace_days <= MAX_GRACE_DAYS:
        raise ValueError("Enter 0 to 28 extra days")
    if frequency == Frequency.WEEKLY and not 1 <= due_day <= 7:
        raise ValueError("Choose a day of the week")
    if frequency == Frequency.MONTHLY and not 1 <= due_day <= 28:
        raise ValueError("Choose a day of the month from 1 to 28")
    if purpose == Purpose.SHARES and group.share_price_cents is None:
        raise ValueError("Set the group's share price first")

    # Stopped contributions count too, so old records are never confused.
    if db.scalar(
        select(ContributionPlan.id).where(
            ContributionPlan.group_id == group_id,
            func.lower(ContributionPlan.name) == name.lower(),
        )
    ):
        raise ValueError("This group already has a contribution with that name")

    plan = ContributionPlan(
        group_id=group_id,
        name=name,
        purpose=purpose,
        amount_cents=amount_cents,
        frequency=frequency,
        due_day=due_day,
        starts_on=starts_on,
        fine_cents=fine_cents,
        grace_days=grace_days,
    )
    db.add(plan)
    db.flush()
    return plan


def list_plans(db: Session, group_id: int) -> list[ContributionPlan]:
    """The contributions this group is collecting now, oldest first."""
    return list(
        db.scalars(
            select(ContributionPlan)
            .where(ContributionPlan.group_id == group_id, ContributionPlan.is_active)
            .order_by(ContributionPlan.id)
        )
    )


def _find_group(db: Session, group_id: int) -> Group:
    group = db.get(Group, group_id)
    if group is None:
        raise ValueError("That group does not exist")
    return group
