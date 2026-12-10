"""Logs Collector: grabs a SHORT, relevant slice of logs from failing pods."""

import re
from typing import Any

from loguru import logger

from app.kubernetes.executor import run_kubectl

TAIL_LINES = 100  # how many lines to fetch from kubectl
MAX_RELEVANT_LINES = 15  # how many matching lines we keep per container
FALLBACK_LINES = 10  # if nothing matches, keep the last N lines
MAX_LINE_LENGTH = 400
MAX_PODS = 20

# Lines worth keeping: exceptions, connection problems, missing config, startup errors
RELEVANT_PATTERN = re.compile(
    r"error|exception|traceback|fatal|panic|fail|refused|timed? ?out|unreachable|"
    r"no such host|could not|cannot|can't|unable to|not set|missing|not found|"
    r"denied|unauthorized|forbidden|killed|out of memory|exit(ed)? (code|status)",
    re.IGNORECASE,
)

# Never pass secrets on: mask values that look like passwords/tokens/keys
SECRET_PATTERN = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|authorization)(\s*[=:]\s*|\s+)(\S+)"
)
URL_CREDENTIALS_PATTERN = re.compile(r"://([^/\s:@]+):([^/\s@]+)@")

# Waiting reasons where the container never started, so there are no logs
NEVER_STARTED = {"ImagePullBackOff", "ErrImagePull", "InvalidImageName", "CreateContainerConfigError", "ContainerCreating (stuck)"}


def redact(line: str) -> str:
    line = SECRET_PATTERN.sub(r"\1\2[REDACTED]", line)
    line = URL_CREDENTIALS_PATTERN.sub(r"://\1:[REDACTED]@", line)
    return line


def summarize_log_text(text: str) -> dict[str, Any]:
    """Keep only relevant lines (or the last few), shortened and redacted."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    relevant = [line for line in lines if RELEVANT_PATTERN.search(line)]
    picked = relevant[-MAX_RELEVANT_LINES:] if relevant else lines[-FALLBACK_LINES:]
    return {
        "total_lines_read": len(lines),
        "matched_relevant": bool(relevant),
        "lines": [redact(line[:MAX_LINE_LENGTH]) for line in picked],
    }


def _fetch(pod: str, namespace: str, container: str, previous: bool) -> dict[str, Any]:
    args = ["logs", pod, "-n", namespace, "-c", container, f"--tail={TAIL_LINES}"]
    if previous:
        args.append("--previous")
    result = run_kubectl(args)
    if not result.success:
        return {"error": result.error}
    return summarize_log_text(result.stdout)


def collect_logs(problematic_pods: list[dict[str, Any]]) -> dict[str, Any]:
    """Fetch logs for each problematic pod found by the Pod Inspector."""
    collected: list[dict[str, Any]] = []

    for pod in problematic_pods[:MAX_PODS]:
        for container in pod.get("containers", []):
            entry: dict[str, Any] = {
                "pod": pod["name"],
                "namespace": pod["namespace"],
                "container": container["container"],
                "status": container["status"],
            }
            if container["status"] in NEVER_STARTED:
                entry["note"] = "Container never started, so there are no logs. Check events instead."
            else:
                entry["current"] = _fetch(pod["name"], pod["namespace"], container["container"], previous=False)
                # After a restart, the crash reason is usually in the PREVIOUS container's logs
                if container.get("restarts", 0) > 0:
                    entry["previous"] = _fetch(pod["name"], pod["namespace"], container["container"], previous=True)
            collected.append(entry)

    logger.info("Logs collector: gathered logs for {} containers", len(collected))
    return {"containers": collected, "pods_checked": min(len(problematic_pods), MAX_PODS)}
