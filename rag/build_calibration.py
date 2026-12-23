import json
from pathlib import Path

from rag.corpus import load_corpus
from rag.references import normalize_reference

ROOT = Path(__file__).resolve().parents[1]

DIRECTORY = ROOT / "tests" / "fixtures" / "rag"

TARGET = DIRECTORY / "retrieval_calibration.jsonl"

POSITIVES = [
    ("Le Credit Direct possede-t-il un plafond fixe de financement ?", ["SRC001-S01"]),
    ("Peut-on acheter un logement ancien avec le Credit Direct ?", ["SRC001-S02"]),
    ("Le Credit Direct permet-il de financer un terrain ?", ["SRC001-S02"]),
    ("Peut-on combiner un Credit Direct avec un PEL Classique ?", ["SRC001-S04"]),
    ("Deux conjoints peuvent-ils cumuler leurs credits directs ?", ["SRC001-S04"]),
    ("La domiciliation du salaire est-elle mentionnee pour le Credit Direct ?", ["SRC001-S06"]),
    ("Un parent peut-il beneficier du PEL de son enfant ?", ["SRC002-S02"]),
    ("Un enfant peut-il beneficier du PEL de son parent ?", ["SRC002-S02"]),
    ("Quels sont les montants minimal et maximal du credit normal PEL ?", ["SRC002-S06"]),
    ("Le credit normal PEL utilise-t-il un taux fixe ?", ["SRC002-S06", "SRC002-S07", "SRC002-S08"]),
    ("Quel multiplicateur est applique a l'epargne capitalisee pour le regime de quatre ans ?", ["SRC002-S07"]),
    ("Quel multiplicateur est applique a l'epargne capitalisee pour le regime de cinq ans ?", ["SRC002-S08"]),
    ("Quel multiplicateur est applique a l'epargne capitalisee pour le regime de six ans ?", ["SRC002-S09"]),
    ("Quel est le montant du credit normal de la categorie G du regime de quatre ans ?", ["SRC002-S07"]),
    ("Quel est le montant du credit normal de la categorie P du regime de cinq ans ?", ["SRC002-S08"]),
    ("Quelle majoration du taux normal est appliquee au credit complementaire ?", ["SRC002-S12"]),
    ("Quel est le montant minimal du credit complementaire ?", ["SRC002-S12", "SRC002-S07", "SRC002-S08", "SRC002-S09"]),
    ("Le formulaire habitat demande-t-il le revenu net de l'emprunteur ?", ["SRC005-P01-S01"]),
    ("Le formulaire habitat demande-t-il les informations sur les credits existants ?", ["SRC005-P02-S04"]),
    ("Le souscripteur autorise-t-il le blocage de son compte epargne logement ?", ["SRC005-P04-S01"])
]

NEGATIVES = [
    "Quel est le TAEG officiel du Credit Direct ?",
    "Quel est le taux de penalite de retard du Credit Direct ?",
    "Quel est le cout annuel exact de l'assurance incendie ?",
    "Quel est le tarif exact de l'assurance vie du PEL ?",
    "Quel est le montant des frais de remboursement anticipe ?",
    "Quel est le delai garanti de traitement d'une demande de Credit Direct ?",
    "Quel est l'age maximal accepte a la fin du remboursement du Credit Direct ?",
    "Quel est l'age minimal pour souscrire un PEL Classique ?",
    "Quel est le salaire minimal exige pour obtenir un Credit Direct ?",
    "Quel est le nombre minimal de mois d'anciennete professionnelle exige ?",
    "Quel est le montant exact des frais de notaire pris en charge par la banque ?",
    "Quel est le tarif mensuel de tenue du compte associe au Credit Direct ?",
    "Quelle est la formule exacte de calcul des penalites de retard du PEL ?",
    "Quel est le delai de deblocage des fonds apres signature du contrat ?",
    "Quel est le montant maximal autorise pour un report de mensualites ?",
    "Quel est le nombre maximal de mensualites pouvant etre reportees ?",
    "Quel est le taux de change applique aux revenus percus en euros ?",
    "Quel est le cout exact d'une expertise immobiliere facturee par BH Bank ?",
    "Quel est le taux de refus des demandes de Credit Direct ?",
    "Quel est le score de solvabilite minimal utilise par BH Bank ?"
]


def main():

    rows = []

    corpus_ids = {
        r["document_id"]
        for r in load_corpus()
    }

    for query, ids in POSITIVES:

        assert set(ids) <= corpus_ids

        rows.append({
            "query": query,
            "answerable": True,
            "expected_document_ids": ids
        })

    for query in NEGATIVES:

        rows.append({
            "query": query,
            "answerable": False,
            "expected_document_ids": []
        })

    for number, row in enumerate(rows, 1):

        row["question_id"] = f"CAL_{number:03d}"
        row["exact_reference"] = None
        row["dataset_split"] = "calibration"
        row["annotation_status"] = "pending_review"

    gold = [
        json.loads(line)
        for line in (
            DIRECTORY / "retrieval_gold_v2.jsonl"
        ).read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

    gold_queries = {
        normalize_reference(r["query"])
        for r in gold
    }

    calibration_queries = {
        normalize_reference(r["query"])
        for r in rows
    }

    assert len(rows) == 40
    assert len(calibration_queries) == 40
    assert not gold_queries & calibration_queries

    assert sum(r["answerable"] for r in rows) == 20

    assert sum(
        not r["answerable"] for r in rows
    ) == 20

    TARGET.write_text(
        "\n".join(
            json.dumps(r, ensure_ascii=False)
            for r in rows
        ) + "\n",
        encoding="utf-8"
    )

    print("Calibration dataset:", TARGET)
    print("Total questions:", len(rows))
    print("Answerable:", 20)
    print("Unanswerable:", 20)
    print("Exact duplicates with Gold V2:", 0)
    print("Annotation status: pending_review")
    print("ALL STRUCTURAL CHECKS PASSED")


if __name__ == "__main__":
    main()
