import pytest
from fastapi.testclient import TestClient

from app.modules.groups.models import Group, Role

SAVINGS = {
    "name": "Monthly savings",
    "purpose": "savings",
    "amount": "1,000.50",
    "frequency": "monthly",
    "due_day": 5,
    "starts_on": "2027-01-01",
    "fine": "100",
    "grace_days": 5,
}


def test_admin_sets_up_a_contribution(log_in_as, group: Group) -> None:
    client = log_in_as(Role.ADMIN)
    url = f"/api/groups/{group.id}/contributions"

    response = client.post(url, json=SAVINGS)

    assert response.status_code == 201
    plan = response.json()
    assert plan == {
        "id": plan["id"],
        "name": "Monthly savings",
        "purpose": "savings",
        "amount_cents": 100_050,
        "frequency": "monthly",
        "due_day": 5,
        "starts_on": "2027-01-01",
        "fine_cents": 10_000,
        "grace_days": 5,
    }
    assert client.get(url).json() == {"share_price_cents": None, "plans": [plan]}


def test_admin_sets_the_share_price_then_sells_shares(log_in_as, group: Group) -> None:
    client = log_in_as(Role.ADMIN)
    url = f"/api/groups/{group.id}/contributions"
    shares = {**SAVINGS, "name": "Share capital", "purpose": "shares"}

    too_early = client.post(url, json=shares)
    price = client.put(f"/api/groups/{group.id}/share-price", json={"price": "100"})

    assert too_early.status_code == 400
    assert too_early.json()["detail"] == "Set the group's share price first"
    assert price.status_code == 200
    assert price.json() == {"share_price_cents": 10_000}
    assert client.post(url, json=shares).status_code == 201


@pytest.mark.parametrize("role", [Role.TREASURER, Role.SECRETARY, Role.MEMBER])
def test_others_can_see_but_not_change(log_in_as, group: Group, role: Role) -> None:
    client = log_in_as(role)
    url = f"/api/groups/{group.id}/contributions"

    assert client.post(url, json=SAVINGS).status_code == 403
    assert (
        client.put(
            f"/api/groups/{group.id}/share-price", json={"price": "100"}
        ).status_code
        == 403
    )
    response = client.get(url)
    assert response.status_code == 200
    assert response.json() == {"share_price_cents": None, "plans": []}


@pytest.mark.parametrize("field", ["amount", "fine"])
def test_unclear_money_is_refused(log_in_as, group: Group, field: str) -> None:
    client = log_in_as(Role.ADMIN)
    url = f"/api/groups/{group.id}/contributions"

    response = client.post(url, json={**SAVINGS, field: "10.555"})

    assert response.status_code == 400
    assert "Not a valid amount" in response.json()["detail"]
    assert client.get(url).json()["plans"] == []


def test_money_sent_as_a_number_is_refused(log_in_as, group: Group) -> None:
    response = log_in_as(Role.ADMIN).post(
        f"/api/groups/{group.id}/contributions", json={**SAVINGS, "amount": 1000.5}
    )

    assert response.status_code == 422


def test_contributions_need_a_login(client: TestClient, group: Group) -> None:
    assert client.get(f"/api/groups/{group.id}/contributions").status_code == 401
