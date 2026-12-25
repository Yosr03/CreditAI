import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"\s+", " ", text.casefold()
    ).strip()


def decompose_query(query):

    text = normalize(query)

    direct = bool(
        re.search(r"\bcredit direct\b", text)
    )

    savings = bool(
        re.search(
            r"\bpel\b|epargne logement",
            text
        )
    )

    normal = "credit normal" in text

    complementary = (
        "credit complementaire" in text
    )

    aspects = []

    vocabulary = {
        "duree": r"duree|annees|combien d.ans",
        "taux": r"\btaux\b|interet",
        "conditions": r"condition|exigence",
        "montant": r"montant|plafond",
        "garanties": r"garantie|hypotheque",
        "assurances": r"assurance",
        "remboursement": r"remboursement|mensualite",
        "autofinancement": r"autofinancement|apport"
    }

    for aspect, pattern in vocabulary.items():
        if re.search(pattern, text):
            aspects.append(aspect)

    if not aspects:
        return []

    topic = " ".join(aspects)

    if direct and savings:
        return [
            {
                "product_id": "HOME_DIRECT",
                "query": f"{topic} du Credit Direct"
            },
            {
                "product_id": "HOME_SAVINGS",
                "query": f"{topic} du credit epargne logement PEL"
            }
        ]

    if normal and complementary:
        return [
            {
                "product_id": "HOME_SAVINGS",
                "query": f"{topic} du credit normal PEL"
            },
            {
                "product_id": "HOME_SAVINGS_COMPLEMENTARY",
                "query": f"{topic} du credit complementaire PEL"
            }
        ]

    return []
