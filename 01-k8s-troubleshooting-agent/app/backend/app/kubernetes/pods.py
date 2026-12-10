"""Pod Inspector: finds pods that are not healthy and says why."""

from datetime import datetime, timezone
from typing import Any

from loguru import logger

from app.kubernetes.executor import namespace_args, run_kubectl_json

# A pod stuck in ContainerCreating longer than this is reported
STUCK_CREATING_SECONDS = 120

# Container "waiting" reasons that always mean trouble
BAD_WAITING_REASONS = {
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "InvalidImageName",
    "CreateContainerConfigError",
    "CreateContainerError",
    "RunContainerError",
}

# Container "terminated" reasons that mean trouble
BAD_TERMINATED_REASONS = {"Error", "OOMKilled", "ContainerCannotRun", "DeadlineExceeded"}


def _age_seconds(timestamp: str | None) -> float | None:
    if not timestamp:
        return None
    created = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - created).total_seconds()


def _inspect_container(status: dict[str, Any], pod_age: float | None) -> dict[str, Any] | None:
    """Return a problem description for one container, or None if it looks fine."""
    state = status.get("state", {})
    last_state = status.get("lastState", {})
    restarts = status.get("restartCount", 0)
    last_reason = last_state.get("terminated", {}).get("reason")

    problem: str | None = None
    message: str | None = None

    if "waiting" in state:
        reason = state["waiting"].get("reason", "Waiting")
        message = state["waiting"].get("message")
        if reason in BAD_WAITING_REASONS:
            problem = reason
        elif reason == "ContainerCreating" and pod_age is not None and pod_age > STUCK_CREATING_SECONDS:
            problem = "ContainerCreating (stuck)"
    elif "terminated" in state:
        reason = state["terminated"].get("reason", "Terminated")
        if reason in BAD_TERMINATED_REASONS:
            problem = reason
            message = state["terminated"].get("message")
    elif "running" in state and not status.get("ready", False) and restarts > 0:
        problem = "NotReady"

    if problem is None:
        return None

    return {
        "container": status.get("name"),
        "status": problem,
        "message": message,
        "restarts": restarts,
        # e.g. CrashLoopBackOff now, but the last crash was OOMKilled
        "last_termination_reason": last_reason,
        "image": status.get("image"),
    }


def _pod_problem(pod: dict[str, Any]) -> dict[str, Any] | None:
    meta = pod.get("metadata", {})
    status = pod.get("status", {})
    phase = status.get("phase", "Unknown")
    pod_age = _age_seconds(meta.get("creationTimestamp"))

    if phase == "Succeeded":  # finished Jobs are fine
        return None

    container_statuses = status.get("initContainerStatuses", []) + status.get("containerStatuses", [])
    container_problems = [p for s in container_statuses if (p := _inspect_container(s, pod_age))]

    pod_status: str | None = None
    message: str | None = None

    if container_problems:
        # OOMKilled is more useful than the generic CrashLoopBackOff it causes
        first = container_problems[0]
        if first["status"] == "CrashLoopBackOff" and first["last_termination_reason"] == "OOMKilled":
            pod_status = "OOMKilled"
        else:
            pod_status = first["status"]
        message = first["message"]
    elif phase == "Pending":
        # Not scheduled yet (no node fits, missing PVC, ...)
        scheduled = next((c for c in status.get("conditions", []) if c.get("type") == "PodScheduled"), {})
        if scheduled.get("status") == "False" or not container_statuses:
            pod_status = "Pending"
            message = scheduled.get("message") or status.get("message")
    elif phase in ("Failed", "Unknown"):
        pod_status = status.get("reason") or phase
        message = status.get("message")

    if pod_status is None:
        return None

    owner = (meta.get("ownerReferences") or [{}])[0]
    return {
        "name": meta.get("name"),
        "namespace": meta.get("namespace"),
        "status": pod_status,
        "phase": phase,
        "message": message,
        "node": pod.get("spec", {}).get("nodeName"),
        "owner": f"{owner.get('kind')}/{owner.get('name')}" if owner else None,
        "restarts": sum(s.get("restartCount", 0) for s in container_statuses),
        "containers": container_problems,
    }


def inspect_pods(namespace: str | None = None) -> dict[str, Any]:
    """Check every pod and return the unhealthy ones."""
    data, error = run_kubectl_json(["get", "pods"] + namespace_args(namespace))
    if error:
        return {"healthy": None, "total_pods": 0, "problematic_pods": [], "error": error}

    pods = data.get("items", [])
    problems = [p for pod in pods if (p := _pod_problem(pod))]
    logger.info("Pod inspector: {} pods, {} problematic", len(pods), len(problems))

    return {
        "healthy": not problems,
        "total_pods": len(pods),
        "problematic_pods": problems,
        "error": None,
    }
