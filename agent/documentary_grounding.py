import re

from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import normalize_question
from agent.documentary_policy import documentary_route


DOCUMENT_SOURCES = {
    "Le Credit Direct": "SRC001",
    "Le Credit d'Epargne Logement Classique": "SRC002",
    "Demande de Credit Habitat": "SRC005",
}


def normalized(value):
    return " ".join(normalize_question(value).split())


def identify_topic(question):
    text = normalized(question)

    topics = {
        "self_financing": r"\bautofinancement\b",
        "guarantees": r"\bgaranties?\b",
        "family_beneficiary": (
            r"\b(?:pere|mere|parents?|enfants?|fils|fille)\b"
        ),
        "married_savings": (
            r"\b(?:marie(?:e)?s?|conjoints?|epoux|couple)\b"
        ),
        "existing_credits": (
            r"\bcredits? (?:deja )?en cours\b"
            r"|\bcredits? existants?\b"
        ),
        "taeg": r"\btaeg\b|taux annuel effectif global",
        "late_penalty": r"\bpenalit(?:e|es)\b",
        "release_delay": (
            r"\b(?:deblocage|debloquer)\b"
        ),
    }

    matches = [
        topic for topic, pattern in topics.items()
        if re.search(pattern, text)
    ]

    if len(matches) != 1:
        return None

    return matches[0]


EVIDENCE_PATTERNS = {
    "self_financing": (
        r"\bautofinancement\b[^.!?]{0,80}\d+(?:[.,]\d+)?\s*%"
    ),
    "guarantees": (
        r"\bhypotheque\b|\bdomiciliation de salaire\b"
        r"|\bcaution solidaire\b"
    ),
    "family_beneficiary": (
        r"faire beneficier[^.!?]{0,150}"
        r"\b(?:parents?|enfants?)\b"
    ),
    "married_savings": (
        r"\bcumul\w*\b[^.!?]{0,100}\b(?:livrets?|avantages)\b"
        r"|\b(?:livrets?|avantages)\b[^.!?]{0,100}\bcumul\w*\b"
    ),
    "existing_credits": (
        r"\bcredits? existants?\b[^.!?]{0,250}"
        r"\b(?:organisme preteur|encours|echeance)\b"
    ),
    "taeg": (
        r"\b(?:taeg|taux annuel effectif global)\b"
        r"[^.!?]{0,70}\d+(?:[.,]\d+)?\s*%"
    ),
    "late_penalty": (
        r"\bpenalit(?:e|es)\b[^.!?]{0,100}"
        r"\d+(?:[.,]\d+)?\s*(?:%|tnd|dt|dinars?)"
    ),
    "release_delay": (
        r"\b(?:deblocage|debloquer)\b[^.!?]{0,100}"
        r"\d+\s*jours?\b"
    ),
}


def select_evidence(topic, passages):
    pattern = EVIDENCE_PATTERNS[topic]
    selected = []

    for passage in passages:
        original = passage["text"].strip()

        if not original:
            continue

        if topic in {
            "married_savings",
            "existing_credits",
        }:
            units = [original]
        else:
            units = re.split(
                r"\n+|(?<=[.!?])\s+(?=[A-Z])",
                original,
            )

        for unit in units:
            unit = unit.strip()

            if not re.search(pattern, normalized(unit)):
                continue

            if unit not in selected:
                selected.append(unit)

    return selected


def try_documentary_finalization(state, traces):
    humans = [
        msg for msg in state.get("messages", [])
        if isinstance(msg, HumanMessage)
    ]

    # Never short-circuit contextual or multi-turn requests.
    if len(humans) != 1:
        return None

    question = humans[0].content

    if not isinstance(question, str):
        return None

    route = documentary_route(question)

    if not route or route[0] != "documentary":
        return None

    reference = route[1]
    source_id = DOCUMENT_SOURCES.get(reference)
    topic = identify_topic(question)

    if source_id is None or topic is None:
        return None

    if len(traces) != 1:
        return None

    trace = traces[0]

    if trace.get("tool_name") != "search_credit_documents":
        return None

    if trace.get("arguments", {}).get("exact_reference") != reference:
        return None

    result = trace.get("result", {})

    if result.get("status") != "ok":
        return None

    data = result.get("data", {})

    if data.get("retrieval_mode") != "exact_reference":
        return None

    authentic = [
        source for source in result.get("sources", [])
        if source.get("source_id") == source_id
        and source.get("source_type") == "document"
        and source.get("is_synthetic") is False
    ]

    if not authentic:
        return None

    passages = [
        passage for passage in data.get("passages", [])
        if passage.get("source_id") == source_id
        and isinstance(passage.get("text"), str)
    ]

    evidence = select_evidence(topic, passages)

    if not evidence:
        answer = (
            "Les passages documentaires consultes ne "
            "permettent pas de confirmer cette information. "
            "Je ne peux pas fournir une valeur ou une "
            "condition bancaire non verifiee."
        )
        status = "abstained"
        reason = "documentary_evidence_insufficient"

    else:
        answer = (
            f"Selon le document {reference} :\n\n"
            + "\n\n".join(evidence)
            + f"\n\nSource documentaire : {source_id}."
        )
        status = "answered"
        reason = "extractive_documentary_response"

    return {
        "answer": answer,
        "status": status,
        "stop_reason": reason,
        "messages": [AIMessage(content=answer)],
    }
