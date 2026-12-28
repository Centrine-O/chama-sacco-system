"""API routes for setting up a group's contributions and share price."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from app.core.money import parse_amount
from app.modules.auth.dependencies import DbSession
from app.modules.contributions.models import Frequency, Purpose
from app.modules.contributions.service import create_plan, list_plans, set_share_price
from app.modules.groups.dependencies import AnyMember, require_role
from app.modules.groups.models import Group, Membership, Role

router = APIRouter(prefix="/api/groups/{group_id}", tags=["contributions"])

# These settings decide what everyone owes, so only the group admin sets them.
SettingsManager = Annotated[Membership, Depends(require_role(Role.ADMIN))]


class CreatePlanRequest(BaseModel):
    name: str
    purpose: Purpose
    # Money arrives as typed text, such as "1,000", and is never a float.
    amount: str
    frequency: Frequency
    due_day: int
    starts_on: date
    fine: str = "0"
    grace_days: int = 0


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    purpose: Purpose
    amount_cents: int
    frequency: Frequency
    due_day: int
    starts_on: date
    fine_cents: int
    grace_days: int


class SharePriceRequest(BaseModel):
    price: str


class SharePriceResponse(BaseModel):
    # Empty until the group sets a price.
    share_price_cents: int | None


class ContributionsResponse(SharePriceResponse):
    plans: list[PlanResponse]


@router.get("/contributions", response_model=ContributionsResponse)
def show(group_id: int, _: AnyMember, db: DbSession) -> ContributionsResponse:
    """What the group collects. Every member may see this."""
    return ContributionsResponse(
        share_price_cents=db.get_one(Group, group_id).share_price_cents,
        plans=[PlanResponse.model_validate(plan) for plan in list_plans(db, group_id)],
    )


@router.post(
    "/contributions",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
)
def create(
    group_id: int, details: CreatePlanRequest, _: SettingsManager, db: DbSession
) -> PlanResponse:
    try:
        plan = create_plan(
            db,
            group_id,
            name=details.name,
            purpose=details.purpose,
            amount_cents=parse_amount(details.amount),
            frequency=details.frequency,
            due_day=details.due_day,
            starts_on=details.starts_on,
            fine_cents=parse_amount(details.fine),
            grace_days=details.grace_days,
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return PlanResponse.model_validate(plan)


@router.put("/share-price", response_model=SharePriceResponse)
def update_share_price(
    group_id: int, details: SharePriceRequest, _: SettingsManager, db: DbSession
) -> SharePriceResponse:
    try:
        group = set_share_price(db, group_id, parse_amount(details.price))
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None

    db.commit()
    return SharePriceResponse(share_price_cents=group.share_price_cents)
