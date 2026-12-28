"""Next of kin: rules and API routes.

These details are private. Only the member, the group admin and the secretary
may see or change them.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.auth.dependencies import DbSession
from app.modules.auth.models import User, utc_now
from app.modules.auth.service import normalize_phone
from app.modules.groups.dependencies import AnyMember
from app.modules.groups.models import Membership, NextOfKin, Role
from app.modules.groups.service import find_member

MAX_NEXT_OF_KIN = 5

router = APIRouter(
    prefix="/api/groups/{group_id}/members/{membership_id}/next-of-kin",
    tags=["next of kin"],
)


class Kin(BaseModel):
    full_name: str
    relationship: str
    phone: str | None = None


class SaveKinRequest(BaseModel):
    people: list[Kin]


class KinResponse(BaseModel):
    people: list[Kin]
    # Empty if nothing has been recorded yet.
    updated_by: str | None
    updated_at: datetime | None


def get_kin_editor(membership_id: int, viewer: AnyMember) -> Membership:
    """Allow the member themselves, the group admin and the secretary."""
    is_own_record = viewer.id == membership_id
    if not is_own_record and viewer.role not in (Role.ADMIN, Role.SECRETARY):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You cannot see this person's next of kin"
        )
    return viewer


KinEditor = Annotated[Membership, Depends(get_kin_editor)]


def save_next_of_kin(
    db: Session, membership_id: int, people: list[Kin], updated_by_id: int
) -> None:
    """Replace a member's whole next of kin list. Never commits."""
    if not 1 <= len(people) <= MAX_NEXT_OF_KIN:
        raise ValueError(f"Enter between 1 and {MAX_NEXT_OF_KIN} people")

    now = utc_now()
    records = []
    for person in people:
        full_name = person.full_name.strip()
        relationship = person.relationship.strip()
        phone = (person.phone or "").strip()
        if not 1 <= len(full_name) <= 120:
            raise ValueError("Enter a full name of up to 120 characters")
        if not 1 <= len(relationship) <= 50:
            raise ValueError("Enter how they are related, in up to 50 characters")
        records.append(
            NextOfKin(
                membership_id=membership_id,
                full_name=full_name,
                relationship=relationship,
                phone=normalize_phone(phone) if phone else None,
                updated_by_id=updated_by_id,
                updated_at=now,
            )
        )

    db.execute(delete(NextOfKin).where(NextOfKin.membership_id == membership_id))
    db.add_all(records)
    db.flush()


def load_next_of_kin(db: Session, membership_id: int) -> KinResponse:
    rows = db.execute(
        select(NextOfKin, User.full_name)
        .join(User, User.id == NextOfKin.updated_by_id)
        .where(NextOfKin.membership_id == membership_id)
        .order_by(NextOfKin.id)
    ).all()
    if not rows:
        return KinResponse(people=[], updated_by=None, updated_at=None)

    latest, updated_by = rows[0]
    return KinResponse(
        people=[
            Kin(full_name=kin.full_name, relationship=kin.relationship, phone=kin.phone)
            for kin, _ in rows
        ],
        updated_by=updated_by,
        updated_at=latest.updated_at.replace(tzinfo=UTC),
    )


@router.get("", response_model=KinResponse)
def view(
    group_id: int, membership_id: int, _: KinEditor, db: DbSession
) -> KinResponse:
    _require_member(db, group_id, membership_id)
    return load_next_of_kin(db, membership_id)


@router.put("", response_model=KinResponse)
def save(
    group_id: int,
    membership_id: int,
    details: SaveKinRequest,
    editor: KinEditor,
    db: DbSession,
) -> KinResponse:
    _require_member(db, group_id, membership_id)
    try:
        save_next_of_kin(db, membership_id, details.people, editor.user_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    db.commit()
    return load_next_of_kin(db, membership_id)


def _require_member(db: Session, group_id: int, membership_id: int) -> None:
    """Stop officers of one group from reaching members of another."""
    try:
        find_member(db, group_id, membership_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
