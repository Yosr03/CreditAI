"""Point d'entrée console de CreditAI."""

import argparse
import json
import sys
from uuid import uuid4


def run_backend(question, thread_id):
    """Exécute le pipeline agentique protégé."""
    from guardrails.validation import run_pipeline

    return run_pipeline(question, thread_id)


def display_result(result):
    """Affiche une réponse structurée en console."""
    print("\nCreditAI")
    print("-" * 55)
    print(result.get("answer", "Aucune réponse disponible."))
    print(f"\nStatut : {result.get('status', 'error')}")

    sources = result.get("sources", [])

    if sources:
        print("\nSources :")

        for source in sources:
            source_id = source.get("source_id", "?")
            title = source.get("title", "Source")
            reference = source.get("reference")

            label = f"- [{source_id}] {title}"

            if reference:
                label += f" — {reference}"

            if source.get("is_synthetic") is True:
                label += " (donnée synthétique)"

            print(label)

    tool_calls = result.get("tool_calls", [])

    if tool_calls:
        print("\nOutils exécutés :")

        for call in tool_calls:
            print(f"- {call.get('tool_name', '?')}")

    print(f"\nAppels LLM : {result.get('llm_calls', 0)}")
    print(f"Latence : {result.get('latency_ms', 0)} ms")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="CreditAI - Assistant de crédit immobilier"
    )

    parser.add_argument(
        "--question",
        "-q",
        help="Question à transmettre à l'agent.",
    )

    parser.add_argument(
        "--thread-id",
        default=None,
        help="Identifiant de session.",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Afficher la réponse structurée au format JSON.",
    )

    args = parser.parse_args(argv)

    if args.json and args.question is None:
        parser.error("--json nécessite --question.")

    thread_id = args.thread_id or f"cli-{uuid4()}"

    print(
        "Mode sécurisé : contrôles d'entrée et de sortie actifs.",
        file=sys.stderr,
    )

    def execute(question):
        result = run_backend(question, thread_id)

        if args.json:
            print(
                json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            display_result(result)

        return 2 if result.get("status") == "error" else 0

    try:
        if args.question is not None:
            if not args.question.strip():
                parser.error("La question ne doit pas être vide.")

            return execute(args.question)

        print("\nCreditAI - Assistant de crédit immobilier")
        print("Prototype académique BH Bank.")
        print("Tapez quitter pour terminer la session.")
        print(f"Session : {thread_id}")

        while True:
            question = input("\nVous : ").strip()

            if question.lower() in {"quitter", "exit", "quit"}:
                return 0

            if not question:
                continue

            execute(question)

    except (KeyboardInterrupt, EOFError):
        print("\nSession terminée.", file=sys.stderr)
        return 0

    except Exception as exc:
        print(
            f"Erreur technique : {type(exc).__name__}",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
