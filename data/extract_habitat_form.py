import json
from pathlib import Path

sections = [
    (
        1, "S01",
        "Identité de l'Emprunteur",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "Le formulaire demande les informations d'identité de "
        "l'emprunteur : CIN, passeport ou carte de séjour selon "
        "le cas, RIB, état civil, régime matrimonial, personnes "
        "à charge, coordonnées, profession, statut professionnel, "
        "employeur, revenus mensuels bruts et nets, autres revenus, "
        "montant du crédit sollicité et durée souhaitée."
    ),
    (
        2, "S01",
        "Objet du crédit",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "Le formulaire prévoit plusieurs objets de financement : "
        "acquisition d'un logement neuf ou ancien, acquisition "
        "d'un terrain à usage d'habitation, construction, "
        "rénovation et extension d'un logement."
    ),
    (
        2, "S02",
        "Type de crédit demandé",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "Le formulaire distingue le Crédit Epargne Logement, "
        "le Crédit Epargne El Jedid, le Crédit Direct "
        "et le Crédit premier logement."
    ),
    (
        2, "S03",
        "Information sur le logement à financer",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "Le demandeur renseigne l'adresse, la localité, "
        "le code postal, le gouvernorat et le prix du logement. "
        "En cas de construction, extension ou rénovation, "
        "le coût total des travaux est demandé."
    ),
    (
        2, "S04",
        "Schéma de financement",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "Le formulaire demande l'autofinancement, le crédit BH "
        "sollicité, le crédit du conjoint et les autres crédits. "
        "Pour les crédits existants, il prévoit notamment "
        "l'organisme prêteur, l'objet, le montant, la durée, "
        "les charges mensuelles, l'encours et l'échéance. "
        "Il demande également si une garantie supplémentaire existe."
    ),
    (
        3, "S01",
        "Identité de l'Intervenant",
        ["HOME_DIRECT", "HOME_SAVINGS"],
        "L'intervenant peut être une caution solidaire, "
        "un emprunteur solidaire, un souscripteur épargne "
        "ou une caution réelle et hypothécaire. "
        "Le formulaire prévoit ses informations d'identité, "
        "sa situation familiale et professionnelle, "
        "son employeur et ses revenus mensuels bruts et nets."
    ),
    (
        4, "S01",
        "ENGAGEMENT Crédit Epargne Logement",
        ["HOME_SAVINGS"],
        "Le demandeur reconnaît avoir pris connaissance des "
        "conditions générales du crédit épargne logement. "
        "Il déclare sur l'honneur n'avoir jamais bénéficié "
        "d'un crédit épargne logement pour le financement "
        "d'une propriété ou d'une corporéité à usage "
        "d'habitation principale. Il autorise la BH Bank "
        "à bloquer son compte épargne logement et s'engage "
        "à fournir les renseignements ou justificatifs "
        "complémentaires demandés."
    )
]

records = []

for page, section_id, title, products, text in sections:
    records.append({
        "document_id": f"SRC005-P{page:02d}-{section_id}",
        "source_id": "SRC005",
        "source_type": "document",
        "title": "Demande de Crédit Habitat",
        "institution": "BH Bank",
        "page": page,
        "section": title,
        "reference": title,
        "product_ids": products,
        "url": "https://bhnet.bhbank.tn/DEMANDE-CREDIT_HABITAT.pdf",
        "language": "fr",
        "is_synthetic": False,
        "extraction_method": "manual_visual_summary",
        "text": text
    })

output = Path("data/curated/SRC005.json")

output.parent.mkdir(parents=True, exist_ok=True)

output.write_text(
    json.dumps(records, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print(f"Source: SRC005")
print(f"Sections extracted: {len(records)}")
print(f"Output: {output}")
print("SUCCESS")
