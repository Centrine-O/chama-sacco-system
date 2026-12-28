"""Tables for what each group collects from its members."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, text_enum
from app.modules.auth.models import utc_now


class Purpose(StrEnum):
    """What the money is for."""

    SAVINGS = "savings"
    SHARES = "shares"
    WELFARE = "welfare"


class Frequency(StrEnum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class ContributionPlan(Base):
    """One regular contribution that everyone in the group owes.

    For example "Monthly savings": KES 1,000, due on the 5th of every month,
    with a KES 100 fine if it is not fully paid within 5 more days.
    """

    __tablename__ = "contribution_plans"
    __table_args__ = (
        UniqueConstraint("group_id", "name"),
        CheckConstraint("amount_cents > 0", name="amount_is_positive"),
        CheckConstraint("fine_cents >= 0", name="fine_is_not_negative"),
        CheckConstraint("grace_days BETWEEN 0 AND 28", name="grace_days_in_range"),
        CheckConstraint(
            "(frequency = 'weekly' AND due_day BETWEEN 1 AND 7)"
            " OR (frequency = 'monthly' AND due_day BETWEEN 1 AND 28)",
            name="due_day_in_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    name: Mapped[str] = mapped_column(String(80))
    purpose: Mapped[Purpose] = mapped_column(text_enum(Purpose, "purpose"))
    amount_cents: Mapped[int]
    frequency: Mapped[Frequency] = mapped_column(text_enum(Frequency, "frequency"))
    # Weekly: 1 is Monday and 7 is Sunday. Monthly: day 1 to 28, because every
    # month has those days.
    due_day: Mapped[int]
    # Nothing is owed for dates before this.
    starts_on: Mapped[date]
    # Charged once per late contribution, this many days after the due date.
    fine_cents: Mapped[int] = mapped_column(default=0)
    grace_days: Mapped[int] = mapped_column(default=0)
    # Contributions the group stops collecting are kept, with their history.
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class ContributionDue(Base):
    """What one member owes for one contribution on one due date.

    The amount is copied from the plan, so what was already owed never changes
    if the plan does.
    """

    __tablename__ = "contribution_dues"
    __table_args__ = (
        # Nobody can be charged twice for the same date.
        UniqueConstraint("membership_id", "plan_id", "due_on"),
        CheckConstraint("amount_cents > 0", name="amount_is_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    membership_id: Mapped[int] = mapped_column(ForeignKey("memberships.id"))
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("contribution_plans.id"), index=True
    )
    due_on: Mapped[date]
    amount_cents: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
