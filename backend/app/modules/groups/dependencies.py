"""Permission checks for API routes that belong to a group.

Usage, on a route with {group_id} in its path:

    membership: Annotated[Membership, Depends(require_role(Role.TREASURER))]
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select

from app.modules.auth.dependencies import CurrentUser, DbSession
from app.modules.groups.models import Membership, Role


def require_role(*allowed: Role) -> Callable[..., Membership]:
    """Allow only active members of the group who hold one of these roles.

    Every allowed role must be listed. A group admin does not automatically
    pass a treasurer check, and a system admin gets no access to a group
    without a role in it.
    """

    def check(group_id: int, user: CurrentUser, db: DbSession) -> Membership:
        membership = db.scalar(
            select(Membership).where(
                Membership.group_id == group_id,
                Membership.user_id == user.id,
                Membership.is_active,
            )
        )
        if membership is None:
            # The same answer for groups that do not exist, to reveal nothing.
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "You do not have access to this group"
            )
        if membership.role not in allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Your role in this group does not allow this"
            )
        return membership

    return check


AnyMember = Annotated[Membership, Depends(require_role(*Role))]
