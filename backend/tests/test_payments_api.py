from datetime import date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.contributions.models import (
    ContributionPlan,
    Frequency,
    PaymentMethod,
    Purpose,
)
from app.modules.contributions.payments import record_payment
from app.modules.contributions.service import create_plan
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member


@pytest.fixture
def plan(db: Session, group: Group) -> ContributionPlan:
    plan = create_plan(
        db,
        group.id,
        name="Monthly savings",
        purpose=Purpose.SAVINGS,
        amount_cents=100_000,
        frequency=Frequency.MONTHLY,
        due_day=5,
        starts_on=date(2025, 1, 1),
    )
    db.commit()
    return plan


@pytest.fixture
def member(db: Session, group: Group) -> Membership:
    """Someone else in the group, who joined on 10 May 2025."""
    membership = add_member(
        db, group.id, "Another Member", "0700000006", Role.MEMBER
    ).membership
    membership.created_at = datetime(2025, 5, 10, 9, 0)
    db.commit()
    return membership


def payment_details(member: Membership, plan: ContributionPlan) -> dict:
    return {
        "membership_id": member.id,
        "plan_id": plan.id,
        "amount": "1,500.50",
        "paid_on": "2025-07-01",
        "method": "mpesa",
        "reference": "FAKE123",
    }


def save_payment(
    db: Session, member: Membership, plan: ContributionPlan, recorder: User
) -> int:
    payment = record_payment(
        db,
        member.group_id,
        membership_id=member.id,
        plan_id=plan.id,
        amount_cents=150_050,
        paid_on=date(2025, 7, 1),
        method=PaymentMethod.CASH,
        reference=None,
        recorded_by_id=recorder.id,
    )
    db.commit()
    return payment.id


def own_membership(db: Session, group: Group, user: User) -> Membership:
    return db.scalars(
        select(Membership).where(
            Membership.group_id == group.id, Membership.user_id == user.id
        )
    ).one()


def test_treasurer_records_a_payment(
    log_in_as, group: Group, member: Membership, plan: ContributionPlan
) -> None:
    client = log_in_as(Role.TREASURER)
    url = f"/api/groups/{group.id}/payments"

    response = client.post(url, json=payment_details(member, plan))

    assert response.status_code == 201
    payment = response.json()
    assert payment == {
        "id": payment["id"],
        "membership_id": member.id,
        "full_name": "Another Member",
        "plan_id": plan.id,
        "plan_name": "Monthly savings",
        "amount_cents": 150_050,
        "paid_on": "2025-07-01",
        "method": "mpesa",
        "reference": "FAKE123",
        "recorded_by": "Test Member",
        "cancelled_on": None,
        "cancelled_by": None,
        "cancel_reason": None,
    }
    assert client.get(url).json() == [payment]


def test_payment_shows_in_the_members_account(
    log_in_as, group: Group, member: Membership, plan: ContributionPlan
) -> None:
    client = log_in_as(Role.TREASURER)
    client.post(f"/api/groups/{group.id}/payments", json=payment_details(member, plan))

    accounts = client.get(f"/api/groups/{group.id}/accounts").json()

    [account] = [row for row in accounts if row["membership_id"] == member.id]
    assert account["full_name"] == "Another Member"
    assert account["is_active"] is True
    assert account["plan_name"] == "Monthly savings"
    assert account["paid_cents"] == 150_050
    assert account["behind_cents"] == account["owed_cents"] - 150_050
    assert account["dues"][:2] == [
        {"due_on": "2025-06-05", "amount_cents": 100_000, "paid_cents": 100_000},
        {"due_on": "2025-07-05", "amount_cents": 100_000, "paid_cents": 50_050},
    ]


@pytest.mark.parametrize("role", [Role.ADMIN, Role.SECRETARY, Role.MEMBER])
def test_only_the_treasurer_can_record_payments(
    log_in_as, group: Group, member: Membership, plan: ContributionPlan, role: Role
) -> None:
    response = log_in_as(role).post(
        f"/api/groups/{group.id}/payments", json=payment_details(member, plan)
    )

    assert response.status_code == 403


@pytest.mark.parametrize("role", [Role.ADMIN, Role.TREASURER, Role.SECRETARY])
def test_officers_see_everyone(
    log_in_as,
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
    role: Role,
) -> None:
    save_payment(db, member, plan, user)
    client = log_in_as(role)

    accounts = client.get(f"/api/groups/{group.id}/accounts").json()
    payments = client.get(f"/api/groups/{group.id}/payments").json()

    # The group admin, the other member and the person logged in.
    assert len({row["membership_id"] for row in accounts}) == 3
    assert [row["membership_id"] for row in payments] == [member.id]


def test_members_see_only_their_own_figures(
    log_in_as,
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
) -> None:
    save_payment(db, member, plan, user)
    client = log_in_as(Role.MEMBER)
    me = own_membership(db, group, user)
    my_payment = save_payment(db, me, plan, user)

    accounts = client.get(f"/api/groups/{group.id}/accounts").json()
    payments = client.get(f"/api/groups/{group.id}/payments").json()

    assert [row["membership_id"] for row in accounts] == [me.id]
    assert [row["id"] for row in payments] == [my_payment]


@pytest.mark.parametrize("role", [Role.ADMIN, Role.TREASURER])
def test_payment_can_be_cancelled_with_a_reason(
    log_in_as,
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
    role: Role,
) -> None:
    payment_id = save_payment(db, member, plan, user)
    client = log_in_as(role)
    url = f"/api/groups/{group.id}/payments/{payment_id}/cancel"

    no_reason = client.post(url, json={"reason": " "})
    cancelled = client.post(url, json={"reason": "Wrong member"})

    assert no_reason.status_code == 400
    assert cancelled.status_code == 200
    assert cancelled.json()["cancel_reason"] == "Wrong member"
    assert cancelled.json()["cancelled_by"] == "Test Member"
    assert cancelled.json()["cancelled_on"] is not None
    assert client.get(f"/api/groups/{group.id}/payments").json() == [cancelled.json()]


@pytest.mark.parametrize("role", [Role.SECRETARY, Role.MEMBER])
def test_others_cannot_cancel_payments(
    log_in_as,
    db: Session,
    group: Group,
    member: Membership,
    plan: ContributionPlan,
    user: User,
    role: Role,
) -> None:
    payment_id = save_payment(db, member, plan, user)

    response = log_in_as(role).post(
        f"/api/groups/{group.id}/payments/{payment_id}/cancel",
        json={"reason": "Mistake"},
    )

    assert response.status_code == 403


def test_unclear_amount_is_refused(
    log_in_as, group: Group, member: Membership, plan: ContributionPlan
) -> None:
    client = log_in_as(Role.TREASURER)
    url = f"/api/groups/{group.id}/payments"

    response = client.post(
        url, json={**payment_details(member, plan), "amount": "10.555"}
    )

    assert response.status_code == 400
    assert client.get(url).json() == []


def test_outsiders_see_nothing(client, group: Group) -> None:
    assert client.get(f"/api/groups/{group.id}/accounts").status_code == 401
    assert client.get(f"/api/groups/{group.id}/payments").status_code == 401
