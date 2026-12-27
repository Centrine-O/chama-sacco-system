"""API routes for groups and their members."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import and_, select

from app.modules.auth.dependencies import CurrentUser, DbSession, SystemAdmin
from app.modules.auth.models import User
from app.modules.groups.dependencies import AnyMember, require_role
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import add_member, create_group

router = APIRouter(prefix="/api/groups", tags=["groups"])


class CreateGroupRequest(BaseModel):
    name: str
    admin_name: str
    admin_phone: str


class CreatedGroupResponse(BaseModel):
    id: int
    name: str
    admin_name: str
    admin_phone: str
    # Shown once. Empty if the admin already had an account.
    setup_code: str | None


class GroupResponse(BaseModel):
    id: int
    name: str
    # Your role in the group. Empty if you only see it as system admin.
    role: Role | None


class AddMemberRequest(BaseModel):
    full_name: str
    phone: str
    role: Role = Role.MEMBER


class MemberResponse(BaseModel):
    id: int
    full_name: str
    role: Role
    # Only officers see phone numbers. Empty for ordinary members.
    phone: str | None


class AddedMemberResponse(MemberResponse):
    # Shown once. Empty if the person already had an account.
    setup_code: str | None


@router.post(
    "", response_model=CreatedGroupResponse, status_code=status.HTTP_201_CREATED
)
def create(
    details: CreateGroupRequest, _: SystemAdmin, db: DbSession
) -> CreatedGroupResponse:
    try:
        group, admin = create_group(
            db, details.name, details.admin_name, details.admin_phone
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return CreatedGroupResponse(
        id=group.id,
        name=group.name,
        admin_name=admin.user.full_name,
        admin_phone=admin.user.phone,
        setup_code=admin.setup_code,
    )


@router.get("", response_model=list[GroupResponse])
def list_groups(user: CurrentUser, db: DbSession) -> list[GroupResponse]:
    """Your own groups, or every group's name if you are a system admin."""
    query = (
        select(Group.id, Group.name, Membership.role)
        .outerjoin(
            Membership,
            and_(
                Membership.group_id == Group.id,
                Membership.user_id == user.id,
                Membership.is_active,
            ),
        )
        .order_by(Group.name)
    )
    if not user.is_system_admin:
        query = query.where(Membership.id.is_not(None))
    return [
        GroupResponse(id=group_id, name=name, role=role)
        for group_id, name, role in db.execute(query)
    ]


@router.get("/{group_id}/members", response_model=list[MemberResponse])
def list_members(
    group_id: int, viewer: AnyMember, db: DbSession
) -> list[MemberResponse]:
    """Everyone currently in the group, in alphabetical order."""
    rows = db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.group_id == group_id, Membership.is_active)
        .order_by(User.full_name, Membership.id)
    )
    can_see_phones = viewer.role != Role.MEMBER
    return [
        MemberResponse(
            id=membership.id,
            full_name=user.full_name,
            role=membership.role,
            phone=user.phone if can_see_phones else None,
        )
        for membership, user in rows
    ]


@router.post(
    "/{group_id}/members",
    response_model=AddedMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add(
    group_id: int,
    details: AddMemberRequest,
    officer: Annotated[Membership, Depends(require_role(Role.ADMIN, Role.SECRETARY))],
    db: DbSession,
) -> AddedMemberResponse:
    # Otherwise a secretary could give someone more power than their own.
    if officer.role != Role.ADMIN and details.role != Role.MEMBER:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the group admin can appoint officers"
        )
    try:
        added = add_member(db, group_id, details.full_name, details.phone, details.role)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return AddedMemberResponse(
        id=added.membership.id,
        full_name=added.user.full_name,
        role=added.membership.role,
        phone=added.user.phone,
        setup_code=added.setup_code,
    )
