"""API routes for recording payments and seeing who has paid.

Officers see everyone's figures. An ordinary member sees only their own.
"""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import aliased

from app.core.money import parse_amount
from app.modules.auth.dependencies import DbSession
from app.modules.auth.models import User, utc_now
from app.modules.contributions.accounts import group_accounts
from app.modules.contributions.models import (
    ContributionPayment,
    ContributionPlan,
    PaymentMethod,
)
from app.modules.contributions.payments import cancel_payment, record_payment
from app.modules.contributions.schedule import kenyan_date
from app.modules.groups.dependencies import AnyMember, require_role
from app.modules.groups.models import Membership, Role

router = APIRouter(prefix="/api/groups/{group_id}", tags=["payments"])

Treasurer = Annotated[Membership, Depends(require_role(Role.TREASURER))]
PaymentCanceller = Annotated[
    Membership, Depends(require_role(Role.TREASURER, Role.ADMIN))
]


class DueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    due_on: date
    amount_cents: int
    paid_cents: int


class AccountResponse(BaseModel):
    membership_id: int
    full_name: str
    # False for someone who has left the group.
    is_active: bool
    plan_id: int
    plan_name: str
    owed_cents: int
    paid_cents: int
    behind_cents: int
    ahead_cents: int
    # Oldest first.
    dues: list[DueResponse]


class RecordPaymentRequest(BaseModel):
    membership_id: int
    plan_id: int
    # Money arrives as typed text, such as "1,000", and is never a float.
    amount: str
    paid_on: date
    method: PaymentMethod
    reference: str | None = None


class CancelPaymentRequest(BaseModel):
    reason: str


class PaymentResponse(BaseModel):
    id: int
    membership_id: int
    full_name: str
    plan_id: int
    plan_name: str
    amount_cents: int
    paid_on: date
    method: PaymentMethod
    reference: str | None
    recorded_by: str
    # These three are empty unless the payment was cancelled.
    cancelled_on: date | None
    cancelled_by: str | None
    cancel_reason: str | None


@router.get("/accounts", response_model=list[AccountResponse])
def list_accounts(
    group_id: int, viewer: AnyMember, db: DbSession
) -> list[AccountResponse]:
    """Where members stand with each contribution, in alphabetical order."""
    accounts = group_accounts(db, group_id, kenyan_date(utc_now()))
    # Saves the dues that have arrived since someone last looked.
    db.commit()

    members = {
        membership.id: (full_name, membership.is_active)
        for membership, full_name in db.execute(
            select(Membership, User.full_name)
            .join(User, User.id == Membership.user_id)
            .where(Membership.group_id == group_id)
        )
    }
    plan_names = {
        plan_id: name
        for plan_id, name in db.execute(
            select(ContributionPlan.id, ContributionPlan.name).where(
                ContributionPlan.group_id == group_id
            )
        )
    }
    return sorted(
        (
            AccountResponse(
                membership_id=account.membership_id,
                full_name=members[account.membership_id][0],
                is_active=members[account.membership_id][1],
                plan_id=account.plan_id,
                plan_name=plan_names[account.plan_id],
                owed_cents=account.owed_cents,
                paid_cents=account.paid_cents,
                behind_cents=account.behind_cents,
                ahead_cents=account.ahead_cents,
                dues=[DueResponse.model_validate(due) for due in account.dues],
            )
            for account in accounts
            if viewer.role != Role.MEMBER or account.membership_id == viewer.id
        ),
        key=lambda row: (row.full_name.lower(), row.membership_id, row.plan_id),
    )


@router.get("/payments", response_model=list[PaymentResponse])
def list_payments(
    group_id: int, viewer: AnyMember, db: DbSession
) -> list[PaymentResponse]:
    """Payments, newest first. Cancelled ones are included and marked."""
    conditions = [Membership.group_id == group_id]
    if viewer.role == Role.MEMBER:
        conditions.append(Membership.id == viewer.id)
    return _find_payments(db, *conditions)


@router.post(
    "/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED
)
def record(
    group_id: int, details: RecordPaymentRequest, treasurer: Treasurer, db: DbSession
) -> PaymentResponse:
    try:
        payment = record_payment(
            db,
            group_id,
            membership_id=details.membership_id,
            plan_id=details.plan_id,
            amount_cents=parse_amount(details.amount),
            paid_on=details.paid_on,
            method=details.method,
            reference=details.reference,
            recorded_by_id=treasurer.user_id,
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return _find_payments(db, ContributionPayment.id == payment.id)[0]


@router.post("/payments/{payment_id}/cancel", response_model=PaymentResponse)
def cancel(
    group_id: int,
    payment_id: int,
    details: CancelPaymentRequest,
    officer: PaymentCanceller,
    db: DbSession,
) -> PaymentResponse:
    """Cancel a payment recorded by mistake. The record is kept."""
    try:
        cancel_payment(
            db,
            group_id,
            payment_id,
            reason=details.reason,
            cancelled_by_id=officer.user_id,
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return _find_payments(db, ContributionPayment.id == payment_id)[0]


def _find_payments(
    db: DbSession, *conditions: ColumnElement[bool]
) -> list[PaymentResponse]:
    payer, recorder, canceller = aliased(User), aliased(User), aliased(User)
    rows = db.execute(
        select(
            ContributionPayment,
            payer.full_name,
            ContributionPlan.name,
            recorder.full_name,
            canceller.full_name,
        )
        .join(Membership, Membership.id == ContributionPayment.membership_id)
        .join(payer, payer.id == Membership.user_id)
        .join(ContributionPlan, ContributionPlan.id == ContributionPayment.plan_id)
        .join(recorder, recorder.id == ContributionPayment.recorded_by_id)
        .outerjoin(canceller, canceller.id == ContributionPayment.cancelled_by_id)
        .where(*conditions)
        .order_by(ContributionPayment.paid_on.desc(), ContributionPayment.id.desc())
    )
    return [
        PaymentResponse(
            id=payment.id,
            membership_id=payment.membership_id,
            full_name=payer_name,
            plan_id=payment.plan_id,
            plan_name=plan_name,
            amount_cents=payment.amount_cents,
            paid_on=payment.paid_on,
            method=payment.method,
            reference=payment.reference,
            recorded_by=recorder_name,
            cancelled_on=_date_or_none(payment.cancelled_at),
            cancelled_by=canceller_name,
            cancel_reason=payment.cancel_reason,
        )
        for payment, payer_name, plan_name, recorder_name, canceller_name in rows
    ]


def _date_or_none(moment: datetime | None) -> date | None:
    return None if moment is None else kenyan_date(moment)
