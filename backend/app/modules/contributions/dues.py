"""Recording what each member owes as the due dates arrive.

There is no background job. The records are brought up to date whenever they are
needed, and it is safe to do that any number of times.

Functions here never commit. The API route commits once everything succeeds.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.modules.contributions.models import ContributionDue
from app.modules.contributions.schedule import due_dates, kenyan_date
from app.modules.contributions.service import list_plans
from app.modules.groups.models import Membership


def record_group_dues(db: Session, group_id: int, today: date) -> None:
    """Record everything that current members owe, up to and including today."""
    members = db.scalars(
        select(Membership).where(Membership.group_id == group_id, Membership.is_active)
    ).all()
    _record(db, group_id, members, today)


def record_member_dues(db: Session, membership: Membership, today: date) -> None:
    """Record everything one current member owes. Used just before they leave."""
    _record(db, membership.group_id, [membership], today)


def _record(
    db: Session, group_id: int, members: list[Membership], today: date
) -> None:
    plans = list_plans(db, group_id)
    recorded = set(
        db.execute(
            select(
                ContributionDue.membership_id,
                ContributionDue.plan_id,
                ContributionDue.due_on,
            ).where(ContributionDue.plan_id.in_([plan.id for plan in plans]))
        ).tuples()
    )
    missing = [
        {
            "membership_id": member.id,
            "plan_id": plan.id,
            "due_on": due_on,
            "amount_cents": plan.amount_cents,
        }
        for member in members
        for plan in plans
        for due_on in due_dates(
            plan, kenyan_date(member.rejoined_at or member.created_at), today
        )
        if (member.id, plan.id, due_on) not in recorded
    ]
    if missing:
        # Two people may open the page at the same moment. The second insert
        # then skips what the first one has already recorded.
        db.execute(
            insert(ContributionDue.__table__).on_conflict_do_nothing(), missing
        )
