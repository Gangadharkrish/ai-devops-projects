"""Turns collected evidence into the final /investigate response.

Shared by POST /investigate and the SSE stream so both return the same shape.
"""

from typing import Any

from app.ai.agent import AgentResult, analyze
from app.models.investigation import InvestigateResponse

# None of these kubectl "get" calls worked: the cluster is probably unreachable
CORE_SECTIONS = ("pods", "events", "deployments", "network")


def cluster_unreachable(errors: dict[str, str]) -> bool:
    return all(name in errors for name in CORE_SECTIONS)


def build_response(
    investigation: dict[str, Any], errors: dict[str, str], ai_result: AgentResult | None
) -> InvestigateResponse:
    errors = dict(errors)
    if ai_result and ai_result.error:
        errors["ai"] = ai_result.error
    return InvestigateResponse(
        status="partial" if errors else "success",
        errors=errors,
        diagnosis=ai_result.diagnosis if ai_result else None,
        model_used=ai_result.model_used if ai_result else None,
        investigation=investigation,
    )


def diagnose(investigation: dict[str, Any], errors: dict[str, str], run_ai: bool = True) -> InvestigateResponse:
    """Run the AI agent (if asked) and build the response. Blocking: may take minutes."""
    return build_response(investigation, errors, analyze(investigation) if run_ai else None)
