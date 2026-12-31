"""Working out who has paid, who is behind and who has paid ahead.

Nothing here is stored. It is always worked out from the dues and the payments,
so the figures can never disagree with the records.

Functions here never commit. The API route commits once everything succeeds.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.contributions.dues import record_group_dues
from app.modules.contributions.models import ContributionDue, ContributionPayment
from app.modules.contributions.service import list_plans
from app.modules.groups.models import Membership


@dataclass(frozen=True)
class DueStatus:
    """One due date, and how much of it has been paid."""

    due_on: date
    amount_cents: int
    paid_cents: int


@dataclass(frozen=True)
class Account:
    """Where one member stands with one contribution."""

    membership_id: int
    plan_id: int
    # Oldest first.
    dues: list[DueStatus]
    paid_cents: int

    @property
    def owed_cents(self) -> int:
        """Everything that has fallen due so far, paid or not."""
        return sum(due.amount_cents for due in self.dues)

    @property
    def behind_cents(self) -> int:
        return max(self.owed_cents - self.paid_cents, 0)

    @property
    def ahead_cents(self) -> int:
        """Money already paid towards the next due dates."""
        return max(self.paid_cents - self.owed_cents, 0)


def share_out(amounts: list[int], paid_cents: int) -> list[int]:
    """Split what was paid over the amounts owed, oldest first."""
    shares = []
    for amount in amounts:
        share = min(amount, paid_cents)
        shares.append(share)
        paid_cents -= share
    return shares


def group_accounts(db: Session, group_id: int, today: date) -> list[Account]:
    """Every member's standing with every contribution, up to today.

    Current members appear for each contribution the group collects now. People
    who left, and stopped contributions, appear if anything was owed or paid.
    """
    record_group_dues(db, group_id, today)

    dues = defaultdict(list)
    for due in db.scalars(
        select(ContributionDue)
        .join(Membership, Membership.id == ContributionDue.membership_id)
        .where(Membership.group_id == group_id, ContributionDue.due_on <= today)
        .order_by(ContributionDue.due_on)
    ):
        dues[due.membership_id, due.plan_id].append(due)

    paid = {
        (membership_id, plan_id): total
        for membership_id, plan_id, total in db.execute(
            select(
                ContributionPayment.membership_id,
                ContributionPayment.plan_id,
                func.sum(ContributionPayment.amount_cents),
            )
            .join(Membership, Membership.id == ContributionPayment.membership_id)
            .where(
                Membership.group_id == group_id,
                ContributionPayment.cancelled_at.is_(None),
            )
            .group_by(ContributionPayment.membership_id, ContributionPayment.plan_id)
        )
    }

    current_members = db.scalars(
        select(Membership.id).where(
            Membership.group_id == group_id, Membership.is_active
        )
    ).all()
    current = {
        (membership_id, plan.id)
        for plan in list_plans(db, group_id)
        for membership_id in current_members
    }
    return [
        _account(*key, dues.get(key, []), paid.get(key, 0))
        for key in sorted(current | dues.keys() | paid.keys())
    ]


def _account(
    membership_id: int, plan_id: int, dues: list[ContributionDue], paid_cents: int
) -> Account:
    shares = share_out([due.amount_cents for due in dues], paid_cents)
    return Account(
        membership_id=membership_id,
        plan_id=plan_id,
        dues=[
            DueStatus(due.due_on, due.amount_cents, share)
            for due, share in zip(dues, shares, strict=True)
        ],
        paid_cents=paid_cents,
    )
