"""Beginner-friendly error messages (no stack traces, clear next steps).

Raw kubectl / OpenRouter errors are matched by simple text rules and turned into
a title, a message and a short checklist the dashboard can show.
"""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class FriendlyError:
    code: str  # machine-readable, e.g. "cluster_unreachable"
    title: str
    message: str
    hints: list[str] = field(default_factory=list)
    details: str | None = None  # the short raw error, for people who want it

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


KUBECONFIG_HINTS = [
    "Check that ~/.kube/config exists (or set KUBECONFIG_PATH)",
    "In Docker, the file is mounted from ${HOME}/.kube/config on your machine",
    "Run `kubectl config get-contexts` to see your clusters",
]

UNREACHABLE_HINTS = [
    "Check the kubeconfig path and the selected cluster (context)",
    "Check that the cluster is running (e.g. `kind get clusters`, `kubectl cluster-info`)",
    "Check your kubectl permissions (`kubectl auth can-i list pods`)",
]


def _short(text: str, limit: int = 300) -> str:
    text = " ".join((text or "").split())
    return text[:limit]


def kubeconfig_problem(raw: str) -> FriendlyError:
    return FriendlyError(
        code="kubeconfig_missing",
        title="No usable kubeconfig found",
        message="The backend could not read any Kubernetes clusters from the kubeconfig file.",
        hints=KUBECONFIG_HINTS,
        details=_short(raw) or None,
    )


def unknown_context(name: str, available: list[str]) -> FriendlyError:
    return FriendlyError(
        code="unknown_context",
        title="Unknown cluster",
        message=f'The cluster "{name[:100]}" is not in your kubeconfig.',
        hints=[f"Available clusters: {', '.join(available) or 'none'}", "Pick a cluster from the list and try again"],
    )


def no_current_context(available: list[str]) -> FriendlyError:
    return FriendlyError(
        code="no_current_context",
        title="No cluster selected",
        message="Your kubeconfig has no current context, so please pick a cluster.",
        hints=[f"Available clusters: {', '.join(available)}"],
    )


def _kubectl_rule(raw: str) -> tuple[str, str, str, list[str]] | None:
    """(code, title, message, hints) for a known kubectl error text."""
    text = raw.lower()
    if "kubectl not found" in text:
        return ("kubectl_missing", "kubectl is not installed",
                "The backend needs kubectl to inspect the cluster, but it was not found.",
                ["Rebuild the backend image (it installs kubectl)", "Locally: install kubectl and add it to PATH"])
    if (
        "no configuration has been provided" in text
        or "is a directory" in text
        or "localhost:8080" in text
        or ("kubeconfig" in text and "no such file" in text)
    ):
        return ("kubeconfig_missing", "No usable kubeconfig found",
                "kubectl has no valid kubeconfig, so it does not know which cluster to talk to.", KUBECONFIG_HINTS)
    if "timed out after" in text or "deadline exceeded" in text or "client.timeout" in text or "i/o timeout" in text:
        return ("kubectl_timeout", "The Kubernetes cluster is not responding",
                "kubectl timed out waiting for the cluster's API server.",
                ["The cluster may be starting or overloaded: wait a moment and try again"] + UNREACHABLE_HINTS)
    if "forbidden" in text or "unauthorized" in text or "you must be logged in" in text:
        return ("kubectl_forbidden", "Not allowed to read the cluster",
                "The cluster refused the request: your credentials lack permission.",
                ["Check your kubectl permissions (`kubectl auth can-i list pods -A`)",
                 "Check that the kubeconfig credentials have not expired"])
    if (
        "unable to connect" in text
        or "connection refused" in text
        or "no such host" in text
        or "dial tcp" in text
        or "was refused" in text
        or "no route to host" in text
    ):
        return ("cluster_unreachable", "Unable to connect to Kubernetes cluster",
                "The backend could not reach the cluster's API server.", UNREACHABLE_HINTS)
    return None


def from_kubectl_errors(errors: dict[str, str]) -> FriendlyError:
    """One friendly error for an investigation whose kubectl calls all failed."""
    raw = "; ".join(f"{name}: {msg}" for name, msg in errors.items())
    for message in errors.values():
        rule = _kubectl_rule(message or "")
        if rule:
            code, title, text, hints = rule
            return FriendlyError(code=code, title=title, message=text, hints=hints, details=_short(raw))
    return FriendlyError(
        code="cluster_unreachable",
        title="Unable to connect to Kubernetes cluster",
        message="kubectl could not read anything from the cluster.",
        hints=UNREACHABLE_HINTS,
        details=_short(raw),
    )

