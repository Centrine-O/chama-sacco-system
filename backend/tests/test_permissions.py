from collections.abc import Iterator
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import SystemAdmin, get_current_user
from app.modules.auth.models import User
from app.modules.groups.dependencies import AnyMember, require_role
from app.modules.groups.models import Group, Membership, Role

# A tiny app with one page per kind of permission, used only in these tests.
demo_app = FastAPI()


@demo_app.get("/groups/{group_id}/any-member")
def any_member_page(membership: AnyMember) -> str:
    return membership.role


@demo_app.get("/groups/{group_id}/treasurer")
def treasurer_page(
    membership: Annotated[Membership, Depends(require_role(Role.TREASURER))],
) -> str:
    return membership.role


@demo_app.get("/system-admin")
def system_admin_page(user: SystemAdmin) -> str:
    return user.full_name


@pytest.fixture
def pages(engine: Engine, user: User) -> Iterator[TestClient]:
    """A fake browser where the test user is already logged in."""

    def get_test_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    demo_app.dependency_overrides[get_db] = get_test_db
    demo_app.dependency_overrides[get_current_user] = lambda: user
    yield TestClient(demo_app)
    demo_app.dependency_overrides.clear()


def add_group(db: Session, name: str) -> Group:
    group = Group(name=name)
    db.add(group)
    db.commit()
    return group


def join(
    db: Session, user: User, group: Group, role: Role, is_active: bool = True
) -> None:
    db.add(
        Membership(group_id=group.id, user_id=user.id, role=role, is_active=is_active)
    )
    db.commit()


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_open_member_pages(
    db: Session, user: User, pages: TestClient, role: Role
) -> None:
    group = add_group(db, "Test Chama")
    join(db, user, group, role)

    response = pages.get(f"/groups/{group.id}/any-member")

    assert response.status_code == 200
    assert response.json() == role


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (Role.ADMIN, 403),
        (Role.TREASURER, 200),
        (Role.SECRETARY, 403),
        (Role.MEMBER, 403),
    ],
)
def test_only_the_listed_role_is_allowed(
    db: Session, user: User, pages: TestClient, role: Role, expected: int
) -> None:
    group = add_group(db, "Test Chama")
    join(db, user, group, role)

    assert pages.get(f"/groups/{group.id}/treasurer").status_code == expected


def test_outsiders_cannot_tell_if_a_group_exists(
    db: Session, pages: TestClient
) -> None:
    group = add_group(db, "Test Chama")

    real_group = pages.get(f"/groups/{group.id}/any-member")
    missing_group = pages.get("/groups/999/any-member")

    assert real_group.status_code == missing_group.status_code == 403
    assert real_group.json() == missing_group.json()


def test_a_role_does_not_carry_over_to_another_group(
    db: Session, user: User, pages: TestClient
) -> None:
    own_group = add_group(db, "Test Chama")
    other_group = add_group(db, "Test SACCO")
    join(db, user, own_group, Role.TREASURER)
    join(db, user, other_group, Role.MEMBER)

    assert pages.get(f"/groups/{own_group.id}/treasurer").status_code == 200
    assert pages.get(f"/groups/{other_group.id}/treasurer").status_code == 403


def test_people_who_left_the_group_are_refused(
    db: Session, user: User, pages: TestClient
) -> None:
    group = add_group(db, "Test Chama")
    join(db, user, group, Role.TREASURER, is_active=False)

    assert pages.get(f"/groups/{group.id}/any-member").status_code == 403


def test_system_admin_needs_a_role_to_enter_a_group(
    db: Session, user: User, pages: TestClient
) -> None:
    user.is_system_admin = True
    group = add_group(db, "Test Chama")

    assert pages.get("/system-admin").status_code == 200
    assert pages.get(f"/groups/{group.id}/any-member").status_code == 403


def test_ordinary_users_cannot_open_system_admin_pages(pages: TestClient) -> None:
    assert pages.get("/system-admin").status_code == 403


def test_logged_out_visitors_are_refused(pages: TestClient) -> None:
    del demo_app.dependency_overrides[get_current_user]

    assert pages.get("/groups/1/any-member").status_code == 401


def test_a_person_cannot_have_two_roles_in_one_group(db: Session, user: User) -> None:
    group = add_group(db, "Test Chama")
    join(db, user, group, Role.MEMBER)

    with pytest.raises(IntegrityError):
        join(db, user, group, Role.TREASURER)
