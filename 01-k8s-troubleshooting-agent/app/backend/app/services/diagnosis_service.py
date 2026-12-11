"""Turns collected evidence into the final /investigate response.

Shared by POST /investigate and the SSE stream so both return the same shape.
"""

from typing import Any

from app.ai.agent import AgentResult, analyze
from app.models.diagnosis import Diagnosis
from app.models.investigation import InvestigateResponse

HEALTHY_SUMMARY = "No critical Kubernetes issues detected. Cluster appears healthy."

# None of these kubectl "get" calls worked: the cluster is probably unreachable
CORE_SECTIONS = ("pods", "events", "deployments", "network")


def cluster_unreachable(errors: dict[str, str]) -> bool:
    return all(name in errors for name in CORE_SECTIONS)


def has_problems(investigation: dict[str, Any]) -> bool:
    """Did the evidence find anything unhealthy? (If not, there is nothing for the AI to explain.)"""
    pods = investigation.get("pods") or {}
    deployments = investigation.get("deployments") or {}
    network = investigation.get("network") or {}
    dns = network.get("dns") or {}
    return bool(
        pods.get("problematic_pods")
        or deployments.get("unhealthy_deployments")
        or network.get("services_with_issues")
        or dns.get("healthy") is False
    )


def build_response(
    investigation: dict[str, Any],
    errors: dict[str, str],
    ai_result: AgentResult | None,
    cluster: str | None = None,
    ai_skipped: bool = False,
) -> InvestigateResponse:
    errors = dict(errors)
    if ai_result and ai_result.error:
        errors["ai"] = ai_result.error
    diagnosis = ai_result.diagnosis if ai_result else None
    if ai_skipped:
        diagnosis = Diagnosis(summary=HEALTHY_SUMMARY, issues=[], overall_confidence=100)
    return InvestigateResponse(
        status="partial" if errors else "success",
        errors=errors,
        diagnosis=diagnosis,
        model_used=ai_result.model_used if ai_result else None,
        ai_skipped=ai_skipped,
        cluster=cluster,
        investigation=investigation,
    )


def should_skip_ai(investigation: dict[str, Any], errors: dict[str, str]) -> bool:
    """Skip the (slow) AI call when everything we could check is healthy.

    Not when evidence sections failed: then we don't KNOW the cluster is healthy.
    """
    return not has_problems(investigation) and not errors


def diagnose(
    investigation: dict[str, Any], errors: dict[str, str], run_ai: bool = True, cluster: str | None = None
) -> InvestigateResponse:
    """Run the AI agent (if needed) and build the response. Blocking: may take minutes."""
    if run_ai and should_skip_ai(investigation, errors):
        return build_response(investigation, errors, None, cluster=cluster, ai_skipped=True)
    return build_response(investigation, errors, analyze(investigation) if run_ai else None, cluster=cluster)
