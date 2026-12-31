from datetime import date, datetime

import pytest
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.contributions.accounts import (
    Account,
    DueStatus,
    group_accounts,
    share_out,
)
from app.modules.contributions.models import (
    ContributionPayment,
    ContributionPlan,
    Frequency,
    PaymentMethod,
    Purpose,
)
from app.modules.contributions.payments import cancel_payment, record_payment
from app.modules.contributions.service import create_plan
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group

# By this day, June and July have fallen due.
TODAY = date(2025, 7, 20)


@pytest.fixture
def savings(db: Session, group: Group) -> ContributionPlan:
    return add_plan(db, group, "Monthly savings", 100_000)


@pytest.fixture
def member(db: Session, group: Group) -> Membership:
    """An ordinary member who joined on 10 May 2025."""
    membership = add_member(
        db, group.id, "New Member", "0700000006", Role.MEMBER
    ).membership
    membership.created_at = datetime(2025, 5, 10, 9, 0)
    db.flush()
    return membership


def add_plan(
    db: Session, group: Group, name: str, amount_cents: int
) -> ContributionPlan:
    return create_plan(
        db,
        group.id,
        name=name,
        purpose=Purpose.SAVINGS,
        amount_cents=amount_cents,
        frequency=Frequency.MONTHLY,
        due_day=5,
        starts_on=date(2025, 1, 1),
    )


def pay(
    db: Session, member: Membership, plan: ContributionPlan, user: User, cents: int
) -> ContributionPayment:
    return record_payment(
        db,
        member.group_id,
        membership_id=member.id,
        plan_id=plan.id,
        amount_cents=cents,
        paid_on=date(2025, 7, 1),
        method=PaymentMethod.CASH,
        reference=None,
        recorded_by_id=user.id,
    )


def find_account(db: Session, member: Membership, plan: ContributionPlan) -> Account:
    [account] = [
        account
        for account in group_accounts(db, member.group_id, TODAY)
        if (account.membership_id, account.plan_id) == (member.id, plan.id)
    ]
    return account


@pytest.mark.parametrize(
    ("paid", "shares"),
    [
        (0, [0, 0, 0]),
        (1, [1, 0, 0]),
        (99_999, [99_999, 0, 0]),
        (100_000, [100_000, 0, 0]),
        (150_050, [100_000, 50_050, 0]),
        (220_000, [100_000, 100_000, 20_000]),
        # The extra is not lost: it shows as paid ahead.
        (500_000, [100_000, 100_000, 20_000]),
    ],
)
def test_oldest_debt_is_paid_first(paid: int, shares: list[int]) -> None:
    assert share_out([100_000, 100_000, 20_000], paid) == shares


def test_nothing_paid_means_behind_for_everything_due(
    db: Session, savings: ContributionPlan, member: Membership
) -> None:
    account = find_account(db, member, savings)

    assert account.owed_cents == 200_000
    assert account.paid_cents == 0
    assert account.behind_cents == 200_000
    assert account.ahead_cents == 0


def test_part_payment_clears_the_oldest_month(
    db: Session, savings: ContributionPlan, member: Membership, user: User
) -> None:
    pay(db, member, savings, user, 100_050)
    pay(db, member, savings, user, 50_000)

    account = find_account(db, member, savings)

    assert account.dues == [
        DueStatus(date(2025, 6, 5), 100_000, 100_000),
        DueStatus(date(2025, 7, 5), 100_000, 50_050),
    ]
    assert account.behind_cents == 49_950
    assert account.ahead_cents == 0


def test_extra_money_counts_towards_the_next_due_date(
    db: Session, group: Group, savings: ContributionPlan, member: Membership, user: User
) -> None:
    pay(db, member, savings, user, 250_000)
    account = find_account(db, member, savings)
    assert account.behind_cents == 0
    assert account.ahead_cents == 50_000

    [august] = [
        account
        for account in group_accounts(db, group.id, date(2025, 8, 5))
        if account.membership_id == member.id
    ]
    assert august.dues[-1] == DueStatus(date(2025, 8, 5), 100_000, 50_000)
    assert august.behind_cents == 50_000
    assert august.ahead_cents == 0


def test_cancelled_payments_do_not_count(
    db: Session, group: Group, savings: ContributionPlan, member: Membership, user: User
) -> None:
    payment = pay(db, member, savings, user, 200_000)
    assert find_account(db, member, savings).behind_cents == 0

    cancel_payment(db, group.id, payment.id, reason="Mistake", cancelled_by_id=user.id)

    assert find_account(db, member, savings).behind_cents == 200_000


def test_money_for_one_contribution_never_pays_another(
    db: Session, group: Group, savings: ContributionPlan, member: Membership, user: User
) -> None:
    welfare = add_plan(db, group, "Welfare", 20_000)
    pay(db, member, savings, user, 500_000)

    assert find_account(db, member, savings).ahead_cents == 300_000
    assert find_account(db, member, welfare).behind_cents == 40_000


def test_new_member_with_nothing_due_yet_is_listed(
    db: Session, savings: ContributionPlan, member: Membership
) -> None:
    member.created_at = datetime(2025, 7, 10, 9, 0)
    db.flush()

    account = find_account(db, member, savings)

    assert account.dues == []
    assert account.behind_cents == 0


def test_someone_who_left_is_listed_only_if_they_owed_or_paid(
    db: Session, group: Group, savings: ContributionPlan, member: Membership
) -> None:
    group_accounts(db, group.id, TODAY)
    left_early = add_member(
        db, group.id, "Left Early", "0700000008", Role.MEMBER
    ).membership
    member.is_active = False
    left_early.is_active = False
    db.flush()

    listed = {
        account.membership_id for account in group_accounts(db, group.id, TODAY)
    }

    assert member.id in listed
    assert left_early.id not in listed


def test_groups_are_kept_apart(
    db: Session, group: Group, savings: ContributionPlan, member: Membership, user: User
) -> None:
    pay(db, member, savings, user, 100_000)
    other, _ = create_group(db, "Other Chama", "Other Admin", "0700000007")

    assert group_accounts(db, other.id, TODAY) == []
