import pytest

from app.core.money import format_cents, parse_amount


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("0", 0),
        ("1250", 125_000),
        ("1,250.50", 125_050),
        ("0.5", 50),
        ("0.05", 5),
        (" 100.00 ", 10_000),
        ("-20.25", -2_025),
        ("1,000,000.01", 100_000_001),
    ],
)
def test_parse_amount(text: str, cents: int) -> None:
    assert parse_amount(text) == cents


@pytest.mark.parametrize(
    "text",
    ["", "abc", "10.999", "1,25", "12,50.00", ".50", "10.", "1e3", "--5", "KES 10"],
)
def test_parse_amount_rejects_unclear_text(text: str) -> None:
    with pytest.raises(ValueError, match="Not a valid amount"):
        parse_amount(text)


def test_parse_amount_rejects_floats() -> None:
    with pytest.raises(TypeError):
        parse_amount(10.5)


@pytest.mark.parametrize(
    ("cents", "text"),
    [
        (0, "KES 0.00"),
        (5, "KES 0.05"),
        (125_050, "KES 1,250.50"),
        (-2_025, "-KES 20.25"),
        (100_000_001, "KES 1,000,000.01"),
    ],
)
def test_format_cents(cents: int, text: str) -> None:
    assert format_cents(cents) == text


@pytest.mark.parametrize("value", [10.5, True, "100"])
def test_format_cents_rejects_anything_but_whole_numbers(value: object) -> None:
    with pytest.raises(TypeError):
        format_cents(value)
