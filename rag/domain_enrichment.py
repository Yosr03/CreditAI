import re
import unicodedata

from rag.chunking import build_chunks


DOMAIN_VOCABULARY = {
    "autofinancement": (
        "apport personnel, fonds propres, "
        "contribution personnelle, financer soi-meme "
        "une partie du prix du logement"
    ),
    "capacite de remboursement": (
        "capacite financiere, mensualite maximale, "
        "part du revenu consacree au remboursement"
    ),
    "duree": (
        "duree du pret, nombre d'annees, "
        "periode de remboursement"
    ),
    "cumul des livrets": (
        "regroupement des livrets, reunir les livrets, "
        "combiner les comptes epargne logement"
    ),
    "credit complementaire": (
        "financement supplementaire, "
        "complement du credit normal"
    ),
    "credit anticipe": (
        "credit avant la fin de la periode epargne"
    ),
    "garanties": (
        "hypotheque, suretes, garantie bancaire"
    ),
    "domiciliation": (
        "domiciliation du salaire, "
        "versement du revenu a la banque"
    ),
    "assurances": (
        "couverture assurance, protection du credit"
    ),
    "objets du financement": (
        "projets immobiliers finances, "
        "utilisation du pret immobilier"
    )
}


def normalize(text):

    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"\s+", " ", text.casefold()
    ).strip()


def enrich_chunk(chunk):

    enriched = dict(chunk)

    section = normalize(chunk["section"])

    terms = []

    for concept, synonyms in DOMAIN_VOCABULARY.items():

        if concept in section:
            terms.append(synonyms)

    if terms:

        prefix, separator, suffix = (
            chunk["embedding_text"].rpartition(
                chunk["text"]
            )
        )

        if not separator or suffix:
            raise ValueError("Invalid embedding text")

        enriched["embedding_text"] = (
            prefix.rstrip()
            + "\nVocabulaire de recherche : "
            + "; ".join(terms)
            + "\n\n"
            + chunk["text"]
        )

    return enriched


def build_enriched_chunks():

    original = build_chunks()

    enriched = [
        enrich_chunk(chunk)
        for chunk in original
    ]

    assert len(original) == len(enriched)

    for before, after in zip(original, enriched):

        assert before["text"] == after["text"]
        assert before["chunk_id"] == after["chunk_id"]
        assert before["source_id"] == after["source_id"]

        assert all(
            before[key] == after[key]
            for key in before
            if key != "embedding_text"
        )

    return enriched


if __name__ == "__main__":

    original = build_chunks()
    enriched = build_enriched_chunks()

    changed = [
        after
        for before, after in zip(original, enriched)
        if before["embedding_text"]
        != after["embedding_text"]
    ]

    print("Original chunks:", len(original))
    print("Enriched chunks:", len(changed))

    for chunk in changed:

        print(
            chunk["chunk_id"],
            "|",
            chunk["section"]
        )

    print("\nDOCUMENTARY INTEGRITY CHECKS PASSED")
