"""Tables for groups (chamas and SACCOs) and the people in them."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.modules.auth.models import utc_now


class Role(StrEnum):
    """What a person may do inside one group."""

    ADMIN = "admin"
    TREASURER = "treasurer"
    SECRETARY = "secretary"
    MEMBER = "member"


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Membership(Base):
    """One person's place, and single role, in one group."""

    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Stored as readable text. The database refuses any other value.
    role: Mapped[Role] = mapped_column(
        Enum(
            Role,
            name="role",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda roles: [role.value for role in roles],
        )
    )
    # People who leave are deactivated, not deleted, so their history stays.
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class NextOfKin(Base):
    """Someone to contact, for one member, if something happens to them.

    Kept per membership, because a person may name different relatives in
    different groups.
    """

    __tablename__ = "next_of_kin"

    id: Mapped[int] = mapped_column(primary_key=True)
    membership_id: Mapped[int] = mapped_column(
        ForeignKey("memberships.id"), index=True
    )
    full_name: Mapped[str] = mapped_column(String(120))
    relationship: Mapped[str] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(16))
    # Shown to the member and officers, so that a quiet change is noticed.
    updated_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(default=utc_now)
