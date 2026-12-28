"""Working out the dates on which a member owes a contribution."""

from datetime import UTC, date, datetime, timedelta, timezone

from app.modules.contributions.models import ContributionPlan, Frequency

# Kenya is always 3 hours ahead of UTC, with no daylight saving time.
KENYA_TIME = timezone(timedelta(hours=3), "EAT")


def kenyan_date(moment: datetime) -> date:
    """The date in Kenya at a stored time, which is UTC without a time zone."""
    return moment.replace(tzinfo=UTC).astimezone(KENYA_TIME).date()


def due_dates(plan: ContributionPlan, joined_on: date, until: date) -> list[date]:
    """Every date this member owes the contribution, up to and including `until`.

    Members owe only what falls due after the day they join. Nothing is owed
    before the contribution starts, but its first day can be a due date.
    """
    first_day = max(plan.starts_on, joined_on + timedelta(days=1))
    due = _first_due_date(plan, first_day)
    dates = []
    while due <= until:
        dates.append(due)
        due = _next_due_date(plan, due)
    return dates


def _first_due_date(plan: ContributionPlan, first_day: date) -> date:
    """The first due date on or after this day."""
    if plan.frequency == Frequency.WEEKLY:
        return first_day + timedelta(days=(plan.due_day - first_day.isoweekday()) % 7)
    this_month = first_day.replace(day=plan.due_day)
    return this_month if this_month >= first_day else _next_due_date(plan, this_month)


def _next_due_date(plan: ContributionPlan, due: date) -> date:
    if plan.frequency == Frequency.WEEKLY:
        return due + timedelta(days=7)
    # Safe in every month, because monthly due days stop at the 28th.
    if due.month == 12:
        return due.replace(year=due.year + 1, month=1)
    return due.replace(month=due.month + 1)
