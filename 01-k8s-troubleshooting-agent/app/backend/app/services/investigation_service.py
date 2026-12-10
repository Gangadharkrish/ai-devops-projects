"""Investigation Service: runs every inspector in order and returns one payload.

Flow: Check Pods -> Collect Logs -> Analyze Events -> Inspect Deployments -> Check Networking

No AI here yet: this only gathers evidence (AI analysis comes in prompt 03).
"""

from typing import Any

from loguru import logger

from app.kubernetes.inspectors import (
    analyze_events,
    collect_logs,
    inspect_deployments,
    inspect_network,
    inspect_pods,
)

SECTIONS = ("pods", "logs", "events", "deployments", "network")


def run_investigation(namespace: str | None = None) -> dict[str, Any]:
    """Collect Kubernetes evidence. `namespace=None` means all namespaces."""
    scope = namespace or "all namespaces"
    logger.info("Investigation started ({})", scope)

    pods = inspect_pods(namespace)
    logs = collect_logs(pods["problematic_pods"])  # logs only for pods that are failing
    events = analyze_events(namespace)
    deployments = inspect_deployments(namespace)
    network = inspect_network(namespace)

    logger.info("Investigation finished ({})", scope)
    return {
        "namespace": namespace,
        "pods": pods,
        "logs": logs,
        "events": events,
        "deployments": deployments,
        "network": network,
    }


def section_errors(investigation: dict[str, Any]) -> dict[str, str]:
    """Which sections failed to collect data, and why."""
    return {name: investigation[name]["error"] for name in SECTIONS if investigation[name].get("error")}
