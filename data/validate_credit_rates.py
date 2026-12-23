import csv
from pathlib import Path
from decimal import Decimal
from datetime import date

BASE = Path(__file__).resolve().parent
PATH = BASE / "structured" / "credit_rates.csv"

EXPECTED_COLUMNS = [
    "rate_id",
    "product_id",
    "min_amount_tnd",
    "max_amount_tnd",
    "min_duration_months",
    "max_duration_months",
    "annual_nominal_rate_pct",
    "effective_date",
    "source_id",
    "is_synthetic"
]

with PATH.open(encoding="utf-8") as f:
    reader = csv.DictReader(f)
    assert reader.fieldnames == EXPECTED_COLUMNS
    rows = list(reader)

print("Schema compliance: PASS")

assert len(rows) == 4
assert len({r["rate_id"] for r in rows}) == len(rows)
print("Row count and unique IDs: PASS")

assert all(
    all(v is not None and v.strip() for v in r.values())
    for r in rows
)
print("Missing values: PASS")

for r in rows:
    assert Decimal(r["min_amount_tnd"]) > 0
    assert Decimal(r["max_amount_tnd"]) > Decimal(r["min_amount_tnd"])
    assert 1 <= int(r["min_duration_months"])
    assert int(r["min_duration_months"]) <= int(r["max_duration_months"]) <= 240
    assert Decimal(r["annual_nominal_rate_pct"]) > 0
    date.fromisoformat(r["effective_date"])

print("Data types and financial bounds: PASS")

assert all(
    r["product_id"] == "HOME_DIRECT"
    and r["source_id"] == "SYN001"
    and r["is_synthetic"] == "true"
    for r in rows
)

print("Product and synthetic metadata: PASS")

rows.sort(key=lambda r: Decimal(r["min_amount_tnd"]))

for previous, current in zip(rows, rows[1:]):
    assert Decimal(previous["max_amount_tnd"]) == Decimal(current["min_amount_tnd"])

print("No gaps or overlapping amount bands: PASS")


def matching_rates(amount, duration):
    amount = Decimal(str(amount))
    matches = []

    for i, r in enumerate(rows):
        lower = Decimal(r["min_amount_tnd"])
        upper = Decimal(r["max_amount_tnd"])

        amount_ok = lower <= amount < upper

        if i == len(rows) - 1:
            amount_ok = lower <= amount <= upper

        duration_ok = (
            int(r["min_duration_months"])
            <= duration
            <= int(r["max_duration_months"])
        )

        if amount_ok and duration_ok:
            matches.append(r["annual_nominal_rate_pct"])

    return matches


cases = [
    (9999, 180, []),
    (10000, 180, ["8.00"]),
    ("49999.999", 180, ["8.00"]),
    (50000, 180, ["8.50"]),
    ("99999.999", 180, ["8.50"]),
    (100000, 180, ["9.00"]),
    ("199999.999", 180, ["9.00"]),
    (200000, 180, ["9.50"]),
    (500000, 240, ["9.50"]),
    ("500000.001", 240, []),
    (100000, 241, []),
    (100000, 11, []),
    (100000, 12, ["9.00"]),
    (3000000, 480, [])
]

for amount, duration, expected in cases:
    actual = matching_rates(amount, duration)

    assert actual == expected, (
        f"Failed: {amount}, {duration}, {actual}"
    )

    print(f"Boundary test {amount} TND / {duration} months: PASS")

print(f"\nALL {6 + len(cases)} CHECKS PASSED")
