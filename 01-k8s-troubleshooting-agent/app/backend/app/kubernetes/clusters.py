"""Cluster picker: the contexts in the kubeconfig, and validation of a chosen one.

A cluster name from the browser is NEVER passed to kubectl unless it is exactly
one of the context names that `kubectl config get-contexts` returned.
"""

from dataclasses import dataclass

from app.core.friendly_errors import FriendlyError, kubeconfig_problem, no_current_context, unknown_context
from app.kubernetes import executor


@dataclass
class ClusterList:
    contexts: list[str]
    current: str | None


class ClusterError(Exception):
    """Kubeconfig missing/invalid or an unknown context. Carries a user-friendly error."""

    def __init__(self, friendly: FriendlyError):
        super().__init__(friendly.message)
        self.friendly = friendly


def list_clusters() -> ClusterList:
    """All kubeconfig contexts. Raises ClusterError if the kubeconfig can't be read."""
    result = executor.run_kubectl(["config", "get-contexts", "-o", "name"], timeout=10)
    if not result.success:
        raise ClusterError(kubeconfig_problem(result.error or ""))
    contexts = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not contexts:
        raise ClusterError(kubeconfig_problem("no contexts found"))

    current_result = executor.run_kubectl(["config", "current-context"], timeout=10)
    current = current_result.stdout.strip() if current_result.success else None
    return ClusterList(contexts=contexts, current=current if current in contexts else None)


def resolve_cluster(requested: str | None) -> str:
    """The validated context to use: `requested`, or the current context if None."""
    clusters = list_clusters()
    if requested is None:
        if clusters.current is None:
            raise ClusterError(no_current_context(clusters.contexts))
        return clusters.current
    if requested not in clusters.contexts:
        raise ClusterError(unknown_context(requested, clusters.contexts))
    return requested
