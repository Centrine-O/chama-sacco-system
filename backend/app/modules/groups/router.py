"""API routes for groups."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import and_, select

from app.modules.auth.dependencies import CurrentUser, DbSession, SystemAdmin
from app.modules.groups.models import Group, Membership, Role
from app.modules.groups.service import create_group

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
