"""Deployment Inspector: checks replicas, rollout status and conditions."""

from typing import Any

from loguru import logger

from app.kubernetes.executor import namespace_args, run_kubectl_json


def _check_deployment(deploy: dict[str, Any]) -> dict[str, Any]:
    meta = deploy.get("metadata", {})
    spec = deploy.get("spec", {})
    status = deploy.get("status", {})

    desired = spec.get("replicas", 1)
    available = status.get("availableReplicas", 0)
    ready = status.get("readyReplicas", 0)
    updated = status.get("updatedReplicas", 0)
    unavailable = status.get("unavailableReplicas", max(desired - available, 0))

    conditions = {
        c.get("type"): {
            "status": c.get("status"),
            "reason": c.get("reason"),
            "message": c.get("message"),
        }
        for c in status.get("conditions", [])
    }

    issues: list[str] = []
    if spec.get("paused"):
        issues.append("Rollout is paused")
    if available < desired:
        issues.append(f"Only {available}/{desired} replicas available")
    if conditions.get("Available", {}).get("status") == "False":
        issues.append("Condition Available=False: " + (conditions["Available"].get("reason") or ""))
    progressing = conditions.get("Progressing", {})
    if progressing.get("status") == "False" or progressing.get("reason") == "ProgressDeadlineExceeded":
        issues.append("Rollout failed: " + (progressing.get("reason") or "Progressing=False"))
    if conditions.get("ReplicaFailure", {}).get("status") == "True":
        issues.append("ReplicaFailure: " + (conditions["ReplicaFailure"].get("message") or ""))

    return {
        "name": meta.get("name"),
        "namespace": meta.get("namespace"),
        "healthy": not issues,
        "desired_replicas": desired,
        "ready_replicas": ready,
        "available_replicas": available,
        "unavailable_replicas": unavailable,
        "updated_replicas": updated,
        "issues": issues,
        "conditions": conditions,
    }


def inspect_deployments(namespace: str | None = None) -> dict[str, Any]:
    """Check every deployment and return the unhealthy ones."""
    data, error = run_kubectl_json(["get", "deployments"] + namespace_args(namespace))
    if error:
        return {"healthy": None, "total_deployments": 0, "unhealthy_deployments": [], "error": error}

    checked = [_check_deployment(d) for d in data.get("items", [])]
    unhealthy = [d for d in checked if not d["healthy"]]
    logger.info("Deployment inspector: {} deployments, {} unhealthy", len(checked), len(unhealthy))

    return {
        "healthy": not unhealthy,
        "total_deployments": len(checked),
        "unhealthy_deployments": unhealthy,
        "error": None,
    }
