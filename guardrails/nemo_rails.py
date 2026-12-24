"""Minimal real NeMo 0.25 IORails, independent of the existing agent."""
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "nemo_config"


@lru_cache(maxsize=1)
def _engine():
    from nemoguardrails import Guardrails, RailsConfig
    return Guardrails(
        RailsConfig.from_path(str(CONFIG)),
        use_iorails=True,
        require_iorails=True,
    )


def check_nemo(direction, text):
    """Return a fixed decision only. Never return matching text or error details."""
    if direction not in ("input", "output") or not isinstance(text, str) or not text.strip():
        return "error"
    try:
        from nemoguardrails.rails.llm.options import RailType, RailStatus
        result = _engine().check(
            [{"role": "user" if direction == "input" else "assistant", "content": text}],
            rail_types=[RailType.INPUT if direction == "input" else RailType.OUTPUT],
        )
        if result.status == RailStatus.PASSED:
            return "passed"
        if result.status == RailStatus.BLOCKED:
            return "blocked"
        # We deliberately do not accept rewrites or unknown decisions.
        return "error"
    except Exception:
        return "error"
