from pathlib import Path
from bs4 import BeautifulSoup
from decimal import Decimal
import csv
import re

BASE = Path(__file__).resolve().parent

SOURCE = (
    BASE / "raw" / "documents"
    / "SRC002_epargne_logement_classique.html"
)

OUTPUT = BASE / "structured" / "savings_plans.csv"

CATEGORIES = set("GHIJKLMNP")


def parse_amount(value):
    value = re.sub(
        r"\s+|DT|TND",
        "",
        value,
        flags=re.IGNORECASE
    )
    return Decimal(value.replace(",", "."))


def parse_category(value):
    category = value.strip().split()[-1]

    if category not in CATEGORIES:
        raise ValueError(f"Invalid category: {category}")

    return category


def extract_table(table):
    result = {}

    for row in table.find_all("tr"):
        cells = [
            cell.get_text(" ", strip=True)
            for cell in row.find_all("td")
        ]

        if not cells:
            continue

        if len(cells) != 3:
            raise ValueError(f"Invalid row: {cells}")

        category = parse_category(cells[0])

        if category in result:
            raise ValueError(f"Duplicate category: {category}")

        result[category] = (
            parse_amount(cells[1]),
            parse_amount(cells[2])
        )

    if set(result) != CATEGORIES:
        raise ValueError("Missing or unexpected categories")

    return result


soup = BeautifulSoup(
    SOURCE.read_bytes(),
    "html.parser"
)

tables = soup.find_all("table")

if len(tables) != 7:
    raise ValueError(
        f"Expected 7 tables, found {len(tables)}"
    )

records = []

for index, years in enumerate([4, 5, 6]):

    savings_table = tables[index]
    credit_table = tables[index + 3]

    if "Epargne minimale" not in savings_table.get_text(" ", strip=True):
        raise ValueError("Unexpected savings table")

    if "Montant crédit normal" not in credit_table.get_text(" ", strip=True):
        raise ValueError("Unexpected credit table")

    savings = extract_table(savings_table)
    credits = extract_table(credit_table)

    for category in sorted(CATEGORIES):

        monthly, total = savings[category]
        normal, complementary = credits[category]

        records.append({
            "plan_id": f"PEL_{years}_{category}",
            "product_id": "HOME_SAVINGS",
            "savings_duration_months": years * 12,
            "category": category,
            "min_monthly_savings_tnd": monthly,
            "min_total_savings_tnd": total,
            "normal_credit_tnd": normal,
            "complementary_credit_tnd": complementary,
            "normal_annual_rate_pct": "5.00",
            "complementary_annual_rate_pct": "5.75",
            "max_repayment_months": 300,
            "source_id": "SRC002",
            "is_synthetic": "false"
        })

if len(records) != 27:
    raise ValueError("Expected exactly 27 records")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open(
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(records[0].keys())
    )

    writer.writeheader()
    writer.writerows(records)

print("Extraction completed successfully")
print(f"Records: {len(records)}")
print(f"Output: {OUTPUT}")
