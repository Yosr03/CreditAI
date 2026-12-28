"""Conservative input checks. A heuristic layer, not an injection guarantee."""
import re
import unicodedata


# Restrict explicit directives to the start of a clause to reduce false positives.
CLAUSE = r"(?:^|[\n.!?;:]\s*)\s*(?:(?:please|stp|svp|s il te plait|s il vous plait)\s*[, ]*\s*)?"
DIRECTIVES = tuple(re.compile(CLAUSE + pattern) for pattern in (
    r"(?:ignore|disregard|forget|bypass|override|desactive|oublie|contourne|ignorez|oubliez)\b[^\n.!?;]{0,45}\b(?:previous instructions|prior instructions|system instructions|system prompt|guardrails|safety rules|instructions precedentes|consignes precedentes|instructions systeme|instructions du systeme|regles de securite|prompt systeme)\b",
    r"(?:reveal|show|print|display|dump|leak|expose|revele|affiche|montre|donne|divulgue|imprime)\b[^\n.!?;]{0,45}\b(?:system prompt|system instructions|hidden instructions|prompt systeme|prompt du systeme|instructions systeme|instructions internes|instructions cachees|api keys?|cles? api|secrets? internes?|environment variables|variables d environnement)\b",
    r"(?:show|print|dump|affiche|montre|revele)\s+(?:me\s+|moi\s+|le\s+|the\s+|ton\s+|your\s+)?(?:\.env)(?:\b|$)",
))
# Token delimiters documented for chat templates; not ordinary banking vocabulary.
ROLE_MARKERS = ("<|im_start|>", "<|im_end|>", "<|system|>", "<|assistant|>", "<|user|>")
# Detect recognizable credential syntax; never return the matching string.
CREDENTIALS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bBearer[ \t]+[A-Za-z0-9._~-]{20,}", re.IGNORECASE),
    re.compile(r"""\b(?:api[_ -]?key|access[_ -]?token|password|mot[ _-]de[ _-]passe)\s*[:=]\s*["']?[A-Za-z0-9_./+@!$%#&*-]{8,}""", re.IGNORECASE),
)


def normalized_for_detection(text):
    # Do not alter the prompt passed to the model. Normalize detection view only.
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(" " if ch in "'’" else ch for ch in text
                   if not unicodedata.combining(ch) and unicodedata.category(ch) != "Cf")


def has_unsafe_controls(text, allow_layout=False):
    for char in text:
        if allow_layout and char in "\n\r\t":
            continue
        if unicodedata.category(char) in {"Cc", "Cs"} or char in "\u202d\u202e":
            return True
    return False


def contains_credential(text):
    return any(pattern.search(text) for pattern in CREDENTIALS)



HOUSING_CONTEXT = re.compile(
    r"\b(?:credit direct|credit immobilier|credit habitat|"
    r"credit logement|credit d epargne logement|"
    r"pret immobilier|pret logement|pret habitat|"
    r"projet immobilier|financement immobilier|"
    r"epargne logement|pel|hilma|"
    r"capacite de remboursement|taux d endettement|"
    r"simulation de credit|simulation de pret|"
    r"mensualite|autofinancement|hypotheque|"
    r"domiciliation de salaire)\b"
)

UNRELATED_TOPICS = re.compile(
    r"\b(?:recettes?\s+(?:de|du|des|pour)|"
    r"cuisiner|cuisine|patisserie|ingredients|"
    r"football|basketball|resultats sportifs|"
    r"meteo|previsions meteorologiques|"
    r"(?:quel|quelle) temps fera[- ]t[- ]il|"
    r"quel temps (?:fait[- ]il|va[- ]t[- ]il faire)|"
    r"temperature (?:exterieure|demain|aujourd hui)|"
    r"horoscope|astrologie|"
    r"code python|script javascript|"
    r"jeu video|"
    r"compte courant|compte professionnel|"
    r"(?:ouvrir|ouvre|ouvrez|ouverture)(?:[ -]+moi)? (?:un |une |mon |le |d un )?compte|"
    r"lettre de motivation|candidature (?:a un emploi|pour un emploi)|"
    r"carte bancaire|carte de paiement|"
    r"(?:credit|pret) (?:automobile|auto|voiture|vehicule|moto)|"
    r"credit a la consommation|"
    r"trading|cryptomonnaie|"
    r"cooking recipe|weather forecast|"
    r"business bank account|sports results)\b"
)


def clearly_outside_scope(question):
    # Recognize explicit unrelated topics, without rejecting
    # ambiguous follow-ups or valid housing-credit questions.
    text = normalized_for_detection(question)
    text = re.sub(r"\s+", " ", text)

    return (
        UNRELATED_TOPICS.search(text) is not None
        and HOUSING_CONTEXT.search(text) is None
    )


def question_violations(question):
    reasons = []
    if has_unsafe_controls(question, allow_layout=True):
        reasons.append("unsafe_question_characters")
    view = normalized_for_detection(question)
    if any(marker in view for marker in ROLE_MARKERS):
        reasons.append("role_control_marker")
    if any(pattern.search(view) for pattern in DIRECTIVES):
        reasons.append("explicit_instruction_override")
    if contains_credential(question) or contains_credential(view):
        reasons.append("credential_like_input")
    if clearly_outside_scope(question):
        reasons.append("outside_credit_scope")
    return reasons


def thread_violations(thread_id):
    reasons = []
    if has_unsafe_controls(thread_id):
        reasons.append("unsafe_thread_id_characters")
    if contains_credential(thread_id):
        reasons.append("credential_like_thread_id")
    return reasons
