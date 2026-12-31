"""Recording and cancelling the money that members pay in.

Functions here never commit. The API route commits once everything succeeds.
They raise ValueError with a clear reason when something is not allowed.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import format_cents
from app.modules.auth.models import utc_now
from app.modules.contributions.models import (
    ContributionPayment,
    ContributionPlan,
    PaymentMethod,
)
from app.modules.contributions.schedule import kenyan_date
from app.modules.contributions.service import MAX_AMOUNT_CENTS
from app.modules.groups.models import Membership


def record_payment(
    db: Session,
    group_id: int,
    *,
    membership_id: int,
    plan_id: int,
    amount_cents: int,
    paid_on: date,
    method: PaymentMethod,
    reference: str | None,
    recorded_by_id: int,
) -> ContributionPayment:
    """Record money that a member paid towards one contribution.

    People who have left, and contributions that have stopped, are accepted,
    because old debts can still be paid.
    """
    membership = db.get(Membership, membership_id)
    if membership is None or membership.group_id != group_id:
        raise ValueError("That person is not in this group")
    plan = db.get(ContributionPlan, plan_id)
    if plan is None or plan.group_id != group_id:
        raise ValueError("That contribution is not in this group")
    if not 0 < amount_cents <= MAX_AMOUNT_CENTS:
        raise ValueError(
            f"Enter an amount from KES 0.01 to {format_cents(MAX_AMOUNT_CENTS)}"
        )
    if paid_on > kenyan_date(utc_now()):
        raise ValueError("The payment date cannot be in the future")
    reference = " ".join((reference or "").split()) or None
    if reference and len(reference) > 50:
        raise ValueError("Enter a reference of up to 50 characters")

    payment = ContributionPayment(
        membership_id=membership_id,
        plan_id=plan_id,
        amount_cents=amount_cents,
        paid_on=paid_on,
        method=method,
        reference=reference,
        recorded_by_id=recorded_by_id,
    )
    db.add(payment)
    db.flush()
    return payment


def cancel_payment(
    db: Session, group_id: int, payment_id: int, *, reason: str, cancelled_by_id: int
) -> ContributionPayment:
    """Cancel a payment recorded by mistake. The record itself is kept."""
    payment = db.scalar(
        select(ContributionPayment)
        .join(Membership, Membership.id == ContributionPayment.membership_id)
        .where(
            ContributionPayment.id == payment_id, Membership.group_id == group_id
        )
    )
    if payment is None:
        raise ValueError("That payment is not in this group")
    if payment.cancelled_at is not None:
        raise ValueError("That payment has already been cancelled")
    reason = " ".join(reason.split())
    if not 1 <= len(reason) <= 200:
        raise ValueError("Give a reason of up to 200 characters")

    payment.cancelled_at = utc_now()
    payment.cancelled_by_id = cancelled_by_id
    payment.cancel_reason = reason
    db.flush()
    return payment
