"""Money helpers. Amounts are always whole cents (int), never floats."""

import re

CURRENCY = "KES"

# Whole shillings, with or without correct thousands commas, then up to 2
# decimal places.
_AMOUNT = re.compile(r"(-?)([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.([0-9]{1,2}))?")


def parse_amount(text: str) -> int:
    """Convert typed text such as "1,250.50" to cents (125050).

    Anything unclear is rejected rather than guessed or rounded.
    """
    if not isinstance(text, str):
        raise TypeError("Amount must be text, not a number")

    match = _AMOUNT.fullmatch(text.strip())
    if match is None:
        raise ValueError(f"Not a valid amount: {text!r}")

    sign, shillings, decimals = match.groups()
    cents = int(shillings.replace(",", "")) * 100 + int((decimals or "").ljust(2, "0"))
    return -cents if sign else cents


def format_cents(cents: int) -> str:
    """Convert cents such as 125050 to "KES 1,250.50"."""
    if not isinstance(cents, int) or isinstance(cents, bool):
        raise TypeError("Cents must be a whole number")

    sign = "-" if cents < 0 else ""
    shillings, remainder = divmod(abs(cents), 100)
    return f"{sign}{CURRENCY} {shillings:,}.{remainder:02d}"
