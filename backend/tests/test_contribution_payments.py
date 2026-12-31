from datetime import date, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.auth.models import User, utc_now
from app.modules.contributions.models import (
    ContributionPayment,
    ContributionPlan,
    Frequency,
    PaymentMethod,
    Purpose,
)
from app.modules.contributions.payments import cancel_payment, record_payment
from app.modules.contributions.schedule import kenyan_date
from app.modules.contributions.service import create_plan
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group


@pytest.fixture
def plan(db: Session, group: Group) -> ContributionPlan:
    return add_plan(db, group)


@pytest.fixture
def member(db: Session, group: Group) -> Membership:
    return add_member(
        db, group.id, "New Member", "0700000006", Role.MEMBER
    ).membership


def add_plan(db: Session, group: Group) -> ContributionPlan:
    return create_plan(
        db,
        group.id,
        name="Monthly savings",
        purpose=Purpose.SAVINGS,
        amount_cents=100_000,
        frequency=Frequency.MONTHLY,
        due_day=5,
        starts_on=date(2025, 1, 1),
    )


def pay(
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    recorder: User,
    **changes,
) -> ContributionPayment:
    details = {
        "membership_id": member.id,
        "plan_id": plan.id,
        "amount_cents": 150_050,
        "paid_on": date(2025, 7, 5),
        "method": PaymentMethod.MPESA,
        "reference": "FAKE123",
        "recorded_by_id": recorder.id,
    }
    return record_payment(db, group.id, **{**details, **changes})


def count_payments(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(ContributionPayment))


def test_payment_is_saved_with_exact_cents(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    payment = pay(db, group, member, plan, user, reference="  FAKE  123 ")
    db.commit()
    db.expire_all()

    assert payment.amount_cents == 150_050
    assert payment.paid_on == date(2025, 7, 5)
    assert payment.method == PaymentMethod.MPESA
    assert payment.reference == "FAKE 123"
    assert payment.recorded_by_id == user.id
    assert payment.cancelled_at is None


def test_reference_is_optional(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    assert pay(db, group, member, plan, user, reference="  ").reference is None


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"amount_cents": 0}, "amount"),
        ({"amount_cents": -100}, "amount"),
        ({"amount_cents": 1_000_000_001}, "amount"),
        ({"reference": "x" * 51}, "reference"),
        ({"membership_id": 999}, "person is not in this group"),
        ({"plan_id": 999}, "contribution is not in this group"),
    ],
)
def test_wrong_details_are_refused(
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
    changes: dict,
    reason: str,
) -> None:
    with pytest.raises(ValueError, match=reason):
        pay(db, group, member, plan, user, **changes)

    assert count_payments(db) == 0


def test_payment_date_can_be_today_but_not_later(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    today = kenyan_date(utc_now())

    assert pay(db, group, member, plan, user, paid_on=today).id
    with pytest.raises(ValueError, match="future"):
        pay(db, group, member, plan, user, paid_on=today + timedelta(days=2))


def test_another_groups_member_plan_and_payment_are_refused(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    other, other_admin = create_group(db, "Other Chama", "Other Admin", "0700000007")
    other_plan = add_plan(db, other)
    payment = pay(db, group, member, plan, user)

    with pytest.raises(ValueError, match="person is not in this group"):
        pay(db, group, other_admin.membership, plan, user)
    with pytest.raises(ValueError, match="contribution is not in this group"):
        pay(db, group, member, other_plan, user)
    with pytest.raises(ValueError, match="payment is not in this group"):
        cancel_payment(
            db, other.id, payment.id, reason="Mistake", cancelled_by_id=user.id
        )


def test_someone_who_left_can_still_pay_an_old_debt(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    member.is_active = False
    plan.is_active = False
    db.flush()

    assert pay(db, group, member, plan, user).id


def test_cancelled_payment_is_kept_with_the_reason(
    db: Session, group: Group, member: Membership, plan: ContributionPlan, user: User
) -> None:
    payment = pay(db, group, member, plan, user)

    cancel_payment(
        db, group.id, payment.id, reason="  Wrong   member ", cancelled_by_id=user.id
    )
    db.commit()

    assert count_payments(db) == 1
    assert payment.amount_cents == 150_050
    assert payment.cancel_reason == "Wrong member"
    assert payment.cancelled_by_id == user.id
    assert payment.cancelled_at is not None
    with pytest.raises(ValueError, match="already been cancelled"):
        cancel_payment(
            db, group.id, payment.id, reason="Again", cancelled_by_id=user.id
        )


@pytest.mark.parametrize("reason", ["  ", "x" * 201])
def test_cancelling_needs_a_reason(
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
    reason: str,
) -> None:
    payment = pay(db, group, member, plan, user)

    with pytest.raises(ValueError, match="reason"):
        cancel_payment(
            db, group.id, payment.id, reason=reason, cancelled_by_id=user.id
        )

    assert payment.cancelled_at is None
