from datetime import date, datetime

import pytest

from app.modules.contributions.models import ContributionPlan, Frequency
from app.modules.contributions.schedule import due_dates, kenyan_date

LONG_AGO = date(2020, 1, 1)


def monthly(due_day: int, starts_on: date) -> ContributionPlan:
    return ContributionPlan(
        frequency=Frequency.MONTHLY, due_day=due_day, starts_on=starts_on
    )


def weekly(due_day: int, starts_on: date) -> ContributionPlan:
    return ContributionPlan(
        frequency=Frequency.WEEKLY, due_day=due_day, starts_on=starts_on
    )


def test_monthly_dates_continue_into_the_next_year() -> None:
    plan = monthly(5, date(2026, 11, 1))

    assert due_dates(plan, LONG_AGO, date(2027, 2, 5)) == [
        date(2026, 11, 5),
        date(2026, 12, 5),
        date(2027, 1, 5),
        date(2027, 2, 5),
    ]


def test_day_28_works_in_february() -> None:
    plan = monthly(28, date(2027, 1, 1))

    assert due_dates(plan, LONG_AGO, date(2027, 3, 31)) == [
        date(2027, 1, 28),
        date(2027, 2, 28),
        date(2027, 3, 28),
    ]


def test_weekly_dates_are_seven_days_apart() -> None:
    # 1 January 2027 is a Friday, so the first Monday is the 4th.
    plan = weekly(1, date(2027, 1, 1))

    assert due_dates(plan, LONG_AGO, date(2027, 1, 18)) == [
        date(2027, 1, 4),
        date(2027, 1, 11),
        date(2027, 1, 18),
    ]


@pytest.mark.parametrize(
    "plan", [monthly(5, date(2027, 1, 5)), weekly(2, date(2027, 1, 5))]
)
def test_first_day_of_the_contribution_can_be_due(plan: ContributionPlan) -> None:
    # 5 January 2027 is a Tuesday.
    assert due_dates(plan, LONG_AGO, date(2027, 1, 5)) == [date(2027, 1, 5)]


@pytest.mark.parametrize(
    ("joined_on", "first_due"),
    [
        (date(2027, 6, 4), date(2027, 6, 5)),
        # Joining on the due date itself: the next one is the first owed.
        (date(2027, 6, 5), date(2027, 7, 5)),
        (date(2027, 6, 10), date(2027, 7, 5)),
    ],
)
def test_new_members_owe_only_what_falls_due_after_they_join(
    joined_on: date, first_due: date
) -> None:
    plan = monthly(5, date(2027, 1, 1))

    assert due_dates(plan, joined_on, date(2027, 12, 31))[0] == first_due


def test_nothing_is_owed_before_the_first_due_date() -> None:
    plan = monthly(5, date(2027, 1, 6))

    assert due_dates(plan, LONG_AGO, date(2027, 2, 4)) == []


def test_late_evening_utc_is_already_the_next_day_in_kenya() -> None:
    assert kenyan_date(datetime(2027, 1, 4, 20, 59)) == date(2027, 1, 4)
    assert kenyan_date(datetime(2027, 1, 4, 21, 0)) == date(2027, 1, 5)
