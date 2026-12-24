import re
import unicodedata

from decimal import Decimal, InvalidOperation


def normalize_question(question):
    if not isinstance(question, str):
        return ""

    question = question.lower().replace("\u2019", "'")

    return "".join(
        char
        for char in unicodedata.normalize("NFKD", question)
        if not unicodedata.combining(char)
    )


DEBT_RATIO_PATTERNS = (
    r"\ben supposant\s+(?:un\s+)?"
    r"taux\s+d[' ]endettement"
    r"(?:\s+maximal)?\s+(?:de|a)\s*"
    r"(\d+(?:[.,]\d+)?)\s*%",

    r"\b(?:avec|pour)\s+(?:un\s+)?"
    r"taux\s+d[' ]endettement"
    r"(?:\s+maximal)?\s+"
    r"(?:suppose|hypothetique)\s+(?:de|a)\s*"
    r"(\d+(?:[.,]\d+)?)\s*%",
)


def has_explicit_debt_assumption(question, requested_ratio):

    if (
        isinstance(requested_ratio, bool)
        or not isinstance(requested_ratio, (int, float))
    ):
        return False

    try:
        ratio = Decimal(str(requested_ratio))

        if (
            not ratio.is_finite()
            or not Decimal("0") < ratio <= Decimal("1")
        ):
            return False

        normalized = normalize_question(question)

        candidates = {
            Decimal(match.replace(",", ".")) / Decimal("100")
            for pattern in DEBT_RATIO_PATTERNS
            for match in re.findall(pattern, normalized)
        }

        return len(candidates) == 1 and ratio in candidates

    except (InvalidOperation, ValueError):
        return False
